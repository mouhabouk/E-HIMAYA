"""The forest sensors (reports 15-21, report 19, ب5; approved by Yamen 2026-12-05).

* ``sensor.device.kind`` accepts ``humidity`` (%), ``wind`` (km/h), ``smoke`` (carbon monoxide, ppm) and
  ``fuel_moisture`` (%). Humidity and fuel moisture are dangerous when they fall: their alarm threshold is below the
  watch one (``sensors.domain.FALLING``), and ``ck_sensor_thresholds`` follows the kind.
* ``weather.alert_suggestion.metric`` accepts the suggestions of these sensors.

Revision ID: 0170_forest_sensors
Revises: 0169_alert_revisions
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0170_forest_sensors"
down_revision: str | None = "0169_alert_revisions"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_METRICS = (
    "'fire_danger', 'wind_gust', 'rain_24h', 'rain_1h', 'sensor_rain_1h', 'sensor_water_level', 'sensor_temperature', "
    "'tower_fire', 'tower_smoke', 'river_discharge'"
)
_FOREST = "'sensor_humidity', 'sensor_wind', 'sensor_smoke', 'sensor_fuel_moisture'"

UPGRADE = f"""
ALTER TABLE sensor.device DROP CONSTRAINT device_kind_check;
ALTER TABLE sensor.device ADD CONSTRAINT device_kind_check
    CHECK (kind IN ('rain_1h', 'water_level', 'temperature', 'humidity', 'wind', 'smoke', 'fuel_moisture'));
ALTER TABLE sensor.device DROP CONSTRAINT ck_sensor_thresholds;
ALTER TABLE sensor.device ADD CONSTRAINT ck_sensor_thresholds CHECK (
    CASE WHEN kind IN ('humidity', 'fuel_moisture') THEN alarm_threshold <= watch_threshold
         ELSE alarm_threshold >= watch_threshold END);
ALTER TABLE weather.alert_suggestion DROP CONSTRAINT ck_suggestion_metric;
ALTER TABLE weather.alert_suggestion ADD CONSTRAINT ck_suggestion_metric CHECK (metric IN ({_METRICS}, {_FOREST}));
"""

DOWNGRADE = f"""
DELETE FROM weather.alert_suggestion WHERE metric IN ({_FOREST});
ALTER TABLE weather.alert_suggestion DROP CONSTRAINT ck_suggestion_metric;
ALTER TABLE weather.alert_suggestion ADD CONSTRAINT ck_suggestion_metric CHECK (metric IN ({_METRICS}));
DELETE FROM sensor.reading WHERE sensor_id IN (SELECT id FROM sensor.device WHERE kind IN ('humidity', 'wind', 'smoke',
    'fuel_moisture'));
DELETE FROM sensor.device WHERE kind IN ('humidity', 'wind', 'smoke', 'fuel_moisture');
ALTER TABLE sensor.device DROP CONSTRAINT ck_sensor_thresholds;
ALTER TABLE sensor.device ADD CONSTRAINT ck_sensor_thresholds CHECK (alarm_threshold >= watch_threshold);
ALTER TABLE sensor.device DROP CONSTRAINT device_kind_check;
ALTER TABLE sensor.device ADD CONSTRAINT device_kind_check CHECK (kind IN ('rain_1h', 'water_level', 'temperature'));
"""  # noqa: S608


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
