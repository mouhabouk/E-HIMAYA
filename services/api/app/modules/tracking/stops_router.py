"""Stops outside the stations (``/api/v1/staff/tracking/stops``, ``/stop-sites``): the stops of the tracked vehicles and
their review, the summary per vehicle, the excluded sites, the thresholds, and every table as CSV, Excel or PDF (the
export rule). The GPS data is read-only; the field agents never reach these routes."""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.tracking import domain, fleet, stops
from app.modules.tracking.models import StopSite

router = APIRouter(prefix="/api/v1/staff/tracking", tags=["staff", "tracking"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.STOP_READ_ROLES))]
Reviewer = Annotated[Principal, Depends(require_roles(*domain.STOP_REVIEW_ROLES))]
SiteWriter = Annotated[Principal, Depends(require_roles(*domain.STOP_SITE_ROLES))]
SettingsWriter = Annotated[Principal, Depends(require_roles(*domain.STOP_SETTINGS_ROLES))]
Fmt = Annotated[table_export.Format, Query()]
Gov = Annotated[int | None, Query(ge=1, le=99)]
MinMinutes = Annotated[int | None, Query(ge=0, le=1440)]
_FILES: dict[int | str, dict[str, Any]] = {
    200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}
}

StopClass = Literal["probable", "long"]
StopState = Literal["open", "recorded", "intervention", "not_intervention"]
Reason = Literal["refuel", "workshop", "meal", "admin", "training", "traffic", "other"]
SiteKind = Literal["workshop", "lodging", "advanced_post", "fuel_station", "admin", "other"]

CLASS_AR = {"probable": "تدخل محتمل", "long": "توقف طويل للتحقق"}
STATE_AR = {
    "open": "للتحقق",
    "recorded": "تدخل مسجّل",
    "intervention": "تدخل سُجّل بعد التحقق",
    "not_intervention": "ليس تدخلًا",
}
REASON_AR = {
    "refuel": "تزوّد بالوقود",
    "workshop": "ورشة أو صيانة",
    "meal": "استراحة أو وجبة",
    "admin": "مهمة إدارية",
    "training": "تمرين أو تكوين",
    "traffic": "حركة المرور",
    "other": "سبب آخر",
}
KIND_AR = {
    "workshop": "ورشة",
    "lodging": "مبيت",
    "advanced_post": "مركز متقدم",
    "fuel_station": "محطة وقود",
    "admin": "مقر إداري",
    "other": "موقع آخر",
}


def _month(start: date | None, end: date | None) -> tuple[date, date]:
    """The period of the tab: the current month by default."""
    end = end or fleet.today()
    start = start or end.replace(day=1)
    fleet.check_period(start, end)
    return start, end


def _scope(principal: Principal, gouvernorat: int | None) -> str:
    if not principal.is_national:
        return f"الولاية {principal.gouvernorat_code}"
    return "وطني" if gouvernorat is None else f"الولاية {gouvernorat}"


def _vehicle(r: dict[str, Any]) -> str:
    return " · ".join(x for x in (r.get("code"), r.get("label")) if x)


def _local(at: datetime | None) -> str:
    return at.astimezone(fleet.TUNIS).strftime("%d/%m/%Y %H:%M") if at else ""


# ---------------------------------------------------------------- the stops


class StopOut(BaseModel):
    id: uuid.UUID
    resource_id: uuid.UUID
    code: str | None
    label: str
    kind: str
    unit_name: str
    gouvernorat_code: int
    started_at: datetime
    ended_at: datetime
    minutes: int
    lat: float
    lon: float
    site_m: int | None
    klass: StopClass
    state: StopState
    incident_id: uuid.UUID | None
    nearby_incident_id: uuid.UUID | None
    incident_category: str | None
    incident_opened_at: datetime | None
    reason: str | None
    note: str | None
    reviewed_by_name: str | None
    reviewed_at: datetime | None


@router.get("/stops", response_model=list[StopOut])
async def stop_list(
    principal: Reader,
    session: Session,
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
    state: StopState | None = None,
    resource_id: uuid.UUID | None = None,
    klass: StopClass | None = None,
    min_minutes: MinMinutes = None,
) -> list[dict[str, Any]]:
    s, e = _month(start, end)
    return await stops.stops(
        session, principal, s, e, gouvernorat,
        state=state, resource_id=resource_id, klass=klass, min_minutes=min_minutes,
    )  # fmt: skip


@router.get("/stops/export", response_class=Response, responses=_FILES)
async def stop_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
    state: StopState | None = None,
    klass: StopClass | None = None,
    min_minutes: MinMinutes = None,
) -> Response:
    s, e = _month(start, end)
    rows = await stops.stops(session, principal, s, e, gouvernorat, state=state, klass=klass, min_minutes=min_minutes)
    head = ["الوسيلة", "الوحدة", "البداية", "النهاية", "المدة (دق)", "الصنف", "الحالة", "البعد عن أقرب موقع (م)",
            "خط العرض", "خط الطول", "التدخل", "السبب", "ملاحظة", "تحقق منه"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], _local(r["started_at"]), _local(r["ended_at"]), r["minutes"],
         CLASS_AR[r["klass"]], STATE_AR[r["state"]], r["site_m"], r["lat"], r["lon"],
         r["incident_category"] or "", REASON_AR.get(r["reason"] or "", ""), r["note"] or "",
         r["reviewed_by_name"] or ""]
        for r in rows
    ]  # fmt: skip
    book = table_export.single(
        "التوقفات خارج الثكنات", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e} · للتحقق فقط"
    )
    return table_export.respond(book, format, f"stops-{s}-{e}")


class SummaryRow(BaseModel):
    id: uuid.UUID
    code: str | None
    label: str
    kind: str
    unit_name: str
    gouvernorat_code: int
    stops: int
    hours: float
    open: int
    recorded: int
    reviewed: int
    interventions: int
    ratio: float | None
    tone: Literal["green", "amber", "red"]


class SummaryOut(BaseModel):
    rows: list[SummaryRow]
    tracked: int
    vehicles: int
    stops: int
    hours: float
    open: int
    interventions: int
    ratio: float | None
    median_minutes: int | None
    sites: int


@router.get("/stops/summary", response_model=SummaryOut)
async def stop_summary(
    principal: Reader, session: Session, start: date | None = None, end: date | None = None, gouvernorat: Gov = None
) -> dict[str, Any]:
    s, e = _month(start, end)
    return await stops.summary(session, principal, s, e, gouvernorat)


@router.get("/stops/summary/export", response_class=Response, responses=_FILES)
async def stop_summary_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _month(start, end)
    out = await stops.summary(session, principal, s, e, gouvernorat)
    tone = {"green": "متطابق", "amber": "للتحقق", "red": "للتحقق (أكثر من المسجّل)"}
    head = ["الوسيلة", "الوحدة", "التوقفات", "ساعات على المكان", "للتحقق", "في مهمة مسجّلة", "تحقق منها",
            "التدخلات المسجّلة", "النسبة", "الحالة"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], r["stops"], r["hours"], r["open"], r["recorded"], r["reviewed"],
         r["interventions"], r["ratio"], tone[r["tone"]]]
        for r in out["rows"]
    ]  # fmt: skip
    body.append(
        [f"{out['tracked']} وسيلة مجهزة من {out['vehicles']}", "", out["stops"], out["hours"], out["open"], "", "",
         out["interventions"], out["ratio"], ""]
    )  # fmt: skip
    book = table_export.single(
        "التوقفات والتدخلات المسجّلة", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e} · للتحقق فقط"
    )
    return table_export.respond(book, format, f"stops-summary-{s}-{e}")


class MonthCell(BaseModel):
    stops: int
    hours: float
    avg_minutes: int | None
    long: int
    long_hours: float
    interventions: int
    gap: int
    ratio: float | None


class MonthRow(MonthCell):
    id: uuid.UUID
    code: str | None
    label: str
    kind: str
    unit_name: str
    month: date


class MonthTotal(MonthCell):
    month: date


class MonthlyOut(BaseModel):
    months: list[date]
    rows: list[MonthRow]
    totals: list[MonthTotal]


MONTH_AR = ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def _year(start: date | None, end: date | None) -> tuple[date, date]:
    """The period of the monthly view: the current year up to today by default."""
    end = end or fleet.today()
    start = start or end.replace(month=1, day=1)
    fleet.check_period(start, end)
    return start, end


def _month_name(m: date) -> str:
    return f"{MONTH_AR[m.month - 1]} {m.year}"


@router.get("/stops/monthly", response_model=MonthlyOut)
async def stop_monthly(
    principal: Reader, session: Session, start: date | None = None, end: date | None = None, gouvernorat: Gov = None
) -> dict[str, Any]:
    """Per vehicle and per month: the probable interventions read from the tracker against those recorded."""
    s, e = _year(start, end)
    return await stops.monthly(session, principal, s, e, gouvernorat)


@router.get("/stops/monthly/export", response_class=Response, responses=_FILES)
async def stop_monthly_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _year(start, end)
    out = await stops.monthly(session, principal, s, e, gouvernorat)
    head = ["الوسيلة", "الوحدة", "الشهر", "تدخلات محتملة", "ساعات على المكان", "متوسط المدة (دق)", "توقفات طويلة",
            "ساعات التوقفات الطويلة", "التدخلات المسجّلة", "الفارق", "النسبة"]  # fmt: skip
    body = [
        [_vehicle(r), r["unit_name"], _month_name(r["month"]), r["stops"], r["hours"], r["avg_minutes"], r["long"],
         r["long_hours"], r["interventions"], r["gap"], r["ratio"]]
        for r in out["rows"]
    ]  # fmt: skip
    body += [
        ["المجموع", "", _month_name(t["month"]), t["stops"], t["hours"], t["avg_minutes"], t["long"], t["long_hours"],
         t["interventions"], t["gap"], t["ratio"]]
        for t in out["totals"]
    ]  # fmt: skip
    book = table_export.single(
        "التوقفات والتدخلات المسجّلة حسب الشهر", head, body,
        f"{_scope(principal, gouvernorat)} · {s} ← {e} · للتحقق فقط",
    )  # fmt: skip
    return table_export.respond(book, format, f"stops-monthly-{s}-{e}")


class HotspotOut(BaseModel):
    lat: float
    lon: float
    stops: int
    vehicles: int
    hours: float
    open: int
    first_at: datetime
    last_at: datetime
    gouvernorat_code: int
    reason: str | None
    radius_m: int


@router.get("/stops/hotspots", response_model=list[HotspotOut])
async def stop_hotspots(
    principal: Reader, session: Session, start: date | None = None, end: date | None = None, gouvernorat: Gov = None
) -> list[dict[str, Any]]:
    """Places where the vehicles keep stopping without an intervention, offered as excluded sites."""
    s, e = _month(start, end)
    return await stops.hotspots(session, principal, s, e, gouvernorat)


@router.get("/stops/hotspots/export", response_class=Response, responses=_FILES)
async def stop_hotspots_export(
    principal: Reader,
    session: Session,
    format: Fmt = "xlsx",
    start: date | None = None,
    end: date | None = None,
    gouvernorat: Gov = None,
) -> Response:
    s, e = _month(start, end)
    rows = await stops.hotspots(session, principal, s, e, gouvernorat)
    head = ["خط العرض", "خط الطول", "الولاية", "التوقفات", "للتحقق", "الوسائل", "الساعات", "السبب الغالب",
            "الشعاع المقترح (م)", "أول توقف", "آخر توقف"]  # fmt: skip
    body = [
        [r["lat"], r["lon"], r["gouvernorat_code"], r["stops"], r["open"], r["vehicles"], r["hours"],
         REASON_AR.get(r["reason"] or "", ""), r["radius_m"], _local(r["first_at"]), _local(r["last_at"])]
        for r in rows
    ]  # fmt: skip
    book = table_export.single(
        "المواقع المكتشفة", head, body, f"{_scope(principal, gouvernorat)} · {s} ← {e} · مقترحة للاستثناء"
    )
    return table_export.respond(book, format, f"stop-hotspots-{s}-{e}")


class CandidateOut(BaseModel):
    id: uuid.UUID
    category: str
    status: str
    opened_at: datetime
    distance_m: int


@router.get("/stops/{stop_id}/candidates", response_model=list[CandidateOut])
async def stop_candidates(principal: Reader, session: Session, stop_id: uuid.UUID) -> list[dict[str, Any]]:
    """The interventions recorded near the stop at that time, to name one at its review."""
    return await stops.candidates(session, principal, stop_id)


class ReviewIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    outcome: Literal["intervention", "not_intervention"]
    incident_id: uuid.UUID | None = None
    reason: Reason | None = None
    note: str | None = Field(default=None, max_length=300)


@router.post("/stops/{stop_id}/review", response_model=StopOut)
async def stop_review(principal: Reviewer, session: Session, stop_id: uuid.UUID, body: ReviewIn) -> dict[str, Any]:
    """The room's verdict on a stop to verify; the stop is closed afterwards (قاعدة الغلق)."""
    row = await stops.review(
        session, principal, stop_id, body.outcome, body.incident_id, body.reason, body.note,
        audit.actor_of(principal), audit.name_of(principal),
    )  # fmt: skip
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stop_review", target=str(row.id),
        details={"outcome": body.outcome, "reason": body.reason, "incident_id": str(body.incident_id or "")},
        gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    gov, started = row.gouvernorat_code, row.started_at
    await session.commit()
    day = fleet.day_of(started)
    found = await stops.stops(session, principal, day, day, gov, resource_id=row.resource_id)
    return next(r for r in found if r["id"] == stop_id)


class ScanIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    start: date
    end: date
    gouvernorat: int | None = Field(default=None, ge=1, le=99)


class ScanOut(BaseModel):
    removed: int
    vehicles: int
    found: int
    kept: int
    errors: int


@router.post("/stops/scan", response_model=ScanOut)
async def stop_scan(principal: SettingsWriter, session: Session, body: ScanIn) -> dict[str, int]:
    """Read a period again from Traccar (new thresholds, a site added); the reviewed stops stay as they are."""
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    out = await stops.rescan(session, principal, body.start, body.end, body.gouvernorat)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stops_scan",
        details={"start": str(body.start), "end": str(body.end), "gouvernorat": body.gouvernorat, **out},
    )  # fmt: skip
    await session.commit()
    return out


# ---------------------------------------------------------------- the thresholds


class StopSettings(BaseModel):
    stop_min_minutes: int
    stop_radius_m: int
    stop_site_m: int
    stop_long_hours: int
    stop_alert_minutes: int
    stops_scanned_on: date | None
    updated_by_name: str | None


class StopSettingsIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    stop_min_minutes: int | None = Field(default=None, ge=1, le=120)
    stop_radius_m: int | None = Field(default=None, ge=20, le=2000)
    stop_site_m: int | None = Field(default=None, ge=50, le=10000)
    stop_long_hours: int | None = Field(default=None, ge=1, le=48)
    stop_alert_minutes: int | None = Field(default=None, ge=1, le=600)


async def _settings_out(session: AsyncSession) -> StopSettings:
    s = await fleet.settings(session)
    return StopSettings(
        stop_min_minutes=s.stop_min_minutes,
        stop_radius_m=s.stop_radius_m,
        stop_site_m=s.stop_site_m,
        stop_long_hours=s.stop_long_hours,
        stop_alert_minutes=s.stop_alert_minutes,
        stops_scanned_on=s.stops_scanned_on,
        updated_by_name=s.updated_by_name,
    )


@router.get("/stops/settings", response_model=StopSettings)
async def stop_settings(principal: Reader, session: Session) -> StopSettings:
    return await _settings_out(session)


@router.put("/stops/settings", response_model=StopSettings)
async def put_stop_settings(principal: SettingsWriter, session: Session, body: StopSettingsIn) -> StopSettings:
    """The thresholds of the stops (national); the days already read keep their stops until read again."""
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    s = await fleet.settings(session)
    values = {k: v for k, v in body.model_dump(exclude_unset=True).items() if v is not None}
    for key, value in values.items():
        setattr(s, key, value)
    s.updated_by_name, s.updated_at = audit.name_of(principal), datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stop_settings", details={"changed": sorted(values)}
    )
    await session.commit()
    return await _settings_out(session)


# ---------------------------------------------------------------- excluded sites


class SiteOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int
    name: str
    kind: SiteKind
    lat: float
    lon: float
    radius_m: int | None
    note: str | None
    state: Literal["active", "archived"]
    created_by_name: str | None
    updated_by_name: str | None
    updated_at: datetime


class SiteIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str = Field(min_length=2, max_length=120)
    kind: SiteKind
    lat: float = Field(ge=30.0, le=38.0)
    lon: float = Field(ge=7.0, le=12.0)
    radius_m: int | None = Field(default=None, ge=20, le=10000)
    note: str | None = Field(default=None, max_length=300)
    gouvernorat_code: int | None = Field(default=None, ge=1, le=99)


class SitePatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    name: str | None = Field(default=None, min_length=2, max_length=120)
    kind: SiteKind | None = None
    lat: float | None = Field(default=None, ge=30.0, le=38.0)
    lon: float | None = Field(default=None, ge=7.0, le=12.0)
    radius_m: int | None = Field(default=None, ge=20, le=10000)
    note: str | None = Field(default=None, max_length=300)


@router.get("/stop-sites", response_model=list[SiteOut])
async def site_list(
    principal: Reader, session: Session, gouvernorat: Gov = None, archived: bool = False
) -> list[dict[str, Any]]:
    return await stops.site_list(session, principal, gouvernorat, archived=archived)


@router.get("/stop-sites/export", response_class=Response, responses=_FILES)
async def site_export(principal: Reader, session: Session, format: Fmt = "xlsx", gouvernorat: Gov = None) -> Response:
    rows = await stops.site_list(session, principal, gouvernorat, archived=True)
    head = ["الموقع", "النوع", "الولاية", "خط العرض", "خط الطول", "الشعاع (م)", "الحالة", "ملاحظة", "أضافه"]
    body = [
        [r["name"], KIND_AR[r["kind"]], r["gouvernorat_code"], r["lat"], r["lon"], r["radius_m"],
         "مؤرشف" if r["state"] == "archived" else "نشط", r["note"] or "", r["created_by_name"] or ""]
        for r in rows
    ]  # fmt: skip
    book = table_export.single("المواقع المستثناة", head, body, _scope(principal, gouvernorat))
    return table_export.respond(book, format, "stop-sites")


def _site_gov(principal: Principal, wanted: int | None) -> int:
    if not principal.is_national:
        return int(principal.gouvernorat_code or 0)
    if wanted is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    return wanted


async def _site_view(session: AsyncSession, principal: Principal, site_id: uuid.UUID) -> dict[str, Any]:
    found = await stops.site_list(session, principal, archived=True)
    return next(r for r in found if r["id"] == site_id)


@router.post("/stop-sites", response_model=SiteOut, status_code=status.HTTP_201_CREATED)
async def site_add(principal: SiteWriter, session: Session, body: SiteIn) -> dict[str, Any]:
    row = StopSite(
        gouvernorat_code=_site_gov(principal, body.gouvernorat_code),
        name=body.name.strip(),
        kind=body.kind,
        location=f"SRID=4326;POINT({body.lon} {body.lat})",
        radius_m=body.radius_m,
        note=(body.note or "").strip() or None,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stop_site_add", target=str(row.id),
        details={"name": row.name, "kind": row.kind}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    site_id = row.id
    await session.commit()
    return await _site_view(session, principal, site_id)


@router.patch("/stop-sites/{site_id}", response_model=SiteOut)
async def site_edit(principal: SiteWriter, session: Session, site_id: uuid.UUID, body: SitePatch) -> dict[str, Any]:
    row = await stops.site_in_scope(session, principal, site_id)
    values = body.model_dump(exclude_unset=True)
    lat, lon = values.pop("lat", None), values.pop("lon", None)
    if (lat is None) != (lon is None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "lat_lon_together")
    if lat is not None:
        row.location = f"SRID=4326;POINT({lon} {lat})"
    for key, value in values.items():
        if value is not None or key in ("radius_m", "note"):
            setattr(row, key, value.strip() if isinstance(value, str) else value)
    row.updated_by_name, row.updated_at = audit.name_of(principal), datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stop_site_edit", target=str(row.id),
        details={"changed": sorted(body.model_dump(exclude_unset=True))}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await _site_view(session, principal, site_id)


@router.post("/stop-sites/{site_id}/archive", response_model=SiteOut)
async def site_archive(principal: SiteWriter, session: Session, site_id: uuid.UUID) -> dict[str, Any]:
    """An excluded site is archived, never deleted: the stops found while it stood keep their meaning."""
    row = await stops.site_in_scope(session, principal, site_id)
    row.state, row.updated_by_name, row.updated_at = "archived", audit.name_of(principal), datetime.now(UTC)
    await audit.record(
        session, actor=audit.actor_of(principal), action="tracking.stop_site_archive", target=str(row.id),
        details={"name": row.name}, gouvernorats=[row.gouvernorat_code],
    )  # fmt: skip
    await session.commit()
    return await _site_view(session, principal, site_id)


# ---------------------------------------------------------------- the map layer


class LayerOut(BaseModel):
    stops: list[StopOut]
    sites: list[SiteOut]


@router.get("/stops/layer", response_model=LayerOut)
async def stop_layer(principal: Reader, session: Session, days: int = Query(default=7, ge=1, le=31)) -> dict[str, Any]:
    """The optional layer «التوقفات خارج الثكنات» of the interactive map: the stops of the last days still to verify or
    long, and the excluded sites; its source stays the tab."""
    end = fleet.today()
    start = end - timedelta(days=days - 1)
    rows = await stops.stops(session, principal, start, end, limit=1000)
    return {
        "stops": [r for r in rows if r["state"] == "open"],
        "sites": await stops.site_list(session, principal),
    }
