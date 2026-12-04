"""Self-audit on duplication, item 3 (Yamen 2026-12-04): one register of the directives from above.

The directives were kept in three tables with no link: the committee page's directives to the gouvernorats with their
acknowledgement (``ops.directive``), the crisis axis' directives to the executors with their follow-up
(``crisis.directive``), and the committee's instructions written down by the room agent (``ops.incoming_instruction``).
The tables stay (nothing stored moves); they now point at one another and one register reads them together
(``app.modules.ops.directive_register``, ``GET /directives/register``):

* ops.directive.axis_id: the crisis axis a committee directive belongs to, if any.
* ops.incoming_instruction.directive_id / committee_directive_id: the directive of the register the room agent wrote
  down (from an axis, or from the committee page). Written down from one, it is the same directive in the register,
  shown once with its source «recorded from...»; written down alone (a phone call with no directive behind it), it is a
  directive of the register of its own.
* ops.incoming_instruction.axis_id: the axis of its intervention, filled for the instructions already written down.

Revision ID: 0154_one_directive_register
Revises: 0153_one_backup_request
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0154_one_directive_register"
down_revision: str | None = "0153_one_backup_request"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE ops.directive ADD COLUMN axis_id uuid REFERENCES crisis.axis (id) ON DELETE SET NULL;
CREATE INDEX ix_directive_axis ON ops.directive (axis_id) WHERE axis_id IS NOT NULL;

ALTER TABLE ops.incoming_instruction
    ADD COLUMN axis_id uuid REFERENCES crisis.axis (id) ON DELETE SET NULL,
    ADD COLUMN directive_id uuid REFERENCES crisis.directive (id) ON DELETE SET NULL,
    ADD COLUMN committee_directive_id uuid REFERENCES ops.directive (id) ON DELETE SET NULL,
    ADD CONSTRAINT ck_instruction_one_source CHECK (directive_id IS NULL OR committee_directive_id IS NULL);
CREATE INDEX ix_instruction_axis ON ops.incoming_instruction (axis_id) WHERE axis_id IS NOT NULL;
CREATE INDEX ix_instruction_directive ON ops.incoming_instruction (directive_id) WHERE directive_id IS NOT NULL;
CREATE INDEX ix_instruction_committee_directive ON ops.incoming_instruction (committee_directive_id)
    WHERE committee_directive_id IS NOT NULL;

UPDATE ops.incoming_instruction i SET axis_id = l.axis_id
  FROM crisis.axis_incident l
 WHERE l.incident_id = i.incident_id AND l.detached_at IS NULL;
"""

DOWNGRADE = """
ALTER TABLE ops.incoming_instruction DROP CONSTRAINT ck_instruction_one_source,
    DROP COLUMN committee_directive_id, DROP COLUMN directive_id, DROP COLUMN axis_id;
DROP INDEX ops.ix_directive_axis;
ALTER TABLE ops.directive DROP COLUMN axis_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
