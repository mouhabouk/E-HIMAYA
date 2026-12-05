"""The «earthquake» category of a report, an intervention and a call card (reports 15-21, report 16, ز1; approved by
Yamen 2026-12-05). The crisis kinds already had it; the report and the intervention now speak the same list.

Revision ID: 0167_earthquake
Revises: 0166_air_means
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0167_earthquake"
down_revision: str | None = "0166_air_means"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = "'sos', 'fire', 'flood', 'traffic_accident', 'drowning', 'landslide', 'chemical_leak', 'medical', 'other'"
NEW = OLD + ", 'earthquake'"
TABLES = (
    ("reports.report", "ck_report_category"),
    ("ops.incident", "ck_incident_category"),
    ("reports.call_card", "call_card_category_check"),
    ("reports.call_card_reviewer", "call_card_reviewer_category_check"),
)


def _script(values: str) -> str:
    return "\n".join(
        f"ALTER TABLE {table} DROP CONSTRAINT {name};\n"
        f"ALTER TABLE {table} ADD CONSTRAINT {name} CHECK (category IN ({values}));"
        for table, name in TABLES
    )


def upgrade() -> None:
    run_script(_script(NEW))


def downgrade() -> None:
    run_script(_script(OLD))
