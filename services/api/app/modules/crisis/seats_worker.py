"""The partner bodies' seats (0156, ``WORKER_LOOPS`` in app/main.py, worker role): every minute, the seats of an ended
crisis are frozen, the incoming interventions are attached where the axis' switch is on, and the attached ones are
routed to the seats whose field covers them (app/modules/crisis/seats.py)."""

import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.crisis import seats

log = structlog.get_logger()
INTERVAL_S = 60


async def seats_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sessionmaker() as session:
                result = await seats.tick(session)
                await session.commit()
            if any(result.values()):
                log.info("crisis.seats_tick", **result)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("crisis.seats_tick_failed")
        await asyncio.sleep(INTERVAL_S)
