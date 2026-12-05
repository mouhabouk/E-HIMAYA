"""The forecasts issued, kept, and what was observed after them: the skill of the weather suggestions (reports 15-21,
report 20, ط3 and ط4; approved by Yamen 2026-12-05).

* ``weather.forecast_issue``: for each gouvernorat and metric, the highest value the forecast of a day (``issued_on``)
  gave for each coming day (``valid_day``). The next refresh no longer overwrites what was forecast: the day's last
  issue is kept, one row per (issue day, valid day).
* ``weather.observed_day``: the highest value observed on a day, per gouvernorat and metric.

Both are read by the monthly skill report (probability of detection, false alarm ratio, lead time) and are pruned
after ``KEEP_DAYS``.

Revision ID: 0165_forecast_skill
Revises: 0164_org_ack_reminder
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0165_forecast_skill"
down_revision: str | None = "0164_org_ack_reminder"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE weather.forecast_issue (
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    metric           text NOT NULL CHECK (metric IN ('fire_danger', 'wind_gust', 'rain_24h', 'rain_1h')),
    valid_day        date NOT NULL,
    issued_on        date NOT NULL CHECK (issued_on <= valid_day),
    value            real NOT NULL,
    issued_at        timestamptz NOT NULL DEFAULT now(),
    simulated        boolean NOT NULL DEFAULT false,
    PRIMARY KEY (gouvernorat_code, metric, valid_day, issued_on)
);
CREATE INDEX ix_forecast_issue_day ON weather.forecast_issue (valid_day);

CREATE TABLE weather.observed_day (
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    metric           text NOT NULL CHECK (metric IN ('fire_danger', 'wind_gust', 'rain_24h', 'rain_1h')),
    day              date NOT NULL,
    value            real NOT NULL,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    simulated        boolean NOT NULL DEFAULT false,
    PRIMARY KEY (gouvernorat_code, metric, day)
);
CREATE INDEX ix_observed_day_day ON weather.observed_day (day);
"""

DOWNGRADE = """
DROP TABLE weather.observed_day;
DROP TABLE weather.forecast_issue;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
