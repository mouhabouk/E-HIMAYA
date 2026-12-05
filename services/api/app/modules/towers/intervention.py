"""Report 19 (ب3): a watch tower's suggestion opens an intervention, not only an alert to the citizens.

The room opens it from the suggestion (in the alert centre or the live notice): a report written down by the room at
the estimated place (the crossing of two towers, or the middle of one tower's view) with the tower's frame, grouped at
once into a new intervention, or into one already open nearby that the room names. The suggestion keeps the report
and the intervention it opened; a second press answers with them instead of opening another.
"""

import uuid
from typing import Any

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import Action
from app.core.db import as_system
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.ops import schemas as ops_schemas
from app.modules.ops import scope
from app.modules.ops import service as incidents
from app.modules.reports import intake
from app.modules.reports.domain import Category
from app.modules.reports.models import Media, Report
from app.modules.reports.schemas import LocationIn, RoomReportIn
from app.modules.towers import domain
from app.modules.towers.models import CameraTower
from app.modules.weather.models import AlertSuggestion
from app.modules.weather.service import ACTIVE_STATUSES


class FromTowerIn(BaseModel):
    """``incident_id``: an intervention already open nearby to join (after 409 possible_duplicate);
    ``override_reason``: why a new one is opened next to it anyway."""

    incident_id: uuid.UUID | None = None
    override_reason: str | None = None


class FromTowerOut(BaseModel):
    report_id: uuid.UUID
    incident_id: uuid.UUID
    created: bool


def _text(evidence: dict[str, Any], estimate: dict[str, Any]) -> str:
    what = "نارًا" if evidence.get("label") == "fire" else "دخانًا"
    where = (
        f"تقاطع رؤية البرجين {' و'.join(str(t) for t in estimate.get('towers') or [])}"
        if estimate.get("method") == "cross"
        else "منتصف مجال رؤية البرج"
    )
    return (
        f"رصد برج المراقبة «{evidence.get('tower_name') or evidence.get('tower_code')}» {what} "
        f"(ثقة {round(float(evidence.get('confidence') or 0) * 100)}%). الموقع تقديري: {where}، "
        f"في دائرة نصف قطرها نحو {estimate.get('radius_m')} م."
    )


async def open_intervention(
    session: AsyncSession, principal: Principal, suggestion_id: uuid.UUID, body: FromTowerIn
) -> FromTowerOut:
    suggestion = await session.get(AlertSuggestion, suggestion_id, with_for_update=True)
    evidence = dict(suggestion.evidence or {}) if suggestion is not None else {}
    if suggestion is None or evidence.get("source") != "tower":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if evidence.get("incident_id"):
        return FromTowerOut(
            report_id=uuid.UUID(evidence["report_id"]), incident_id=uuid.UUID(evidence["incident_id"]), created=False
        )
    if suggestion.status not in ACTIVE_STATUSES:
        raise HTTPException(status.HTTP_409_CONFLICT, "suggestion_closed")
    estimate = evidence.get("estimate")
    if not estimate:
        async with as_system(session):
            tower = await session.get(CameraTower, uuid.UUID(evidence["tower_id"]))
        if tower is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
        estimate = domain.bearing_estimate(tower.lat, tower.lon, tower.bearing_deg, tower.fov_deg, tower.range_m)
    room = RoomReportIn(
        category=Category.FIRE,
        location=LocationIn(
            lat=float(estimate["lat"]), lon=float(estimate["lon"]), accuracy_m=float(estimate["radius_m"])
        ),
        channel="other",
        text=_text(evidence, estimate),
    )
    report_id = await intake.create(session, principal, room)
    report = await session.get(Report, report_id, with_for_update=True)
    assert report is not None
    if evidence.get("media_id"):
        async with as_system(session):
            media = await session.get(Media, uuid.UUID(evidence["media_id"]))
            if media is not None and media.report_id is None:
                media.report_id = report.id
    await scope.check(session, principal, Action.REPORT_LINK, await scope.report_ctx(session, report))
    link = (
        ops_schemas.IncidentLinkIn(action="link", incident_id=body.incident_id)
        if body.incident_id is not None
        else ops_schemas.IncidentLinkIn(action="new", override_reason=body.override_reason)
    )
    actor = audit.actor_of(principal)
    await incidents.link(session, principal, report, link, actor)
    assert report.incident_id is not None
    suggestion.evidence = {
        **evidence,
        "estimate": estimate,
        "report_id": str(report.id),
        "incident_id": str(report.incident_id),
    }
    await audit.record(
        session,
        actor=actor,
        action="tower.open_intervention",
        target=f"weather_suggestion:{suggestion.id}",
        reason=body.override_reason,
        details={"report_id": str(report.id), "incident_id": str(report.incident_id), "method": estimate.get("method")},
        gouvernorats=await incidents.all_gouvernorats(session, report.incident_id),
    )
    await session.flush()
    return FromTowerOut(report_id=report.id, incident_id=report.incident_id, created=True)
