"""The large centre screen, OS17 (Yamen 2026-11-17; additions/35-centre-screen, docs/phase-os17/design-os17.md).

* ``ops.display_screen``: a television bound to one device, for a centre or for a gouvernorat, read only. The device
  holds a token of its own; only its fingerprint is kept, and a revocation clears it at once.
* ``ops.display_pairing``: the short code a television shows for ten minutes, and the fingerprint of the secret only
  that television holds to collect its token once a room chief typed the code.
* ``ops.display_item_kind``: the axes of what the room writes. The built-in ones and those of the central room are
  national (no gouvernorat); a regional manager's axes belong to their gouvernorat only (Yamen 2026-11-17: «كل ولاية
  تتصرف في شريط الأخبار جهويا»). An urgent axis («توجيهات قيادية من القاعة المركزية») is written by the central room
  only and shows in a way that draws the eye.
* ``ops.display_item``: what a room agent writes for the screens: an important fact (a card on the board) or a line
  of the moving news bar. A gouvernorat's own item has its gouvernorat; the central room's has none and names the
  gouvernorats it goes to (``targets``; none named: all of them).

Row level security: a screen, an axis and an item are seen in their gouvernorat; the national axes by all; an item of
the central room by the gouvernorats it names; only a national caller writes what has no gouvernorat. A pairing is
seen by any scoped caller (the device creates it through the system scope, the room chief finds it by the fingerprint
of its code).

Revision ID: 0131_display_screens
Revises: 0129_auditor, 0130_place_links
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0131_display_screens"
# Also joins the two heads main carried (the auditor and the place links), both after 0128_data_sync.
down_revision: str | tuple[str, ...] | None = ("0129_auditor", "0130_place_links")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# The built-in kinds of what the room writes (a frozen copy of screens.domain.BUILTIN_KINDS): the managers add others.
_KINDS = """
    ('central_directive', '{"ar": "توجيهات قيادية من القاعة المركزية", "fr": "Directive de la salle centrale", "en": "Directive from the central room"}', 'ticker', 'red', 'crisisAlert', 5, true, true),
    ('alert', '{"ar": "تنبيه", "fr": "Alerte", "en": "Alert"}', 'ticker', 'red', 'warning', 10, true, false),
    ('handover', '{"ar": "تسليم المناوبة", "fr": "Relève", "en": "Handover"}', 'ticker', 'teal', 'schedule', 20, true, false),
    ('leader_instruction', '{"ar": "تعليمات رئيس الفرقة", "fr": "Consigne du chef d''équipe", "en": "Team leader''s instruction"}', 'ticker', 'purple', 'groups', 30, true, false),
    ('director_instruction', '{"ar": "تعليمات المدير الجهوي", "fr": "Consigne du directeur régional", "en": "Regional director''s instruction"}', 'ticker', 'navy', 'policy', 40, true, false),
    ('news', '{"ar": "خبر", "fr": "Info", "en": "News"}', 'ticker', 'sky', 'campaign', 50, true, false),
    ('info', '{"ar": "معلومة", "fr": "Information", "en": "Information"}', 'ticker', 'slate', 'description', 60, true, false),
    ('pinned', '{"ar": "معطى مهم", "fr": "À retenir", "en": "Key fact"}', 'pinned', 'amber', 'keep', 70, true, false)
""".strip("\n")

_GOV = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
# An item of the central room is read by the gouvernorats it names (all of them when it names none).
_SENT = "gouvernorat_code IS NULL AND (targets IS NULL OR ehimaya.gouvernorat() = ANY(targets))"

UPGRADE = f"""
CREATE TABLE ops.display_screen (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name             text NOT NULL CHECK (length(name) BETWEEN 1 AND 80),
    content          text NOT NULL CHECK (content IN ('centre', 'gouvernorat', 'national')),
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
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
    -- The central room's own screen («national») has no gouvernorat; every other one has its gouvernorat.
    CONSTRAINT ck_display_screen_national CHECK ((content = 'national') = (gouvernorat_code IS NULL)),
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

CREATE TABLE ops.display_item_kind (
    key             text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{{1,39}}$'),
    name            jsonb NOT NULL CHECK (jsonb_typeof(name) = 'object' AND coalesce(name->>'ar', '') <> ''),
    place           text NOT NULL CHECK (place IN ('pinned', 'ticker')),
    tone            text NOT NULL,
    icon            text NOT NULL,
    sort            smallint NOT NULL DEFAULT 100,
    active          boolean NOT NULL DEFAULT true,
    builtin         boolean NOT NULL DEFAULT false,
    urgent          boolean NOT NULL DEFAULT false,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    -- «حذف محور»: an added axis taken away; the lines once written under it keep their history.
    removed_at      timestamptz,
    version         integer NOT NULL DEFAULT 1
);
CREATE INDEX ix_display_item_kind_gouvernorat ON ops.display_item_kind (gouvernorat_code);
INSERT INTO ops.display_item_kind (key, name, place, tone, icon, sort, builtin, urgent) VALUES
{_KINDS};

-- «إخفاء عندنا» (Yamen 2026-11-18): a room (a gouvernorat, or the central room: NULL) hides a built-in axis for itself;
-- the other rooms keep it.
CREATE TABLE ops.display_kind_hidden (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind             text NOT NULL REFERENCES ops.display_item_kind(key),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    hidden_by_name   text,
    hidden_at        timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX ux_display_kind_hidden ON ops.display_kind_hidden (kind, coalesce(gouvernorat_code, 0));

CREATE TABLE ops.display_item (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    targets           smallint[],
    unit_id           uuid REFERENCES ops.unit(id) ON DELETE CASCADE,
    kind              text NOT NULL REFERENCES ops.display_item_kind(key),
    text              jsonb NOT NULL CHECK (jsonb_typeof(text) = 'object' AND coalesce(text->>'ar', '') <> ''),
    starts_at         timestamptz NOT NULL DEFAULT now(),
    ends_at           timestamptz,
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    withdrawn_at      timestamptz,
    withdrawn_by_name text,
    updated_by_name   text,
    updated_at        timestamptz,
    version           integer NOT NULL DEFAULT 1,
    CONSTRAINT ck_display_item_period CHECK (ends_at IS NULL OR ends_at > starts_at),
    CONSTRAINT ck_display_item_sent CHECK (gouvernorat_code IS NULL OR targets IS NULL),
    CONSTRAINT ck_display_item_unit CHECK (gouvernorat_code IS NOT NULL OR unit_id IS NULL)
);
CREATE INDEX ix_display_item_live ON ops.display_item (gouvernorat_code, starts_at) WHERE withdrawn_at IS NULL;

ALTER TABLE ops.display_screen ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_screen_all ON ops.display_screen USING ({_GOV}) WITH CHECK ({_GOV});
ALTER TABLE ops.display_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_item_all ON ops.display_item USING ({_GOV} OR ({_SENT})) WITH CHECK ({_GOV});
ALTER TABLE ops.display_item_kind ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_item_kind_all ON ops.display_item_kind
    USING (gouvernorat_code IS NULL OR {_GOV}) WITH CHECK ({_GOV});
ALTER TABLE ops.display_kind_hidden ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_kind_hidden_all ON ops.display_kind_hidden USING ({_GOV}) WITH CHECK ({_GOV});
ALTER TABLE ops.display_pairing ENABLE ROW LEVEL SECURITY;
CREATE POLICY display_pairing_all ON ops.display_pairing
    USING (ehimaya.scope() <> 'none') WITH CHECK (ehimaya.scope() <> 'none');

SELECT audit.journal_attach('ops.display_screen', false);
SELECT audit.journal_attach('ops.display_item', false);
SELECT audit.journal_attach('ops.display_item_kind', false);
SELECT audit.journal_attach('ops.display_kind_hidden', false);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DROP TABLE ops.display_item;
DROP TABLE ops.display_kind_hidden;
DROP TABLE ops.display_item_kind;
DROP TABLE ops.display_pairing;
DROP TABLE ops.display_screen;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
