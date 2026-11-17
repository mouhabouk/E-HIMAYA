"""The extra forecasting sources in the system (OS23, docs/phase-os23/design-os23.md).

The background loop ``forecast-sources`` (``WORKER_LOOPS`` in app/main.py, an axis of features/ideas.py):

* GloFAS: each river point once a day (after the 00:00 UTC run is published): the return-period thresholds once
  (Gumbel fit of the annual maxima of the GloFAS reanalysis), then the 30-day ensemble, its daily statistics and the
  level it gives; a level at or above ``alert_from`` becomes a pending alert suggestion of the decision window
  (metric ``river_discharge``), unless one is already open for that gouvernorat.
* SPI: the monthly rain of a few grid points per cycle (ERA5 archive) until each has its reference years, then the
  SPI of the last complete month at 1, 3, 6 (and 12) months.

The readers: the flood advisory of an incident (``river_near``), the fire readiness level (``zone_spi``), the
priority of a flood report (``river_signal``), the map layers and the river window (router). Hidden for everyone by
the administrator, nothing here runs and every reader answers as before OS23; the saved values stay.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import and_, func, or_, select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.events import emit
from app.modules.features import service as features
from app.modules.forecast import glofas, sources, sources_config
from app.modules.settings import service as settings_service
from app.modules.weather.models import AlertSuggestion, GridPoint, RainMonth, RiverForecast, RiverPoint, SourceKey, Spi

log = structlog.get_logger()

FEATURE = "forecast_sources"
METRIC = "river_discharge"
DAYS = 30
# A forecast older than this is not read by the flood advisory nor the priority (the source has been down).
FRESH_DAYS = 2
# The next issue of GloFAS is read after this hour (UTC); a failure is retried after RETRY.
FETCH_HOUR_UTC = 6
RETRY = timedelta(hours=1)
EWDS_KEY = "glofas_ewds"
OPEN_METEO_KEY = "open_meteo"
# The keys the administrator enters, by their name in the API.
KEYS = {"ewds": EWDS_KEY, "open_meteo": OPEN_METEO_KEY}
ACTIVE_STATUSES = ("pending", "accepted", "dismissed")


async def hidden_for_everyone(now: datetime | None = None) -> bool:
    return await features.off(FEATURE, now)


async def load_settings(session: AsyncSession) -> sources_config.Settings:
    return sources_config.Settings.model_validate(await settings_service.get(session, sources_config.SETTING))


def _next_fetch(now: datetime) -> datetime:
    tomorrow = (now.astimezone(UTC) + timedelta(days=1)).date()
    return datetime(tomorrow.year, tomorrow.month, tomorrow.day, FETCH_HOUR_UTC, tzinfo=UTC)


# ---------------------------------------------------------------- GloFAS


def stats_json(day: date, s: sources.DayStat) -> dict[str, Any]:
    return {
        "day": day.isoformat(),
        "min": s.min,
        "p25": s.p25,
        "median": s.median,
        "p75": s.p75,
        "max": s.max,
        "exceed": {str(k): v for k, v in s.exceed.items()},
    }


def outlook_of(days: list[dict[str, Any]], probability: float, horizon: int) -> sources.RiverOutlook:
    stats = [
        sources.DayStat(
            d["min"], d["p25"], d["median"], d["p75"], d["max"], {int(k): v for k, v in d["exceed"].items()}
        )
        for d in days
    ]
    return sources.river_level(stats, probability, horizon)


async def _thresholds(
    point: RiverPoint, simulated: bool, today: date, api_key: str | None = None
) -> tuple[dict[int, float], str, int] | None:
    if simulated:
        maxima = sources.simulated_annual_maxima(point.key, point.sim_mean_max)
        source = glofas.SIM_SOURCE
    else:
        series = await glofas.reanalysis(point.lat, point.lon, date(today.year - 1, 12, 31), api_key=api_key)
        maxima = sources.annual_maxima(series)
        source = glofas.OPEN_METEO_SOURCE
    th = sources.gumbel_thresholds(maxima)
    return (th, source, len(maxima)) if th else None


async def _ensemble(
    point: RiverPoint, simulated: bool, today: date, api_key: str | None = None
) -> tuple[list[date], list[list[float]], str]:
    if simulated:
        rp2 = point.rp2 or point.sim_mean_max
        members_by_day = sources.simulated_ensemble(point.key, rp2, today, DAYS)
        return sources.issue_days(today, DAYS), members_by_day, glofas.SIM_SOURCE
    days, members_by_day = await glofas.ensemble(point.lat, point.lon, DAYS, api_key=api_key)
    return days, members_by_day, glofas.OPEN_METEO_SOURCE


async def refresh_rivers(
    sessionmaker: async_sessionmaker[AsyncSession], cfg: sources_config.Settings, simulated: bool, now: datetime
) -> dict[str, int]:
    counters = {"fetched": 0, "failed": 0, "suggested": 0}
    limit = get_settings().glofas_points_per_cycle
    async with sessionmaker() as session, session.begin():
        due = list(
            await session.scalars(
                select(RiverPoint)
                .where(RiverPoint.enabled.is_(True), RiverPoint.next_fetch_at <= now)
                .order_by(RiverPoint.next_fetch_at)
                .limit(limit)
                .with_for_update(skip_locked=True)
            )
        )
        # Claimed for an hour: another process skips them while this one fetches (outside the transaction).
        for p in due:
            p.next_fetch_at = now + RETRY
        # Thresholds of the simulator are never kept once the real source answers, nor the other way round.
        snapshot = [
            (p.id, p.key, p.lat, p.lon, p.sim_mean_max, p.thresholds() if p.thresholds_simulated == simulated else None)
            for p in due
        ]
    today = now.astimezone(UTC).date()
    api_key = None if simulated else await open_meteo_key(sessionmaker)
    for point_id, key, lat, lon, mean_max, known in snapshot:
        probe = RiverPoint(id=point_id, key=key, lat=lat, lon=lon, sim_mean_max=mean_max)
        try:
            found = None if known else await _thresholds(probe, simulated, today, api_key)
            if known is None and found is None:
                raise glofas.SourceUnavailable("no_reanalysis")
            th = known or (found[0] if found else {})
            probe.rp2 = th.get(2)
            days, members_by_day, source = await _ensemble(probe, simulated, today, api_key)
        except glofas.SourceUnavailable as exc:
            counters["failed"] += 1
            log.warning("glofas.fetch_failed", point=key, reason=str(exc))
            async with sessionmaker() as session, session.begin():
                failed = await session.get(RiverPoint, point_id)
                if failed is not None:
                    failed.attempts = min(failed.attempts + 1, 100)
            continue
        stats = [stats_json(d, sources.day_stats(m, th)) for d, m in zip(days, members_by_day, strict=True)]
        outlook = outlook_of(stats, cfg.probability, cfg.horizon_days)
        async with sessionmaker() as session, session.begin():
            row = await session.get(RiverPoint, point_id)
            if row is None:
                continue
            if found is not None:
                row.rp2, row.rp5, row.rp20 = found[0][2], found[0][5], found[0][20]
                row.thresholds_source, row.thresholds_years, row.thresholds_simulated = found[1], found[2], simulated
            row.attempts = 0
            row.next_fetch_at = _next_fetch(now)
            values: dict[str, Any] = {
                "point_id": point_id,
                "issued_on": today,
                "days": stats,
                "members": len(members_by_day[0]),
                "level": outlook.level,
                "level_day": outlook.day,
                "probability": outlook.probability,
                "return_period": outlook.return_period,
                "source": source,
                "simulated": simulated,
                "fetched_at": now,
            }
            await session.execute(
                insert(RiverForecast)
                .values(**values)
                .on_conflict_do_update(
                    index_elements=["point_id", "issued_on"],
                    set_={k: v for k, v in values.items() if k not in ("point_id", "issued_on")},
                )
            )
            counters["fetched"] += 1
            if sources.FLOOD_RANK[outlook.level] >= sources.FLOOD_RANK[cfg.alert_from]:
                counters["suggested"] += await _suggest(session, row, outlook, stats, simulated, now)
    return counters


def _texts(p: RiverPoint, outlook: sources.RiverOutlook, day: date) -> tuple[dict[str, str], dict[str, str]]:
    when = day.strftime("%d/%m")
    pct = round(outlook.probability * 100)
    rp = outlook.return_period
    title = {
        "ar": f"تصريف مرتفع متوقّع · {p.river['ar']} ({p.name['ar']})",
        "fr": f"Crue attendue · {p.river['fr']} ({p.name['fr']})",
        "en": f"High river flow expected · {p.river['en']} ({p.name['en']})",
    }
    body = {
        "ar": f"يتوقّع نظام GloFAS أن يتجاوز تصريف {p.river['ar']} عند {p.name['ar']} عتبة التكرار {rp} سنة يوم {when} "
        f"(احتمال {pct}%). ابتعدوا عن مجاري الأودية ولا تعبروا الطرق المغمورة، وأبلغوا عن أي خطر على الرقم 198.",
        "fr": f"Selon GloFAS, le débit de {p.river['fr']} à {p.name['fr']} dépasserait le seuil de retour de {rp} ans "
        f"le {when} (probabilité {pct} %). Éloignez-vous des lits d'oueds, ne traversez pas les routes inondées ; "
        "signalez tout danger au 198.",
        "en": f"GloFAS expects the flow of the {p.river['en']} at {p.name['en']} to exceed its {rp}-year return level "
        f"on {when} ({pct} % probability). Keep away from wadi beds, do not cross flooded roads; report any danger "
        "to 198.",
    }
    return title, body


async def _suggest(
    session: AsyncSession,
    p: RiverPoint,
    outlook: sources.RiverOutlook,
    stats: list[dict[str, Any]],
    simulated: bool,
    now: datetime,
) -> int:
    if p.gouvernorat_code is None or outlook.day is None:
        return 0
    open_ones = await session.scalars(
        select(AlertSuggestion).where(
            AlertSuggestion.metric == METRIC,
            AlertSuggestion.status.in_(ACTIVE_STATUSES),
            AlertSuggestion.valid_until > now,
        )
    )
    for s in open_ones:
        if s.evidence.get("river_point") == p.key or p.gouvernorat_code in s.gouvernorat_codes:
            return 0
    day = date.fromisoformat(stats[outlook.day]["day"])
    title, body = _texts(p, outlook, day)
    valid_from = max(now, datetime(day.year, day.month, day.day, tzinfo=UTC) - timedelta(hours=12))
    severity = "high" if outlook.level == "high" else "medium"
    suggestion = AlertSuggestion(
        id=uuid.uuid4(),
        metric=METRIC,
        gouvernorat_codes=[p.gouvernorat_code],
        hazard="flood",
        severity=severity,
        title=title,
        body=body,
        evidence={
            "metric": METRIC,
            "river_point": p.key,
            "river_point_id": p.id,
            "name": p.name,
            "river": p.river,
            "level": outlook.level,
            "return_period": outlook.return_period,
            "probability": outlook.probability,
            "day": day.isoformat(),
            "max_value": stats[outlook.day]["median"],
            "peak_point": {"lat": p.lat, "lon": p.lon},
            "source": "glofas",
            "attribution": glofas.ATTRIBUTION,
            METRIC: stats[outlook.day]["median"],
        },
        valid_from=valid_from,
        valid_until=datetime(day.year, day.month, day.day, tzinfo=UTC) + timedelta(days=2),
        simulated=simulated,
    )
    session.add(suggestion)
    await session.flush()
    from app.modules.weather.service import suggestion_out

    await emit(
        session,
        "weather.suggestion",
        {"suggestion_id": str(suggestion.id), "suggestion": suggestion_out(suggestion).model_dump(mode="json")},
    )
    return 1


# ---------------------------------------------------------------- SPI


def last_complete_month(today: date) -> tuple[int, int]:
    """The last month whose archive is complete (ERA5 lags about five days)."""
    d = today - timedelta(days=6)
    return (d.year, d.month - 1) if d.month > 1 else (d.year - 1, 12)


async def refresh_spi(
    sessionmaker: async_sessionmaker[AsyncSession], cfg: sources_config.Settings, simulated: bool, now: datetime
) -> dict[str, int]:
    counters = {"points": 0, "failed": 0, "computed": 0}
    year, month = last_complete_month(now.astimezone(UTC).date())
    first_year = year - cfg.reference_years
    limit = get_settings().spi_points_per_cycle
    if not simulated:
        # The real archive answers: the months and indices of the simulator go, never mixed with real ones.
        async with sessionmaker() as session, session.begin():
            await session.execute(text("DELETE FROM weather.spi WHERE simulated"))
            await session.execute(text("DELETE FROM weather.rain_month WHERE simulated"))
    async with sessionmaker() as session:
        rows = (
            await session.execute(
                text(
                    """
                    SELECT g.id, g.lat, g.lon, max(r.year * 100 + r.month) AS last_ym, min(r.year) AS first_y
                    FROM weather.grid_point g
                    LEFT JOIN weather.rain_month r ON r.point_id = g.id
                    GROUP BY g.id, g.lat, g.lon
                    HAVING max(r.year * 100 + r.month) IS NULL OR max(r.year * 100 + r.month) < :ym
                        OR min(r.year) > :first_year
                    ORDER BY max(r.year * 100 + r.month) NULLS FIRST, g.id
                    LIMIT :n
                    """
                ),
                {"ym": year * 100 + month, "first_year": first_year, "n": limit},
            )
        ).all()
    api_key = None if simulated else await open_meteo_key(sessionmaker)
    for r in rows:
        start = date(first_year, 1, 1)
        if r.last_ym is not None and r.first_y is not None and r.first_y <= first_year:
            ly, lm = divmod(r.last_ym, 100)
            start = date(ly + (lm == 12), lm % 12 + 1, 1)
        end = date(year + (month == 12), month % 12 + 1, 1) - timedelta(days=1)
        try:
            if simulated:
                months: dict[tuple[int, int], float] = {}
                y, m = start.year, start.month
                while (y, m) <= (year, month):
                    months[(y, m)] = sources.simulated_month_mm(r.lat, r.lon, y, m)
                    y, m = (y + 1, 1) if m == 12 else (y, m + 1)
                source = glofas.SIM_SOURCE
            else:
                months = await glofas.monthly_rain(r.lat, r.lon, start, end, api_key=api_key)
                source = glofas.ERA5_SOURCE
        except glofas.SourceUnavailable as exc:
            counters["failed"] += 1
            log.warning("spi.archive_failed", point=r.id, reason=str(exc))
            continue
        values = [
            {"point_id": r.id, "year": y, "month": m, "mm": max(0.0, v), "source": source, "simulated": simulated}
            for (y, m), v in months.items()
            if (y, m) <= (year, month)
        ]
        async with sessionmaker() as session, session.begin():
            for chunk in range(0, len(values), 500):
                stmt = insert(RainMonth).values(values[chunk : chunk + 500])
                await session.execute(
                    stmt.on_conflict_do_update(
                        index_elements=["point_id", "year", "month"],
                        set_={
                            "mm": stmt.excluded.mm,
                            "source": stmt.excluded.source,
                            "simulated": stmt.excluded.simulated,
                        },
                    )
                )
            counters["points"] += 1
            counters["computed"] += await compute_spi(session, r.id, year, month, cfg)
    return counters


async def compute_spi(session: AsyncSession, point_id: int, year: int, month: int, cfg: sources_config.Settings) -> int:
    rows = (
        await session.execute(
            select(RainMonth.year, RainMonth.month, RainMonth.mm, RainMonth.simulated).where(
                RainMonth.point_id == point_id
            )
        )
    ).all()
    monthly = {(r.year, r.month): r.mm for r in rows}
    simulated = any(r.simulated for r in rows)
    done = 0
    for scale in cfg.spi_scales:
        value, rain, normal = sources.spi_of_series(monthly, year, month, scale, year - cfg.reference_years, year - 1)
        if value is None or rain is None:
            continue
        row = {
            "point_id": point_id,
            "scale": scale,
            "year": year,
            "month": month,
            "value": value,
            "rain_mm": rain,
            "normal_mm": normal,
            "first_year": year - cfg.reference_years,
            "last_year": year - 1,
            "simulated": simulated,
            "computed_at": datetime.now(UTC),
        }
        await session.execute(
            insert(Spi)
            .values(**row)
            .on_conflict_do_update(
                index_elements=["point_id", "scale", "year", "month"],
                set_={
                    k: row[k]
                    for k in ("value", "rain_mm", "normal_mm", "first_year", "last_year", "simulated", "computed_at")
                },
            )
        )
        done += 1
    return done


# ---------------------------------------------------------------- the loop


async def refresh(
    sessionmaker: async_sessionmaker[AsyncSession], simulated: bool, now: datetime | None = None
) -> dict[str, Any]:
    now = now or datetime.now(UTC)
    if await hidden_for_everyone(now):
        return {}
    async with sessionmaker() as session:
        cfg = await load_settings(session)
    out: dict[str, Any] = {}
    if cfg.glofas_enabled:
        out["rivers"] = await refresh_rivers(sessionmaker, cfg, simulated, now)
    if cfg.spi_enabled:
        out["spi"] = await refresh_spi(sessionmaker, cfg, simulated, now)
    return out


async def forecast_sources_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    import asyncio

    from app.modules.weather.provider import get_provider

    interval = get_settings().weather_refresh_interval_s
    while True:
        try:
            result = await refresh(sessionmaker, simulated=get_provider().simulated)
            if result:
                log.info("forecast_sources.refreshed", **result)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("forecast_sources.refresh_failed")
        await asyncio.sleep(interval)


# ---------------------------------------------------------------- readers


async def latest_forecasts(session: AsyncSession, today: date) -> dict[int, RiverForecast]:
    """The latest fresh issue of every river point."""
    rows = await session.scalars(
        select(RiverForecast)
        .where(RiverForecast.issued_on >= today - timedelta(days=FRESH_DAYS))
        .order_by(RiverForecast.point_id, RiverForecast.issued_on.desc())
        .distinct(RiverForecast.point_id)
    )
    return {r.point_id: r for r in rows}


async def river_near(
    session: AsyncSession, lat: float, lon: float, now: datetime | None = None
) -> dict[str, Any] | None:
    """The river point within ``river_distance_km`` whose fresh forecast gives the highest level, for a flood
    advisory; None when the idea is off, the source disabled, or no point is near."""
    now = now or datetime.now(UTC)
    if await hidden_for_everyone(now):
        return None
    cfg = await load_settings(session)
    if not cfg.glofas_enabled:
        return None
    here = func.ST_SetSRID(func.ST_MakePoint(lon, lat), 4326)
    geography = func.cast(here, RiverPoint.location.type)
    distance = func.ST_Distance(RiverPoint.location, geography)
    points = (
        await session.execute(
            select(RiverPoint, distance.label("d"))
            .where(
                RiverPoint.enabled.is_(True),
                func.ST_DWithin(RiverPoint.location, geography, cfg.river_distance_km * 1000),
            )
            .order_by(distance)
        )
    ).all()
    if not points:
        return None
    latest = await latest_forecasts(session, now.astimezone(UTC).date())
    best: dict[str, Any] | None = None
    for p, d in points:
        f = latest.get(p.id)
        if f is None:
            continue
        rank = sources.FLOOD_RANK[f.level]
        if best is None or rank > best["rank"]:
            best = {
                "rank": rank,
                "point_id": p.id,
                "key": p.key,
                "name": p.name,
                "river": p.river,
                "distance_km": round(d / 1000, 1),
                "level": f.level,
                "day": f.days[f.level_day]["day"] if f.level_day is not None else None,
                "probability": f.probability,
                "return_period": f.return_period,
                "issued_on": f.issued_on.isoformat(),
                "source": f.source,
                "simulated": f.simulated,
            }
    if best is not None:
        best.pop("rank")
    return best


async def river_signal(session: AsyncSession, lat: float, lon: float) -> tuple[float, dict[str, Any]] | None:
    river = await river_near(session, lat, lon)
    if river is None:
        return None
    return sources.RIVER_SIGNAL[river["level"]], river


async def spi_at(
    session: AsyncSession, point_ids: list[int], scale: int = 3, now: datetime | None = None
) -> tuple[float, bool] | None:
    """The driest SPI of the last complete month (or the one before) among these grid points, and whether it is
    simulated; None when there is none or the idea is off."""
    now = now or datetime.now(UTC)
    if not point_ids or await hidden_for_everyone(now):
        return None
    year, month = last_complete_month(now.astimezone(UTC).date())
    prev = (year, month - 1) if month > 1 else (year - 1, 12)
    rows = (
        await session.execute(
            select(Spi.value, Spi.simulated, Spi.year, Spi.month).where(
                Spi.point_id.in_(point_ids),
                Spi.scale == scale,
                or_(and_(Spi.year == year, Spi.month == month), and_(Spi.year == prev[0], Spi.month == prev[1])),
            )
        )
    ).all()
    if not rows:
        return None
    newest = max(r.year * 100 + r.month for r in rows)
    pick = [r for r in rows if r.year * 100 + r.month == newest]
    driest = min(pick, key=lambda r: r.value)
    return driest.value, driest.simulated


async def zone_spi(session: AsyncSession, point_ids: list[int]) -> tuple[float, sources_config.Settings] | None:
    """For the fire readiness level: the 3-month SPI of a forest zone's points with the setting, or None when the
    drought input is off."""
    if await hidden_for_everyone():
        return None
    cfg = await load_settings(session)
    if not cfg.spi_enabled:
        return None
    found = await spi_at(session, point_ids, 3)
    return (found[0], cfg) if found else None


async def nearest_spi(session: AsyncSession, lat: float, lon: float) -> dict[str, Any] | None:
    from app.modules.weather.service import nearest_point

    point = await nearest_point(session, lat, lon)
    if point is None:
        return None
    found = await spi_at(session, [point.id], 3)
    if found is None:
        return None
    return {"spi3": found[0], "class": sources.spi_class(found[0]), "simulated": found[1]}


# ---------------------------------------------------------------- the Copernicus EWDS token


async def key_row(session: AsyncSession, key: str = EWDS_KEY) -> SourceKey | None:
    return await session.get(SourceKey, key)


async def open_meteo_key(sessionmaker: async_sessionmaker[AsyncSession]) -> str | None:
    """The Open-Meteo key the administrator entered, else ``WEATHER_API_KEY`` of the environment, else none (free)."""
    async with sessionmaker() as session:
        row = await key_row(session, OPEN_METEO_KEY)
    if row is not None and row.api_key:
        return row.api_key
    env = get_settings().weather_api_key
    return env.get_secret_value() if env else None


def key_hint(key: str | None) -> str | None:
    if not key:
        return None
    return "••••" + key[-4:] if len(key) > 8 else "••••"


async def grid_step(session: AsyncSession) -> float:
    del session
    return get_settings().weather_grid_step_deg


async def grid_points(session: AsyncSession) -> int:
    return int(await session.scalar(select(func.count()).select_from(GridPoint)) or 0)
