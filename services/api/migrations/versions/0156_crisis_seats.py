"""Crisis management, the partner bodies' seats (Yamen 2026-12-04, partner roles proposal, part five, item 1).

Joins the two heads left by 0152_body_accounts_manager (#361) and 0155_activation_axis (#362), both on 0151.

* crisis.axis.auto_attach / auto_route: the switch of the automatic attachment, off by default (it changes the rule
  «nothing is attached automatically»): an incoming intervention inside the axis area, of a category that fits its
  kind and opened after the axis, is attached by itself; each attached intervention is routed to the seats whose field
  covers it, for information or as a request to intervene.
* crisis.seat: the seat of a partner body in the crisis committee, opened while crisis management is active on the
  axis: the body, its sub-unit (maritime guard, land guard ...), the area of intervention (the whole crisis area, the
  coast, listed delegations, or on order only) and the incident categories it receives. Frozen with its reason, never
  deleted; its updates stay.
* crisis.seat_update: the structured update of a seat on its own field (done, means engaged, needs, difficulties,
  tally), shared with the other seats or for the committee only. Archived with its reason, never deleted.
* crisis.seat_routing: an intervention routed to a seat, with the body's receipt.

Revision ID: 0156_crisis_seats
Revises: 0152_body_accounts_manager, 0155_activation_axis
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0156_crisis_seats"
down_revision: str | Sequence[str] | None = ("0152_body_accounts_manager", "0155_activation_axis")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE crisis.axis ADD COLUMN auto_attach boolean NOT NULL DEFAULT false;
ALTER TABLE crisis.axis ADD COLUMN auto_route text NOT NULL DEFAULT 'info' CHECK (auto_route IN ('info', 'request'));

CREATE TABLE crisis.seat (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    body_id         uuid NOT NULL REFERENCES liaison.body(id),
    sub_unit        text CHECK (char_length(sub_unit) BETWEEN 2 AND 120),
    zone            text NOT NULL DEFAULT 'crisis_area'
                    CHECK (zone IN ('crisis_area', 'coast', 'delegations', 'on_order')),
    zone_label      text CHECK (char_length(zone_label) <= 200),
    delegation_ids  integer[] NOT NULL DEFAULT '{}',
    categories      text[] NOT NULL DEFAULT '{}',
    account_id      uuid REFERENCES liaison.body_account(id) ON DELETE SET NULL,
    holder_name     text CHECK (char_length(holder_name) <= 200),
    holder_phone    text CHECK (char_length(holder_phone) <= 40),
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'frozen')),
    freeze_reason   text CHECK (char_length(freeze_reason) <= 500),
    opened_by       text NOT NULL,
    opened_by_name  text,
    opened_at       timestamptz NOT NULL DEFAULT now(),
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CHECK ((status = 'frozen') = (freeze_reason IS NOT NULL)),
    CHECK (zone <> 'delegations' OR cardinality(delegation_ids) > 0)
);
CREATE UNIQUE INDEX uq_seat_active ON crisis.seat (axis_id, body_id, coalesce(sub_unit, ''))
    WHERE status = 'active';
CREATE INDEX ix_seat_body ON crisis.seat (body_id, status);

CREATE TABLE crisis.seat_update (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    seat_id         uuid NOT NULL REFERENCES crisis.seat(id) ON DELETE CASCADE,
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    body_id         uuid NOT NULL REFERENCES liaison.body(id),
    done            text CHECK (char_length(done) <= 2000),
    means           jsonb NOT NULL DEFAULT '{}',
    needs           text CHECK (char_length(needs) <= 2000),
    difficulties    text CHECK (char_length(difficulties) <= 2000),
    tally           text CHECK (char_length(tally) <= 2000),
    visibility      text NOT NULL DEFAULT 'shared' CHECK (visibility IN ('shared', 'committee')),
    channel         text NOT NULL DEFAULT 'system' CHECK (channel IN ('system', 'phone', 'radio')),
    posted_by       text NOT NULL,
    posted_by_name  text,
    posted_at       timestamptz NOT NULL DEFAULT now(),
    status          text NOT NULL DEFAULT 'active' CHECK (status IN ('active', 'archived')),
    archive_reason  text CHECK (char_length(archive_reason) <= 500),
    CHECK ((status = 'archived') = (archive_reason IS NOT NULL)),
    CHECK (coalesce(done, needs, difficulties, tally) IS NOT NULL OR means <> '{}')
);
CREATE INDEX ix_seat_update_axis ON crisis.seat_update (axis_id, posted_at DESC);
CREATE INDEX ix_seat_update_seat ON crisis.seat_update (seat_id, posted_at DESC);

CREATE TABLE crisis.seat_routing (
    seat_id         uuid NOT NULL REFERENCES crisis.seat(id) ON DELETE CASCADE,
    incident_id     uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    mode            text NOT NULL CHECK (mode IN ('info', 'request')),
    routed_at       timestamptz NOT NULL DEFAULT now(),
    received_at     timestamptz,
    received_by_name text,
    PRIMARY KEY (seat_id, incident_id)
);
CREATE INDEX ix_seat_routing_axis ON crisis.seat_routing (axis_id, routed_at DESC);

ALTER TABLE crisis.seat ENABLE ROW LEVEL SECURITY;
CREATE POLICY seat_all ON crisis.seat USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
ALTER TABLE crisis.seat_update ENABLE ROW LEVEL SECURITY;
CREATE POLICY seat_update_all ON crisis.seat_update
    USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
ALTER TABLE crisis.seat_routing ENABLE ROW LEVEL SECURITY;
CREATE POLICY seat_routing_all ON crisis.seat_routing
    USING (crisis.sees_axis(axis_id)) WITH CHECK (crisis.sees_axis(axis_id));
"""

DOWNGRADE = """
DROP TABLE crisis.seat_routing;
DROP TABLE crisis.seat_update;
DROP TABLE crisis.seat;
ALTER TABLE crisis.axis DROP COLUMN auto_route;
ALTER TABLE crisis.axis DROP COLUMN auto_attach;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
