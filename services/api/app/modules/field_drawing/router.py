"""The shared intervention field map, OS26 (Yamen 2026-11-19; additions/41-field-map/plan.md).

* ``/api/v1/staff/field-drawings``: the rooms and the commander. The map of an intervention (its drawings, the vehicles
  and roll-call teams for whoever sees those layers, the hot-zone alerts, the dangerous addresses around it), a symbol
  drawn, edited or removed, a danger zone proposed as a dangerous address, the history for the replay, the table of the
  elements in CSV, Excel or PDF, the interactive map's layer and the list of symbols (the system administrator's).
* ``/api/v1/crew/missions/{assignment_id}/field-map``: the team leader's phone. The same map, and what he draws from
  the scene (the offline queue sends it again with the same ``client_uid``; it is stored once).
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.access import Action
from app.core.db import as_system, get_session
from app.core.security import Principal, Role, require_roles
from app.modules.field_drawing import schemas, service
from app.modules.field_drawing.models import Drawing
from app.modules.ops import crew
from app.modules.ops import service as incidents
from app.modules.ops.models import Assignment, Incident
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff/field-drawings", tags=["staff", "field-map"])
crew_router = APIRouter(prefix="/api/v1/crew/missions", tags=["crew", "field-map"])

Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]
# The head of the regional room and the field commander draw (Yamen 2026-11-19); the administrator grants it to others.
Drawer = Annotated[Principal, Depends(require_roles(Role.OPS_MANAGER, Role.FIELD_COMMANDER))]
Admin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
Leader = Annotated[Principal, Depends(require_roles(Role.TEAM_LEADER))]
DeviceId = Annotated[uuid.UUID | None, Header(alias="X-Staff-Device")]


# ---------------------------------------------------------------- the symbols


@router.get("/symbols", response_model=list[schemas.SymbolOut])
async def get_symbols(_: Reader, session: Session) -> list[schemas.SymbolOut]:
    return [service.symbol_out(s) for s in await service.symbols(session)]


@router.post("/symbols", response_model=schemas.SymbolOut, status_code=status.HTTP_201_CREATED)
async def add_symbol(principal: Admin, session: Session, body: schemas.SymbolNew) -> schemas.SymbolOut:
    out = await service.save_symbol(session, principal, body.key, body, new=True)
    await session.commit()
    return out


@router.put("/symbols/{key}", response_model=schemas.SymbolOut)
async def put_symbol(principal: Admin, session: Session, key: str, body: schemas.SymbolIn) -> schemas.SymbolOut:
    """A symbol of the list changed or retired (``active``): the drawings already made keep it."""
    out = await service.save_symbol(session, principal, key, body, new=False)
    await session.commit()
    return out


# ---------------------------------------------------------------- the interactive map's layer


@router.get("/map", response_model=schemas.FieldLayerOut)
async def get_layer(principal: Reader, session: Session) -> schemas.FieldLayerOut:
    return await service.layer(session, principal)


# ---------------------------------------------------------------- the map of an intervention


async def _incident(session: AsyncSession, principal: Principal, incident_id: uuid.UUID, write: bool) -> Incident:
    action = Action.INCIDENT_NOTE if write else Action.INCIDENT_READ
    return await incidents.get_in_scope(session, principal, incident_id, action=action)


async def _drawing(session: AsyncSession, principal: Principal, drawing_id: uuid.UUID) -> tuple[Incident, Drawing]:
    d = await service.load(session, drawing_id)
    return await _incident(session, principal, d.incident_id, write=True), d


@router.get("/incidents/{incident_id}", response_model=schemas.FieldMapOut)
async def get_map(principal: Reader, session: Session, incident_id: uuid.UUID) -> schemas.FieldMapOut:
    incident = await _incident(session, principal, incident_id, write=False)
    return await service.map_of(session, principal, incident)


@router.post(
    "/incidents/{incident_id}/drawings", response_model=schemas.DrawingOut, status_code=status.HTTP_201_CREATED
)
async def add_drawing(
    principal: Drawer, session: Session, incident_id: uuid.UUID, body: schemas.DrawingIn
) -> schemas.DrawingOut:
    incident = await _incident(session, principal, incident_id, write=True)
    out = await service.create(session, principal, incident, body, by_kind="room")
    await session.commit()
    return out


@router.patch("/drawings/{drawing_id}", response_model=schemas.DrawingOut)
async def patch_drawing(
    principal: Drawer, session: Session, drawing_id: uuid.UUID, body: schemas.DrawingPatch
) -> schemas.DrawingOut:
    incident, d = await _drawing(session, principal, drawing_id)
    out = await service.patch(session, principal, incident, d, body)
    await session.commit()
    return out


@router.delete("/drawings/{drawing_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_drawing(principal: Drawer, session: Session, drawing_id: uuid.UUID) -> None:
    incident, d = await _drawing(session, principal, drawing_id)
    await service.delete(session, principal, incident, d)
    await session.commit()


@router.post("/drawings/{drawing_id}/address-warning", response_model=schemas.DrawingOut)
async def propose_warning(
    principal: Drawer, session: Session, drawing_id: uuid.UUID, body: schemas.ProposeIn
) -> schemas.DrawingOut:
    """«اقترحه عنوانا خطرا»: a drawn danger zone becomes a dangerous address pending the room's review (OS8)."""
    incident, d = await _drawing(session, principal, drawing_id)
    out = await service.propose(session, principal, incident, d, body)
    await session.commit()
    return out


@router.get("/incidents/{incident_id}/history", response_model=list[schemas.FieldEventOut])
async def get_history(principal: Reader, session: Session, incident_id: uuid.UUID) -> list[schemas.FieldEventOut]:
    """Every drawing added, edited or removed, in order: the replay of the map (also after the closing)."""
    incident = await _incident(session, principal, incident_id, write=False)
    return await service.history(session, incident)


@router.get(
    "/incidents/{incident_id}/export",
    response_class=Response,
    responses={200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}},
)
async def export_drawings(
    principal: Reader,
    session: Session,
    incident_id: uuid.UUID,
    format: Annotated[table_export.Format, Query()] = "xlsx",
) -> Response:
    """The table of the elements of the map in CSV, Excel or PDF (the export rule; the annex of the report)."""
    incident = await _incident(session, principal, incident_id, write=False)
    async with as_system(session):
        drawn = await service.drawings(session, [incident.id])
    names = {s.key: s.name_ar for s in await service.symbols(session)}
    book = table_export.single(
        "عناصر خريطة التدخل",
        service.HEAD,
        service.table_rows(drawn, names),
        subtitle=f"{incident.title or ''} · {'مغلقة' if service.frozen(incident) else 'جارية'}".strip(" ·"),
    )
    return table_export.respond(book, format, f"field-map-{incident.id}")


# ---------------------------------------------------------------- the team leader's phone


async def _mission(
    session: AsyncSession, principal: Principal, device_id: uuid.UUID | None, assignment_id: uuid.UUID
) -> tuple[Incident, Assignment]:
    """The assignment of the vehicle the leader holds on shift, and its incident; anything else is not found."""
    await crew.current_device(session, principal, device_id)
    shift = await crew.open_shift(session, principal)
    if shift is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_open_shift")
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None or assignment.resource_id != shift.resource_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    async with as_system(session):
        incident = await session.get(Incident, assignment.incident_id)
    if incident is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return incident, assignment


async def _mine(session: AsyncSession, principal: Principal, incident: Incident, drawing_id: uuid.UUID) -> Drawing:
    """A leader edits or removes what he drew on this intervention, not another's drawing."""
    d = await service.load(session, drawing_id)
    if d.incident_id != incident.id or d.by_subject != principal.subject:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return d


@crew_router.get("/{assignment_id}/field-map", response_model=schemas.FieldMapOut)
async def crew_map(
    principal: Leader, session: Session, assignment_id: uuid.UUID, device_id: DeviceId = None
) -> schemas.FieldMapOut:
    incident, assignment = await _mission(session, principal, device_id, assignment_id)
    return await service.map_of(session, principal, incident, crew=assignment)


@crew_router.post(
    "/{assignment_id}/field-map/drawings", response_model=schemas.DrawingOut, status_code=status.HTTP_201_CREATED
)
async def crew_draw(
    principal: Leader,
    session: Session,
    assignment_id: uuid.UUID,
    body: schemas.DrawingIn,
    device_id: DeviceId = None,
) -> schemas.DrawingOut:
    incident, assignment = await _mission(session, principal, device_id, assignment_id)
    out = await service.create(
        session, principal, incident, body, by_kind="crew", assignment_id=assignment.id, device_id=device_id
    )
    await session.commit()
    return out


@crew_router.patch("/{assignment_id}/field-map/drawings/{drawing_id}", response_model=schemas.DrawingOut)
async def crew_patch(
    principal: Leader,
    session: Session,
    assignment_id: uuid.UUID,
    drawing_id: uuid.UUID,
    body: schemas.DrawingPatch,
    device_id: DeviceId = None,
) -> schemas.DrawingOut:
    incident, _ = await _mission(session, principal, device_id, assignment_id)
    d = await _mine(session, principal, incident, drawing_id)
    out = await service.patch(session, principal, incident, d, body)
    await session.commit()
    return out


@crew_router.delete("/{assignment_id}/field-map/drawings/{drawing_id}", status_code=status.HTTP_204_NO_CONTENT)
async def crew_delete(
    principal: Leader,
    session: Session,
    assignment_id: uuid.UUID,
    drawing_id: uuid.UUID,
    device_id: DeviceId = None,
) -> None:
    incident, _ = await _mission(session, principal, device_id, assignment_id)
    d = await _mine(session, principal, incident, drawing_id)
    await service.delete(session, principal, incident, d)
    await session.commit()


@crew_router.post("/{assignment_id}/field-map/drawings/{drawing_id}/address-warning", response_model=schemas.DrawingOut)
async def crew_propose(
    principal: Leader,
    session: Session,
    assignment_id: uuid.UUID,
    drawing_id: uuid.UUID,
    body: schemas.ProposeIn,
    device_id: DeviceId = None,
) -> schemas.DrawingOut:
    incident, _ = await _mission(session, principal, device_id, assignment_id)
    d = await _mine(session, principal, incident, drawing_id)
    out = await service.propose(session, principal, incident, d, body)
    await session.commit()
    return out
