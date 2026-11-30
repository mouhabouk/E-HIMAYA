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
from app.modules.tracking.models import CardLoad, CardTopup, OdoDay, Voucher

#: A vehicle card under this many dinars is shown as low.
LOW_DT = 50.0


@dataclass(frozen=True, slots=True)
class Period:
    start: date
    end: date  # exclusive
    kind: str  # "month" | "year"

    @property
    def months(self) -> list[date]:
        out, m = [], self.start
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


def gov_of(principal: Principal, gouvernorat: int | None) -> int:
    return fm._gov_of(principal, gouvernorat)


async def _topups(
    session: AsyncSession, gov: int, before: date | None, start: date | None, end: date | None
) -> dict[uuid.UUID, dict[str, float]]:
    """Per vehicle: the sums of its active movements by kind, on dates in [start, end) (or before ``before``)."""
    q = select(CardTopup.resource_id, CardTopup.kind, func.sum(CardTopup.amount)).where(
        CardTopup.gouvernorat_code == gov, CardTopup.state == "active"
    )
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


async def _loads(session: AsyncSession, gov: int, before: date | None, start: date | None, end: date | None) -> float:
    q = select(func.sum(CardLoad.amount)).where(CardLoad.gouvernorat_code == gov, CardLoad.state == "active")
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
    """The km people wrote, month by month (the fuel month's reading), added up over the period."""
    out: dict[uuid.UUID, int] = {}
    for m in p.months:
        if m > fleet.today():
            break
        for rid, km in (await fm._declared(session, ids, m)).items():
            if km is not None:
                out[rid] = out.get(rid, 0) + km
    return out


def _balance(moves: dict[str, float], spent: float) -> float:
    return round(moves.get("opening", 0) + moves.get("topup", 0) - moves.get("return", 0) - spent, 3)


async def board(session: AsyncSession, principal: Principal, gouvernorat: int | None, p: Period) -> dict[str, Any]:
    gov = gov_of(principal, gouvernorat)
    vs = await fleet.vehicles(session, principal, gov)
    ids = [v.id for v in vs]
    before_moves = await _topups(session, gov, p.start, None, None)
    in_moves = await _topups(session, gov, None, p.start, p.end)
    before_spent = await _spent(session, ids, p.start, None, None)
    in_spent = await _spent(session, ids, None, p.start, p.end)
    missions = await _missions(session, ids, p)
    gps = await _gps_km(session, ids, p)
    written = await _declared_km(session, ids, p)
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
                "id": v.id, "code": v.code, "label": v.label, "kind": v.kind, "unit_name": v.unit_name,
                "fuel_type": v.fuel_type, "tracked": v.tracked, "followed": followed,
                "opening": opening, "topups": fed, "returns": back, "spent": round(spent, 3),
                "litres": round(litres, 1), "refuels": refuels, "closing": closing,
                "interventions": missions.get(v.id, 0), "km_gps": gps.get(v.id) if v.tracked else None,
                "km_written": written.get(v.id),
                "state": "negative" if closing < -0.0005 else "low" if followed and closing < LOW_DT else "ok",
            }
        )  # fmt: skip
    rows.sort(key=lambda r: (r["unit_name"], r["code"] or "", r["label"]))
    loads_before = await _loads(session, gov, p.start, None, None)
    fed_before = sum(x.get("topup", 0) for x in before_moves.values())
    back_before = sum(x.get("return", 0) for x in before_moves.values())
    main_opening = round(loads_before - fed_before + back_before, 3)
    loads = await _loads(session, gov, None, p.start, p.end)
    fed = round(sum(x.get("topup", 0) for x in in_moves.values()), 3)
    back = round(sum(x.get("return", 0) for x in in_moves.values()), 3)
    months: list[dict[str, Any]] = []
    if p.kind == "year":
        for m in p.months:
            if m > fleet.today():
                break
            mp = Period(m, fm.next_month(m), "month")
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
    return {
        "gouvernorat_code": gov,
        "start": p.start,
        "end": p.end - timedelta(days=1),
        "kind": p.kind,
        "main": {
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
