"""Disaster and crisis axis endpoints (phase L3, docs/phase-l/design-l3.md).

The operations rooms work an axis (attach interventions, shelters, evacuations, needs, situation reports, the status
of the decisions addressed to them); the commander (national operations manager) opens, escalates and closes axes
and decides declaration requests; the governor and the minister read the declared axes and issue signed
recommendations and decisions. Governors and ministers never see an intervention that is not attached to an axis, nor
a reporter, a phone number or a victim's identity.
"""

import json
import uuid
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.crisis import domain, exposure, lessons, memory_share, schemas, seats, service, summary, targets
from app.modules.crisis.models import (
    Axis,
    AxisEvent,
    DeclarationRequest,
    Directive,
    Evacuation,
    Need,
    Shelter,
    Sitrep,
)
from app.modules.crisis_command import service as crisis_command
from app.modules.features import service as features
from app.modules.geo.models import Gouvernorat
from app.modules.layers.service import point as wkt_point
from app.modules.liaison.models import Body
from app.modules.register import plans as register_plans
from app.modules.register import service as register
from app.modules.register.models import Document as RegisterDocument
from app.modules.settings import service as settings

router = APIRouter(prefix="/api/v1/staff/crisis", tags=["staff", "crisis"])
Session = Annotated[AsyncSession, Depends(get_session)]
_Reader = Annotated[
    Principal,
    Depends(
        require_roles(
            Role.OPERATOR,
            Role.OPS_MANAGER,
            Role.GOVERNOR,
            Role.MINISTER,
            Role.LOCAL_COMMITTEE,
            Role.CENTRAL_COMMITTEE,
        )
    ),
]
# The disasters one view may show at once (phase N).
# The disasters chosen at once: the setting ``crisis.disaster_map_max`` (phase N §9), never above its bound.
DISASTER_MAP_CEILING = 100
TIMELINE_LIMIT = 200
CACHE_HEADER = "private, max-age=3600"


async def reader(principal: _Reader) -> Principal:
    if not domain.reads(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    return principal


Reader = Annotated[Principal, Depends(reader)]


def _require(allowed: bool, detail: str = "insufficient_role") -> None:
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, detail)


def _open(axis: Axis) -> None:
    if axis.status != "open":
        raise service.conflict("axis_closed")


def _version(axis: Axis, version: int) -> None:
    if axis.version != version:
        raise service.conflict("version_conflict")


def _doc_ref(doc: RegisterDocument) -> schemas.DocRef:
    return schemas.DocRef(
        id=str(doc.id), number=doc.number, reference=doc.reference, title=doc.title, kind=doc.kind, status=doc.status
    )


async def _plan_document(session: AsyncSession, principal: Principal, axis: Axis) -> schemas.DocRef | None:
    if axis.plan_document_id is None:
        return None
    doc = await session.get(RegisterDocument, axis.plan_document_id)
    return _doc_ref(doc) if doc is not None and register.readable(principal, doc) else None


async def _axis_out(
    session: AsyncSession, principal: Principal, axis: Axis, names: dict[int, str], *, children: bool = True
) -> schemas.AxisOut:
    members = await service.family(session, axis) if children and axis.scope == "national" else [axis]
    areas = await service.geojson(session, Axis, [axis.id])
    kids = [await _axis_out(session, principal, child, names, children=False) for child in members[1:]]
    codes = sorted({c for c in [axis.gouvernorat_code, *(k.gouvernorat_code for k in kids)] if c is not None})
    return schemas.AxisOut(
        id=str(axis.id),
        number=axis.number,
        name=axis.name,
        kind=axis.kind,
        scope=axis.scope,
        parent_id=str(axis.parent_id) if axis.parent_id else None,
        gouvernorat_code=axis.gouvernorat_code,
        gouvernorat_name=names.get(axis.gouvernorat_code) if axis.gouvernorat_code else None,
        gouvernorats=codes,
        area=areas.get(axis.id),
        level=axis.level,
        plan=axis.plan,
        plan_document=await _plan_document(session, principal, axis),
        hazard_plans=[_doc_ref(d) for d in await register_plans.for_axis(session, principal, axis.kind, codes)]
        if children
        else [],
        status=axis.status,
        opened_by_name=axis.opened_by_name if domain.is_room(principal) else None,
        opened_at=axis.opened_at,
        closed_by_name=axis.closed_by_name if domain.is_room(principal) else None,
        closed_at=axis.closed_at,
        closing=axis.closing,
        next_sitrep_at=axis.next_sitrep_at,
        memory_id=str(axis.memory_id) if axis.memory_id else None,
        version=axis.version,
        figures=await service.figures(session, [m.id for m in members]),
        children=kids,
        can_manage=axis.status == "open" and domain.can_manage_axis(principal, axis.gouvernorat_code),
        can_command=axis.status == "open" and domain.is_commander(principal),
        can_share=axis.status == "closed" and axis.parent_id is None and domain.is_commander(principal),
        closure=axis.closure,
        can_reopen=axis.closure == "partial"
        and (axis.parent_id is None or service.part_closed(axis))
        and domain.is_commander(principal),
        can_issue=axis.status == "open" and domain.can_issue(principal, axis.gouvernorat_code),
    )


async def _top_axes(session: AsyncSession, state: str) -> list[Axis]:
    """Roots and regional axes; a sub-axis is listed alone when its root is hidden (never: the root is visible to
    every gouvernorat of its sub-axes) or listed under it."""
    axes = list(
        await session.scalars(
            select(Axis).where(Axis.status == state).order_by(Axis.level.desc(), Axis.opened_at.desc())
        )
    )
    visible = {a.id for a in axes}
    return [a for a in axes if a.parent_id is None or a.parent_id not in visible]


def _need_out(n: Need) -> schemas.NeedOut:
    return schemas.NeedOut(
        id=str(n.id),
        axis_id=str(n.axis_id),
        label=n.label,
        quantity=n.quantity,
        status=n.status,
        created_by_name=n.created_by_name,
        created_at=n.created_at,
        met_at=n.met_at,
    )


async def _shelters_out(session: AsyncSession, axis_ids: list[uuid.UUID]) -> list[schemas.ShelterOut]:
    lat = func.ST_Y(cast(Shelter.location, Geometry))
    lon = func.ST_X(cast(Shelter.location, Geometry))
    rows = await session.execute(select(Shelter, lat, lon).where(Shelter.axis_id.in_(axis_ids)).order_by(Shelter.name))
    return [
        schemas.ShelterOut(
            id=str(s.id),
            axis_id=str(s.axis_id),
            name=s.name,
            lat=y,
            lon=x,
            capacity=s.capacity,
            occupants=s.occupants,
            updated_at=s.updated_at,
            kind=s.kind,
        )
        for s, y, x in rows.all()
    ]


async def _evacuations_out(session: AsyncSession, axis_ids: list[uuid.UUID]) -> list[schemas.EvacuationOut]:
    items = list(
        await session.scalars(select(Evacuation).where(Evacuation.axis_id.in_(axis_ids)).order_by(Evacuation.name))
    )
    areas = await service.geojson(session, Evacuation, [e.id for e in items])
    return [
        schemas.EvacuationOut(
            id=str(e.id),
            axis_id=str(e.axis_id),
            name=e.name,
            area=areas.get(e.id),
            evacuated=e.evacuated,
            updated_at=e.updated_at,
        )
        for e in items
    ]


async def _directives(session: AsyncSession, principal: Principal, axes: list[Axis]) -> list[schemas.DirectiveOut]:
    by_id = {a.id: a for a in axes}
    items = list(
        await session.scalars(
            select(Directive).where(Directive.axis_id.in_(list(by_id))).order_by(Directive.issued_at.desc())
        )
    )
    return await service.directives_out(session, items, principal, by_id)


async def _sitreps(session: AsyncSession, principal: Principal, axis_ids: list[uuid.UUID]) -> list[schemas.SitrepOut]:
    query = select(Sitrep).where(Sitrep.axis_id.in_(axis_ids)).order_by(Sitrep.created_at.desc())
    if not domain.is_room(principal):
        # Governors and the minister read the reports the room sent, not its drafts.
        query = query.where(Sitrep.status == "sent")
    return [service.sitrep_out(s) for s in await session.scalars(query)]


# --- Axes -----------------------------------------------------------------------------------------------------------


@router.get("/axes", response_model=schemas.AxisList)
async def list_axes(
    principal: Reader, session: Session, state: Annotated[Literal["open", "closed"], Query(alias="status")] = "open"
) -> schemas.AxisList:
    names = await service.gouvernorat_names(session)
    return schemas.AxisList(
        items=[await _axis_out(session, principal, a, names) for a in await _top_axes(session, state)]
    )


@router.post("/axes", response_model=schemas.AxisOut, status_code=status.HTTP_201_CREATED)
async def open_axis(principal: Reader, session: Session, body: schemas.AxisIn) -> schemas.AxisOut:
    _require(domain.is_commander(principal))
    axis = await service.open_axis(session, principal, body)
    out = await _axis_out(session, principal, axis, await service.gouvernorat_names(session))
    await session.commit()
    return out


@router.get("/axes/{axis_id}", response_model=schemas.AxisDetail)
async def get_axis(principal: Reader, session: Session, axis_id: uuid.UUID) -> schemas.AxisDetail:
    axis = await service.get_axis(session, axis_id)
    members = await service.family(session, axis)
    ids = [m.id for m in members]
    names = await service.gouvernorat_names(session)
    needs = list(
        await session.scalars(select(Need).where(Need.axis_id.in_(ids)).order_by(Need.status, Need.created_at.desc()))
    )
    events = list(
        await session.scalars(
            select(AxisEvent)
            .where(AxisEvent.axis_id.in_(ids))
            .order_by(AxisEvent.at.desc(), AxisEvent.id.desc())
            .limit(TIMELINE_LIMIT)
        )
    )
    room = domain.is_room(principal)
    return schemas.AxisDetail(
        axis=await _axis_out(session, principal, axis, names),
        incidents=await service.incidents_out(session, ids, principal),
        shelters=await _shelters_out(session, ids),
        evacuations=await _evacuations_out(session, ids),
        needs=[_need_out(n) for n in needs],
        directives=await _directives(session, principal, members),
        sitreps=await _sitreps(session, principal, ids),
        timeline=[
            schemas.EventOut(
                at=e.at,
                actor_name=e.actor_name if room else None,
                kind=e.kind,
                # An estimate (OS14) is read whole from its own endpoint; the timeline keeps its figures only.
                payload={"brief": e.payload.get("brief")} if e.kind == EXPOSURE else e.payload,
            )
            for e in events
        ],
        documents=[_doc_ref(d) for d in await register.axis_documents(session, principal, ids)],
    )


@router.patch("/axes/{axis_id}", response_model=schemas.AxisOut)
async def update_axis(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.AxisPatch
) -> schemas.AxisOut:
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    _version(axis, body.version)
    changes: dict[str, object] = {}
    if body.level is not None and body.level != axis.level:
        _require(domain.is_commander(principal))
        changes["level"] = [axis.level, body.level]
        axis.level = body.level
        axis.next_sitrep_at = min(
            filter(
                None,
                [
                    axis.next_sitrep_at,
                    service.now() + domain.sitrep_period(await service.sitrep_hours(session), body.level),
                ],
            )
        )
    if body.name is not None and body.name != axis.name:
        _require(domain.is_commander(principal))
        changes["name"] = body.name
        axis.name = body.name
    if body.plan is not None and body.plan != axis.plan:
        changes["plan"] = True
        axis.plan = body.plan
    if body.clear_plan_document and axis.plan_document_id is not None:
        changes["plan_document"] = None
        axis.plan_document_id = None
    elif body.plan_document_id is not None and body.plan_document_id != axis.plan_document_id:
        plan_doc = await register.visible(session, principal, body.plan_document_id)
        if plan_doc.kind != "plan" or plan_doc.status != "in_force":
            raise service.conflict("not_a_plan_in_force")
        changes["plan_document"] = plan_doc.number
        axis.plan_document_id = plan_doc.id
    if body.area is not None:
        await service.check_area(session, body.area)
        axis.area = service.area_value(body.area)
        changes["area"] = True
    if changes:
        axis.version += 1
        axis.updated_at = service.now()
        await service.add_event(session, axis.id, principal, "updated", {**changes, "reason": body.reason or None})
        codes = await service.codes_of(session, axis)
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="crisis.axis_updated",
            target=str(axis.id),
            reason=body.reason or None,
            details={"number": axis.number, **changes},
            gouvernorats=codes,
        )
        await service.notify(session, "updated", axis, codes)
    if "area" in changes and not await features.off(EXPOSURE_AXIS) and (await _latest_exposure(session, [axis.id])):
        # A new area makes the last estimate (OS14) wrong: recompute it with the same ring (not while the
        # administrator stopped the axis of the exposure for everyone, 2026-11-16).
        await session.flush()
        await estimate_exposure(session, principal, axis, None)
    await session.flush()
    await session.refresh(axis)
    out = await _axis_out(session, principal, axis, await service.gouvernorat_names(session))
    await session.commit()
    return out


@router.post("/axes/{axis_id}/escalate", response_model=schemas.AxisOut)
async def escalate(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.EscalateIn
) -> schemas.AxisOut:
    _require(domain.is_commander(principal))
    axis = await service.get_axis(session, axis_id, lock=True)
    root = await service.escalate(session, principal, axis, body.gouvernorats, body.reason)
    out = await _axis_out(session, principal, root, await service.gouvernorat_names(session))
    await session.commit()
    return out


@router.post("/axes/{axis_id}/close", response_model=schemas.AxisOut)
async def close(principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.CloseIn) -> schemas.AxisOut:
    _require(domain.is_commander(principal))
    axis = await service.get_axis(session, axis_id, lock=True)
    if axis.closure == "partial" and body.final:
        await service.finalize_axis(session, principal, axis, body.summary)
    else:
        await service.close_axis(session, principal, axis, body.summary, final=body.final)
    # A gouvernorat's part closing on its own (Greater Tunis exercise) brings its level back like a final closing.
    if (body.final or axis.parent_id is not None) and body.reset_levels:
        await service.reset_levels(session, principal, axis)
    out = await _axis_out(session, principal, axis, await service.gouvernorat_names(session))
    await session.commit()
    return out


@router.post("/axes/{axis_id}/reopen", response_model=schemas.AxisOut)
async def reopen(principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.ReopenIn) -> schemas.AxisOut:
    """0157: the commander reopens a partially closed axis when the crisis comes back (a final closing never)."""
    _require(domain.is_commander(principal))
    axis = await service.get_axis(session, axis_id, lock=True)
    await service.reopen_axis(session, principal, axis, body.reason)
    out = await _axis_out(session, principal, axis, await service.gouvernorat_names(session))
    await session.commit()
    return out


# --- Interventions --------------------------------------------------------------------------------------------------


@router.get("/axes/{axis_id}/suggestions", response_model=schemas.IncidentList)
async def suggestions(principal: Reader, session: Session, axis_id: uuid.UUID) -> schemas.IncidentList:
    _require(domain.is_room(principal))
    axis = await service.get_axis(session, axis_id)
    return schemas.IncidentList(items=await service.suggestions(session, axis, principal))


@router.post("/axes/{axis_id}/incidents", status_code=status.HTTP_204_NO_CONTENT)
async def attach(principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.AttachIn) -> Response:
    """The room manager attaches; an operator proposes (the proposal goes to the timeline for the manager)."""
    _require(domain.is_room(principal))
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    if domain.can_manage_axis(principal, axis.gouvernorat_code):
        if await service.attach(session, principal, axis, body.incident_id):
            codes = await service.codes_of(session, axis)
            await audit.record(
                session,
                actor=audit.actor_of(principal),
                action="crisis.incident_attached",
                target=str(axis.id),
                details={"number": axis.number, "incident_id": str(body.incident_id)},
                gouvernorats=codes,
            )
            await service.notify(session, "updated", axis, codes)
    else:
        _require(principal.is_national or principal.gouvernorat_code == axis.gouvernorat_code, "out_of_scope")
        await service.add_event(
            session, axis.id, principal, "incident_proposed", {"incident_id": str(body.incident_id)}
        )
        await service.notify(
            session, "proposal", axis, await service.codes_of(session, axis), incident_id=str(body.incident_id)
        )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/axes/{axis_id}/incidents/{incident_id}/detach", status_code=status.HTTP_204_NO_CONTENT)
async def detach(
    principal: Reader, session: Session, axis_id: uuid.UUID, incident_id: uuid.UUID, body: schemas.DetachIn
) -> Response:
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    await service.detach(session, principal, axis, incident_id, body.reason)
    codes = await service.codes_of(session, axis)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.incident_detached",
        target=str(axis.id),
        reason=body.reason,
        details={"number": axis.number, "incident_id": str(incident_id)},
        gouvernorats=codes,
    )
    await service.notify(session, "updated", axis, codes)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/axes/{axis_id}/suggestions/{incident_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss(principal: Reader, session: Session, axis_id: uuid.UUID, incident_id: uuid.UUID) -> Response:
    axis = await service.get_axis(session, axis_id)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    await service.dismiss(session, principal, axis, incident_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# --- Components -----------------------------------------------------------------------------------------------------


async def _managed(session: AsyncSession, principal: Principal, axis_id: uuid.UUID) -> Axis:
    axis = await service.get_axis(session, axis_id)
    _open(axis)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    return axis


async def _component_changed(
    session: AsyncSession, principal: Principal, axis: Axis, kind: str, payload: dict[str, object]
) -> None:
    await service.add_event(session, axis.id, principal, kind, payload)
    await service.notify(session, "updated", axis, await service.codes_of(session, axis))


@router.post("/axes/{axis_id}/shelters", response_model=schemas.ShelterOut, status_code=status.HTTP_201_CREATED)
async def add_shelter(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.ShelterIn
) -> schemas.ShelterOut:
    axis = await _managed(session, principal, axis_id)
    if body.occupants > body.capacity:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "occupants_over_capacity")
    shelter = Shelter(
        axis_id=axis.id,
        name=body.name,
        capacity=body.capacity,
        occupants=body.occupants,
        kind=body.kind,
        location=wkt_point(body.location.lat, body.location.lon) if body.location else None,
        updated_by=audit.actor_of(principal),
        updated_at=service.now(),
    )
    session.add(shelter)
    await session.flush()
    await _component_changed(session, principal, axis, "shelter_opened", {"name": body.name, "capacity": body.capacity})
    out = await _shelters_out(session, [axis.id])
    await session.commit()
    return next(s for s in out if s.id == str(shelter.id))


@router.patch("/axes/{axis_id}/shelters/{shelter_id}", response_model=schemas.ShelterOut)
async def update_shelter(
    principal: Reader, session: Session, axis_id: uuid.UUID, shelter_id: uuid.UUID, body: schemas.ShelterPatch
) -> schemas.ShelterOut:
    axis = await _managed(session, principal, axis_id)
    shelter = await session.scalar(
        select(Shelter).where(Shelter.id == shelter_id, Shelter.axis_id == axis.id).with_for_update()
    )
    if shelter is None:
        raise service.not_found("shelter_not_found")
    capacity = body.capacity if body.capacity is not None else shelter.capacity
    occupants = body.occupants if body.occupants is not None else shelter.occupants
    if occupants > capacity:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "occupants_over_capacity")
    shelter.capacity, shelter.occupants = capacity, occupants
    shelter.updated_by, shelter.updated_at = audit.actor_of(principal), service.now()
    await _component_changed(
        session, principal, axis, "shelter_updated", {"name": shelter.name, "occupants": occupants}
    )
    out = await _shelters_out(session, [axis.id])
    await session.commit()
    return next(s for s in out if s.id == str(shelter.id))


@router.post("/axes/{axis_id}/evacuations", response_model=schemas.EvacuationOut, status_code=status.HTTP_201_CREATED)
async def add_evacuation(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.EvacuationIn
) -> schemas.EvacuationOut:
    axis = await _managed(session, principal, axis_id)
    await service.check_area(session, body.area)
    evacuation = Evacuation(
        axis_id=axis.id,
        name=body.name,
        area=service.area_value(body.area),
        evacuated=body.evacuated,
        updated_by=audit.actor_of(principal),
        updated_at=service.now(),
    )
    session.add(evacuation)
    await session.flush()
    await _component_changed(
        session, principal, axis, "evacuation_ordered", {"name": body.name, "evacuated": body.evacuated}
    )
    out = await _evacuations_out(session, [axis.id])
    await session.commit()
    return next(e for e in out if e.id == str(evacuation.id))


@router.patch("/axes/{axis_id}/evacuations/{evacuation_id}", response_model=schemas.EvacuationOut)
async def update_evacuation(
    principal: Reader, session: Session, axis_id: uuid.UUID, evacuation_id: uuid.UUID, body: schemas.EvacuationPatch
) -> schemas.EvacuationOut:
    axis = await _managed(session, principal, axis_id)
    evacuation = await session.scalar(
        select(Evacuation).where(Evacuation.id == evacuation_id, Evacuation.axis_id == axis.id).with_for_update()
    )
    if evacuation is None:
        raise service.not_found("evacuation_not_found")
    evacuation.evacuated = body.evacuated
    evacuation.updated_by, evacuation.updated_at = audit.actor_of(principal), service.now()
    await _component_changed(
        session, principal, axis, "evacuation_updated", {"name": evacuation.name, "evacuated": body.evacuated}
    )
    out = await _evacuations_out(session, [axis.id])
    await session.commit()
    return next(e for e in out if e.id == str(evacuation.id))


@router.post("/axes/{axis_id}/needs", response_model=schemas.NeedOut, status_code=status.HTTP_201_CREATED)
async def raise_need(principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.NeedIn) -> schemas.NeedOut:
    axis = await _managed(session, principal, axis_id)
    need = Need(
        axis_id=axis.id,
        label=body.label,
        quantity=body.quantity,
        status="raised",
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
        created_at=service.now(),
    )
    session.add(need)
    await session.flush()
    await _component_changed(session, principal, axis, "need_raised", {"label": body.label, "quantity": body.quantity})
    out = _need_out(need)
    await session.commit()
    return out


@router.post("/axes/{axis_id}/needs/{need_id}/met", response_model=schemas.NeedOut)
async def need_met(principal: Reader, session: Session, axis_id: uuid.UUID, need_id: uuid.UUID) -> schemas.NeedOut:
    axis = await _managed(session, principal, axis_id)
    need = await session.scalar(select(Need).where(Need.id == need_id, Need.axis_id == axis.id).with_for_update())
    if need is None:
        raise service.not_found("need_not_found")
    if need.status != "met":
        need.status, need.met_at = "met", service.now()
        await _component_changed(session, principal, axis, "need_met", {"label": need.label})
    out = _need_out(need)
    await session.commit()
    return out


# --- Recommendations and decisions ----------------------------------------------------------------------------------


@router.post("/axes/{axis_id}/directives", response_model=schemas.DirectiveOut, status_code=status.HTTP_201_CREATED)
async def issue(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.DirectiveIn
) -> schemas.DirectiveOut:
    axis = await service.get_axis(session, axis_id, lock=True)
    _require(domain.can_issue(principal, axis.gouvernorat_code))
    if domain.issuer_role(principal) == "committee" and not await crisis_command.any_active(session):
        # The crisis committee writes only while a national crisis is active (0148).
        raise service.conflict("crisis_inactive")
    directive = await service.issue(session, principal, axis, body)
    out = (await service.directives_out(session, [directive], principal, {axis.id: axis}))[0]
    await session.commit()
    return out


@router.post("/directives/{directive_id}/status", response_model=schemas.DirectiveOut)
async def directive_status(
    principal: Reader, session: Session, directive_id: uuid.UUID, body: schemas.DirectiveStatusIn
) -> schemas.DirectiveOut:
    directive = await session.scalar(select(Directive).where(Directive.id == directive_id).with_for_update())
    if directive is None:
        raise service.not_found("directive_not_found")
    axis = await service.get_axis(session, directive.axis_id)
    _open(axis)
    _require(domain.can_update_directive(principal, directive.executor, axis.gouvernorat_code))
    await service.set_directive_status(session, principal, axis, directive, body.status, body.reason)
    out = (await service.directives_out(session, [directive], principal, {axis.id: axis}))[0]
    await session.commit()
    return out


# --- Situation reports ----------------------------------------------------------------------------------------------


@router.post("/axes/{axis_id}/sitreps", response_model=schemas.SitrepOut, status_code=status.HTTP_201_CREATED)
async def draft_sitrep(principal: Reader, session: Session, axis_id: uuid.UUID) -> schemas.SitrepOut:
    axis = await service.get_axis(session, axis_id)
    _open(axis)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    pending = await session.scalar(select(Sitrep).where(Sitrep.axis_id == axis.id, Sitrep.status == "draft"))
    sitrep = pending or await service.draft_sitrep(session, principal, axis)
    out = service.sitrep_out(sitrep)
    await session.commit()
    return out


@router.post("/sitreps/{sitrep_id}/send", response_model=schemas.SitrepOut)
async def send_sitrep(
    principal: Reader, session: Session, sitrep_id: uuid.UUID, body: schemas.SitrepSend
) -> schemas.SitrepOut:
    sitrep = await session.scalar(select(Sitrep).where(Sitrep.id == sitrep_id).with_for_update())
    if sitrep is None:
        raise service.not_found("sitrep_not_found")
    axis = await service.get_axis(session, sitrep.axis_id, lock=True)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    await service.send_sitrep(session, principal, axis, sitrep, body.assessment)
    out = service.sitrep_out(sitrep)
    await session.commit()
    return out


# --- Declaration requests -------------------------------------------------------------------------------------------


async def _requests_out(session: AsyncSession, items: list[DeclarationRequest]) -> list[schemas.RequestOut]:
    names = await service.gouvernorat_names(session)
    areas = await service.geojson(session, DeclarationRequest, [r.id for r in items])
    return [
        schemas.RequestOut(
            id=str(r.id),
            gouvernorat_code=r.gouvernorat_code,
            gouvernorat_name=names.get(r.gouvernorat_code),
            name=r.name,
            kind=r.kind,
            level=r.level,
            facts=r.facts,
            incident_ids=[str(i) for i in r.incident_ids],
            area=areas.get(r.id),
            status=r.status,
            created_by_name=r.created_by_name,
            created_at=r.created_at,
            decided_by_name=r.decided_by_name,
            decided_at=r.decided_at,
            decision_reason=r.decision_reason,
            axis_id=str(r.axis_id) if r.axis_id else None,
        )
        for r in items
    ]


@router.get("/requests", response_model=schemas.RequestList)
async def list_requests(
    principal: Reader,
    session: Session,
    state: Annotated[Literal["pending", "decided"], Query(alias="status")] = "pending",
) -> schemas.RequestList:
    _require(domain.is_room(principal))
    query = select(DeclarationRequest).order_by(DeclarationRequest.created_at.desc()).limit(100)
    query = (
        query.where(DeclarationRequest.status == "pending")
        if state == "pending"
        else query.where(DeclarationRequest.status != "pending")
    )
    return schemas.RequestList(items=await _requests_out(session, list(await session.scalars(query))))


@router.post("/requests", response_model=schemas.RequestOut, status_code=status.HTTP_201_CREATED)
async def create_request(principal: Reader, session: Session, body: schemas.RequestIn) -> schemas.RequestOut:
    _require(domain.is_room_manager(principal) and not principal.is_national and principal.gouvernorat_code is not None)
    request = await service.create_request(session, principal, body)
    out = (await _requests_out(session, [request]))[0]
    await session.commit()
    return out


@router.post("/requests/{request_id}/decide", response_model=schemas.RequestOut)
async def decide_request(
    principal: Reader, session: Session, request_id: uuid.UUID, body: schemas.DecideIn
) -> schemas.RequestOut:
    _require(domain.is_commander(principal))
    request = await session.scalar(
        select(DeclarationRequest).where(DeclarationRequest.id == request_id).with_for_update()
    )
    if request is None:
        raise service.not_found("request_not_found")
    if not body.accept and len(body.reason) < 5:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
    await service.decide_request(session, principal, request, body.accept, body.reason)
    out = (await _requests_out(session, [request]))[0]
    await session.commit()
    return out


# --- Disasters (phase N) ---------------------------------------------------------------------------------------------


@router.get("/disasters/map", response_model=schemas.DisasterMap)
async def disaster_map(
    principal: Reader, session: Session, axis: Annotated[str, Query(max_length=DISASTER_MAP_CEILING * 37)] = ""
) -> schemas.DisasterMap:
    """The disaster view (docs/phase-n/design-n.md §3): the places of the chosen disasters only (their areas,
    interventions, shelters and evacuation zones) and their summed figures, for the rooms, the commander and the
    committees. Row-level security keeps a regional reader to the disasters of their gouvernorat."""
    try:
        axis_ids = [uuid.UUID(part) for part in axis.split(",") if part.strip()]
    except ValueError:
        axis_ids = []
    if not 0 < len(axis_ids) <= await settings.threshold(session, "crisis.disaster_map_max"):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "invalid_selection")
    members: dict[uuid.UUID, Axis] = {}
    for chosen in await session.scalars(select(Axis).where(Axis.id.in_(axis_ids))):
        for member in await service.family(session, chosen):
            members.setdefault(member.id, member)
    ids = list(members)
    areas = await service.geojson(session, Axis, ids)
    return schemas.DisasterMap(
        figures=await service.figures(session, ids),
        areas=[schemas.DisasterArea(id=str(a.id), level=a.level, area=areas.get(a.id)) for a in members.values()],
        incidents=await service.incidents_out(session, ids, principal) if ids else [],
        shelters=await _shelters_out(session, ids),
        evacuations=await _evacuations_out(session, ids),
    )


# --- Command (governor, minister) -----------------------------------------------------------------------------------


@router.get("/command", response_model=schemas.CommandOverview)
async def command(principal: Reader, session: Session) -> schemas.CommandOverview:
    """The governor's and the minister's screen (design §6): the declared axes they see, the state of each
    gouvernorat, the open needs, their own decisions and the last situation reports. The rooms get the same view
    (the commander's national picture)."""
    role: Literal["governor", "minister"] = (
        "minister" if domain.is_minister(principal) or principal.is_national else "governor"
    )
    names = await service.gouvernorat_names(session)
    open_axes = list(await session.scalars(select(Axis).where(Axis.status == "open")))
    tops = await _top_axes(session, "open")
    axes_out = [await _axis_out(session, principal, a, names) for a in tops]
    closed = [
        await _axis_out(session, principal, a, names, children=False) for a in (await _top_axes(session, "closed"))[:10]
    ]
    states: list[schemas.GouvernoratState] = []
    for code in sorted({a.gouvernorat_code for a in open_axes if a.gouvernorat_code is not None}):
        mine = [a for a in open_axes if a.gouvernorat_code == code]
        f = await service.figures(session, [a.id for a in mine])
        states.append(
            schemas.GouvernoratState(
                code=code,
                name=names.get(code, str(code)),
                level=max(a.level for a in mine),
                axes=len(mine),
                incidents_open=f.incidents_open,
                resources=f.resources,
                weight=round(f.incidents_open / f.resources, 2)
                if f.resources
                else (float(f.incidents_open) if f.incidents_open else None),
                deceased=f.deceased,
                evacuated=f.evacuated,
                needs_open=f.needs_open,
            )
        )
    states.sort(key=lambda s: (-(s.level or 0), -(s.weight or 0)))
    ids = [a.id for a in open_axes]
    needs = list(
        await session.scalars(
            select(Need).where(Need.axis_id.in_(ids), Need.status == "raised").order_by(Need.created_at.desc())
        )
    )
    mine_query = select(Directive).where(Directive.axis_id.in_(ids)).order_by(Directive.issued_at.desc()).limit(50)
    if domain.issuer_role(principal):
        mine_query = mine_query.where(Directive.issued_by == audit.actor_of(principal))
    directives = await service.directives_out(
        session, list(await session.scalars(mine_query)), principal, {a.id: a for a in open_axes}
    )
    sitreps = (await _sitreps(session, principal, ids))[:10]
    return schemas.CommandOverview(
        role=role,
        gouvernorat_code=principal.gouvernorat_code,
        totals=await service.figures(session, [a.id for a in tops] + [a.id for a in open_axes if a.parent_id]),
        axes=axes_out,
        gouvernorats=states,
        needs=[_need_out(n) for n in needs],
        directives=directives,
        sitreps=sitreps,
        closed=closed,
    )


@router.get("/boundaries")
async def boundaries(principal: Reader, session: Session, response: Response) -> dict[str, object]:
    """Gouvernorat outlines for the command maps (simplified; reference data)."""
    rows = await session.execute(
        select(
            Gouvernorat.code,
            Gouvernorat.name_ar,
            Gouvernorat.name_fr,
            Gouvernorat.name_en,
            func.ST_AsGeoJSON(func.ST_SimplifyPreserveTopology(Gouvernorat.boundary, 0.005), 5),
        ).where(Gouvernorat.boundary.isnot(None))
    )
    response.headers["Cache-Control"] = CACHE_HEADER
    return {
        "type": "FeatureCollection",
        "features": [
            {
                "type": "Feature",
                "id": code,
                "properties": {"code": code, "name_ar": ar, "name_fr": fr, "name_en": en},
                "geometry": json.loads(g),
            }
            for code, ar, fr, en, g in rows.all()
        ],
    }


# ---------------------------------------------------------------- OS14: people and places exposed (exposure.py)

EXPOSURE = "exposure"
EXPOSURE_AXIS = "idea.exposure"


async def _latest_exposure(session: AsyncSession, axis_ids: list[uuid.UUID]) -> dict[uuid.UUID, AxisEvent]:
    """The latest estimate of each axis."""
    rows = await session.scalars(
        select(AxisEvent)
        .where(AxisEvent.axis_id.in_(axis_ids), AxisEvent.kind == EXPOSURE)
        .order_by(AxisEvent.axis_id, AxisEvent.at.desc(), AxisEvent.id.desc())
        .ext(distinct_on(AxisEvent.axis_id))
    )
    return {e.axis_id: e for e in rows}


async def _area_changed_since(session: AsyncSession, axis_ids: list[uuid.UUID], since: Any) -> bool:
    later = await session.scalar(
        select(func.count())
        .select_from(AxisEvent)
        .where(
            AxisEvent.axis_id.in_(axis_ids),
            AxisEvent.kind == "updated",
            AxisEvent.at > since,
            AxisEvent.payload.has_key("area"),
        )
    )
    return bool(later)


def _exposure_out(axis: Axis, event: AxisEvent, principal: Principal, *, stale: bool = False) -> schemas.ExposureOut:
    p = event.payload
    return schemas.ExposureOut(
        axis_id=axis.id,
        axis_number=axis.number,
        axis_name=axis.name,
        kind=axis.kind,
        ring_m=p["ring_m"],
        core_km2=p["core_km2"],
        area_km2=p["area_km2"],
        population=p["population"],
        delegations=p["delegations"],
        groups=p["groups"],
        lines=p["lines"],
        brief=p["brief"],
        sources=p["sources"],
        ring=p.get("ring"),
        computed_at=p["computed_at"],
        computed_by=event.actor_name if domain.is_room(principal) else None,
        stale=stale,
    )


async def estimate_exposure(session: AsyncSession, principal: Principal, axis: Axis, ring_m: int | None) -> AxisEvent:
    """Computes and records the estimate of the axis (its sub-axes included); 409 when no area is drawn."""
    members = await service.family(session, axis)
    if ring_m is None:
        last = (await _latest_exposure(session, [axis.id])).get(axis.id)
        ring_m = int(last.payload["ring_m"]) if last else exposure.DEFAULT_RING.get(axis.kind, 500)
    result = await exposure.compute(session, [m.id for m in members], ring_m, service.now())
    if result is None:
        raise service.conflict("axis_no_area")
    await service.add_event(session, axis.id, principal, EXPOSURE, result)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.exposure_estimated",
        target=str(axis.id),
        details={"number": axis.number, **result["brief"]},
        gouvernorats=await service.codes_of(session, axis),
    )
    await session.flush()
    return (await _latest_exposure(session, [axis.id]))[axis.id]


@router.get("/axes/{axis_id}/exposure", response_model=schemas.ExposureState)
async def get_exposure(principal: Reader, session: Session, axis_id: uuid.UUID) -> schemas.ExposureState:
    axis = await service.get_axis(session, axis_id)
    members = await service.family(session, axis)
    last = (await _latest_exposure(session, [axis.id])).get(axis.id)
    has_area = any(m.area is not None for m in members)
    stale = bool(last) and await _area_changed_since(session, [m.id for m in members], last.at if last else None)
    return schemas.ExposureState(
        estimate=_exposure_out(axis, last, principal, stale=stale) if last else None,
        default_ring_m=exposure.DEFAULT_RING.get(axis.kind, 500),
        rings=list(exposure.RINGS),
        can_compute=axis.status == "open" and domain.can_manage_axis(principal, axis.gouvernorat_code),
        has_area=has_area,
    )


@router.post("/axes/{axis_id}/exposure", response_model=schemas.ExposureOut)
async def compute_exposure(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: schemas.ExposureIn
) -> schemas.ExposureOut:
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    _require(domain.can_manage_axis(principal, axis.gouvernorat_code))
    event = await estimate_exposure(session, principal, axis, body.ring_m)
    out = _exposure_out(axis, event, principal)
    await session.commit()
    return out


@router.get("/exposure/map", response_model=schemas.ExposureMap)
async def exposure_map(principal: Reader, session: Session) -> schemas.ExposureMap:
    """The latest estimate of each open top axis the caller sees (the optional layer of the interactive map)."""
    axes = await _top_axes(session, "open")
    latest = await _latest_exposure(session, [a.id for a in axes])
    return schemas.ExposureMap(items=[_exposure_out(a, latest[a.id], principal) for a in axes if a.id in latest])


# --- The bodies a directive reaches (0148) --------------------------------------------------------------------------


@router.post("/directives/{directive_id}/bodies/{body_id}/status", response_model=schemas.DirectiveOut)
async def directive_body_status(
    principal: Reader,
    session: Session,
    directive_id: uuid.UUID,
    body_id: uuid.UUID,
    body: schemas.TargetStatusIn,
) -> schemas.DirectiveOut:
    """The room records a contacted body's receipt or execution after its call; the directive itself never changes."""
    directive = await session.scalar(select(Directive).where(Directive.id == directive_id).with_for_update())
    if directive is None:
        raise service.not_found("directive_not_found")
    axis = await service.get_axis(session, directive.axis_id)
    _require(domain.can_record_bodies(principal, axis.gouvernorat_code))
    await targets.record(session, principal, axis, directive, body_id, body)
    out = (await service.directives_out(session, [directive], principal, {axis.id: axis}))[0]
    await session.commit()
    return out


@router.get("/bodies/{body_id}/directives", response_model=schemas.DirectiveList)
async def body_directives(
    principal: Reader,
    session: Session,
    body_id: uuid.UUID,
    axis_id: uuid.UUID | None = None,
) -> schemas.DirectiveList:
    """What one body is given, filtered by the server: the directives for all the bodies and those that list it, with
    its own receipt only. The room reads it to the body on the phone."""
    partner = await session.get(Body, body_id)
    query = select(Directive).where(targets.for_body(body_id, partner.gouvernorat_code if partner else None))
    if axis_id is not None:
        query = query.where(Directive.axis_id == axis_id)
    directives = list(await session.scalars(query.order_by(Directive.issued_at.desc()).limit(200)))
    axes = {a.id: a for a in await session.scalars(select(Axis).where(Axis.id.in_({d.axis_id for d in directives})))}
    items = await service.directives_out(session, directives, principal, axes, only_body=body_id)
    return schemas.DirectiveList(items=items)


# --- After the crisis (0149): lessons learned and recommendations ---------------------------------------------------


def _can_follow_lessons(principal: Principal, axis: Axis) -> bool:
    return domain.can_manage_axis(principal, axis.gouvernorat_code) or domain.is_crisis_committee(principal)


@router.get("/axes/{axis_id}/lessons", response_model=list[lessons.AxisLessonOut])
async def axis_lessons(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
    dropped: bool = False,
) -> list[lessons.AxisLessonOut]:
    axis = await service.get_axis(session, axis_id)
    return [lessons.out(r) for r in await lessons.listing(session, axis, q, dropped)]


@router.get("/axes/{axis_id}/lessons/export")
async def export_axis_lessons(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    q: Annotated[str | None, Query(max_length=100)] = None,
    dropped: bool = False,
) -> Response:
    axis = await service.get_axis(session, axis_id)
    rows = await lessons.listing(session, axis, q, dropped)
    return table_export.respond(lessons.book(rows), format, "crisis-lessons")


@router.post("/axes/{axis_id}/lessons", response_model=lessons.AxisLessonOut, status_code=status.HTTP_201_CREATED)
async def add_axis_lesson(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: lessons.AxisLessonIn
) -> lessons.AxisLessonOut:
    axis = await service.get_axis(session, axis_id)
    _require(_can_follow_lessons(principal, axis))
    out = lessons.out(await lessons.add(session, principal, axis, body))
    await session.commit()
    return out


@router.patch("/lessons/{lesson_id}", response_model=lessons.AxisLessonOut)
async def edit_axis_lesson(
    principal: Reader, session: Session, lesson_id: uuid.UUID, body: lessons.AxisLessonPatch
) -> lessons.AxisLessonOut:
    row = await lessons.get(session, lesson_id)
    _require(_can_follow_lessons(principal, await service.get_axis(session, row.axis_id)))
    out = lessons.out(await lessons.edit(session, principal, row, body))
    await session.commit()
    return out


@router.post("/lessons/{lesson_id}/drop", response_model=lessons.AxisLessonOut)
async def drop_axis_lesson(
    principal: Reader, session: Session, lesson_id: uuid.UUID, body: lessons.AxisLessonDropIn
) -> lessons.AxisLessonOut:
    row = await lessons.get(session, lesson_id)
    _require(_can_follow_lessons(principal, await service.get_axis(session, row.axis_id)))
    out = lessons.out(await lessons.drop(session, principal, row, body.reason))
    await session.commit()
    return out


@router.post("/axes/{axis_id}/lessons/deposit", response_model=lessons.AxisLessonsDepositOut)
async def deposit_axis_lessons(
    principal: Reader, session: Session, axis_id: uuid.UUID
) -> lessons.AxisLessonsDepositOut:
    """The lessons into the national memory draft of the closed axis (its review follows as usual)."""
    axis = await service.get_axis(session, axis_id)
    _require(_can_follow_lessons(principal, axis))
    out = await lessons.deposit(session, principal, axis)
    await session.commit()
    return out


# --- The partner bodies' seats in the crisis committee (0156) -------------------------------------------------------


async def _seats_state(
    session: AsyncSession, principal: Principal, axis: Axis, items: list[seats.SeatOut]
) -> seats.SeatsOut:
    return seats.SeatsOut(
        crisis_active=await seats.crisis_active(session, axis),
        auto_attach=axis.auto_attach,
        auto_route=axis.auto_route,
        can_manage=seats.can_manage(principal, axis) and axis.status == "open",
        can_record=seats.can_record(principal, axis) and axis.status == "open",
        items=items,
        presets=list(seats.PRESETS),
    )


@router.get("/axes/{axis_id}/seats", response_model=seats.SeatsOut)
async def axis_seats(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
    frozen: bool = False,
) -> seats.SeatsOut:
    axis = await service.get_axis(session, axis_id)
    items = await seats.seats_out(session, await seats.listing(session, axis, q, frozen))
    return await _seats_state(session, principal, axis, items)


@router.get("/axes/{axis_id}/seats/export")
async def export_axis_seats(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    q: Annotated[str | None, Query(max_length=100)] = None,
    frozen: bool = False,
) -> Response:
    axis = await service.get_axis(session, axis_id)
    items = await seats.seats_out(session, await seats.listing(session, axis, q, frozen))
    return table_export.respond(seats.seats_book(items), format, "crisis-seats")


@router.post("/axes/{axis_id}/seats", response_model=seats.SeatOut, status_code=status.HTTP_201_CREATED)
async def open_seat(principal: Reader, session: Session, axis_id: uuid.UUID, body: seats.SeatIn) -> seats.SeatOut:
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    _require(seats.can_manage(principal, axis))
    row = await seats.add(session, principal, axis, body)
    (out,) = await seats.seats_out(session, [row])
    await service.notify(session, "updated", axis, await service.codes_of(session, axis))
    await session.commit()
    return out


@router.patch("/seats/{seat_id}", response_model=seats.SeatOut)
async def edit_seat(principal: Reader, session: Session, seat_id: uuid.UUID, body: seats.SeatPatch) -> seats.SeatOut:
    row = await seats.get(session, seat_id, lock=True)
    axis = await service.get_axis(session, row.axis_id)
    _open(axis)
    _require(seats.can_manage(principal, axis))
    row = await seats.edit(session, principal, row, body)
    (out,) = await seats.seats_out(session, [row])
    await session.commit()
    return out


@router.post("/seats/{seat_id}/freeze", response_model=seats.SeatOut)
async def freeze_seat(
    principal: Reader, session: Session, seat_id: uuid.UUID, body: seats.SeatFreezeIn
) -> seats.SeatOut:
    """A seat whose role is over: frozen with its reason, never deleted; its updates stay."""
    row = await seats.get(session, seat_id, lock=True)
    axis = await service.get_axis(session, row.axis_id)
    _open(axis)
    _require(seats.can_manage(principal, axis))
    row = await seats.freeze(session, principal, row, body.reason)
    (out,) = await seats.seats_out(session, [row])
    await session.commit()
    return out


@router.put("/axes/{axis_id}/auto-attach", response_model=seats.SeatsOut)
async def set_auto_attach(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: seats.AutoAttachIn
) -> seats.SeatsOut:
    """The switch of the automatic attachment (off by default) and how routed interventions reach the seats."""
    axis = await service.get_axis(session, axis_id, lock=True)
    _open(axis)
    _require(seats.can_manage(principal, axis))
    await seats.set_auto(session, principal, axis, body)
    items = await seats.seats_out(session, await seats.listing(session, axis, None, False))
    out = await _seats_state(session, principal, axis, items)
    await session.commit()
    return out


@router.get("/axes/{axis_id}/seat-updates", response_model=list[seats.SeatUpdateOut])
async def axis_seat_updates(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
    seat_id: uuid.UUID | None = None,
) -> list[seats.SeatUpdateOut]:
    axis = await service.get_axis(session, axis_id)
    return await seats.updates(session, axis.id, q=q, archived=archived, seat_id=seat_id)


@router.get("/axes/{axis_id}/seat-updates/export")
async def export_axis_seat_updates(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
    seat_id: uuid.UUID | None = None,
) -> Response:
    axis = await service.get_axis(session, axis_id)
    items = await seats.updates(session, axis.id, q=q, archived=archived, seat_id=seat_id)
    return table_export.respond(seats.updates_book(items), format, "crisis-seat-updates")


@router.post("/seats/{seat_id}/updates", response_model=seats.SeatUpdateOut, status_code=status.HTTP_201_CREATED)
async def record_seat_update(
    principal: Reader, session: Session, seat_id: uuid.UUID, body: seats.SeatUpdateIn
) -> seats.SeatUpdateOut:
    """The room records the update of a body reached by phone or radio (a member writes its own from its window)."""
    row = await seats.get(session, seat_id)
    axis = await service.get_axis(session, row.axis_id)
    _open(axis)
    _require(seats.can_record(principal, axis))
    channel = body.channel if body.channel != "system" else "phone"
    update = await seats.post_update(session, principal, row, body, channel)
    (out,) = [u for u in await seats.updates(session, axis.id, seat_id=row.id) if u.id == str(update.id)]
    await session.commit()
    return out


@router.post("/seat-updates/{update_id}/archive", response_model=seats.SeatUpdateOut)
async def archive_seat_update(
    principal: Reader, session: Session, update_id: uuid.UUID, body: seats.SeatArchiveIn
) -> seats.SeatUpdateOut:
    row = await seats.get_update(session, update_id)
    axis = await service.get_axis(session, row.axis_id)
    _open(axis)
    _require(seats.can_manage(principal, axis))
    await seats.archive_update(session, principal, row, body.reason)
    (out,) = [
        u for u in await seats.updates(session, axis.id, archived=True, seat_id=row.seat_id) if u.id == str(row.id)
    ]
    await session.commit()
    return out


@router.get("/axes/{axis_id}/seat-routings", response_model=list[seats.RoutingOut])
async def axis_seat_routings(
    principal: Reader, session: Session, axis_id: uuid.UUID, seat_id: uuid.UUID | None = None
) -> list[seats.RoutingOut]:
    axis = await service.get_axis(session, axis_id)
    return await seats.routings(session, axis.id, seat_id=seat_id)


@router.get("/axes/{axis_id}/seat-routings/export")
async def export_axis_seat_routings(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    seat_id: uuid.UUID | None = None,
) -> Response:
    axis = await service.get_axis(session, axis_id)
    items = await seats.routings(session, axis.id, seat_id=seat_id)
    return table_export.respond(seats.routings_book(items), format, "crisis-seat-routings")


# --- A closed axis, a national memory for the partner bodies (Yamen 2026-12-04, 0157) --------------------------------


@router.get("/axes/{axis_id}/shares", response_model=list[memory_share.AxisShareOut])
async def axis_shares(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
    withdrawn: bool = False,
) -> list[memory_share.AxisShareOut]:
    _require(domain.is_room(principal))
    axis = await service.get_axis(session, axis_id)
    return await memory_share.listing(session, axis, q, withdrawn)


@router.get("/axes/{axis_id}/shares/export")
async def export_axis_shares(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    q: Annotated[str | None, Query(max_length=100)] = None,
    withdrawn: bool = False,
) -> Response:
    _require(domain.is_room(principal))
    axis = await service.get_axis(session, axis_id)
    rows = await memory_share.listing(session, axis, q, withdrawn)
    return table_export.respond(memory_share.shares_book(rows), format, "crisis-axis-shares")


@router.post("/axes/{axis_id}/shares", response_model=memory_share.AxisShareOut, status_code=status.HTTP_201_CREATED)
async def share_axis(
    principal: Reader, session: Session, axis_id: uuid.UUID, body: memory_share.AxisShareIn
) -> memory_share.AxisShareOut:
    """The commander opens a closed axis to the body that asked (or to all the bodies), read-only."""
    _require(domain.is_commander(principal))
    axis = await service.get_axis(session, axis_id, lock=True)
    out = await memory_share.share(session, principal, axis, body)
    await session.commit()
    return out


@router.post("/axes/{axis_id}/shares/{share_id}/withdraw", response_model=memory_share.AxisShareOut)
async def withdraw_axis_share(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    share_id: uuid.UUID,
    body: memory_share.AxisShareWithdrawIn,
) -> memory_share.AxisShareOut:
    _require(domain.is_commander(principal))
    axis = await service.get_axis(session, axis_id)
    out = await memory_share.withdraw(session, principal, axis, share_id, body.reason)
    await session.commit()
    return out


# --- The summary of a crisis, exported on demand (Yamen 2026-12-04) ---------------------------------------------------


@router.get("/axes/{axis_id}/summary/export")
async def export_axis_summary(
    principal: Reader,
    session: Session,
    axis_id: uuid.UUID,
    format: table_export.Format = "pdf",
    lang: Literal["ar", "fr", "en"] = "ar",
) -> Response:
    """The crisis summary (card, closing record, figures, decisions, lessons, timeline) through the reports engine;
    open or closed, read-only, audited."""
    from app.modules.analytics import documents

    axis = await service.get_axis(session, axis_id)
    content = await summary.content(session, axis, lang)
    data = documents.render(content, format)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.summary_exported",
        target=f"axis:{axis.id}",
        details={"format": format, "lang": lang, "number": axis.number},
    )
    await session.commit()
    return table_export.response(data, format, f"crisis-summary-{axis.number}")
