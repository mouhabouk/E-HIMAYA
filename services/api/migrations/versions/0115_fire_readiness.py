"""Daily fire readiness level, OS13 (Yamen 2026-11-15; docs/phase-os13/design-os13.md).

* ``weather.fire_zone``: the forest zones, one délégation each, with 5 km² of forest or more in the OSM forest layer
  (38 délégations, computed from ``data/osm/layers/forests_enriched.geojson`` by
  ``scripts/data-prep/fire_zones.py``). A zone can be switched off.
* ``weather.fwi_climate``: per grid point and month, the 50th, 75th, 90th and 97th percentiles of the daily FWI over
  the years of history (Open-Meteo archive, ERA5; simulated [SIM] with the simulated weather).
* ``weather.fire_readiness``: the proposal of a gouvernorat for a day: the level of each zone today, tomorrow and the
  day after, and the human decision (accepted, edited with a reason, refused with a reason). A new forecast that
  changes a level supersedes the current proposal with a new one; nothing is deleted.

Row level security: a proposal follows its gouvernorat, like operations. Zones and climatology are national
reference data.

Revision ID: 0115_fire_readiness
Revises: 0114_person_family_labels
Create Date: 2026-11-15
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0115_fire_readiness"
down_revision: str | None = "0114_person_family_labels"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

# INS code of the délégation, km² of forest, number of forest areas (OSM snapshot 2026-10-27).
ZONES = """
    ('1355', 63.3, 3),
    ('1457', 32.7, 2),
    ('1559', 84.6, 4),
    ('1560', 140.2, 1),
    ('1561', 23.6, 1),
    ('1564', 19.8, 10),
    ('1566', 73.5, 7),
    ('1651', 111.8, 11),
    ('1652', 12.3, 2),
    ('1653', 5.0, 6),
    ('1654', 149.8, 27),
    ('1655', 38.0, 1),
    ('1751', 6.8, 17),
    ('1753', 26.8, 10),
    ('1754', 69.5, 11),
    ('1762', 34.0, 16),
    ('2153', 7.8, 5),
    ('2154', 46.0, 5),
    ('2156', 5.3, 5),
    ('2252', 14.3, 2),
    ('2254', 49.6, 7),
    ('2255', 530.3, 4),
    ('2257', 103.4, 8),
    ('2352', 21.9, 6),
    ('2354', 370.8, 11),
    ('2356', 23.2, 12),
    ('2357', 9.9, 3),
    ('2452', 122.3, 6),
    ('2455', 5.7, 1),
    ('2456', 29.2, 3),
    ('2458', 6.4, 1),
    ('2460', 55.6, 6),
    ('3160', 8.6, 1),
    ('3356', 8.6, 2),
    ('4353', 106.6, 4),
    ('4354', 39.8, 1),
    ('5163', 10.5, 9),
    ('6252', 8.0, 2)
"""

UPGRADE = f"""
CREATE TABLE weather.fire_zone (
    delegation_id    integer PRIMARY KEY REFERENCES geo.delegation(id),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    forest_km2       real NOT NULL CHECK (forest_km2 >= 0),
    forest_areas     smallint NOT NULL DEFAULT 0 CHECK (forest_areas >= 0),
    enabled          boolean NOT NULL DEFAULT true
);
CREATE INDEX ix_fire_zone_gouvernorat ON weather.fire_zone (gouvernorat_code);

INSERT INTO weather.fire_zone (delegation_id, gouvernorat_code, forest_km2, forest_areas)
SELECT d.id, d.gouvernorat_code, z.km2, z.areas
FROM (VALUES {ZONES}) AS z(ins_code, km2, areas)
JOIN geo.delegation d ON d.ins_code = z.ins_code;

CREATE TABLE weather.fwi_climate (
    point_id    integer NOT NULL REFERENCES weather.grid_point(id) ON DELETE CASCADE,
    month       smallint NOT NULL CHECK (month BETWEEN 1 AND 12),
    p50         real NOT NULL,
    p75         real NOT NULL,
    p90         real NOT NULL,
    p97         real NOT NULL,
    days        integer NOT NULL CHECK (days > 0),
    first_year  smallint NOT NULL,
    last_year   smallint NOT NULL,
    source      text NOT NULL CHECK (char_length(source) BETWEEN 1 AND 120),
    simulated   boolean NOT NULL DEFAULT false,
    computed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (point_id, month),
    CONSTRAINT ck_fwi_climate_order CHECK (p50 <= p75 AND p75 <= p90 AND p90 <= p97),
    CONSTRAINT ck_fwi_climate_years CHECK (first_year <= last_year)
);

CREATE TABLE weather.fire_readiness (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    day              date NOT NULL,
    computed_at      timestamptz NOT NULL DEFAULT now(),
    zones            jsonb NOT NULL DEFAULT '[]',
    levels           smallint[] NOT NULL,
    status           text NOT NULL DEFAULT 'pending'
                     CHECK (status IN ('pending', 'accepted', 'edited', 'refused')),
    replaces         uuid REFERENCES weather.fire_readiness(id),
    superseded_at    timestamptz,
    decided_levels   jsonb,
    reason           text CHECK (char_length(reason) <= 600),
    decided_by       text,
    decided_by_name  text CHECK (char_length(decided_by_name) <= 200),
    decided_at       timestamptz,
    reminded_at      timestamptz,
    schedule_items   smallint NOT NULL DEFAULT 0,
    simulated        boolean NOT NULL DEFAULT false,
    CONSTRAINT ck_fire_readiness_levels CHECK (cardinality(levels) = 3),
    CONSTRAINT ck_fire_readiness_reason CHECK (status NOT IN ('edited', 'refused') OR reason IS NOT NULL),
    CONSTRAINT ck_fire_readiness_decided CHECK ((status = 'pending') = (decided_at IS NULL))
);
CREATE UNIQUE INDEX uq_fire_readiness_current ON weather.fire_readiness (gouvernorat_code, day)
    WHERE superseded_at IS NULL;
CREATE INDEX ix_fire_readiness_day ON weather.fire_readiness (day DESC);

ALTER TABLE weather.fire_readiness ENABLE ROW LEVEL SECURITY;
CREATE POLICY fire_readiness_own ON weather.fire_readiness USING ({_OWN}) WITH CHECK ({_OWN});

SELECT audit.journal_attach('weather.fire_zone', false);
SELECT audit.journal_attach('weather.fire_readiness', true);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DROP TABLE weather.fire_readiness;
DROP TABLE weather.fwi_climate;
DROP TABLE weather.fire_zone;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
