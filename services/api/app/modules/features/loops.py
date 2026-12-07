"""Background loops follow their axis (Yamen 2026-11-16): an axis stopped for everyone stops its loops, shown again it
starts them again. The loop's own transactions roll back when it is cancelled, as when the worker stops."""

import asyncio
import contextlib
from collections.abc import Callable, Coroutine
from typing import Any

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import metrics
from app.modules.features import service
from app.modules.features.ideas import IDEA_PREFIX, idea_of_loop

log = structlog.get_logger()

Loop = Callable[[async_sessionmaker[AsyncSession]], Coroutine[Any, Any, None]]
CHECK_S = 30.0


def gated(name: str, loop: Loop, check_s: float = CHECK_S) -> Loop:
    """``loop`` as it runs under its axis; a loop of the base of the platform is returned as it is."""
    idea = idea_of_loop(name)
    if idea is None:
        metrics.WORKER_LOOP_RUNNING.labels(loop=name).set(1)
        return loop
    key = IDEA_PREFIX + idea

    async def run(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
        task: asyncio.Task[None] | None = None
        try:
            while True:
                try:
                    stopped = await service.off(key)
                except Exception:  # the rules unreadable for a moment: keep the loop as it is
                    log.warning("idea_loop.rules_unreadable", loop=name, exc_info=True)
                    stopped = task is None
                if stopped and task is not None:
                    task.cancel()
                    with contextlib.suppress(asyncio.CancelledError):
                        await task
                    task = None
                    metrics.WORKER_LOOP_RUNNING.labels(loop=name).set(0)
                    log.info("idea_loop.stopped", loop=name, idea=idea)
                elif not stopped and task is None:
                    task = asyncio.create_task(loop(sessionmaker), name=name)
                    metrics.WORKER_LOOP_RUNNING.labels(loop=name).set(1)
                    log.info("idea_loop.started", loop=name, idea=idea)
                if task is not None and task.done():
                    # The loop ended on its own: as before the axes, its error reaches the worker.
                    task.result()
                    task = None
                    metrics.WORKER_LOOP_RUNNING.labels(loop=name).set(0)
                await asyncio.sleep(check_s)
        finally:
            if task is not None:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    return run
