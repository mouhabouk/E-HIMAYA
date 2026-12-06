"""«ء-حماية شريك», phase 2: a request in every direction (Yamen 2026-12-06, PTN-01 and PTN-03).

A body inside the platform asks from its app: the room, or another body inside. The room follows every request, also
the ones between two bodies, without standing in their way. Nothing new is invented: the request is the body's offer
the room already reads in its inbox (``liaison.inbound``), and the answer follows the steps of a share (received,
accepted with its means and arrival, en route, on scene, declined).

* ``liaison.share.channel`` accepts ``app``: the share of a body inside the platform without an automatic link waits
  in the server for its members' app («ء-حماية شريك»), which answers it with the steps of the link.
* ``liaison.inbound.to_body_id``: the body asked (empty: the room, as before), and ``from_name``, the member who asked.
* ``liaison.inbound.answer_*``: the asked body's answer, with the same steps and the same order as a share; the room's
  own decision on an offer (``state``: created, linked, declined) stays as it was.
* ``liaison.message.inbound_id``: the short messages of a request between bodies, as those of a share
  (``share_id``); a message belongs to one of the two, and an offer has no report (``incident_id`` empty).

Revision ID: 0172_partner_requests
Revises: 0171_formal_arabic
Create Date: 2026-12-06
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0172_partner_requests"
down_revision: str | None = "0171_formal_arabic"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
-- A share kept in the server for the body's app (the channel ``app`` of a body inside the platform).
ALTER TABLE liaison.share DROP CONSTRAINT share_channel_check;
ALTER TABLE liaison.share ADD CONSTRAINT share_channel_check CHECK (channel IN ('two_way', 'notify', 'trial', 'app'));

ALTER TABLE liaison.inbound
    ADD COLUMN to_body_id uuid REFERENCES liaison.body(id),
    ADD COLUMN from_name text CHECK (char_length(from_name) <= 200),
    ADD COLUMN answer_state text CHECK (answer_state IN ('received', 'accepted', 'en_route', 'on_scene', 'declined')),
    ADD COLUMN answered_at timestamptz,
    ADD COLUMN answer_means text CHECK (char_length(answer_means) <= 200),
    ADD COLUMN answer_eta_at timestamptz,
    ADD COLUMN answer_reason text CHECK (char_length(answer_reason) <= 300),
    ADD COLUMN answered_by_name text CHECK (char_length(answered_by_name) <= 200),
    ADD CONSTRAINT ck_inbound_not_self CHECK (to_body_id IS NULL OR to_body_id <> body_id);
CREATE INDEX ix_inbound_to_body ON liaison.inbound (to_body_id, received_at DESC) WHERE to_body_id IS NOT NULL;
CREATE INDEX ix_inbound_body ON liaison.inbound (body_id, received_at DESC);

ALTER TABLE liaison.message
    ALTER COLUMN share_id DROP NOT NULL,
    ALTER COLUMN incident_id DROP NOT NULL,
    ADD COLUMN inbound_id uuid REFERENCES liaison.inbound(id) ON DELETE CASCADE,
    ADD CONSTRAINT ck_message_parent CHECK ((share_id IS NULL) <> (inbound_id IS NULL));
CREATE INDEX ix_message_inbound ON liaison.message (inbound_id, at) WHERE inbound_id IS NOT NULL;
"""

DOWNGRADE = """
DELETE FROM liaison.message WHERE inbound_id IS NOT NULL;
ALTER TABLE liaison.message
    DROP CONSTRAINT ck_message_parent,
    DROP COLUMN inbound_id,
    ALTER COLUMN incident_id SET NOT NULL,
    ALTER COLUMN share_id SET NOT NULL;
DELETE FROM liaison.inbound WHERE to_body_id IS NOT NULL;
DROP INDEX liaison.ix_inbound_body;
ALTER TABLE liaison.inbound
    DROP CONSTRAINT ck_inbound_not_self,
    DROP COLUMN answered_by_name,
    DROP COLUMN answer_reason,
    DROP COLUMN answer_eta_at,
    DROP COLUMN answer_means,
    DROP COLUMN answered_at,
    DROP COLUMN answer_state,
    DROP COLUMN from_name,
    DROP COLUMN to_body_id;
DELETE FROM liaison.share WHERE channel = 'app';
ALTER TABLE liaison.share DROP CONSTRAINT share_channel_check;
ALTER TABLE liaison.share ADD CONSTRAINT share_channel_check CHECK (channel IN ('two_way', 'notify', 'trial'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
