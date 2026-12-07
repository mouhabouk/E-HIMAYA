"""Who signed in to Grafana, so the permissions catalogue reaches inside it (Yamen 2026-12-07: «أريد إلحاق محتويات Grafana
ضمن الاعدادات مدير النظام يقرر ما يظهره لكل دور أو حساب»).

``access.grafana_viewer``: one row per staff account that signed in to Grafana (written by
``GET /api/v1/monitoring/grafana-user`` at each sign-in): its Grafana login, its Keycloak subject, its roles and its
scope (gouvernorat, NULL national). The worker's loop «statistics» reads these rows every 30 seconds and publishes, for
each account, the statistics the catalogue leaves to it and the gouvernorats of its scope (ehimaya_grafana_allow,
ehimaya_grafana_scope): a rule changed in the permissions page reaches Grafana within a minute, without a new sign-in.
No token, no name, no address: what the catalogue's rules match on, nothing more.

Revision ID: 0177_grafana_viewer
Revises: 0176_call_transcript
Create Date: 2026-12-07
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0177_grafana_viewer"
down_revision: str | None = "0176_call_transcript"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE access.grafana_viewer (
    login text PRIMARY KEY,
    subject text NOT NULL,
    roles text[] NOT NULL DEFAULT '{}',
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    signed_in_at timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_grafana_viewer_signed_in_at ON access.grafana_viewer (signed_in_at);
"""

DOWNGRADE = """
DROP TABLE IF EXISTS access.grafana_viewer;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
