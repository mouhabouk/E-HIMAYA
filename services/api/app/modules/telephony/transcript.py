"""Transcription of emergency calls (Yamen 2026-12-06, «تفريغ مكالمات 198 الهاتفية»; migration 0175).

198 belongs to a telecom operator, not to Civil Protection: the platform transcribes whatever audio reaches it, so the
transcription does not depend on where the call came from. Two live sources, one text:

* ``external_media``: an internal audio port of the worker (``live.py``). Asterisk sends a copy of every answered
  call's audio (ExternalMedia), whatever its origin: the [SIM] calls and softphones today, the room's switchboard
  (SIPREC) or the operator's SIP trunk later, with no change here.
* ``line_input``: an audio input of the operator's computer, for the room's desk phone (a handset recording adapter on
  USB). The operator opens a «desk-line call» from the calls page (``POST /calls/line``); the dashboard sends a few
  seconds of audio at a time (``POST /calls/{id}/transcript/audio``).

After the call (``drafts_once``, loop ``call-transcripts``): the whole recording is transcribed again by the local
model (better than the pieces: the whole context), or the live pieces are joined when there is no recording. The
operator reviews and corrects the draft, then approves it: ``final`` is closed for every surface (closed/rules.py).

Nothing leaves the platform: the local model (faster-whisper, services/ai), the audio of a live piece deleted at once
(``voice.run_transcription``), the texts encrypted at rest.
"""

import io
import uuid
import wave
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import ratelimit, table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.core.storage import ObjectStore, get_store
from app.modules.ai.client import AiClient, AiRejected, AiUnavailable, get_ai_client
from app.modules.audit import service as audit
from app.modules.audit.service import actor_of
from app.modules.decision import voice
from app.modules.reports.models import Media
from app.modules.telephony import schemas, service
from app.modules.telephony.domain import CALL_ROLES, CallStatus, Direction, Source
from app.modules.telephony.models import Call, CallTranscript, CallTranscriptSegment

log = structlog.get_logger()
router = APIRouter(prefix="/api/v1/staff", tags=["staff", "telephony"])
Caller = Annotated[Principal, Depends(require_roles(*CALL_ROLES))]
Session = Annotated[AsyncSession, Depends(get_session)]

MAX_TEXT = 20000
MAX_PIECE_BYTES = 2 * 1024 * 1024
# The last piece of a desk-line call may arrive a little after the operator ended it.
LATE_PIECE = timedelta(seconds=90)
PIECES_PER_HOUR = 1200
DRAFT_MAX_ATTEMPTS = 5
# A recording still being ingested: wait for it before falling back to the live pieces.
RECORDING_WAIT = timedelta(minutes=10)
# Calls ended before this long are not picked up for a first draft (no backfill of the history).
DRAFT_HORIZON = timedelta(days=2)

# The words of an emergency call, so the model spells them right (Tunisian Derja, Arabic, French).
PROMPTS = {
    "ar": (
        "مكالمة طوارئ للحماية المدنية بتونس: حريق، دخان، حادث مرور، كرهبة، شاحنة، مصاب، مجروح، طاح، غرق، فيضان، "
        "تسرّب غاز، العنوان، الولاية، المعتمدية، النهج، قدّام، بحذا، ابعثولنا إسعاف، الحماية."
    ),
    "fr": (
        "Appel d'urgence à la Protection civile tunisienne : incendie, fumée, accident, blessé, noyade, inondation, "
        "fuite de gaz, adresse, gouvernorat, délégation, rue, envoyez une ambulance."
    ),
}


class SegmentOut(BaseModel):
    seq: int
    source: str
    offset_s: float
    duration_s: float
    text: str
    language: str | None


class TranscriptOut(BaseModel):
    call_id: uuid.UUID
    # none (nothing yet) | live | draft | final
    status: str
    text: str | None
    draft_source: str | None
    language: str | None
    model: str | None
    edited_at: datetime | None
    approved_by: str | None
    approved_at: datetime | None
    segments: list[SegmentOut]


class TranscriptIn(BaseModel):
    text: str = Field(max_length=MAX_TEXT)


class LineCallIn(BaseModel):
    # The caller's number when the desk phone shows it (kept like the other calls: encrypted, blind index).
    caller_number: str | None = Field(default=None, max_length=32)


class PieceOut(BaseModel):
    seq: int
    text: str


# ---------------------------------------------------------------- shared


def wav_of(pcm: bytes, rate: int = 16000) -> bytes:
    """Mono 16-bit little-endian PCM as a WAV file."""
    out = io.BytesIO()
    with wave.open(out, "wb") as w:
        w.setnchannels(1)
        w.setsampwidth(2)
        w.setframerate(rate)
        w.writeframes(pcm)
    return out.getvalue()


async def ensure(session: AsyncSession, call: Call) -> CallTranscript:
    row = await session.scalar(select(CallTranscript).where(CallTranscript.call_id == call.id).with_for_update())
    if row is None:
        row = CallTranscript(id=uuid.uuid4(), call_id=call.id, status="live")
        session.add(row)
        await session.flush()
    return row


async def add_segment(
    session: AsyncSession,
    call: Call,
    *,
    seq: int,
    source: str,
    offset_s: float,
    duration_s: float,
    text: str,
    language: str | None,
) -> CallTranscriptSegment | None:
    """One live piece; None when the transcript is no longer live (the call's draft is made) or the piece is known."""
    row = await ensure(session, call)
    if row.status != "live":
        return None
    known = await session.scalar(
        select(CallTranscriptSegment.id).where(
            CallTranscriptSegment.transcript_id == row.id, CallTranscriptSegment.seq == seq
        )
    )
    if known is not None:
        return None
    segment = CallTranscriptSegment(
        transcript_id=row.id,
        seq=seq,
        source=source,
        offset_s=round(offset_s, 1),
        duration_s=round(duration_s, 1),
        text=text.strip()[:2000],
        language=language if language in ("ar", "fr", "en") else None,
    )
    session.add(segment)
    row.updated_at = datetime.now(UTC)
    await session.flush()
    return segment


async def transcribe_piece(
    client: AiClient | None, store: ObjectStore, audio: bytes, content_type: str
) -> dict[str, Any] | None:
    """A few seconds of a call on the local model; None when nothing was heard (silence, noise)."""
    try:
        return await voice.run_transcription(client, store, audio, content_type, None, PROMPTS["ar"], "call-live")
    except HTTPException as exc:
        if exc.detail in ("nothing_heard", "audio_undecodable"):
            return None
        raise


async def segments_of(session: AsyncSession, transcript_id: uuid.UUID) -> list[CallTranscriptSegment]:
    return list(
        await session.scalars(
            select(CallTranscriptSegment)
            .where(CallTranscriptSegment.transcript_id == transcript_id)
            .order_by(CallTranscriptSegment.seq)
        )
    )


def joined(segments: list[CallTranscriptSegment]) -> str:
    return "\n".join(s.text for s in segments if s.text).strip()


# ---------------------------------------------------------------- after the call


async def _draft(session: AsyncSession, client: AiClient | None, store: ObjectStore, row: CallTranscript) -> None:
    call = await session.get(Call, row.call_id)
    if call is None or call.ended_at is None:
        row.next_at = datetime.now(UTC) + timedelta(seconds=30)
        return
    now = datetime.now(UTC)
    media = await session.get(Media, call.recording_media_id) if call.recording_media_id else None
    if media is None and call.recording_state == "pending" and now - call.ended_at < RECORDING_WAIT:
        row.next_at = now + timedelta(seconds=20)
        return
    text, language, model, source = None, None, None, "live"
    if media is not None and media.status == "stored":
        if media.transcript:
            text, language, source = media.transcript, (media.analysis or {}).get("language"), "recording"
        elif client is not None:
            try:
                result = await client.transcribe(
                    store.presign_get(media.object_key, expires_s=1800, internal=True), prompt=PROMPTS["ar"]
                )
                text = str(result.get("text") or "").strip()
                language, model, source = result.get("language"), str(result.get("model") or "whisper"), "recording"
                # The same text serves the report the call is linked to (ai/pipeline skips a transcribed media).
                media.transcript = text or None
            except (AiUnavailable, AiRejected) as exc:
                row.attempts += 1
                if row.attempts < DRAFT_MAX_ATTEMPTS:
                    row.next_at = now + timedelta(seconds=min(30 * 2**row.attempts, 900))
                    log.warning("telephony.transcript_retry", call_id=str(call.id), error=type(exc).__name__)
                    return
    if source == "live":
        text = joined(await segments_of(session, row.id))
    row.text = (text or "")[:MAX_TEXT]
    row.draft_source, row.status = source, "draft"
    row.language = language if language in ("ar", "fr", "en") else row.language
    row.model = model or row.model
    row.updated_at = now


async def drafts_once(sessionmaker: async_sessionmaker[AsyncSession]) -> int:
    """Ended calls: a transcript to draft (its live pieces, or a recording that arrived). Returns how many."""
    now = datetime.now(UTC)
    async with sessionmaker() as session, session.begin():
        # A recorded call with no live transcription gets its transcript after the call too.
        recorded = list(
            await session.scalars(
                select(Call)
                .where(
                    Call.recording_state == "done",
                    Call.ended_at > now - DRAFT_HORIZON,
                    ~select(CallTranscript.id).where(CallTranscript.call_id == Call.id).exists(),
                )
                .limit(20)
            )
        )
        for call in recorded:
            session.add(CallTranscript(id=uuid.uuid4(), call_id=call.id, status="live"))
    done = 0
    client, store = get_ai_client(), get_store()
    for _ in range(20):
        async with sessionmaker() as session, session.begin():
            row = await session.scalar(
                select(CallTranscript)
                .join(Call, Call.id == CallTranscript.call_id)
                .where(
                    CallTranscript.status == "live", CallTranscript.next_at <= func.now(), Call.ended_at.is_not(None)
                )
                .order_by(CallTranscript.next_at)
                .limit(1)
                .with_for_update(of=CallTranscript, skip_locked=True)
            )
            if row is None:
                break
            await _draft(session, client, store, row)
            done += row.status == "draft"
    return done


# ---------------------------------------------------------------- endpoints


def _out(call: Call, row: CallTranscript | None, segments: list[CallTranscriptSegment]) -> TranscriptOut:
    return TranscriptOut(
        call_id=call.id,
        status=row.status if row else "none",
        text=row.text if row else None,
        draft_source=row.draft_source if row else None,
        language=row.language if row else None,
        model=row.model if row else None,
        edited_at=row.edited_at if row else None,
        approved_by=row.approved_by if row else None,
        approved_at=row.approved_at if row else None,
        segments=[
            SegmentOut(
                seq=s.seq,
                source=s.source,
                offset_s=s.offset_s,
                duration_s=s.duration_s,
                text=s.text or "",
                language=s.language,
            )
            for s in segments
        ],
    )


async def _load(
    session: AsyncSession, principal: Principal, call_id: uuid.UUID, *, lock: bool = False
) -> tuple[Call, CallTranscript | None]:
    call, _ = await service.visible_call(session, principal, call_id)
    query = select(CallTranscript).where(CallTranscript.call_id == call.id)
    if lock:
        query = query.with_for_update()
    return call, await session.scalar(query)


@router.get("/calls/{call_id}/transcript", response_model=TranscriptOut)
async def read(principal: Caller, session: Session, call_id: uuid.UUID) -> TranscriptOut:
    """The call's text: the live pieces while it lasts, the draft or the approved text after it. A read after the
    call is audited (personal data); the reads of the live view are not, they repeat every few seconds."""
    call, row = await _load(session, principal, call_id)
    segments = await segments_of(session, row.id) if row else []
    if row is not None and row.status != "live":
        await audit.record(session, actor=actor_of(principal), action="call.transcript.read", target=f"call:{call.id}")
        await session.commit()
    return _out(call, row, segments)


@router.put("/calls/{call_id}/transcript", response_model=TranscriptOut)
async def edit(principal: Caller, session: Session, call_id: uuid.UUID, body: TranscriptIn) -> TranscriptOut:
    """The operator corrects the draft (after the call). An approved text is closed: 409 closed_record."""
    call, row = await _load(session, principal, call_id, lock=True)
    if row is None or row.status == "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "transcript_not_ready")
    if row.status == "final":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    now = datetime.now(UTC)
    row.text, row.edited_by, row.edited_at, row.updated_at = body.text.strip(), actor_of(principal), now, now
    await audit.record(
        session,
        actor=actor_of(principal),
        action="call.transcript.edit",
        target=f"call:{call.id}",
        details={"chars": len(row.text)},
    )
    out = _out(call, row, await segments_of(session, row.id))
    await session.commit()
    return out


@router.post("/calls/{call_id}/transcript/approve", response_model=TranscriptOut)
async def approve(principal: Caller, session: Session, call_id: uuid.UUID) -> TranscriptOut:
    """The reviewed text becomes the call's record: closed for every surface."""
    call, row = await _load(session, principal, call_id, lock=True)
    if row is None or row.status == "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "transcript_not_ready")
    if row.status == "final":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    if not (row.text or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "transcript_empty")
    now = datetime.now(UTC)
    row.status, row.approved_by, row.approved_at, row.updated_at = "final", actor_of(principal), now, now
    await audit.record(session, actor=actor_of(principal), action="call.transcript.approve", target=f"call:{call.id}")
    out = _out(call, row, await segments_of(session, row.id))
    await session.commit()
    return out


@router.get("/calls/{call_id}/transcript/export")
async def export(
    principal: Caller, session: Session, call_id: uuid.UUID, format: table_export.Format = "pdf"
) -> Response:
    """The call's text in CSV, Excel or PDF: the reviewed text, then the live pieces in order."""
    call, row = await _load(session, principal, call_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    segments = await segments_of(session, row.id)
    states = {"live": "مباشر", "draft": "مسودة", "final": "معتمد"}
    sources = {"external_media": "منفذ الصوت", "line_input": "الخط القار"}
    book = table_export.Book(
        "تفريغ المكالمة",
        [
            table_export.Sheet(
                "النص",
                ["الحالة", "المصدر", "النص"],
                [
                    [
                        states.get(row.status, row.status),
                        "التسجيل الكامل" if row.draft_source == "recording" else "القطع المباشرة",
                        row.text or "",
                    ]
                ],
            ),
            table_export.Sheet(
                "القطع المباشرة",
                ["الترتيب", "الثانية", "المدة", "المصدر", "النص"],
                [
                    [s.seq + 1, s.offset_s, s.duration_s, sources.get(s.source, s.source), s.text or ""]
                    for s in segments
                ],
            ),
        ],
        subtitle=f"{call.started_at.astimezone(UTC):%Y-%m-%d %H:%M} UTC",
    )
    await audit.record(
        session,
        actor=actor_of(principal),
        action="call.transcript.export",
        target=f"call:{call.id}",
        details={"format": format},
    )
    await session.commit()
    return table_export.respond(book, format, f"call-transcript-{call.id}")


# ---------------------------------------------------------------- the desk phone (an audio input of the computer)


@router.post("/calls/line", response_model=schemas.CallOut, status_code=status.HTTP_201_CREATED)
async def open_line_call(principal: Caller, session: Session, body: LineCallIn) -> schemas.CallOut:
    """A call answered on the room's desk phone: its record, taken by the operator, transcribed from the computer's
    audio input (the handset adapter)."""
    from app.modules.telephony.domain import caller_index, normalize_caller

    await ratelimit.enforce(f"tel-line:{principal.subject}", 120, 3600)
    now = datetime.now(UTC)
    number = normalize_caller(body.caller_number)
    call = Call(
        id=uuid.uuid4(),
        channel_id=f"line-{uuid.uuid4().hex[:24]}",
        direction=Direction.INBOUND.value,
        source=Source.LINE.value,
        caller_number=number,
        caller_hash=caller_index(number) if number else None,
        started_at=now,
        answered_at=now,
        operator_user_id=principal.subject,
        gouvernorat_code=principal.gouvernorat_code,
        status=CallStatus.ANSWERED.value,
        recording_state="none",
        created_by=principal.subject,
    )
    session.add(call)
    await session.flush()
    session.add(CallTranscript(id=uuid.uuid4(), call_id=call.id, status="live"))
    await audit.record(session, actor=actor_of(principal), action="call.line.open", target=f"call:{call.id}")
    await service.emit_call(session, "call.answered", call)
    out = service.call_out(call, None)
    await session.commit()
    return out


@router.post("/calls/{call_id}/line/end", response_model=schemas.CallOut)
async def end_line_call(principal: Caller, session: Session, call_id: uuid.UUID) -> schemas.CallOut:
    call, code = await service.visible_call(session, principal, call_id, lock=True)
    if call.source != Source.LINE or call.operator_user_id != principal.subject:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if call.ended_at is None:
        await service.end_call(session, call, datetime.now(UTC))
        # The draft waits for the last piece the dashboard may still be sending.
        row = await ensure(session, call)
        row.next_at = datetime.now(UTC) + timedelta(seconds=15)
        await audit.record(session, actor=actor_of(principal), action="call.line.end", target=f"call:{call.id}")
    out = service.call_out(call, code)
    await session.commit()
    return out


@router.post(
    "/calls/{call_id}/transcript/audio",
    response_model=PieceOut | None,
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {t: {"schema": {"type": "string", "format": "binary"}} for t in sorted(voice.VOICE_TYPES)},
        }
    },
)
async def line_piece(
    principal: Caller,
    session: Session,
    request: Request,
    call_id: uuid.UUID,
    seq: Annotated[int, Query(ge=0, le=100000)],
    offset_s: Annotated[float, Query(ge=0, le=86400)] = 0.0,
) -> PieceOut | None:
    """A few seconds of a desk-line call from the operator's audio input: the text of the piece (null when nothing
    was heard). The audio is deleted at once."""
    call, _ = await service.visible_call(session, principal, call_id)
    if call.source != Source.LINE or call.operator_user_id != principal.subject:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if call.ended_at is not None and datetime.now(UTC) - call.ended_at > LATE_PIECE:
        raise HTTPException(status.HTTP_409_CONFLICT, "call_ended")
    await ratelimit.enforce(f"tel-piece:{principal.subject}", PIECES_PER_HOUR, 3600)
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > MAX_PIECE_BYTES:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "media_too_large")
        chunks.append(chunk)
    content_type = (request.headers.get("content-type") or "").split(";")[0].strip().lower()
    # The model runs outside any transaction (seconds on a CPU).
    await session.commit()
    result = await transcribe_piece(get_ai_client(), get_store(), b"".join(chunks), content_type)
    if result is None:
        return None
    text = str(result.get("text") or "").strip()
    fresh = await session.get(Call, call_id, populate_existing=True)
    assert fresh is not None
    segment = await add_segment(
        session,
        fresh,
        seq=seq,
        source="line_input",
        offset_s=offset_s,
        duration_s=float(result.get("duration_s") or 0.0),
        text=text,
        language=result.get("language"),
    )
    await session.commit()
    return PieceOut(seq=seq, text=segment.text or "" if segment else text)
