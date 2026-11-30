"""Stops outside the stations (Yamen 2026-11-30, additions/gasoil-app/review-ar.md): the places a tracked vehicle stood
still for a while far from any unit or excluded site, set against the interventions recorded for it.

* ``tracking.stop``: one stop of a vehicle, found from its Traccar path once a day (more than ``stop_min_minutes`` within
  ``stop_radius_m``, farther than ``stop_site_m`` from any unit and any excluded site). Its class (``probable``: a
  probable intervention, up to ``stop_long_hours``; ``long``: a long stop to check), the mission it falls in when the
  vehicle had one (``recorded``), an intervention recorded nearby at that time, and the room's review (an intervention
  recorded afterwards, or not an intervention and why). A reviewed stop is closed (قاعدة الغلق). Only the stop is kept,
  never the path.
* ``tracking.stop_site``: the places the system administrator excludes besides the units (a workshop, a lodging, an
  advanced post, a fuel station...), with their own radius if needed; archived rather than deleted.
* ``tracking.settings``: the thresholds, set nationally (5 min, 150 m, 500 m, 4 h, and 15 min for the decision window).

Revision ID: 0142_tracking_stops
Revises: 0141_field_drawing
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0142_tracking_stops"
down_revision: str | None = "0141_field_drawing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
ALTER TABLE tracking.settings
    ADD COLUMN stop_min_minutes   smallint NOT NULL DEFAULT 5 CHECK (stop_min_minutes BETWEEN 1 AND 120),
    ADD COLUMN stop_radius_m      smallint NOT NULL DEFAULT 150 CHECK (stop_radius_m BETWEEN 20 AND 2000),
    ADD COLUMN stop_site_m        smallint NOT NULL DEFAULT 500 CHECK (stop_site_m BETWEEN 50 AND 10000),
    ADD COLUMN stop_long_hours    smallint NOT NULL DEFAULT 4 CHECK (stop_long_hours BETWEEN 1 AND 48),
    ADD COLUMN stop_alert_minutes smallint NOT NULL DEFAULT 15 CHECK (stop_alert_minutes BETWEEN 1 AND 600),
    ADD COLUMN stops_scanned_on   date;

CREATE TABLE tracking.stop_site (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    name             text NOT NULL CHECK (char_length(btrim(name)) BETWEEN 2 AND 120),
    kind             text NOT NULL CHECK (kind IN ('workshop', 'lodging', 'advanced_post', 'fuel_station', 'admin',
                                                   'other')),
    location         geography(Point, 4326) NOT NULL,
    radius_m         smallint CHECK (radius_m BETWEEN 20 AND 10000),
    note             text CHECK (char_length(note) <= 300),
    state            text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'archived')),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_by_name  text,
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_tracking_stop_site_gov ON tracking.stop_site (gouvernorat_code, state);

CREATE TABLE tracking.stop (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resource_id      uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    device_id        integer NOT NULL,
    started_at       timestamptz NOT NULL,
    ended_at         timestamptz NOT NULL,
    minutes          integer NOT NULL CHECK (minutes >= 0),
    location         geography(Point, 4326) NOT NULL,
    lat              double precision NOT NULL,
    lon              double precision NOT NULL,
    site_m           integer,
    class            text NOT NULL CHECK (class IN ('probable', 'long')),
    state            text NOT NULL DEFAULT 'open'
                     CHECK (state IN ('open', 'recorded', 'intervention', 'not_intervention')),
    -- The vehicle's mission the stop falls in (recorded), or the intervention the room names at its review.
    assignment_id    uuid REFERENCES ops.assignment(id) ON DELETE SET NULL,
    incident_id      uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    -- An intervention recorded near the stop at that time, the vehicle not on it: a hint for the review.
    nearby_incident_id uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    reason           text CHECK (reason IN ('refuel', 'workshop', 'meal', 'admin', 'training', 'traffic', 'other')),
    note             text CHECK (char_length(note) <= 300),
    reviewed_by      text,
    reviewed_by_name text,
    reviewed_at      timestamptz,
    found_at         timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (resource_id, started_at),
    CHECK (ended_at >= started_at),
    CHECK (state <> 'intervention' OR incident_id IS NOT NULL),
    CHECK (state <> 'not_intervention' OR reason IS NOT NULL)
);
CREATE INDEX ix_tracking_stop_gov ON tracking.stop (gouvernorat_code, started_at DESC);
CREATE INDEX ix_tracking_stop_open ON tracking.stop (state, started_at DESC) WHERE state = 'open';
CREATE INDEX ix_tracking_stop_resource ON tracking.stop (resource_id, started_at DESC);

ALTER TABLE tracking.stop ENABLE ROW LEVEL SECURITY;
CREATE POLICY stop_all ON tracking.stop USING ({_OWN}) WITH CHECK ({_OWN});
-- The excluded sites of every gouvernorat are read by all (a vehicle crosses borders); each changes its own.
ALTER TABLE tracking.stop_site ENABLE ROW LEVEL SECURITY;
CREATE POLICY stop_site_read ON tracking.stop_site FOR SELECT USING (true);
CREATE POLICY stop_site_insert ON tracking.stop_site FOR INSERT WITH CHECK ({_OWN});
CREATE POLICY stop_site_update ON tracking.stop_site FOR UPDATE USING ({_OWN}) WITH CHECK ({_OWN});
CREATE POLICY stop_site_delete ON tracking.stop_site FOR DELETE USING ({_OWN});
"""

DOWNGRADE = """
DROP TABLE tracking.stop, tracking.stop_site;
ALTER TABLE tracking.settings
    DROP COLUMN stop_min_minutes, DROP COLUMN stop_radius_m, DROP COLUMN stop_site_m, DROP COLUMN stop_long_hours,
    DROP COLUMN stop_alert_minutes, DROP COLUMN stops_scanned_on;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
