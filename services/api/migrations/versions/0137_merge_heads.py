"""Joins the two heads left by 0136_tracking (#295) and 0136_split_buttons (#299), both on 0135_report_csv.

Nothing changes in the database: the next migration revises this one alone.

Revision ID: 0137_merge_heads
Revises: 0136_tracking, 0136_split_buttons
Create Date: 2026-11-19
"""

from collections.abc import Sequence

revision: str = "0137_merge_heads"
down_revision: str | Sequence[str] | None = ("0136_tracking", "0136_split_buttons")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
