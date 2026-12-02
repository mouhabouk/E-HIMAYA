"""Dashboard endpoints of the extra forecasting sources (OS23, docs/phase-os23/design-os23.md).

The river points with their latest GloFAS outlook (a layer of the interactive map and the tab «تصريف الأودية»), the
30-day forecast of one point (its window), the SPI of the grid (a layer of the map), the list of river points (the
administrator adds or pauses one) and the Copernicus EWDS token (kept encrypted, tested, never returned). Hidden by
the system administrator (feature ``forecast_sources``), every route answers 403.
"""

from datetime import UTC, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import Integer, cast, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.forecast import glofas, sources
from app.modules.forecast import sources_service as svc
from app.modules.reports.staff_router import READ_ROLES
from app.modules.weather.models import GridPoint, RiverForecast, RiverPoint, SourceKey, Spi

router = APIRouter(prefix="/api/v1/staff/forecast-sources", tags=["staff", "weather"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[
    Principal,
    Depends(
        require_roles(
            *READ_ROLES,
            Role.OPS_MANAGER,
            Role.LOCAL_COMMITTEE,
            Role.CENTRAL_COMMITTEE,
            Role.GOVERNOR,
            Role.MINISTER,
            Role.SYSADMIN,
        )
    ),
]
Admin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
Names = dict[str, str]


class Outlook(BaseModel):
    level: Literal["minimal", "low", "moderate", "high"]
    day: str | None
    probability: float
    return_period: int | None
    issued_on: str
    fetched_at: datetime
    source: str
    simulated: bool


class RiverOut(BaseModel):
    id: int
    key: str
    name: Names
    river: Names
    lat: float
    lon: float
    gouvernorat_code: int | None
    enabled: bool
    thresholds: dict[str, float] | None
    thresholds_source: str | None
    thresholds_years: int | None
    outlook: Outlook | None
    # The median of each of the next 10 days (the sparkline of the list).
    medians: list[float] = []
    # Archived (قاعدة الأزرار): out of the default list and the map, kept with its history, read-only.
    archived_at: datetime | None = None
    archived_by_name: str | None = None


class RiversOut(BaseModel):
    items: list[RiverOut]
    attribution: str
    simulated: bool
    probability: float
    horizon_days: int


class RiverDetail(RiverOut):
    days: list[dict[str, Any]]
    members: int | None


class SpiCell(BaseModel):
    point_id: int
    lat: float
    lon: float
    value: float
    spi_class: str
    rain_mm: float
    normal_mm: float | None


class SpiOut(BaseModel):
    scale: int
    year: int | None
    month: int | None
    step_deg: float
    first_year: int | None
    last_year: int | None
    cells: list[SpiCell]
    simulated: bool
    points_total: int


class RiverIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    key: str = Field(pattern=r"^[a-z0-9_]{2,60}$")
    name: Names
    river: Names
    lat: float = Field(ge=30, le=38)
    lon: float = Field(ge=7, le=12)


class RiverPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")
    enabled: bool


class KeyOut(BaseModel):
    has_key: bool
    key_hint: str | None
    last_test_ok: bool | None
    last_test_at: datetime | None
    last_test_detail: str | None


class KeyIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    # Empty: forget the key.
    api_key: str = Field(max_length=400)


async def _visible(principal: Principal, feature: str = svc.FEATURE) -> None:
    if await features.as_for(principal, feature) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)


def _river(p: RiverPoint, f: RiverForecast | None) -> dict[str, Any]:
    th = p.thresholds()
    return {
        "id": p.id,
        "key": p.key,
        "name": p.name,
        "river": p.river,
        "lat": p.lat,
        "lon": p.lon,
        "gouvernorat_code": p.gouvernorat_code,
        "enabled": p.enabled,
        "thresholds": {str(k): v for k, v in th.items()} if th else None,
        "thresholds_source": p.thresholds_source,
        "thresholds_years": p.thresholds_years,
        "outlook": None
        if f is None
        else Outlook(
            level=f.level,
            day=f.days[f.level_day]["day"] if f.level_day is not None else None,
            probability=f.probability,
            return_period=f.return_period,
            issued_on=f.issued_on.isoformat(),
            fetched_at=f.fetched_at,
            source=f.source,
            simulated=f.simulated,
        ),
        "medians": [d["median"] for d in f.days[:10]] if f else [],
        "archived_at": p.archived_at,
        "archived_by_name": p.archived_by_name,
    }


@router.get("/rivers", response_model=RiversOut)
async def rivers(principal: Reader, session: Session, archived: bool = False) -> RiversOut:
    """The river points followed, or (``archived``) the archived ones."""
    await _visible(principal)
    cfg = await svc.load_settings(session)
    points = list(
        await session.scalars(
            select(RiverPoint).where(RiverPoint.state == ("archived" if archived else "active")).order_by(RiverPoint.id)
        )
    )
    latest = await svc.latest_forecasts(session, datetime.now(UTC).date())
    items = [RiverOut(**_river(p, latest.get(p.id))) for p in points]
    return RiversOut(
        items=items,
        attribution=glofas.ATTRIBUTION,
        simulated=any(i.outlook.simulated for i in items if i.outlook),
        probability=cfg.probability,
        horizon_days=cfg.horizon_days,
    )


@router.get("/rivers/{point_id}", response_model=RiverDetail)
async def river(point_id: int, principal: Reader, session: Session) -> RiverDetail:
    await _visible(principal)
    p = await session.get(RiverPoint, point_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "river_point_not_found")
    latest = await svc.latest_forecasts(session, datetime.now(UTC).date())
    f = latest.get(p.id)
    return RiverDetail(**_river(p, f), days=f.days if f else [], members=f.members if f else None)


@router.post("/rivers", response_model=RiverOut, status_code=status.HTTP_201_CREATED)
async def add_river(body: RiverIn, principal: Admin, session: Session) -> RiverOut:
    await _visible(principal, "forecast_sources.add")
    if await session.scalar(select(RiverPoint.id).where(RiverPoint.key == body.key)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "river_point_exists")
    point = func.ST_SetSRID(func.ST_MakePoint(body.lon, body.lat), 4326)
    p = RiverPoint(
        key=body.key,
        name=body.name,
        river=body.river,
        lat=body.lat,
        lon=body.lon,
        location=func.cast(point, RiverPoint.location.type),
        updated_by=audit.actor_of(principal),
    )
    session.add(p)
    await session.flush()
    await _locate(session, p)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="forecast_sources.river_add",
        target=f"river_point:{p.id}",
        details={"key": body.key, "lat": body.lat, "lon": body.lon},
    )
    await session.commit()
    await session.refresh(p)
    return RiverOut(**_river(p, None))


async def _locate(session: AsyncSession, p: RiverPoint) -> None:
    await session.execute(
        text(
            "UPDATE weather.river_point r SET gouvernorat_code = g.code FROM geo.gouvernorat g "
            "WHERE r.id = :id AND g.boundary IS NOT NULL "
            "AND ST_Contains(g.boundary, ST_SetSRID(ST_MakePoint(r.lon, r.lat), 4326))"
        ),
        {"id": p.id},
    )


@router.patch("/rivers/{point_id}", response_model=RiverOut)
async def edit_river(point_id: int, body: RiverPatch, principal: Admin, session: Session) -> RiverOut:
    await _visible(principal, "forecast_sources.edit")
    p = await session.get(RiverPoint, point_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "river_point_not_found")
    p.enabled = body.enabled
    p.updated_by = audit.actor_of(principal)
    p.updated_at = datetime.now(UTC)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="forecast_sources.river_edit",
        target=f"river_point:{p.id}",
        details={"enabled": body.enabled},
    )
    await session.commit()
    latest = await svc.latest_forecasts(session, datetime.now(UTC).date())
    return RiverOut(**_river(p, latest.get(p.id)))


@router.post("/rivers/{point_id}/archive", response_model=RiverOut)
async def archive_river(point_id: int, principal: Admin, session: Session) -> RiverOut:
    """Stop following a river point for good: no more forecasts fetched, the old ones kept, the row closed."""
    await _visible(principal, "forecast_sources.delete")
    p = await session.get(RiverPoint, point_id)
    if p is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "river_point_not_found")
    now = datetime.now(UTC)
    p.enabled, p.state, p.updated_by, p.updated_at = False, "archived", audit.actor_of(principal), now
    p.archived_at, p.archived_by_name = now, audit.name_of(principal) or audit.actor_of(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="forecast_sources.river_archive",
        target=f"river_point:{p.id}",
        details={"key": p.key},
    )
    await session.commit()
    latest = await svc.latest_forecasts(session, now.date())
    return RiverOut(**_river(p, latest.get(p.id)))


@router.get("/spi", response_model=SpiOut)
async def spi_grid(principal: Reader, session: Session, scale: Annotated[int, Query()] = 3) -> SpiOut:
    await _visible(principal)
    if scale not in sources.SPI_SCALES:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_ENTITY, "spi_scale")
    newest = await session.scalar(select(func.max(cast(Spi.year, Integer) * 100 + Spi.month)).where(Spi.scale == scale))
    total = await svc.grid_points(session)
    step = await svc.grid_step(session)
    if newest is None:
        return SpiOut(
            scale=scale, year=None, month=None, step_deg=step, first_year=None, last_year=None, cells=[],
            simulated=False, points_total=total,
        )  # fmt: skip
    year, month = divmod(int(newest), 100)
    rows = (
        await session.execute(
            select(Spi, GridPoint.lat, GridPoint.lon)
            .join(GridPoint, GridPoint.id == Spi.point_id)
            .where(Spi.scale == scale, Spi.year == year, Spi.month == month)
        )
    ).all()
    cells = [
        SpiCell(
            point_id=s.point_id,
            lat=lat,
            lon=lon,
            value=s.value,
            spi_class=sources.spi_class(s.value),
            rain_mm=s.rain_mm,
            normal_mm=s.normal_mm,
        )
        for s, lat, lon in rows
    ]
    first = rows[0][0] if rows else None
    return SpiOut(
        scale=scale,
        year=year,
        month=month,
        step_deg=step,
        first_year=first.first_year if first else None,
        last_year=first.last_year if first else None,
        cells=cells,
        simulated=any(s.simulated for s, _, _ in rows),
        points_total=total,
    )


def _key_out(row: SourceKey | None) -> KeyOut:
    return KeyOut(
        has_key=bool(row and row.api_key),
        key_hint=svc.key_hint(row.api_key if row else None),
        last_test_ok=row.last_test_ok if row else None,
        last_test_at=row.last_test_at if row else None,
        last_test_detail=row.last_test_detail if row else None,
    )


KeyName = Literal["ewds", "open_meteo"]


@router.get("/key/{source}", response_model=KeyOut)
async def get_key(source: KeyName, principal: Admin, session: Session) -> KeyOut:
    await _visible(principal, "forecast_sources.key")
    return _key_out(await svc.key_row(session, svc.KEYS[source]))


@router.put("/key/{source}", response_model=KeyOut)
async def put_key(source: KeyName, body: KeyIn, principal: Admin, session: Session) -> KeyOut:
    await _visible(principal, "forecast_sources.key")
    name = svc.KEYS[source]
    row = await svc.key_row(session, name)
    if row is None:
        row = SourceKey(key=name)
        session.add(row)
    value = body.api_key.strip() or None
    changed = value != row.api_key
    row.api_key = value
    if changed:
        row.last_test_ok, row.last_test_at, row.last_test_detail = None, None, None
    row.updated_by = audit.actor_of(principal)
    row.updated_at = datetime.now(UTC)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="forecast_sources.key",
        target=f"source_key:{name}",
        # Never the key itself: whether one is kept, and whether it changed.
        details={"has_key": value is not None, "changed": changed},
    )
    await session.commit()
    return _key_out(row)


@router.post("/key/{source}/test", response_model=KeyOut)
async def test_key(source: KeyName, principal: Admin, session: Session) -> KeyOut:
    await _visible(principal, "forecast_sources.key")
    name = svc.KEYS[source]
    row = await svc.key_row(session, name)
    if row is None or not row.api_key:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_key")
    test = glofas.test_ewds if source == "ewds" else glofas.test_open_meteo
    ok, detail = await test(row.api_key)
    row.last_test_ok, row.last_test_at, row.last_test_detail = ok, datetime.now(UTC), detail
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="forecast_sources.key_test",
        target=f"source_key:{name}",
        details={"ok": ok, "detail": detail},
    )
    await session.commit()
    return _key_out(row)
