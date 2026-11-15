"""The institution is told when its camera bridge goes silent (Yamen 2026-11-15).

``reports.live_stream`` gains ``bridge_offline_at`` (when the institution was told that the bridge of this camera stopped
answering, NULL while it answers) and ``bridge_offline_reason``: ``silent`` (no heartbeat for
``orgs.bridge_offline_minutes``: the computer, the power or the internet) or ``stopped`` (the bridge said it was being
stopped: the computer shut down or the service stopped). Only the institution is told: the bridge is inside it and under
its responsibility; the Civil Protection is a partner of the warning, not an insurer, and its room is not informed.

Revision ID: 0113_bridge_offline
Revises: 0112_camera_licenses
Create Date: 2026-11-15
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0113_bridge_offline"
down_revision: str | None = "0112_camera_licenses"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE reports.live_stream
    ADD COLUMN bridge_offline_at timestamptz,
    ADD COLUMN bridge_offline_reason text CHECK (bridge_offline_reason IN ('silent', 'stopped')),
    ADD CONSTRAINT ck_live_stream_bridge_offline CHECK ((bridge_offline_at IS NULL) = (bridge_offline_reason IS NULL));
CREATE INDEX ix_live_stream_bridge_watch ON reports.live_stream (bridge_seen_at)
    WHERE origin = 'org' AND bridge_offline_at IS NULL AND bridge_seen_at IS NOT NULL;
"""

DOWNGRADE = """
DROP INDEX IF EXISTS reports.ix_live_stream_bridge_watch;
ALTER TABLE reports.live_stream
    DROP CONSTRAINT IF EXISTS ck_live_stream_bridge_offline,
    DROP COLUMN IF EXISTS bridge_offline_reason,
    DROP COLUMN IF EXISTS bridge_offline_at;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
