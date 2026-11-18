"""The watch of the securings, OS21 (``WORKER_LOOPS`` in app/main.py, ``securings-watch``): every two minutes a
planned securing whose time came starts, and the room is alerted once per window when the cases on site pass the
threshold or the same kind of case comes back (``securings.watch``)."""

import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.programmes import securings

log = structlog.get_logger()
INTERVAL_S = 120


async def securings_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sessionmaker() as session:
                result = await securings.watch(session)
                await session.commit()
            if any(result.values()):
                log.info("securings.watch", **result)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("securings.watch_failed")
        await asyncio.sleep(INTERVAL_S)
