"""OS11 package B (Yamen 2026-11-19, additions/31-traccar screens 9, 12-14, 19-22): the odometer board and its
correction, the oil changes and their reminders, the fuel vouchers and the costs of the vehicles.

* One odometer per vehicle, the one its card holds (``ops.resource.odometer_km``): the tracker's reading plus the gap of
  the last correction (``tracking.odo_fix``), or the reading the unit typed for a vehicle without a tracker, or a
  mission's odometer. It is kept once a day (``tracking.odo_day``), so a distance between two dates is the difference of
  two kept readings, and nothing computed before a correction changes.
* Oil: the first change a room records starts the count; the next is due ``plan_km`` later (the plan of the vehicle's
  type, else the default). The first reminder comes ``oil_first_km`` before, then every ``oil_step_km``, then «overrun»
  until a change is recorded.
* Fuel: no refuel without a voucher (number, litres authorised, vehicle). A voucher is used once, by the vehicle it
  names, for at most its litres, then closed; the cost of the refuel is the litres at the price of that day.
* Costs: fuel (the vouchers used) and oil (the changes) are entered here; maintenance and parts are read from the
  existing maintenance card (OS3 ``ops.vehicle_event``), never typed again. The consumables of the missions (OS6) stay
  in their own sheet.
"""

import uuid
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from sqlalchemy import Date, and_, cast, func, select, text
from sqlalchemy.dialects.postgresql import distinct_on, insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.decision.domain import TRUCK_KINDS
from app.modules.ops.models import Assignment, Resource, Unit, VehicleEvent
from app.modules.tracking.models import (
    Device,
    Fix,
    FuelType,
    KindRule,
    OdoDay,
    OdoFix,
    OilChange,
    Settings,
    Voucher,
)

TUNIS = ZoneInfo("Africa/Tunis")
MAX_PERIOD_DAYS = 400
#: The window of the average daily distance that estimates when a vehicle reaches its oil threshold.
PACE_DAYS = 30


def today() -> date:
    return datetime.now(TUNIS).date()


def day_of(at: datetime) -> date:
    return at.astimezone(TUNIS).date()


def profile(kind: str) -> str:
    return "truck" if kind in TRUCK_KINDS else "car"


async def settings(session: AsyncSession) -> Settings:
    row = await session.get(Settings, 1)
    if row is None:
        row = Settings(id=1)
        session.add(row)
        await session.flush()
        await session.refresh(row)
    return row


async def rules(session: AsyncSession) -> dict[str, KindRule]:
    return {r.kind: r for r in await session.scalars(select(KindRule))}


# ---------------------------------------------------------------- the kinds of fuel (migration 0144)

# A vehicle whose type names no fuel takes gasoil (Yamen 2026-11-30: gasoil, gasoil 50, petrol and others).
DEFAULT_FUEL = "gasoil"


async def fuel_types(session: AsyncSession) -> list[FuelType]:
    return list(await session.scalars(select(FuelType).order_by(FuelType.sort, FuelType.key)))


async def fuel_prices(session: AsyncSession) -> dict[str, Decimal]:
    """The price of a litre of each fuel, retired ones included (an old voucher keeps its fuel)."""
    return {f.key: f.price for f in await fuel_types(session)}


async def fuel_names(session: AsyncSession) -> dict[str, str]:
    """The Arabic name of each kind of fuel, for the exported files."""
    return {f.key: f.name.get("ar", f.key) for f in await fuel_types(session)}


def fuel_of(own: str | None, kind: str, rs: dict[str, KindRule]) -> str:
    """The fuel a vehicle takes: its own when it differs from its type, else its type's, else gasoil."""
    if own:
        return own
    rule = rs.get(kind)
    return rule.fuel_type if rule is not None and rule.fuel_type else DEFAULT_FUEL


def price_of(fuel: str | None, prices: dict[str, Decimal]) -> Decimal:
    p = prices.get(fuel or DEFAULT_FUEL)
    if p is None:
        p = prices.get(DEFAULT_FUEL, Decimal("0"))
    return p


def check_period(start: date, end: date) -> None:
    if end < start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_order")
    if (end - start).days > MAX_PERIOD_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_too_long")


# ---------------------------------------------------------------- the vehicles of a scope


@dataclass
class Vehicle:
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    positioning: str
    odometer_km: int | None
    location_at: datetime | None
    location_source: str | None
    lat: float | None = None
    lon: float | None = None
    unit_lat: float | None = None
    unit_lon: float | None = None
    tracked: bool = False
    corrected: bool = False
    extra: dict[str, Any] = field(default_factory=dict)
    # The fuel it takes (its own, else its type's, else gasoil) and whether it is its own (0144).
    fuel_type: str = DEFAULT_FUEL
    fuel_own: str | None = None


async def vehicles(
    session: AsyncSession, principal: Principal, gouvernorat: int | None = None, *, resource_id: uuid.UUID | None = None
) -> list[Vehicle]:
    """The vehicles in service of the caller's scope (a regional account sees its gouvernorat only)."""
    from geoalchemy2 import Geometry

    rg = cast(Resource.location, Geometry)
    ug = cast(Unit.location, Geometry)
    q = (
        select(
            Resource.id,
            Resource.label,
            Resource.code,
            Resource.kind,
            Unit.id,
            Unit.name_ar,
            Unit.gouvernorat_code,
            Resource.positioning,
            Resource.odometer_km,
            Resource.location_at,
            Resource.location_source,
            Resource.fuel_type,
            func.ST_Y(rg),
            func.ST_X(rg),
            func.ST_Y(ug),
            func.ST_X(ug),
        )
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Resource.retired_on.is_(None), Resource.kind.not_in(("drone", "large_extinguisher")))
        .order_by(Unit.gouvernorat_code, Unit.name_ar, Resource.code, Resource.label)
    )
    if not principal.is_national:
        q = q.where(Unit.gouvernorat_code == principal.gouvernorat_code)
    elif gouvernorat is not None:
        q = q.where(Unit.gouvernorat_code == gouvernorat)
    if resource_id is not None:
        q = q.where(Resource.id == resource_id)
    out = [
        Vehicle(
            id=row[0],
            label=row[1],
            code=row[2],
            kind=row[3],
            unit_id=row[4],
            unit_name=row[5],
            gouvernorat_code=int(row[6]),
            positioning=row[7],
            odometer_km=row[8],
            location_at=row[9],
            location_source=row[10],
            fuel_own=row[11],
            lat=float(row[12]) if row[12] is not None else None,
            lon=float(row[13]) if row[13] is not None else None,
            unit_lat=float(row[14]) if row[14] is not None else None,
            unit_lon=float(row[15]) if row[15] is not None else None,
        )
        for row in await session.execute(q)
    ]
    rs = await rules(session) if out else {}
    for v in out:
        v.fuel_type = fuel_of(v.fuel_own, v.kind, rs)
    ids = [v.id for v in out]
    if ids:
        tracked = set(
            await session.scalars(
                select(Device.resource_id).where(Device.resource_id.in_(ids), Device.ignored.is_(False))
            )
        )
        corrected = set(await session.scalars(select(OdoFix.resource_id).where(OdoFix.resource_id.in_(ids))))
        for v in out:
            v.tracked, v.corrected = v.id in tracked, v.id in corrected
    return out


async def in_scope(session: AsyncSession, principal: Principal, resource_id: uuid.UUID) -> Vehicle:
    found = await vehicles(session, principal, resource_id=resource_id)
    if not found:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return found[0]


# ---------------------------------------------------------------- the odometer: corrections and daily readings


async def offset_at(session: AsyncSession, resource_id: uuid.UUID, at: datetime) -> int:
    """The gap of the last correction made for a reading at or before ``at`` (0 without one)."""
    value = await session.scalar(
        select(OdoFix.offset_km)
        .where(OdoFix.resource_id == resource_id, OdoFix.read_at <= at)
        .order_by(OdoFix.read_at.desc(), OdoFix.created_at.desc())
        .limit(1)
    )
    return int(value or 0)


async def keep_day(
    session: AsyncSession,
    resource_id: uuid.UUID,
    gouvernorat_code: int,
    day: date,
    km: int,
    source: str,
    *,
    corrected: bool = False,
) -> None:
    """The vehicle's odometer of that day (the last one of the day wins)."""
    stmt = insert(OdoDay).values(
        resource_id=resource_id, day=day, gouvernorat_code=gouvernorat_code, km=km, source=source, corrected=corrected
    )
    await session.execute(
        stmt.on_conflict_do_update(
            index_elements=[OdoDay.resource_id, OdoDay.day],
            set_={"km": km, "source": source, "corrected": corrected, "gouvernorat_code": gouvernorat_code},
        )
    )


async def tracker_reading(
    session: AsyncSession, resource: Resource, gouvernorat_code: int, raw_km: float, at: datetime
) -> int:
    """A tracker's reading becomes the card's odometer: plus the gap of the last correction, never going back
    (a correction itself may lower it). Kept for the day. Returns the odometer kept."""
    gap = await offset_at(session, resource.id, at)
    km = max(0, int(raw_km) + gap)
    if resource.odometer_km is None or km > resource.odometer_km:
        resource.odometer_km = km
    await keep_day(
        session, resource.id, gouvernorat_code, day_of(at), resource.odometer_km, "tracker", corrected=gap != 0
    )
    return km


async def keep_all(session: AsyncSession, day: date) -> int:
    """Once a day, the odometer of every vehicle that has one and was not read from its tracker that day (a vehicle
    without a tracker: the reading its unit typed or a mission's odometer)."""
    rows = await session.execute(
        select(Resource.id, Unit.gouvernorat_code, Resource.odometer_km)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Resource.retired_on.is_(None), Resource.odometer_km.is_not(None))
        .where(~select(OdoDay.resource_id).where(OdoDay.resource_id == Resource.id, OdoDay.day == day).exists())
    )
    n = 0
    for rid, gov, km in rows:
        await keep_day(session, rid, int(gov), day, int(km or 0), "card")
        n += 1
    return n


async def readings_at(session: AsyncSession, ids: list[uuid.UUID], day: date) -> dict[uuid.UUID, tuple[int, date]]:
    """The odometer kept for each vehicle on ``day`` or the last day before it."""
    if not ids:
        return {}
    rows = await session.execute(
        select(OdoDay.resource_id, OdoDay.km, OdoDay.day)
        .where(OdoDay.resource_id.in_(ids), OdoDay.day <= day)
        .ext(distinct_on(OdoDay.resource_id))
        .order_by(OdoDay.resource_id, OdoDay.day.desc())
    )
    return {rid: (int(km), d) for rid, km, d in rows}


async def first_after(session: AsyncSession, ids: list[uuid.UUID], day: date) -> dict[uuid.UUID, tuple[int, date]]:
    if not ids:
        return {}
    rows = await session.execute(
        select(OdoDay.resource_id, OdoDay.km, OdoDay.day)
        .where(OdoDay.resource_id.in_(ids), OdoDay.day >= day)
        .ext(distinct_on(OdoDay.resource_id))
        .order_by(OdoDay.resource_id, OdoDay.day)
    )
    return {rid: (int(km), d) for rid, km, d in rows}


async def distances(
    session: AsyncSession, vs: list[Vehicle], start: date, end: date
) -> dict[uuid.UUID, tuple[int | None, int | None]]:
    """The odometer at the start of the period (the last reading before it, else the first inside it) and at its end
    (today: the card's odometer), for each vehicle."""
    ids = [v.id for v in vs]
    before = await readings_at(session, ids, start - timedelta(days=1))
    inside = await first_after(session, ids, start)
    at_end = await readings_at(session, ids, end)
    out: dict[uuid.UUID, tuple[int | None, int | None]] = {}
    live = end >= today()
    for v in vs:
        first = before.get(v.id) or inside.get(v.id)
        a = first[0] if first is not None and first[1] <= end else None
        b = v.odometer_km if live and v.odometer_km is not None else (at_end[v.id][0] if v.id in at_end else None)
        out[v.id] = (a, b)
    return out


async def pace(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, float]:
    """The average km a day of each vehicle over the last ``PACE_DAYS`` days."""
    if not ids:
        return {}
    since = today() - timedelta(days=PACE_DAYS)
    rows = await session.execute(
        select(OdoDay.resource_id, func.min(OdoDay.km), func.max(OdoDay.km), func.min(OdoDay.day), func.max(OdoDay.day))
        .where(OdoDay.resource_id.in_(ids), OdoDay.day >= since)
        .group_by(OdoDay.resource_id)
    )
    out: dict[uuid.UUID, float] = {}
    for rid, lo, hi, d0, d1 in rows:
        days = (d1 - d0).days
        if days > 0 and hi >= lo:
            out[rid] = (hi - lo) / days
    return out


async def card_read_on(session: AsyncSession, vs: list[Vehicle]) -> dict[uuid.UUID, date]:
    """For a vehicle without a tracker, since when its odometer has its present value (the date of its last reading)."""
    pairs = [(v.id, v.odometer_km) for v in vs if not v.tracked and v.odometer_km is not None]
    if not pairs:
        return {}
    ids = [p[0] for p in pairs]
    km_of = dict(pairs)
    rows = await session.execute(
        select(OdoDay.resource_id, OdoDay.km, func.min(OdoDay.day))
        .where(OdoDay.resource_id.in_(ids))
        .group_by(OdoDay.resource_id, OdoDay.km)
    )
    return {rid: d for rid, km, d in rows if km_of.get(rid) == km}


async def board(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None = None
) -> list[dict[str, Any]]:
    """The odometer board: where each vehicle is now, its odometer at both ends of the period and the distance."""
    check_period(start, end)
    vs = await vehicles(session, principal, gouvernorat)
    dist = await distances(session, vs, start, end)
    days = max(1, (min(end, today()) - start).days + 1)
    out = []
    for v in vs:
        a, b = dist[v.id]
        km = b - a if a is not None and b is not None and b >= a else None
        out.append(
            {
                "id": v.id,
                "label": v.label,
                "code": v.code,
                "kind": v.kind,
                "unit_name": v.unit_name,
                "gouvernorat_code": v.gouvernorat_code,
                "positioning": v.positioning,
                "tracked": v.tracked,
                "corrected": v.corrected,
                "location": {"lat": v.lat, "lon": v.lon} if v.lat is not None and v.lon is not None else None,
                "location_at": v.location_at,
                "location_source": v.location_source,
                "odometer_start": a,
                "odometer_end": b,
                "km": km,
                "km_day": round(km / days, 1) if km is not None else None,
            }
        )
    return out


async def correct(
    session: AsyncSession,
    principal: Principal,
    resource_id: uuid.UUID,
    correct_km: int,
    read_at: datetime,
    reason: str,
    actor: str,
    actor_name: str | None,
) -> OdoFix:
    """The system administrator writes the right reading of a tracker's odometer: the gap with the tracker's raw
    reading is kept and added to every later reading; the card's odometer takes the right reading at once."""
    v = await in_scope(session, principal, resource_id)
    fix = await session.get(Fix, resource_id)
    if fix is None or fix.odometer_km is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_tracker_odometer")
    if read_at > datetime.now(UTC) + timedelta(minutes=5):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "read_in_future")
    raw = Decimal(fix.odometer_km)
    row = OdoFix(
        resource_id=resource_id,
        gouvernorat_code=v.gouvernorat_code,
        read_at=read_at,
        tracker_km=raw,
        correct_km=correct_km,
        offset_km=correct_km - int(raw),
        reason=reason.strip(),
        created_by=actor,
        created_by_name=actor_name,
    )
    session.add(row)
    resource = await session.get(Resource, resource_id, with_for_update=True)
    assert resource is not None
    resource.odometer_km = correct_km
    await session.flush()
    await keep_day(
        session, resource_id, v.gouvernorat_code, day_of(datetime.now(UTC)), correct_km, "tracker",
        corrected=row.offset_km != 0,
    )  # fmt: skip
    return row


async def corrections(
    session: AsyncSession, principal: Principal, resource_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    q = (
        select(OdoFix, Resource.label, Resource.code, Resource.kind)
        .join(Resource, Resource.id == OdoFix.resource_id)
        .order_by(OdoFix.created_at.desc())
        .limit(500)
    )
    if not principal.is_national:
        q = q.where(OdoFix.gouvernorat_code == principal.gouvernorat_code)
    if resource_id is not None:
        q = q.where(OdoFix.resource_id == resource_id)
    return [
        {
            "id": f.id,
            "resource_id": f.resource_id,
            "label": label,
            "code": code,
            "kind": kind,
            "gouvernorat_code": f.gouvernorat_code,
            "read_at": f.read_at,
            "tracker_km": float(f.tracker_km),
            "offset_km": f.offset_km,
            "correct_km": f.correct_km,
            "reason": f.reason,
            "created_by_name": f.created_by_name,
            "created_at": f.created_at,
        }
        for f, label, code, kind in await session.execute(q)
    ]


# ---------------------------------------------------------------- oil


def plan_of(kind: str, s: Settings, rs: dict[str, KindRule]) -> int:
    r = rs.get(kind)
    return int(r.oil_km) if r is not None and r.oil_km else int(s.oil_default_km)


def oil_state(left: int, s: Settings) -> str:
    if left < 0:
        return "over"
    if left <= s.oil_first_km:
        return "due"
    return "ok"


async def last_changes(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, OilChange]:
    if not ids:
        return {}
    rows = await session.scalars(
        select(OilChange)
        .where(OilChange.resource_id.in_(ids))
        .ext(distinct_on(OilChange.resource_id))
        .order_by(OilChange.resource_id, OilChange.done_on.desc(), OilChange.created_at.desc())
    )
    return {c.resource_id: c for c in rows}


async def over_since(session: AsyncSession, resource_id: uuid.UUID, threshold: int) -> date | None:
    value = await session.scalar(
        select(func.min(OdoDay.day)).where(OdoDay.resource_id == resource_id, OdoDay.km > threshold)
    )
    return value if isinstance(value, date) else None


async def oil(
    session: AsyncSession, principal: Principal, gouvernorat: int | None = None, resource_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    """Each vehicle of the scope against its oil plan: since the last change, what is left, when it gets there."""
    s = await settings(session)
    rs = await rules(session)
    vs = await vehicles(session, principal, gouvernorat, resource_id=resource_id)
    ids = [v.id for v in vs]
    last = await last_changes(session, ids)
    speed = await pace(session, ids)
    read_on = await card_read_on(session, vs)
    now_day = today()
    out = []
    for v in vs:
        c = last.get(v.id)
        row: dict[str, Any] = {
            "id": v.id,
            "label": v.label,
            "code": v.code,
            "kind": v.kind,
            "profile": profile(v.kind),
            "unit_name": v.unit_name,
            "gouvernorat_code": v.gouvernorat_code,
            "tracked": v.tracked,
            "corrected": v.corrected,
            "odometer_km": v.odometer_km,
            "plan_km": c.plan_km if c is not None else plan_of(v.kind, s, rs),
            "registered": c is not None,
            "last_on": c.done_on if c is not None else None,
            "last_km": c.odometer_km if c is not None else None,
            "since_km": None,
            "left_km": None,
            "days_left": None,
            "state": "unregistered",
            "next_reminder_km": None,
            "over_since": None,
            "central": False,
            "read_on": read_on.get(v.id),
            "reading_old": False,
            "location": None,
        }
        if not v.tracked and row["read_on"] is not None:
            row["reading_old"] = (now_day - row["read_on"]).days > s.reading_days
        if c is not None and v.odometer_km is not None:
            since = max(0, v.odometer_km - c.odometer_km)
            left = c.plan_km - since
            state = oil_state(left, s)
            per_day = speed.get(v.id)
            row.update(
                since_km=since,
                left_km=left,
                state=state,
                days_left=0 if left <= 0 else (round(left / per_day) if per_day else None),
                next_reminder_km=max(0, (left - 1) // s.oil_step_km * s.oil_step_km) if state == "due" else None,
            )
            if state == "over":
                when = await over_since(session, v.id, c.odometer_km + c.plan_km)
                row["over_since"] = when
                row["central"] = when is not None and (now_day - when).days > s.central_over_days
        elif c is not None:
            row["state"] = "no_odometer"
        if v.tracked and v.lat is not None and v.lon is not None:
            row["location"] = {"lat": v.lat, "lon": v.lon, "at_unit": False}
        elif v.unit_lat is not None and v.unit_lon is not None:
            row["location"] = {"lat": v.unit_lat, "lon": v.unit_lon, "at_unit": True}
        out.append(row)
    order = {"over": 0, "due": 1, "unregistered": 2, "no_odometer": 3, "ok": 4}
    out.sort(key=lambda r: (order[r["state"]], r["left_km"] if r["left_km"] is not None else 0))
    return out


def oil_summary(rows: list[dict[str, Any]], s: Settings, horizon_days: int = 14) -> list[dict[str, Any]]:
    """By gouvernorat, for the maintenance department: the overruns, those due within the horizon, the vehicles not
    registered yet, and the oil to prepare (litres a car or a truck takes, for the overruns and those due)."""
    by: dict[int, dict[str, Any]] = {}
    for r in rows:
        g = by.setdefault(
            r["gouvernorat_code"],
            {"gouvernorat_code": r["gouvernorat_code"], "vehicles": 0, "over": 0, "soon": 0, "unregistered": 0,
             "car_l": 0.0, "truck_l": 0.0, "central": 0},
        )  # fmt: skip
        g["vehicles"] += 1
        soon = r["state"] == "due" or (
            r["state"] == "ok" and r["days_left"] is not None and r["days_left"] <= horizon_days
        )
        if r["state"] == "over":
            g["over"] += 1
            g["central"] += 1 if r["central"] else 0
        elif soon:
            g["soon"] += 1
        elif r["state"] == "unregistered":
            g["unregistered"] += 1
        if r["state"] == "over" or soon:
            if r["profile"] == "truck":
                g["truck_l"] += float(s.oil_truck_l)
            else:
                g["car_l"] += float(s.oil_car_l)
    return sorted(by.values(), key=lambda g: g["gouvernorat_code"])


async def record_oil(
    session: AsyncSession,
    principal: Principal,
    resource_id: uuid.UUID,
    done_on: date,
    odometer_km: int | None,
    plan_km: int | None,
    grade: str | None,
    litres: Decimal | None,
    cost: Decimal | None,
    note: str | None,
    actor: str,
    actor_name: str | None,
) -> OilChange:
    v = await in_scope(session, principal, resource_id)
    if done_on > today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date_in_future")
    km = odometer_km if odometer_km is not None else v.odometer_km
    if km is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "odometer_required")
    if v.odometer_km is not None and km > v.odometer_km + 50:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "odometer_ahead")
    s = await settings(session)
    row = OilChange(
        resource_id=resource_id,
        gouvernorat_code=v.gouvernorat_code,
        done_on=done_on,
        odometer_km=km,
        plan_km=plan_km or plan_of(v.kind, s, await rules(session)),
        grade=grade,
        litres=litres,
        cost=cost,
        note=note,
        created_by=actor,
        created_by_name=actor_name,
    )
    session.add(row)
    if not v.tracked and (v.odometer_km is None or km > v.odometer_km):
        resource = await session.get(Resource, resource_id)
        assert resource is not None
        resource.odometer_km = km
        await keep_day(session, resource_id, v.gouvernorat_code, done_on, km, "card")
    await session.flush()
    return row


async def changes(session: AsyncSession, principal: Principal, resource_id: uuid.UUID) -> list[OilChange]:
    await in_scope(session, principal, resource_id)
    return list(
        await session.scalars(
            select(OilChange)
            .where(OilChange.resource_id == resource_id)
            .order_by(OilChange.done_on.desc(), OilChange.created_at.desc())
        )
    )


async def change_in_scope(session: AsyncSession, principal: Principal, change_id: uuid.UUID) -> OilChange:
    row = await session.get(OilChange, change_id)
    if row is None or not principal.can_access_gouvernorat(row.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


# ---------------------------------------------------------------- fuel vouchers


async def next_number(session: AsyncSession, gouvernorat_code: int, year: int) -> tuple[int, str]:
    """The next number of a directorate's vouchers for the year, never given twice (a lock per directorate and year)."""
    await session.execute(text("SELECT pg_advisory_xact_lock(1137, :k)"), {"k": gouvernorat_code * 10000 + year})
    seq = (
        int(
            await session.scalar(
                select(func.coalesce(func.max(Voucher.seq), 0)).where(
                    Voucher.gouvernorat_code == gouvernorat_code, Voucher.year == year
                )
            )
            or 0
        )
        + 1
    )
    return seq, f"J-{year}-{seq:04d}"


async def issue(
    session: AsyncSession,
    principal: Principal,
    resource_id: uuid.UUID,
    litres: int,
    issued_on: date,
    actor: str,
    actor_name: str | None,
) -> Voucher:
    v = await in_scope(session, principal, resource_id)
    rule = (await rules(session)).get(v.kind)
    if rule is not None and rule.tank_l and litres > rule.tank_l:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "over_tank")
    if issued_on > today() + timedelta(days=1):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date_in_future")
    seq, number = await next_number(session, v.gouvernorat_code, issued_on.year)
    row = Voucher(
        gouvernorat_code=v.gouvernorat_code,
        year=issued_on.year,
        seq=seq,
        number=number,
        resource_id=resource_id,
        litres=litres,
        fuel_type=v.fuel_type,
        issued_on=issued_on,
        issued_by=actor,
        issued_by_name=actor_name,
    )
    session.add(row)
    await session.flush()
    return row


async def voucher_in_scope(session: AsyncSession, principal: Principal, voucher_id: uuid.UUID) -> Voucher:
    row = await session.get(Voucher, voucher_id)
    # Another directorate's voucher is not found, as its vehicle.
    if row is None or not principal.can_access_gouvernorat(row.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


def _open(row: Voucher) -> None:
    if row.state == "used":
        raise HTTPException(status.HTTP_409_CONFLICT, "voucher_used")
    if row.state == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "voucher_cancelled")


async def refuel(
    session: AsyncSession,
    principal: Principal,
    voucher_id: uuid.UUID,
    resource_id: uuid.UUID,
    litres_given: Decimal,
    used_on: date,
    odometer_km: int | None,
    station: str | None,
    actor_name: str | None,
) -> Voucher:
    """The refuel the voucher authorises: its vehicle only, at most its litres, once. The voucher closes with it."""
    row = await voucher_in_scope(session, principal, voucher_id)
    _open(row)
    if resource_id != row.resource_id:
        raise HTTPException(status.HTTP_409_CONFLICT, "wrong_vehicle")
    if litres_given > row.litres:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "over_authorised")
    if used_on < row.issued_on or used_on > today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "used_on_out_of_range")
    v = await in_scope(session, principal, resource_id)
    km = odometer_km if odometer_km is not None else v.odometer_km
    if km is not None and not v.tracked and (v.odometer_km is None or km > v.odometer_km):
        resource = await session.get(Resource, resource_id)
        assert resource is not None
        resource.odometer_km = km
        await keep_day(session, resource_id, v.gouvernorat_code, used_on, km, "card")
    if row.fuel_type is None:
        row.fuel_type = v.fuel_type
    price = price_of(row.fuel_type, await fuel_prices(session))
    row.state = "used"
    row.used_on = used_on
    row.litres_given = litres_given
    row.odometer_km = km
    row.price = price
    row.cost = (litres_given * price).quantize(Decimal("0.001"))
    row.station = station
    row.used_by_name = actor_name
    row.closed_at = datetime.now(UTC)
    row.updated_at = row.closed_at
    await session.flush()
    return row


async def cancel(session: AsyncSession, principal: Principal, voucher_id: uuid.UUID, reason: str) -> Voucher:
    row = await voucher_in_scope(session, principal, voucher_id)
    _open(row)
    row.state = "cancelled"
    row.cancel_reason = reason.strip()
    row.closed_at = datetime.now(UTC)
    row.updated_at = row.closed_at
    await session.flush()
    return row


async def voucher_list(
    session: AsyncSession,
    principal: Principal,
    start: date,
    end: date,
    gouvernorat: int | None = None,
    state: str | None = None,
) -> list[dict[str, Any]]:
    check_period(start, end)
    s = await settings(session)
    q = (
        select(Voucher, Resource.label, Resource.code, Resource.kind, Unit.name_ar)
        .join(Resource, Resource.id == Voucher.resource_id)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Voucher.issued_on >= start, Voucher.issued_on <= end)
        .order_by(Voucher.issued_on.desc(), Voucher.seq.desc())
    )
    if not principal.is_national:
        q = q.where(Voucher.gouvernorat_code == principal.gouvernorat_code)
    elif gouvernorat is not None:
        q = q.where(Voucher.gouvernorat_code == gouvernorat)
    late_before = today() - timedelta(days=s.voucher_late_days)
    out = []
    for row, label, code, kind, unit in await session.execute(q):
        shown = "late" if row.state == "issued" and row.issued_on < late_before else row.state
        if state is not None and shown != state:
            continue
        out.append(voucher_out(row, label, code, kind, unit, shown))
    return out


def voucher_out(row: Voucher, label: str, code: str | None, kind: str, unit: str, shown: str) -> dict[str, Any]:
    return {
        "id": row.id,
        "number": row.number,
        "gouvernorat_code": row.gouvernorat_code,
        "resource_id": row.resource_id,
        "label": label,
        "code": code,
        "kind": kind,
        "unit_name": unit,
        "litres": row.litres,
        "fuel_type": row.fuel_type or DEFAULT_FUEL,
        "issued_on": row.issued_on,
        "issued_by_name": row.issued_by_name,
        "state": shown,
        "used_on": row.used_on,
        "litres_given": float(row.litres_given) if row.litres_given is not None else None,
        "odometer_km": row.odometer_km,
        "cost": float(row.cost) if row.cost is not None else None,
        "station": row.station,
        "used_by_name": row.used_by_name,
        "cancel_reason": row.cancel_reason,
    }


async def voucher_view(session: AsyncSession, principal: Principal, voucher_id: uuid.UUID) -> dict[str, Any]:
    row = await voucher_in_scope(session, principal, voucher_id)
    s = await settings(session)
    found = (
        await session.execute(
            select(Resource.label, Resource.code, Resource.kind, Unit.name_ar)
            .join(Unit, Unit.id == Resource.unit_id)
            .where(Resource.id == row.resource_id)
        )
    ).one()
    late = row.state == "issued" and row.issued_on < today() - timedelta(days=s.voucher_late_days)
    return voucher_out(row, *found, "late" if late else row.state)


# ---------------------------------------------------------------- fuel consumption and anomalies


async def fuel(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None = None
) -> dict[str, Any]:
    """By vehicle over the period: the vouchers used, the litres, the distance, the consumption against the norm of its
    type and the cost; and what deserves a look."""
    check_period(start, end)
    s = await settings(session)
    rs = await rules(session)
    prices = await fuel_prices(session)
    vs = await vehicles(session, principal, gouvernorat)
    by_id = {v.id: v for v in vs}
    dist = await distances(session, vs, start, end)
    used = list(
        await session.scalars(
            select(Voucher)
            .where(
                Voucher.resource_id.in_(list(by_id)),
                Voucher.state == "used",
                Voucher.used_on >= start,
                Voucher.used_on <= end,
            )
            .order_by(Voucher.resource_id, Voucher.used_on, Voucher.closed_at)
        )
    ) if by_id else []  # fmt: skip
    per: dict[uuid.UUID, dict[str, Any]] = {}
    anomalies: list[dict[str, Any]] = []
    previous: dict[uuid.UUID, Voucher] = {}
    for vo in used:
        v = by_id[vo.resource_id]
        p = per.setdefault(vo.resource_id, {"vouchers": 0, "litres": 0.0, "cost": 0.0})
        p["vouchers"] += 1
        p["litres"] += float(vo.litres_given or 0)
        p["cost"] += float(vo.cost or 0)
        rule = rs.get(v.kind)
        if rule is not None and rule.tank_l and vo.litres_given is not None and vo.litres_given > rule.tank_l:
            anomalies.append(
                {"level": "red", "kind": "over_tank", "resource_id": v.id, "label": v.label, "code": v.code,
                 "number": vo.number, "on": vo.used_on, "litres": float(vo.litres_given), "tank_l": rule.tank_l}
            )  # fmt: skip
        before = previous.get(vo.resource_id)
        if (
            v.tracked
            and before is not None
            and before.odometer_km is not None
            and vo.odometer_km is not None
            and vo.odometer_km - before.odometer_km <= 0
        ):
            anomalies.append(
                {"level": "amber", "kind": "no_move", "resource_id": v.id, "label": v.label, "code": v.code,
                 "number": vo.number, "on": vo.used_on, "litres": float(vo.litres_given or 0)}
            )  # fmt: skip
        previous[vo.resource_id] = vo
    rows: list[dict[str, Any]] = []
    for v in vs:
        pv = per.get(v.id)
        a, b = dist[v.id]
        km = b - a if a is not None and b is not None and b >= a else None
        if pv is None and not km:
            continue
        rule = rs.get(v.kind)
        norm = float(rule.fuel_l100) if rule is not None and rule.fuel_l100 is not None else None
        litres = pv["litres"] if pv else 0.0
        real = round(litres / km * 100, 1) if km and litres else None
        dev = round((real / norm - 1) * 100) if real is not None and norm else None
        rows.append(
            {"id": v.id, "label": v.label, "code": v.code, "kind": v.kind, "unit_name": v.unit_name,
             "gouvernorat_code": v.gouvernorat_code, "tracked": v.tracked, "corrected": v.corrected,
             "vouchers": pv["vouchers"] if pv else 0, "litres": round(litres, 1), "km": km, "l100": real, "norm": norm,
             "deviation_pct": dev, "cost": round(pv["cost"], 3) if pv else 0.0, "fuel_type": v.fuel_type}
        )  # fmt: skip
        if dev is not None and dev >= 20:
            anomalies.append(
                {"level": "red", "kind": "over_norm", "resource_id": v.id, "label": v.label, "code": v.code,
                 "l100": real, "norm": norm, "deviation_pct": dev}
            )  # fmt: skip
    read_on = await card_read_on(session, vs)
    for vid in per:
        v = by_id[vid]
        when = read_on.get(vid)
        if not v.tracked and (when is None or (end - when).days > s.reading_days):
            anomalies.append(
                {"level": "amber", "kind": "old_reading", "resource_id": v.id, "label": v.label, "code": v.code,
                 "read_on": when}
            )  # fmt: skip
    late = await voucher_list(
        session, principal, today() - timedelta(days=MAX_PERIOD_DAYS), today(), gouvernorat, "late"
    )
    for vo_row in late:
        anomalies.append(
            {"level": "amber", "kind": "late_voucher", "resource_id": vo_row["resource_id"], "label": vo_row["label"],
             "code": vo_row["code"], "number": vo_row["number"], "on": vo_row["issued_on"],
             "days": (today() - vo_row["issued_on"]).days}
        )  # fmt: skip
    rows.sort(key=lambda r: -(r["deviation_pct"] if r["deviation_pct"] is not None else -999))
    rank = {"red": 0, "amber": 1}
    anomalies.sort(key=lambda a: rank[a["level"]])
    return {
        "rows": rows,
        "anomalies": anomalies,
        "litres": round(sum(r["litres"] for r in rows), 1),
        "cost": round(sum(r["cost"] for r in rows), 3),
        "price": float(price_of(DEFAULT_FUEL, prices)),
        "fuels": by_fuel(rows, prices),
    }


def by_fuel(rows: list[dict[str, Any]], prices: dict[str, Decimal]) -> list[dict[str, Any]]:
    """The litres and their cost by kind of fuel (the rows carry ``fuel_type``, ``litres`` and ``cost``)."""
    out: dict[str, dict[str, Any]] = {}
    for r in rows:
        f = out.setdefault(
            r["fuel_type"],
            {"fuel_type": r["fuel_type"], "price": float(price_of(r["fuel_type"], prices)), "litres": 0.0, "cost": 0.0},
        )
        f["litres"] = round(f["litres"] + (r.get("litres") or 0), 1)
        f["cost"] = round(f["cost"] + (r.get("cost") or 0), 3)
    order = list(prices)
    return sorted(out.values(), key=lambda f: order.index(f["fuel_type"]) if f["fuel_type"] in order else 99)


# ---------------------------------------------------------------- costs


async def _sums(
    session: AsyncSession, ids: list[uuid.UUID], start: date, end: date
) -> dict[uuid.UUID, dict[str, float]]:
    out: dict[uuid.UUID, dict[str, float]] = {}
    if not ids:
        return out

    def add(rid: uuid.UUID, key: str, value: Any) -> None:
        if value:
            row = out.setdefault(rid, {"fuel": 0.0, "oil": 0.0, "maintenance": 0.0, "parts": 0.0})
            row[key] += float(value)

    for rid, v in await session.execute(
        select(Voucher.resource_id, func.sum(Voucher.cost))
        .where(Voucher.resource_id.in_(ids), Voucher.state == "used", Voucher.used_on >= start, Voucher.used_on <= end)
        .group_by(Voucher.resource_id)
    ):
        add(rid, "fuel", v)
    for rid, v in await session.execute(
        select(OilChange.resource_id, func.sum(OilChange.cost))
        .where(OilChange.resource_id.in_(ids), OilChange.done_on >= start, OilChange.done_on <= end)
        .group_by(OilChange.resource_id)
    ):
        add(rid, "oil", v)
    # Maintenance and parts are read from the maintenance card (OS3): the cost of each stay in the workshop.
    day = cast(func.timezone("Africa/Tunis", VehicleEvent.cost_at), Date)
    for rid, labour, external, parts in await session.execute(
        select(
            VehicleEvent.resource_id,
            func.sum(func.coalesce(VehicleEvent.cost_labour, 0)),
            func.sum(func.coalesce(VehicleEvent.cost_external, 0)),
            func.sum(func.coalesce(VehicleEvent.cost_parts, 0)),
        )
        .where(VehicleEvent.resource_id.in_(ids), VehicleEvent.cost_at.is_not(None), and_(day >= start, day <= end))
        .group_by(VehicleEvent.resource_id)
    ):
        add(rid, "maintenance", (labour or 0) + (external or 0))
        add(rid, "parts", parts)
    return out


@dataclass(slots=True)
class Activity:
    """What a vehicle did over a period (Yamen 2026-11-30: «عدد التدخلات لكل وسيلة خلال فترة معينة، المسافة المقطوعة،
    المواد المستهلكة، قطع الغيار إذا تعرضت للإصلاح»): its interventions and missions, the consumables its mission
    records hold, its stays in the workshop that ended in the period and their spare parts. Read from their sources,
    never typed again."""

    incident_ids: set[uuid.UUID] = field(default_factory=set)
    missions: int = 0
    consumables: dict[str, float] = field(default_factory=dict)
    repairs: int = 0
    spare_parts: list[dict[str, Any]] = field(default_factory=list)


async def activity(session: AsyncSession, ids: list[uuid.UUID], start: date, end: date) -> dict[uuid.UUID, Activity]:
    out: dict[uuid.UUID, Activity] = {}
    if not ids:
        return out
    lo = datetime.combine(start, datetime.min.time(), TUNIS).astimezone(UTC)
    hi = datetime.combine(end + timedelta(days=1), datetime.min.time(), TUNIS).astimezone(UTC)
    for rid, incident_id, used in await session.execute(
        select(Assignment.resource_id, Assignment.incident_id, Assignment.consumables).where(
            Assignment.resource_id.in_(ids),
            Assignment.created_at >= lo,
            Assignment.created_at < hi,
            Assignment.status != "cancelled",
        )
    ):
        a = out.setdefault(rid, Activity())
        a.missions += 1
        a.incident_ids.add(incident_id)
        for k, v in (used or {}).items():
            if v:
                a.consumables[k] = round(a.consumables.get(k, 0) + float(v), 3)
    parts: dict[uuid.UUID, dict[tuple[str, str | None, str | None], float]] = {}
    for rid, stay_parts in await session.execute(
        select(VehicleEvent.resource_id, VehicleEvent.parts).where(
            VehicleEvent.resource_id.in_(ids),
            VehicleEvent.kind == "maintenance_end",
            VehicleEvent.created_at >= lo,
            VehicleEvent.created_at < hi,
        )
    ):
        out.setdefault(rid, Activity()).repairs += 1
        for p in stay_parts or []:
            key = (p["name"], p.get("ref"), p.get("unit"))
            parts.setdefault(rid, {})[key] = parts.get(rid, {}).get(key, 0) + float(p["qty"])
    for rid, by in parts.items():
        out[rid].spare_parts = [
            {"name": name, "ref": ref, "unit": unit, "qty": round(qty, 2)} for (name, ref, unit), qty in by.items()
        ]
    return out


async def costs(
    session: AsyncSession,
    principal: Principal,
    start: date,
    end: date,
    cmp_start: date | None = None,
    cmp_end: date | None = None,
    gouvernorat: int | None = None,
) -> dict[str, Any]:
    """The cost of each vehicle over the period (fuel, oil, maintenance, parts), its cost per km, and the same for a
    period to compare with (by default the period of the same length just before)."""
    check_period(start, end)
    if cmp_start is None or cmp_end is None:
        length = (end - start).days + 1
        cmp_end = start - timedelta(days=1)
        cmp_start = cmp_end - timedelta(days=length - 1)
    check_period(cmp_start, cmp_end)
    vs = await vehicles(session, principal, gouvernorat)
    ids = [v.id for v in vs]
    now_sums = await _sums(session, ids, start, end)
    before = await _sums(session, ids, cmp_start, cmp_end)
    dist = await distances(session, vs, start, end)
    did = await activity(session, ids, start, end)
    rows: list[dict[str, Any]] = []
    for v in vs:
        c = now_sums.get(v.id)
        p = before.get(v.id)
        act = did.get(v.id)
        if c is None and p is None and act is None:
            continue
        act = act or Activity()
        c = c or {"fuel": 0.0, "oil": 0.0, "maintenance": 0.0, "parts": 0.0}
        total = round(sum(c.values()), 3)
        prev = round(sum(p.values()), 3) if p else 0.0
        a, b = dist[v.id]
        km = b - a if a is not None and b is not None and b >= a else None
        rows.append(
            {"id": v.id, "label": v.label, "code": v.code, "kind": v.kind, "unit_name": v.unit_name,
             "gouvernorat_code": v.gouvernorat_code, **{k: round(x, 3) for k, x in c.items()}, "total": total,
             "km": km, "per_km": round(total / km, 3) if km else None, "previous": prev,
             "change_pct": round((total / prev - 1) * 100) if prev else None,
             "interventions": len(act.incident_ids), "missions": act.missions, "consumables": act.consumables,
             "repairs": act.repairs, "spare_parts": act.spare_parts}
        )  # fmt: skip
    rows.sort(key=lambda r: -r["total"])
    keys = ("fuel", "oil", "maintenance", "parts", "total", "previous")
    totals: dict[str, Any] = {k: round(sum(r[k] for r in rows), 3) for k in keys}
    totals |= {k: sum(r[k] for r in rows) for k in ("missions", "repairs")}
    # An intervention several vehicles went to counts once in the total.
    totals["interventions"] = len(set().union(*(a.incident_ids for a in did.values())))
    km_all = sum(r["km"] or 0 for r in rows)
    return {
        "start": start,
        "end": end,
        "cmp_start": cmp_start,
        "cmp_end": cmp_end,
        "rows": rows,
        "totals": {**totals, "km": km_all, "per_km": round(totals["total"] / km_all, 3) if km_all else None},
    }


async def accounting_sheets(
    session: AsyncSession, principal: Principal, start: date, end: date, gouvernorat: int | None
) -> list[tuple[str, list[str], list[list[object]]]]:
    """The two sheets the analytical accounting workbook (OS6) gains: the fuel by refuel, and the costs by vehicle."""
    vs = {v.id: v for v in await vehicles(session, principal, gouvernorat)}
    used = list(
        await session.scalars(
            select(Voucher)
            .where(
                Voucher.resource_id.in_(list(vs)),
                Voucher.state == "used",
                Voucher.used_on >= start,
                Voucher.used_on <= end,
            )
            .order_by(Voucher.used_on, Voucher.number)
        )
    ) if vs else []  # fmt: skip
    fuel_rows: list[list[object]] = [
        [str(vo.used_on), vo.number, vs[vo.resource_id].code or "", vs[vo.resource_id].label,
         vs[vo.resource_id].unit_name, vo.litres, float(vo.litres_given or 0), vo.odometer_km,
         float(vo.price or 0), float(vo.cost or 0)]
        for vo in used
    ]  # fmt: skip
    c = await costs(session, principal, start, end, gouvernorat=gouvernorat)
    cost_rows: list[list[object]] = [
        [r["code"] or "", r["label"], r["unit_name"], r["fuel"], r["oil"], r["maintenance"], r["parts"], r["total"],
         r["km"], r["per_km"]]
        for r in c["rows"]
    ]  # fmt: skip
    return [
        ("الوقود", ["التاريخ", "الجذاذة", "الرقم الداخلي", "الوسيلة", "الوحدة", "مرخّص (ل)", "مزوَّد (ل)",
                    "العدّاد (كم)", "سعر اللتر (د)", "الكلفة (د)"], fuel_rows),
        ("تكاليف الوسائل", ["الرقم الداخلي", "الوسيلة", "الوحدة", "الوقود (د)", "الزيوت (د)", "الصيانة (د)",
                            "تغيير القطع (د)", "المجموع (د)", "الكيلومترات", "د/كم"], cost_rows),
    ]  # fmt: skip
