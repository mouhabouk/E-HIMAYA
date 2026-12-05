"""A fourth alert severity and the update of a published alert (reports 15-21, report 19, إ4; approved by Yamen
2026-12-05).

* ``notify.message.severity`` accepts ``extreme`` («قصوى», CAP ``Extreme``) above ``high``.
* ``notify.message_revision``: each update of a published alert keeps the version it replaced (its title, text,
  instruction, severity and expiry), with who updated it, when and why. The update itself goes out as a CAP ``Update``
  that references the earlier messages, and as a push to the phones that received the alert.
* ``notify.dispatch.purpose`` accepts ``update`` (one row per channel, reset at each update).

Revision ID: 0169_alert_revisions
Revises: 0168_international_bodies
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0169_alert_revisions"
down_revision: str | None = "0168_international_bodies"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE notify.message DROP CONSTRAINT message_severity_check;
ALTER TABLE notify.message ADD CONSTRAINT message_severity_check
    CHECK (severity IN ('extreme', 'high', 'medium', 'low'));
ALTER TABLE notify.dispatch DROP CONSTRAINT dispatch_purpose_check;
ALTER TABLE notify.dispatch ADD CONSTRAINT dispatch_purpose_check CHECK (purpose IN ('publish', 'cancel', 'update'));
CREATE TABLE notify.message_revision (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    message_id      uuid NOT NULL REFERENCES notify.message(id) ON DELETE CASCADE,
    version         integer NOT NULL,
    title           jsonb NOT NULL,
    body            jsonb NOT NULL,
    instruction     jsonb NOT NULL DEFAULT '{}',
    severity        text NOT NULL CHECK (severity IN ('extreme', 'high', 'medium', 'low')),
    expires_at      timestamptz NOT NULL,
    reason          text NOT NULL CHECK (char_length(reason) BETWEEN 5 AND 500),
    revised_by      text NOT NULL,
    revised_by_name text,
    revised_at      timestamptz NOT NULL DEFAULT now(),
    UNIQUE (message_id, version)
);
CREATE INDEX ix_message_revision_message ON notify.message_revision (message_id, revised_at);
"""

DOWNGRADE = """
DROP TABLE notify.message_revision;
DELETE FROM notify.dispatch WHERE purpose = 'update';
ALTER TABLE notify.dispatch DROP CONSTRAINT dispatch_purpose_check;
ALTER TABLE notify.dispatch ADD CONSTRAINT dispatch_purpose_check CHECK (purpose IN ('publish', 'cancel'));
UPDATE notify.message SET severity = 'high' WHERE severity = 'extreme';
ALTER TABLE notify.message DROP CONSTRAINT message_severity_check;
ALTER TABLE notify.message ADD CONSTRAINT message_severity_check CHECK (severity IN ('high', 'medium', 'low'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
