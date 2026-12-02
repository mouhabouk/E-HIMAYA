"""OS11 loop «tracking-traccar»: reads Traccar every ``poll_s`` seconds while the link is on (its axis stopped for
everyone stops it, features/loops.py)."""

import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.tracking import service

log = structlog.get_logger()
IDLE_S = 60.0


async def traccar_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        wait = IDLE_S
        try:
            async with sessionmaker() as session:
                result = await service.run_once(session, service.now())
                row = await service.link(session)
                wait = float(row.poll_s) if row.enabled else IDLE_S
                await session.commit()
            if result not in ("ok", "off"):
                log.warning("tracking.poll_failed", error=result)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("tracking.poll_crashed")
        await asyncio.sleep(wait)


#: The stops loop looks every quarter of an hour whether a day is due (once a day, after the morning).
STOPS_CHECK_S = 900.0


async def stops_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    """Loop «tracking-stops»: once a day, the stops outside the stations of the day before (its axis «idea.stops»
    stopped for everyone stops it)."""
    from app.modules.tracking import stops

    while True:
        try:
            async with sessionmaker() as session:
                result = await stops.run_once(session, service.now())
                await session.commit()
            if result == "errors":
                log.warning("tracking.stops_scan_failed")
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("tracking.stops_crashed")
        await asyncio.sleep(STOPS_CHECK_S)
