"""Who sees what (Yamen 2026-11-17, additions/34-visibility-audiences): the administrator's rules reach groups of
agents, and a rule may close a list for everyone in one gouvernorat.

* ``access.audience``: a centre, a team or a named list of agents; a team named by its shift label also takes in the
  field agents of its gouvernorat on that shift.
* ``access.audience_member``: the accounts the administrator put in a group.
* ``access.feature_rule``: three new targets (``centre``, ``team``, ``list``: the target is the group's id), and a rule
  for everyone may name one gouvernorat (a softer hiding the exceptions open; only a rule for everyone in every
  gouvernorat stops a page or an axis for all).

Row level security: system scope only, like the rules.

Revision ID: 0125_feature_audiences
Revises: 0124_hospital_capacity
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0125_feature_audiences"
down_revision: str | None = "0124_hospital_capacity"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE access.audience (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind             text NOT NULL CHECK (kind IN ('centre', 'team', 'list')),
    name             text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 120),
    description      text CHECK (char_length(description) <= 500),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    unit_id          uuid REFERENCES ops.unit(id),
    team_label       text CHECK (char_length(team_label) BETWEEN 1 AND 80),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_by_name  text,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    archived_at      timestamptz,
    CONSTRAINT ck_audience_team_label CHECK (team_label IS NULL OR kind = 'team'),
    CONSTRAINT ck_audience_unit CHECK (unit_id IS NULL OR kind = 'centre')
);
CREATE UNIQUE INDEX ux_audience_name ON access.audience (kind, lower(name)) WHERE archived_at IS NULL;

CREATE TABLE access.audience_member (
    audience_id   uuid NOT NULL REFERENCES access.audience(id) ON DELETE CASCADE,
    subject       text NOT NULL CHECK (char_length(subject) BETWEEN 1 AND 255),
    subject_name  text,
    added_by_name text,
    added_at      timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (audience_id, subject)
);
CREATE INDEX ix_audience_member_subject ON access.audience_member (subject);

ALTER TABLE access.audience ENABLE ROW LEVEL SECURITY;
CREATE POLICY audience_system ON access.audience
    USING (ehimaya.scope() = 'system') WITH CHECK (ehimaya.scope() = 'system');
ALTER TABLE access.audience_member ENABLE ROW LEVEL SECURITY;
CREATE POLICY audience_member_system ON access.audience_member
    USING (ehimaya.scope() = 'system') WITH CHECK (ehimaya.scope() = 'system');

SELECT audit.journal_attach('access.audience', true);
SELECT audit.journal_attach('access.audience_member', true);

ALTER TABLE access.feature_rule DROP CONSTRAINT feature_rule_target_kind_check;
ALTER TABLE access.feature_rule ADD CONSTRAINT feature_rule_target_kind_check
    CHECK (target_kind IN ('user', 'role', 'everyone', 'centre', 'team', 'list'));
ALTER TABLE access.feature_rule DROP CONSTRAINT ck_feature_rule_user_scope;
ALTER TABLE access.feature_rule ADD CONSTRAINT ck_feature_rule_user_scope
    CHECK (target_kind IN ('role', 'everyone') OR gouvernorat_code IS NULL);
"""

DOWNGRADE = """
DELETE FROM access.feature_rule WHERE target_kind IN ('centre', 'team', 'list')
    OR (target_kind = 'everyone' AND gouvernorat_code IS NOT NULL);
ALTER TABLE access.feature_rule DROP CONSTRAINT ck_feature_rule_user_scope;
ALTER TABLE access.feature_rule ADD CONSTRAINT ck_feature_rule_user_scope
    CHECK (target_kind = 'role' OR gouvernorat_code IS NULL);
ALTER TABLE access.feature_rule DROP CONSTRAINT feature_rule_target_kind_check;
ALTER TABLE access.feature_rule ADD CONSTRAINT feature_rule_target_kind_check
    CHECK (target_kind IN ('user', 'role', 'everyone'));
DROP TABLE access.audience_member;
DROP TABLE access.audience;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
