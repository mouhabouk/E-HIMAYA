"""Crisis management, phase 3b (Yamen 2026-12-03): a new directive rings the phone of the partner body it reaches.

* liaison.body_device: the push token of a partner body member's phone, written through the member's own window (as the system)
  (``PUT /api/v1/staff/body/device``) and read by the server alone when the crisis committee issues a directive. A token
  belongs to one account at a time (the phone changes hands: the newer sign-in takes it). Not synced: a device grant,
  read by the server on the next directive (sync.domain.NOT_SYNCED).

Revision ID: 0151_body_push
Revises: 0150_body_accounts
Create Date: 2026-12-03
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0151_body_push"
down_revision: str | None = "0150_body_accounts"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE liaison.body_device (
    push_token   text PRIMARY KEY CHECK (char_length(push_token) BETWEEN 10 AND 4096),
    account_id   text NOT NULL,
    platform     text NOT NULL CHECK (platform IN ('android', 'ios')),
    updated_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_body_device_account ON liaison.body_device (account_id);

ALTER TABLE liaison.body_device ENABLE ROW LEVEL SECURITY;
CREATE POLICY body_device_all ON liaison.body_device USING (ehimaya.scope() = 'system') WITH CHECK (ehimaya.scope() = 'system');
"""

DOWNGRADE = """
DROP TABLE liaison.body_device;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
