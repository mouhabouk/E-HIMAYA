"""The Agilis cards routes (``/api/v1/staff/tracking/cards``, Yamen 2026-11-30): the main card of the directorate and
the card of each vehicle, their balances, the vehicles' interventions and km (the tracker beside what was written), by
month or by year, and their movements; every table as CSV, Excel or PDF (the export rule).

Who does what: the directorate (ops manager) and the maintenance department type a load of the main card and a top-up
of a vehicle's card, and cancel a movement typed by mistake with its reason. The readers of the fleet read it; a
regional account reads its own gouvernorat, a national one names the gouvernorat it reads.
"""

import uuid
from datetime import date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.geo.models import Gouvernorat
from app.modules.tracking import cards, domain, fleet
from app.modules.tracking.models import CardTopup

router = APIRouter(prefix="/api/v1/staff/tracking/cards", tags=["staff", "tracking"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.FLEET_READ_ROLES))]
Typist = Annotated[Principal, Depends(require_roles(*domain.VOUCHER_ROLES))]
Gov = Annotated[int | None, Query(ge=1, le=99)]
Year = Annotated[int | None, Query(ge=2020, le=2100)]
Month = Annotated[int | None, Query(ge=1, le=12)]
Fmt = Annotated[table_export.Format, Query()]
Chosen = Annotated[list[Annotated[int, Field(ge=1, le=99)]] | None, Query(max_length=30)]
Amount = Annotated[float, Field(gt=0, le=10_000_000)]
_FILES: dict[int | str, dict[str, Any]] = {
    200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}
}

KIND_AR = {"load": "تزويد البطاقة الأساسية", "topup": "تغذية بطاقة الوسيلة", "return": "إرجاع إلى البطاقة الأساسية",
           "opening": "رصيد البطاقة عند بداية المتابعة"}  # fmt: skip
STATE_AR = {"negative": "رصيد سالب", "low": "رصيد ضعيف", "ok": "عادي"}
MONTH_AR = ("جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر")


def _period(
    year: Year = None, month: Month = None, start: Annotated[date | None, Query()] = None,
    end: Annotated[date | None, Query()] = None,
) -> cards.Period:  # fmt: skip
    """A month, a year, or the days between two dates (``start`` and ``end`` included)."""
    if start is not None or end is not None:
        if start is None or end is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_incomplete")
        return cards.between(start, end)
    return cards.period(year or fleet.today().year, month)


PeriodQ = Annotated[cards.Period, Depends(_period)]


def _when(p: cards.Period) -> str:
    if p.kind == "month":
        return f"{MONTH_AR[p.start.month - 1]} {p.start.year}"
    if p.kind == "year":
        return f"سنة {p.start.year}"
    return f"من {p.start:%d/%m/%Y} إلى {p.end - timedelta(days=1):%d/%m/%Y}"


def _stem(what: str, p: cards.Period) -> str:
    if p.kind == "month":
        return f"{what}-{p.start:%Y-%m}"
    if p.kind == "year":
        return f"{what}-{p.start:%Y}"
    return f"{what}-{p.start:%Y%m%d}-{p.end - timedelta(days=1):%Y%m%d}"


def _title(gov: int, p: cards.Period, what: str) -> str:
    when = _when(p)
    return f"{what} · الولاية {gov} · {when}"


# ---------------------------------------------------------------- the shapes


class MainOut(BaseModel):
    card_no: str | None = None
    opening: float
    loads: float
    topups: float
    returns: float
    closing: float


class CardRow(BaseModel):
    id: uuid.UUID
    card_no: str | None
    code: str | None
    label: str
    kind: str
    unit_name: str
    fuel_type: str
    tracked: bool
    followed: bool
    opening: float
    topups: float
    returns: float
    spent: float
    litres: float
    refuels: int
    closing: float
    interventions: int
    km_gps: int | None
    km_written: int | None
    state: Literal["negative", "low", "ok"]


class MonthLine(BaseModel):
    month: date
    loads: float
    topups: float
    returns: float
    spent: float
    litres: float


class BoardOut(BaseModel):
    gouvernorat_code: int
    start: date
    end: date
    kind: Literal["month", "year", "range"]
    main: MainOut
    rows: list[CardRow]
    spent: float
    litres: float
    cards_balance: float
    interventions: int
    km_gps: int
    km_written: int
    months: list[MonthLine]
    low_dt: float = cards.LOW_DT


class Totals(BaseModel):
    vehicles: int
    followed: int
    low: int
    negative: int
    topups: float
    spent: float
    litres: float
    refuels: int
    cards_balance: float
    interventions: int
    km_gps: int
    km_written: int
    km: int
    stops: int
    stop_hours: float
    stops_open: int
    repairs: int
    oil_changes: int
    oil_cost: float
    maintenance_cost: float
    total_cost: float
    per_intervention: float | None
    per_100km: float | None


class OverviewTotal(Totals):
    main: MainOut


class DirectorateOut(OverviewTotal):
    gouvernorat_code: int


class UnitOut(Totals):
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int


class RankedVehicle(BaseModel):
    id: uuid.UUID
    card_no: str | None
    unit_id: uuid.UUID
    topups: float
    code: str | None
    label: str
    kind: str
    unit_name: str
    gouvernorat_code: int
    fuel_type: str
    spent: float
    litres: float
    refuels: int
    closing: float
    interventions: int
    state: Literal["negative", "low", "ok"]
    km: int | None
    stops: int
    repairs: int = 0
    oil_changes: int = 0
    oil_cost: float = 0
    maintenance_cost: float = 0
    per_intervention: float | None
    per_100km: float | None


class StatsOut(BaseModel):
    units_most: list[UnitOut]
    units_least: list[UnitOut]
    vehicles_most: list[RankedVehicle]
    vehicles_least: list[RankedVehicle]
    idle_vehicles: int


class OverviewOut(BaseModel):
    start: date
    end: date
    kind: Literal["month", "year", "range"]
    total: OverviewTotal
    directorates: list[DirectorateOut]
    units: list[UnitOut]
    stats: StatsOut
    vehicles: list[RankedVehicle]
    months: list[MonthLine]
    low_dt: float


class MoveOut(BaseModel):
    id: uuid.UUID
    kind: Literal["load", "topup", "return", "opening"]
    resource_id: uuid.UUID | None
    vehicle: str | None
    unit_name: str | None
    on_date: date
    amount: float
    note: str | None
    state: Literal["active", "cancelled"]
    cancel_reason: str | None
    created_by_name: str | None
    created_at: datetime


# ---------------------------------------------------------------- reading


@router.get("", response_model=BoardOut)
async def get_board(principal: Reader, session: Session, p: PeriodQ, gouvernorat: Gov = None) -> dict[str, Any]:
    """The cards of a month (``month`` given) or of a year: the main card's balance, each vehicle's card with its
    top-ups, its refuels, its balance, its interventions and its km (the tracker's and the written), and the months."""
    return await cards.board(session, principal, gouvernorat, p)


@router.get("/export", response_class=Response, responses=_FILES)
async def export_board(
    principal: Reader, session: Session, p: PeriodQ, format: Fmt = "xlsx",
    gouvernorat: Gov = None,
) -> Response:  # fmt: skip
    b = await cards.board(session, principal, gouvernorat, p)
    names = await fleet.fuel_names(session)
    head = ["الوسيلة", "رقم البطاقة", "الوحدة", "الوقود", "الرصيد في البداية (د)", "التغذية (د)", "الإرجاع (د)",
            "الاستهلاك (د)", "اللترات", "عدد التزوّدات", "الرصيد المتبقي (د)", "التدخلات", "كم Traccar", "كم المكتوب",
            "الحالة"]  # fmt: skip
    body: list[list[Any]] = [
        [" · ".join(s for s in (r["code"], r["label"]) if s), r["card_no"], r["unit_name"],
         names.get(r["fuel_type"], r["fuel_type"]),
         r["opening"], r["topups"], r["returns"], r["spent"], r["litres"], r["refuels"], r["closing"],
         r["interventions"], r["km_gps"], r["km_written"], STATE_AR[r["state"]]]
        for r in b["rows"]
    ]  # fmt: skip
    main = b["main"]
    body.append(["المجموع", "", "", "", None, main["topups"], main["returns"], b["spent"], b["litres"], None,
                 b["cards_balance"], b["interventions"], b["km_gps"], b["km_written"], ""])  # fmt: skip
    title = _title(b["gouvernorat_code"], p, "بطاقات Agilis")
    sub = (
        f"البطاقة الأساسية: الرصيد في البداية {main['opening']:.3f} د، التزويد {main['loads']:.3f} د، "
        f"تغذية البطاقات {main['topups']:.3f} د، الإرجاع {main['returns']:.3f} د، "
        f"الرصيد المتبقي {main['closing']:.3f} د"
    )
    book = table_export.Book(title, [table_export.Sheet("بطاقات الوسائل", head, body)], sub)
    if b["months"]:
        book.sheets.append(
            table_export.Sheet(
                "حسب الشهر",
                [
                    "الشهر",
                    "تزويد البطاقة الأساسية (د)",
                    "تغذية البطاقات (د)",
                    "الإرجاع (د)",
                    "الاستهلاك (د)",
                    "اللترات",
                ],
                [
                    [
                        f"{MONTH_AR[m['month'].month - 1]} {m['month'].year}",
                        m["loads"],
                        m["topups"],
                        m["returns"],
                        m["spent"],
                        m["litres"],
                    ]
                    for m in b["months"]
                ],
            )
        )
    stem = _stem("agilis-cards", p)
    return table_export.respond(book, format, stem)


@router.get("/overview", response_model=OverviewOut)
async def get_overview(principal: Reader, session: Session, p: PeriodQ, gouvernorats: Chosen = None) -> dict[str, Any]:
    """Every directorate at once, for the official who allots the budgets (Yamen 2026-11-30): each main card's balance
    at the start and remaining, the consumption, the vehicle cards, the interventions, the repairs and oil changes,
    the km and the stops outside the stations, by directorate and by unit; the units and vehicles that consumed the
    most and the least; the months. ``gouvernorats`` keeps the directorates chosen (all when absent); a regional
    account sees its own directorate."""
    return await cards.overview(session, principal, p, gouvernorats)


@router.get("/overview/export", response_class=Response, responses=_FILES)
async def export_overview(
    principal: Reader, session: Session, p: PeriodQ, format: Fmt = "xlsx", gouvernorats: Chosen = None
) -> Response:
    o = await cards.overview(session, principal, p, gouvernorats)
    names = {g.code: g.name_ar for g in await session.scalars(select(Gouvernorat))}
    common = ["عدد الوسائل", "الاستهلاك (د)", "اللترات", "أرصدة بطاقات الوسائل (د)", "التدخلات", "الإصلاحات",
              "تغيير الزيت", "كلفة الزيت (د)", "كلفة الصيانة والقطع (د)", "الكلفة الجملية (د)", "كم Traccar",
              "كم المكتوب", "د لكل تدخل", "د لكل 100 كم", "التوقفات خارج الثكنات", "ساعات التوقف",
              "توقفات تنتظر التحقق"]  # fmt: skip

    def figures(x: dict[str, Any]) -> list[Any]:
        return [x["vehicles"], x["spent"], x["litres"], x["cards_balance"], x["interventions"], x["repairs"],
                x["oil_changes"], x["oil_cost"], x["maintenance_cost"], x["total_cost"], x["km_gps"], x["km_written"],
                x["per_intervention"], x["per_100km"], x["stops"], x["stop_hours"], x["stops_open"]]  # fmt: skip

    def main(x: dict[str, Any]) -> list[Any]:
        m = x["main"]
        return [m["opening"], m["loads"], m["topups"], m["returns"], m["closing"]]

    head = ["الإدارة الجهوية", "رصيد البطاقة الأساسية في البداية (د)", "التزويد (د)", "تغذية البطاقات (د)",
            "الإرجاع (د)", "الرصيد المتبقي (د)", *common]  # fmt: skip
    body = [[names.get(d["gouvernorat_code"], d["gouvernorat_code"]), *main(d), *figures(d)] for d in o["directorates"]]
    body.append(["المجموع", *main(o["total"]), *figures(o["total"])])
    when = _when(p)
    book = table_export.Book(
        f"المتابعة العامة لبطاقات Agilis · {when}",
        [
            table_export.Sheet("الإدارات الجهوية", head, body),
            table_export.Sheet(
                "الوحدات",
                ["الوحدة", "الإدارة الجهوية", *common],
                [
                    [u["unit_name"], names.get(u["gouvernorat_code"], u["gouvernorat_code"]), *figures(u)]
                    for u in o["units"]
                ],
            ),
        ],
    )
    book.sheets.append(
        table_export.Sheet(
            "الوسائل",
            ["الوسيلة", "رقم البطاقة", "الوحدة", "الإدارة الجهوية", "التغذية (د)", "الاستهلاك (د)", "اللترات",
             "الرصيد المتبقي (د)", "التدخلات", "الإصلاحات", "تغيير الزيت", "كم", "د لكل 100 كم",
             "التوقفات خارج الثكنات"],
            [[" · ".join(s for s in (v["code"], v["label"]) if s), v["card_no"], v["unit_name"],
              names.get(v["gouvernorat_code"], v["gouvernorat_code"]), v["topups"], v["spent"], v["litres"],
              v["closing"], v["interventions"], v["repairs"], v["oil_changes"], v["km"], v["per_100km"], v["stops"]]
             for v in o["vehicles"]],
        )
    )  # fmt: skip
    if o["months"]:
        book.sheets.append(
            table_export.Sheet(
                "حسب الشهر",
                [
                    "الشهر",
                    "تزويد البطاقات الأساسية (د)",
                    "تغذية البطاقات (د)",
                    "الإرجاع (د)",
                    "الاستهلاك (د)",
                    "اللترات",
                ],
                [
                    [
                        f"{MONTH_AR[m['month'].month - 1]} {m['month'].year}",
                        m["loads"],
                        m["topups"],
                        m["returns"],
                        m["spent"],
                        m["litres"],
                    ]
                    for m in o["months"]
                ],
            )
        )
    stem = _stem("agilis-overview", p)
    return table_export.respond(book, format, stem)


@router.get("/movements", response_model=list[MoveOut])
async def get_movements(
    principal: Reader, session: Session, p: PeriodQ, gouvernorat: Gov = None
) -> list[dict[str, Any]]:
    """Every movement of the period, the main card's loads and the vehicles' top-ups and returns, newest first."""
    return await cards.movements(session, principal, gouvernorat, p)


@router.get("/movements/export", response_class=Response, responses=_FILES)
async def export_movements(
    principal: Reader, session: Session, p: PeriodQ, format: Fmt = "xlsx",
    gouvernorat: Gov = None,
) -> Response:  # fmt: skip
    rows = await cards.movements(session, principal, gouvernorat, p)
    head = ["التاريخ", "الحركة", "الوسيلة", "الوحدة", "المبلغ (د)", "ملاحظة", "الحالة", "سبب الإلغاء", "سجّلها"]
    body = [
        [r["on_date"], KIND_AR[r["kind"]], r["vehicle"], r["unit_name"], r["amount"], r["note"],
         "ملغاة" if r["state"] == "cancelled" else "سارية", r["cancel_reason"], r["created_by_name"]]
        for r in rows
    ]  # fmt: skip
    gov = cards.gov_of(principal, gouvernorat)
    book = table_export.single("حركات بطاقات Agilis", head, body, _title(gov, p, "حركات بطاقات Agilis"))
    stem = _stem("agilis-movements", p)
    return table_export.respond(book, format, stem)


# ---------------------------------------------------------------- writing


class LoadIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gouvernorat: int | None = Field(default=None, ge=1, le=99)
    on_date: date
    amount: Annotated[float, Field(gt=0, le=100_000_000)]
    note: str | None = Field(default=None, max_length=300)


class TopupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: uuid.UUID
    kind: Literal["topup", "return", "opening"] = "topup"
    on_date: date
    amount: Amount
    note: str | None = Field(default=None, max_length=300)


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=300)


@router.post("/loads", response_model=MoveOut, status_code=201)
async def post_load(principal: Typist, session: Session, body: LoadIn) -> dict[str, Any]:
    """A load of the directorate's main card: the year's amount at its start, or any extra during the year."""
    row = await cards.add_load(
        session, principal, body.gouvernorat, body.on_date, body.amount, body.note, audit.actor_of(principal),
        audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.card_load", target=str(row.id),
        details={"on_date": str(body.on_date), "amount": str(body.amount)}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    await session.refresh(row)
    return cards._move(row, "load", None)


@router.post("/topups", response_model=MoveOut, status_code=201)
async def post_topup(principal: Typist, session: Session, body: TopupIn) -> dict[str, Any]:
    """A vehicle's card fed from the main card (``topup``), money sent back to it (``return``), or what the card held
    when the platform started following it (``opening``, not drawn from the main card)."""
    row = await cards.add_topup(
        session, principal, body.resource_id, body.kind, body.on_date, body.amount, body.note,
        audit.actor_of(principal), audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.card_topup", target=str(row.id),
        details={"resource_id": str(body.resource_id), "kind": body.kind, "on_date": str(body.on_date),
                 "amount": str(body.amount)},
        gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    await session.refresh(row)
    v = await fleet.vehicles(session, principal, resource_id=row.resource_id)
    return cards._move(row, row.kind, v[0] if v else None)


@router.post("/movements/{move_id}/cancel", response_model=MoveOut)
async def cancel_movement(principal: Typist, session: Session, move_id: uuid.UUID, body: CancelIn) -> dict[str, Any]:
    """A movement typed by mistake, cancelled with its reason (never deleted); a cancelled one changes no more."""
    row = await cards.cancel(session, principal, move_id, body.reason)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.card_cancel", target=str(row.id),
        reason=row.cancel_reason, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    await session.refresh(row)
    if isinstance(row, CardTopup):
        v = await fleet.vehicles(session, principal, resource_id=row.resource_id)
        return cards._move(row, row.kind, v[0] if v else None)
    return cards._move(row, "load", None)


class NumberIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gouvernorat: int | None = Field(default=None, ge=1, le=99)
    resource_id: uuid.UUID | None = None
    card_no: str | None = Field(default=None, pattern=r"^[0-9A-Za-z][0-9A-Za-z -]{2,28}[0-9A-Za-z]$")


class NumberOut(BaseModel):
    gouvernorat_code: int
    resource_id: uuid.UUID | None
    card_no: str | None


@router.put("/numbers", response_model=NumberOut)
async def put_number(principal: Typist, session: Session, body: NumberIn) -> dict[str, Any]:
    """The number printed on the main card (no ``resource_id``) or on a vehicle's card, to find it by its number; a
    replaced card takes its new number, an empty one takes it off. Never a PIN or any secret."""
    gov, old, new = await cards.set_number(
        session, principal, body.gouvernorat, body.resource_id, body.card_no, audit.actor_of(principal),
        audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.card_number",
        target=str(body.resource_id) if body.resource_id else f"main:{gov}", details={"old": old, "new": new},
        gouvernorats=[gov],
    )  # fmt: skip
    await session.commit()
    return {"gouvernorat_code": gov, "resource_id": body.resource_id, "card_no": new}
