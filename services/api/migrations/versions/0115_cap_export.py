"""OS1: the alerts also as OASIS CAP 1.2 XML (Yamen 2026-11-15, docs/phase-os1/design-os1.md).

* ``notify.message`` gains the three CAP fields the editor may fill (``cap_urgency``, ``cap_certainty``,
  ``cap_response``; left empty, the builder proposes them from the hazard) and ``instruction``: what the people should
  do, per language (``{"ar": ..., "fr": ..., "en": ...}``).
* ``notify.cap_alert``: every CAP message built, kept as it was sent (never rewritten): a geographic alert on its
  publication (``Alert``) and its cancellation (``Cancel``), a beach alert when it opens (``Alert``, or ``Update`` when
  the same beach rises to red the same day). The identifier is the one the XML carries.
* ``notify.cap_partner``: a partner (the weather institute, the broadcaster) that reads the feed with its own key while
  the public feed is closed. Only the SHA-256 of the key is kept, with its last four characters.

Nothing is built while ``alerts.cap`` (the system administrator's setting) is off, which is its default.

Revision ID: 0115_cap_export
Revises: 0114_person_family_labels
Create Date: 2026-11-15
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0115_cap_export"
down_revision: str | None = "0114_person_family_labels"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE notify.message
    ADD COLUMN cap_urgency   text CHECK (cap_urgency IN ('Immediate', 'Expected', 'Future')),
    ADD COLUMN cap_certainty text CHECK (cap_certainty IN ('Observed', 'Likely', 'Possible')),
    ADD COLUMN cap_response  text CHECK (cap_response IN
        ('Shelter', 'Evacuate', 'Prepare', 'Execute', 'Avoid', 'Monitor', 'Assess', 'None')),
    ADD COLUMN instruction   jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(instruction) = 'object');

CREATE TABLE notify.cap_alert (
    identifier        text PRIMARY KEY CHECK (char_length(identifier) BETWEEN 10 AND 120),
    source            text NOT NULL CHECK (source IN ('message', 'coastal')),
    message_id        uuid REFERENCES notify.message(id) ON DELETE CASCADE,
    coastal_alert_id  uuid REFERENCES coastal.alert(id) ON DELETE CASCADE,
    msg_type          text NOT NULL CHECK (msg_type IN ('Alert', 'Update', 'Cancel')),
    status            text NOT NULL CHECK (status IN ('Actual', 'Test')),
    sent              timestamptz NOT NULL,
    expires           timestamptz NOT NULL,
    headline          text NOT NULL,
    xml               text NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_cap_alert_source CHECK (
        (source = 'message' AND message_id IS NOT NULL AND coastal_alert_id IS NULL)
        OR (source = 'coastal' AND coastal_alert_id IS NOT NULL AND message_id IS NULL))
);
CREATE INDEX ix_cap_alert_message ON notify.cap_alert (message_id, sent) WHERE message_id IS NOT NULL;
CREATE INDEX ix_cap_alert_coastal ON notify.cap_alert (coastal_alert_id) WHERE coastal_alert_id IS NOT NULL;
CREATE INDEX ix_cap_alert_feed ON notify.cap_alert (expires DESC, sent DESC);

CREATE TABLE notify.cap_partner (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name             text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 120),
    key_hash         bytea NOT NULL UNIQUE,
    key_last4        text NOT NULL CHECK (char_length(key_last4) = 4),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    revoked_at       timestamptz,
    revoked_by_name  text,
    last_read_at     timestamptz
);

-- The change journal (migration 0097), like every table of its schema.
SELECT audit.journal_attach('notify.cap_alert'::regclass, false);
SELECT audit.journal_attach('notify.cap_partner'::regclass, false);
"""

DOWNGRADE = """
DROP TABLE IF EXISTS notify.cap_partner;
DROP TABLE IF EXISTS notify.cap_alert;
ALTER TABLE notify.message
    DROP COLUMN IF EXISTS instruction,
    DROP COLUMN IF EXISTS cap_response,
    DROP COLUMN IF EXISTS cap_certainty,
    DROP COLUMN IF EXISTS cap_urgency;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
