"""The internal audio port of live call transcription (Yamen 2026-12-06, «تفريغ مكالمات 198»; transcript.py).

For every answered call, the worker asks Asterisk (ARI) for a copy of the call's audio: a snoop channel on the call
(both directions) and an ExternalMedia channel that sends it as RTP (signed linear 16 kHz, network byte order) to
``TELEPHONY_LIVE_HOST``. This port receives it, tells the calls apart by the port Asterisk sends from, and every
``TELEPHONY_LIVE_CHUNK_S`` seconds hands the piece to the local model. The text appears on the operator's screen
through the data sync (``call_transcript``).

The port does not care where the call came from: the [SIM] calls and softphones today, the room's switchboard or the
operator's SIP trunk later. One worker holds the port at a time (an advisory lock), like the ARI events.

Loop ``call-transcripts`` (WORKER_LOOPS): the taps when TELEPHONY_LIVE_TRANSCRIPTION is on, and the drafts after the
calls always (transcript.drafts_once).
"""

import asyncio
import contextlib
import math
import struct
import time
import uuid
from dataclasses import dataclass, field
from datetime import UTC, datetime
from typing import Any

import structlog
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncEngine, AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.storage import get_store
from app.modules.ai.client import get_ai_client
from app.modules.telephony import transcript
from app.modules.telephony.ari import AriUnavailable, get_ari
from app.modules.telephony.domain import CallStatus, Source
from app.modules.telephony.models import Call

log = structlog.get_logger()

RATE = 16000
BYTES_PER_S = RATE * 2
LIVE_LOCK = 0x45485F4C495645  # "EH_LIVE"
# Pieces quieter than this (RMS of 16-bit samples) are silence: never sent to the model (it invents words on silence).
SILENCE_RMS = 120.0
TAP_RETRY_S = 30.0
TAP_MAX_TRIES = 3
TICK_S = 1.0
DRAFT_EVERY_S = 5.0


def rtp_payload(packet: bytes) -> bytes | None:
    """The payload of an RTP packet (RFC 3550): version 2, CSRC list, header extension and padding skipped."""
    if len(packet) < 12 or packet[0] >> 6 != 2:
        return None
    offset = 12 + 4 * (packet[0] & 0x0F)
    if packet[0] & 0x10:
        if len(packet) < offset + 4:
            return None
        offset += 4 + 4 * struct.unpack("!H", packet[offset + 2 : offset + 4])[0]
    end = len(packet)
    if packet[0] & 0x20 and end > offset:
        end -= packet[-1]
    return packet[offset:end] if end > offset else None


def to_little_endian(pcm: bytes) -> bytes:
    """slin16 over RTP is big-endian; WAV wants little-endian."""
    data = bytearray(pcm[: len(pcm) & ~1])
    data[0::2], data[1::2] = data[1::2], data[0::2]
    return bytes(data)


def rms(pcm_le: bytes) -> float:
    count = len(pcm_le) // 2
    if not count:
        return 0.0
    samples = struct.unpack(f"<{count}h", pcm_le[: count * 2])
    return math.sqrt(sum(s * s for s in samples) / count)


@dataclass
class Tap:
    call_id: uuid.UUID
    name: str
    buffer: bytearray = field(default_factory=bytearray)
    seq: int = 0
    offset_s: float = 0.0


class LivePort(asyncio.DatagramProtocol):
    """The UDP port Asterisk's ExternalMedia channels send to; one ``Tap`` per call, by Asterisk's source port."""

    def __init__(self, sessionmaker: async_sessionmaker[AsyncSession], chunk_s: float) -> None:
        self.sessionmaker = sessionmaker
        self.chunk_bytes = int(chunk_s * BYTES_PER_S)
        self.by_port: dict[int, Tap] = {}
        self.pending: set[asyncio.Task[None]] = set()

    def datagram_received(self, data: bytes, addr: tuple[str | Any, int]) -> None:
        tap = self.by_port.get(int(addr[1]))
        payload = rtp_payload(data) if tap else None
        if tap is None or payload is None:
            return
        tap.buffer += to_little_endian(payload)
        if len(tap.buffer) >= self.chunk_bytes:
            self.flush(tap)

    def flush(self, tap: Tap, *, last: bool = False) -> None:
        pcm, tap.buffer = bytes(tap.buffer), bytearray()
        seconds = len(pcm) / BYTES_PER_S
        seq, offset = tap.seq, tap.offset_s
        tap.seq, tap.offset_s = tap.seq + 1, tap.offset_s + seconds
        if seconds < (0.5 if last else 1.0) or rms(pcm) < SILENCE_RMS:
            return
        task = asyncio.create_task(self._piece(tap.call_id, seq, offset, seconds, pcm))
        self.pending.add(task)
        task.add_done_callback(self.pending.discard)

    async def _piece(self, call_id: uuid.UUID, seq: int, offset: float, seconds: float, pcm: bytes) -> None:
        try:
            result = await transcript.transcribe_piece(
                get_ai_client(), get_store(), transcript.wav_of(pcm, RATE), "audio/wav"
            )
            if result is None:
                return
            async with self.sessionmaker() as session, session.begin():
                call = await session.get(Call, call_id)
                if call is not None:
                    await transcript.add_segment(
                        session,
                        call,
                        seq=seq,
                        source="external_media",
                        offset_s=offset,
                        duration_s=seconds,
                        text=str(result.get("text") or ""),
                        language=result.get("language"),
                    )
        except Exception as exc:
            # A lost piece never stops the call's transcription; the recording's draft covers it after the call.
            log.warning("telephony.live_piece_failed", call_id=str(call_id), error=type(exc).__name__)


@dataclass
class Taps:
    port: LivePort
    active: dict[uuid.UUID, tuple[Tap, int | None]] = field(default_factory=dict)
    failed: dict[uuid.UUID, tuple[int, float]] = field(default_factory=dict)

    async def sync(self) -> None:
        """Start a tap on every answered call that has none, stop the taps of the calls that ended."""
        client, settings = get_ari(), get_settings()
        if client is None or not settings.telephony_live_host:
            return
        async with self.port.sessionmaker() as session:
            answered = {
                row[0]: row[1]
                for row in (
                    await session.execute(
                        select(Call.id, Call.channel_id).where(
                            Call.status == CallStatus.ANSWERED.value,
                            Call.ended_at.is_(None),
                            Call.source != Source.LINE.value,
                        )
                    )
                ).all()
            }
        for call_id in [c for c in self.active if c not in answered]:
            tap, port = self.active.pop(call_id)
            if port is not None:
                self.port.by_port.pop(port, None)
            self.port.flush(tap, last=True)
            with contextlib.suppress(AriUnavailable):
                await client.stop_tap(tap.name)
        now = time.monotonic()
        for call_id, channel in answered.items():
            tries, at = self.failed.get(call_id, (0, 0.0))
            if call_id in self.active or tries >= TAP_MAX_TRIES or now < at:
                continue
            tap = Tap(call_id=call_id, name=f"tap-{call_id.hex[:20]}")
            try:
                source = await client.start_tap(channel, tap.name, settings.telephony_live_host)
            except AriUnavailable as exc:
                self.failed[call_id] = (tries + 1, now + TAP_RETRY_S)
                log.warning("telephony.live_tap_failed", call_id=str(call_id), error=str(exc)[:120])
                with contextlib.suppress(AriUnavailable):
                    await client.stop_tap(tap.name)
                continue
            port = source[1] if source else None
            if port is None:
                log.warning("telephony.live_tap_no_port", call_id=str(call_id))
            else:
                self.port.by_port[port] = tap
            self.active[call_id] = (tap, port)
            async with self.port.sessionmaker() as session, session.begin():
                call = await session.get(Call, call_id)
                if call is not None:
                    await transcript.ensure(session, call)
        self.failed = {c: v for c, v in self.failed.items() if c in answered}

    async def close(self) -> None:
        client = get_ari()
        for tap, _ in self.active.values():
            self.port.flush(tap, last=True)
            if client is not None:
                with contextlib.suppress(AriUnavailable):
                    await client.stop_tap(tap.name)
        self.active.clear()
        if self.port.pending:
            await asyncio.gather(*self.port.pending, return_exceptions=True)


async def _drafts(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    try:
        await transcript.drafts_once(sessionmaker)
    except Exception:
        log.exception("telephony.transcript_drafts_failed")


async def _live(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    """Holds the audio port while this worker holds the lock; makes the drafts meanwhile."""
    settings = get_settings()
    engine: AsyncEngine = sessionmaker.kw["bind"]
    async with engine.connect() as raw:
        leader = await raw.execution_options(isolation_level="AUTOCOMMIT")
        if not await leader.scalar(text("SELECT pg_try_advisory_lock(:k)"), {"k": LIVE_LOCK}):
            await _drafts(sessionmaker)
            await asyncio.sleep(DRAFT_EVERY_S)
            return
        loop = asyncio.get_running_loop()
        transport, port = await loop.create_datagram_endpoint(
            lambda: LivePort(sessionmaker, settings.telephony_live_chunk_s),
            local_addr=("0.0.0.0", settings.telephony_live_port),  # noqa: S104 - the telephony network only
        )
        taps = Taps(port)
        log.info("telephony.live_port_open", port=settings.telephony_live_port)
        last_draft = 0.0
        try:
            while get_settings().telephony_live_transcription:
                await taps.sync()
                if time.monotonic() - last_draft >= DRAFT_EVERY_S:
                    await _drafts(sessionmaker)
                    last_draft = time.monotonic()
                await asyncio.sleep(TICK_S)
        finally:
            await taps.close()
            transport.close()
            await leader.execute(text("SELECT pg_advisory_unlock(:k)"), {"k": LIVE_LOCK})


async def call_transcripts_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            if get_settings().telephony_live_transcription and get_settings().telephony_live_host:
                await _live(sessionmaker)
            else:
                await _drafts(sessionmaker)
                await asyncio.sleep(DRAFT_EVERY_S)
        except asyncio.CancelledError:
            raise
        except Exception as exc:
            log.warning("telephony.live_failed", error=type(exc).__name__, at=datetime.now(UTC).isoformat())
            await asyncio.sleep(10)
