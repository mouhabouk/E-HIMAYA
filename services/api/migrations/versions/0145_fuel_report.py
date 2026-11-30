"""The official fuel report of a month (Yamen 2026-11-30, «تقرير استهلاك غازوال 50 مارس.xlsx»).

``tracking.fuel_month`` keeps what the paper carries besides the figures: its number («عدد/33»), the notes (the
missions outside, the vehicles of others refuelled with the card) and the four signatures (title and name), carried to
the next month. Closing the month locks them with it (the closed-record rule already covers the table).

Revision ID: 0145_fuel_report
Revises: 0144_fuel_types
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0145_fuel_report"
down_revision: str | None = "0144_fuel_types"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE tracking.fuel_month
    ADD COLUMN report_no   text CHECK (char_length(report_no) <= 30),
    ADD COLUMN notes       text CHECK (char_length(notes) <= 2000),
    ADD COLUMN signatories jsonb CHECK (signatories IS NULL OR jsonb_typeof(signatories) = 'array');
"""

DOWNGRADE = """
ALTER TABLE tracking.fuel_month DROP COLUMN signatories, DROP COLUMN notes, DROP COLUMN report_no;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
