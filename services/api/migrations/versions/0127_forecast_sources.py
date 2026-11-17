"""Extra forecasting sources, OS23 (Yamen 2026-11-17; additions/35-forecast-sources, docs/phase-os23/design-os23.md).

* ``weather.river_point``: the river points of the GloFAS discharge forecast (14 to start, on the main oueds of the
  north and the centre), with the return-period thresholds of their discharge (2, 5, 20 years) once computed.
* ``weather.river_forecast``: one GloFAS issue per point and day, the statistics of its members for 30 days and the
  level they give (the flood advisory reads the latest).
* ``weather.rain_month``: the rain of each month at a weather grid point, the input of the SPI.
* ``weather.spi``: the standardized precipitation index of a grid point over 1, 3, 6 or 12 months.
* ``weather.source_key``: the Copernicus EWDS token and the Open-Meteo key, encrypted at rest.

National reference data, like the weather grid: no row level security.

Revision ID: 0127_forecast_sources
Revises: 0126_incident_sites
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0127_forecast_sources"
down_revision: str | None = "0126_incident_sites"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# key, name (ar, fr, en), river (ar, fr, en), lon, lat, typical yearly peak m3/s (simulator only)
POINTS = (
    ("medjerda_ghardimaou", ("غار الدماء", "Ghardimaou", "Ghardimaou"), ("مجردة", "Medjerda", "Medjerda"), 8.44, 36.45, 160),
    ("medjerda_jendouba", ("جندوبة", "Jendouba", "Jendouba"), ("مجردة", "Medjerda", "Medjerda"), 8.78, 36.50, 320),
    ("mellegue_k13", ("ملاق (K13)", "Mellègue (K13)", "Mellegue (K13)"), ("وادي ملاق", "Oued Mellègue", "Mellegue"), 8.66, 36.13, 280),
    ("medjerda_bousalem", ("بوسالم", "Bou Salem", "Bou Salem"), ("مجردة", "Medjerda", "Medjerda"), 8.97, 36.61, 520),
    ("tessa", ("تاسة", "Tessa", "Tessa"), ("وادي تاسة", "Oued Tessa", "Tessa"), 9.08, 36.33, 190),
    ("siliana", ("سليانة", "Siliana", "Siliana"), ("وادي سليانة", "Oued Siliana", "Siliana"), 9.37, 36.08, 210),
    ("medjerda_medjez", ("مجاز الباب", "Medjez el-Bab", "Medjez el-Bab"), ("مجردة", "Medjerda", "Medjerda"), 9.61, 36.65, 760),
    ("medjerda_tebourba", ("طبربة (البطان)", "Tebourba (El Battan)", "Tebourba (El Battan)"), ("مجردة", "Medjerda", "Medjerda"), 9.84, 36.81, 820),
    ("miliane_mornag", ("مرناق", "Mornag", "Mornag"), ("وادي مليان", "Oued Miliane", "Miliane"), 10.29, 36.68, 340),
    ("chiba_grombalia", ("قرمبالية", "Grombalia", "Grombalia"), ("وادي الشيبة", "Oued Chiba", "Chiba"), 10.55, 36.59, 120),
    ("nebhana", ("الوسلاتية", "Oueslatia", "Oueslatia"), ("وادي نبهانة", "Oued Nebhana", "Nebhana"), 10.02, 35.88, 260),
    ("zeroud_sidisaad", ("سيدي سعد", "Sidi Saad", "Sidi Saad"), ("وادي زرود", "Oued Zeroud", "Zeroud"), 9.70, 35.37, 900),
    ("merguellil", ("حفوز", "Haffouz", "Haffouz"), ("وادي مرق الليل", "Oued Merguellil", "Merguellil"), 9.68, 35.65, 380),
    ("hatab_kasserine", ("القصرين", "Kasserine", "Kasserine"), ("وادي الحطب", "Oued El Hatab", "El Hatab"), 8.83, 35.17, 300),
)  # fmt: skip


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def _row(p: tuple) -> str:  # type: ignore[type-arg]
    key, name, river, lon, lat, peak = p
    n = f"jsonb_build_object('ar', {_q(name[0])}, 'fr', {_q(name[1])}, 'en', {_q(name[2])})"
    r = f"jsonb_build_object('ar', {_q(river[0])}, 'fr', {_q(river[1])}, 'en', {_q(river[2])})"
    return f"({_q(key)}, {n}, {r}, {lat}, {lon}, {peak})"


VALUES = ",\n    ".join(_row(p) for p in POINTS)

# The metrics of an alert suggestion as migration 0070 left them.
_METRICS = (
    "'fire_danger', 'wind_gust', 'rain_24h', 'rain_1h', 'sensor_rain_1h', 'sensor_water_level', 'sensor_temperature', "
    "'tower_fire', 'tower_smoke'"
)

UPGRADE = f"""
CREATE TABLE weather.river_point (
    id                   serial PRIMARY KEY,
    key                  text NOT NULL UNIQUE CHECK (key ~ '^[a-z0-9_]{{2,60}}$'),
    name                 jsonb NOT NULL,
    river                jsonb NOT NULL,
    lat                  double precision NOT NULL CHECK (lat BETWEEN 30 AND 38),
    lon                  double precision NOT NULL CHECK (lon BETWEEN 7 AND 12),
    location             geography(POINT, 4326) NOT NULL,
    gouvernorat_code     smallint REFERENCES geo.gouvernorat(code),
    sim_mean_max         real NOT NULL DEFAULT 200 CHECK (sim_mean_max > 0),
    rp2                  real,
    rp5                  real,
    rp20                 real,
    thresholds_source    text CHECK (char_length(thresholds_source) <= 120),
    thresholds_years     smallint,
    thresholds_simulated boolean NOT NULL DEFAULT false,
    enabled              boolean NOT NULL DEFAULT true,
    next_fetch_at        timestamptz NOT NULL DEFAULT now(),
    attempts             smallint NOT NULL DEFAULT 0,
    updated_by           text,
    updated_at           timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_river_point_thresholds CHECK (
        (rp2 IS NULL AND rp5 IS NULL AND rp20 IS NULL) OR (rp2 <= rp5 AND rp5 <= rp20)
    )
);
CREATE INDEX ix_river_point_location ON weather.river_point USING gist (location);
INSERT INTO weather.river_point (key, name, river, lat, lon, sim_mean_max, location)
SELECT v.key, v.name, v.river, v.lat, v.lon, v.peak,
       ST_SetSRID(ST_MakePoint(v.lon, v.lat), 4326)::geography
FROM (VALUES
    {VALUES}
) AS v(key, name, river, lat, lon, peak);
UPDATE weather.river_point p SET gouvernorat_code = g.code
FROM geo.gouvernorat g
WHERE g.boundary IS NOT NULL AND ST_Contains(g.boundary, ST_SetSRID(ST_MakePoint(p.lon, p.lat), 4326));

CREATE TABLE weather.river_forecast (
    point_id      integer NOT NULL REFERENCES weather.river_point(id) ON DELETE CASCADE,
    issued_on     date NOT NULL,
    days          jsonb NOT NULL,
    members       smallint NOT NULL CHECK (members > 0),
    level         text NOT NULL CHECK (level IN ('minimal', 'low', 'moderate', 'high')),
    level_day     smallint,
    probability   real NOT NULL DEFAULT 0 CHECK (probability BETWEEN 0 AND 1),
    return_period smallint CHECK (return_period IN (2, 5, 20)),
    source        text NOT NULL CHECK (char_length(source) BETWEEN 1 AND 120),
    simulated     boolean NOT NULL DEFAULT false,
    fetched_at    timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (point_id, issued_on)
);
CREATE INDEX ix_river_forecast_issued ON weather.river_forecast (issued_on DESC);

CREATE TABLE weather.rain_month (
    point_id  integer NOT NULL REFERENCES weather.grid_point(id) ON DELETE CASCADE,
    year      smallint NOT NULL,
    month     smallint NOT NULL CHECK (month BETWEEN 1 AND 12),
    mm        real NOT NULL CHECK (mm >= 0),
    source    text NOT NULL CHECK (char_length(source) BETWEEN 1 AND 120),
    simulated boolean NOT NULL DEFAULT false,
    PRIMARY KEY (point_id, year, month)
);

CREATE TABLE weather.spi (
    point_id    integer NOT NULL REFERENCES weather.grid_point(id) ON DELETE CASCADE,
    scale       smallint NOT NULL CHECK (scale IN (1, 3, 6, 12)),
    year        smallint NOT NULL,
    month       smallint NOT NULL CHECK (month BETWEEN 1 AND 12),
    value       real NOT NULL CHECK (value BETWEEN -3.09 AND 3.09),
    rain_mm     real NOT NULL CHECK (rain_mm >= 0),
    normal_mm   real,
    first_year  smallint NOT NULL,
    last_year   smallint NOT NULL,
    simulated   boolean NOT NULL DEFAULT false,
    computed_at timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (point_id, scale, year, month)
);
CREATE INDEX ix_spi_month ON weather.spi (scale, year DESC, month DESC);

CREATE TABLE weather.source_key (
    key              text PRIMARY KEY CHECK (key IN ('glofas_ewds', 'open_meteo')),
    api_key          bytea,
    last_test_ok     boolean,
    last_test_at     timestamptz,
    last_test_detail text CHECK (char_length(last_test_detail) <= 200),
    updated_by       text,
    updated_at       timestamptz NOT NULL DEFAULT now()
);

SELECT audit.journal_attach('weather.river_point', false);

-- The river discharge joins the metrics of an alert suggestion.
ALTER TABLE weather.alert_suggestion DROP CONSTRAINT ck_suggestion_metric;
ALTER TABLE weather.alert_suggestion ADD CONSTRAINT ck_suggestion_metric
    CHECK (metric IN ({_METRICS}, 'river_discharge'));
"""  # noqa: S608 (constant SQL, nothing is interpolated from input)

DOWNGRADE = f"""
DELETE FROM weather.alert_suggestion WHERE metric = 'river_discharge';
ALTER TABLE weather.alert_suggestion DROP CONSTRAINT ck_suggestion_metric;
ALTER TABLE weather.alert_suggestion ADD CONSTRAINT ck_suggestion_metric CHECK (metric IN ({_METRICS}));
DROP TABLE weather.source_key;
DROP TABLE weather.spi;
DROP TABLE weather.rain_month;
DROP TABLE weather.river_forecast;
DROP TABLE weather.river_point;
"""  # noqa: S608 (constants only, no input)


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
