"""The Agilis cards of a directorate (Yamen 2026-11-30): the main card loaded at the start of the year, the card of each
vehicle fed from it as needed whatever the vehicle's fuel, and each refuel paid with the vehicle's card.

«المطلوب متابعة الرصيد المتبقي بكل بطاقة لكل وسيلة ومتابعة عدد التدخلات والمسافة المقطوعة كما هو مبين بالخريطة حسب
Traccar ثم الرصيد الجملي للاستهلاكات والرصيد المتبقي للبطاقة الأساسية ثم متابعة ذلك شهريا ثم سنويا.»

For a period (a month or a year), each vehicle of the scope shows its card's balance at the start, what fed it, what
its refuels cost (the used vouchers, in dinars and litres), its balance at the end, its interventions and its km, those
the tracker read (Traccar) beside those people wrote. The main card shows its balance at the start, its loads, what it
fed the vehicles' cards and what came back, and its balance at the end; the months of a year are listed one by one.

One source for each figure: the refuels are the vouchers (never typed again), the km of the tracker its daily readings,
the interventions the missions. A movement of a card is typed once and cancelled with its reason, never deleted.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.ops.models import Assignment
from app.modules.tracking import fleet
from app.modules.tracking import fuel_month as fm
from app.modules.tracking.models import CardLoad, CardNumber, CardTopup, OdoDay, OilChange, Stop, Voucher

#: A vehicle card under this many dinars is shown as low.
LOW_DT = 50.0


@dataclass(frozen=True, slots=True)
class Period:
    start: date
    end: date  # exclusive
    kind: str  # "month" | "year" | "range"

    @property
    def months(self) -> list[date]:
        """The first day of each month the period touches."""
        out, m = [], fm.first_day(self.start)
        while m < self.end:
            out.append(m)
            m = fm.next_month(m)
        return out


def period(year: int, month: int | None) -> Period:
    if month is None:
        p = Period(date(year, 1, 1), date(year + 1, 1, 1), "year")
    else:
        start = date(year, month, 1)
        p = Period(start, fm.next_month(start), "month")
    if p.start > fleet.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "future_period")
    return p


#: The longest period between two dates (the consumption between two dates, Yamen 2026-11-30).
MAX_RANGE_DAYS = 3 * 366


def between(start: date, end: date) -> Period:
    """The days from ``start`` to ``end`` included."""
    if end < start:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_order")
    if start > fleet.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "future_period")
    if (end - start).days > MAX_RANGE_DAYS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_too_long")
    return Period(start, end + timedelta(days=1), "range")


def gov_of(principal: Principal, gouvernorat: int | None) -> int:
    return fm._gov_of(principal, gouvernorat)


#: One directorate, several (the overview's choice), or every one of the caller's scope.
Govs = int | list[int] | None


def _in(col: Any, gov: Govs) -> Any:
    return col.in_(gov) if isinstance(gov, list) else col == gov


async def _topups(
    session: AsyncSession, gov: Govs, before: date | None, start: date | None, end: date | None
) -> dict[uuid.UUID, dict[str, float]]:
    """Per vehicle: the sums of its active movements by kind, on dates in [start, end) (or before ``before``)."""
    q = select(CardTopup.resource_id, CardTopup.kind, func.sum(CardTopup.amount)).where(CardTopup.state == "active")
    if gov is not None:
        q = q.where(_in(CardTopup.gouvernorat_code, gov))
    if before is not None:
        q = q.where(CardTopup.on_date < before)
    if start is not None:
        q = q.where(CardTopup.on_date >= start)
    if end is not None:
        q = q.where(CardTopup.on_date < end)
    out: dict[uuid.UUID, dict[str, float]] = {}
    for rid, kind, amount in await session.execute(q.group_by(CardTopup.resource_id, CardTopup.kind)):
        out.setdefault(rid, {})[kind] = float(amount or 0)
    return out


async def _spent(
    session: AsyncSession, ids: list[uuid.UUID], before: date | None, start: date | None, end: date | None
) -> dict[uuid.UUID, tuple[float, float, int]]:
    """Per vehicle: the dinars and litres of its used vouchers, and how many, on dates in the window."""
    if not ids:
        return {}
    q = select(
        Voucher.resource_id, func.sum(Voucher.cost), func.sum(Voucher.litres_given), func.count(Voucher.id)
    ).where(Voucher.resource_id.in_(ids), Voucher.state == "used", Voucher.used_on.is_not(None))
    if before is not None:
        q = q.where(Voucher.used_on < before)
    if start is not None:
        q = q.where(Voucher.used_on >= start)
    if end is not None:
        q = q.where(Voucher.used_on < end)
    return {
        rid: (float(c or 0), float(lit or 0), int(n or 0))
        for rid, c, lit, n in await session.execute(q.group_by(Voucher.resource_id))
    }


async def _loads(session: AsyncSession, gov: Govs, before: date | None, start: date | None, end: date | None) -> float:
    q = select(func.sum(CardLoad.amount)).where(CardLoad.state == "active")
    if gov is not None:
        q = q.where(_in(CardLoad.gouvernorat_code, gov))
    if before is not None:
        q = q.where(CardLoad.on_date < before)
    if start is not None:
        q = q.where(CardLoad.on_date >= start)
    if end is not None:
        q = q.where(CardLoad.on_date < end)
    return float(await session.scalar(q) or 0)


async def _missions(session: AsyncSession, ids: list[uuid.UUID], p: Period) -> dict[uuid.UUID, int]:
    if not ids:
        return {}
    lo, _ = fm.bounds_utc(p.start)
    hi, _ = fm.bounds_utc(p.end)
    q = (
        select(Assignment.resource_id, func.count(func.distinct(Assignment.incident_id)))
        .where(
            Assignment.resource_id.in_(ids), Assignment.status != "cancelled", Assignment.created_at >= lo,
            Assignment.created_at < hi,
        )
        .group_by(Assignment.resource_id)
    )  # fmt: skip
    return {rid: int(n) for rid, n in await session.execute(q) if rid is not None}


async def _gps_km(session: AsyncSession, ids: list[uuid.UUID], p: Period) -> dict[uuid.UUID, int]:
    """The km the tracker read in the period: its last daily reading in it minus the last one before it (or the first
    one inside it)."""
    if not ids:
        return {}
    last = min(p.end - timedelta(days=1), fleet.today())
    rows = await session.execute(
        select(OdoDay.resource_id, OdoDay.day, OdoDay.km).where(
            OdoDay.resource_id.in_(ids), OdoDay.source == "tracker", OdoDay.day <= last,
            OdoDay.day >= p.start - timedelta(days=40),
        )
    )  # fmt: skip
    by: dict[uuid.UUID, list[tuple[date, int]]] = {}
    for rid, d, km in rows:
        by.setdefault(rid, []).append((d, int(km)))
    out: dict[uuid.UUID, int] = {}
    for rid, rs in by.items():
        inside = [km for d, km in rs if d >= p.start]
        before = [km for d, km in rs if d < p.start]
        if inside:
            out[rid] = max(0, max(inside) - (max(before) if before else min(inside)))
    return out


async def _declared_km(session: AsyncSession, ids: list[uuid.UUID], p: Period) -> dict[uuid.UUID, int]:
    """The km people wrote, month by month (the fuel month's reading), added up over the months the period touches
    (a period between two dates counts its first and last months whole)."""
    out: dict[uuid.UUID, int] = {}
    for m in p.months:
        if m > fleet.today():
            break
        for rid, km in (await fm._declared(session, ids, m)).items():
            if km is not None:
                out[rid] = out.get(rid, 0) + km
    return out


async def _numbers(session: AsyncSession, gov: Govs) -> tuple[dict[int, str], dict[uuid.UUID, str]]:
    """The numbers of the main cards (by directorate) and of the vehicles' cards."""
    q = select(CardNumber.gouvernorat_code, CardNumber.resource_id, CardNumber.card_no)
    if gov is not None:
        q = q.where(_in(CardNumber.gouvernorat_code, gov))
    mains: dict[int, str] = {}
    vehicles: dict[uuid.UUID, str] = {}
    for g, rid, no in await session.execute(q):
        if rid is None:
            mains[g] = no
        else:
            vehicles[rid] = no
    return mains, vehicles


def _balance(moves: dict[str, float], spent: float) -> float:
    return round(moves.get("opening", 0) + moves.get("topup", 0) - moves.get("return", 0) - spent, 3)


async def _vehicle_rows(
    session: AsyncSession, vs: list[fleet.Vehicle], gov: Govs, p: Period
) -> tuple[list[dict[str, Any]], dict[uuid.UUID, dict[str, float]], dict[uuid.UUID, dict[str, float]]]:
    """Each vehicle's card over the period, with the movements before and inside it (for the main card's balance)."""
    ids = [v.id for v in vs]
    before_moves = await _topups(session, gov, p.start, None, None)
    in_moves = await _topups(session, gov, None, p.start, p.end)
    before_spent = await _spent(session, ids, p.start, None, None)
    in_spent = await _spent(session, ids, None, p.start, p.end)
    missions = await _missions(session, ids, p)
    gps = await _gps_km(session, ids, p)
    written = await _declared_km(session, ids, p)
    _, numbers = await _numbers(session, gov)
    rows: list[dict[str, Any]] = []
    for v in vs:
        b, i = before_moves.get(v.id, {}), in_moves.get(v.id, {})
        opening = _balance(b, before_spent.get(v.id, (0.0, 0.0, 0))[0])
        spent, litres, refuels = in_spent.get(v.id, (0.0, 0.0, 0))
        fed = round(i.get("topup", 0) + i.get("opening", 0), 3)
        back = round(i.get("return", 0), 3)
        closing = round(opening + fed - back - spent, 3)
        followed = bool(b or i)
        rows.append(
            {
                "id": v.id, "code": v.code, "label": v.label, "kind": v.kind, "unit_id": v.unit_id,
                "card_no": numbers.get(v.id),
                "unit_name": v.unit_name, "gouvernorat_code": v.gouvernorat_code,
                "fuel_type": v.fuel_type, "tracked": v.tracked, "followed": followed,
                "opening": opening, "topups": fed, "returns": back, "spent": round(spent, 3),
                "litres": round(litres, 1), "refuels": refuels, "closing": closing,
                "interventions": missions.get(v.id, 0), "km_gps": gps.get(v.id) if v.tracked else None,
                "km_written": written.get(v.id),
                "state": "negative" if closing < -0.0005 else "low" if followed and closing < LOW_DT else "ok",
            }
        )  # fmt: skip
    return rows, before_moves, in_moves


async def _months(session: AsyncSession, gov: Govs, ids: list[uuid.UUID], p: Period) -> list[dict[str, Any]]:
    """The months of a year (or of a period between two dates over more than one month): the main card's loads, the
    top-ups, the returns and what the refuels cost."""
    months: list[dict[str, Any]] = []
    if p.kind == "month" or len(p.months) < 2:
        return months
    for m in p.months:
        if m > fleet.today():
            break
        mp = Period(max(m, p.start), min(fm.next_month(m), p.end), "month")
        mv = await _topups(session, gov, None, mp.start, mp.end)
        sp = await _spent(session, ids, None, mp.start, mp.end)
        months.append(
            {
                "month": m,
                "loads": round(await _loads(session, gov, None, mp.start, mp.end), 3),
                "topups": round(sum(x.get("topup", 0) for x in mv.values()), 3),
                "returns": round(sum(x.get("return", 0) for x in mv.values()), 3),
                "spent": round(sum(x[0] for x in sp.values()), 3),
                "litres": round(sum(x[1] for x in sp.values()), 1),
            }
        )
    return months


async def board(session: AsyncSession, principal: Principal, gouvernorat: int | None, p: Period) -> dict[str, Any]:
    gov = gov_of(principal, gouvernorat)
    vs = await fleet.vehicles(session, principal, gov)
    ids = [v.id for v in vs]
    rows, before_moves, in_moves = await _vehicle_rows(session, vs, gov, p)
    rows.sort(key=lambda r: (r["unit_name"], r["code"] or "", r["label"]))
    loads_before = await _loads(session, gov, p.start, None, None)
    fed_before = sum(x.get("topup", 0) for x in before_moves.values())
    back_before = sum(x.get("return", 0) for x in before_moves.values())
    main_opening = round(loads_before - fed_before + back_before, 3)
    loads = await _loads(session, gov, None, p.start, p.end)
    fed = round(sum(x.get("topup", 0) for x in in_moves.values()), 3)
    back = round(sum(x.get("return", 0) for x in in_moves.values()), 3)
    months = await _months(session, gov, ids, p)
    return {
        "gouvernorat_code": gov,
        "start": p.start,
        "end": p.end - timedelta(days=1),
        "kind": p.kind,
        "main": {
            "card_no": (await _numbers(session, gov))[0].get(gov),
            "opening": main_opening,
            "loads": round(loads, 3),
            "topups": fed,
            "returns": back,
            "closing": round(main_opening + loads - fed + back, 3),
        },
        "rows": rows,
        "spent": round(sum(r["spent"] for r in rows), 3),
        "litres": round(sum(r["litres"] for r in rows), 1),
        "cards_balance": round(sum(r["closing"] for r in rows), 3),
        "interventions": sum(r["interventions"] for r in rows),
        "km_gps": sum(r["km_gps"] or 0 for r in rows),
        "km_written": sum(r["km_written"] or 0 for r in rows),
        "months": months,
    }


#: How many units and vehicles each ranking of the overview lists.
RANK = 5


async def _stops(session: AsyncSession, ids: list[uuid.UUID], p: Period) -> dict[uuid.UUID, tuple[int, float, int]]:
    """Per vehicle: its probable interventions read from the tracker in the period (the stops outside the stations),
    their hours, and how many still wait for the room's review."""
    if not ids:
        return {}
    lo, _ = fm.bounds_utc(p.start)
    hi, _ = fm.bounds_utc(p.end)
    q = (
        select(Stop.resource_id, func.count(Stop.id), func.coalesce(func.sum(Stop.minutes), 0),
               func.count(Stop.id).filter(Stop.state == "open"))
        .where(Stop.resource_id.in_(ids), Stop.klass == "probable", Stop.started_at >= lo, Stop.started_at < hi)
        .group_by(Stop.resource_id)
    )  # fmt: skip
    return {rid: (int(n), round(float(mins) / 60, 1), int(o)) for rid, n, mins, o in await session.execute(q)}


async def _upkeep(session: AsyncSession, ids: list[uuid.UUID], p: Period) -> dict[uuid.UUID, dict[str, float]]:
    """Per vehicle over the period: its repairs (stays in the workshop ended), its oil changes, and what its oil,
    maintenance and parts cost, read from the vehicle costs (one source, never typed again)."""
    last = p.end - timedelta(days=1)
    sums = await fleet._sums(session, ids, p.start, last)
    act = await fleet.activity(session, ids, p.start, last)
    oil: dict[uuid.UUID, int] = {}
    if ids:
        q = (
            select(OilChange.resource_id, func.count(OilChange.id))
            .where(OilChange.resource_id.in_(ids), OilChange.done_on >= p.start, OilChange.done_on <= last)
            .group_by(OilChange.resource_id)
        )
        oil = {rid: int(n) for rid, n in await session.execute(q)}
    out: dict[uuid.UUID, dict[str, float]] = {}
    for rid in ids:
        c = sums.get(rid, {})
        out[rid] = {
            "repairs": act[rid].repairs if rid in act else 0,
            "oil_changes": oil.get(rid, 0),
            "oil_cost": round(c.get("oil", 0.0), 3),
            "maintenance_cost": round(c.get("maintenance", 0.0) + c.get("parts", 0.0), 3),
        }
    return out


def _km(r: dict[str, Any]) -> int | None:
    km: int | None = r["km_gps"] if r["km_gps"] is not None else r["km_written"]
    return km


def _ratios(x: dict[str, Any]) -> dict[str, Any]:
    """What a dinar of fuel bought: per intervention and per 100 km."""
    x["per_intervention"] = round(x["spent"] / x["interventions"], 3) if x["interventions"] else None
    x["per_100km"] = round(x["spent"] * 100 / x["km"], 3) if x["km"] else None
    return x


def _sum(
    rows: list[dict[str, Any]],
    stops: dict[uuid.UUID, tuple[int, float, int]],
    upkeep: dict[uuid.UUID, dict[str, float]],
) -> dict[str, Any]:
    st = [stops.get(r["id"], (0, 0.0, 0)) for r in rows]
    up = [upkeep.get(r["id"], {}) for r in rows]
    spent = round(sum(r["spent"] for r in rows), 3)
    oil = round(sum(u.get("oil_cost", 0) for u in up), 3)
    maint = round(sum(u.get("maintenance_cost", 0) for u in up), 3)
    return {
        "repairs": int(sum(u.get("repairs", 0) for u in up)),
        "oil_changes": int(sum(u.get("oil_changes", 0) for u in up)),
        "oil_cost": oil,
        "maintenance_cost": maint,
        "total_cost": round(spent + oil + maint, 3),
        "vehicles": len(rows),
        "followed": sum(1 for r in rows if r["followed"]),
        "low": sum(1 for r in rows if r["state"] == "low"),
        "negative": sum(1 for r in rows if r["state"] == "negative"),
        "topups": round(sum(r["topups"] for r in rows), 3),
        "spent": spent,
        "litres": round(sum(r["litres"] for r in rows), 1),
        "refuels": sum(r["refuels"] for r in rows),
        "cards_balance": round(sum(r["closing"] for r in rows), 3),
        "interventions": sum(r["interventions"] for r in rows),
        "km_gps": sum(r["km_gps"] or 0 for r in rows),
        "km_written": sum(r["km_written"] or 0 for r in rows),
        "km": sum(_km(r) or 0 for r in rows),
        "stops": sum(x[0] for x in st),
        "stop_hours": round(sum(x[1] for x in st), 1),
        "stops_open": sum(x[2] for x in st),
    }


async def _main_by_gov(session: AsyncSession, govs: list[int], p: Period) -> dict[int, dict[str, float]]:
    """The main card of each directorate over the period: its balance at the start, loads, top-ups, returns, end."""

    async def per(lo: date | None, hi: date) -> dict[tuple[int, str], float]:
        """The active movements of each directorate dated in [lo, hi) (from the start when lo is None)."""
        out: dict[tuple[int, str], float] = {}
        ql = select(CardLoad.gouvernorat_code, func.sum(CardLoad.amount)).where(
            CardLoad.state == "active", CardLoad.gouvernorat_code.in_(govs), CardLoad.on_date < hi
        )
        qt = select(CardTopup.gouvernorat_code, CardTopup.kind, func.sum(CardTopup.amount)).where(
            CardTopup.state == "active", CardTopup.gouvernorat_code.in_(govs), CardTopup.on_date < hi
        )
        if lo is not None:
            ql, qt = ql.where(CardLoad.on_date >= lo), qt.where(CardTopup.on_date >= lo)
        for g, amount in await session.execute(ql.group_by(CardLoad.gouvernorat_code)):
            out[(g, "load")] = float(amount or 0)
        for g, kind, amount in await session.execute(qt.group_by(CardTopup.gouvernorat_code, CardTopup.kind)):
            out[(g, kind)] = float(amount or 0)
        return out

    before, inside = await per(None, p.start), await per(p.start, p.end)
    result: dict[int, dict[str, float]] = {}
    for g in govs:
        opening = before.get((g, "load"), 0) - before.get((g, "topup"), 0) + before.get((g, "return"), 0)
        loads, fed, back = inside.get((g, "load"), 0), inside.get((g, "topup"), 0), inside.get((g, "return"), 0)
        result[g] = {
            "opening": round(opening, 3), "loads": round(loads, 3), "topups": round(fed, 3),
            "returns": round(back, 3), "closing": round(opening + loads - fed + back, 3),
        }  # fmt: skip
    return result


async def overview(
    session: AsyncSession, principal: Principal, p: Period, chosen: list[int] | None = None
) -> dict[str, Any]:
    """Every directorate of the caller's scope at once, or the ones chosen (Yamen 2026-11-30, the board of the
    official who allots the budgets, for the analytic accounting): each main card's balance at the start and
    remaining, what was consumed, the vehicle cards, the interventions, repairs and oil changes, the km and the stops
    outside the stations, by directorate, by unit and by vehicle; then the units and the vehicles that consumed the
    most and the least, and the months."""
    scope = None if principal.is_national else principal.gouvernorat_code
    if scope is not None:
        chosen = [scope]
    vs = [v for v in await fleet.vehicles(session, principal, None) if not chosen or v.gouvernorat_code in chosen]
    ids = [v.id for v in vs]
    where: Govs = chosen or None
    rows, _, _ = await _vehicle_rows(session, vs, where, p)
    stops = await _stops(session, ids, p)
    upkeep = await _upkeep(session, ids, p)
    loaded = await session.scalars(select(CardLoad.gouvernorat_code).where(CardLoad.state == "active").distinct())
    govs = sorted({int(r["gouvernorat_code"]) for r in rows} | {g for g in loaded if not chosen or g in chosen})
    mains_no, _ = await _numbers(session, where)
    mains = await _main_by_gov(session, govs, p)
    by_gov: dict[int, list[dict[str, Any]]] = {}
    by_unit: dict[uuid.UUID, list[dict[str, Any]]] = {}
    for r in rows:
        by_gov.setdefault(r["gouvernorat_code"], []).append(r)
        by_unit.setdefault(r["unit_id"], []).append(r)
    directorates = [
        _ratios(
            {
                "gouvernorat_code": g,
                "main": mains[g] | {"card_no": mains_no.get(g)},
                **_sum(by_gov.get(g, []), stops, upkeep),
            }
        )
        for g in govs
    ]
    units = [
        _ratios({"unit_id": uid, "unit_name": rs[0]["unit_name"], "gouvernorat_code": rs[0]["gouvernorat_code"],
                 **_sum(rs, stops, upkeep)})
        for uid, rs in by_unit.items()
    ]  # fmt: skip
    units.sort(key=lambda u: (-u["spent"], u["gouvernorat_code"], u["unit_name"]))
    vehicles = [
        _ratios({**{k: r[k] for k in ("id", "code", "label", "kind", "unit_id", "unit_name", "gouvernorat_code",
                                       "card_no", "fuel_type", "topups",
                                       "spent", "litres", "refuels", "closing", "interventions", "state")},
                 "km": _km(r), "stops": stops.get(r["id"], (0, 0.0, 0))[0], **upkeep.get(r["id"], {})})
        for r in rows
    ]  # fmt: skip
    vehicles.sort(key=lambda v: (-v["spent"], v["gouvernorat_code"], v["label"]))
    used_units = [u for u in units if u["spent"] > 0]
    used_vehicles = [v for v in vehicles if v["spent"] > 0]
    total = _ratios(_sum(rows, stops, upkeep))
    total["main"] = {k: round(sum(m[k] for m in mains.values()), 3) for k in ("opening", "loads", "topups", "returns",
                                                                                "closing")}  # fmt: skip
    return {
        "start": p.start,
        "end": p.end - timedelta(days=1),
        "kind": p.kind,
        "total": total,
        "directorates": directorates,
        "units": units,
        "stats": {
            "units_most": used_units[:RANK],
            "units_least": list(reversed(used_units[-RANK:])),
            "vehicles_most": used_vehicles[:RANK],
            "vehicles_least": list(reversed(used_vehicles[-RANK:])),
            "idle_vehicles": sum(1 for v in vehicles if v["spent"] == 0),
        },
        "vehicles": vehicles,
        "months": await _months(session, where, ids, p),
        "low_dt": LOW_DT,
    }


async def movements(
    session: AsyncSession, principal: Principal, gouvernorat: int | None, p: Period
) -> list[dict[str, Any]]:
    """Every movement of the period, the main card's loads and the vehicles' top-ups and returns, newest first."""
    gov = gov_of(principal, gouvernorat)
    names = {v.id: v for v in await fleet.vehicles(session, principal, gov)}
    out: list[dict[str, Any]] = []
    for x in await session.scalars(
        select(CardLoad).where(CardLoad.gouvernorat_code == gov, CardLoad.on_date >= p.start, CardLoad.on_date < p.end)
    ):
        out.append(_move(x, "load", None))
    for y in await session.scalars(
        select(CardTopup).where(
            CardTopup.gouvernorat_code == gov, CardTopup.on_date >= p.start, CardTopup.on_date < p.end
        )
    ):
        v = names.get(y.resource_id)
        out.append(_move(y, y.kind, v))
    out.sort(key=lambda r: (r["on_date"], r["created_at"]), reverse=True)
    return out


def _move(x: CardLoad | CardTopup, kind: str, v: fleet.Vehicle | None) -> dict[str, Any]:
    return {
        "id": x.id,
        "kind": kind,
        "resource_id": getattr(x, "resource_id", None),
        "vehicle": " · ".join(s for s in (v.code, v.label) if s) if v is not None else None,
        "unit_name": v.unit_name if v is not None else None,
        "on_date": x.on_date,
        "amount": float(x.amount),
        "note": x.note,
        "state": x.state,
        "cancel_reason": x.cancel_reason,
        "created_by_name": x.created_by_name,
        "created_at": x.created_at,
    }


# ---------------------------------------------------------------- writing


def _check_date(on_date: date) -> None:
    if on_date > fleet.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "future_date")


async def add_load(
    session: AsyncSession, principal: Principal, gouvernorat: int | None, on_date: date, amount: float,
    note: str | None, by: str, by_name: str | None,
) -> CardLoad:  # fmt: skip
    """A load of the main card (the year's amount at its start, or any extra)."""
    _check_date(on_date)
    row = CardLoad(
        gouvernorat_code=gov_of(principal, gouvernorat), on_date=on_date, amount=Decimal(str(amount)),
        note=(note or "").strip() or None, created_by=by, created_by_name=by_name,
    )  # fmt: skip
    session.add(row)
    await session.flush()
    return row


async def add_topup(
    session: AsyncSession, principal: Principal, resource_id: uuid.UUID, kind: str, on_date: date, amount: float,
    note: str | None, by: str, by_name: str | None,
) -> CardTopup:  # fmt: skip
    """A vehicle's card fed from the main card, money sent back to it, or its balance when first followed."""
    _check_date(on_date)
    vs = await fleet.vehicles(session, principal, resource_id=resource_id)
    if not vs:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vehicle_not_found")
    row = CardTopup(
        gouvernorat_code=vs[0].gouvernorat_code, resource_id=resource_id, kind=kind, on_date=on_date,
        amount=Decimal(str(amount)), note=(note or "").strip() or None, created_by=by, created_by_name=by_name,
    )  # fmt: skip
    session.add(row)
    await session.flush()
    return row


async def cancel(session: AsyncSession, principal: Principal, move_id: uuid.UUID, reason: str) -> CardLoad | CardTopup:
    """A movement typed by mistake is cancelled with its reason, never deleted; a cancelled one stays closed."""
    row: CardLoad | CardTopup | None = await session.get(CardLoad, move_id) or await session.get(CardTopup, move_id)
    if row is None or (not principal.is_national and row.gouvernorat_code != principal.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "movement_not_found")
    if row.state == "cancelled":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    reason = reason.strip()
    if len(reason) < 3:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_too_short")
    row.state, row.cancel_reason, row.updated_at = "cancelled", reason, datetime.now(UTC)
    await session.flush()
    return row


async def set_number(
    session: AsyncSession, principal: Principal, gouvernorat: int | None, resource_id: uuid.UUID | None,
    card_no: str | None, by: str, by_name: str | None,
) -> tuple[int, str | None, str | None]:  # fmt: skip
    """The number of the main card (no vehicle) or of a vehicle's card; a replaced card takes its new number, None
    takes it off. Returns the directorate, the old number and the new one (for the audit)."""
    if resource_id is not None:
        vs = await fleet.vehicles(session, principal, resource_id=resource_id)
        if not vs:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "vehicle_not_found")
        gov = vs[0].gouvernorat_code
        q = select(CardNumber).where(CardNumber.resource_id == resource_id)
    else:
        gov = gov_of(principal, gouvernorat)
        q = select(CardNumber).where(CardNumber.gouvernorat_code == gov, CardNumber.resource_id.is_(None))
    row = await session.scalar(q)
    old = row.card_no if row is not None else None
    no = " ".join((card_no or "").split()) or None
    if no is not None:
        taken = await session.scalar(
            select(CardNumber.id).where(func.replace(CardNumber.card_no, " ", "") == no.replace(" ", ""))
        )
        if taken is not None and (row is None or taken != row.id):
            raise HTTPException(status.HTTP_409_CONFLICT, "card_number_taken")
    if no is None:
        if row is not None:
            await session.delete(row)
    elif row is None:
        session.add(CardNumber(gouvernorat_code=gov, resource_id=resource_id, card_no=no, updated_by=by,
                               updated_by_name=by_name))  # fmt: skip
    else:
        row.card_no, row.updated_by, row.updated_by_name, row.updated_at = no, by, by_name, datetime.now(UTC)
    await session.flush()
    return gov, old, no
