"""The trial space of the training centre: the Office's own archive of intervention photos and videos (Yamen
2026-11-16, docs/learning.md §7).

* ``ai.archive_batch``: one intervention of the archive brought into the platform for one training (fire and smoke, or
  victims), with its kind of material (photos or videos, and for videos the interval of the frames the trainer
  extracts), the reference of the Office's written consent, and whether it is a simulated trial batch [SIM].
* ``ai.archive_item``: one file of a batch, in the on-premises object store (``archive/…``), with its SHA-256 (the
  same file is never brought twice) and whether it was drawn into the training sample.

The side of a batch (train or held-out) is fixed from a hash of its id, so one intervention never straddles the two.
National reference data of the AI administrators: row level security keeps it to the national scope.

Revision ID: 0117_learning_archive
Revises: 0116_fire_readiness
Create Date: 2026-11-16
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0117_learning_archive"
down_revision: str | None = "0116_fire_readiness"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE ai.archive_batch (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    task              text NOT NULL CHECK (task IN ('fire_smoke', 'victims')),
    media_kind        text NOT NULL CHECK (media_kind IN ('image', 'video')),
    intervention      text NOT NULL CHECK (char_length(intervention) BETWEEN 1 AND 120),
    occurred_on       date,
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    consent_ref       text NOT NULL CHECK (char_length(consent_ref) BETWEEN 1 AND 120),
    frame_every_s     smallint CHECK (frame_every_s IN (1, 2)),
    simulated         boolean NOT NULL DEFAULT false,
    created_by        text NOT NULL,
    created_by_name   text NOT NULL,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_archive_batch_frames CHECK ((media_kind = 'video') = (frame_every_s IS NOT NULL))
);
CREATE INDEX ix_archive_batch_task ON ai.archive_batch (task, created_at DESC);

CREATE TABLE ai.archive_item (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    batch_id      uuid NOT NULL REFERENCES ai.archive_batch(id) ON DELETE CASCADE,
    object_key    text NOT NULL UNIQUE,
    content_type  text NOT NULL,
    bytes         bigint NOT NULL CHECK (bytes > 0),
    sha256        text NOT NULL UNIQUE CHECK (sha256 ~ '^[0-9a-f]{64}$'),
    in_sample     boolean NOT NULL DEFAULT false,
    sampled_at    timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_archive_item_batch ON ai.archive_item (batch_id);
CREATE INDEX ix_archive_item_sample ON ai.archive_item (batch_id) WHERE in_sample;

ALTER TABLE ai.archive_batch ENABLE ROW LEVEL SECURITY;
CREATE POLICY archive_batch_all ON ai.archive_batch FOR ALL USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());
ALTER TABLE ai.archive_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY archive_item_all ON ai.archive_item FOR ALL USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());

-- The intervention's free text may name people: its journal entries are personal.
SELECT audit.journal_attach('ai.archive_batch', true);
SELECT audit.journal_attach('ai.archive_item', false);
"""

DOWNGRADE = """
DROP TABLE ai.archive_item;
DROP TABLE ai.archive_batch;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
