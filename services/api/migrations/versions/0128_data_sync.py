"""Data sync across the platform (Yamen 2026-11-17; additions/37-data-sync/plan.md).

* ``sync.client``: the last poll of each screen or phone (account, surface, label), for the administrator's monitor
  «مراقبة المزامنة». A heartbeat, not a change: left out of the change journal like the other streams. What changed is
  never copied here: it is read from the traceability the platform already keeps (``audit.change``, ``audit.log``).
* ``survey.point``: when the place of a layer a survey called up is corrected on the map, its point takes the new card
  and position, and keeps when and by whom (the survey teams see it «approved and up to date»).

Row level security: the monitor is the system administrator's (read through the system scope, as the heartbeats are
written); the survey points keep their policies.

Revision ID: 0128_data_sync
Revises: 0127_forecast_sources
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0128_data_sync"
down_revision: str | None = "0127_forecast_sources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE SCHEMA IF NOT EXISTS sync;

CREATE TABLE sync.client (
    subject          text NOT NULL,
    surface          text NOT NULL CHECK (surface IN ('dashboard', 'centre_screen', 'staff_app', 'survey_app',
                                                      'portal', 'citizen_app')),
    label            text NOT NULL DEFAULT '' CHECK (char_length(label) <= 80),
    name             text,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    cursor           text NOT NULL DEFAULT '',
    last_seen        timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (subject, surface, label)
);
CREATE INDEX ix_sync_client_seen ON sync.client (last_seen DESC);

ALTER TABLE sync.client ENABLE ROW LEVEL SECURITY;
CREATE POLICY client_all ON sync.client
    USING (ehimaya.scope() IN ('system', 'national'))
    WITH CHECK (ehimaya.scope() = 'system');

ALTER TABLE survey.point ADD COLUMN source_synced_at timestamptz;
ALTER TABLE survey.point ADD COLUMN source_synced_by text;
"""

DOWNGRADE = """
ALTER TABLE survey.point DROP COLUMN source_synced_by;
ALTER TABLE survey.point DROP COLUMN source_synced_at;
DROP TABLE sync.client;
DROP SCHEMA sync;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
