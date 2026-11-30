"""The fuel month (Yamen 2026-11-30, the ideas of the Sfax «Gazoil» application joined to the platform): for each
vehicle of a gouvernorat, what was written, what the GPS read and what is kept for the accounts, then the month's
budget against the balance of the Agilis card.

One source for each figure, never typed twice:

* the km written: the readings people typed (the missions' odometers the tracker did not fill, the odometer read at a
  refuel, the readings the unit typed on the vehicle's card); the km of the GPS: the tracker's daily readings
  (``tracking.odo_day``, source «tracker»), with the share of the month's days they cover;
* the litres: the refuels of the used vouchers, plus the tank at the start of the month, minus the tank at its end;
  the GPS does not measure fuel;
* the hours: the engine or pump hour meters of the missions;
* the price and the norms: the maintenance department's settings.

Which km are kept: a tracked vehicle whose tracker covered the month and whose gap with the km written is within
``gap_pct``: the GPS («match»); a larger gap waits for the maintenance department's decision, with its reason
(«decided»); a vehicle without a tracker, or a tracker that did not cover the month: the km written («no_gps»).

Closing the month writes the figures kept on its lines and freezes them (the closed-record rule): nothing computed
afterwards changes them. The fuel of each mission is then the vehicle's kept litres shared over its missions by their
km and hours at the norms; what no mission explains stays «outside the missions», so the interventions, the units and
the vehicles add up to the same litres, and these to the month's budget.
"""

import uuid
from collections.abc import Iterable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.ops.models import Assignment, Incident, Resource, Unit
from app.modules.tracking import fleet
from app.modules.tracking.models import FuelLine, FuelMonth, OdoDay, Voucher

# Why a line keeps the month from closing.
BLOCKERS = ("dispute", "tank_start", "tank_end", "tank_negative")


def first_day(d: date) -> date:
    return d.replace(day=1)


def next_month(m: date) -> date:
    return (m.replace(day=28) + timedelta(days=4)).replace(day=1)


def previous_month(m: date) -> date:
    return (m - timedelta(days=1)).replace(day=1)


def bounds_utc(m: date) -> tuple[datetime, datetime]:
    """The month in Tunis time, as UTC instants ``[start, end)``."""
    start = datetime(m.year, m.month, 1, tzinfo=fleet.TUNIS).astimezone(UTC)
    n = next_month(m)
    end = datetime(n.year, n.month, 1, tzinfo=fleet.TUNIS).astimezone(UTC)
    return start, end


def _f(v: Decimal | float | int | None) -> float | None:
    return float(v) if v is not None else None


@dataclass(slots=True)
class Line:
    """One vehicle in one month."""

    resource_id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    tracked: bool
    km_declared: int | None = None
    km_gps: int | None = None
    coverage: int | None = None
    gap_pct: int | None = None
    km_kept: int | None = None
    hours: float | None = None
    refuel_l: float = 0.0
    tank_start_l: float | None = None
    tank_start_typed: bool = False
    tank_end_l: float | None = None
    litres: float | None = None
    cost: float | None = None
    status: str = "no_gps"
    out_reason: str | None = None
    decided_km: int | None = None
    decided_reason: str | None = None
    decided_by_name: str | None = None
    missions: int = 0
    l100: float | None = None
    norm_l100: float | None = None
    norm_lh: float | None = None
    issues: list[str] = field(default_factory=list)
    # Its fuel and the price of a litre (0144): frozen at closing.
    fuel_type: str = fleet.DEFAULT_FUEL
    price: float = 0.0

    @property
    def complete(self) -> bool:
        return not any(i in BLOCKERS for i in self.issues)


@dataclass(slots=True)
class Month:
    gouvernorat_code: int
    month: date
    state: str
    row: FuelMonth | None
    price: float
    lines: list[Line]
    carry_in: float | None
    allocation: float
    extra: float
    agilis_balance: float | None
    gap_reason: str | None
    previous_open: bool = False

    @property
    def litres(self) -> float:
        return round(sum(x.litres or 0 for x in self.lines), 1)

    @property
    def consumed(self) -> float:
        return round(sum(x.cost or 0 for x in self.lines), 3)

    def fuels(self) -> list[dict[str, Any]]:
        """The litres and their cost by kind of fuel."""
        out: dict[str, dict[str, Any]] = {}
        for x in self.lines:
            f = out.setdefault(x.fuel_type, {"fuel_type": x.fuel_type, "price": x.price, "litres": 0.0, "cost": 0.0})
            f["litres"] = round(f["litres"] + (x.litres or 0), 1)
            f["cost"] = round(f["cost"] + (x.cost or 0), 3)
        return sorted(out.values(), key=lambda f: (f["fuel_type"] != fleet.DEFAULT_FUEL, f["fuel_type"]))

    @property
    def remaining(self) -> float | None:
        if self.carry_in is None:
            return None
        return round(self.carry_in + self.allocation + self.extra - self.consumed, 3)

    @property
    def agilis_gap(self) -> float | None:
        r = self.remaining
        return round(r - self.agilis_balance, 3) if r is not None and self.agilis_balance is not None else None

    def blockers(self) -> list[str]:
        out = sorted({i for x in self.lines for i in x.issues if i in BLOCKERS})
        if self.carry_in is None:
            out.append("carry_in")
        if self.agilis_balance is None:
            out.append("agilis")
        elif self.agilis_gap and abs(self.agilis_gap) >= 0.001 and not self.gap_reason:
            out.append("gap_reason")
        if self.previous_open:
            out.append("previous_open")
        return out


# ---------------------------------------------------------------- the sources


async def _declared(session: AsyncSession, ids: list[uuid.UUID], m: date) -> dict[uuid.UUID, int | None]:
    """The km written in the month: the highest reading people typed in it, minus the last one before it (or the lowest
    one inside it when none came before)."""
    return {rid: (None if c is None else max(0, c[1] - c[0])) for rid, c in (await counters(session, ids, m)).items()}


async def counters(session: AsyncSession, ids: list[uuid.UUID], m: date) -> dict[uuid.UUID, tuple[int, int] | None]:
    """The odometer at the start and at the end of the month as people wrote it (the official report's «رقم العداد»):
    the last reading before the month (or the lowest inside it), and the highest inside it."""
    _start, end = bounds_utc(m)
    readings: dict[uuid.UUID, list[tuple[date, int]]] = {}

    def add(rid: uuid.UUID, d: date, km: int | None) -> None:
        if km is not None:
            readings.setdefault(rid, []).append((d, int(km)))

    for rid, at, a, b, src in await session.execute(
        select(
            Assignment.resource_id, Assignment.created_at, Assignment.odo_start_km, Assignment.odo_end_km,
            Assignment.time_sources,
        ).where(
            Assignment.resource_id.in_(ids), Assignment.created_at < end, Assignment.status != "cancelled",
            or_(Assignment.odo_start_km.is_not(None), Assignment.odo_end_km.is_not(None)),
        )
    ):  # fmt: skip
        sources = src or {}
        d = fleet.day_of(at)
        if sources.get("odo_start_km") != "tracker":
            add(rid, d, a)
        if sources.get("odo_end_km") != "tracker":
            add(rid, d, b)
    for rid, used_on, km in await session.execute(
        select(Voucher.resource_id, Voucher.used_on, Voucher.odometer_km).where(
            Voucher.resource_id.in_(ids), Voucher.state == "used", Voucher.used_on < next_month(m),
            Voucher.odometer_km.is_not(None),
        )
    ):  # fmt: skip
        if used_on is not None:
            add(rid, used_on, km)
    for rid, d, km in await session.execute(
        select(OdoDay.resource_id, OdoDay.day, OdoDay.km).where(
            OdoDay.resource_id.in_(ids), OdoDay.source == "card", OdoDay.day < next_month(m)
        )
    ):
        add(rid, d, km)
    out: dict[uuid.UUID, tuple[int, int] | None] = {}
    for rid in ids:
        rs = readings.get(rid, [])
        before = [km for d, km in rs if d < m]
        inside = [km for d, km in rs if d >= m]
        if not inside:
            out[rid] = None
            continue
        base = max(before) if before else min(inside)
        out[rid] = (base, max(inside))
    return out


async def _gps(session: AsyncSession, ids: list[uuid.UUID], m: date) -> dict[uuid.UUID, tuple[int | None, int]]:
    """The km of the tracker in the month and the share of the month's days (to today) it read."""
    if not ids:
        return {}
    last = min(next_month(m) - timedelta(days=1), fleet.today())
    days = max(1, (last - m).days + 1)
    rows = await session.execute(
        select(OdoDay.resource_id, OdoDay.day, OdoDay.km).where(
            OdoDay.resource_id.in_(ids), OdoDay.source == "tracker", OdoDay.day <= last,
            OdoDay.day >= m - timedelta(days=40),
        )
    )  # fmt: skip
    by: dict[uuid.UUID, list[tuple[date, int]]] = {}
    for rid, d, km in rows:
        by.setdefault(rid, []).append((d, int(km)))
    out: dict[uuid.UUID, tuple[int | None, int]] = {}
    for rid in ids:
        rs = sorted(by.get(rid, []))
        inside = [(d, km) for d, km in rs if d >= m]
        before = [(d, km) for d, km in rs if d < m]
        cover = round(100 * len({d for d, _ in inside}) / days)
        if not inside:
            out[rid] = (None, 0)
            continue
        base = before[-1][1] if before else inside[0][1]
        out[rid] = (max(0, inside[-1][1] - base), min(100, cover))
    return out


async def _refuels(session: AsyncSession, ids: list[uuid.UUID], m: date) -> dict[uuid.UUID, float]:
    if not ids:
        return {}
    rows = await session.execute(
        select(Voucher.resource_id, func.sum(Voucher.litres_given))
        .where(
            Voucher.resource_id.in_(ids), Voucher.state == "used", Voucher.used_on >= m,
            Voucher.used_on < next_month(m),
        )
        .group_by(Voucher.resource_id)
    )  # fmt: skip
    return {rid: float(v or 0) for rid, v in rows}


@dataclass(slots=True)
class MissionUse:
    assignment_id: uuid.UUID
    incident_id: uuid.UUID
    resource_id: uuid.UUID
    at: datetime
    km: int | None
    hours: float | None
    typed_l: float | None


async def _missions(session: AsyncSession, ids: list[uuid.UUID], m: date) -> list[MissionUse]:
    if not ids:
        return []
    start, end = bounds_utc(m)
    out: list[MissionUse] = []
    for a in await session.scalars(
        select(Assignment).where(
            Assignment.resource_id.in_(ids), Assignment.created_at >= start, Assignment.created_at < end,
            Assignment.status != "cancelled",
        )
    ):  # fmt: skip
        km = a.odo_end_km - a.odo_start_km if a.odo_end_km is not None and a.odo_start_km is not None else None
        hours = float(a.hours_end - a.hours_start) if a.hours_end is not None and a.hours_start is not None else None
        typed = (a.consumables or {}).get("fuel_l")
        assert a.resource_id is not None
        out.append(
            MissionUse(a.id, a.incident_id, a.resource_id, a.created_at, km, hours, float(typed) if typed else None)
        )
    return out


# ---------------------------------------------------------------- the month


async def _row(session: AsyncSession, gov: int, m: date) -> FuelMonth | None:
    return (
        await session.scalars(select(FuelMonth).where(FuelMonth.gouvernorat_code == gov, FuelMonth.month == m))
    ).first()


async def _carry_in(session: AsyncSession, gov: int, m: date, row: FuelMonth | None) -> float | None:
    if row is not None and row.carry_in is not None:
        return float(row.carry_in)
    prev = await _row(session, gov, previous_month(m))
    if prev is not None and prev.state == "closed" and prev.consumed is not None and prev.carry_in is not None:
        return round(float(prev.carry_in + prev.allocation + prev.extra - prev.consumed), 3)
    return None


def _gov_of(principal: Principal, gouvernorat: int | None) -> int:
    if not principal.is_national:
        assert principal.gouvernorat_code is not None
        return principal.gouvernorat_code
    if gouvernorat is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    return gouvernorat


async def load(session: AsyncSession, principal: Principal, gouvernorat: int | None, m: date) -> Month:
    """The month of one gouvernorat: its stored figures when closed, else computed now from the sources."""
    gov = _gov_of(principal, gouvernorat)
    m = first_day(m)
    if m > first_day(fleet.today()):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "future_month")
    row = await _row(session, gov, m)
    s = await fleet.settings(session)
    rs = await fleet.rules(session)
    prices = await fleet.fuel_prices(session)
    vs = await fleet.vehicles(session, principal, gov)
    stored = (
        {x.resource_id: x for x in await session.scalars(select(FuelLine).where(FuelLine.month_id == row.id))}
        if row is not None
        else {}
    )
    prev = await _row(session, gov, previous_month(m))
    prev_tanks = (
        {
            rid: float(t)
            for rid, t in await session.execute(
                select(FuelLine.resource_id, FuelLine.tank_end_l).where(
                    FuelLine.month_id == prev.id, FuelLine.tank_end_l.is_not(None)
                )
            )
            if t is not None
        }
        if prev is not None
        else {}
    )
    if row is not None and row.state == "closed":
        price = float(row.price or fleet.price_of(fleet.DEFAULT_FUEL, prices))
        by_id = {v.id: v for v in vs}
        lines: list[Line] = []
        for rid, x in stored.items():
            v = by_id.get(rid)
            if v is None:
                r = await session.get(Resource, rid)
                u = await session.get(Unit, r.unit_id) if r is not None else None
                if r is None or u is None:
                    continue
                v = fleet.Vehicle(
                    id=r.id, label=r.label, code=r.code, kind=r.kind, unit_id=u.id, unit_name=u.name_ar,
                    gouvernorat_code=u.gouvernorat_code, positioning=r.positioning, odometer_km=r.odometer_km,
                    location_at=None, location_source=None, fuel_type=fleet.fuel_of(r.fuel_type, r.kind, rs),
                )  # fmt: skip
            rule = rs.get(v.kind)
            line = Line(
                rid, v.label, v.code, v.kind, v.unit_id, v.unit_name, v.gouvernorat_code, v.tracked,
                km_declared=x.km_declared, km_gps=x.km_gps, coverage=x.coverage, km_kept=x.km_kept,
                hours=_f(x.hours_kept), refuel_l=float(x.refuel_l or 0), tank_start_l=_f(x.tank_start_l),
                tank_end_l=_f(x.tank_end_l), litres=_f(x.litres_kept), cost=_f(x.cost), status=x.status or "idle",
                out_reason=x.out_reason, decided_km=x.decided_km, decided_reason=x.decided_reason,
                decided_by_name=x.decided_by_name,
                norm_l100=_f(rule.fuel_l100) if rule is not None else None,
                norm_lh=_f(rule.fuel_lh) if rule is not None else None,
                fuel_type=x.fuel_type or v.fuel_type, price=float(x.price) if x.price is not None else price,
            )  # fmt: skip
            _ratio(line)
            lines.append(line)
        lines.sort(key=lambda x: (x.unit_name, x.code or "", x.label))
        return Month(
            gov, m, "closed", row, price, lines, _f(row.carry_in), float(row.allocation), float(row.extra),
            _f(row.agilis_balance), row.gap_reason,
        )  # fmt: skip
    ids = [v.id for v in vs]
    declared = await _declared(session, ids, m)
    gps = await _gps(session, ids, m)
    refuels = await _refuels(session, ids, m)
    missions = await _missions(session, ids, m)
    hours: dict[uuid.UUID, float] = {}
    count: dict[uuid.UUID, int] = {}
    for mu in missions:
        count[mu.resource_id] = count.get(mu.resource_id, 0) + 1
        if mu.hours:
            hours[mu.resource_id] = hours.get(mu.resource_id, 0.0) + mu.hours
    price = float(fleet.price_of(fleet.DEFAULT_FUEL, prices))
    lines = []
    for v in vs:
        kept = stored.get(v.id)
        rule = rs.get(v.kind)
        line = Line(
            v.id, v.label, v.code, v.kind, v.unit_id, v.unit_name, v.gouvernorat_code, v.tracked,
            km_declared=declared.get(v.id), refuel_l=round(refuels.get(v.id, 0.0), 1),
            hours=round(hours[v.id], 1) if v.id in hours else None, missions=count.get(v.id, 0),
            norm_l100=_f(rule.fuel_l100) if rule is not None else None,
            norm_lh=_f(rule.fuel_lh) if rule is not None else None,
            fuel_type=v.fuel_type, price=float(fleet.price_of(v.fuel_type, prices)),
        )  # fmt: skip
        km_gps, cover = gps.get(v.id, (None, 0))
        line.km_gps, line.coverage = (km_gps, cover) if v.tracked else (None, None)
        if kept is not None:
            line.tank_end_l, line.out_reason = _f(kept.tank_end_l), kept.out_reason
            line.decided_km, line.decided_reason, line.decided_by_name = (
                kept.decided_km,
                kept.decided_reason,
                kept.decided_by_name,
            )
        if v.id in prev_tanks:
            line.tank_start_l = prev_tanks[v.id]
        elif kept is not None and kept.tank_start_l is not None:
            line.tank_start_l, line.tank_start_typed = float(kept.tank_start_l), True
        judge(line, s.gap_pct, s.coverage_pct, line.price)
        lines.append(line)
    lines.sort(key=lambda x: (x.unit_name, x.code or "", x.label))
    carry = await _carry_in(session, gov, m, row)
    return Month(
        gov, m, "open", row, price, lines, carry,
        float(row.allocation) if row is not None else 0.0, float(row.extra) if row is not None else 0.0,
        _f(row.agilis_balance) if row is not None else None, row.gap_reason if row is not None else None,
        previous_open=prev is not None and prev.state != "closed",
    )  # fmt: skip


def judge(line: Line, gap_pct: int, coverage_pct: int, price: float) -> None:
    """Which km are kept, the litres kept and their cost, and what is missing (pure: the tests call it directly)."""
    line.issues = []
    active = bool(line.refuel_l or line.missions or line.km_declared or line.km_gps or line.hours)
    if line.out_reason:
        line.status = "out"
    elif not active:
        line.status = "idle"
    gps_ok = line.tracked and line.km_gps is not None and (line.coverage or 0) >= coverage_pct
    if line.status not in ("out", "idle"):
        if gps_ok:
            assert line.km_gps is not None
            if line.km_declared is None:
                line.status, line.km_kept = "match", line.km_gps
            else:
                line.gap_pct = round((line.km_declared - line.km_gps) * 100 / max(line.km_gps, 1))
                if abs(line.gap_pct) <= gap_pct:
                    line.status, line.km_kept = "match", line.km_gps
                elif line.decided_km is not None:
                    line.status, line.km_kept = "decided", line.decided_km
                else:
                    line.status, line.km_kept = "dispute", None
                    line.issues.append("dispute")
        else:
            line.status, line.km_kept = "no_gps", line.km_declared
            if line.tracked and line.km_gps is not None:
                line.gap_pct = round(((line.km_declared or 0) - line.km_gps) * 100 / max(line.km_gps, 1))
    elif gps_ok:
        line.km_kept = line.km_gps
    # The litres: the refuels plus the tank's change; a vehicle that did nothing keeps its tank.
    if line.status == "idle" and line.tank_end_l is None:
        line.litres = 0.0
    elif line.status == "out" and line.refuel_l == 0:
        line.litres = 0.0
    else:
        if line.tank_start_l is None:
            line.issues.append("tank_start")
        if line.tank_end_l is None:
            line.issues.append("tank_end")
        if line.tank_start_l is not None and line.tank_end_l is not None:
            litres = round(line.refuel_l + line.tank_start_l - line.tank_end_l, 1)
            if litres < 0:
                line.issues.append("tank_negative")
                line.litres = None
            else:
                line.litres = litres
        else:
            line.litres = None
    line.cost = round(line.litres * price, 3) if line.litres is not None else None
    _ratio(line)
    if line.l100 is not None and line.norm_l100 and line.l100 > line.norm_l100 * 1.2:
        line.issues.append("over_norm")


def _ratio(line: Line) -> None:
    line.l100 = round(line.litres / line.km_kept * 100, 1) if line.litres and line.km_kept else None


# ---------------------------------------------------------------- writing


async def own_row(session: AsyncSession, principal: Principal, gov: int, m: date) -> FuelMonth:
    from app.modules.audit import service as audit

    row = await _row(session, gov, m)
    if row is None:
        row = FuelMonth(
            gouvernorat_code=gov,
            month=m,
            created_by=audit.actor_of(principal),
            created_by_name=audit.name_of(principal),
        )
        session.add(row)
        await session.flush()
        await session.refresh(row)
    if row.state == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    return row


async def own_line(session: AsyncSession, row: FuelMonth, resource_id: uuid.UUID) -> FuelLine:
    x = (
        await session.scalars(select(FuelLine).where(FuelLine.month_id == row.id, FuelLine.resource_id == resource_id))
    ).first()
    if x is None:
        x = FuelLine(month_id=row.id, resource_id=resource_id, gouvernorat_code=row.gouvernorat_code)
        session.add(x)
        await session.flush()
    return x


async def close(session: AsyncSession, principal: Principal, gouvernorat: int | None, m: date) -> Month:
    """Freeze the month: refused while a line waits (a disagreement, a tank), the budget is incomplete or the month
    before is still open."""
    from app.modules.audit import service as audit

    month = await load(session, principal, gouvernorat, m)
    if month.state == "closed":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    if month.month >= first_day(fleet.today()):
        raise HTTPException(status.HTTP_409_CONFLICT, "month_not_over")
    blockers = month.blockers()
    if blockers:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "month_incomplete", "blockers": blockers})
    row = await own_row(session, principal, month.gouvernorat_code, month.month)
    for line in month.lines:
        x = await own_line(session, row, line.resource_id)
        x.tank_start_l = Decimal(str(line.tank_start_l)) if line.tank_start_l is not None else None
        x.tank_end_l = Decimal(str(line.tank_end_l)) if line.tank_end_l is not None else x.tank_start_l
        x.km_declared, x.km_gps, x.coverage, x.km_kept = line.km_declared, line.km_gps, line.coverage, line.km_kept
        x.hours_kept = Decimal(str(line.hours)) if line.hours is not None else None
        x.refuel_l = Decimal(str(line.refuel_l))
        x.litres_kept = Decimal(str(line.litres or 0))
        x.cost = Decimal(str(line.cost or 0))
        x.status = line.status
        x.fuel_type, x.price = line.fuel_type, Decimal(str(line.price))
        x.updated_at = datetime.now(UTC)
    row.carry_in = Decimal(str(month.carry_in)) if month.carry_in is not None else None
    row.price, row.consumed, row.litres = (
        Decimal(str(month.price)),
        Decimal(str(month.consumed)),
        Decimal(str(month.litres)),
    )
    row.state, row.closed_at = "closed", datetime.now(UTC)
    row.closed_by, row.closed_by_name = audit.actor_of(principal), audit.name_of(principal)
    row.updated_at = row.closed_at
    await session.flush()
    return await load(session, principal, month.gouvernorat_code, month.month)


# ---------------------------------------------------------------- the missions' share


@dataclass(slots=True)
class MissionFuel:
    litres: float
    source: str  # "kept" (the closed month), "record" (typed in the record), "norm" (estimated at the norm)
    price: float = 0.0  # the price of a litre of its vehicle's fuel: the closed month's, else the one in force


def share(
    litres: float,
    km: int | None,
    hours: float | None,
    norm_l100: float | None,
    norm_lh: float | None,
    missions: Iterable[MissionUse],
) -> dict[uuid.UUID, float]:
    """The vehicle's kept litres over its missions: by their km and hours at the norms, scaled by how much the vehicle
    really used against those norms over the month; without norms, by their share of the month's km (pure)."""
    ms = list(missions)

    def at_norm(k: float | None, h: float | None) -> float:
        return (k or 0) * (norm_l100 or 0) / 100 + (h or 0) * (norm_lh or 0)

    expected = at_norm(km, hours)
    out: dict[uuid.UUID, float] = {}
    if expected > 0:
        factor = litres / expected
        for mu in ms:
            out[mu.assignment_id] = round(at_norm(mu.km, mu.hours) * factor, 1)
    elif km:
        for mu in ms:
            out[mu.assignment_id] = round(litres * (mu.km or 0) / km, 1)
    total = sum(out.values())
    if total > litres and total > 0:
        # Missions whose km exceed the month's kept km: never more than the vehicle's litres.
        out = {k: round(v * litres / total, 1) for k, v in out.items()}
    return out


async def mission_fuel(
    session: AsyncSession, gov: int | None, start: datetime, end: datetime
) -> dict[uuid.UUID, MissionFuel]:
    """The fuel of every mission created in ``[start, end)``: its share of the vehicle's kept litres when its month is
    closed; else the litres typed in its record, else its km and hours at the norms (an estimate until closing)."""
    rs = await fleet.rules(session)
    fprices = await fleet.fuel_prices(session)
    q = (
        select(Assignment, Resource.kind, Unit.gouvernorat_code, Resource.fuel_type)
        .join(Resource, Resource.id == Assignment.resource_id)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Assignment.created_at >= start, Assignment.created_at < end, Assignment.status != "cancelled")
    )
    if gov is not None:
        q = q.where(Unit.gouvernorat_code == gov)
    rows = (await session.execute(q)).all()
    if not rows:
        return {}
    months = {first_day(fleet.day_of(a.created_at)) for a, _k, _g, _f in rows}
    govs = {int(g) for _a, _k, g, _f in rows}
    closed: dict[tuple[uuid.UUID, date], FuelLine] = {}
    prices: dict[tuple[uuid.UUID, date], float] = {}
    for line, mo, mprice in await session.execute(
        select(FuelLine, FuelMonth.month, FuelMonth.price)
        .join(FuelMonth, FuelMonth.id == FuelLine.month_id)
        .where(FuelMonth.state == "closed", FuelMonth.month.in_(months), FuelMonth.gouvernorat_code.in_(govs))
    ):
        closed[(line.resource_id, mo)] = line
        kept = line.price if line.price is not None else mprice
        prices[(line.resource_id, mo)] = float(kept) if kept is not None else 0.0
    out: dict[uuid.UUID, MissionFuel] = {}
    groups: dict[tuple[uuid.UUID, date], list[MissionUse]] = {}
    kinds: dict[uuid.UUID, str] = {}
    for a, kind, _g, own in rows:
        assert a.resource_id is not None
        kinds[a.resource_id] = kind
        now_price = float(fleet.price_of(fleet.fuel_of(own, kind, rs), fprices))
        mo = first_day(fleet.day_of(a.created_at))
        km = a.odo_end_km - a.odo_start_km if a.odo_end_km is not None and a.odo_start_km is not None else None
        hrs = float(a.hours_end - a.hours_start) if a.hours_end is not None and a.hours_start is not None else None
        typed = (a.consumables or {}).get("fuel_l")
        mu = MissionUse(a.id, a.incident_id, a.resource_id, a.created_at, km, hrs, float(typed) if typed else None)
        if (a.resource_id, mo) in closed:
            groups.setdefault((a.resource_id, mo), []).append(mu)
            continue
        rule = rs.get(kind)
        if mu.typed_l:
            out[a.id] = MissionFuel(round(mu.typed_l, 1), "record", now_price)
            continue
        est = (km or 0) * float(rule.fuel_l100 or 0) / 100 + (hrs or 0) * float(rule.fuel_lh or 0) if rule else 0.0
        if est > 0:
            out[a.id] = MissionFuel(round(est, 1), "norm", now_price)
    for (rid, mo), ms in groups.items():
        line = closed[(rid, mo)]
        rule = rs.get(kinds[rid])
        # All the vehicle's missions of the month, not only those of the period asked.
        mstart, mend = bounds_utc(mo)
        every = [
            MissionUse(
                a.id, a.incident_id, rid, a.created_at,
                a.odo_end_km - a.odo_start_km if a.odo_end_km is not None and a.odo_start_km is not None else None,
                float(a.hours_end - a.hours_start) if a.hours_end is not None and a.hours_start is not None else None,
                None,
            )
            for a in await session.scalars(
                select(Assignment).where(
                    Assignment.resource_id == rid, Assignment.created_at >= mstart, Assignment.created_at < mend,
                    Assignment.status != "cancelled",
                )
            )
        ]  # fmt: skip
        shares = share(
            float(line.litres_kept or 0), line.km_kept, _f(line.hours_kept),
            _f(rule.fuel_l100) if rule else None, _f(rule.fuel_lh) if rule else None, every,
        )  # fmt: skip
        for mu in ms:
            out[mu.assignment_id] = MissionFuel(shares.get(mu.assignment_id, 0.0), "kept", prices[(rid, mo)])
    return out


# ---------------------------------------------------------------- the consumption by unit and by intervention


async def by_intervention(session: AsyncSession, month: Month) -> list[dict[str, Any]]:
    """The month's fuel by intervention, and what no mission explains, by unit."""
    start, end = bounds_utc(month.month)
    fuel = await mission_fuel(session, month.gouvernorat_code, start, end)
    if not fuel:
        return []
    rows = await session.execute(
        select(Assignment.id, Assignment.incident_id, Incident.category, Incident.title, Incident.opened_at)
        .join(Incident, Incident.id == Assignment.incident_id)
        .where(Assignment.id.in_(list(fuel)))
    )
    by: dict[uuid.UUID, dict[str, Any]] = {}
    for aid, iid, category, title, opened in rows:
        f = fuel[aid]
        d = by.setdefault(
            iid,
            {"incident_id": iid, "title": title, "category": category, "at": opened, "vehicles": 0, "litres": 0.0,
             "estimated": False, "cost": 0.0},
        )  # fmt: skip
        d["vehicles"] += 1
        d["litres"] = round(d["litres"] + f.litres, 1)
        d["cost"] = round(d["cost"] + f.litres * f.price, 3)
        d["estimated"] = d["estimated"] or f.source != "kept"
    return sorted(by.values(), key=lambda d: d["at"])


def by_unit(month: Month, interventions: list[dict[str, Any]] | None = None) -> list[dict[str, Any]]:
    out: dict[uuid.UUID, dict[str, Any]] = {}
    for x in month.lines:
        u = out.setdefault(
            x.unit_id,
            {"unit_id": x.unit_id, "unit_name": x.unit_name, "vehicles": 0, "km": 0, "hours": 0.0, "litres": 0.0,
             "cost": 0.0},
        )  # fmt: skip
        u["vehicles"] += 1
        u["km"] += x.km_kept or 0
        u["hours"] = round(u["hours"] + (x.hours or 0), 1)
        u["litres"] = round(u["litres"] + (x.litres or 0), 1)
        u["cost"] = round(u["cost"] + (x.cost or 0), 3)
    return sorted(out.values(), key=lambda u: u["unit_name"])


__all__ = [
    "BLOCKERS",
    "Line",
    "MissionFuel",
    "Month",
    "by_intervention",
    "by_unit",
    "close",
    "judge",
    "load",
    "mission_fuel",
    "own_line",
    "own_row",
    "share",
]  # fmt: skip
