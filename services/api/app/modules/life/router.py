"""The life of a report («حياة البلاغ», OS25, Yamen 2026-11-19), read only:

* ``GET /api/v1/staff/life/incidents/{incident_id}``: the report's line, its units' and its informed bodies' lines.
* ``GET /api/v1/staff/life/incidents?ids=...``: the report's line of each incident of a list (the incidents list).
* ``GET /api/v1/staff/life/incidents/{incident_id}/export``: the stages log in CSV, Excel or PDF.
* ``GET /api/v1/crew/missions/{assignment_id}/life``: the team leader's phone, the report's line and the team's own.

The idea ``report_life`` (the tabs ``incidents.life*`` and ``field_missions.report_life``) lets the system
administrator hide it for some or stop it for everyone; the routes are then refused and the screens leave it out.
Nothing is written: a time is corrected through the mission record, which the closing of the incident locks
(closed/rules.py).
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import as_system, get_session
from app.core.security import Principal, Role, require_roles
from app.modules.features import service as features
from app.modules.life import schemas, service
from app.modules.ops import crew
from app.modules.ops import service as incidents
from app.modules.ops.models import Assignment, Incident
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff/life", tags=["staff", "life"])
crew_router = APIRouter(prefix="/api/v1/crew/missions", tags=["crew", "life"])

Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]
Leader = Annotated[Principal, Depends(require_roles(Role.TEAM_LEADER))]
DeviceId = Annotated[uuid.UUID | None, Header(alias="X-Staff-Device")]
MAX_IDS = 100


async def _parts(principal: Principal) -> tuple[bool, bool]:
    """The units' and the bodies' lines, unless hidden from the caller (the bodies follow the contact system too)."""
    units = await features.visible(principal, "incidents.life_units")
    bodies = await features.visible(principal, "incidents.life_partners") and await features.visible(
        principal, "liaison"
    )
    return units, bodies


async def _life(session: AsyncSession, principal: Principal, incident: Incident) -> schemas.IncidentLife:
    units, bodies = await _parts(principal)
    out = await service.life(session, incident, with_partners=bodies)
    if not units:
        out.units = []
    return out


@router.get("/incidents", response_model=list[schemas.LifeLine])
async def list_lines(
    principal: Reader, session: Session, ids: Annotated[str, Query(max_length=MAX_IDS * 37)]
) -> list[schemas.LifeLine]:
    """The report's line of each incident asked (those out of the caller's scope are left out)."""
    try:
        wanted = list(dict.fromkeys(uuid.UUID(x) for x in ids.split(",") if x.strip()))
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_ids") from exc
    if len(wanted) > MAX_IDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "too_many_ids")
    found: list[Incident] = []
    for iid in wanted:
        try:
            found.append(await incidents.get_in_scope(session, principal, iid))
        except HTTPException as exc:
            if exc.status_code not in (status.HTTP_403_FORBIDDEN, status.HTTP_404_NOT_FOUND):
                raise
    return await service.lines(session, found)


@router.get("/incidents/{incident_id}", response_model=schemas.IncidentLife)
async def get_life(principal: Reader, session: Session, incident_id: uuid.UUID) -> schemas.IncidentLife:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    return await _life(session, principal, incident)


@router.get("/incidents/{incident_id}/export")
async def export_life(
    principal: Reader, session: Session, incident_id: uuid.UUID, format: table_export.Format = "csv"
) -> Response:
    """The stages log: every stage reached, its time, who it concerns, the note and who gave the time."""
    incident = await incidents.get_in_scope(session, principal, incident_id)
    data = await _life(session, principal, incident)
    title = f"سجل مراحل البلاغ · {incident.title or incident.category}"
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    book = table_export.single(title, service.LOG_HEAD, service.log_rows(data), "حياة البلاغ")
    return table_export.respond(book, format, f"report-life-{str(incident.id)[:8]}-{stamp}")


@crew_router.get("/{assignment_id}/life", response_model=schemas.IncidentLife)
async def crew_life(
    principal: Leader, session: Session, assignment_id: uuid.UUID, device_id: DeviceId = None
) -> schemas.IncidentLife:
    """The report's line and the team's own: the leader sees whether a unit arrived first or the fire is under
    control. The other units and the bodies stay with the room."""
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
        return await service.life(session, incident, with_partners=False, only_unit=assignment.id)
