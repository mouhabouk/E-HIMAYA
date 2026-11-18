"""The reports of the repository in the three formats of the platform (Yamen 2026-11-18, «قاعدة التصدير»): a report
and a schedule may now be CSV as well as PDF and Excel.

Revision ID: 0135_report_csv
Revises: 0134_training
Create Date: 2026-11-18
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0135_report_csv"
down_revision: str | None = "0134_training"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE analytics.report DROP CONSTRAINT ck_report_format;
ALTER TABLE analytics.report ADD CONSTRAINT ck_report_format CHECK (format IN ('pdf', 'xlsx', 'csv'));
ALTER TABLE analytics.schedule DROP CONSTRAINT ck_schedule_format;
ALTER TABLE analytics.schedule ADD CONSTRAINT ck_schedule_format CHECK (format IN ('pdf', 'xlsx', 'csv'));
"""

DOWNGRADE = """
UPDATE analytics.schedule SET format = 'xlsx' WHERE format = 'csv';
ALTER TABLE analytics.schedule DROP CONSTRAINT ck_schedule_format;
ALTER TABLE analytics.schedule ADD CONSTRAINT ck_schedule_format CHECK (format IN ('pdf', 'xlsx'));
DELETE FROM analytics.report WHERE format = 'csv';
ALTER TABLE analytics.report DROP CONSTRAINT ck_report_format;
ALTER TABLE analytics.report ADD CONSTRAINT ck_report_format CHECK (format IN ('pdf', 'xlsx'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
