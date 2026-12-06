"""Call transcription (Yamen 2026-12-06, «تفريغ مكالمات 198»; telephony/transcript.py and live.py)."""

import asyncio
import struct
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.modules.reports.models import Media
from app.modules.telephony import live, transcript
from app.modules.telephony.ari import get_ari
from app.modules.telephony.models import CallTranscript
from tests.test_telephony import FakeAri, answered_call, call_row, destroyed, fake_ari  # noqa: F401

Staff = Callable[..., dict[str, str]]


def rtp(payload: bytes, seq: int = 1) -> bytes:
    return struct.pack("!BBHII", 0x80, 118, seq, seq * 320, 1234) + payload


def tone(seconds: float, amplitude: int = 4000) -> bytes:
    """Big-endian slin16 (what Asterisk sends): a square wave loud enough not to be silence."""
    n = int(seconds * live.RATE)
    return b"".join(struct.pack(">h", amplitude if (i // 20) % 2 else -amplitude) for i in range(n))


async def test_rtp_payload_and_byte_order() -> None:
    assert live.rtp_payload(b"\x00" * 12) is None  # version 0
    assert live.rtp_payload(rtp(b"\x01\x02\x03\x04")) == b"\x01\x02\x03\x04"
    # A CSRC and a header extension are skipped.
    packet = struct.pack("!BBHII", 0x91, 118, 1, 1, 1) + b"CSRC" + struct.pack("!HH", 0xBEDE, 1) + b"EXT!" + b"\xaa\xbb"
    assert live.rtp_payload(packet) == b"\xaa\xbb"
    assert live.to_little_endian(b"\x01\x02\x03\x04") == b"\x02\x01\x04\x03"
    assert live.rms(b"\x00\x00" * 100) == 0.0


async def test_desk_line_call_live_pieces_draft_review_and_approval(
    client: httpx.AsyncClient, staff: Staff, fake_ai: Any, fake_store: Any, session: AsyncSession
) -> None:
    operator = staff(["operator"])
    opened = await client.post("/api/v1/staff/calls/line", json={"caller_number": "+216 98 123 456"}, headers=operator)
    assert opened.status_code == 201, opened.text
    call_id = opened.json()["id"]
    assert opened.json()["source"] == "line" and opened.json()["status"] == "answered"
    assert opened.json()["caller_number"] == "+21698123456"

    url = f"/api/v1/staff/calls/{call_id}/transcript"
    fake_ai.transcript = {"text": "فما حريق في دار في حي النصر", "language": "ar"}
    piece = await client.post(
        f"{url}/audio", params={"seq": 0}, content=b"OggS-1", headers={**operator, "Content-Type": "audio/ogg"}
    )
    assert piece.status_code == 200, piece.text
    assert piece.json() == {"seq": 0, "text": "فما حريق في دار في حي النصر"}
    # The audio of the piece is never kept.
    assert fake_store.objects == {} and fake_store.deleted[-1].startswith("call-live/")
    fake_ai.transcript = {"text": "النهج متاع الجامع", "language": "ar"}
    await client.post(
        f"{url}/audio",
        params={"seq": 1, "offset_s": 6},
        content=b"OggS-2",
        headers={**operator, "Content-Type": "audio/ogg"},
    )
    # Another operator does not send audio into someone else's desk-line call.
    other = staff(["operator"])
    refused = await client.post(
        f"{url}/audio", params={"seq": 2}, content=b"x", headers={**other, "Content-Type": "audio/ogg"}
    )
    assert refused.status_code == 404

    live_view = (await client.get(url, headers=operator)).json()
    assert live_view["status"] == "live" and [s["seq"] for s in live_view["segments"]] == [0, 1]
    assert live_view["segments"][0]["source"] == "line_input"
    # Not editable while live.
    assert (await client.put(url, json={"text": "x"}, headers=operator)).json()["detail"] == "transcript_not_ready"

    ended = await client.post(f"/api/v1/staff/calls/{call_id}/line/end", headers=operator)
    assert ended.status_code == 200 and ended.json()["status"] == "ended"
    await session.execute(
        text("UPDATE telephony.call_transcript SET next_at = now() WHERE call_id = :c"), {"c": call_id}
    )
    await session.commit()
    await transcript.drafts_once(get_system_sessionmaker())
    draft = (await client.get(url, headers=operator)).json()
    assert draft["status"] == "draft" and draft["draft_source"] == "live"
    assert draft["text"] == "فما حريق في دار في حي النصر\nالنهج متاع الجامع"

    corrected = await client.put(url, json={"text": "حريق في دار، حي النصر، نهج الجامع"}, headers=operator)
    assert corrected.status_code == 200 and corrected.json()["text"] == "حريق في دار، حي النصر، نهج الجامع"
    for fmt, kind in (("csv", "text/csv"), ("xlsx", "spreadsheet"), ("pdf", "application/pdf")):
        exported = await client.get(f"{url}/export", params={"format": fmt}, headers=operator)
        assert exported.status_code == 200 and kind in exported.headers["content-type"], fmt
    approved = await client.post(f"{url}/approve", headers=operator)
    assert approved.status_code == 200 and approved.json()["status"] == "final"
    # Closed for every surface: the API and the database refuse a change.
    assert (await client.put(url, json={"text": "x"}, headers=operator)).json()["detail"] == "closed_record"
    assert (await client.post(f"{url}/approve", headers=operator)).status_code == 409
    with pytest.raises(Exception, match="closed"):
        await session.execute(
            text("SELECT set_config('ehimaya.scope', 'national', true)"),
        )
        await session.execute(
            text("UPDATE telephony.call_transcript SET text_enc = NULL WHERE call_id = :c"), {"c": call_id}
        )
    await session.rollback()


async def test_recorded_call_gets_its_draft_from_the_whole_recording(
    client: httpx.AsyncClient, staff: Staff, fake_ai: Any, session: AsyncSession
) -> None:
    operator = staff(["operator"])
    call = await answered_call(client, operator, session)
    await destroyed(call.channel_id)
    row = await call_row(session, call.channel_id)
    media = Media(
        kind="call_recording",
        object_key=f"calls/{call.id}.wav",
        sha256="0" * 64,
        bytes=10,
        content_type="audio/wav",
        verified_type="audio/wav",
        status="stored",
        stored_at=datetime.now(UTC),
    )
    session.add(media)
    await session.flush()
    await session.execute(
        text("UPDATE telephony.call SET recording_media_id = :m, recording_state = 'done' WHERE id = :c"),
        {"m": media.id, "c": row.id},
    )
    await session.commit()
    fake_ai.transcript = {"text": "Il y a le feu, venez vite.", "language": "fr"}
    await transcript.drafts_once(get_system_sessionmaker())
    draft = (await client.get(f"/api/v1/staff/calls/{row.id}/transcript", headers=operator)).json()
    assert draft["status"] == "draft" and draft["draft_source"] == "recording"
    assert draft["text"] == "Il y a le feu, venez vite." and draft["language"] == "fr"
    # The same text serves the report linked to the call (the pipeline skips a transcribed recording).
    await session.rollback()
    stored = await session.get(Media, media.id, populate_existing=True)
    assert stored is not None and stored.transcript == "Il y a le feu, venez vite."


async def test_audio_port_turns_rtp_into_live_pieces(
    client: httpx.AsyncClient, staff: Staff, fake_ai: Any, session: AsyncSession
) -> None:
    operator = staff(["operator"])
    call = await answered_call(client, operator, session)
    port = live.LivePort(get_system_sessionmaker(), chunk_s=2.0)
    tap = live.Tap(call_id=call.id, name="tap-test")
    port.by_port[40555] = tap
    fake_ai.transcript = {"text": "عندنا حادث مرور", "language": "ar"}
    audio = tone(2.0)
    for i in range(0, len(audio), 640):
        port.datagram_received(rtp(audio[i : i + 640], i // 640), ("10.0.0.5", 40555))
    # An unknown sender is ignored; silence is never sent to the model.
    port.datagram_received(rtp(audio[:640]), ("10.0.0.5", 1))
    port.by_port[40556] = live.Tap(call_id=call.id, name="tap-silent", seq=5)
    for i in range(0, 64000, 640):
        port.datagram_received(rtp(b"\x00" * 640, i), ("10.0.0.5", 40556))
    await asyncio.gather(*port.pending)
    row = await session.scalar(select(CallTranscript).where(CallTranscript.call_id == call.id))
    assert row is not None and row.status == "live"
    segments = await transcript.segments_of(session, row.id)
    assert [(s.seq, s.source, s.text) for s in segments] == [(0, "external_media", "عندنا حادث مرور")]
    assert segments[0].duration_s == 2.0


async def test_taps_follow_the_answered_calls(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession, monkeypatch: Any
) -> None:
    from app.core.config import get_settings

    monkeypatch.setattr(get_settings(), "telephony_live_host", "worker:40100")
    started: list[tuple[str, str]] = []
    stopped: list[str] = []

    async def start_tap(channel_id: str, tap: str, host: str) -> tuple[str, int]:
        started.append((channel_id, tap))
        return ("10.0.0.5", 41000 + len(started))

    async def stop_tap(tap: str) -> None:
        stopped.append(tap)

    fake = get_ari()
    assert isinstance(fake, FakeAri)
    monkeypatch.setattr(fake, "start_tap", start_tap, raising=False)
    monkeypatch.setattr(fake, "stop_tap", stop_tap, raising=False)
    operator = staff(["operator"])
    call = await answered_call(client, operator, session)
    # Only this test's call: the other answered calls of the database are ended first.
    await session.execute(
        text("UPDATE telephony.call SET ended_at = now(), status = 'ended' WHERE status = 'answered' AND id <> :c"),
        {"c": call.id},
    )
    await session.commit()
    taps = live.Taps(live.LivePort(get_system_sessionmaker(), chunk_s=6.0))
    await taps.sync()
    assert started == [(call.channel_id, f"tap-{call.id.hex[:20]}")]
    assert call.id in taps.active and 41001 in taps.port.by_port
    await taps.sync()
    assert len(started) == 1
    await destroyed(call.channel_id)
    await taps.sync()
    assert stopped == [f"tap-{call.id.hex[:20]}"] and taps.active == {} and taps.port.by_port == {}


async def test_transcript_follows_scope_and_roles(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = staff(["operator"], gouvernorat=11)
    opened = await client.post("/api/v1/staff/calls/line", json={}, headers=operator)
    call_id = opened.json()["id"]
    assert (await client.get(f"/api/v1/staff/calls/{call_id}/transcript", headers=operator)).status_code == 200
    outside = staff(["operator"], gouvernorat=61)
    assert (await client.get(f"/api/v1/staff/calls/{call_id}/transcript", headers=outside)).status_code == 404
    reader = staff(["auditor"], gouvernorat=11)
    assert (await client.get(f"/api/v1/staff/calls/{call_id}/transcript", headers=reader)).status_code == 403
    assert (await client.get(f"/api/v1/staff/calls/{uuid.uuid4()}/transcript", headers=operator)).status_code == 404
