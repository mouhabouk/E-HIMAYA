"""Report 19 (ب6): a sensor or a watch tower that falls silent is told to the room at once.

A sensor that sent nothing for its own silence delay, or a tower whose camera stopped for ``TOWER_SILENT_MIN``
minutes after having been live, raises one ``device.silent`` on the live feed of its gouvernorat's room, with the body
owning the tower and its keeper to call (ب1). Once per silence: the device is told again only after it spoke again.
A tower never connected yet (a simulated one, one being installed) is not "silent".
"""

import asyncio
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import emit
from app.modules.liaison.models import Body
from app.modules.sensors.models import SensorDevice
from app.modules.streams.models import LiveStream
from app.modules.towers.models import CameraTower

log = structlog.get_logger()
TOWER_SILENT_MIN = 30
LIMIT = 200


async def sweep(session: AsyncSession, now: datetime | None = None) -> int:
    now = now or datetime.now(UTC)
    told = 0
    silent_since = SensorDevice.last_at + func.make_interval(0, 0, 0, 0, 0, SensorDevice.silent_after_min)
    sensors = await session.scalars(
        select(SensorDevice)
        .where(
            SensorDevice.enabled.is_(True),
            SensorDevice.state == "active",
            SensorDevice.last_at.isnot(None),
            silent_since < now,
            or_(SensorDevice.silence_alerted_at.is_(None), SensorDevice.silence_alerted_at < SensorDevice.last_at),
        )
        .limit(LIMIT)
    )
    for d in sensors.all():
        d.silence_alerted_at = now
        await _tell(
            session,
            {
                "kind": "sensor",
                "id": str(d.id),
                "code": d.code,
                "name": d.name,
                "since": d.last_at.isoformat() if d.last_at else None,
                "gouvernorat_code": d.gouvernorat_code,
                "simulated": d.simulated,
            },
        )
        told += 1
    stopped = func.coalesce(LiveStream.ended_at, LiveStream.started_at)
    towers = await session.execute(
        select(CameraTower, LiveStream, Body.name)
        .join(LiveStream, LiveStream.id == CameraTower.stream_id)
        .outerjoin(Body, Body.id == CameraTower.owner_body_id)
        .where(
            CameraTower.state == "active",
            LiveStream.started_at.isnot(None),
            LiveStream.status != "live",
            stopped < now - timedelta(minutes=TOWER_SILENT_MIN),
            or_(CameraTower.silence_alerted_at.is_(None), CameraTower.silence_alerted_at < stopped),
        )
        .limit(LIMIT)
    )
    for tower, stream, owner in towers.all():
        tower.silence_alerted_at = now
        await _tell(
            session,
            {
                "kind": "tower",
                "id": str(tower.stream_id),
                "code": tower.code,
                "name": stream.label or tower.code,
                "since": (stream.ended_at or stream.started_at or now).isoformat(),
                "gouvernorat_code": tower.gouvernorat_code,
                "simulated": tower.simulated,
                "owner_body": owner,
                "keeper_name": tower.keeper_name,
                "keeper_phone": tower.keeper_phone,
            },
        )
        told += 1
    return told


async def _tell(session: AsyncSession, device: dict[str, Any]) -> None:
    await emit(session, "device.silent", {"device": device, "gouvernorat_code": device["gouvernorat_code"]})


async def silence_forever(sessionmaker: Any, interval_s: float = 300) -> None:
    """Worker loop ``device-silence``: a sensor or a tower fallen silent is told to its room once."""
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                told = await sweep(session)
            if told:
                log.info("devices.silent", count=told)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("devices.silence_failed")
        await asyncio.sleep(interval_s)
