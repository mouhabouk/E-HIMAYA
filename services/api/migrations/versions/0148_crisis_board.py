"""Crisis management, second step (Yamen 2026-12-02): the committee's instructions reach the bodies.

Built on the recommendations and decisions of the crisis axes (0056), not beside them.

* liaison.body.mode: a body is "contacted" (the default, reached by phone) or works "inside" the platform. Only the
  system administrator changes it; going back to "contacted" deletes nothing.
* crisis.directive: the national crisis committee may issue (issuer_role 'committee') while a national crisis is
  active; bodies_audience says which bodies receive it: none (the rooms only, as before), all, or listed.
* crisis.directive_target: a body a directive is addressed to (optionally one of its sub-units), with that body's own
  receipt and execution status. The server filters: a body is given only the directives for all and its own.
  A target belongs to its axis: a closed axis locks it (closed/rules.py).

Revision ID: 0148_crisis_board
Revises: 0147_crisis_command
Create Date: 2026-12-02
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0148_crisis_board"
down_revision: str | None = "0147_crisis_command"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body
    ADD COLUMN mode text NOT NULL DEFAULT 'contacted' CHECK (mode IN ('contacted', 'inside')),
    ADD COLUMN mode_changed_by_name text CHECK (char_length(mode_changed_by_name) <= 200),
    ADD COLUMN mode_changed_at timestamptz,
    ADD COLUMN mode_reason text CHECK (char_length(mode_reason) <= 500);

ALTER TABLE crisis.directive DROP CONSTRAINT directive_issuer_role_check;
ALTER TABLE crisis.directive ADD CONSTRAINT directive_issuer_role_check
    CHECK (issuer_role IN ('governor', 'minister', 'committee'));
ALTER TABLE crisis.directive
    ADD COLUMN bodies_audience text NOT NULL DEFAULT 'none' CHECK (bodies_audience IN ('none', 'all', 'listed'));
ALTER TABLE crisis.directive_event ADD COLUMN body_id uuid REFERENCES liaison.body(id);

CREATE TABLE crisis.directive_target (
    directive_id    uuid NOT NULL REFERENCES crisis.directive(id) ON DELETE CASCADE,
    body_id         uuid NOT NULL REFERENCES liaison.body(id),
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    sub_unit        text CHECK (char_length(sub_unit) <= 200),
    listed          boolean NOT NULL DEFAULT true,
    status          text NOT NULL DEFAULT 'issued'
                    CHECK (status IN ('issued', 'received', 'in_progress', 'done', 'failed')),
    status_reason   text CHECK (char_length(status_reason) <= 1000),
    channel         text CHECK (channel IN ('phone', 'system')),
    updated_by      text,
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (directive_id, body_id)
);
CREATE INDEX ix_directive_target_body ON crisis.directive_target (body_id, updated_at DESC);

ALTER TABLE crisis.directive_target ENABLE ROW LEVEL SECURITY;
CREATE POLICY directive_target_all ON crisis.directive_target
    USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
"""

DOWNGRADE = """
DROP TABLE crisis.directive_target;
ALTER TABLE crisis.directive_event DROP COLUMN body_id;
ALTER TABLE crisis.directive DROP COLUMN bodies_audience;
ALTER TABLE crisis.directive DROP CONSTRAINT directive_issuer_role_check;
ALTER TABLE crisis.directive ADD CONSTRAINT directive_issuer_role_check CHECK (issuer_role IN ('governor', 'minister'));
ALTER TABLE liaison.body DROP COLUMN mode_reason, DROP COLUMN mode_changed_at, DROP COLUMN mode_changed_by_name,
    DROP COLUMN mode;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
