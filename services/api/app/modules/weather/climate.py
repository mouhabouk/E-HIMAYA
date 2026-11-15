"""FWI history of the grid points that cover a forest zone (OS13): the percentiles of each month.

The daily FWI of every day of ``WEATHER_CLIMATE_YEARS`` full years is computed with the system's own FWI code from the
Open-Meteo historical archive (ERA5 reanalysis, CC BY 4.0; ``WEATHER_ARCHIVE_URL``), one request per point, a few
points per weather cycle (``WEATHER_CLIMATE_POINTS_PER_CYCLE``), so the free tier is never overrun. A failure leaves
the point without history: its level falls back on the EFFIS class until a later cycle succeeds.

With the simulated weather (``WEATHER_PROVIDER=sim``) the history is the simulator's own climate, marked [SIM].

Run by hand for every zone point at once (it respects the same limits):

    python -m app.modules.weather.climate load [--limit N]
"""

import argparse
import asyncio
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta

import httpx
import structlog
from sqlalchemy import select, text
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.modules.weather import fwi, indices, readiness
from app.modules.weather.models import FwiClimate
from app.modules.weather.provider import (
    MAX_ATTEMPTS,
    Hour,
    WeatherProvider,
    WeatherRateLimited,
    WeatherUnavailable,
    get_provider,
    parse_open_meteo,
    simulated_noon,
)

log = structlog.get_logger()

ARCHIVE_VARIABLES = ("temperature_2m", "relative_humidity_2m", "precipitation", "wind_speed_10m")
ARCHIVE_SOURCE = "Open-Meteo archive (ERA5)"
SIM_SOURCE = "[SIM] e-Himaya weather simulator"
# The simulator's climate does not change from year to year: five years are enough for its percentiles.
SIM_YEARS = 5


def years_span(today: date, years: int) -> tuple[int, int]:
    """The last ``years`` full years before ``today``."""
    return today.year - years, today.year - 1


def monthly_percentiles(daily: dict[date, float]) -> dict[int, tuple[dict[int, float], int]]:
    by_month: dict[int, list[float]] = defaultdict(list)
    for day, value in daily.items():
        by_month[day.month].append(value)
    return {m: (readiness.percentiles(v), len(v)) for m, v in by_month.items() if v}


def daily_fwi_of(hours: list[Hour], lat: float) -> dict[date, float]:
    """The daily FWI of an hourly series, by the same code as the live weather (noon values, 24 h rain)."""
    result = indices.compute(hours, lat, None, None, datetime.max.replace(tzinfo=UTC))
    return {day: ix.fwi for day, ix in result.daily.items()}


def simulated_daily_fwi(lat: float, lon: float, first: date, last: date) -> dict[date, float]:
    codes = fwi.Codes()
    out: dict[date, float] = {}
    day = first
    while day <= last:
        temp, rh, wind, rain = simulated_noon(lat, lon, day)
        ix = fwi.daily(codes, temp, rh, wind, rain, day.month, lat)
        codes = ix.codes
        out[day] = ix.fwi
        day += timedelta(days=1)
    return out


async def fetch_archive(
    lat: float, lon: float, first: date, last: date, transport: httpx.AsyncBaseTransport | None = None
) -> list[Hour]:
    settings = get_settings()
    params = {
        "latitude": f"{lat:.4f}",
        "longitude": f"{lon:.4f}",
        "start_date": first.isoformat(),
        "end_date": last.isoformat(),
        "hourly": ",".join(ARCHIVE_VARIABLES),
        "wind_speed_unit": "kmh",
        "precipitation_unit": "mm",
        "timezone": "GMT",
        "timeformat": "unixtime",
    }
    headers = {"User-Agent": "e-Himaya/1.0 (civil protection, Tunisia)"}
    timeout = httpx.Timeout(max(settings.weather_request_timeout_s, 60.0), connect=10.0)
    last_error = "unknown"
    async with httpx.AsyncClient(timeout=timeout, headers=headers, transport=transport) as client:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await client.get(f"{settings.weather_archive_url}/v1/archive", params=params)
            except httpx.HTTPError as exc:
                last_error = type(exc).__name__
            else:
                if response.status_code == 429:
                    raise WeatherRateLimited("rate_limited")
                if response.status_code == 200:
                    try:
                        return parse_open_meteo(response.json(), 1)[0].hours
                    except ValueError as exc:
                        raise WeatherUnavailable("malformed_answer") from exc
                last_error = f"http_{response.status_code}"
                if response.status_code < 500:
                    break
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(2 ** (attempt - 1))
    raise WeatherUnavailable(last_error)


async def store(
    session: AsyncSession,
    point_id: int,
    daily: dict[date, float],
    source: str,
    simulated: bool,
) -> int:
    if not daily:
        return 0
    first, last = min(daily).year, max(daily).year
    rows = [
        {
            "point_id": point_id,
            "month": month,
            "p50": pct[50],
            "p75": pct[75],
            "p90": pct[90],
            "p97": pct[97],
            "days": days,
            "first_year": first,
            "last_year": last,
            "source": source,
            "simulated": simulated,
            "computed_at": datetime.now(UTC),
        }
        for month, (pct, days) in monthly_percentiles(daily).items()
    ]
    stmt = insert(FwiClimate).values(rows)
    stmt = stmt.on_conflict_do_update(
        index_elements=[FwiClimate.point_id, FwiClimate.month],
        set_={c: stmt.excluded[c] for c in rows[0] if c not in {"point_id", "month"}},
    )
    await session.execute(stmt)
    return len(rows)


async def missing_points(session: AsyncSession, limit: int) -> list[tuple[int, float, float, bool]]:
    """Grid points covering an enabled zone that have no history yet (closest to the largest forests first)."""
    rows = await session.execute(
        text(
            """
            SELECT p.id, p.lat, p.lon, p.simulated
            FROM weather.grid_point p
            JOIN LATERAL (
                SELECT max(z.forest_km2) AS km2
                FROM weather.fire_zone z JOIN geo.delegation d ON d.id = z.delegation_id
                WHERE z.enabled AND d.boundary IS NOT NULL
                  AND ST_DWithin(p.location, d.boundary::geography, :cover)
            ) zz ON zz.km2 IS NOT NULL
            WHERE NOT EXISTS (SELECT 1 FROM weather.fwi_climate c WHERE c.point_id = p.id)
            ORDER BY zz.km2 DESC, p.id
            LIMIT :limit
            """
        ),
        {"cover": readiness.COVER_M, "limit": limit},
    )
    return [(r.id, r.lat, r.lon, r.simulated) for r in rows]


async def ensure(
    sessionmaker: async_sessionmaker[AsyncSession],
    provider: WeatherProvider | None = None,
    now: datetime | None = None,
    limit: int | None = None,
) -> int:
    """Fill the history of a few points that lack it. Returns the number of points filled."""
    settings = get_settings()
    provider = provider or get_provider()
    limit = settings.weather_climate_points_per_cycle if limit is None else limit
    if limit <= 0:
        return 0
    today = (now or datetime.now(UTC)).date()
    async with sessionmaker() as session:
        points = await missing_points(session, limit if not provider.simulated else max(limit, 500))
    done = 0
    for point_id, lat, lon, simulated in points:
        if provider.simulated or simulated:
            first_year, last_year = years_span(today, SIM_YEARS)
            daily = simulated_daily_fwi(lat, lon, date(first_year, 1, 1), date(last_year, 12, 31))
            source, sim = SIM_SOURCE, True
        else:
            first_year, last_year = years_span(today, settings.weather_climate_years)
            try:
                hours = await fetch_archive(lat, lon, date(first_year, 1, 1), date(last_year, 12, 31))
            except WeatherRateLimited:
                log.warning("weather.climate_rate_limited")
                break
            except WeatherUnavailable as exc:
                log.warning("weather.climate_failed", point=point_id, error=str(exc))
                continue
            daily = daily_fwi_of(hours, lat)
            source, sim = ARCHIVE_SOURCE, False
        async with sessionmaker() as session, session.begin():
            await store(session, point_id, daily, source, sim)
        done += 1
    if done:
        log.info("[SIM] weather.climate_filled" if provider.simulated else "weather.climate_filled", points=done)
    return done


async def _main() -> None:
    from app.core.db import dispose_engine, get_system_sessionmaker

    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    load = sub.add_parser("load", help="fill the FWI history of the points covering the forest zones")
    load.add_argument("--limit", type=int, default=500)
    args = parser.parse_args()
    try:
        filled = await ensure(get_system_sessionmaker(), limit=args.limit)
        async with get_system_sessionmaker()() as session:
            total = await session.scalar(select(text("count(DISTINCT point_id)")).select_from(FwiClimate))
        print(f"filled {filled} points; {total} points have their history")
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(_main())
