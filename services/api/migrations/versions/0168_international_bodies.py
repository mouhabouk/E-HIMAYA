"""An «international» partner body: a foreign team, with its country and its diplomatic contact (reports 15-21,
report 15, ح4; approved by Yamen 2026-12-05).

* ``liaison.body.category`` accepts ``international``.
* ``liaison.body.country``: the ISO 3166-1 alpha-2 code of its country (an international body only).
* ``liaison.body.diplomatic_contact``: the channel to reach it (the ministry of foreign affairs, the attaché).

Revision ID: 0168_international_bodies
Revises: 0167_earthquake
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0168_international_bodies"
down_revision: str | None = "0167_earthquake"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body DROP CONSTRAINT body_category_check;
ALTER TABLE liaison.body ADD CONSTRAINT body_category_check
    CHECK (category IN ('civil', 'security', 'ministry', 'regional', 'public', 'international'));
ALTER TABLE liaison.body
    ADD COLUMN country text CHECK (country ~ '^[A-Z]{2}$'),
    ADD COLUMN diplomatic_contact text CHECK (char_length(diplomatic_contact) <= 300),
    ADD CONSTRAINT body_country_international CHECK (country IS NULL OR category = 'international');
"""

DOWNGRADE = """
ALTER TABLE liaison.body DROP CONSTRAINT body_country_international;
ALTER TABLE liaison.body DROP COLUMN diplomatic_contact, DROP COLUMN country;
UPDATE liaison.body SET category = 'civil' WHERE category = 'international';
ALTER TABLE liaison.body DROP CONSTRAINT body_category_check;
ALTER TABLE liaison.body ADD CONSTRAINT body_category_check
    CHECK (category IN ('civil', 'security', 'ministry', 'regional', 'public'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
