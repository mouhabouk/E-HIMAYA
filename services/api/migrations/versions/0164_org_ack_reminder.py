"""A reminder to the institutions that have not confirmed reading a message (reports 15-21, report 18, م2; approved by
Yamen 2026-12-05).

``notify.org_reminder`` keeps, for each message and institution, how many times it was reminded, when last and by
whom, so the acknowledgements panel shows it and a second press within ``REMIND_GAP_MIN`` minutes does not ring the
institution again.

Revision ID: 0164_org_ack_reminder
Revises: 0163_tower_owner_silence
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0164_org_ack_reminder"
down_revision: str | None = "0163_tower_owner_silence"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE notify.org_reminder (
    message_id     uuid NOT NULL REFERENCES notify.message(id) ON DELETE CASCADE,
    org_id         uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    reminders      smallint NOT NULL DEFAULT 1 CHECK (reminders BETWEEN 1 AND 100),
    reminded_at    timestamptz NOT NULL DEFAULT now(),
    reminded_by_name text,
    PRIMARY KEY (message_id, org_id)
);
CREATE INDEX ix_org_reminder_org ON notify.org_reminder (org_id);
"""

DOWNGRADE = """
DROP TABLE notify.org_reminder;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
