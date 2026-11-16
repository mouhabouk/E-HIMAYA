"""Field survey, FS1 (Yamen 2026-11-16; additions/29-field-survey, docs/phase-fs/design-fs.md).

* ``survey.layer``: a survey layer the system administrator creates (the blue points, the hotels ...) or calls up from
  a layer already on the map (``source_layer_key``): its singular name, colour, merge radius, weakest accuracy, area,
  campaign, the card fields the agents fill in, the mapping team it is lent to, and what was published from it.
* ``survey.preset``: the kinds of layer in the settings (Yamen 2026-11-16): a name, a merge distance and card fields;
  the four built-in kinds (hotels 20 m, schools 30 m, hospitals 40 m, blue points 50 m) are overridden by a row here.
* ``survey.team_group`` and ``survey.team_member``: named groups of agents of the register.
* ``survey.assignee``: who surveys a layer: an agent, a centre, a gouvernorat or a named group.
* ``survey.capture``: what a phone sent, as it is (no check on the phone): the place, its accuracy, the card values.
* ``survey.point``: the points the server draws from the captures (merged within the radius, weighted by accuracy),
  the points of the layer called up and the points the administrator adds; their state up to «approved».
* ``survey.conflict``: the table of conflicts (two layers at one place, a borderline distance, a weak accuracy, a
  difference between merged captures, a withdrawal after approval, a point of a file that changes the card of an
  approved point) and how each was settled.

Row level security: the layers, the groups, the points and the conflicts are national (written by the national staff
or by the server's own computation); the captures follow the gouvernorat of the agent who sent them.

Revision ID: 0122_field_survey
Revises: 0121_building_cards
Create Date: 2026-11-16
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0122_field_survey"
down_revision: str | None = "0121_building_cards"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_STAFF = "ehimaya.scope() IN ('system', 'national', 'gouvernorat')"
_WRITE = "ehimaya.scope() IN ('system', 'national')"

_NATIONAL = ("preset", "layer", "team_group", "team_member", "assignee", "point", "conflict")

UPGRADE = (
    """
CREATE SCHEMA IF NOT EXISTS survey;

CREATE TABLE survey.layer (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    key               text NOT NULL UNIQUE CHECK (key ~ '^[a-z][a-z0-9_]{1,39}$'),
    name              text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    one               text NOT NULL CHECK (char_length(one) BETWEEN 1 AND 60),
    colour            text NOT NULL DEFAULT '#1565C0' CHECK (colour ~ '^#[0-9A-Fa-f]{6}$'),
    icon              text NOT NULL DEFAULT 'pin',
    radius_m          smallint NOT NULL DEFAULT 50 CHECK (radius_m BETWEEN 5 AND 500),
    accuracy_m        smallint NOT NULL DEFAULT 30 CHECK (accuracy_m BETWEEN 5 AND 200),
    area              smallint[] NOT NULL DEFAULT '{}',
    campaign          text NOT NULL DEFAULT '' CHECK (char_length(campaign) <= 120),
    fields            jsonb NOT NULL DEFAULT '[]',
    -- The layer of the map it was called up from; publishing updates that layer as a new version.
    source_layer_key  text,
    -- The layer of the map it is published as (the source layer, or one created at the first publication).
    target_layer_key  text,
    team              text[] NOT NULL DEFAULT '{}',
    team_names        jsonb NOT NULL DEFAULT '{}',
    -- The administrator reveals the «delete» button of this layer to its mapping team, or withholds it.
    team_can_delete   boolean NOT NULL DEFAULT false,
    status            text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    published_version integer NOT NULL DEFAULT 0,
    published_at      timestamptz,
    published_by_name text,
    shown             boolean NOT NULL DEFAULT false,
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE survey.preset (
    key             text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{1,39}$'),
    name            text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 120),
    radius_m        smallint NOT NULL CHECK (radius_m BETWEEN 5 AND 500),
    fields          jsonb NOT NULL DEFAULT '[]',
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE survey.team_group (
    id         uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name       text NOT NULL UNIQUE CHECK (char_length(name) BETWEEN 1 AND 120),
    created_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE survey.team_member (
    group_id uuid NOT NULL REFERENCES survey.team_group(id) ON DELETE CASCADE,
    agent_id uuid NOT NULL REFERENCES inv.agent(id) ON DELETE CASCADE,
    PRIMARY KEY (group_id, agent_id)
);

CREATE TABLE survey.assignee (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    layer_id         uuid NOT NULL REFERENCES survey.layer(id) ON DELETE CASCADE,
    kind             text NOT NULL CHECK (kind IN ('agent', 'unit', 'gouvernorat', 'group')),
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE CASCADE,
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    group_id         uuid REFERENCES survey.team_group(id) ON DELETE CASCADE,
    created_at       timestamptz NOT NULL DEFAULT now(),
    CHECK ((kind = 'agent') = (agent_id IS NOT NULL) AND (kind = 'unit') = (unit_id IS NOT NULL)
           AND (kind = 'gouvernorat') = (gouvernorat_code IS NOT NULL) AND (kind = 'group') = (group_id IS NOT NULL))
);
CREATE INDEX ix_survey_assignee_layer ON survey.assignee (layer_id);

CREATE TABLE survey.point (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    layer_id         uuid NOT NULL REFERENCES survey.layer(id) ON DELETE CASCADE,
    number           integer NOT NULL,
    lat              double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lon              double precision NOT NULL CHECK (lon BETWEEN -180 AND 180),
    accuracy_m       real,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    delegation_id    integer REFERENCES geo.delegation(id),
    "values"         jsonb NOT NULL DEFAULT '{}',
    origin           text NOT NULL CHECK (origin IN ('field', 'existing', 'admin', 'team')),
    feature_ref      text,
    -- The capture it grew from: the server's computation keeps the same point for it.
    seed_capture_id  uuid,
    -- Set by a decision (approval, split, merge, move, rejection): the computation no longer moves its captures.
    locked           boolean NOT NULL DEFAULT false,
    -- Its place was chosen by hand (moved, or merged at the place of one point): the captures no longer move it.
    place_fixed      boolean NOT NULL DEFAULT false,
    state            text NOT NULL DEFAULT 'proposed' CHECK (state IN ('proposed', 'approved', 'rejected')),
    moved_from       text,
    decided_by_name  text,
    decided_at       timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (layer_id, number)
);

CREATE TABLE survey.capture (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    client_id        uuid NOT NULL UNIQUE,
    layer_id         uuid NOT NULL REFERENCES survey.layer(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE SET NULL,
    agent_name       text,
    subject          text NOT NULL,
    lat              double precision NOT NULL CHECK (lat BETWEEN -90 AND 90),
    lon              double precision NOT NULL CHECK (lon BETWEEN -180 AND 180),
    accuracy_m       real NOT NULL CHECK (accuracy_m >= 0),
    captured_at      timestamptz NOT NULL,
    received_at      timestamptz NOT NULL DEFAULT now(),
    "values"         jsonb NOT NULL DEFAULT '{}',
    status           text NOT NULL DEFAULT 'ok' CHECK (status IN ('ok', 'weak', 'withdrawn')),
    weak_decision    text CHECK (weak_decision IN ('accepted', 'rejected')),
    withdrawn_at     timestamptz,
    point_id         uuid REFERENCES survey.point(id) ON DELETE SET NULL,
    pinned           boolean NOT NULL DEFAULT false
);
CREATE INDEX ix_survey_capture_layer ON survey.capture (layer_id);
CREATE INDEX ix_survey_capture_subject ON survey.capture (subject, received_at DESC);

CREATE TABLE survey.conflict (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    key             text NOT NULL UNIQUE,
    kind            text NOT NULL CHECK (kind IN ('cross', 'border', 'weak', 'diff', 'withdrawn', 'update')),
    layer_id        uuid NOT NULL REFERENCES survey.layer(id) ON DELETE CASCADE,
    point_id        uuid REFERENCES survey.point(id) ON DELETE CASCADE,
    other_point_id  uuid REFERENCES survey.point(id) ON DELETE CASCADE,
    capture_id      uuid REFERENCES survey.capture(id) ON DELETE CASCADE,
    distance_m      real,
    detail          jsonb NOT NULL DEFAULT '{}',
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'resolved')),
    resolution      text,
    resolved_by_name text,
    resolved_at     timestamptz,
    created_at      timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_survey_conflict_layer ON survey.conflict (layer_id, status);

ALTER TABLE survey.capture ENABLE ROW LEVEL SECURITY;
"""
    + f"CREATE POLICY capture_all ON survey.capture USING ({_OWN}) WITH CHECK ({_OWN});\n"
    + "".join(
        f"""ALTER TABLE survey.{t} ENABLE ROW LEVEL SECURITY;
CREATE POLICY {t}_select ON survey.{t} FOR SELECT USING ({_STAFF});
CREATE POLICY {t}_insert ON survey.{t} FOR INSERT WITH CHECK ({_WRITE});
CREATE POLICY {t}_update ON survey.{t} FOR UPDATE USING ({_WRITE}) WITH CHECK ({_WRITE});
CREATE POLICY {t}_delete ON survey.{t} FOR DELETE USING ({_WRITE});
"""
        for t in _NATIONAL
    )
    + """
SELECT audit.journal_attach('survey.preset', false);
SELECT audit.journal_attach('survey.layer', false);
SELECT audit.journal_attach('survey.assignee', false);
SELECT audit.journal_attach('survey.point', false);
SELECT audit.journal_attach('survey.conflict', false);
SELECT audit.journal_attach('survey.capture', false);
SELECT audit.journal_attach('survey.team_group', false);
SELECT audit.journal_attach('survey.team_member', false);
"""
)

DOWNGRADE = """
DROP SCHEMA survey CASCADE;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
