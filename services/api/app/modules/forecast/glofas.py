"""Fetching the extra forecasting sources (OS23): the GloFAS discharge of a river point and the monthly rain of a
weather grid point, from the outside services or from the simulator ([SIM]).

* GloFAS (Global Flood Awareness System, Copernicus Emergency Management Service, European Commission / ECMWF)
  through the Open-Meteo Flood API (``FLOOD_API_URL``, no key, CC BY 4.0): the ensemble forecast of 30 days
  (``river_discharge_member01..50`` and the control), and the consolidated reanalysis since 1984 for the
  return-period thresholds.
* The Copernicus EWDS token of the administrator is only tested here (``test_ewds``).
* The monthly rain of the SPI from the Open-Meteo historical archive (ERA5, ``WEATHER_ARCHIVE_URL``), daily sums.

Every call has a timeout and a few attempts; a failure raises ``SourceUnavailable`` and only delays the next value.
"""

import asyncio
from collections import defaultdict
from datetime import date
from typing import Any

import httpx

from app.core.config import get_settings

ATTRIBUTION = "GloFAS, Copernicus Emergency Management Service (European Commission / ECMWF)"
OPEN_METEO_SOURCE = "GloFAS v4 · Open-Meteo Flood API"
ERA5_SOURCE = "Open-Meteo archive (ERA5)"
SIM_SOURCE = "[SIM] e-Himaya simulator"
REANALYSIS_START = date(1984, 1, 1)
MAX_ATTEMPTS = 3
HEADERS = {"User-Agent": "e-Himaya/1.0 (civil protection, Tunisia)"}


class SourceUnavailable(Exception):
    pass


async def _get(
    url: str,
    params: dict[str, str],
    transport: httpx.AsyncBaseTransport | None,
    headers: dict[str, str] | None = None,
    timeout_s: float = 60.0,
) -> Any:
    last = "unknown"
    timeout = httpx.Timeout(timeout_s, connect=10.0)
    async with httpx.AsyncClient(timeout=timeout, headers={**HEADERS, **(headers or {})}, transport=transport) as c:
        for attempt in range(1, MAX_ATTEMPTS + 1):
            try:
                response = await c.get(url, params=params)
            except httpx.HTTPError as exc:
                last = type(exc).__name__
            else:
                if response.status_code == 200:
                    try:
                        return response.json()
                    except ValueError as exc:
                        raise SourceUnavailable("malformed_answer") from exc
                last = f"http_{response.status_code}"
                if response.status_code < 500 and response.status_code != 429:
                    break
            if attempt < MAX_ATTEMPTS:
                await asyncio.sleep(2 ** (attempt - 1))
    raise SourceUnavailable(last)


def parse_ensemble(payload: Any) -> tuple[list[date], list[list[float]]]:
    """Days and, for each day, the discharge of every member present (m3/s); a member without value is left out."""
    try:
        daily = payload["daily"]
        days = [date.fromisoformat(d) for d in daily["time"]]
        keys = sorted(k for k in daily if k == "river_discharge" or k.startswith("river_discharge_member"))
        members: list[list[float]] = []
        for i in range(len(days)):
            row = [float(daily[k][i]) for k in keys if daily[k][i] is not None]
            members.append(row)
    except (KeyError, TypeError, ValueError, IndexError) as exc:
        raise SourceUnavailable("malformed_answer") from exc
    if not days or any(not m for m in members):
        raise SourceUnavailable("no_members")
    return days, members


async def ensemble(
    lat: float, lon: float, days: int = 30, transport: httpx.AsyncBaseTransport | None = None
) -> tuple[list[date], list[list[float]]]:
    s = get_settings()
    payload = await _get(
        f"{s.flood_api_url}/v1/flood",
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "daily": "river_discharge",
            "ensemble": "true",
            "forecast_days": str(days),
        },
        transport,
    )
    return parse_ensemble(payload)


def parse_series(payload: Any) -> list[tuple[date, float]]:
    try:
        daily = payload["daily"]
        out = [
            (date.fromisoformat(d), float(v))
            for d, v in zip(daily["time"], daily["river_discharge"], strict=True)
            if v is not None
        ]
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceUnavailable("malformed_answer") from exc
    return out


async def reanalysis(
    lat: float, lon: float, last: date, transport: httpx.AsyncBaseTransport | None = None
) -> list[tuple[date, float]]:
    """The daily discharge of the consolidated GloFAS reanalysis from 1984 to ``last``."""
    s = get_settings()
    payload = await _get(
        f"{s.flood_api_url}/v1/flood",
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "daily": "river_discharge",
            "start_date": REANALYSIS_START.isoformat(),
            "end_date": last.isoformat(),
        },
        transport,
        timeout_s=120.0,
    )
    return parse_series(payload)


def monthly_sums(payload: Any) -> dict[tuple[int, int], float]:
    """Monthly rain (mm) from an answer of daily sums; a month with a missing day is left out."""
    try:
        daily = payload["daily"]
        pairs = list(zip(daily["time"], daily["precipitation_sum"], strict=True))
    except (KeyError, TypeError, ValueError) as exc:
        raise SourceUnavailable("malformed_answer") from exc
    totals: dict[tuple[int, int], float] = defaultdict(float)
    missing: set[tuple[int, int]] = set()
    for d, v in pairs:
        day = date.fromisoformat(d)
        key = (day.year, day.month)
        if v is None:
            missing.add(key)
        else:
            totals[key] += float(v)
    return {k: round(v, 1) for k, v in totals.items() if k not in missing}


async def monthly_rain(
    lat: float, lon: float, first: date, last: date, transport: httpx.AsyncBaseTransport | None = None
) -> dict[tuple[int, int], float]:
    s = get_settings()
    payload = await _get(
        f"{s.weather_archive_url}/v1/archive",
        {
            "latitude": f"{lat:.4f}",
            "longitude": f"{lon:.4f}",
            "start_date": first.isoformat(),
            "end_date": last.isoformat(),
            "daily": "precipitation_sum",
            "timezone": "GMT",
        },
        transport,
        timeout_s=120.0,
    )
    return monthly_sums(payload)


async def test_ewds(token: str, transport: httpx.AsyncBaseTransport | None = None) -> tuple[bool, str]:
    """Is the Copernicus EWDS token accepted? (a list of the account's jobs, which needs it)."""
    s = get_settings()
    try:
        async with httpx.AsyncClient(
            timeout=httpx.Timeout(20.0, connect=10.0), headers={**HEADERS, "PRIVATE-TOKEN": token}, transport=transport
        ) as c:
            response = await c.get(f"{s.ewds_api_url}/api/retrieve/v1/jobs", params={"limit": "1"})
    except httpx.HTTPError as exc:
        return False, type(exc).__name__
    if response.status_code == 200:
        return True, "ok"
    if response.status_code in (401, 403):
        return False, "token_refused"
    return False, f"http_{response.status_code}"
