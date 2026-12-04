"""Self-audit on duplication, item 2 (Yamen 2026-12-04): a national crisis is a crisis axis.

The head of the central room's activation (``crisis.command_activation``) answered «are we in a crisis?» on its own,
beside the crisis axes; the committees' gate read only the activation. The activation now opens a national axis or
joins the one its intervention belongs to (a regional axis is escalated), and the gate reads the axes: a national axis
open is a national crisis.

* crisis.command_activation.axis_id: the national axis of the activation, filled for the activations already recorded
  from the axis their intervention is attached to (the root of a sub-axis). An activation with no axis keeps working
  as before until it ends: nothing stored is removed.

Revision ID: 0155_activation_axis
Revises: 0154_one_directive_register
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0155_activation_axis"
down_revision: str | None = "0154_one_directive_register"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE crisis.command_activation ADD COLUMN axis_id uuid REFERENCES crisis.axis (id) ON DELETE SET NULL;
CREATE INDEX ix_command_activation_axis ON crisis.command_activation (axis_id) WHERE axis_id IS NOT NULL;
UPDATE crisis.command_activation c SET axis_id = coalesce(a.parent_id, a.id)
  FROM crisis.axis_incident l JOIN crisis.axis a ON a.id = l.axis_id
 WHERE l.incident_id = c.incident_id AND l.detached_at IS NULL;
"""

DOWNGRADE = """
DROP INDEX crisis.ix_command_activation_axis;
ALTER TABLE crisis.command_activation DROP COLUMN axis_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
