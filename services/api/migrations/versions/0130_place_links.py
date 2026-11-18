"""Places kept twice, linked to their map feature (Yamen 2026-11-18, data sync step 3).

A crisis shelter, a liaison body, a programme point and an institution card each keep their own position, often of a
place the interactive map already holds as a feature. ``feature_id`` links the card to that feature: the map stays the
one source of the place, and when the mapping team moves it, the linked cards follow (``app/modules/sync/links.py``).

* ``crisis.shelter``, ``liaison.body``, ``programme.point``, ``org.organization``: ``feature_id`` (nullable; set to
  null when the feature is removed).
* ``sync.link_dismissal``: a suggestion the administrator set aside, so the review list does not offer it again.

Row level security: the cards keep their policies; the dismissals are the national system administrator's.

Revision ID: 0130_place_links
Revises: 0128_data_sync
Create Date: 2026-11-18
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0130_place_links"
down_revision: str | None = "0128_data_sync"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

TABLES = ("crisis.shelter", "liaison.body", "programme.point", "org.organization")

UPGRADE = (
    "".join(
        f"""
ALTER TABLE {t} ADD COLUMN feature_id uuid REFERENCES geo.layer_feature(id) ON DELETE SET NULL;
CREATE INDEX ix_{t.replace(".", "_")}_feature ON {t} (feature_id) WHERE feature_id IS NOT NULL;
"""
        for t in TABLES
    )
    + """
CREATE TABLE sync.link_dismissal (
    kind       text NOT NULL CHECK (kind IN ('shelter', 'liaison_body', 'programme_point', 'org')),
    row_id     uuid NOT NULL,
    feature_id uuid NOT NULL REFERENCES geo.layer_feature(id) ON DELETE CASCADE,
    by_name    text,
    at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (kind, row_id, feature_id)
);

ALTER TABLE sync.link_dismissal ENABLE ROW LEVEL SECURITY;
CREATE POLICY link_dismissal_all ON sync.link_dismissal
    USING (ehimaya.scope() IN ('system', 'national'))
    WITH CHECK (ehimaya.scope() IN ('system', 'national'));
SELECT audit.journal_attach('sync.link_dismissal'::regclass, false);
"""
)

DOWNGRADE = "DROP TABLE sync.link_dismissal;\n" + "".join(f"ALTER TABLE {t} DROP COLUMN feature_id;\n" for t in TABLES)


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
