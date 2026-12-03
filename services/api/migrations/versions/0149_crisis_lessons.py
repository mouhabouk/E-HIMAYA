"""Crisis management, after the crisis (Yamen 2026-12-02): the lessons learned and the recommendations of a crisis
axis, each with its owner, deadline, status and proof, followed after the axis closes and deposited into the national
memory draft written at the closing (0056).

* crisis.axis_lesson: kind lesson or recommendation; status open, in_progress, done or dropped (dropped with its
  reason: never deleted). It stays open after the axis closes on purpose (closed/rules.py), like the lessons of a
  securing (OS21).

Revision ID: 0149_crisis_lessons
Revises: 0148_crisis_board
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0149_crisis_lessons"
down_revision: str | None = "0148_crisis_board"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE crisis.axis_lesson (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    kind            text NOT NULL CHECK (kind IN ('lesson', 'recommendation')),
    text            text NOT NULL CHECK (char_length(text) BETWEEN 5 AND 2000),
    owner           text CHECK (char_length(owner) <= 200),
    due_on          date,
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'done', 'dropped')),
    proof           text CHECK (char_length(proof) <= 1000),
    drop_reason     text CHECK (char_length(drop_reason) <= 500),
    deposited_at    timestamptz,
    created_by      text NOT NULL,
    created_by_name text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK ((status = 'dropped') = (drop_reason IS NOT NULL))
);
CREATE INDEX ix_axis_lesson_axis ON crisis.axis_lesson (axis_id, created_at);

ALTER TABLE crisis.axis_lesson ENABLE ROW LEVEL SECURITY;
CREATE POLICY axis_lesson_all ON crisis.axis_lesson
    USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
"""

DOWNGRADE = """
DROP TABLE crisis.axis_lesson;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
