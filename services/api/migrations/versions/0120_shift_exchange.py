"""Shift swaps, open shifts and attendance, OS4 (Yamen 2026-11-16; docs/phase-os4/design-os4.md).

* ``sched.duty_slot``: the named crew of a duty activity of a programme (PL2), one line per post (leader, driver,
  medic ...) with the speciality it needs (an ``inv.category`` of kind skill), the vehicle it rides on and the staff
  member of the register (``inv.agent``). ``planned_agent_id`` keeps whom the approved programme named before the first change.
* ``sched.exchange``: a swap asked by an agent (to one colleague or to any eligible one) or an open shift posted by the
  head of the room, its path (asked, accepted, approved; refused, declined, cancelled, expired; open, filled,
  withdrawn) and the rules it was checked against when it was sent.
* ``sched.exchange_signup``: the agents who signed up for an open shift, in their order of arrival.
* ``sched.attendance``: the confirmation at the start of a duty (the station's daily code, the place at the moment of
  the tap, or the leader for an agent), the alert sent to the leader and the absence the room sees.
* ``sched.setting``: the rules of each gouvernorat, [SIM] until the Office sends its own.
* ``sched.crew_lookup``: every look at «who was on the vehicle», personal data read on purpose.

Row level security: everything follows the gouvernorat of the programme, like the programmes (migration 0062).

Revision ID: 0120_shift_exchange
Revises: 0119_learning_archive
Create Date: 2026-11-16
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0120_shift_exchange"
down_revision: str | None = "0119_learning_archive"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
CREATE TABLE sched.duty_slot (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    item_id          uuid NOT NULL REFERENCES sched.item(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    position         smallint NOT NULL CHECK (position BETWEEN 0 AND 99),
    post             text NOT NULL CHECK (post IN ('leader', 'driver', 'medic', 'firefighter', 'diver', 'operator',
                                                   'other')),
    skill_key        text REFERENCES inv.category(key) ON UPDATE CASCADE,
    -- The vehicle the post rides on (a duty may hold the crews of several vehicles of its unit).
    resource_id      uuid REFERENCES ops.resource(id) ON DELETE SET NULL,
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    planned_agent_id uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    changed_kind     text CHECK (changed_kind IN ('swap', 'open', 'edit')),
    changed_by_name  text,
    changed_at       timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (item_id, position)
);
CREATE INDEX ix_duty_slot_agent ON sched.duty_slot (agent_id) WHERE agent_id IS NOT NULL;
CREATE INDEX ix_duty_slot_resource ON sched.duty_slot (resource_id) WHERE resource_id IS NOT NULL;

CREATE TABLE sched.exchange (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    kind             text NOT NULL CHECK (kind IN ('swap', 'open')),
    slot_id          uuid NOT NULL REFERENCES sched.duty_slot(id) ON DELETE CASCADE,
    item_id          uuid NOT NULL REFERENCES sched.item(id) ON DELETE CASCADE,
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE SET NULL,
    starts_at        timestamptz NOT NULL,
    ends_at          timestamptz NOT NULL,
    -- swap: the agent who gives the duty away; open: whom the slot named when it was posted.
    from_agent_id    uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    -- swap: the colleague asked (none = any eligible) then the one who accepted; open: the one approved.
    to_agent_id      uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    any_agent        boolean NOT NULL DEFAULT false,
    status           text NOT NULL CHECK (status IN ('asked', 'accepted', 'approved', 'refused', 'declined',
                                                     'cancelled', 'expired', 'open', 'filled', 'withdrawn')),
    reason           text NOT NULL DEFAULT '' CHECK (char_length(reason) <= 500),
    rules            jsonb NOT NULL DEFAULT '{{}}',
    asked_by         text NOT NULL,
    asked_by_name    text,
    asked_at         timestamptz NOT NULL DEFAULT now(),
    accepted_at      timestamptz,
    decided_by_name  text,
    decided_at       timestamptz,
    decision_reason  text CHECK (char_length(decision_reason) <= 500),
    widened_at       timestamptz,
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_exchange_gouvernorat ON sched.exchange (gouvernorat_code, status, starts_at);
CREATE INDEX ix_exchange_from ON sched.exchange (from_agent_id, kind, status, starts_at);
-- One live request per slot.
CREATE UNIQUE INDEX uq_exchange_live ON sched.exchange (slot_id) WHERE status IN ('asked', 'accepted', 'open');

CREATE TABLE sched.exchange_signup (
    exchange_id      uuid NOT NULL REFERENCES sched.exchange(id) ON DELETE CASCADE,
    agent_id         uuid NOT NULL REFERENCES inv.agent(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    signed_at        timestamptz NOT NULL DEFAULT now(),
    withdrawn_at     timestamptz,
    PRIMARY KEY (exchange_id, agent_id)
);

CREATE TABLE sched.attendance (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    slot_id          uuid NOT NULL UNIQUE REFERENCES sched.duty_slot(id) ON DELETE CASCADE,
    item_id          uuid NOT NULL REFERENCES sched.item(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    state            text NOT NULL DEFAULT 'pending' CHECK (state IN ('pending', 'present', 'absent')),
    method           text CHECK (method IN ('code', 'place', 'leader', 'room')),
    checked_at       timestamptz,
    late             boolean NOT NULL DEFAULT false,
    -- The distance to the station at the tap, in metres; the position itself is never kept.
    distance_m       integer CHECK (distance_m >= 0),
    by_name          text,
    late_alerted_at  timestamptz,
    absent_at        timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_attendance_item ON sched.attendance (item_id);

CREATE TABLE sched.crew_lookup (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    resource_id      uuid REFERENCES ops.resource(id) ON DELETE SET NULL,
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    on_date          date NOT NULL,
    looked_by        text NOT NULL,
    looked_by_name   text,
    looked_at        timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE sched.setting
    ALTER COLUMN approval SET DEFAULT 'head',
    ADD COLUMN exchange_approval text NOT NULL DEFAULT 'room_chief' CHECK (exchange_approval IN ('room_chief', 'auto')),
    ADD COLUMN min_rest_h smallint NOT NULL DEFAULT 24 CHECK (min_rest_h BETWEEN 0 AND 72),
    ADD COLUMN max_swaps_month smallint NOT NULL DEFAULT 2 CHECK (max_swaps_month BETWEEN 0 AND 31),
    ADD COLUMN notice_h smallint NOT NULL DEFAULT 12 CHECK (notice_h BETWEEN 0 AND 168),
    ADD COLUMN volunteers_fill boolean NOT NULL DEFAULT false,
    ADD COLUMN widen_after_min smallint NOT NULL DEFAULT 30 CHECK (widen_after_min BETWEEN 0 AND 1440),
    ADD COLUMN checkin_method text NOT NULL DEFAULT 'code_or_place'
        CHECK (checkin_method IN ('code', 'place', 'code_or_place')),
    ADD COLUMN checkin_radius_m smallint NOT NULL DEFAULT 200 CHECK (checkin_radius_m BETWEEN 50 AND 2000),
    ADD COLUMN late_after_min smallint NOT NULL DEFAULT 15 CHECK (late_after_min BETWEEN 1 AND 240),
    ADD COLUMN absent_after_min smallint NOT NULL DEFAULT 60 CHECK (absent_after_min BETWEEN 5 AND 720),
    ADD COLUMN rules_updated_by_name text,
    ADD COLUMN rules_updated_at timestamptz;

ALTER TABLE sched.duty_slot ENABLE ROW LEVEL SECURITY;
CREATE POLICY duty_slot_all ON sched.duty_slot USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE sched.exchange ENABLE ROW LEVEL SECURITY;
CREATE POLICY exchange_all ON sched.exchange USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE sched.exchange_signup ENABLE ROW LEVEL SECURITY;
CREATE POLICY exchange_signup_all ON sched.exchange_signup USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE sched.attendance ENABLE ROW LEVEL SECURITY;
CREATE POLICY attendance_all ON sched.attendance USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE sched.crew_lookup ENABLE ROW LEVEL SECURITY;
CREATE POLICY crew_lookup_all ON sched.crew_lookup USING ({_OWN}) WITH CHECK ({_OWN});

SELECT audit.journal_attach('sched.duty_slot', false);
SELECT audit.journal_attach('sched.exchange', false);
SELECT audit.journal_attach('sched.exchange_signup', false);
SELECT audit.journal_attach('sched.attendance', false);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
ALTER TABLE sched.setting
    ALTER COLUMN approval DROP DEFAULT,
    DROP COLUMN exchange_approval, DROP COLUMN min_rest_h, DROP COLUMN max_swaps_month, DROP COLUMN notice_h,
    DROP COLUMN volunteers_fill, DROP COLUMN widen_after_min, DROP COLUMN checkin_method, DROP COLUMN checkin_radius_m,
    DROP COLUMN late_after_min, DROP COLUMN absent_after_min, DROP COLUMN rules_updated_by_name,
    DROP COLUMN rules_updated_at;
DROP TABLE sched.crew_lookup;
DROP TABLE sched.attendance;
DROP TABLE sched.exchange_signup;
DROP TABLE sched.exchange;
DROP TABLE sched.duty_slot;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
