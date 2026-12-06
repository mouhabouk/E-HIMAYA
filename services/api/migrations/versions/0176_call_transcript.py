"""Transcription of emergency calls (198 and the platform's own calls), live during the call and reviewed after it
(Yamen 2026-12-06: «تفريغ مكالمات 198 الهاتفية»).

``telephony.call_transcript``: one per call. ``live`` while pieces arrive, ``draft`` once the call ended (the whole
recording transcribed again by the local model, or the live pieces joined when there is no recording), ``final`` once
the operator reviewed and approved it: closed for every surface (closed/rules.py).

``telephony.call.source`` gains ``line``: a call answered on the room's desk phone, opened by the operator.

``telephony.call_transcript_segment``: the live pieces, a few seconds each, in order; ``source`` says where the audio
came from: ``external_media`` (an internal audio port of Asterisk, whatever the call's origin: SIM, softphone, SIP
trunk) or ``line_input`` (an audio input of the operator's computer: the handset adapter of the room's desk phone).

Revision ID: 0176_call_transcript
Revises: 0175_body_handover
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0176_call_transcript"
down_revision: str | None = "0175_body_handover"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE telephony.call DROP CONSTRAINT ck_call_source;
ALTER TABLE telephony.call ADD CONSTRAINT ck_call_source
    CHECK (source IN ('trunk', 'webrtc', 'sim', 'operator', 'line', 'unknown'));

CREATE TABLE telephony.call_transcript (
    id uuid PRIMARY KEY,
    call_id uuid NOT NULL UNIQUE REFERENCES telephony.call(id) ON DELETE CASCADE,
    status text NOT NULL DEFAULT 'live' CHECK (status IN ('live', 'draft', 'final')),
    text_enc bytea,
    draft_source text CHECK (draft_source IN ('recording', 'live')),
    language text,
    model text,
    attempts smallint NOT NULL DEFAULT 0,
    next_at timestamptz NOT NULL DEFAULT now(),
    edited_by text,
    edited_at timestamptz,
    approved_by text,
    approved_at timestamptz,
    created_at timestamptz NOT NULL DEFAULT now(),
    updated_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX call_transcript_pending ON telephony.call_transcript (next_at) WHERE status = 'live';

CREATE TABLE telephony.call_transcript_segment (
    id bigserial PRIMARY KEY,
    transcript_id uuid NOT NULL REFERENCES telephony.call_transcript(id) ON DELETE CASCADE,
    seq integer NOT NULL CHECK (seq >= 0),
    source text NOT NULL CHECK (source IN ('external_media', 'line_input')),
    offset_s real NOT NULL DEFAULT 0,
    duration_s real NOT NULL DEFAULT 0,
    text_enc bytea,
    language text,
    created_at timestamptz NOT NULL DEFAULT now(),
    UNIQUE (transcript_id, seq)
);
"""

DOWNGRADE = """
DROP TABLE IF EXISTS telephony.call_transcript_segment;
DROP TABLE IF EXISTS telephony.call_transcript;
DELETE FROM telephony.call WHERE source = 'line';
ALTER TABLE telephony.call DROP CONSTRAINT ck_call_source;
ALTER TABLE telephony.call ADD CONSTRAINT ck_call_source
    CHECK (source IN ('trunk', 'webrtc', 'sim', 'operator', 'unknown'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
