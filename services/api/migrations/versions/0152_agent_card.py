"""Self-audit on duplication, item 1 (Yamen 2026-12-04): one card per agent.

* ops.field_agent.agent_id: the staff app's account points at the person's card in the staff register (``inv.agent``),
  which holds the name, phone, unit, availability and personnel file. Accounts already made are linked by their
  professional number in the same gouvernorat; the others stay unlinked until the room chief links them. A card that
  leaves the register leaves its accounts unlinked (ON DELETE SET NULL): nothing stored is removed.
* One live account per card (a deleted account keeps its link for the record).

Revision ID: 0152_agent_card
Revises: 0151_body_push
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0152_agent_card"
down_revision: str | None = "0151_body_push"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE ops.field_agent ADD COLUMN agent_id uuid REFERENCES inv.agent (id) ON DELETE SET NULL;
UPDATE ops.field_agent f SET agent_id = a.id
  FROM inv.agent a
 WHERE a.matricule = f.matricule AND a.gouvernorat_code = f.gouvernorat_code AND f.status <> 'deleted'
   AND NOT EXISTS (SELECT 1 FROM ops.field_agent o WHERE o.agent_id = a.id);
CREATE UNIQUE INDEX ux_field_agent_card ON ops.field_agent (agent_id) WHERE agent_id IS NOT NULL AND status <> 'deleted';
"""

DOWNGRADE = """
DROP INDEX ops.ux_field_agent_card;
ALTER TABLE ops.field_agent DROP COLUMN agent_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
