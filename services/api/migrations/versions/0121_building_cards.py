"""Rapid building damage assessment, OS15 (Yamen 2026-11-16; docs/phase-os15/design-os15.md).

Only for interventions raised to a disaster or crisis axis: the teams of the axis fill one card per building they look
at (green usable, yellow limited use, red unsafe), the room reads them on the axis and on the disasters map.

* ``crisis.building``: one building of an axis, numbered in the axis (B-001 ...), with the state of its latest card.
  ``warning_id`` is the «building at risk of collapse» address warning (OS8) the room confirmed for it.
* ``crisis.building_card``: a card as the team leader sent it, keyed by the id the phone generated (sent twice, kept
  once): the place, the use, what the team saw (the criteria of the grid for the kind of the axis), the colour the grid
  suggested, the colour the leader chose (lighter only with a reason), the photos (ids of the mission's attachments).
  A later card of the same building is a re-assessment; the earlier ones are its history.
* ``crisis.building_sector``: the neighbourhoods of an axis and the number of buildings the room expects in each (the
  progress of the teams).

Row level security: what the caller sees of the axis (``crisis.sees_axis``), like shelters and evacuations.

Revision ID: 0121_building_cards
Revises: 0120_shift_exchange
Create Date: 2026-11-16
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0121_building_cards"
down_revision: str | None = "0120_shift_exchange"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_SEES = "crisis.sees_axis(axis_id)"
_COLOUR = "('green', 'yellow', 'red')"
_USE = "('home', 'school', 'health', 'public', 'shop', 'worship', 'industry', 'farm', 'other')"

UPGRADE = f"""
CREATE TABLE crisis.building (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    axis_id      uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    number       integer NOT NULL CHECK (number > 0),
    use          text NOT NULL CHECK (use IN {_USE}),
    address      text NOT NULL CHECK (char_length(address) BETWEEN 2 AND 200),
    sector       text CHECK (char_length(sector) <= 80),
    location     geography(POINT, 4326) NOT NULL,
    colour       text NOT NULL CHECK (colour IN {_COLOUR}),
    dwellings    smallint NOT NULL DEFAULT 0 CHECK (dwellings BETWEEN 0 AND 500),
    habitable    boolean NOT NULL DEFAULT true,
    cards        integer NOT NULL DEFAULT 1,
    first_at     timestamptz NOT NULL,
    last_at      timestamptz NOT NULL,
    warning_id   uuid REFERENCES aw.marker(id) ON DELETE SET NULL,
    UNIQUE (axis_id, number)
);
CREATE INDEX ix_building_axis ON crisis.building (axis_id);
CREATE INDEX ix_building_location ON crisis.building USING gist (location);

CREATE TABLE crisis.building_card (
    client_id     uuid PRIMARY KEY,
    axis_id       uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    building_id   uuid NOT NULL REFERENCES crisis.building(id) ON DELETE CASCADE,
    incident_id   uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    assignment_id uuid REFERENCES ops.assignment(id) ON DELETE SET NULL,
    team          text CHECK (char_length(team) <= 80),
    leader        text NOT NULL,
    leader_name   text,
    kind          text NOT NULL,
    device_at     timestamptz NOT NULL,
    received_at   timestamptz NOT NULL DEFAULT now(),
    location      geography(POINT, 4326) NOT NULL,
    accuracy_m    real CHECK (accuracy_m >= 0),
    pinned        boolean NOT NULL DEFAULT false,
    address       text NOT NULL CHECK (char_length(address) BETWEEN 2 AND 200),
    sector        text CHECK (char_length(sector) <= 80),
    use           text NOT NULL CHECK (use IN {_USE}),
    storeys       smallint NOT NULL DEFAULT 1 CHECK (storeys BETWEEN 0 AND 60),
    dwellings     smallint NOT NULL DEFAULT 0 CHECK (dwellings BETWEEN 0 AND 500),
    seen          text[] NOT NULL DEFAULT '{{}}',
    suggested     text NOT NULL CHECK (suggested IN {_COLOUR}),
    because       text[] NOT NULL DEFAULT '{{}}',
    colour        text NOT NULL CHECK (colour IN {_COLOUR}),
    reason        text CHECK (char_length(reason) <= 300),
    habitable     boolean NOT NULL DEFAULT true,
    restriction   text CHECK (char_length(restriction) <= 300),
    note          text CHECK (char_length(note) <= 1000),
    photos        uuid[] NOT NULL DEFAULT '{{}}',
    trapped       boolean NOT NULL DEFAULT false,
    spoken        boolean NOT NULL DEFAULT false,
    CONSTRAINT ck_card_lighter_reason CHECK (
        (CASE colour WHEN 'green' THEN 0 WHEN 'yellow' THEN 1 ELSE 2 END)
        >= (CASE suggested WHEN 'green' THEN 0 WHEN 'yellow' THEN 1 ELSE 2 END)
        OR reason IS NOT NULL)
);
CREATE INDEX ix_building_card_building ON crisis.building_card (building_id, device_at);
CREATE INDEX ix_building_card_axis ON crisis.building_card (axis_id, received_at);

CREATE TABLE crisis.building_sector (
    axis_id         uuid NOT NULL REFERENCES crisis.axis(id) ON DELETE CASCADE,
    name            text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 80),
    estimated       integer NOT NULL CHECK (estimated BETWEEN 1 AND 100000),
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (axis_id, name)
);

ALTER TABLE crisis.building ENABLE ROW LEVEL SECURITY;
CREATE POLICY building_all ON crisis.building USING ({_SEES}) WITH CHECK ({_SEES});
ALTER TABLE crisis.building_card ENABLE ROW LEVEL SECURITY;
CREATE POLICY building_card_all ON crisis.building_card USING ({_SEES}) WITH CHECK ({_SEES});
ALTER TABLE crisis.building_sector ENABLE ROW LEVEL SECURITY;
CREATE POLICY building_sector_all ON crisis.building_sector USING ({_SEES}) WITH CHECK ({_SEES});

SELECT audit.journal_attach('crisis.building', false);
SELECT audit.journal_attach('crisis.building_card', false);
SELECT audit.journal_attach('crisis.building_sector', false);
"""

DOWNGRADE = """
DROP TABLE crisis.building_sector;
DROP TABLE crisis.building_card;
DROP TABLE crisis.building;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
