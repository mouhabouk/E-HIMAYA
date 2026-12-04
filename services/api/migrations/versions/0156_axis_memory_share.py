"""A closed crisis axis, a national memory for the partner bodies (Yamen 2026-12-04).

The end of the national crisis no longer closes its axis: the commander closes it himself. Once closed, the axis is
read-only, and the commander opens it to a partner body that asks for it (or to all the bodies) so the body consults
it inside its window: its figures, its closing summary and its duration, never a name, a phone number or a victim.

* crisis.axis_share: one opening of a closed axis to one body (body_id) or to all the bodies (body_id null), with the
  request it answers. It is withdrawn, never deleted (status 'withdrawn', a closed record: closed/rules.py).

It also joins the two heads main carried (0152_agent_card's line and 0152_body_accounts_manager, both after
0151_body_push), so «alembic upgrade head» has one head again.

Revision ID: 0156_axis_memory_share
Revises: 0155_activation_axis, 0152_body_accounts_manager
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0156_axis_memory_share"
down_revision: str | tuple[str, ...] | None = ("0155_activation_axis", "0152_body_accounts_manager")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE crisis.axis_share (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    axis_id             uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    body_id             uuid REFERENCES liaison.body(id),
    request             text NOT NULL CHECK (char_length(request) BETWEEN 3 AND 500),
    status              text NOT NULL DEFAULT 'shared' CHECK (status IN ('shared', 'withdrawn')),
    shared_by           text NOT NULL,
    shared_by_name      text,
    shared_at           timestamptz NOT NULL DEFAULT now(),
    withdrawn_by_name   text,
    withdrawn_at        timestamptz,
    withdraw_reason     text CHECK (char_length(withdraw_reason) <= 500),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CHECK ((status = 'withdrawn') = (withdrawn_at IS NOT NULL))
);
CREATE UNIQUE INDEX ux_axis_share_open ON crisis.axis_share
    (axis_id, coalesce(body_id, '00000000-0000-0000-0000-000000000000'::uuid)) WHERE status = 'shared';
CREATE INDEX ix_axis_share_body ON crisis.axis_share (body_id) WHERE status = 'shared';

ALTER TABLE crisis.axis_share ENABLE ROW LEVEL SECURITY;
CREATE POLICY axis_share_all ON crisis.axis_share
    USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
"""

DOWNGRADE = """
DROP TABLE crisis.axis_share;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
