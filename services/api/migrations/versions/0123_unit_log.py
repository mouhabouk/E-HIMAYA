"""Unit activity log, OS12 (Yamen 2026-11-17; additions/31-unit-log, docs/phase-os12/design-os12.md).

* ``ops.unit_log``: one row per unit and intervention, created at the first reminder, line or confirmation. The sheet
  itself is read from the mission (steps, timeline, situation reports, crew check, record); the row keeps the room's
  reminder and the leader's confirmation: when, by whom, from which phone, the drawn signature, the frozen sheet and
  its SHA-256 digest.
* ``ops.unit_log_line``: what the leader adds from the staff app (a line, a correction under an automatic line, an
  addendum after the confirmation), kept once by the phone's client id.

Row level security: a log and its lines are seen with their intervention.

Revision ID: 0123_unit_log
Revises: 0122_field_survey
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0123_unit_log"
down_revision: str | None = "0122_field_survey"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_KINDS = (
    "('water_fuel', 'crew_change', 'injury', 'equipment', 'coordination', 'rest', 'other', 'correction')"
)

UPGRADE = f"""
CREATE TABLE ops.unit_log (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    incident_id       uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    unit_id           uuid NOT NULL REFERENCES ops.unit(id),
    reminded_at       timestamptz,
    reminded_by_name  text,
    confirmed_at      timestamptz,
    confirmed_by      text,
    confirmed_by_name text,
    device_id         uuid REFERENCES ops.staff_device(id),
    signature         text CHECK (char_length(signature) <= 20000),
    digest            text CHECK (digest ~ '^[0-9a-f]{{64}}$'),
    snapshot          jsonb,
    created_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (incident_id, unit_id),
    CONSTRAINT ck_unit_log_confirmed CHECK (
        (confirmed_at IS NULL) = (digest IS NULL) AND (confirmed_at IS NULL) = (snapshot IS NULL))
);

CREATE TABLE ops.unit_log_line (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    log_id        uuid NOT NULL REFERENCES ops.unit_log(id) ON DELETE CASCADE,
    client_id     uuid NOT NULL UNIQUE,
    at            timestamptz NOT NULL,
    kind          text NOT NULL CHECK (kind IN {_KINDS}),
    text          text CHECK (char_length(text) <= 500),
    about         text[] NOT NULL DEFAULT '{{}}' CHECK (cardinality(about) <= 8),
    corrects      text CHECK (char_length(corrects) <= 80),
    after_confirm boolean NOT NULL DEFAULT false,
    author        text NOT NULL,
    author_name   text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_unit_log_line_correction CHECK (kind <> 'correction' OR corrects IS NOT NULL)
);
CREATE INDEX ix_unit_log_line_log ON ops.unit_log_line (log_id, at);

ALTER TABLE ops.unit_log ENABLE ROW LEVEL SECURITY;
CREATE POLICY unit_log_all ON ops.unit_log
    USING (EXISTS (SELECT 1 FROM ops.incident i WHERE i.id = incident_id))
    WITH CHECK (ehimaya.scope() <> 'none');
ALTER TABLE ops.unit_log_line ENABLE ROW LEVEL SECURITY;
CREATE POLICY unit_log_line_all ON ops.unit_log_line
    USING (EXISTS (SELECT 1 FROM ops.unit_log l WHERE l.id = log_id))
    WITH CHECK (ehimaya.scope() <> 'none');

SELECT audit.journal_attach('ops.unit_log', false);
SELECT audit.journal_attach('ops.unit_log_line', false);
"""

DOWNGRADE = """
DROP TABLE ops.unit_log_line;
DROP TABLE ops.unit_log;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
