"""The interventions register imported from Excel or CSV (Yamen, 2026-12-08: «سكريبت لجلب البيانات من Excel أو CSV
من التدخلات ... كل عملية لها رقم فريد لا يتكرر NUM_SEQUENTIEL»).

* ``snacr.intervention.seq_num`` (NUM_SEQUENTIEL) becomes unique: one row per intervention, so the file of each month
  loaded over the previous ones replaces the rows of the same number instead of doubling them. Rows loaded twice
  before this migration keep their latest copy.
* ``vehicle_count`` (NBR_EQUIP) beside ``crew_count`` (NBR_AGENT) and ``returned_at`` (DATE_R), already there.
* ``sector_code``: the imada (عمادة) the address names, found on import; the address itself is never stored.

Revision ID: 0178_intervention_register
Revises: 0177_grafana_viewer
Create Date: 2026-12-08
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0178_intervention_register"
down_revision: str | None = "0177_grafana_viewer"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
DELETE FROM snacr.intervention i
USING snacr.intervention j
WHERE i.seq_num IS NOT NULL AND i.seq_num = j.seq_num AND i.id < j.id;

CREATE UNIQUE INDEX uq_snacr_intervention_seq ON snacr.intervention (seq_num) WHERE seq_num IS NOT NULL;

ALTER TABLE snacr.intervention
    ADD COLUMN vehicle_count smallint CHECK (vehicle_count > 0),
    ADD COLUMN sector_code text REFERENCES geo.sector(code);
CREATE INDEX ix_snacr_intervention_sector ON snacr.intervention (sector_code) WHERE sector_code IS NOT NULL;
"""

DOWNGRADE = """
DROP INDEX IF EXISTS snacr.ix_snacr_intervention_sector;
ALTER TABLE snacr.intervention DROP COLUMN IF EXISTS sector_code, DROP COLUMN IF EXISTS vehicle_count;
DROP INDEX IF EXISTS snacr.uq_snacr_intervention_seq;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
