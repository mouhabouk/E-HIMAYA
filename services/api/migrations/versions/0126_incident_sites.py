"""Actual incident locations, IL1 (Yamen 2026-11-17; additions/33-incident-locations, docs/phase-il/design-il.md).

* ``ops.incident_site``: one row per intervention, the place where it really happened. It is written when a crew
  presses «وصلت لمكان الحادث» in the staff app: the phone of the FIRST vehicle that arrives (a later vehicle never
  adds a point; an earlier one sent late from a phone without network takes its place). A phone fix weaker than the
  administrator's accuracy (30 m by default) keeps the report position instead, marked approximate. The kind, the
  places (same kind inside the merge radius) and their repeat counters are computed when read, from the
  administrator's setting ``incident_sites``, so a change of radius or of kinds needs no rewrite.
* ``aw.category`` «rep» (حوادث متكررة) and the source «sites»: a recurring place proposed to the dangerous addresses
  (OS8) arrives there pending, and is published only once approved.

Row level security: a location is seen with its intervention.

Revision ID: 0126_incident_sites
Revises: 0125_feature_audiences
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0126_incident_sites"
down_revision: str | None = "0125_feature_audiences"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE ops.incident_site (
    incident_id      uuid PRIMARY KEY REFERENCES ops.incident(id) ON DELETE CASCADE,
    assignment_id    uuid REFERENCES ops.assignment(id) ON DELETE SET NULL,
    resource_id      uuid REFERENCES ops.resource(id) ON DELETE SET NULL,
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE SET NULL,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    at               timestamptz NOT NULL,
    location         geography(POINT, 4326) NOT NULL,
    accuracy_m       real CHECK (accuracy_m >= 0),
    source           text NOT NULL CHECK (source IN ('gps', 'report')),
    approximate      boolean NOT NULL DEFAULT false,
    recorded_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_incident_site_source CHECK ((source = 'report') = approximate)
);
CREATE INDEX ix_incident_site_at ON ops.incident_site (gouvernorat_code, at);
CREATE INDEX ix_incident_site_location ON ops.incident_site USING gist (location);

ALTER TABLE ops.incident_site ENABLE ROW LEVEL SECURITY;
CREATE POLICY incident_site_all ON ops.incident_site
    USING (EXISTS (SELECT 1 FROM ops.incident i WHERE i.id = incident_id))
    WITH CHECK (ehimaya.scope() <> 'none');

SELECT audit.journal_attach('ops.incident_site', false);

ALTER TABLE aw.marker DROP CONSTRAINT marker_source_check;
ALTER TABLE aw.marker ADD CONSTRAINT marker_source_check
    CHECK (source IN ('room', 'team', 'org', 'municipality', 'report', 'citizen', 'sites'));
INSERT INTO aw.category (key, name, icon, colour, personal, radius_m, review_months, team, critical_with, examples,
                         position)
VALUES ('rep', 'حوادث متكررة', 'repeat', 'orange', false, 80, 12, true,
        '{fire,traffic_accident,chemical_leak,flood,landslide}',
        '{"عمارة تتكرر فيها الحرائق","منعرج خطير","تسرب غاز متكرر في الحي"}', 12)
ON CONFLICT (key) DO NOTHING;
"""

DOWNGRADE = """
DELETE FROM aw.marker WHERE source = 'sites' OR category = 'rep';
DELETE FROM aw.category WHERE key = 'rep';
ALTER TABLE aw.marker DROP CONSTRAINT marker_source_check;
ALTER TABLE aw.marker ADD CONSTRAINT marker_source_check
    CHECK (source IN ('room', 'team', 'org', 'municipality', 'report', 'citizen'));
DROP TABLE ops.incident_site;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
