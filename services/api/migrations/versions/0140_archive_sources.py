"""Archive the sources that must be kept (قاعدة الأزرار, Yamen 2026-11-19): a sensor, a watch tower, a drone or a river
point leaves the lists and the map but keeps its history (readings, events, telemetry, forecasts).

* ``sensor.device``, ``reports.camera_tower`` and ``weather.river_point`` gain ``state`` (active or archived), the time
  and the name of who archived it. An archived row is closed (app/modules/closed/rules.py): the database refuses its
  changes, the API answers 409 ``closed_record``.
* ``reports.live_stream`` gains the same time and name for the drones (a stream stays open on purpose, rules.py): an
  archived drone's stream is ended by staff and its publish token removed, so it can never publish again.

Revision ID: 0140_archive_sources
Revises: 0139_liaison_exchange
Create Date: 2026-11-19
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0140_archive_sources"
down_revision: str | None = "0139_liaison_exchange"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = ("sensor.device", "reports.camera_tower", "weather.river_point")

UPGRADE = (
    "\n".join(
        f"""
ALTER TABLE {t}
    ADD COLUMN state text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'archived')),
    ADD COLUMN archived_at timestamptz,
    ADD COLUMN archived_by_name text;
"""
        for t in _TABLES
    )
    + """
ALTER TABLE reports.live_stream
    ADD COLUMN archived_at timestamptz,
    ADD COLUMN archived_by_name text;
"""
)

DOWNGRADE = (
    "\n".join(
        f"""
DROP TRIGGER IF EXISTS zz_closed ON {t};
ALTER TABLE {t} DROP COLUMN archived_by_name, DROP COLUMN archived_at, DROP COLUMN state;
"""
        for t in _TABLES
    )
    + """
ALTER TABLE reports.live_stream DROP COLUMN archived_by_name, DROP COLUMN archived_at;
"""
)


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
