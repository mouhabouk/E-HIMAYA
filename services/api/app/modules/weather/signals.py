"""Weather input of the priority score (BR-20 ``weather`` component, ai.scoring): kept free of the pipeline imports.

The report's nearest grid point (within WEATHER_MAX_DISTANCE_KM) at the current hour gives, by report type:
* fire: the fire danger class of the day (low 0 … extreme 1), raised by an accepted readiness level 4 (0.75) or
  5 (1) of the forest zone (OS13);
* flood: the heavy-rain level of the current and next 6 hours (none 0, watch 0.5, warning 1), raised by the GloFAS
  level of a river point nearby (OS23: low 0.25, moderate 0.5, high 1);
* any other type: the strongest wind gust of the current and next 3 hours (40 km/h → 0, 100 km/h → 1).
The component only raises a priority (ai.scoring.BONUS_COMPONENTS).
"""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.reports.domain import Category
from app.modules.weather.fwi import DANGER_RANK, FireDanger
from app.modules.weather.models import Observation
from app.modules.weather.service import nearest_point

RAIN_VALUES = {"none": 0.0, "watch": 0.5, "warning": 1.0}
GUST_FLOOR_KMH, GUST_CEILING_KMH = 40.0, 100.0
# The accepted fire readiness level of the zone (OS13), from level 4.
READINESS_VALUES = {4: 0.75, 5: 1.0}


async def weather_signal(
    session: AsyncSession, category: Category, lat: float | None, lon: float | None, now: datetime | None = None
) -> tuple[float, dict[str, Any]] | None:
    if lat is None or lon is None:
        return None
    point = await nearest_point(session, lat, lon)
    if point is None:
        return None
    hour = (now or datetime.now(UTC)).replace(minute=0, second=0, microsecond=0)
    ahead = 6 if category is Category.FLOOD else 3
    rows = list(
        await session.scalars(
            select(Observation)
            .where(
                Observation.point_id == point.id,
                Observation.at >= hour,
                Observation.at <= hour + timedelta(hours=ahead),
            )
            .order_by(Observation.at)
        )
    )
    if not rows:
        return None
    detail: dict[str, Any] = {"point": {"lat": point.lat, "lon": point.lon}, "at": rows[0].at.isoformat()}
    if point.simulated:
        detail["simulated"] = True
    if category is Category.FIRE:
        danger = rows[0].fire_danger
        if danger is None:
            return None
        value = DANGER_RANK[FireDanger(danger)] / (len(FireDanger) - 1)
        fire = {**detail, "source": "fire_danger", "class": danger, "fwi": round(rows[0].fwi or 0.0, 1)}
        # OS13: an accepted readiness level of 4 or 5 in the report's forest zone raises the component; at equal value
        # the decided level is named as the source, so the operator sees the decision rather than the raw forecast.
        from app.modules.weather import readiness_service

        ready = await readiness_service.level_at(session, lat, lon, now)
        if ready is not None and ready["level"] in READINESS_VALUES and READINESS_VALUES[ready["level"]] >= value:
            return READINESS_VALUES[ready["level"]], {**fire, "source": "fire_readiness", "readiness": ready}
        return value, fire
    if category is Category.FLOOD:
        level = max((o.heavy_rain for o in rows), key=lambda lv: RAIN_VALUES[lv])
        rain_24h = max((o.precipitation_24h_mm or 0.0) for o in rows)
        rain = {**detail, "source": "heavy_rain", "level": level, "rain_24h_mm": rain_24h}
        # OS23: a river point near the report whose GloFAS forecast is higher raises the component.
        from app.modules.forecast import sources_service

        river = await sources_service.river_signal(session, lat, lon)
        if river is not None and river[0] > RAIN_VALUES[level]:
            return river[0], {**rain, "source": "river_discharge", "river": river[1]}
        return RAIN_VALUES[level], rain
    gust = max((o.wind_gust_kmh or 0.0) for o in rows)
    value = min(max((gust - GUST_FLOOR_KMH) / (GUST_CEILING_KMH - GUST_FLOOR_KMH), 0.0), 1.0)
    return value, {**detail, "source": "wind_gust", "wind_gust_kmh": round(gust, 1)}
