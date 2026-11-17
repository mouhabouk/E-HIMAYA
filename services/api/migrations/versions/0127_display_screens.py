"""The large centre screen, OS17 (Yamen 2026-11-17; additions/35-centre-screen, docs/phase-os17/design-os17.md).

* ``ops.display_screen``: a television bound to one device, for a centre or for a gouvernorat, read only. The device
  holds a token of its own; only its fingerprint is kept, and a revocation clears it at once.
* ``ops.display_pairing``: the short code a television shows for ten minutes, and the fingerprint of the secret only
  that television holds to collect its token once a room chief typed the code.
* ``ops.display_item``: what a room agent writes for the screens: an important fact (a card on the board) or a line
  of the moving news bar (news, an instruction, an information, the handover between two duties).

Row level security: a screen and an item are seen in their gouvernorat; a pairing by any scoped caller (the device
creates it through the system scope, the room chief finds it by the fingerprint of its code).

Revision ID: 0127_display_screens
Revises: 0126_incident_sites
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0127_display_screens"
down_revision: str | None = "0126_incident_sites"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_GOV = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
CREATE TABLE ops.display_screen (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name             text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    content          text NOT NULL CHECK (content IN ('centre', 'gouvernorat')),
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    settings         jsonb NOT NULL DEFAULT '{{}}',
    token_hash       text UNIQUE,
    paired_by        text NOT NULL,
    paired_by_name   text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    last_seen_at     timestamptz,
    device_label     text,
    revoked_at       timestamptz,
    revoked_by_name  text,
    version          integer NOT NULL DEFAULT 1,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_display_screen_unit CHECK ((content = 'centre') = (unit_id IS NOT NULL)),
    CONSTRAINT ck_display_screen_revoked CHECK (revoked_at IS NULL OR token_hash IS NULL)
);
CREATE INDEX ix_display_screen_gouvernorat ON ops.display_screen (gouvernorat_code) WHERE revoked_at IS NULL;

CREATE TABLE ops.display_pairing (
    id           uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    code_hash    text NOT NULL UNIQUE,
    secret_hash  text NOT NULL,
    expires_at   timestamptz NOT NULL,
    screen_id    uuid REFERENCES ops.display_screen(id) ON DELETE CASCADE,
    delivered_at timestamptz,
    device_label text,
    created_at   timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_display_pairing_expires ON ops.display_pairing (expires_at);

CREATE TABLE ops.display_item (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code  smallint NOT NULL REFERENCES geo.gouvernorat(code),
    unit_id           uuid REFERENCES ops.unit(id) ON DELETE CASCADE,
    kind              text NOT NULL CHECK (kind IN ('pinned', 'news', 'instruction', 'info', 'handover')),
    text              jsonb NOT NULL CHECK (jsonb_typeof(text) = 'object' AND coalesce(text->>'ar', '') <> ''),
    starts_at         timestamptz NOT NULL DEFAULT now(),
    ends_at           timestamptz,
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    withdrawn_at      timestamptz,
    withdrawn_by_name text,
    CONSTRAINT ck_display_item_period CHECK (ends_at IS NULL OR ends_at > starts_at)
);
CREATE INDEX ix_display_item_live ON ops.display_item (gouvernorat_code, starts_at) WHERE withdrawn_at IS NULL;

ALTER TABLE ops.display_screen ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_screen_all ON ops.display_screen USING ({_GOV}) WITH CHECK ({_GOV});
ALTER TABLE ops.display_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_item_all ON ops.display_item USING ({_GOV}) WITH CHECK ({_GOV});
ALTER TABLE ops.display_pairing ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_pairing_all ON ops.display_pairing
    USING (ehimaya.scope() <> 'none') WITH CHECK (ehimaya.scope() <> 'none');

SELECT audit.journal_attach('ops.display_screen', false);
SELECT audit.journal_attach('ops.display_item', false);
"""

DOWNGRADE = """
DROP TABLE ops.display_item;
DROP TABLE ops.display_pairing;
DROP TABLE ops.display_screen;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
