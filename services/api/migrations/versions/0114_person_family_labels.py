"""Victim detection (Yamen 2026-11-15, proposal «مقترح تدريب كشف الضحايا»): the labels of the person family.

The search-and-rescue detector (``person-sar``, services/vision/training/SAR.md) tells apart a person lying on the
ground, a person in water and a body part (30 % or less of the person visible), next to ``person``. They are stored
like the other detections of a frame or an image; they stay suggestions for the operator (FR-C-11) and never raise
an alert by themselves.

Revision ID: 0114_person_family_labels
Revises: 0113_bridge_offline
Create Date: 2026-11-15
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0114_person_family_labels"
down_revision: str | None = "0113_bridge_offline"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE reports.stream_detection DROP CONSTRAINT ck_stream_detection_label;
ALTER TABLE reports.stream_detection ADD CONSTRAINT ck_stream_detection_label
    CHECK (label IN ('fire', 'smoke', 'person', 'person_lying', 'person_in_water', 'body_part'));
"""

DOWNGRADE = """
-- Nothing is lost: the finer labels fall back to the person they describe.
UPDATE reports.stream_detection SET label = 'person' WHERE label IN ('person_lying', 'person_in_water', 'body_part');
ALTER TABLE reports.stream_detection DROP CONSTRAINT ck_stream_detection_label;
ALTER TABLE reports.stream_detection ADD CONSTRAINT ck_stream_detection_label
    CHECK (label IN ('fire', 'smoke', 'person'));
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
