"""Self-audit on duplication, item 7 (Yamen 2026-12-05): one signing and verification core for the certificates.

The institution's safety certificate and the reward certificate share app/core/signing.py: one key, rotated, and
every signature records the key that made it. The reward certificates gain that record (``key_id``); the ones
signed before it stay null and are checked against every known key, as the safety certificates signed before key
ids were. Both kinds of certificate stay, each in its own table; nothing is moved.

Revision ID: 0159_one_signing_core
Revises: 0158_body_institution
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0159_one_signing_core"
down_revision: str | None = "0158_body_institution"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE rewards.certificate ADD COLUMN key_id text CHECK (key_id ~ '^[0-9a-f]{16}$');
"""

DOWNGRADE = """
ALTER TABLE rewards.certificate DROP COLUMN key_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
