"""«ء-حماية شريك»: the colour of a partner body inside the royal frame (Yamen 2026-12-06, idea approved).

``liaison.body.colour``: one tone of the design system's category palette (never the emergency red, which stays for
198, SOS and alerts), chosen by the room that keeps the body. The body's app shows it as a band under the royal frame
and on the body's pills; the frame itself stays royal blue or royal red. Empty: the royal colour alone, as before.

Revision ID: 0173_body_colour
Revises: 0172_partner_requests
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0173_body_colour"
down_revision: str | None = "0172_partner_requests"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body ADD COLUMN colour text
    CHECK (colour IN ('navy', 'teal', 'green', 'amber', 'purple', 'sky', 'orange', 'pink', 'slate'));
"""

DOWNGRADE = """
ALTER TABLE liaison.body DROP COLUMN colour;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
