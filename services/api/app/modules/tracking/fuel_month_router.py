"""The fuel month routes (``/api/v1/staff/tracking/fuel-month``, Yamen 2026-11-30, the ideas of the Sfax «Gazoil»
application): the reconciliation of each vehicle (km written, km of the GPS, km kept), the maintenance department's
decision on a disagreement, the tanks, the month's budget against the Agilis card, its closing, and every table as
CSV, Excel or PDF (the export rule).

Who does what: the directorate (ops manager) and the maintenance department type the budget and the tanks; only the
maintenance department (and the system administrator) decides a disagreement and closes the month. The readers of
the fleet read it; a regional account reads its own gouvernorat, a national one names the gouvernorat it reads.
"""

import dataclasses
import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.tracking import domain, fleet, fuel_report
from app.modules.tracking import fuel_month as fm

router = APIRouter(prefix="/api/v1/staff/tracking/fuel-month", tags=["staff", "tracking"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.FLEET_READ_ROLES))]
Typist = Annotated[Principal, Depends(require_roles(*domain.VOUCHER_ROLES))]
Decider = Annotated[Principal, Depends(require_roles(*domain.SETTINGS_ROLES))]
MonthQ = Annotated[str, Query(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
MonthStr = Annotated[str, Field(pattern=r"^\d{4}-(0[1-9]|1[0-2])$")]
Gov = Annotated[int | None, Query(ge=1, le=99)]
Fmt = Annotated[table_export.Format, Query()]
Litres = Annotated[float, Field(ge=0, le=2000)]
Money = Annotated[float, Field(ge=0, le=100_000_000)]
Signed = Annotated[float, Field(ge=-1_000_000, le=100_000_000)]
_FILES: dict[int | str, dict[str, Any]] = {
    200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}
}

STATUS_AR = {
    "match": "مطابق (GPS)",
    "dispute": "خلاف ينتظر القرار",
    "decided": "بقرار",
    "no_gps": "دون GPS (المكتوب)",
    "idle": "دون نشاط",
    "out": "خارج الخدمة",
}


def _month(value: str) -> date:
    year, mon = (int(x) for x in value.split("-"))
    return date(year, mon, 1)


def _dec(v: float | None) -> Decimal | None:
    return Decimal(str(v)) if v is not None else None


# ---------------------------------------------------------------- the shapes


class LineOut(BaseModel):
    resource_id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_id: uuid.UUID
    unit_name: str
    tracked: bool
    km_declared: int | None
    km_gps: int | None
    coverage: int | None
    gap_pct: int | None
    km_kept: int | None
    hours: float | None
    refuel_l: float
    tank_start_l: float | None
    tank_start_typed: bool
    tank_end_l: float | None
    litres: float | None
    cost: float | None
    status: str
    out_reason: str | None
    decided_km: int | None
    decided_reason: str | None
    decided_by_name: str | None
    missions: int
    l100: float | None
    norm_l100: float | None
    norm_lh: float | None
    issues: list[str]
    complete: bool
    fuel_type: str
    price: float


class FuelTotal(BaseModel):
    fuel_type: str
    price: float
    litres: float
    cost: float


class Signatory(BaseModel):
    model_config = ConfigDict(extra="forbid")
    title: str = Field(max_length=120)
    name: str = Field(default="", max_length=120)


class MonthOut(BaseModel):
    gouvernorat_code: int
    month: date
    state: Literal["open", "closed"]
    price: float
    carry_in: float | None
    carry_in_typed: bool
    allocation: float
    extra: float
    agilis_balance: float | None
    gap_reason: str | None
    litres: float
    consumed: float
    remaining: float | None
    agilis_gap: float | None
    blockers: list[str]
    previous_open: bool
    closed_at: datetime | None
    closed_by_name: str | None
    gap_pct: int
    coverage_pct: int
    lines: list[LineOut]
    # By kind of fuel (0144); ``price`` above is gasoil's.
    fuels: list[FuelTotal]
    # The official report (0145): its number, notes and signatures (the month before's when none typed yet).
    report_no: str | None
    notes: str | None
    signatories: list[Signatory]


class UnitFuel(BaseModel):
    unit_id: uuid.UUID
    unit_name: str
    vehicles: int
    km: int
    hours: float
    litres: float
    cost: float


class IncidentFuel(BaseModel):
    incident_id: uuid.UUID
    title: str | None
    category: str | None
    at: datetime | None
    vehicles: int
    litres: float
    cost: float
    estimated: bool


class ConsumptionOut(BaseModel):
    """The month's litres by unit and by intervention; what no mission explains is the rest of the month."""

    month: date
    state: Literal["open", "closed"]
    litres: float
    consumed: float
    units: list[UnitFuel]
    interventions: list[IncidentFuel]
    outside_missions_l: float
    fuels: list[FuelTotal]


async def _out(session: AsyncSession, m: fm.Month) -> MonthOut:
    s = await fleet.settings(session)
    row = m.row
    return MonthOut(
        gouvernorat_code=m.gouvernorat_code,
        month=m.month,
        state="closed" if m.state == "closed" else "open",
        price=m.price,
        carry_in=m.carry_in,
        carry_in_typed=row is not None and row.carry_in is not None and m.state != "closed",
        allocation=m.allocation,
        extra=m.extra,
        agilis_balance=m.agilis_balance,
        gap_reason=m.gap_reason,
        litres=m.litres,
        consumed=m.consumed,
        remaining=m.remaining,
        agilis_gap=m.agilis_gap,
        blockers=[] if m.state == "closed" else m.blockers(),
        previous_open=m.previous_open,
        closed_at=row.closed_at if row is not None else None,
        closed_by_name=row.closed_by_name if row is not None else None,
        gap_pct=s.gap_pct,
        coverage_pct=s.coverage_pct,
        lines=[LineOut(**dataclasses.asdict(x), complete=x.complete) for x in m.lines],
        fuels=[FuelTotal(**f) for f in m.fuels()],
        report_no=row.report_no if row is not None else None,
        notes=row.notes if row is not None else None,
        signatories=[
            Signatory(**x)
            for x in fuel_report._signatories(
                row, await fm._row(session, m.gouvernorat_code, fm.previous_month(m.month))
            )
        ],
    )


async def _consumption(session: AsyncSession, m: fm.Month) -> ConsumptionOut:
    incidents = await fm.by_intervention(session, m)
    explained = round(sum(i["litres"] for i in incidents), 1)
    return ConsumptionOut(
        month=m.month,
        state="closed" if m.state == "closed" else "open",
        litres=m.litres,
        consumed=m.consumed,
        units=[UnitFuel(**u) for u in fm.by_unit(m)],
        interventions=[IncidentFuel(**i) for i in incidents],
        outside_missions_l=max(round(m.litres - explained, 1), 0.0),
        fuels=[FuelTotal(**f) for f in m.fuels()],
    )


def _title(m: fm.Month, what: str) -> str:
    return f"{what} · الولاية {m.gouvernorat_code} · {m.month:%m/%Y}{' (مغلق)' if m.state == 'closed' else ''}"


# ---------------------------------------------------------------- reading


@router.get("", response_model=MonthOut)
async def get_month(principal: Reader, session: Session, month: MonthQ, gouvernorat: Gov = None) -> MonthOut:
    """The reconciliation of the month: each vehicle's km written, read by the GPS and kept, its litres and cost."""
    return await _out(session, await fm.load(session, principal, gouvernorat, _month(month)))


@router.get("/export", response_class=Response, responses=_FILES)
async def export_month(
    principal: Reader, session: Session, month: MonthQ, format: Fmt = "xlsx", gouvernorat: Gov = None
) -> Response:
    m = await fm.load(session, principal, gouvernorat, _month(month))
    names = await fleet.fuel_names(session)
    head = ["الوسيلة", "الوحدة", "الوقود", "سعر اللتر (د)", "كم المكتوب", "كم GPS", "تغطية GPS (%)", "الفارق (%)",
            "كم المعتمد", "الساعات", "التزوّد (ل)", "الخزان أول الشهر (ل)", "الخزان آخر الشهر (ل)",
            "اللترات المعتمدة", "ل/100 كم",
            "المعيار ل/100", "الكلفة (د)", "الحالة", "سبب القرار", "صاحب القرار"]  # fmt: skip
    body = [
        [" · ".join(v for v in (x.code, x.label) if v), x.unit_name, names.get(x.fuel_type, x.fuel_type), x.price,
         x.km_declared, x.km_gps, x.coverage, x.gap_pct,
         x.km_kept, x.hours, x.refuel_l, x.tank_start_l, x.tank_end_l, x.litres, x.l100, x.norm_l100, x.cost,
         STATUS_AR.get(x.status, x.status), x.decided_reason or x.out_reason, x.decided_by_name]
        for x in m.lines
    ]  # fmt: skip
    book = table_export.single("المقابلة والاعتماد", head, body, _title(m, "المقابلة والاعتماد"))
    return table_export.respond(book, format, f"fuel-reconciliation-{month}")


@router.get("/report", response_class=Response, responses=_FILES)
async def official_report(
    principal: Reader,
    session: Session,
    month: MonthQ,
    fuel: Annotated[str, Query(pattern=r"^[a-z][a-z0-9_]{1,29}$")] = fleet.DEFAULT_FUEL,
    format: Annotated[Literal["pdf", "xlsx"], Query()] = "pdf",
    gouvernorat: Gov = None,
) -> Response:
    """The official report of the month for one fuel («جدول استهلاك المحروقات»), as the directorate signs it: the
    budget, each vehicle by its unit with its odometer, tank, refuels and ratio, the vouchers day by day, the notes and
    the signatures. A printed document: PDF or Excel."""
    if fuel not in await fleet.fuel_prices(session):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_fuel")
    report = await fuel_report.build(session, principal, gouvernorat, _month(month), fuel, datetime.now(UTC))
    content = fuel_report.render_pdf(report) if format == "pdf" else fuel_report.render_xlsx(report)
    return table_export.response(content, format, f"fuel-report-{fuel}-{month}")


@router.get("/consumption", response_model=ConsumptionOut)
async def get_consumption(
    principal: Reader, session: Session, month: MonthQ, gouvernorat: Gov = None
) -> ConsumptionOut:
    """The same litres by unit and by intervention (closed month: the kept litres shared over the missions)."""
    return await _consumption(session, await fm.load(session, principal, gouvernorat, _month(month)))


@router.get("/consumption/export", response_class=Response, responses=_FILES)
async def export_consumption(
    principal: Reader,
    session: Session,
    month: MonthQ,
    format: Fmt = "xlsx",
    by: Literal["unit", "intervention"] = "unit",
    gouvernorat: Gov = None,
) -> Response:
    m = await fm.load(session, principal, gouvernorat, _month(month))
    c = await _consumption(session, m)
    if by == "unit":
        head = ["الوحدة", "الوسائل", "كم المعتمد", "الساعات", "اللترات", "الكلفة (د)"]
        body: list[list[Any]] = [[u.unit_name, u.vehicles, u.km, u.hours, u.litres, u.cost] for u in c.units]
        sheet = "الاستهلاك حسب الوحدة"
    else:
        head = ["التاريخ", "التدخل", "الصنف", "الوسائل", "اللترات", "الكلفة (د)", "تقديري"]
        body = [
            [i.at, i.title, i.category, i.vehicles, i.litres, i.cost, "نعم" if i.estimated else "لا"]
            for i in c.interventions
        ]
        # The litres no mission explains, at the month's average price (its fuels mixed).
        avg = m.consumed / m.litres if m.litres else m.price
        body.append(["", "خارج المهمات", "", "", c.outside_missions_l, round(c.outside_missions_l * avg, 3), ""])
        sheet = "الاستهلاك حسب التدخل"
    book = table_export.single(sheet, head, body, _title(m, sheet))
    return table_export.respond(book, format, f"fuel-consumption-{by}-{month}")


# ---------------------------------------------------------------- writing


class BudgetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: MonthStr
    gouvernorat: int | None = Field(default=None, ge=1, le=99)
    carry_in: Signed | None = None
    allocation: Money | None = None
    extra: Money | None = None
    agilis_balance: Signed | None = None
    gap_reason: str | None = Field(default=None, max_length=500)
    report_no: str | None = Field(default=None, max_length=30)
    notes: str | None = Field(default=None, max_length=2000)
    signatories: list[Signatory] | None = Field(default=None, max_length=6)


@router.put("/budget", response_model=MonthOut)
async def put_budget(principal: Typist, session: Session, body: BudgetIn) -> MonthOut:
    """The month's budget: the carry-over of the first month (later ones come from the month before), the
    allocation, the extra, the Agilis balance typed at the end of the month and the reason of a gap."""
    m = _month(body.month)
    gov = fm._gov_of(principal, body.gouvernorat)
    month = await fm.load(session, principal, gov, m)
    row = await fm.own_row(session, principal, gov, m)
    given = body.model_dump(exclude_unset=True, exclude={"month", "gouvernorat"})
    if "carry_in" in given and month.carry_in is not None and (month.row is None or month.row.carry_in is None):
        # The month before was closed: the carry-over is its remainder, never typed again.
        raise HTTPException(status.HTTP_409_CONFLICT, "carry_in_from_previous")
    for key in ("carry_in", "allocation", "extra", "agilis_balance"):
        if key in given:
            value = given[key]
            if value is None and key in ("allocation", "extra"):
                value = 0
            setattr(row, key, _dec(value))
    if "gap_reason" in given:
        reason = (body.gap_reason or "").strip()
        if reason and len(reason) < 3:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_too_short")
        row.gap_reason = reason or None
    for key in ("report_no", "notes"):
        if key in given:
            setattr(row, key, (given[key] or "").strip() or None)
    if "signatories" in given:
        row.signatories = [s.model_dump() for s in body.signatories] if body.signatories else None
    row.updated_at = datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.fuel_budget", target=str(row.id),
        details={k: (str(v) if v is not None else None) for k, v in given.items()}, gouvernorats=[gov],
    )  # fmt: skip
    await session.commit()
    return await _out(session, await fm.load(session, principal, gov, m))


class TankIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: MonthStr
    tank_start_l: Litres | None = None
    tank_end_l: Litres | None = None
    out_reason: str | None = Field(default=None, max_length=300)


async def _line_of(session: AsyncSession, principal: Principal, resource_id: uuid.UUID, m: date) -> fm.Month:
    v = await fleet.vehicles(session, principal, resource_id=resource_id)
    if not v:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return await fm.load(session, principal, v[0].gouvernorat_code, m)


def _find(month: fm.Month, resource_id: uuid.UUID) -> fm.Line:
    for x in month.lines:
        if x.resource_id == resource_id:
            return x
    raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


@router.put("/vehicles/{resource_id}", response_model=MonthOut)
async def put_tank(principal: Typist, session: Session, resource_id: uuid.UUID, body: TankIn) -> MonthOut:
    """The tank at the start of the first month and at the end of each month, or the vehicle out of service."""
    m = _month(body.month)
    month = await _line_of(session, principal, resource_id, m)
    line = _find(month, resource_id)
    given = body.model_dump(exclude_unset=True, exclude={"month"})
    if "tank_start_l" in given and line.tank_start_l is not None and not line.tank_start_typed:
        # The tank at the start is the tank at the end of the month before: one figure, one source.
        raise HTTPException(status.HTTP_409_CONFLICT, "tank_start_from_previous")
    row = await fm.own_row(session, principal, month.gouvernorat_code, m)
    x = await fm.own_line(session, row, resource_id)
    if "tank_start_l" in given:
        x.tank_start_l = _dec(body.tank_start_l)
    if "tank_end_l" in given:
        x.tank_end_l = _dec(body.tank_end_l)
    if "out_reason" in given:
        reason = (body.out_reason or "").strip()
        if reason and len(reason) < 3:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_too_short")
        x.out_reason = reason or None
    x.updated_at = datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.fuel_tank", target=str(resource_id),
        details={k: (str(v) if v is not None else None) for k, v in given.items()},
        gouvernorats=[month.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await _out(session, await fm.load(session, principal, month.gouvernorat_code, m))


class DecisionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: MonthStr
    decided_km: int = Field(ge=0, le=100_000)
    reason: str = Field(min_length=3, max_length=500)


@router.post("/vehicles/{resource_id}/decision", response_model=MonthOut)
async def decide(principal: Decider, session: Session, resource_id: uuid.UUID, body: DecisionIn) -> MonthOut:
    """The maintenance department's decision on a disagreement between the km written and the GPS: the km kept and
    its reason. Only a line in disagreement (or already decided) takes one."""
    m = _month(body.month)
    month = await _line_of(session, principal, resource_id, m)
    line = _find(month, resource_id)
    if line.status not in ("dispute", "decided"):
        raise HTTPException(status.HTTP_409_CONFLICT, "no_dispute")
    row = await fm.own_row(session, principal, month.gouvernorat_code, m)
    x = await fm.own_line(session, row, resource_id)
    x.decided_km, x.decided_reason = body.decided_km, body.reason.strip()
    x.decided_by, x.decided_by_name = audit.actor_of(principal), audit.name_of(principal)
    x.decided_at = x.updated_at = datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.fuel_decision", target=str(resource_id),
        reason=x.decided_reason,
        details={"month": body.month, "km_declared": line.km_declared, "km_gps": line.km_gps,
                 "decided_km": body.decided_km},
        gouvernorats=[month.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await _out(session, await fm.load(session, principal, month.gouvernorat_code, m))


class CloseIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    month: MonthStr
    gouvernorat: int | None = Field(default=None, ge=1, le=99)


@router.post("/close", response_model=MonthOut)
async def close_month(principal: Decider, session: Session, body: CloseIn) -> MonthOut:
    """Freeze the month and its lines: refused while it is not over or incomplete (409 with the blockers)."""
    month = await fm.close(session, principal, body.gouvernorat, _month(body.month))
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.fuel_close",
        target=str(month.row.id) if month.row is not None else None,
        details={"month": body.month, "litres": month.litres, "consumed": month.consumed},
        gouvernorats=[month.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await _out(session, month)
