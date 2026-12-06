"""«ء-حماية شريك»: a body member answers a request by short SMS when there is no internet (Yamen 2026-12-06, idea approved).

``liaison.body_account.sms_key_enc``/``sms_last_at``: the member's own key (encrypted at rest, made on the first call of
``POST /api/v1/staff/body/sms-key`` while online) and the time of the last message applied, so a replayed SMS is
ignored. The message itself (``EH4``) goes to the platform's SMS number, next to EH1 (citizens), EH2 (crews) and EH3
(volunteers): ``liaison.body_sms``.

Revision ID: 0174_body_sms
Revises: 0173_body_colour
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0174_body_sms"
down_revision: str | None = "0173_body_colour"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body_account ADD COLUMN sms_key_enc bytea, ADD COLUMN sms_last_at timestamptz;
"""

DOWNGRADE = """
ALTER TABLE liaison.body_account DROP COLUMN IF EXISTS sms_key_enc, DROP COLUMN IF EXISTS sms_last_at;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
