"""The body owning a watch tower and its keeper; the silence of a sensor or a tower told to the room (reports 15-21,
report 19, ب1 and ب6; approved by Yamen 2026-12-05).

* ``reports.camera_tower`` gains the partner body that owns it (the forests administration, from the one register of
  bodies, ``liaison.body``), the keeper's name and phone.
* ``silence_alerted_at`` on the sensor and the tower: when the room was last told the device went silent, so it is
  told once per silence (again after the device spoke and fell silent anew).

Revision ID: 0163_tower_owner_silence
Revises: 0162_incident_lessons
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0163_tower_owner_silence"
down_revision: str | None = "0162_incident_lessons"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE reports.camera_tower
    ADD COLUMN owner_body_id uuid REFERENCES liaison.body (id) ON DELETE SET NULL,
    ADD COLUMN keeper_name text CHECK (keeper_name IS NULL OR char_length(keeper_name) <= 100),
    ADD COLUMN keeper_phone text CHECK (keeper_phone IS NULL OR char_length(keeper_phone) <= 30),
    ADD COLUMN silence_alerted_at timestamptz;
ALTER TABLE sensor.device ADD COLUMN silence_alerted_at timestamptz;
"""

DOWNGRADE = """
ALTER TABLE sensor.device DROP COLUMN silence_alerted_at;
ALTER TABLE reports.camera_tower
    DROP COLUMN silence_alerted_at,
    DROP COLUMN keeper_phone,
    DROP COLUMN keeper_name,
    DROP COLUMN owner_body_id;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
