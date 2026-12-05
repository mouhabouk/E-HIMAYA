"""Self-audit on duplication, item 6 (Yamen 2026-12-05): one register of the lessons and recommendations.

Four places kept lessons and recommendations, and only the crisis axis' reached the national memory: the axis
(``crisis.axis_lesson``), the securings (``programme.securing_lesson``, the same columns), the documents of the
register (``register.recommendation``), the inspections (``insp.recommendation``) and the evaluation of a virtual
exercise (``drill.evaluation`` notes and the exercise's conclusion). The register (app/modules/knowledge/lessons.py)
reads them together with their source; each keeps its own table, scope and actions, nothing is copied or moved.

* knowledge.lesson_deposit: every source now deposits into the national memory. One row per record deposited (a
  securing, a document, an inspection, an exercise): the memory draft it wrote and when. The crisis axis keeps its own
  draft (``crisis.axis.memory_id``) and its lessons' ``deposited_at``, as before.

Revision ID: 0161_one_lessons_register
Revises: 0160_securing_activity
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0161_one_lessons_register"
down_revision: str | None = "0160_securing_activity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE knowledge.lesson_deposit (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    source              text NOT NULL CHECK (source IN ('securing', 'register', 'inspection', 'exercise')),
    parent_id           uuid NOT NULL,
    memory_id           uuid REFERENCES knowledge.memory_entry (id) ON DELETE SET NULL,
    count               integer NOT NULL CHECK (count >= 0),
    deposited_by        text NOT NULL,
    deposited_by_name   text,
    deposited_at        timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_lesson_deposit UNIQUE (source, parent_id)
);
"""

DOWNGRADE = """
DROP TABLE knowledge.lesson_deposit;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
