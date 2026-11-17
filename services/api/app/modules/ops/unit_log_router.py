"""Routes of the unit activity log (OS12): read in the mission and in the crisis axis, printed, reminded by the room,
completed and confirmed by the leader from the staff app (``unit_log`` for the rules)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import Action
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.crisis import service as crisis
from app.modules.crisis.router import Reader as AxisReader
from app.modules.ops import crew, scope, unit_log, unit_log_print
from app.modules.ops import service as incidents
from app.modules.ops.models import StaffDevice
from app.modules.reports.staff_router import READ_ROLES, WRITE_ROLES

router = APIRouter(prefix="/api/v1/staff", tags=["incidents"])
crew_router = APIRouter(prefix="/api/v1/crew", tags=["crew"])

Session = Annotated[AsyncSession, Depends(get_session)]
StaffReader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]
Writer = Annotated[Principal, Depends(require_roles(*WRITE_ROLES))]
Leader = Annotated[Principal, Depends(require_roles(Role.TEAM_LEADER))]
DeviceId = Annotated[uuid.UUID | None, Header(alias="X-Staff-Device")]
Format = Annotated[str, Query(pattern="^(pdf|html)$")]


async def _device(principal: Leader, session: Session, device_id: DeviceId = None) -> StaffDevice:
    return await crew.current_device(session, principal, device_id)


Device = Annotated[StaffDevice, Depends(_device)]


async def _audit(
    session: AsyncSession, principal: Principal, action: str, incident_id: uuid.UUID, **details: str
) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=action,
        target=f"incident:{incident_id}",
        details=details or None,
        gouvernorats=await incidents.all_gouvernorats(session, incident_id),
    )


def _printed(page: str, format: str, name: str) -> Response:
    if format == "html":
        return Response(page, media_type="text/html; charset=utf-8")
    return Response(
        unit_log_print.render_pdf(page),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{name}.pdf"'},
    )


# ---------------------------------------------------------------- the room: in the mission


@router.get("/incidents/{incident_id}/unit-logs", response_model=list[unit_log.Summary])
async def incident_logs(principal: StaffReader, session: Session, incident_id: uuid.UUID) -> list[unit_log.Summary]:
    """One line per unit that sent a vehicle: its leader, its vehicles, the state of its sheet."""
    await incidents.get_in_scope(session, principal, incident_id)
    out = []
    for unit_id in await unit_log.units_of(session, incident_id):
        out.append(await unit_log.summary(session, await unit_log.gather(session, incident_id, unit_id)))
    return out


@router.get("/incidents/{incident_id}/unit-logs/{unit_id}", response_model=unit_log.Sheet)
async def incident_log(
    principal: StaffReader, session: Session, incident_id: uuid.UUID, unit_id: uuid.UUID
) -> unit_log.Sheet:
    await incidents.get_in_scope(session, principal, incident_id)
    return await unit_log.sheet(session, await unit_log.gather(session, incident_id, unit_id))


@router.get(
    "/incidents/{incident_id}/unit-logs/{unit_id}/print",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}, "text/html": {}}}},
)
async def incident_log_print(
    principal: StaffReader, session: Session, incident_id: uuid.UUID, unit_id: uuid.UUID, format: Format = "pdf"
) -> Response:
    await incidents.get_in_scope(session, principal, incident_id)
    sheet = await unit_log.sheet(session, await unit_log.gather(session, incident_id, unit_id))
    await _audit(session, principal, "unit_log.print", incident_id, unit_id=str(unit_id))
    await session.commit()
    return _printed(unit_log_print.render_html([sheet]), format, f"unit-log-{sheet.incident_number}")


@router.post("/incidents/{incident_id}/unit-logs/{unit_id}/remind", response_model=unit_log.Summary)
async def incident_log_remind(
    principal: Writer, session: Session, incident_id: uuid.UUID, unit_id: uuid.UUID
) -> unit_log.Summary:
    """Ring the leader's phone to review and confirm the sheet (the room never confirms in the leader's place)."""
    incident = await incidents.get_in_scope(session, principal, incident_id)
    await scope.check_incident(session, principal, incident, Action.ASSIGNMENT_STATUS)
    g = await unit_log.gather(session, incident_id, unit_id)
    rang = await unit_log.remind(session, g, audit.name_of(principal))
    await _audit(session, principal, "unit_log.remind", incident_id, unit_id=str(unit_id), push=str(rang).lower())
    out = await unit_log.summary(session, g)
    await session.commit()
    return out


# ---------------------------------------------------------------- the room: in the crisis axis


async def _axis_sheets(
    session: AsyncSession, principal: Principal, axis_id: uuid.UUID, incident_id: uuid.UUID | None
) -> tuple[str, list[unit_log.Gathered]]:
    axis = await crisis.get_axis(session, axis_id)
    ids = await crisis.attached_ids(session, [a.id for a in await crisis.family(session, axis)])
    if incident_id is not None:
        if incident_id not in ids:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "incident_not_found")
        ids = [incident_id]
    out = []
    for i in ids:
        try:
            await incidents.get_in_scope(session, principal, i)
        except HTTPException:
            continue
        for unit_id in await unit_log.units_of(session, i):
            out.append(await unit_log.gather(session, i, unit_id))
    return axis.name, out


@router.get("/crisis/axes/{axis_id}/unit-logs", response_model=list[unit_log.Summary])
async def axis_logs(
    principal: AxisReader, session: Session, axis_id: uuid.UUID, incident_id: uuid.UUID | None = None
) -> list[unit_log.Summary]:
    """The sheets of every unit, for each intervention attached to the axis (its sub-axes too)."""
    _, found = await _axis_sheets(session, principal, axis_id, incident_id)
    return [await unit_log.summary(session, g) for g in found]


@router.get(
    "/crisis/axes/{axis_id}/unit-logs/print",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}, "text/html": {}}}},
)
async def axis_logs_print(
    principal: AxisReader,
    session: Session,
    axis_id: uuid.UUID,
    incident_id: uuid.UUID | None = None,
    format: Format = "pdf",
) -> Response:
    """One file for the official report: a cover with the units and the timeline of all of them, then each sheet
    (an unconfirmed sheet says so on its page)."""
    name, found = await _axis_sheets(session, principal, axis_id, incident_id)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unit_log_not_found")
    sheets = [await unit_log.sheet(session, g) for g in found]
    title = sheets[0].incident_title if incident_id is not None else "كل عمليات المحور"
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="unit_log.print_axis",
        target=f"axis:{axis_id}",
        details={"sheets": len(sheets)},
    )
    await session.commit()
    return _printed(
        unit_log_print.render_html(sheets, unit_log_print.cover_html(name, title, sheets)), format, "unit-logs"
    )


# ---------------------------------------------------------------- the leader: in the staff app


@crew_router.get("/missions/{assignment_id}/unit-log", response_model=unit_log.Sheet)
async def my_log(principal: Leader, session: Session, _device: Device, assignment_id: uuid.UUID) -> unit_log.Sheet:
    """The sheet of the unit of this mission, with what the leader may do on it."""
    g = await unit_log.of_assignment(session, principal, assignment_id)
    return await unit_log.sheet(session, g, principal.subject)


@crew_router.post("/missions/{assignment_id}/unit-log/lines", response_model=unit_log.Sheet)
async def my_log_line(
    principal: Leader, session: Session, _device: Device, assignment_id: uuid.UUID, body: unit_log.LineIn
) -> unit_log.Sheet:
    g = await unit_log.of_assignment(session, principal, assignment_id)
    if await unit_log.add_line(session, principal, g, body):
        await _audit(session, principal, "unit_log.line", g.incident.id, unit_id=str(g.unit.id), kind=body.kind)
    await session.commit()
    again = await unit_log.of_assignment(session, principal, assignment_id)
    return await unit_log.sheet(session, again, principal.subject)


@crew_router.post("/missions/{assignment_id}/unit-log/confirm", response_model=unit_log.Sheet)
async def my_log_confirm(
    principal: Leader, session: Session, device: Device, assignment_id: uuid.UUID, body: unit_log.ConfirmIn
) -> unit_log.Sheet:
    """The leader confirms and signs: the sheet is frozen, the room and the axis see it confirmed."""
    g = await unit_log.of_assignment(session, principal, assignment_id)
    if await unit_log.confirm(session, principal, g, body, device):
        assert g.row is not None and g.row.digest is not None
        await _audit(session, principal, "unit_log.confirm", g.incident.id, unit_id=str(g.unit.id), digest=g.row.digest)
    await session.commit()
    again = await unit_log.of_assignment(session, principal, assignment_id)
    return await unit_log.sheet(session, again, principal.subject)


@crew_router.get(
    "/missions/{assignment_id}/unit-log/print",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}}}},
)
async def my_log_print(principal: Leader, session: Session, _device: Device, assignment_id: uuid.UUID) -> Response:
    g = await unit_log.of_assignment(session, principal, assignment_id)
    sheet = await unit_log.sheet(session, g)
    await _audit(session, principal, "unit_log.print", g.incident.id, unit_id=str(g.unit.id))
    await session.commit()
    return _printed(unit_log_print.render_html([sheet]), "pdf", f"unit-log-{sheet.incident_number}")
