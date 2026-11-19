"""Join the two migrations numbered 0136 that reached main together (the buttons rule and OS11 package A).

Revision ID: 0137_merge_heads
Revises: 0136_tracking, 0136_split_buttons
Create Date: 2026-11-19
"""

from collections.abc import Sequence

revision: str = "0137_merge_heads"
down_revision: str | tuple[str, ...] | None = ("0136_tracking", "0136_split_buttons")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None


def upgrade() -> None:
    pass


def downgrade() -> None:
    pass
