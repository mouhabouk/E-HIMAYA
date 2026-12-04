"""A closed crisis axis, a national memory for the partner bodies (Yamen 2026-12-04).

The end of the national crisis no longer closes its axis: the commander closes it himself. Once closed, the axis is
read-only, and the commander opens it to a partner body that asks for it (or to all the bodies) so the body consults
it inside its window: its figures, its closing summary and its duration, never a name, a phone number or a victim.

* crisis.axis.closure (Yamen 2026-12-04, «يغلق محور الأزمة جزئيا أو نهائيا»): a closed axis is closed partially (an
  epidemic with no new case: the commander may order it reopened when a case appears a month or two later) or finally
  (a large fire brought under control: never reopened). The axes closed before this revision are final. A partial
  closing stays a closed record (read-only); only the commander's reopening order lets it through.
* crisis.axis_share: one opening of a closed axis to one body (body_id) or to all the bodies (body_id null), with the
  request it answers. It is withdrawn, never deleted (status 'withdrawn', a closed record: closed/rules.py).

Revision ID: 0157_axis_memory_share
Revises: 0156_crisis_seats
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0157_axis_memory_share"
down_revision: str | None = "0156_crisis_seats"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE crisis.axis ADD COLUMN closure text CHECK (closure IN ('partial', 'final'));
UPDATE crisis.axis SET closure = 'final' WHERE status = 'closed';
ALTER TABLE crisis.axis ADD CONSTRAINT axis_closure_closed CHECK ((status = 'closed') = (closure IS NOT NULL));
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
ALTER TABLE crisis.axis DROP CONSTRAINT axis_closure_closed, DROP COLUMN closure;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
