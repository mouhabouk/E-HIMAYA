"""«ء-حماية شريك»: handing a mission over between bodies, on one record (Yamen 2026-12-06, idea approved).

Civil protection hands the injured over to health; the forests hand the fire over to civil protection. No new table:

* ``liaison.share.purpose``/``handover_what``/``handed_at``: the room hands a report it shared with a body over to it
  (``handover``), what it hands over (the injured, the fire, the scene, other), and when; ``inform`` as before.
* ``liaison.inbound.kind`` gains ``handover``: a body hands over to the room or to another body; ``handover_of`` names
  the request it was working on (a share or an offer, the same ids as ``/body/requests``), whose report and place
  the hand-over carries; ``handover_what`` as above. The receiver answers with the steps of a share.

Revision ID: 0175_body_handover
Revises: 0174_body_sms
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0175_body_handover"
down_revision: str | None = "0174_body_sms"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.share
    ADD COLUMN purpose text NOT NULL DEFAULT 'inform' CHECK (purpose IN ('inform', 'handover')),
    ADD COLUMN handover_what text CHECK (handover_what IN ('injured', 'fire', 'scene', 'other')),
    ADD COLUMN handed_at timestamptz;
ALTER TABLE liaison.inbound DROP CONSTRAINT inbound_kind_check;
ALTER TABLE liaison.inbound ADD CONSTRAINT inbound_kind_check CHECK (kind IN ('incident', 'support', 'handover'));
ALTER TABLE liaison.inbound
    ADD COLUMN handover_of uuid,
    ADD COLUMN handover_what text CHECK (handover_what IN ('injured', 'fire', 'scene', 'other'));
CREATE INDEX ix_inbound_handover_of ON liaison.inbound (handover_of) WHERE handover_of IS NOT NULL;
"""

DOWNGRADE = """
DROP INDEX IF EXISTS liaison.ix_inbound_handover_of;
ALTER TABLE liaison.inbound DROP COLUMN IF EXISTS handover_what, DROP COLUMN IF EXISTS handover_of;
DELETE FROM liaison.inbound WHERE kind = 'handover';
ALTER TABLE liaison.inbound DROP CONSTRAINT inbound_kind_check;
ALTER TABLE liaison.inbound ADD CONSTRAINT inbound_kind_check CHECK (kind IN ('incident', 'support'));
ALTER TABLE liaison.share
    DROP COLUMN IF EXISTS purpose, DROP COLUMN IF EXISTS handover_what, DROP COLUMN IF EXISTS handed_at;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
