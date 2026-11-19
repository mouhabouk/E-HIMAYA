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
