"""Actual incident locations, IL1 (docs/phase-il/design-il.md): recorded at the arrival on scene, read as places, and
the general count of the interventions compared between two or three periods.

Counts and places only: an intervention's place, never a reporter, a victim or a phone number.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog
from fastapi import HTTPException, status
from geoalchemy2 import Geography, Geometry
from sqlalchemy import cast, func, select, text
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.address_warnings import service as aw
from app.modules.address_warnings.models import Category as AwCategory
from app.modules.address_warnings.models import Marker
from app.modules.analytics import domain as analytics_domain
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.incident_sites import domain
from app.modules.incident_sites.domain import Place, Point, Settings, SiteKind
from app.modules.ops.models import Assignment, Incident, IncidentSite, Resource, Unit
from app.modules.settings import service as settings_service

log = structlog.get_logger(__name__)

AW_CATEGORY = "rep"
MAX_POINTS = 50_000


async def read_settings(session: AsyncSession) -> Settings:
    return Settings.model_validate(await settings_service.get(session, domain.SETTING))


# ---------------------------------------------------------------- recording (rule 1)


async def record_arrival(
    session: AsyncSession,
    assignment: Assignment,
    lat: float | None,
    lon: float | None,
    accuracy_m: float | None,
    at: datetime,
) -> None:
    """«وصلت لمكان الحادث»: keep where the intervention really happened, from the first vehicle that arrives. A later
    vehicle changes nothing; an earlier one sent late (a phone without network) takes the place of the one kept."""
    if await features.off(domain.AXIS):
        return
    rules = await read_settings(session)
    incident = (
        await session.execute(
            select(
                Incident.gouvernorat_code,
                func.ST_Y(cast(Incident.centroid, Geometry)),
                func.ST_X(cast(Incident.centroid, Geometry)),
            ).where(Incident.id == assignment.incident_id)
        )
    ).one_or_none()
    if incident is None:
        return
    code, rlat, rlon = incident
    report = (float(rlat), float(rlon)) if rlat is not None and rlon is not None else None
    found = domain.located(lat, lon, accuracy_m, report, rules.accuracy_max_m)
    if found is None:
        return
    plat, plon, source = found
    unit_id = (
        await session.scalar(select(Resource.unit_id).where(Resource.id == assignment.resource_id))
        if assignment.resource_id is not None
        else None
    )
    values = {
        "incident_id": assignment.incident_id,
        "assignment_id": assignment.id,
        "resource_id": assignment.resource_id,
        "unit_id": unit_id,
        "gouvernorat_code": code,
        "at": at,
        "location": func.ST_SetSRID(func.ST_MakePoint(plon, plat), 4326),
        "accuracy_m": accuracy_m,
        "source": source,
        "approximate": source == "report",
    }
    stmt = pg_insert(IncidentSite).values(**values)
    stmt = stmt.on_conflict_do_update(
        index_elements=[IncidentSite.incident_id],
        set_={k: stmt.excluded[k] for k in values if k != "incident_id"} | {"recorded_at": func.now()},
        where=IncidentSite.at > stmt.excluded.at,
    )
    await session.execute(stmt)
    log.info("incident_site.recorded", incident=str(assignment.incident_id), source=source)


# ---------------------------------------------------------------- reading (rules 2 to 4)


@dataclass(frozen=True)
class Filter:
    codes: list[int]
    start: date
    end: date
    kinds: frozenset[str] = frozenset()
    unit_id: uuid.UUID | None = None


def _bounds(start: date, end: date) -> tuple[datetime, datetime]:
    return analytics_domain.day_start(start), analytics_domain.day_start(end + timedelta(days=1))


async def points(session: AsyncSession, f: Filter) -> list[Point]:
    t0, t1 = _bounds(f.start, f.end)
    query = (
        select(
            IncidentSite.incident_id,
            IncidentSite.at,
            func.ST_Y(cast(IncidentSite.location, Geometry)),
            func.ST_X(cast(IncidentSite.location, Geometry)),
            IncidentSite.accuracy_m,
            IncidentSite.approximate,
            Incident.category,
            Incident.classification,
            IncidentSite.gouvernorat_code,
            IncidentSite.unit_id,
            Unit.name_ar,
            Resource.label,
            Incident.title,
        )
        .join(Incident, Incident.id == IncidentSite.incident_id)
        .outerjoin(Unit, Unit.id == IncidentSite.unit_id)
        .outerjoin(Resource, Resource.id == IncidentSite.resource_id)
        .where(IncidentSite.at >= t0, IncidentSite.at < t1, Incident.merged_into.is_(None))
        .order_by(IncidentSite.at)
        .limit(MAX_POINTS)
    )
    if f.codes:
        query = query.where(IncidentSite.gouvernorat_code.in_(f.codes))
    if f.unit_id is not None:
        query = query.where(IncidentSite.unit_id == f.unit_id)
    rows = (await session.execute(query)).all()
    return [
        Point(
            incident_id=r[0],
            at=r[1],
            lat=float(r[2]),
            lon=float(r[3]),
            accuracy_m=r[4],
            approximate=r[5],
            category=r[6],
            classification=r[7],
            gouvernorat_code=r[8],
            unit_id=r[9],
            unit=r[10],
            vehicle=r[11],
            title=r[12],
        )
        for r in rows
    ]


def _recent(place: Place, rules: Settings, now: datetime) -> int:
    since = now - timedelta(days=round(rules.repeat_months * 30.44))
    return sum(1 for p in place.points if p.at >= since)


async def _marked(session: AsyncSession, places: list[Place], rules: Settings) -> dict[str, uuid.UUID]:
    """The places already marked (pending or active) in the dangerous addresses, so they are not proposed twice."""
    if not places:
        return {}
    out: dict[str, uuid.UUID] = {}
    for place in places:
        radius = place.kind.radius_m or rules.radius_m
        here = cast(func.ST_SetSRID(func.ST_MakePoint(place.lon, place.lat), 4326), Geography)
        found = await session.scalar(
            select(Marker.id)
            .where(
                Marker.category == AW_CATEGORY,
                Marker.status.in_(("pending", "active")),
                func.ST_DWithin(Marker.location, here, radius),
            )
            .limit(1)
        )
        if found is not None:
            out[place.key] = found
    return out


def _kind_out(k: SiteKind) -> dict[str, Any]:
    return k.model_dump(mode="json")


def _place_out(
    place: Place, rules: Settings, now: datetime, marked: dict[str, uuid.UUID], events: bool = False
) -> dict[str, Any]:
    recurring = place.count >= rules.repeat
    out: dict[str, Any] = {
        "key": place.key,
        "kind": place.kind.key,
        "lat": round(place.lat, 6),
        "lon": round(place.lon, 6),
        "count": place.count,
        "approximate": place.approximate,
        "recurring": recurring,
        "first": place.first,
        "last": place.last,
        "units": sorted({p.unit for p in place.points if p.unit}),
        "gouvernorat_code": place.points[0].gouvernorat_code,
        "suggest": bool(place.kind.suggest_aw and _recent(place, rules, now) >= rules.repeat),
        "aw_marker_id": marked.get(place.key),
    }
    if events:
        out["events"] = [
            {
                "incident_id": p.incident_id,
                "at": p.at,
                "title": p.title,
                "unit": p.unit,
                "vehicle": p.vehicle,
                "accuracy_m": p.accuracy_m,
                "approximate": p.approximate,
                "lat": round(p.lat, 6),
                "lon": round(p.lon, 6),
            }
            for p in sorted(place.points, key=lambda p: p.at, reverse=True)
        ]
    return out


async def places(session: AsyncSession, f: Filter) -> tuple[Settings, list[Place]]:
    rules = await read_settings(session)
    merged = domain.merge(await points(session, f), rules)
    if f.kinds:
        merged = [p for p in merged if p.kind.key in f.kinds]
    return rules, merged


async def board(session: AsyncSession, f: Filter) -> dict[str, Any]:
    rules, merged = await places(session, f)
    now = datetime.now(UTC)
    marked = await _marked(session, [p for p in merged if p.count >= rules.repeat and p.kind.suggest_aw], rules)
    by_kind: dict[str, dict[str, int]] = {}
    for p in merged:
        row = by_kind.setdefault(p.kind.key, {"interventions": 0, "places": 0, "recurring": 0})
        row["interventions"] += p.count
        row["places"] += 1
        row["recurring"] += int(p.count >= rules.repeat)
    return {
        "from": f.start,
        "to": f.end,
        "rules": rules.model_dump(mode="json", exclude={"kinds"}),
        "kinds": [_kind_out(k) for k in rules.kinds if k.shown],
        "totals": {
            "interventions": sum(p.count for p in merged),
            "places": len(merged),
            "recurring": sum(1 for p in merged if p.count >= rules.repeat),
            "approximate": sum(1 for p in merged for x in p.points if x.approximate),
        },
        "by_kind": [{"kind": k, **v} for k, v in by_kind.items()],
        "places": [_place_out(p, rules, now, marked) for p in sorted(merged, key=lambda p: (-p.count, p.key))],
    }


async def place(session: AsyncSession, f: Filter, key: str) -> dict[str, Any]:
    rules, merged = await places(session, f)
    found = next((p for p in merged if p.key == key), None)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "place_not_found")
    marked = await _marked(session, [found], rules)
    return _place_out(found, rules, datetime.now(UTC), marked, events=True)


async def details(session: AsyncSession, f: Filter, limit: int = 5000) -> list[dict[str, Any]]:
    """Every place with its interventions, computed once (the Excel export)."""
    rules, merged = await places(session, f)
    now = datetime.now(UTC)
    ordered = sorted(merged, key=lambda p: (-p.count, p.key))[:limit]
    return [_place_out(p, rules, now, {}, events=True) for p in ordered]


async def suggest(session: AsyncSession, principal: Principal, f: Filter, key: str, address: str) -> dict[str, Any]:
    """Rule 4: a recurring place proposed to the dangerous addresses (OS8), pending until a decision there."""
    rules, merged = await places(session, f)
    found = next((p for p in merged if p.key == key), None)
    if found is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "place_not_found")
    now = datetime.now(UTC)
    if not (found.kind.suggest_aw and _recent(found, rules, now) >= rules.repeat):
        raise HTTPException(status.HTTP_409_CONFLICT, "place_not_recurring")
    if await _marked(session, [found], rules):
        raise HTTPException(status.HTTP_409_CONFLICT, "place_already_marked")
    category = await session.get(AwCategory, AW_CATEGORY)
    if category is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "aw_category_missing")
    code = found.points[0].gouvernorat_code
    if principal.gouvernorat_code is not None and code != principal.gouvernorat_code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "outside_gouvernorat")
    first, last = found.first.astimezone(aw.TUNIS), found.last.astimezone(aw.TUNIS)
    description = (
        f"{found.kind.names.ar}: {found.count} تدخلات في المكان نفسه بين {first:%d/%m/%Y} و{last:%d/%m/%Y} "
        "(سجل المواقع الفعلية)"
    )
    marker = Marker(
        category=AW_CATEGORY,
        gouvernorat_code=code,
        location=aw._point(found.lat, found.lon),
        address=address,
        description=description[:500],
        source="sites",
        source_ref=key[:200],
        team_visible=category.team,
        review_on=aw.add_months(aw.today(), category.review_months),
        status="pending",
        created_by=audit.actor_of(principal),
        created_by_name=aw._name(principal),
    )
    session.add(marker)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="incident_sites.suggest",
        target=f"aw_marker:{marker.id}",
        details={"kind": found.kind.key, "count": found.count},
        gouvernorats=[code] if code else None,
    )
    return {"marker_id": marker.id, "status": marker.status}


# ---------------------------------------------------------------- the general count, two or three periods


async def _counts(
    session: AsyncSession, codes: list[int], start: date, end: date
) -> dict[tuple[str, str | None, int | None], int]:
    t0, t1 = _bounds(start, end)
    params: dict[str, Any] = {"t0": t0, "t1": t1}
    where = "i.opened_at >= :t0 AND i.opened_at < :t1 AND i.merged_into IS NULL"
    if codes:
        where += " AND i.gouvernorat_code = ANY(CAST(:codes AS smallint[]))"
        params["codes"] = codes
    query = (
        "SELECT i.category, i.classification, i.gouvernorat_code, count(*) FROM ops.incident i "  # noqa: S608 (constant SQL fragments, values are bound)
        f"WHERE {where} GROUP BY 1, 2, 3"
    )
    result = await session.execute(text(query), params)
    return {(str(c), cl, g): int(n) for c, cl, g, n in result.all()}


def _pct(part: int, whole: int) -> float | None:
    return round(part * 100.0 / whole, 1) if whole else None


def _change(now: int, base: int) -> float | None:
    return round((now - base) * 100.0 / base, 1) if base else None


async def compare(
    session: AsyncSession, codes: list[int], periods: list[tuple[date, date]], kinds: frozenset[str]
) -> dict[str, Any]:
    """How many interventions, and what share, of each kind in each period; then per gouvernorat. Each period beside
    the first one (the change in percent), and per 30 days so that periods of different lengths compare."""
    from app.modules.geo.models import Gouvernorat

    rules = await read_settings(session)
    shown = [k for k in rules.kinds if k.shown and (not kinds or k.key in kinds)]
    keys = [k.key for k in shown]
    per_period: list[dict[tuple[str, int | None], int]] = []
    totals: list[int] = []
    for start, end in periods:
        rows = await _counts(session, codes, start, end)
        bucket: dict[tuple[str, int | None], int] = {}
        for (category, classification, code), n in rows.items():
            kind = domain.kind_of(rules.kinds, category, classification)
            if kind is None or kind.key not in keys:
                continue
            bucket[(kind.key, code)] = bucket.get((kind.key, code), 0) + n
        per_period.append(bucket)
        totals.append(sum(bucket.values()))
    days = [(end - start).days + 1 for start, end in periods]

    def series(values: list[int]) -> dict[str, Any]:
        return {
            "counts": values,
            "per_30_days": [round(v * 30.0 / d, 1) for v, d in zip(values, days, strict=True)],
            "change_pct": [None, *(_change(v, values[0]) for v in values[1:])],
        }

    kind_rows = []
    for k in shown:
        values = [sum(n for (kk, _), n in b.items() if kk == k.key) for b in per_period]
        kind_rows.append(
            {"kind": k.key, **series(values), "share_pct": [_pct(v, t) for v, t in zip(values, totals, strict=True)]}
        )
    names = dict((await session.execute(select(Gouvernorat.code, Gouvernorat.name_ar))).all())
    gov_codes = sorted({c for b in per_period for (_, c) in b if c is not None})
    gov_rows = []
    for code in gov_codes:
        values = [sum(n for (_, c), n in b.items() if c == code) for b in per_period]
        gov_rows.append(
            {
                "gouvernorat_code": code,
                "name_ar": names.get(code),
                **series(values),
                "share_pct": [_pct(v, t) for v, t in zip(values, totals, strict=True)],
            }
        )
    gov_rows.sort(key=lambda r: -r["counts"][0] if r["counts"] else 0)
    return {
        "periods": [
            {"from": s, "to": e, "days": d, "total": t} for (s, e), d, t in zip(periods, days, totals, strict=True)
        ],
        "total": series(totals),
        "kinds": kind_rows,
        "gouvernorats": gov_rows,
        "kind_defs": [_kind_out(k) for k in shown],
    }
