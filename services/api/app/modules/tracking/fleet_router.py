"""OS11 package B routes (``/api/v1/staff/tracking``): the odometer board and its corrections, the oil changes, the fuel
vouchers and refuels, the consumption and the costs of the vehicles, their settings, and every table as CSV, Excel or
PDF (the export rule). Each directorate sees its own vehicles; the central room, the maintenance department and the
inspector general see all of them."""

import uuid
from datetime import UTC, date, datetime
from decimal import Decimal
from typing import Annotated, Any, Literal, get_args

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.ops.domain import ResourceKind
from app.modules.tracking import domain, fleet
from app.modules.tracking.models import FuelType, KindRule, OilChange

router = APIRouter(prefix="/api/v1/staff/tracking", tags=["staff", "tracking"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.FLEET_READ_ROLES))]
OilWriter = Annotated[Principal, Depends(require_roles(*domain.OIL_ROLES))]
VoucherWriter = Annotated[Principal, Depends(require_roles(*domain.VOUCHER_ROLES))]
SettingsWriter = Annotated[Principal, Depends(require_roles(*domain.SETTINGS_ROLES))]
OdoFixer = Annotated[Principal, Depends(require_roles(*domain.ODO_FIX_ROLES))]
Fmt = Annotated[table_export.Format, Query()]
Gov = Annotated[int | None, Query(ge=1, le=99)]
_FILES: dict[int | str, dict[str, Any]] = {
    200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}
}


def _period(start: date | None, end: date | None, days: int = 30) -> tuple[date, date]:
    end = end or fleet.today()
    start = start or date.fromordinal(end.toordinal() - days + 1)
    fleet.check_period(start, end)
    return start, end


def _scope(principal: Principal, gouvernorat: int | None) -> str:
    if not principal.is_national:
        return f"الولاية {principal.gouvernorat_code}"
    return "وطني" if gouvernorat is None else f"الولاية {gouvernorat}"


def _vehicle(r: dict[str, Any]) -> str:
    return " · ".join(x for x in (r.get("code"), r.get("label")) if x)


# ---------------------------------------------------------------- the odometer board


class Place(BaseModel):
    lat: float
    lon: float


class BoardRow(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_name: str
    gouvernorat_code: int
    positioning: str
    tracked: bool
    corrected: bool
    location: Place | None
    location_at: datetime | None
    location_source: str | None
    odometer_start: int | None
    odometer_end: int | None
    km: int | None
    km_day: float | None


@router.get("/odometer", response_model=list[BoardRow])
async def odometer_board(
    principal: Reader, session: Session, start: date | None = None, end: date | None = None, gouvernorat: Gov = None
) -> list[dict[str, Any]]:
    s, e = _period(start, end)
    return await fleet.board(session, principal, s, e, gouvernorat)


@router.get("/odometer/export", response_class=Response, responses=_FILES)
async def odometer_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _period(start, end)
    rows = await fleet.board(session, principal, s, e, gouvernorat)
    head = ["الوسيلة", "الوحدة", "التموقع", "آخر موقع", f"العدّاد في {s:%d/%m/%Y}", f"العدّاد في {e:%d/%m/%Y}",
            "المسافة (كم)", "كم/يوم", "مصحّح"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], r["positioning"], r["location_at"], r["odometer_start"], r["odometer_end"],
         r["km"], r["km_day"], r["corrected"]]
        for r in rows
    ]  # fmt: skip
    book = table_export.single("المواقع والعدّاد", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e}")
    return table_export.respond(book, format, f"odometer-{s}-{e}")


class FixIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    correct_km: int = Field(ge=0, le=5_000_000)
    read_at: datetime | None = None
    reason: str = Field(min_length=3, max_length=300)


class FixOut(BaseModel):
    id: uuid.UUID
    resource_id: uuid.UUID
    label: str
    code: str | None
    kind: str
    gouvernorat_code: int
    read_at: datetime
    tracker_km: float
    offset_km: int
    correct_km: int
    reason: str
    created_by_name: str | None
    created_at: datetime


@router.post("/vehicles/{resource_id}/odometer-fix", response_model=FixOut, status_code=status.HTTP_201_CREATED)
async def odometer_fix(principal: OdoFixer, session: Session, resource_id: uuid.UUID, body: FixIn) -> dict[str, Any]:
    """The right reading of a tracker's odometer, from the vehicle's dashboard; the gap is kept for every later
    reading. A correction is undone by another one (the tracker's own reading)."""
    row = await fleet.correct(
        session, principal, resource_id, body.correct_km, body.read_at or datetime.now(UTC), body.reason,
        audit.actor_of(principal), audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="tracking.odometer_fix",
        target=str(resource_id),
        reason=row.reason,
        details={"tracker_km": float(row.tracker_km), "correct_km": row.correct_km, "offset_km": row.offset_km},
        gouvernorats=[row.gouvernorat_code],
    )
    await session.commit()
    return (await fleet.corrections(session, principal, resource_id))[0]


@router.get("/odometer/fixes", response_model=list[FixOut])
async def odometer_fixes(
    principal: Reader, session: Session, resource_id: uuid.UUID | None = None
) -> list[dict[str, Any]]:
    return await fleet.corrections(session, principal, resource_id)


@router.get("/odometer/fixes/export", response_class=Response, responses=_FILES)
async def odometer_fixes_export(principal: Reader, session: Session, format: Fmt = "xlsx") -> Response:
    rows = await fleet.corrections(session, principal)
    head = ["الوسيلة", "تاريخ القراءة", "Traccar (كم)", "الفارق (كم)", "المعتمد (كم)", "السبب", "بواسطة"]
    body = [
        [_vehicle(r), r["read_at"], r["tracker_km"], r["offset_km"], r["correct_km"], r["reason"], r["created_by_name"]]
        for r in rows
    ]
    return table_export.respond(table_export.single("سجل تصحيح العدّاد", head, body), format, "odometer-fixes")


# ---------------------------------------------------------------- oil


class OilPlace(BaseModel):
    lat: float
    lon: float
    at_unit: bool


class OilRow(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    profile: str
    unit_name: str
    gouvernorat_code: int
    tracked: bool
    corrected: bool
    odometer_km: int | None
    plan_km: int
    registered: bool
    last_on: date | None
    last_km: int | None
    since_km: int | None
    left_km: int | None
    days_left: int | None
    state: str
    next_reminder_km: int | None
    over_since: date | None
    central: bool
    read_on: date | None
    reading_old: bool
    location: OilPlace | None


@router.get("/oil", response_model=list[OilRow])
async def oil_board(principal: Reader, session: Session, gouvernorat: Gov = None) -> list[dict[str, Any]]:
    """Every vehicle of the scope against its oil plan (also the «oil» layer of the interactive map)."""
    return await fleet.oil(session, principal, gouvernorat)


_OIL_STATE = {"over": "تجاوز العتبة", "due": "تذكير", "ok": "سليم", "unregistered": "دون تسجيل أول",
              "no_odometer": "دون عدّاد"}  # fmt: skip


@router.get("/oil/export", response_class=Response, responses=_FILES)
async def oil_export(principal: Reader, session: Session, format: Fmt = "xlsx", gouvernorat: Gov = None) -> Response:
    rows = await fleet.oil(session, principal, gouvernorat)
    head = ["الوسيلة", "الوحدة", "الخطة (كم)", "آخر تغيير", "عدّاده (كم)", "العدّاد الآن", "المقطوع (كم)",
            "المتبقي (كم)", "يبلغ العتبة (يوم)", "الحالة"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], r["plan_km"], r["last_on"], r["last_km"], r["odometer_km"], r["since_km"],
         r["left_km"], r["days_left"], _OIL_STATE[r["state"]]]
        for r in rows
    ]  # fmt: skip
    book = table_export.single("تغيير الزيوت", head, body, _scope(principal, gouvernorat))
    return table_export.respond(book, format, "oil-changes")


class OilSummaryRow(BaseModel):
    gouvernorat_code: int
    vehicles: int
    over: int
    soon: int
    unregistered: int
    car_l: float
    truck_l: float
    central: int


@router.get("/oil/summary", response_model=list[OilSummaryRow])
async def oil_summary(
    principal: Reader, session: Session, horizon_days: Annotated[int, Query(ge=1, le=90)] = 14
) -> list[dict[str, Any]]:
    """By directorate, for the maintenance department: what reaches its threshold and the oil to prepare."""
    rows = await fleet.oil(session, principal)
    return fleet.oil_summary(rows, await fleet.settings(session), horizon_days)


@router.get("/oil/summary/export", response_class=Response, responses=_FILES)
async def oil_summary_export(
    principal: Reader, session: Session, format: Fmt = "xlsx", horizon_days: Annotated[int, Query(ge=1, le=90)] = 14
) -> Response:
    rows = fleet.oil_summary(await fleet.oil(session, principal), await fleet.settings(session), horizon_days)
    head = ["الولاية", "وسائل متابَعة", "تجاوزت", f"خلال {horizon_days} يوما", "دون تسجيل", "زيت السيارات (ل)",
            "زيت الشاحنات (ل)"]  # fmt: skip
    body = [
        [r["gouvernorat_code"], r["vehicles"], r["over"], r["soon"], r["unregistered"], r["car_l"], r["truck_l"]]
        for r in rows
    ]
    book = table_export.single("متابعة تغيير الزيوت حسب الإدارة", head, body)
    return table_export.respond(book, format, "oil-summary")


class OilIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done_on: date
    odometer_km: int | None = Field(default=None, ge=0, le=5_000_000)
    plan_km: int | None = Field(default=None, ge=1000, le=100_000)
    grade: str | None = Field(default=None, max_length=40)
    litres: Decimal | None = Field(default=None, gt=0, le=200)
    cost: Decimal | None = Field(default=None, ge=0, le=1_000_000)
    note: str | None = Field(default=None, max_length=300)


class OilPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    done_on: date | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=5_000_000)
    plan_km: int | None = Field(default=None, ge=1000, le=100_000)
    grade: str | None = Field(default=None, max_length=40)
    litres: Decimal | None = Field(default=None, gt=0, le=200)
    cost: Decimal | None = Field(default=None, ge=0, le=1_000_000)
    note: str | None = Field(default=None, max_length=300)


class OilChangeOut(BaseModel):
    model_config = ConfigDict(from_attributes=True)
    id: uuid.UUID
    resource_id: uuid.UUID
    done_on: date
    odometer_km: int
    plan_km: int
    grade: str | None
    litres: float | None
    cost: float | None
    note: str | None
    created_by_name: str | None
    created_at: datetime


@router.get("/vehicles/{resource_id}/oil", response_model=list[OilChangeOut])
async def oil_history(principal: Reader, session: Session, resource_id: uuid.UUID) -> list[OilChange]:
    return await fleet.changes(session, principal, resource_id)


@router.post("/vehicles/{resource_id}/oil", response_model=OilChangeOut, status_code=status.HTTP_201_CREATED)
async def oil_record(principal: OilWriter, session: Session, resource_id: uuid.UUID, body: OilIn) -> OilChange:
    """An oil change: the first one of a vehicle starts the count, every later one starts it again."""
    row = await fleet.record_oil(
        session, principal, resource_id, body.done_on, body.odometer_km, body.plan_km, body.grade, body.litres,
        body.cost, body.note, audit.actor_of(principal), audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.oil_change", target=str(row.id),
        details={"resource_id": str(resource_id), "odometer_km": row.odometer_km}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    await session.refresh(row)
    return row


@router.patch("/oil/{change_id}", response_model=OilChangeOut)
async def oil_edit(principal: OilWriter, session: Session, change_id: uuid.UUID, body: OilPatch) -> OilChange:
    row = await fleet.change_in_scope(session, principal, change_id)
    values = body.model_dump(exclude_unset=True)
    if "done_on" in values and values["done_on"] is not None and values["done_on"] > fleet.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "date_in_future")
    for key, value in values.items():
        if value is not None or key in ("grade", "litres", "cost", "note"):
            setattr(row, key, value)
    row.updated_at = datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.oil_change_edit", target=str(row.id),
        details={"changed": sorted(values)}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    await session.refresh(row)
    return row


@router.delete("/oil/{change_id}", status_code=status.HTTP_204_NO_CONTENT)
async def oil_delete(principal: OilWriter, session: Session, change_id: uuid.UUID) -> Response:
    """A change recorded by mistake; the previous one (if any) counts again."""
    row = await fleet.change_in_scope(session, principal, change_id)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.oil_change_delete", target=str(row.id),
        details={"resource_id": str(row.resource_id), "done_on": str(row.done_on), "odometer_km": row.odometer_km},
        gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.delete(row)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- fuel vouchers


class VoucherOut(BaseModel):
    id: uuid.UUID
    number: str
    gouvernorat_code: int
    resource_id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_name: str
    litres: int
    fuel_type: str
    issued_on: date
    issued_by_name: str | None
    state: str
    used_on: date | None
    litres_given: float | None
    odometer_km: int | None
    cost: float | None
    station: str | None
    used_by_name: str | None
    cancel_reason: str | None


VoucherState = Literal["issued", "late", "used", "cancelled"]


@router.get("/vouchers", response_model=list[VoucherOut])
async def vouchers(
    principal: Reader,
    session: Session,
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
    state: VoucherState | None = None,
) -> list[dict[str, Any]]:
    s, e = _period(start, end)
    return await fleet.voucher_list(session, principal, s, e, gouvernorat, state)


_VSTATE = {"issued": "صادرة", "late": "متأخرة", "used": "مستعملة", "cancelled": "ملغاة"}


@router.get("/vouchers/export", response_class=Response, responses=_FILES)
async def vouchers_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
    state: VoucherState | None = None,
) -> Response:
    s, e = _period(start, end)
    rows = await fleet.voucher_list(session, principal, s, e, gouvernorat, state)
    names = await fleet.fuel_names(session)
    head = ["رقم الجذاذة", "الوسيلة", "الوحدة", "الوقود", "مرخّص (ل)", "مزوَّد (ل)", "تاريخ الإصدار", "أصدرها",
            "تاريخ التزويد", "العدّاد", "الكلفة (د)", "الحالة"]  # fmt: skip
    body = [
        [r["number"], _vehicle(r), r["unit_name"], names.get(r["fuel_type"], r["fuel_type"]), r["litres"],
         r["litres_given"], r["issued_on"], r["issued_by_name"], r["used_on"], r["odometer_km"], r["cost"],
         _VSTATE[r["state"]]]
        for r in rows
    ]  # fmt: skip
    book = table_export.single("جذاذات الوقود", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e}")
    return table_export.respond(book, format, f"fuel-vouchers-{s}-{e}")


class VoucherIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: uuid.UUID
    litres: int = Field(ge=1, le=2000)
    issued_on: date | None = None


@router.post("/vouchers", response_model=VoucherOut, status_code=status.HTTP_201_CREATED)
async def voucher_issue(principal: VoucherWriter, session: Session, body: VoucherIn) -> dict[str, Any]:
    """A voucher for one vehicle of the directorate: its number is given here and never twice."""
    row = await fleet.issue(
        session, principal, body.resource_id, body.litres, body.issued_on or fleet.today(),
        audit.actor_of(principal), audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.voucher_issue", target=str(row.id),
        details={"number": row.number, "resource_id": str(row.resource_id), "litres": row.litres},
        gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await fleet.voucher_view(session, principal, row.id)


class RefuelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: uuid.UUID
    litres_given: Decimal = Field(gt=0, le=2000)
    used_on: date | None = None
    odometer_km: int | None = Field(default=None, ge=0, le=5_000_000)
    station: str | None = Field(default=None, max_length=120)


@router.post("/vouchers/{voucher_id}/refuel", response_model=VoucherOut)
async def voucher_refuel(
    principal: VoucherWriter, session: Session, voucher_id: uuid.UUID, body: RefuelIn
) -> dict[str, Any]:
    """The refuel the voucher authorises (its vehicle, at most its litres, once); the voucher closes with it."""
    row = await fleet.refuel(
        session, principal, voucher_id, body.resource_id, body.litres_given, body.used_on or fleet.today(),
        body.odometer_km, body.station, audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.refuel", target=str(row.id),
        details={"number": row.number, "litres_given": float(row.litres_given or 0)},
        gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await fleet.voucher_view(session, principal, row.id)


class CancelIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    reason: str = Field(min_length=3, max_length=300)


@router.post("/vouchers/{voucher_id}/cancel", response_model=VoucherOut)
async def voucher_cancel(
    principal: VoucherWriter, session: Session, voucher_id: uuid.UUID, body: CancelIn
) -> dict[str, Any]:
    """A voucher not used is cancelled with its reason (kept, closed: it is never deleted)."""
    row = await fleet.cancel(session, principal, voucher_id, body.reason)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.voucher_cancel", target=str(row.id),
        reason=row.cancel_reason, details={"number": row.number}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await fleet.voucher_view(session, principal, row.id)


@router.get(
    "/vouchers/{voucher_id}/pdf", response_class=Response, responses={200: {"content": {"application/pdf": {}}}}
)
async def voucher_pdf(principal: Reader, session: Session, voucher_id: uuid.UUID) -> Response:
    """The voucher printed (a document, PDF only): the number, the vehicle and the litres it authorises."""
    v = await fleet.voucher_view(session, principal, voucher_id)
    lines = [
        ["رقم الجذاذة", v["number"]],
        ["الوسيلة", _vehicle(v)],
        ["الوحدة", v["unit_name"]],
        ["الكمية المرخّصة (لتر)", v["litres"]],
        ["تاريخ الإصدار", v["issued_on"]],
        ["أصدرها", v["issued_by_name"] or ""],
        ["الحالة", _VSTATE[v["state"]]],
    ]
    if v["used_on"] is not None:
        lines += [["تاريخ التزويد", v["used_on"]], ["الكمية المزوَّدة (لتر)", v["litres_given"]],
                  ["العدّاد (كم)", v["odometer_km"]]]  # fmt: skip
    book = table_export.single(
        f"جذاذة وقود {v['number']}", ["البيان", "القيمة"], lines, f"الولاية {v['gouvernorat_code']}"
    )
    pdf = table_export.to_pdf(
        book, footer=[f"ء-حماية · جذاذة وقود {v['number']}", "صالحة لتعبئة واحدة للوسيلة المذكورة"]
    )
    return table_export.response(pdf, "pdf", f"voucher-{v['number']}")


# ---------------------------------------------------------------- fuel consumption


class FuelRow(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_name: str
    gouvernorat_code: int
    tracked: bool
    corrected: bool
    vouchers: int
    litres: float
    km: int | None
    l100: float | None
    norm: float | None
    deviation_pct: int | None
    cost: float
    fuel_type: str


class FuelTotal(BaseModel):
    fuel_type: str
    price: float
    litres: float
    cost: float


class Anomaly(BaseModel):
    level: str
    kind: str
    resource_id: uuid.UUID
    label: str
    code: str | None
    number: str | None = None
    on: date | None = None
    litres: float | None = None
    tank_l: int | None = None
    l100: float | None = None
    norm: float | None = None
    deviation_pct: int | None = None
    read_on: date | None = None
    days: int | None = None


class FuelOut(BaseModel):
    rows: list[FuelRow]
    anomalies: list[Anomaly]
    litres: float
    cost: float
    price: float
    # By kind of fuel (0144); ``price`` above is gasoil's.
    fuels: list[FuelTotal]


@router.get("/fuel", response_model=FuelOut)
async def fuel_board(
    principal: Reader, session: Session, start: date | None = None, end: date | None = None, gouvernorat: Gov = None
) -> dict[str, Any]:
    s, e = _period(start, end)
    return await fleet.fuel(session, principal, s, e, gouvernorat)


@router.get("/fuel/export", response_class=Response, responses=_FILES)
async def fuel_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _period(start, end)
    out = await fleet.fuel(session, principal, s, e, gouvernorat)
    names = await fleet.fuel_names(session)
    head = ["الوسيلة", "الوحدة", "الوقود", "جذاذات", "لترات", "كم في الفترة", "ل/100 كم", "المعيار", "الفارق (%)",
            "الكلفة (د)"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], names.get(r["fuel_type"], r["fuel_type"]), r["vouchers"], r["litres"], r["km"],
         r["l100"], r["norm"], r["deviation_pct"], r["cost"]]
        for r in out["rows"]
    ]  # fmt: skip
    book = table_export.single("الوقود", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e}")
    return table_export.respond(book, format, f"fuel-{s}-{e}")


# ---------------------------------------------------------------- costs


class SparePart(BaseModel):
    name: str
    ref: str | None = None
    unit: str | None = None
    qty: float


class CostRow(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    unit_name: str
    gouvernorat_code: int
    fuel: float
    oil: float
    maintenance: float
    parts: float
    total: float
    km: int | None
    per_km: float | None
    previous: float
    change_pct: int | None
    # What the vehicle did in the period (Yamen 2026-11-30): interventions, missions, consumables, repairs and parts.
    interventions: int = 0
    missions: int = 0
    consumables: dict[str, float] = {}
    repairs: int = 0
    spare_parts: list[SparePart] = []


class CostTotals(BaseModel):
    fuel: float
    oil: float
    maintenance: float
    parts: float
    total: float
    previous: float
    km: int
    per_km: float | None
    interventions: int = 0
    missions: int = 0
    repairs: int = 0


class CostsOut(BaseModel):
    start: date
    end: date
    cmp_start: date
    cmp_end: date
    rows: list[CostRow]
    totals: CostTotals


def spare_parts_text(parts: list[dict[str, Any]]) -> str:
    """«مضخة ماء (P-220) × 1، خرطوم × 2.5 م» for the cell of a table."""

    def one(p: dict[str, Any]) -> str:
        ref = f" ({p['ref']})" if p.get("ref") else ""
        unit = f" {p['unit']}" if p.get("unit") else ""
        return f"{p['name']}{ref} × {p['qty']:g}{unit}"

    return "، ".join(one(p) for p in parts)


@router.get("/costs", response_model=CostsOut)
async def cost_board(
    principal: Reader,
    session: Session,
    start: date | None = None,
    end: date | None = None,
    cmp_start: date | None = None,
    cmp_end: date | None = None,
    gouvernorat: Gov = None,
) -> dict[str, Any]:
    s, e = _period(start, end)
    return await fleet.costs(session, principal, s, e, cmp_start, cmp_end, gouvernorat)


@router.get("/costs/export", response_class=Response, responses=_FILES)
async def cost_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    cmp_start: date | None = None,
    cmp_end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _period(start, end)
    out = await fleet.costs(session, principal, s, e, cmp_start, cmp_end, gouvernorat)
    from app.modules.inventory.kit_accounting import RECORD_AR

    head = ["الوسيلة", "الوحدة", "التدخلات", "المهمات", "كم", *RECORD_AR.values(), "الإصلاحات", "قطع الغيار",
            "الوقود (د)", "الزيوت (د)", "الصيانة (د)", "تغيير القطع (د)", "المجموع (د)", "د/كم",
            f"الفترة السابقة {out['cmp_start']} ← {out['cmp_end']} (د)", "الفارق (%)"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], r["interventions"], r["missions"], r["km"],
         *(r["consumables"].get(k, 0) for k in RECORD_AR), r["repairs"], spare_parts_text(r["spare_parts"]),
         r["fuel"], r["oil"], r["maintenance"], r["parts"], r["total"], r["per_km"], r["previous"], r["change_pct"]]
        for r in out["rows"]
    ]  # fmt: skip
    book = table_export.single("تكاليف الوسائل", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e}")
    return table_export.respond(book, format, f"vehicle-costs-{s}-{e}")


# ---------------------------------------------------------------- settings (maintenance department, national)


class KindRuleIO(BaseModel):
    model_config = ConfigDict(extra="forbid", from_attributes=True)
    kind: str = Field(pattern=r"^[a-z_]{2,30}$")
    oil_km: int | None = Field(default=None, ge=1000, le=100_000)
    fuel_l100: float | None = Field(default=None, gt=0, lt=200)
    fuel_lh: float | None = Field(default=None, gt=0, lt=200)
    tank_l: int | None = Field(default=None, ge=10, le=2000)
    # Its fuel (a key of ``fuel_types``); none: gasoil.
    fuel_type: str | None = Field(default=None, pattern=r"^[a-z][a-z0-9_]{1,29}$")


class FuelName(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ar: str = Field(min_length=2, max_length=60)
    fr: str | None = Field(default=None, max_length=60)
    en: str | None = Field(default=None, max_length=60)


class FuelTypeIO(BaseModel):
    """A kind of fuel and the price of its litre (Yamen 2026-11-30: gasoil, gasoil 50, petrol and others)."""

    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,29}$")
    name: FuelName
    price: float = Field(gt=0, lt=100)
    sort: int = Field(default=100, ge=0, le=1000)
    active: bool = True
    builtin: bool = False


class SettingsOut(BaseModel):
    oil_default_km: int
    oil_first_km: int
    oil_step_km: int
    oil_car_l: float
    oil_truck_l: float
    fuel_price: float
    voucher_late_days: int
    reading_days: int
    central_over_days: int
    gap_pct: int
    coverage_pct: int
    updated_by_name: str | None
    rules: list[KindRuleIO]
    # The kinds of fuel and their prices (0144); ``fuel_price`` above is gasoil's.
    fuel_types: list[FuelTypeIO]


class SettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    oil_default_km: int | None = Field(default=None, ge=1000, le=100_000)
    oil_first_km: int | None = Field(default=None, ge=50, le=5000)
    oil_step_km: int | None = Field(default=None, ge=10, le=1000)
    oil_car_l: float | None = Field(default=None, gt=0, le=100)
    oil_truck_l: float | None = Field(default=None, gt=0, le=100)
    fuel_price: float | None = Field(default=None, gt=0, lt=100)
    voucher_late_days: int | None = Field(default=None, ge=1, le=90)
    reading_days: int | None = Field(default=None, ge=1, le=365)
    central_over_days: int | None = Field(default=None, ge=1, le=90)
    gap_pct: int | None = Field(default=None, ge=1, le=100)
    coverage_pct: int | None = Field(default=None, ge=10, le=100)
    rules: list[KindRuleIO] | None = Field(default=None, max_length=20)
    # Added or changed kinds of fuel, by key (a fuel is retired, never removed: its vouchers keep it).
    fuel_types: list[FuelTypeIO] | None = Field(default=None, max_length=20)


async def _settings_out(session: AsyncSession) -> SettingsOut:
    s = await fleet.settings(session)
    rs = await fleet.rules(session)
    fts = await fleet.fuel_types(session)
    gasoil = next((f.price for f in fts if f.key == fleet.DEFAULT_FUEL), None)
    return SettingsOut(
        oil_default_km=s.oil_default_km,
        oil_first_km=s.oil_first_km,
        oil_step_km=s.oil_step_km,
        oil_car_l=float(s.oil_car_l),
        oil_truck_l=float(s.oil_truck_l),
        fuel_price=float(gasoil) if gasoil is not None else 0.0,
        voucher_late_days=s.voucher_late_days,
        reading_days=s.reading_days,
        central_over_days=s.central_over_days,
        gap_pct=s.gap_pct,
        coverage_pct=s.coverage_pct,
        updated_by_name=s.updated_by_name,
        rules=[
            KindRuleIO(
                kind=r.kind,
                oil_km=r.oil_km,
                fuel_l100=float(r.fuel_l100) if r.fuel_l100 is not None else None,
                fuel_lh=float(r.fuel_lh) if r.fuel_lh is not None else None,
                tank_l=r.tank_l,
                fuel_type=r.fuel_type,
            )
            for r in sorted(rs.values(), key=lambda r: r.kind)
        ],
        fuel_types=[
            FuelTypeIO(
                key=f.key,
                name=FuelName(**f.name),
                price=float(f.price),
                sort=f.sort,
                active=f.active,
                builtin=f.builtin,
            )
            for f in fts
        ],
    )


@router.get("/settings", response_model=SettingsOut)
async def get_settings(principal: Reader, session: Session) -> SettingsOut:
    return await _settings_out(session)


@router.put("/settings", response_model=SettingsOut)
async def put_settings(principal: SettingsWriter, session: Session, body: SettingsIn) -> SettingsOut:
    """The oil plans, the fuel norms and price, and the delays: national, set by the maintenance department."""
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")

    s = await fleet.settings(session)
    values = body.model_dump(exclude_unset=True, exclude={"rules", "fuel_types"})
    gasoil_price = values.pop("fuel_price", None)
    for key, value in values.items():
        if value is not None:
            setattr(s, key, Decimal(str(value)) if isinstance(value, float) else value)
    fts = {f.key: f for f in await fleet.fuel_types(session)}
    now, who = datetime.now(UTC), audit.name_of(principal)
    if gasoil_price is not None and fleet.DEFAULT_FUEL in fts:
        g = fts[fleet.DEFAULT_FUEL]
        g.price, g.updated_by_name, g.updated_at = Decimal(str(gasoil_price)), who, now
    for f in body.fuel_types or []:
        ft = fts.get(f.key)
        if ft is None:
            ft = FuelType(key=f.key, builtin=False)
            session.add(ft)
            fts[f.key] = ft
        if ft.builtin and not f.active:
            raise HTTPException(status.HTTP_409_CONFLICT, "builtin_fuel")
        ft.name = f.name.model_dump(exclude_none=True)
        ft.price, ft.sort, ft.active = Decimal(str(f.price)), f.sort, f.active
        ft.updated_by_name, ft.updated_at = who, now
    if body.fuel_types:
        await session.flush()
    if body.rules is not None:
        kinds = set(get_args(ResourceKind))
        rs = await fleet.rules(session)
        for r in body.rules:
            if r.kind not in kinds:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_kind")
            row = rs.get(r.kind)
            if row is None:
                row = KindRule(kind=r.kind)
                session.add(row)
            row.oil_km, row.tank_l = r.oil_km, r.tank_l
            row.fuel_l100 = Decimal(str(r.fuel_l100)) if r.fuel_l100 is not None else None
            row.fuel_lh = Decimal(str(r.fuel_lh)) if r.fuel_lh is not None else None
            if r.fuel_type is not None and r.fuel_type not in fts:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_fuel")
            row.fuel_type = r.fuel_type
            row.updated_at = datetime.now(UTC)
    s.updated_by_name, s.updated_at = audit.name_of(principal), datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.fleet_settings",
        details={
            "changed": sorted(values)
            + (["fuel_price"] if gasoil_price is not None else [])
            + (["fuel_types"] if body.fuel_types else [])
            + (["rules"] if body.rules is not None else [])
        },
    )  # fmt: skip
    await session.commit()
    return await _settings_out(session)
