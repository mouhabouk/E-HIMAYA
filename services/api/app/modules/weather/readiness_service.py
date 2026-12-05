"""Daily fire readiness level (OS13): the proposals of each gouvernorat, their decision and what they feed.

Every weather cycle (``weather.worker``), after the grid is refreshed:

1. the history of a few zone points that lack it is filled (``climate.ensure``);
2. the level of every forest zone is computed for today, tomorrow and the day after from the noon FWI of its points;
3. a gouvernorat gets its proposal of the day once the local time is past ``compute_after`` (06:30), every day of the
   season (June to October) and outside it only when a zone is above level 2. A later forecast that changes a level
   supersedes the current proposal with a new one (``replaces``); the decision of the old one stays in the log;
4. a proposal still pending at ``remind_at`` (09:00) is reminded once to the rooms of its gouvernorat.

The system administrator hides the whole idea from the permissions page (feature ``fire_readiness``): hidden for
everyone, nothing is computed and nothing reaches the priority of a report; hidden for some roles or accounts, they
no longer see it.
"""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.events import emit
from app.modules.features import service as features
from app.modules.forecast import sources
from app.modules.forecast import sources_service as extra_sources
from app.modules.schedule import domain as sched_domain
from app.modules.schedule.models import Item, Period
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service
from app.modules.weather import readiness
from app.modules.weather.indices import NOON_UTC_HOUR, TUNIS_OFFSET
from app.modules.weather.models import FireReadiness

log = structlog.get_logger()

FEATURE = "fire_readiness"


def local_now(now: datetime) -> datetime:
    return now.astimezone(UTC) + TUNIS_OFFSET


def noon_of(day: date) -> datetime:
    return datetime(day.year, day.month, day.day, NOON_UTC_HOUR, tzinfo=UTC)


async def hidden_for_everyone(now: datetime | None = None) -> bool:
    """The administrator hid the idea for everyone (a rule «hide» or «suspend» on it, its page, system or axis)."""
    return await features.off(FEATURE, now)


async def load_settings(session: AsyncSession) -> readiness.Settings:
    return readiness.Settings.model_validate(await settings_service.get(session, settings_domain.FIRE_READINESS))


# ---------------------------------------------------------------- computing the levels


async def zones_with_points(session: AsyncSession, gouvernorat: int | None = None) -> list[dict[str, Any]]:
    rows = await session.execute(
        text(
            """
            SELECT z.delegation_id, z.gouvernorat_code, z.forest_km2, d.name_ar, d.name_fr,
                   coalesce(d.name_en, d.name_fr) AS name_en,
                   coalesce(array_agg(p.id ORDER BY p.id) FILTER (WHERE p.id IS NOT NULL), '{}') AS points
            FROM weather.fire_zone z
            JOIN geo.delegation d ON d.id = z.delegation_id
            LEFT JOIN weather.grid_point p
              ON d.boundary IS NOT NULL AND ST_DWithin(p.location, d.boundary::geography, :cover)
            WHERE z.enabled AND (CAST(:g AS smallint) IS NULL OR z.gouvernorat_code = :g)
            GROUP BY z.delegation_id, z.gouvernorat_code, z.forest_km2, d.name_ar, d.name_fr, d.name_en
            ORDER BY z.forest_km2 DESC
            """
        ),
        {"cover": readiness.COVER_M, "g": gouvernorat},
    )
    return [dict(r._mapping) for r in rows]


async def compute(
    session: AsyncSession, today: date, gouvernorat: int | None = None
) -> dict[int, list[dict[str, Any]]]:
    """The zones of each gouvernorat with their level, FWI and rank today, tomorrow and the day after."""
    zones = await zones_with_points(session, gouvernorat)
    point_ids = sorted({p for z in zones for p in z["points"]})
    if not point_ids:
        return {}
    days = [today + timedelta(days=n) for n in range(readiness.DAYS_AHEAD)]
    obs = await session.execute(
        text(
            "SELECT point_id, at, fwi, fire_danger FROM weather.observation "
            "WHERE point_id = ANY(:ids) AND at = ANY(:noons) AND fwi IS NOT NULL"
        ),
        {"ids": point_ids, "noons": [noon_of(d) for d in days]},
    )
    values: dict[tuple[int, date], tuple[float, str | None]] = {
        (r.point_id, (r.at.astimezone(UTC)).date()): (r.fwi, r.fire_danger) for r in obs
    }
    clim_rows = await session.execute(
        text(
            "SELECT point_id, month, p50, p75, p90, p97, simulated FROM weather.fwi_climate "
            "WHERE point_id = ANY(:ids) AND month = ANY(:months)"
        ),
        {"ids": point_ids, "months": sorted({d.month for d in days})},
    )
    clim: dict[tuple[int, int], dict[int, float]] = {}
    clim_sim: set[int] = set()
    for r in clim_rows:
        clim[(r.point_id, r.month)] = {50: r.p50, 75: r.p75, 90: r.p90, 97: r.p97}
        if r.simulated:
            clim_sim.add(r.point_id)
    out: dict[int, list[dict[str, Any]]] = defaultdict(list)
    for z in zones:
        entry: dict[str, Any] = {
            "delegation_id": z["delegation_id"],
            "name": {"ar": z["name_ar"], "fr": z["name_fr"], "en": z["name_en"]},
            "forest_km2": round(z["forest_km2"], 1),
            "levels": [],
            "fwi": [],
            "rank": [],
            "why": [],
            "point_id": [],
            "percentiles": None,
        }
        for d in days:
            candidates: list[tuple[readiness.PointLevel, int, float]] = []
            for p in z["points"]:
                v = values.get((p, d))
                if v is None:
                    continue
                candidates.append((readiness.level_of(v[0], clim.get((p, d.month)), v[1]), p, v[0]))
            best = readiness.zone_level(c[0] for c in candidates)
            if best is None:
                for key in ("levels", "fwi", "rank", "why", "point_id"):
                    entry[key].append(None)
                continue
            point, value = next((c[1], c[2]) for c in candidates if c[0] is best)
            entry["levels"].append(best.level)
            entry["fwi"].append(round(value, 1))
            entry["rank"].append(best.rank)
            entry["why"].append(best.why)
            entry["point_id"].append(point)
        # OS23: a severe drought (the 3-month SPI of the zone's points) raises the zone one level, as a proposal.
        drought = await extra_sources.zone_spi(session, z["points"])
        if drought is not None:
            spi3, cfg = drought
            entry["spi3"] = spi3
            raised = []
            for i, lv in enumerate(entry["levels"]):
                if lv is None:
                    raised.append(False)
                    continue
                entry["levels"][i], up = sources.readiness_with_drought(
                    lv, spi3, cfg.fire_raise_at, cfg.fire_from_level
                )
                raised.append(up)
            entry["drought"] = raised
        today_point = entry["point_id"][0]
        if today_point is not None and (today_point, today.month) in clim:
            pct = clim[(today_point, today.month)]
            entry["percentiles"] = {str(k): round(v, 1) for k, v in pct.items()}
            entry["history_simulated"] = today_point in clim_sim
        out[z["gouvernorat_code"]].append(entry)
    return dict(out)


def day_levels(zones: list[dict[str, Any]]) -> list[int] | None:
    out: list[int] = []
    for i in range(readiness.DAYS_AHEAD):
        known = [z["levels"][i] for z in zones if z["levels"][i] is not None]
        if not known:
            if i == 0:
                return None
            out.append(out[-1])
        else:
            out.append(max(known))
    return out


async def current(session: AsyncSession, gouvernorat: int, day: date, lock: bool = False) -> FireReadiness | None:
    q = select(FireReadiness).where(
        FireReadiness.gouvernorat_code == gouvernorat, FireReadiness.day == day, FireReadiness.superseded_at.is_(None)
    )
    if lock:
        q = q.with_for_update()
    return (await session.scalars(q)).first()


def proposal_event(p: FireReadiness, kind: str) -> dict[str, Any]:
    return {
        "kind": kind,
        "proposal_id": str(p.id),
        "gouvernorat_code": p.gouvernorat_code,
        "day": p.day.isoformat(),
        "level": p.levels[0],
        "status": p.status,
        "simulated": p.simulated,
    }


async def refresh(
    sessionmaker: async_sessionmaker[AsyncSession], now: datetime | None = None, simulated: bool = False
) -> dict[str, int]:
    """One pass after the weather cycle: new and updated proposals, reminders. Returns counters."""
    now = now or datetime.now(UTC)
    counters = {"created": 0, "updated": 0, "reminded": 0}
    if await hidden_for_everyone(now):
        return counters
    local = local_now(now)
    today = local.date()
    async with sessionmaker() as session, session.begin():
        settings = await load_settings(session)
        computed = await compute(session, today)
        season = readiness.in_season(today, settings.season_start_month, settings.season_end_month)
        due = local.time() >= readiness.clock(settings.compute_after)
        for gouvernorat, zones in sorted(computed.items()):
            levels = day_levels(zones)
            if levels is None:
                continue
            found = await current(session, gouvernorat, today, lock=True)
            if found is None:
                if not due or (not season and max(levels) <= readiness.LOW_CAP):
                    continue
                proposal = FireReadiness(
                    id=uuid.uuid4(),
                    gouvernorat_code=gouvernorat,
                    day=today,
                    computed_at=now,
                    zones=zones,
                    levels=levels,
                    status="pending",
                    simulated=simulated,
                )
                session.add(proposal)
                await session.flush()
                await emit(session, "fire_readiness.proposal", proposal_event(proposal, "new"))
                counters["created"] += 1
            elif readiness.changed(found.zones, zones):
                found.superseded_at = now
                await session.flush()
                proposal = FireReadiness(
                    id=uuid.uuid4(),
                    gouvernorat_code=gouvernorat,
                    day=today,
                    computed_at=now,
                    zones=zones,
                    levels=levels,
                    status="pending",
                    replaces=found.id,
                    simulated=simulated,
                )
                session.add(proposal)
                await session.flush()
                await emit(session, "fire_readiness.proposal", proposal_event(proposal, "update"))
                counters["updated"] += 1
        if local.time() >= readiness.clock(settings.remind_at):
            late = await session.scalars(
                select(FireReadiness).where(
                    FireReadiness.day == today,
                    FireReadiness.status == "pending",
                    FireReadiness.superseded_at.is_(None),
                    FireReadiness.reminded_at.is_(None),
                )
            )
            for p in late:
                p.reminded_at = now
                await emit(session, "fire_readiness.proposal", proposal_event(p, "reminder"))
                counters["reminded"] += 1
    if any(counters.values()):
        log.info("[SIM] fire_readiness.refreshed" if simulated else "fire_readiness.refreshed", **counters)
    return counters


# ---------------------------------------------------------------- the levels in force


def decided_levels(p: FireReadiness) -> dict[int, int]:
    """Today's level of each zone as decided (an edit overrides the computed level)."""
    out = {z["delegation_id"]: z["levels"][0] for z in p.zones if z["levels"][0] is not None}
    if p.status == "edited" and p.decided_levels:
        out.update({int(k): int(v) for k, v in p.decided_levels.items()})
    return out


async def in_force(session: AsyncSession, gouvernorat: int, day: date) -> FireReadiness | None:
    """The proposal whose levels are in force: the current one once decided, else the decided one it replaces."""
    p = await current(session, gouvernorat, day)
    while p is not None and p.status not in readiness.DECIDED:
        if p.replaces is None:
            return None
        p = await session.get(FireReadiness, p.replaces)
    return p


async def level_at(session: AsyncSession, lat: float, lon: float, now: datetime | None = None) -> dict[str, Any] | None:
    """The accepted level today of the zone that holds a position (the priority of a fire report), or None."""
    now = now or datetime.now(UTC)
    if await hidden_for_everyone(now):
        return None
    row = (
        await session.execute(
            text(
                "SELECT z.delegation_id, z.gouvernorat_code FROM weather.fire_zone z "
                "JOIN geo.delegation d ON d.id = z.delegation_id "
                "WHERE z.enabled AND d.boundary IS NOT NULL "
                "AND ST_Contains(d.boundary, ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)) LIMIT 1"
            ),
            {"lat": lat, "lon": lon},
        )
    ).first()
    if row is None:
        return None
    p = await in_force(session, row.gouvernorat_code, local_now(now).date())
    if p is None:
        return None
    level = decided_levels(p).get(row.delegation_id)
    if level is None:
        return None
    return {"level": level, "delegation_id": row.delegation_id, "proposal_id": str(p.id), "status": p.status}


# ---------------------------------------------------------------- the day's programme


async def add_to_schedule(
    session: AsyncSession, p: FireReadiness, settings: readiness.Settings, by_name: str, created_by: str
) -> tuple[int, str]:
    """The activities of an accepted level in the day's programme of the gouvernorat, as a draft.

    Returns (activities added, what happened): ``added``, ``locked`` (the programme waits for or has its approval:
    the room adds the lines by hand), ``none`` (level 1 asks nothing). The lines that yesterday's decision put in
    today's programme from its forecast for tomorrow (report 20, ط2) give way to today's decided level: they are
    marked cancelled, never deleted."""
    replaced = list(
        await session.scalars(
            select(Item).where(
                Item.gouvernorat_code == p.gouvernorat_code,
                Item.on_date == p.day,
                Item.suggestion_key.like("readiness:%:d1:%"),
                Item.status == "planned",
            )
        )
    )
    now = datetime.now(UTC)
    for i in replaced:
        i.status, i.status_reason, i.status_manual = "cancelled", "OS13: حلّ محلها مستوى اليوم المقرّر", True
        i.status_by_name, i.status_at = by_name, now
    return await _add_lines(session, p, settings, decided_levels(p), p.day, "", by_name, created_by)


async def add_tomorrow_to_schedule(
    session: AsyncSession, p: FireReadiness, settings: readiness.Settings, by_name: str, created_by: str
) -> tuple[int, str]:
    """Report 20 (ط2): accepting today's level also puts the activities of tomorrow's forecast level in tomorrow's
    programme, as a draft, so the preparation starts the day before; tomorrow's own decision replaces them."""
    levels = {
        z["delegation_id"]: z["levels"][1] for z in p.zones if len(z["levels"]) > 1 and z["levels"][1] is not None
    }
    return await _add_lines(session, p, settings, levels, p.day + timedelta(days=1), "d1:", by_name, created_by)


async def _add_lines(
    session: AsyncSession,
    p: FireReadiness,
    settings: readiness.Settings,
    levels: dict[int, int],
    day: date,
    prefix: str,
    by_name: str,
    created_by: str,
) -> tuple[int, str]:
    if not levels:
        return 0, "none"
    top = max(levels.values())
    names = [z["name"]["ar"] for z in p.zones if levels.get(z["delegation_id"], 0) >= max(top, 2)]
    lines = readiness.schedule_lines(top, settings.model_dump()["actions"], names)
    if not lines:
        return 0, "none"
    period = (
        await session.scalars(
            select(Period).where(
                Period.gouvernorat_code == p.gouvernorat_code, Period.span == "day", Period.starts_on == day
            )
        )
    ).first()
    if period is None:
        period = Period(
            gouvernorat_code=p.gouvernorat_code,
            span="day",
            starts_on=day,
            ends_on=day,
            status="draft",
            created_by=created_by,
            created_by_name=by_name,
            updated_by_name=by_name,
        )
        session.add(period)
        await session.flush()
    elif period.status not in sched_domain.EDITABLE:
        return 0, "locked"
    note = f"OS13 · {p.id}" + (" · توقع الغد" if prefix else "")
    note += " · [SIM]" if settings.actions_simulated or p.simulated else ""
    for line in lines:
        session.add(
            Item(
                period_id=period.id,
                gouvernorat_code=p.gouvernorat_code,
                activity=line.activity,
                title=line.title,
                on_date=day,
                starts_at=line.starts_at,
                ends_at=line.ends_at,
                notes=note,
                suggestion_key=f"readiness:{p.id}:{prefix}{line.key}",
                status="planned",
                resources=[],
                created_by_name=by_name,
            )
        )
    period.version += 1
    period.updated_by_name = by_name
    period.updated_at = datetime.now(UTC)
    return len(lines), "added"


async def cancel_schedule_lines(session: AsyncSession, proposal_id: uuid.UUID, reason: str, by_name: str) -> int:
    """The lines of an earlier decision of the same day are marked cancelled, never deleted."""
    items = list(
        await session.scalars(
            select(Item).where(Item.suggestion_key.like(f"readiness:{proposal_id}:%"), Item.status == "planned")
        )
    )
    now = datetime.now(UTC)
    for i in items:
        i.status, i.status_reason, i.status_manual = "cancelled", reason[:400], True
        i.status_by_name, i.status_at = by_name, now
    return len(items)
