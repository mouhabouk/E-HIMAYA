"""Self-audit on duplication, item 10 (Yamen 2026-12-05): a securing is an activity of the programme.

The programmes (``sched.item``) carry the activities «exercise», «prevention visit» and «awareness»; the securings
(``programme.securing``) carry a drill, a preventive presence and an awareness seminar, with nothing between them, so
the same drill could be programmed twice.

* sched.item.securing_id: the activity of the programme that a securing is (one activity per securing, ON DELETE SET
  NULL). The securing is the source: the activity takes its title, day, hours, place and status, and the programme
  no longer edits, removes or follows it by hand (app/modules/programmes/securing_activity.py).
* The column sits on the activity, not on the securing, because a closed securing is frozen (0132) and must stay so.
* Securings already kept are linked to the one activity of the same gouvernorat, day and kind that is not linked yet;
  the others get their activity the next time the securing changes, or stay outside a programme when none covers
  their day. Nothing stored is moved or removed.

Revision ID: 0160_securing_activity
Revises: 0159_one_signing_core
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0160_securing_activity"
down_revision: str | None = "0159_one_signing_core"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE sched.item ADD COLUMN securing_id uuid REFERENCES programme.securing (id) ON DELETE SET NULL;
CREATE UNIQUE INDEX ux_item_securing ON sched.item (securing_id) WHERE securing_id IS NOT NULL;

WITH kinds (base, activity) AS (
    VALUES ('drill', 'exercise'), ('presence', 'prevention_visit'), ('seminar', 'awareness')
), candidates AS (
    SELECT x.id AS securing_id, i.id AS item_id,
           count(*) OVER (PARTITION BY x.id) AS per_securing,
           count(*) OVER (PARTITION BY i.id) AS per_item
      FROM programme.securing x
      JOIN programme.securing_type t ON t.id = x.type_id
      JOIN kinds k ON k.base = t.base
      JOIN sched.item i
        ON i.gouvernorat_code = x.gouvernorat_code
       AND i.activity = k.activity
       AND i.on_date = (x.starts_at AT TIME ZONE 'Africa/Tunis')::date
       AND i.securing_id IS NULL
)
UPDATE sched.item i SET securing_id = c.securing_id
  FROM candidates c
 WHERE i.id = c.item_id AND c.per_securing = 1 AND c.per_item = 1;
"""

DOWNGRADE = """
DROP INDEX sched.ux_item_securing;
ALTER TABLE sched.item DROP COLUMN securing_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
