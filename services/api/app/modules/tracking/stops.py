"""Stops outside the stations (Yamen 2026-11-30, additions/gasoil-app/review-ar.md and the mockup 42-gasoil/05).

Once a day the loop «tracking-stops» reads from Traccar the path of every tracked vehicle for the day before, finds its
stops (``domain.find_stops``) and keeps only the stops, never the path. Each stop is set against what was recorded:

* the vehicle was on a mission at that time (``ops.assignment``): the stop is ``recorded``, nothing to verify;
* otherwise it stays ``open`` (to verify), with the intervention recorded nearby at that time if there is one (a hint:
  the vehicle may have gone without being put on it);
* the room reviews an open stop: an intervention recorded afterwards (it names it), or not an intervention and why
  (refuel, workshop, meal...). A reviewed stop is closed for every surface.

A stop is never counted as an intervention: the accounting (missions, distances, fuel) reads only the interventions
recorded; the stops show where the record and the tracker disagree, for verification. The GPS data is read-only, and
the field agents never see it.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import structlog
from fastapi import HTTPException, status
from sqlalchemy import func, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.ops.models import Incident, Resource, Unit
from app.modules.tracking import domain, fleet
from app.modules.tracking.client import TraccarClient, TraccarError
from app.modules.tracking.models import Device, Settings, Stop, StopSite

log = structlog.get_logger()
#: The path read for a day reaches this far into the day before and the day after, so a stop across midnight is whole
#: (it is kept by the day it started on).
MARGIN = timedelta(hours=6)
#: The loop reads yesterday once it is this late in the morning (Tunis time).
SCAN_AFTER = time(6, 30)
#: The first run reads this many days back.
FIRST_DAYS = 7
#: A mission's span when it has no end time yet, and the margin around it.
MISSION_SPAN = timedelta(hours=6)
MISSION_MARGIN = timedelta(minutes=15)
#: An intervention recorded nearby: opened from this long before the stop until this long after its start.
NEARBY_BEFORE = timedelta(hours=3)
NEARBY_AFTER = timedelta(hours=1)
#: The interventions offered at a review: this close to the stop, opened from this long before it until its end.
CANDIDATE_M = 2000
CANDIDATE_BEFORE = timedelta(hours=6)
#: Open stops of this many days back are set again against the missions (an intervention recorded late).
REMATCH_DAYS = 31


def bounds(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time(0), fleet.TUNIS)
    return start.astimezone(UTC), (start + timedelta(days=1)).astimezone(UTC)


# ---------------------------------------------------------------- the sites a stop is measured from


async def sites(session: AsyncSession, s: Settings) -> list[tuple[float, float, int]]:
    """Every unit (radius ``stop_site_m``) and every active excluded site (its own radius, else the same)."""
    from geoalchemy2 import Geometry
    from sqlalchemy import cast

    ug = cast(Unit.location, Geometry)
    out = [
        (float(la), float(lo), int(s.stop_site_m))
        for la, lo in await session.execute(select(func.ST_Y(ug), func.ST_X(ug)).where(Unit.location.is_not(None)))
    ]
    sg = cast(StopSite.location, Geometry)
    for la, lo, r in await session.execute(
        select(func.ST_Y(sg), func.ST_X(sg), StopSite.radius_m).where(StopSite.state == "active")
    ):
        out.append((float(la), float(lo), int(r or s.stop_site_m)))
    return out


# ---------------------------------------------------------------- reading a day from Traccar


@dataclass
class ScanResult:
    vehicles: int = 0
    found: int = 0
    kept: int = 0
    errors: int = 0


async def _devices(session: AsyncSession, gouvernorat: int | None = None) -> list[tuple[Device, int]]:
    q = (
        select(Device, Unit.gouvernorat_code)
        .join(Resource, Resource.id == Device.resource_id)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Device.resource_id.is_not(None), Device.ignored.is_(False), Resource.retired_on.is_(None))
    )
    if gouvernorat is not None:
        q = q.where(Unit.gouvernorat_code == gouvernorat)
    return [(d, int(g)) for d, g in await session.execute(q)]


async def scan_day(
    session: AsyncSession, client: TraccarClient, day: date, *, gouvernorat: int | None = None
) -> ScanResult:
    """The stops of every tracked vehicle on ``day`` (Tunis time), kept once (a stop found again is left as it is)."""
    s = await fleet.settings(session)
    places = await sites(session, s)
    start, end = bounds(day)
    out = ScanResult()
    for dev, gov in await _devices(session, gouvernorat):
        out.vehicles += 1
        try:
            raw = await client.route(dev.traccar_id, start - MARGIN, end + MARGIN)
        except TraccarError as exc:
            out.errors += 1
            log.warning("tracking.stops_route_failed", device=dev.traccar_id, error=exc.code)
            continue
        points: list[tuple[datetime, float, float]] = []
        for p in raw:
            try:
                r = domain.reading(p)
            except (KeyError, TypeError, ValueError):
                continue
            if r.valid:
                points.append((r.at, r.lat, r.lon))
        found = domain.find_stops(
            points, places, min_minutes=s.stop_min_minutes, radius_m=s.stop_radius_m, long_hours=s.stop_long_hours
        )
        for f in found:
            if not start <= f.started_at < end:
                continue
            out.found += 1
            row = await session.execute(
                insert(Stop)
                .values(
                    resource_id=dev.resource_id,
                    gouvernorat_code=gov,
                    device_id=dev.traccar_id,
                    started_at=f.started_at,
                    ended_at=f.ended_at,
                    minutes=f.minutes,
                    location=f"SRID=4326;POINT({f.lon} {f.lat})",
                    lat=f.lat,
                    lon=f.lon,
                    site_m=f.site_m,
                    klass=f.klass,
                )
                .on_conflict_do_nothing(index_elements=["resource_id", "started_at"])
                .returning(Stop.id)
            )
            if row.scalar() is not None:
                out.kept += 1
    await session.flush()
    await match(session, start, end)
    return out


async def match(session: AsyncSession, start: datetime, end: datetime) -> int:
    """Open stops of the period set against the missions of their vehicle (``recorded``), and the interventions
    recorded nearby (a hint). Returns how many became recorded."""
    window_start = "COALESCE(a.en_route_at, a.acknowledged_at, a.created_at)"
    window_end = (
        "COALESCE(a.back_at_unit_at, a.available_at, a.released_at, a.left_scene_at, "
        f"COALESCE(a.en_route_at, a.acknowledged_at, a.created_at) + interval '{int(MISSION_SPAN.total_seconds())} s')"
    )
    margin = f"interval '{int(MISSION_MARGIN.total_seconds())} s'"
    recorded = await session.execute(
        text(
            "UPDATE tracking.stop s SET state = 'recorded', assignment_id = m.aid, incident_id = m.iid, "  # noqa: S608 (constant SQL fragments, values are bound)
            "updated_at = now() FROM ("
            "  SELECT DISTINCT ON (s2.id) s2.id AS sid, a.id AS aid, a.incident_id AS iid FROM tracking.stop s2 "
            "  JOIN ops.assignment a ON a.resource_id = s2.resource_id AND a.status <> 'cancelled' "
            f"   AND {window_start} - {margin} <= s2.ended_at AND {window_end} + {margin} >= s2.started_at "
            "  WHERE s2.state = 'open' AND s2.started_at >= :start AND s2.started_at < :end "
            f"  ORDER BY s2.id, abs(extract(epoch FROM {window_start} - s2.started_at))"
            ") m WHERE s.id = m.sid"
        ),
        {"start": start, "end": end},
    )
    await session.execute(
        text(
            "UPDATE tracking.stop s SET nearby_incident_id = n.iid, updated_at = now() FROM ("  # noqa: S608 (constant SQL fragments, values are bound)
            "  SELECT DISTINCT ON (s2.id) s2.id AS sid, i.id AS iid FROM tracking.stop s2 "
            "  JOIN tracking.settings st ON st.id = 1 "
            "  JOIN ops.incident i ON i.centroid IS NOT NULL AND ST_DWithin(i.centroid, s2.location, st.stop_site_m) "
            f"   AND i.opened_at >= s2.started_at - interval '{int(NEARBY_BEFORE.total_seconds())} s' "
            f"   AND i.opened_at <= s2.started_at + interval '{int(NEARBY_AFTER.total_seconds())} s' "
            "   AND i.status NOT IN ('merged', 'dissolved') "
            "  WHERE s2.state = 'open' AND s2.nearby_incident_id IS NULL "
            "   AND s2.started_at >= :start AND s2.started_at < :end "
            "  ORDER BY s2.id, ST_Distance(i.centroid, s2.location)"
            ") n WHERE s.id = n.sid"
        ),
        {"start": start, "end": end},
    )
    return int(recorded.rowcount or 0)  # type: ignore[attr-defined]


async def run_once(session: AsyncSession, at: datetime) -> str:
    """One turn of the loop: the days not read yet up to yesterday, once the morning has come, then the open stops of
    the last month set again against the missions (an intervention recorded late). Returns what happened, for the
    log: ``off``, ``waiting``, ``ok`` or ``errors``."""
    from app.modules.tracking import service

    row = await service.link(session)
    client = service.client_of(row) if row.enabled else None
    if client is None:
        return "off"
    local = at.astimezone(fleet.TUNIS)
    if local.time() < SCAN_AFTER:
        return "waiting"
    s = await fleet.settings(session)
    yesterday = local.date() - timedelta(days=1)
    if s.stops_scanned_on is not None:
        first = s.stops_scanned_on + timedelta(days=1)
    else:
        first = yesterday - timedelta(days=FIRST_DAYS - 1)
    first = max(first, local.date() - timedelta(days=domain.RETENTION_DAYS - 1))
    errors = 0
    day = first
    while day <= yesterday:
        result = await scan_day(session, client, day)
        errors += result.errors
        if result.errors and result.errors == result.vehicles:
            # Traccar did not answer for anyone: try again at the next turn.
            return "errors"
        s.stops_scanned_on = day
        day += timedelta(days=1)
    await match(session, at - timedelta(days=REMATCH_DAYS), at)
    return "errors" if errors else "ok"


async def rescan(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None
) -> dict[str, int]:
    """The administrator reads a period again (new thresholds, a site added): the stops not reviewed are found again,
    the reviewed ones stay as they are (closed)."""
    from app.modules.tracking import service

    if end < start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_order")
    if (end - start).days >= domain.STOP_SCAN_MAX_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_too_long")
    today = fleet.today()
    if end >= today:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_not_over")
    if start < today - timedelta(days=domain.RETENTION_DAYS - 1):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "path_too_old")
    client = service.client_of(await service.link(session))
    if client is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "tracking_off")
    lo, _ = bounds(start)
    _, hi = bounds(end)
    q = "DELETE FROM tracking.stop WHERE state IN ('open', 'recorded') AND started_at >= :lo AND started_at < :hi"
    params: dict[str, Any] = {"lo": lo, "hi": hi}
    if gouvernorat is not None:
        q += " AND gouvernorat_code = :g"
        params["g"] = gouvernorat
    removed = await session.execute(text(q), params)
    total = ScanResult()
    day = start
    while day <= end:
        r = await scan_day(session, client, day, gouvernorat=gouvernorat)
        total.vehicles, total.found = r.vehicles, total.found + r.found
        total.kept, total.errors = total.kept + r.kept, total.errors + r.errors
        day += timedelta(days=1)
    return {
        "removed": int(removed.rowcount or 0),  # type: ignore[attr-defined]
        "vehicles": total.vehicles,
        "found": total.found,
        "kept": total.kept,
        "errors": total.errors,
    }


# ---------------------------------------------------------------- what the screens read


def _scope_where(principal: Principal, gouvernorat: int | None) -> tuple[str, dict[str, Any]]:
    if not principal.is_national:
        return "s.gouvernorat_code = :g", {"g": principal.gouvernorat_code}
    if gouvernorat is not None:
        return "s.gouvernorat_code = :g", {"g": gouvernorat}
    return "true", {}


async def stops(
    session: AsyncSession,
    principal: Principal,
    start: date,
    end: date,
    gouvernorat: int | None = None,
    *,
    state: str | None = None,
    resource_id: uuid.UUID | None = None,
    klass: str | None = None,
    min_minutes: int | None = None,
    limit: int = 2000,
) -> list[dict[str, Any]]:
    fleet.check_period(start, end)
    lo, _ = bounds(start)
    _, hi = bounds(end)
    where, params = _scope_where(principal, gouvernorat)
    params |= {"lo": lo, "hi": hi, "limit": limit}
    clauses = [where, "s.started_at >= :lo", "s.started_at < :hi"]
    if state is not None:
        clauses.append("s.state = :state")
        params["state"] = state
    if resource_id is not None:
        clauses.append("s.resource_id = :rid")
        params["rid"] = resource_id
    if klass is not None:
        clauses.append("s.class = :klass")
        params["klass"] = klass
    if min_minutes:
        clauses.append("s.minutes >= :min_minutes")
        params["min_minutes"] = min_minutes
    rows = await session.execute(
        text(
            "SELECT s.id, s.resource_id, r.code, r.label, r.kind, u.name_ar, s.gouvernorat_code, s.started_at, "  # noqa: S608 (constant SQL fragments, values are bound)
            "s.ended_at, s.minutes, s.lat, s.lon, s.site_m, s.class, s.state, s.incident_id, s.nearby_incident_id, "
            "COALESCE(i.category, n.category), COALESCE(i.opened_at, n.opened_at), s.reason, s.note, "
            "s.reviewed_by_name, s.reviewed_at "
            "FROM tracking.stop s JOIN ops.resource r ON r.id = s.resource_id JOIN ops.unit u ON u.id = r.unit_id "
            "LEFT JOIN ops.incident i ON i.id = s.incident_id "
            "LEFT JOIN ops.incident n ON n.id = s.nearby_incident_id "
            f"WHERE {' AND '.join(clauses)} ORDER BY s.started_at DESC LIMIT :limit"
        ),
        params,
    )
    return [
        {
            "id": r[0],
            "resource_id": r[1],
            "code": r[2],
            "label": r[3],
            "kind": r[4],
            "unit_name": r[5],
            "gouvernorat_code": int(r[6]),
            "started_at": r[7],
            "ended_at": r[8],
            "minutes": int(r[9]),
            "lat": float(r[10]),
            "lon": float(r[11]),
            "site_m": r[12],
            "klass": r[13],
            "state": r[14],
            "incident_id": r[15],
            "nearby_incident_id": r[16],
            "incident_category": r[17],
            "incident_opened_at": r[18],
            "reason": r[19],
            "note": r[20],
            "reviewed_by_name": r[21],
            "reviewed_at": r[22],
        }
        for r in rows
    ]


def tone(open_stops: int, recorded: int) -> str:
    """The state of a vehicle over the period: nothing left to verify (green); stops to verify (amber); more stops to
    verify than interventions recorded (red)."""
    if open_stops == 0:
        return "green"
    return "red" if open_stops >= max(recorded, 1) else "amber"


async def summary(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None = None
) -> dict[str, Any]:
    """Per tracked vehicle: its stops, the hours spent on them, those still to verify, the interventions recorded for
    it (its missions), the ratio of the two and its state."""
    fleet.check_period(start, end)
    lo, _ = bounds(start)
    _, hi = bounds(end)
    vs = [v for v in await fleet.vehicles(session, principal, gouvernorat) if v.tracked]
    ids = [v.id for v in vs]
    agg: dict[uuid.UUID, tuple[int, float, int, int, int]] = {}
    missions: dict[uuid.UUID, int] = {}
    if ids:
        for rid, n, minutes, open_n, recorded_n, reviewed_n in await session.execute(
            text(
                "SELECT resource_id, count(*), COALESCE(sum(minutes), 0), count(*) FILTER (WHERE state = 'open'), "
                "count(*) FILTER (WHERE state = 'recorded'), "
                "count(*) FILTER (WHERE state IN ('intervention', 'not_intervention')) "
                "FROM tracking.stop WHERE resource_id = ANY(:ids) AND started_at >= :lo AND started_at < :hi "
                "GROUP BY resource_id"
            ),
            {"ids": ids, "lo": lo, "hi": hi},
        ):
            agg[rid] = (int(n), float(minutes) / 60, int(open_n), int(recorded_n), int(reviewed_n))
        for rid, n in await session.execute(
            text(
                "SELECT resource_id, count(DISTINCT incident_id) FROM ops.assignment WHERE resource_id = ANY(:ids) "
                "AND status <> 'cancelled' AND created_at >= :lo AND created_at < :hi GROUP BY resource_id"
            ),
            {"ids": ids, "lo": lo, "hi": hi},
        ):
            missions[rid] = int(n)
        median = await session.scalar(
            text(
                "SELECT percentile_cont(0.5) WITHIN GROUP (ORDER BY minutes) FROM tracking.stop "
                "WHERE resource_id = ANY(:ids) AND started_at >= :lo AND started_at < :hi"
            ),
            {"ids": ids, "lo": lo, "hi": hi},
        )
    else:
        median = None
    rows: list[dict[str, Any]] = []
    for v in vs:
        n, hours, open_n, recorded_n, reviewed_n = agg.get(v.id, (0, 0.0, 0, 0, 0))
        m = missions.get(v.id, 0)
        rows.append(
            {
                "id": v.id,
                "code": v.code,
                "label": v.label,
                "kind": v.kind,
                "unit_name": v.unit_name,
                "gouvernorat_code": v.gouvernorat_code,
                "stops": n,
                "hours": round(hours, 1),
                "open": open_n,
                "recorded": recorded_n,
                "reviewed": reviewed_n,
                "interventions": m,
                "ratio": round(n / m, 1) if m else None,
                "tone": tone(open_n, m),
            }
        )
    rows.sort(key=lambda r: (-r["open"], -r["stops"], r["code"] or "", r["label"]))
    in_scope = len(await fleet.vehicles(session, principal, gouvernorat))
    stops_n = sum(int(r["stops"]) for r in rows)
    interventions = sum(int(r["interventions"]) for r in rows)
    return {
        "rows": rows,
        "tracked": len(rows),
        "vehicles": in_scope,
        "stops": stops_n,
        "hours": round(sum(float(r["hours"]) for r in rows), 1),
        "open": sum(int(r["open"]) for r in rows),
        "interventions": interventions,
        "ratio": round(stops_n / interventions, 1) if interventions else None,
        "median_minutes": round(float(median)) if median is not None else None,
        "sites": len(await site_list(session, principal, gouvernorat)),
    }


def _months(start: date, end: date) -> list[date]:
    out, m = [], start.replace(day=1)
    while m <= end:
        out.append(m)
        m = (m + timedelta(days=32)).replace(day=1)
    return out


def _cell(stops_n: int, minutes: float, long_n: int, long_minutes: float, interventions: int) -> dict[str, Any]:
    """One month of a vehicle (or of the scope): the probable interventions read from the tracker (their count, hours
    and mean length), the long stops, the interventions recorded, their gap and ratio."""
    return {
        "stops": stops_n,
        "hours": round(minutes / 60, 1),
        "avg_minutes": round(minutes / stops_n) if stops_n else None,
        "long": long_n,
        "long_hours": round(long_minutes / 60, 1),
        "interventions": interventions,
        "gap": stops_n - interventions,
        "ratio": round(stops_n / interventions, 1) if interventions else None,
    }


async def monthly(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None = None
) -> dict[str, Any]:
    """Per tracked vehicle and per month (the Sfax app's «synthèse par engin et par mois» and «arrêts GPS vs
    interventions déclarées»): the probable interventions read from the tracker against the interventions recorded for
    the vehicle, with the totals of every month for the scope. Still for verification only."""
    fleet.check_period(start, end)
    lo, _ = bounds(start)
    _, hi = bounds(end)
    vs = [v for v in await fleet.vehicles(session, principal, gouvernorat) if v.tracked]
    ids = [v.id for v in vs]
    months = _months(start, end)
    cells: dict[tuple[uuid.UUID, date], list[float]] = {}
    if ids:
        for rid, m, n, minutes, long_n, long_minutes in await session.execute(
            text(
                "SELECT resource_id, CAST(date_trunc('month', started_at AT TIME ZONE 'Africa/Tunis') AS date), "
                "count(*) FILTER (WHERE class = 'probable'), "
                "COALESCE(sum(minutes) FILTER (WHERE class = 'probable'), 0), "
                "count(*) FILTER (WHERE class = 'long'), COALESCE(sum(minutes) FILTER (WHERE class = 'long'), 0) "
                "FROM tracking.stop WHERE resource_id = ANY(:ids) AND started_at >= :lo AND started_at < :hi "
                "GROUP BY 1, 2"
            ),
            {"ids": ids, "lo": lo, "hi": hi},
        ):
            cells[(rid, m)] = [int(n), float(minutes), int(long_n), float(long_minutes), 0]
        for rid, m, n in await session.execute(
            text(
                "SELECT resource_id, CAST(date_trunc('month', created_at AT TIME ZONE 'Africa/Tunis') AS date), "
                "count(DISTINCT incident_id) FROM ops.assignment WHERE resource_id = ANY(:ids) "
                "AND status <> 'cancelled' AND created_at >= :lo AND created_at < :hi GROUP BY 1, 2"
            ),
            {"ids": ids, "lo": lo, "hi": hi},
        ):
            cells.setdefault((rid, m), [0, 0.0, 0, 0.0, 0])[4] = int(n)
    rows: list[dict[str, Any]] = []
    totals = {m: [0, 0.0, 0, 0.0, 0] for m in months}
    for v in sorted(vs, key=lambda v: (v.code or "", v.label)):
        for m in months:
            c = cells.get((v.id, m))
            if c is None:
                continue
            for i, x in enumerate(c):
                totals[m][i] += x
            rows.append(
                {
                    "id": v.id,
                    "code": v.code,
                    "label": v.label,
                    "kind": v.kind,
                    "unit_name": v.unit_name,
                    "month": m,
                    **_cell(int(c[0]), c[1], int(c[2]), c[3], int(c[4])),
                }
            )
    return {
        "months": months,
        "rows": rows,
        "totals": [{"month": m, **_cell(int(t[0]), t[1], int(t[2]), t[3], int(t[4]))} for m, t in totals.items()],
    }


#: A detected site: at least this many stops not tied to an intervention within the stop radius of one another.
HOTSPOT_MIN_STOPS = 3
HOTSPOT_LIMIT = 50


async def hotspots(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None = None
) -> list[dict[str, Any]]:
    """The Sfax app's «sites détectés»: places where the vehicles keep stopping without an intervention (stops still
    to verify, or reviewed as not an intervention), grouped within the stop radius. Each is offered to the room as an
    excluded site to add (a workshop, a fuel station, a lodging...), with the radius that covers its stops."""
    fleet.check_period(start, end)
    lo, _ = bounds(start)
    _, hi = bounds(end)
    s = await fleet.settings(session)
    where, params = _scope_where(principal, gouvernorat)
    params |= {"lo": lo, "hi": hi, "eps": int(s.stop_radius_m), "minp": HOTSPOT_MIN_STOPS, "limit": HOTSPOT_LIMIT}
    rows = await session.execute(
        text(
            "WITH pts AS (SELECT s.resource_id, s.gouvernorat_code, s.minutes, s.reason, s.state, s.started_at, "  # noqa: S608 (constant SQL fragments, values are bound)
            "  s.location, ST_ClusterDBSCAN(ST_Transform(CAST(s.location AS geometry), 32632), eps := :eps, "
            "  minpoints := :minp) OVER () AS c FROM tracking.stop s "
            f"  WHERE {where} AND s.started_at >= :lo AND s.started_at < :hi "
            "  AND s.state IN ('open', 'not_intervention')), "
            "g AS (SELECT c, count(*) AS n, count(DISTINCT resource_id) AS v, sum(minutes) AS mins, "
            "  count(*) FILTER (WHERE state = 'open') AS open_n, min(started_at) AS first_at, "
            "  max(started_at) AS last_at, mode() WITHIN GROUP (ORDER BY gouvernorat_code) AS gov, "
            "  mode() WITHIN GROUP (ORDER BY reason) AS reason, "
            "  CAST(ST_Centroid(ST_Collect(CAST(location AS geometry))) AS geography) AS centre "
            "  FROM pts WHERE c IS NOT NULL GROUP BY c) "
            "SELECT g.n, g.v, g.mins, g.open_n, g.first_at, g.last_at, g.gov, g.reason, "
            "  ST_Y(CAST(g.centre AS geometry)), ST_X(CAST(g.centre AS geometry)), "
            "  (SELECT max(ST_Distance(p.location, g.centre)) FROM pts p WHERE p.c = g.c) "
            "FROM g ORDER BY g.n DESC, g.mins DESC LIMIT :limit"
        ),
        params,
    )
    return [
        {
            "lat": round(float(r[8]), 6),
            "lon": round(float(r[9]), 6),
            "stops": int(r[0]),
            "vehicles": int(r[1]),
            "hours": round(float(r[2] or 0) / 60, 1),
            "open": int(r[3]),
            "first_at": r[4],
            "last_at": r[5],
            "gouvernorat_code": int(r[6]),
            "reason": r[7],
            "radius_m": min(10_000, max(int(s.stop_radius_m), int(-(-float(r[10] or 0) // 10) * 10) + 20)),
        }
        for r in rows
    ]


async def stop_in_scope(session: AsyncSession, principal: Principal, stop_id: uuid.UUID) -> Stop:
    row = await session.get(Stop, stop_id)
    if row is None or (not principal.is_national and row.gouvernorat_code != principal.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


async def review(
    session: AsyncSession,
    principal: Principal,
    stop_id: uuid.UUID,
    outcome: str,
    incident_id: uuid.UUID | None,
    reason: str | None,
    note: str | None,
    by: str,
    by_name: str | None,
) -> Stop:
    """The room's verdict on a stop to verify. An intervention is recorded the usual way first, then named here: the
    stop never becomes one by itself."""
    row = await stop_in_scope(session, principal, stop_id)
    if row.state in domain.STOP_REVIEWED:
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    if row.state != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "stop_recorded")
    if outcome == "intervention":
        if incident_id is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "incident_required")
        incident = await session.get(Incident, incident_id)
        if incident is None or (
            not principal.is_national and incident.gouvernorat_code not in (None, principal.gouvernorat_code)
        ):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "incident_not_found")
        row.incident_id, row.reason = incident_id, None
    else:
        if reason not in domain.STOP_REASONS:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
        row.reason = reason
    row.state, row.note = outcome, (note or "").strip() or None
    row.reviewed_by, row.reviewed_by_name, row.reviewed_at = by, by_name, datetime.now(UTC)
    row.updated_at = datetime.now(UTC)
    await session.flush()
    return row


async def candidates(session: AsyncSession, principal: Principal, stop_id: uuid.UUID) -> list[dict[str, Any]]:
    """The interventions the room may name at a review: recorded within ``CANDIDATE_M`` of the stop, opened from
    ``CANDIDATE_BEFORE`` before it until its end, nearest first."""
    row = await stop_in_scope(session, principal, stop_id)
    rows = await session.execute(
        text(
            "SELECT i.id, i.category, i.status, i.opened_at, round(ST_Distance(i.centroid, s.location)) "
            "FROM tracking.stop s JOIN ops.incident i ON i.centroid IS NOT NULL "
            "AND ST_DWithin(i.centroid, s.location, :m) AND i.opened_at >= s.started_at - CAST(:before AS interval) "
            "AND i.opened_at <= s.ended_at AND i.status NOT IN ('merged', 'dissolved') "
            "WHERE s.id = :sid ORDER BY ST_Distance(i.centroid, s.location), i.opened_at DESC LIMIT 10"
        ),
        {"sid": row.id, "m": CANDIDATE_M, "before": CANDIDATE_BEFORE},
    )
    return [
        {"id": r[0], "category": r[1], "status": r[2], "opened_at": r[3], "distance_m": int(r[4] or 0)} for r in rows
    ]


async def to_verify(session: AsyncSession, codes: list[int], *, limit: int = 20) -> dict[str, Any]:
    """The decision window: probable interventions not recorded in the last days, long enough to be asked about."""
    s = await fleet.settings(session)
    since = datetime.now(UTC) - timedelta(days=domain.STOP_WINDOW_DAYS)
    where = ["s.state = 'open'", "s.class = 'probable'", "s.minutes >= :m", "s.started_at >= :since"]
    params: dict[str, Any] = {"m": s.stop_alert_minutes, "since": since, "limit": limit}
    if codes:
        where.append("s.gouvernorat_code = ANY(CAST(:codes AS smallint[]))")
        params["codes"] = codes
    clause = " AND ".join(where)
    total = await session.scalar(text(f"SELECT count(*) FROM tracking.stop s WHERE {clause}"), params)  # noqa: S608 (constant SQL fragments, values are bound)
    rows = await session.execute(
        text(
            "SELECT s.id, s.resource_id, r.code, r.label, s.gouvernorat_code, s.started_at, s.ended_at, s.minutes, "  # noqa: S608 (constant SQL fragments, values are bound)
            "s.lat, s.lon, s.nearby_incident_id IS NOT NULL FROM tracking.stop s "
            f"JOIN ops.resource r ON r.id = s.resource_id WHERE {clause} ORDER BY s.started_at DESC LIMIT :limit"
        ),
        params,
    )
    return {
        "total": int(total or 0),
        "min_minutes": s.stop_alert_minutes,
        "days": domain.STOP_WINDOW_DAYS,
        "items": [
            {
                "id": r[0],
                "resource_id": r[1],
                "code": r[2],
                "label": r[3],
                "gouvernorat_code": int(r[4]),
                "started_at": r[5],
                "ended_at": r[6],
                "minutes": int(r[7]),
                "lat": float(r[8]),
                "lon": float(r[9]),
                "nearby": bool(r[10]),
            }
            for r in rows
        ],
    }


# ---------------------------------------------------------------- excluded sites


async def site_list(
    session: AsyncSession, principal: Principal, gouvernorat: int | None = None, *, archived: bool = False
) -> list[dict[str, Any]]:
    from geoalchemy2 import Geometry
    from sqlalchemy import cast

    g = cast(StopSite.location, Geometry)
    q = select(StopSite, func.ST_Y(g), func.ST_X(g)).order_by(StopSite.gouvernorat_code, StopSite.name)
    if not archived:
        q = q.where(StopSite.state == "active")
    if not principal.is_national:
        q = q.where(StopSite.gouvernorat_code == principal.gouvernorat_code)
    elif gouvernorat is not None:
        q = q.where(StopSite.gouvernorat_code == gouvernorat)
    return [site_out(row, float(la), float(lo)) for row, la, lo in await session.execute(q)]


def site_out(row: StopSite, lat: float, lon: float) -> dict[str, Any]:
    return {
        "id": row.id,
        "gouvernorat_code": row.gouvernorat_code,
        "name": row.name,
        "kind": row.kind,
        "lat": lat,
        "lon": lon,
        "radius_m": row.radius_m,
        "note": row.note,
        "state": row.state,
        "created_by_name": row.created_by_name,
        "updated_by_name": row.updated_by_name,
        "updated_at": row.updated_at,
    }


async def site_in_scope(session: AsyncSession, principal: Principal, site_id: uuid.UUID) -> StopSite:
    row = await session.get(StopSite, site_id)
    if row is None or (not principal.is_national and row.gouvernorat_code != principal.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if row.state == "archived":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    return row
