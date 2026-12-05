"""Dashboard endpoints of the daily fire readiness level (OS13, docs/phase-os13/design-os13.md).

The proposals of the day (the card of the decision window and the tab «مستوى التأهب للحرائق» of the weather page),
the zones as a layer of the interactive map, a zone's detail, and the decision: accept, edit a zone's level with a
reason, or refuse with a reason. Proposals are scoped by gouvernorat (row level security); zones and history are
national reference data. Hidden by the system administrator (feature ``fire_readiness``), every route answers 403.
"""

import json
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field, model_validator
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.events import emit
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.reports.staff_router import READ_ROLES
from app.modules.weather import readiness
from app.modules.weather import readiness_service as svc
from app.modules.weather.models import FireReadiness, FireZone

router = APIRouter(prefix="/api/v1/staff/fire-readiness", tags=["staff", "weather"])
Session = Annotated[AsyncSession, Depends(get_session)]
DECIDE_ROLES = (Role.OPS_MANAGER, Role.LOCAL_COMMITTEE, Role.CENTRAL_COMMITTEE)
Reader = Annotated[
    Principal, Depends(require_roles(*READ_ROLES, *DECIDE_ROLES, Role.GOVERNOR, Role.MINISTER, Role.SYSADMIN))
]
Decider = Annotated[Principal, Depends(require_roles(*DECIDE_ROLES))]
HISTORY_DAYS = 30
Lang = Literal["ar", "fr", "en"]


class ZoneOut(BaseModel):
    delegation_id: int
    name: dict[str, str]
    forest_km2: float
    levels: list[int | None]
    fwi: list[float | None]
    rank: list[int | None]
    why: list[str | None]
    percentiles: dict[str, float] | None = None
    history_simulated: bool = False
    # OS23: the 3-month SPI of the zone and, for each day, whether the drought raised its level.
    spi3: float | None = None
    drought: list[bool] | None = None
    # Today's level in force (an edit overrides the computed one).
    decided: int | None = None


class EarlierOut(BaseModel):
    id: uuid.UUID
    computed_at: datetime
    levels: list[int]
    status: str
    reason: str | None
    decided_by_name: str | None
    decided_at: datetime | None
    superseded_at: datetime | None


class ProposalOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int
    day: date
    computed_at: datetime
    levels: list[int]
    status: str
    zones: list[ZoneOut]
    decided_levels: dict[str, int] | None
    reason: str | None
    decided_by_name: str | None
    decided_at: datetime | None
    reminded_at: datetime | None
    schedule_items: int
    simulated: bool
    can_decide: bool
    axis_suggested: bool
    # The earlier proposals of the same day that this one replaced (newest first), and their decision.
    earlier: list[EarlierOut]


class Overview(BaseModel):
    day: date
    in_season: bool
    actions: dict[str, Any]
    actions_simulated: bool
    compute_after: str
    remind_at: str
    proposals: list[ProposalOut]
    climate_points: int
    climate_simulated: bool


class DecideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    decision: readiness.Decision
    reason: str = Field(default="", max_length=600)
    # An edit: today's level of some zones (délégation id → level 1 to 5).
    levels: dict[int, int] = Field(default_factory=dict, max_length=60)

    @model_validator(mode="after")
    def _check(self) -> "DecideIn":
        self.reason = self.reason.strip()
        if self.decision in ("edit", "refuse") and len(self.reason) < 5:
            raise ValueError("reason_required")
        if self.decision == "edit" and not self.levels:
            raise ValueError("levels_required")
        if any(v not in readiness.LEVELS for v in self.levels.values()):
            raise ValueError("level_out_of_range")
        return self


class DecideOut(BaseModel):
    proposal: ProposalOut
    schedule: Literal["added", "locked", "none", "skipped"]
    schedule_items: int
    #: Report 20 (ط2): the activities of tomorrow's forecast level added to tomorrow's programme, as a draft.
    tomorrow_items: int = 0
    cancelled_items: int


async def _visible(principal: Principal) -> None:
    if await features.as_for(principal, svc.FEATURE) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)


async def _can_decide(principal: Principal, p: FireReadiness) -> bool:
    actor = await features.as_for(principal, "fire_readiness.decide")
    return (
        actor is not None
        and bool(actor.roles & set(DECIDE_ROLES))
        and actor.can_access_gouvernorat(p.gouvernorat_code)
        and p.superseded_at is None
    )


async def _earlier(session: AsyncSession, p: FireReadiness) -> list[EarlierOut]:
    out: list[EarlierOut] = []
    ref = p.replaces
    while ref is not None and len(out) < 20:
        e = await session.get(FireReadiness, ref)
        if e is None:
            break
        out.append(
            EarlierOut(
                id=e.id,
                computed_at=e.computed_at,
                levels=list(e.levels),
                status=e.status,
                reason=e.reason,
                decided_by_name=e.decided_by_name,
                decided_at=e.decided_at,
                superseded_at=e.superseded_at,
            )
        )
        ref = e.replaces
    return out


async def _out(session: AsyncSession, principal: Principal, p: FireReadiness) -> ProposalOut:
    decided = svc.decided_levels(p) if p.status in readiness.DECIDED else {}
    zones = [ZoneOut(**z, decided=decided.get(z["delegation_id"])) for z in p.zones]
    return ProposalOut(
        id=p.id,
        gouvernorat_code=p.gouvernorat_code,
        day=p.day,
        computed_at=p.computed_at,
        levels=list(p.levels),
        status=p.status,
        zones=zones,
        decided_levels=p.decided_levels,
        reason=p.reason,
        decided_by_name=p.decided_by_name,
        decided_at=p.decided_at,
        reminded_at=p.reminded_at,
        schedule_items=p.schedule_items,
        simulated=p.simulated,
        can_decide=await _can_decide(principal, p),
        axis_suggested=readiness.axis_suggested(p.zones, decided or None),
        earlier=await _earlier(session, p),
    )


@router.get("", response_model=Overview)
async def overview(
    principal: Reader,
    session: Session,
    day: Annotated[date | None, Query(description="local day, today by default")] = None,
    gouvernorat: Annotated[int | None, Query()] = None,
) -> Overview:
    """The proposals of a day the caller sees (their gouvernorat, or all for a national account)."""
    await _visible(principal)
    settings = await svc.load_settings(session)
    day = day or svc.local_now(datetime.now(UTC)).date()
    q = select(FireReadiness).where(FireReadiness.day == day, FireReadiness.superseded_at.is_(None))
    if not principal.is_national:
        q = q.where(FireReadiness.gouvernorat_code == principal.gouvernorat_code)
    elif gouvernorat is not None:
        q = q.where(FireReadiness.gouvernorat_code == gouvernorat)
    rows = list(await session.scalars(q.order_by(FireReadiness.gouvernorat_code)))
    proposals = [await _out(session, principal, p) for p in rows]
    proposals.sort(key=lambda p: (-p.levels[0], p.gouvernorat_code))
    climate = (
        await session.execute(
            text("SELECT count(DISTINCT point_id), coalesce(bool_or(simulated), false) FROM weather.fwi_climate")
        )
    ).one()
    return Overview(
        day=day,
        in_season=readiness.in_season(day, settings.season_start_month, settings.season_end_month),
        actions=settings.model_dump()["actions"],
        actions_simulated=settings.actions_simulated,
        compute_after=settings.compute_after,
        remind_at=settings.remind_at,
        proposals=proposals,
        climate_points=int(climate[0]),
        climate_simulated=bool(climate[1]),
    )


@router.get("/zones")
async def zones_layer(
    principal: Reader,
    session: Session,
    offset: Annotated[
        int, Query(ge=0, le=readiness.DAYS_AHEAD - 1, description="0 today, 1 tomorrow, 2 the day after")
    ] = 0,
) -> dict[str, Any]:
    """GeoJSON of the forest zones with their level on one day (optional layer of the interactive map).

    The levels are computed live from the forecast; today's level of a decided proposal replaces it (with its
    status) for the gouvernorats the caller sees."""
    await _visible(principal)
    now = datetime.now(UTC)
    today = svc.local_now(now).date()
    computed = await svc.compute(session, today)
    decisions: dict[int, FireReadiness] = {}
    rows = await session.scalars(
        select(FireReadiness).where(FireReadiness.day == today, FireReadiness.superseded_at.is_(None))
    )
    for row in rows:
        decisions[row.gouvernorat_code] = row
    shapes = await session.execute(
        text(
            "SELECT z.delegation_id, ST_AsGeoJSON(ST_SimplifyPreserveTopology(d.boundary, 0.004), 5) AS g, "
            "ST_X(d.label) AS lon, ST_Y(d.label) AS lat "
            "FROM weather.fire_zone z JOIN geo.delegation d ON d.id = z.delegation_id "
            "WHERE z.enabled AND d.boundary IS NOT NULL"
        )
    )
    geometry = {r.delegation_id: (json.loads(r.g), r.lon, r.lat) for r in shapes}
    features_out: list[dict[str, Any]] = []
    for gouvernorat, zones in computed.items():
        p = decisions.get(gouvernorat)
        decided = svc.decided_levels(p) if p is not None and p.status in readiness.DECIDED else {}
        for z in zones:
            g = geometry.get(z["delegation_id"])
            level = z["levels"][offset]
            if g is None or level is None:
                continue
            if offset == 0 and z["delegation_id"] in decided:
                level = decided[z["delegation_id"]]
            features_out.append(
                {
                    "type": "Feature",
                    "id": z["delegation_id"],
                    "geometry": g[0],
                    "properties": {
                        "delegation_id": z["delegation_id"],
                        "gouvernorat_code": gouvernorat,
                        "name": z["name"],
                        "forest_km2": z["forest_km2"],
                        "level": level,
                        "computed": z["levels"][offset],
                        "fwi": z["fwi"][offset],
                        "rank": z["rank"][offset],
                        "why": z["why"][offset],
                        "status": p.status if p is not None and offset == 0 else None,
                        "proposal_id": str(p.id) if p is not None else None,
                        "label": [g[1], g[2]],
                    },
                }
            )
    simulated = bool(await session.scalar(text("SELECT coalesce(bool_or(simulated), false) FROM weather.grid_point")))
    return {
        "type": "FeatureCollection",
        "day": (today + timedelta(days=offset)).isoformat(),
        "features": features_out,
        "simulated": simulated,
    }


@router.get("/zones/{delegation_id}")
async def zone_detail(principal: Reader, session: Session, delegation_id: int) -> dict[str, Any]:
    """One zone: its levels for the three days, the history percentiles, and its decided levels of the last 30 days."""
    await _visible(principal)
    zone = await session.get(FireZone, delegation_id)
    if zone is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "zone_not_found")
    today = svc.local_now(datetime.now(UTC)).date()
    computed = (await svc.compute(session, today, zone.gouvernorat_code)).get(zone.gouvernorat_code, [])
    current = next((z for z in computed if z["delegation_id"] == delegation_id), None)
    history: list[dict[str, Any]] = []
    rows = await session.scalars(
        select(FireReadiness)
        .where(
            FireReadiness.gouvernorat_code == zone.gouvernorat_code,
            FireReadiness.day > today - timedelta(days=HISTORY_DAYS),
            FireReadiness.superseded_at.is_(None),
        )
        .order_by(FireReadiness.day)
    )
    for p in rows:
        z = next((z for z in p.zones if z["delegation_id"] == delegation_id), None)
        if z is None:
            continue
        decided = svc.decided_levels(p).get(delegation_id) if p.status in readiness.DECIDED else None
        history.append(
            {
                "day": p.day.isoformat(),
                "level": z["levels"][0],
                "fwi": z["fwi"][0],
                "decided": decided,
                "status": p.status,
            }
        )
    return {
        "delegation_id": delegation_id,
        "gouvernorat_code": zone.gouvernorat_code,
        "forest_km2": round(zone.forest_km2, 1),
        "forest_areas": zone.forest_areas,
        "zone": current,
        "history": history,
    }


@router.post("/{proposal_id}/decide", response_model=DecideOut)
async def decide(principal: Decider, session: Session, proposal_id: uuid.UUID, body: DecideIn) -> DecideOut:
    """Accept, edit (a zone's level, with a reason) or refuse (with a reason) a pending proposal. Accepting or editing
    adds the activities of the level to the day's programme as a draft; an earlier decision of the same day sees its
    activities marked cancelled. Audited."""
    await _visible(principal)
    p = (await session.scalars(select(FireReadiness).where(FireReadiness.id == proposal_id).with_for_update())).first()
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "proposal_not_found")
    if not await _can_decide(principal, p):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    if p.status != "pending" or p.superseded_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_decided")
    known = {z["delegation_id"] for z in p.zones}
    if body.decision == "edit" and not set(body.levels) <= known:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_zone")
    now = datetime.now(UTC)
    by_name = audit.name_of(principal) or principal.subject
    p.status = {"accept": "accepted", "edit": "edited", "refuse": "refused"}[body.decision]
    p.reason = body.reason or None
    p.decided_levels = {str(k): v for k, v in body.levels.items()} if body.decision == "edit" else None
    p.decided_by, p.decided_by_name, p.decided_at = audit.actor_of(principal), by_name, now
    cancelled = 0
    ref = p.replaces
    while ref is not None:
        earlier = await session.get(FireReadiness, ref)
        if earlier is None:
            break
        if earlier.status in readiness.DECIDED:
            cancelled += await svc.cancel_schedule_lines(
                session, earlier.id, f"OS13: مستوى جديد للتأهب ({p.status})", by_name
            )
            break
        ref = earlier.replaces
    outcome: Literal["added", "locked", "none", "skipped"] = "skipped"
    added = tomorrow = 0
    if p.status in readiness.DECIDED:
        settings = await svc.load_settings(session)
        added, outcome = await svc.add_to_schedule(session, p, settings, by_name, audit.actor_of(principal))  # type: ignore[assignment]
        p.schedule_items = added
        # Report 20 (ط2): tomorrow's forecast level prepares tomorrow's programme, as a draft.
        tomorrow, _ = await svc.add_tomorrow_to_schedule(session, p, settings, by_name, audit.actor_of(principal))
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"fire_readiness.{body.decision}",
        target=f"fire_readiness:{p.id}",
        reason=p.reason,
        details={
            "day": p.day.isoformat(),
            "levels": list(p.levels),
            "edited": p.decided_levels,
            "schedule_items": added,
            "tomorrow_items": tomorrow,
            "cancelled_items": cancelled,
            "simulated": p.simulated,
        },
        gouvernorats=[p.gouvernorat_code],
    )
    await emit(session, "fire_readiness.proposal", svc.proposal_event(p, "decided"))
    await session.commit()
    return DecideOut(
        proposal=await _out(session, principal, p),
        schedule=outcome,
        schedule_items=added,
        tomorrow_items=tomorrow,
        cancelled_items=cancelled,
    )
