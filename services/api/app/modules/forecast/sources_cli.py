"""The extra forecasting sources (OS23) by hand, from the API container.

    python -m app.modules.forecast.sources_cli status          what is stored and which keys are set
    python -m app.modules.forecast.sources_cli refresh         one cycle now (GloFAS points due, SPI points to fill)
    python -m app.modules.forecast.sources_cli refresh --all   every river point now, whatever its next fetch time
    python -m app.modules.forecast.sources_cli test            reach Open-Meteo (flood and archive) and Copernicus EWDS

A cycle runs with the simulator when WEATHER_PROVIDER is empty or "sim" ([SIM]), as the background loop does.
"""

import argparse
import asyncio
from datetime import UTC, date, datetime, timedelta

from sqlalchemy import text

from app.core.db import dispose_engine, get_system_sessionmaker
from app.modules.forecast import glofas, sources_service
from app.modules.weather.provider import get_provider

STATUS = (
    ("river points (enabled)", "SELECT count(*) FILTER (WHERE enabled) || '/' || count(*) FROM weather.river_point"),
    (
        "river forecasts (last issue)",
        "SELECT count(*) || ' · ' || coalesce(max(issued_on)::text, '-') FROM weather.river_forecast",
    ),
    ("rain months (points)", "SELECT count(*) || ' · ' || count(DISTINCT point_id) FROM weather.rain_month"),
    (
        "SPI values (last month)",
        "SELECT count(*) || ' · ' || coalesce(max(year::int * 100 + month)::text, '-') FROM weather.spi",
    ),
)


async def _status() -> None:
    sm = get_system_sessionmaker()
    async with sm() as s:
        for label, sql in STATUS:
            print(f"{label:30} {(await s.execute(text(sql))).scalar_one()}")
        for name in sources_service.KEYS.values():
            row = await sources_service.key_row(s, name)
            state = "set" if row is not None and row.api_key else "none"
            if row is not None and row.last_test_at:
                state += f", last test {'ok' if row.last_test_ok else 'failed'} ({row.last_test_detail})"
            print(f"{'key ' + name:30} {state}")
    om = await sources_service.open_meteo_key(sm)
    print(f"{'Open-Meteo calls':30} {'with a key (customer- host)' if om else 'free service, no key'}")
    print(f"{'hidden for everyone':30} {await sources_service.hidden_for_everyone()}")


async def _refresh(every: bool) -> None:
    sm = get_system_sessionmaker()
    if every:
        async with sm() as s, s.begin():
            await s.execute(text("UPDATE weather.river_point SET next_fetch_at = now() WHERE enabled"))
    simulated = get_provider().simulated
    result = await sources_service.refresh(sm, simulated=simulated)
    print(("[SIM] " if simulated else "") + (str(result) if result else "hidden for everyone: nothing fetched"))


async def _test() -> None:
    sm = get_system_sessionmaker()
    om = await sources_service.open_meteo_key(sm)
    try:
        days, members = await glofas.ensemble(36.61, 8.97, 3, api_key=om)
        print(f"Open-Meteo flood    ok: {len(days)} days, {len(members[0])} members (Medjerda, Bou Salem)")
    except glofas.SourceUnavailable as exc:
        print(f"Open-Meteo flood    FAILED: {exc}")
    try:
        last = date.today() - timedelta(days=40)
        months = await glofas.monthly_rain(36.5, 8.75, last.replace(day=1), last, api_key=om)
        print(f"Open-Meteo archive  ok: {months}")
    except glofas.SourceUnavailable as exc:
        print(f"Open-Meteo archive  FAILED: {exc}")
    async with sm() as s:
        row = await sources_service.key_row(s, sources_service.EWDS_KEY)
    if row is None or not row.api_key:
        print("Copernicus EWDS     no key entered (optional)")
    else:
        ok, detail = await glofas.test_ewds(row.api_key)
        print(f"Copernicus EWDS     {'ok' if ok else 'FAILED'}: {detail}")
    print(f"tested at {datetime.now(UTC):%Y-%m-%d %H:%M} UTC")


async def _main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="command", required=True)
    sub.add_parser("status", help="what is stored and which keys are set")
    refresh = sub.add_parser("refresh", help="one cycle now")
    refresh.add_argument("--all", action="store_true", help="every enabled river point, not only those due")
    sub.add_parser("test", help="reach the outside services")
    args = parser.parse_args()
    try:
        if args.command == "status":
            await _status()
        elif args.command == "refresh":
            await _refresh(args.all)
        else:
            await _test()
    finally:
        await dispose_engine()


if __name__ == "__main__":
    asyncio.run(_main())
