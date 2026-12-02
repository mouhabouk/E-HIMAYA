"""Crisis management, first step (Yamen 2026-12-02): «لا وجود لأي لجنة أن تتدخل في المنظومة إلا بعد تفعيل نظام إدارة
الأزمة، وأي تعليمات من أي لجنة أو جهة تدوّن يدويًا من قبل عون القاعة»; «رئيس القاعة ... هو الجهة الوحيدة المخوّلة
لتفعيل إدارة الأزمة»; «إذا اختار مدير قاعة العمليات حادثًا حسب الرقم الأولي يصبح إذًا أزمة وطنية».

* ``crisis.command_activation``: the head of the central room turns an intervention into a national crisis, with the
  reference and date of the leadership's instructions; ended by him, or with the intervention's closing. Once ended,
  it is closed for every surface.
* ``ops.incoming_instruction``: an instruction a committee or a body gave the room (by phone, radio, fax...), written
  down by the room agent with its source, who gave it, the channel, the time, the text, and whether it was read back
  to its giver. Never deleted: archived with its reason, and an archived one is closed.

Revision ID: 0147_crisis_command
Revises: 0146_fuel_cards
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0147_crisis_command"
down_revision: str | None = "0146_fuel_cards"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_INCIDENT = "EXISTS (SELECT 1 FROM ops.incident i WHERE i.id = incident_id)"

UPGRADE = f"""
CREATE TABLE crisis.command_activation (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id       uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    reference         text NOT NULL CHECK (char_length(reference) BETWEEN 2 AND 200),
    reference_date    date NOT NULL,
    note              text CHECK (char_length(note) <= 1000),
    state             text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'ended')),
    activated_by      text NOT NULL,
    activated_by_name text,
    activated_at      timestamptz NOT NULL DEFAULT now(),
    ended_by          text,
    ended_by_name     text,
    ended_at          timestamptz,
    end_reason        text CHECK (char_length(end_reason) <= 500),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    CHECK ((state = 'ended') = (ended_at IS NOT NULL))
);
CREATE UNIQUE INDEX command_activation_one_active ON crisis.command_activation (incident_id) WHERE state = 'active';
CREATE INDEX command_activation_state ON crisis.command_activation (state, activated_at DESC);

-- A national crisis is known to every room (the committees' permissions follow it); only the national scope writes.
ALTER TABLE crisis.command_activation ENABLE ROW LEVEL SECURITY;
CREATE POLICY command_activation_read ON crisis.command_activation FOR SELECT USING (ehimaya.scope() <> 'none');
CREATE POLICY command_activation_write ON crisis.command_activation FOR ALL
    USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());

CREATE TABLE ops.incoming_instruction (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id       uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    source_kind       text NOT NULL CHECK (source_kind IN (
                          'local_committee', 'regional_committee', 'central_committee', 'governor', 'minister',
                          'body', 'other')),
    source_name       text CHECK (char_length(source_name) <= 200),
    given_by          text NOT NULL CHECK (char_length(given_by) BETWEEN 2 AND 200),
    channel           text NOT NULL CHECK (channel IN ('phone', 'radio', 'fax', 'message', 'in_person')),
    received_at       timestamptz NOT NULL,
    body              text NOT NULL CHECK (char_length(body) BETWEEN 2 AND 4000),
    read_back         boolean NOT NULL DEFAULT false,
    state             text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'archived')),
    archive_reason    text CHECK (char_length(archive_reason) <= 300),
    recorded_by       text NOT NULL,
    recorded_by_name  text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_by        text,
    updated_by_name   text,
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX incoming_instruction_incident ON ops.incoming_instruction (incident_id, received_at DESC);

ALTER TABLE ops.incoming_instruction ENABLE ROW LEVEL SECURITY;
CREATE POLICY incoming_instruction_all ON ops.incoming_instruction
    USING ({_INCIDENT}) WITH CHECK (ehimaya.scope() <> 'none');
"""

DOWNGRADE = """
DROP TABLE ops.incoming_instruction;
DROP TABLE crisis.command_activation;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
