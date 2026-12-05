"""The lesson written when an intervention is closed joins the one register of lessons (connected national flood
exercise, additions/43-scenario-reports, report 14, gap 4; approved by Yamen 2026-12-05).

The closing evaluation of an intervention (``ops.incident.evaluation``, its ``lessons``) was read by no register and
never reached the national memory. The register (app/modules/knowledge/lessons.py) now reads it as a sixth source,
``incident``, and a crisis axis deposits the lessons of its attached interventions with its own. Nothing is copied:
the lesson stays in the evaluation; ``knowledge.lesson_deposit`` only records where and when it was deposited.

Revision ID: 0162_incident_lessons
Revises: 0161_one_lessons_register
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0162_incident_lessons"
down_revision: str | None = "0161_one_lessons_register"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE knowledge.lesson_deposit DROP CONSTRAINT lesson_deposit_source_check;
ALTER TABLE knowledge.lesson_deposit ADD CONSTRAINT lesson_deposit_source_check
    CHECK (source IN ('securing', 'register', 'inspection', 'exercise', 'incident'));
"""

DOWNGRADE = """
DELETE FROM knowledge.lesson_deposit WHERE source = 'incident';
ALTER TABLE knowledge.lesson_deposit DROP CONSTRAINT lesson_deposit_source_check;
ALTER TABLE knowledge.lesson_deposit ADD CONSTRAINT lesson_deposit_source_check
    CHECK (source IN ('securing', 'register', 'inspection', 'exercise'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
