"""Securings inside the programmes, OS21 (Yamen 2026-11-18; additions/39-event-coverage, docs/phase-os21/design-os21.md).

The operations room's own securings, one tab «التأمينات» of the programmes with its two halves (running, closed):

* ``programme.securing_type``: the three base types (preventive presence, drill, awareness seminar) and the special
  types a manager builds on one of them (extra fields, colour, icon, secrecy).
* ``programme.securing``: one securing of a gouvernorat: its type, its level (a preventive presence upgraded to a
  large event, with its reason), its place (a point, an institution, a P2b declaration), its dates, its commander,
  its description, the fields of its type; closed with a report frozen with its SHA-256 digest (the PDF with a QR).
* ``programme.securing_resource``: an agent or a vehicle linked to a post for a while, with its arrival and its
  absences (the compliance of the central room).
* ``programme.securing_document``: the reference documents (object store), each with who sees it.
* ``programme.securing_case``: the cases on site, without names, sent once by the phone's client id (offline), and
  the intervention one became.
* ``programme.securing_log``: the field commander's log, the room's notes and the alerts of the watch loop.
* ``programme.securing_report``: the commander's mission report, signed on the phone, approved or returned by the room.
* ``programme.securing_lesson``: lessons learned and recommendations (owner, deadline, state, proof).
* ``programme.securing_disclosure``: what the central room chose to see (per account) and what the system
  administrator disclosed to another room or account, each opened and closed with who and when.

Row level security: a regional room sees its own gouvernorat (and a border securing's other ones, and what was
disclosed to it); the central room and the system scope see every row.

Revision ID: 0132_securings
Revises: 0131_display_screens
Create Date: 2026-11-18
"""

# ruff: noqa: S608  (fixed policy text, no input reaches it)
from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0132_securings"
down_revision: str | None = "0131_display_screens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_STAFF = "ehimaya.scope() IN ('system', 'national', 'gouvernorat')"
_REGION = "gouvernorat_code = ehimaya.gouvernorat() OR ehimaya.gouvernorat() = ANY(extra_gouvernorats)"
_OWN = f"ehimaya.sees_all() OR (ehimaya.regional() AND ({_REGION}))"
_SEEN = f"""ehimaya.sees_all() OR (ehimaya.regional() AND ({_REGION}
    OR EXISTS (SELECT 1 FROM programme.securing_disclosure d
               WHERE d.closed_at IS NULL AND d.gouvernorat_code = securing.gouvernorat_code
                 AND (d.viewer = 'g:' || ehimaya.gouvernorat() OR d.viewer = ehimaya.subject()))))"""
_CHILD = "EXISTS (SELECT 1 FROM programme.securing s WHERE s.id = securing_id)"

UPGRADE = rf"""
CREATE TABLE programme.securing_type (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    key               text NOT NULL UNIQUE CHECK (key ~ '^[a-z][a-z0-9_]{{1,40}}$'),
    base              text NOT NULL CHECK (base IN ('presence', 'drill', 'seminar')),
    builtin           boolean NOT NULL DEFAULT false,
    name_ar           text NOT NULL CHECK (char_length(name_ar) BETWEEN 2 AND 80),
    name_fr           text NOT NULL DEFAULT '' CHECK (char_length(name_fr) <= 80),
    name_en           text NOT NULL DEFAULT '' CHECK (char_length(name_en) <= 80),
    color             text NOT NULL DEFAULT 'teal' CHECK (color ~ '^[a-z]{{3,12}}$'),
    icon              text NOT NULL DEFAULT 'shield' CHECK (icon ~ '^[a-zA-Z]{{2,30}}$'),
    fields            jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(fields) = 'array'),
    secret            boolean NOT NULL DEFAULT false,
    active            boolean NOT NULL DEFAULT true,
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_securing_type_builtin CHECK (NOT builtin OR key = base)
);
INSERT INTO programme.securing_type (key, base, builtin, name_ar, name_fr, name_en, color, icon, created_by) VALUES
    ('presence', 'presence', true, 'حضور وقائي', 'Présence préventive', 'Preventive presence', 'teal', 'stadium', 'system'),
    ('drill', 'drill', true, 'عملية بيضاء', 'Exercice', 'Drill', 'amber', 'flag', 'system'),
    ('seminar', 'seminar', true, 'ندوة تحسيسية', 'Séance de sensibilisation', 'Awareness seminar', 'violet', 'school', 'system');

CREATE TABLE programme.securing (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    ref                 text NOT NULL UNIQUE,
    type_id             uuid NOT NULL REFERENCES programme.securing_type(id),
    level               text NOT NULL DEFAULT 'normal' CHECK (level IN ('normal', 'major')),
    level_reasons       text[] NOT NULL DEFAULT '{{}}',
    level_note          text CHECK (char_length(level_note) <= 500),
    level_by_name       text,
    level_at            timestamptz,
    title               text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 200),
    description         text NOT NULL DEFAULT '' CHECK (char_length(description) <= 8000),
    gouvernorat_code    smallint NOT NULL REFERENCES geo.gouvernorat(code),
    extra_gouvernorats  smallint[] NOT NULL DEFAULT '{{}}',
    place_name          text NOT NULL DEFAULT '' CHECK (char_length(place_name) <= 200),
    location            geography(POINT, 4326),
    org_id              uuid REFERENCES org.organization(id) ON DELETE SET NULL,
    activity_id         uuid UNIQUE REFERENCES org.activity(id) ON DELETE SET NULL,
    source              text NOT NULL DEFAULT 'room' CHECK (source IN ('room', 'declaration', 'request')),
    starts_at           timestamptz NOT NULL,
    ends_at             timestamptz NOT NULL,
    attendance          integer CHECK (attendance >= 0),
    commander_subject   text,
    commander_name      text,
    fields              jsonb NOT NULL DEFAULT '{{}}' CHECK (jsonb_typeof(fields) = 'object'),
    case_threshold      smallint NOT NULL DEFAULT 5 CHECK (case_threshold BETWEEN 1 AND 500),
    status              text NOT NULL DEFAULT 'planned' CHECK (status IN ('planned', 'running', 'closed', 'cancelled')),
    started_at          timestamptz,
    closed_at           timestamptz,
    closed_by           text,
    closed_by_name      text,
    closure             jsonb,
    closure_digest      text CHECK (closure_digest ~ '^[0-9a-f]{{64}}$'),
    cancel_reason       text,
    created_by          text NOT NULL,
    created_by_name     text,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_securing_dates CHECK (ends_at > starts_at),
    CONSTRAINT ck_securing_closed CHECK ((status = 'closed') = (closure_digest IS NOT NULL))
);
CREATE INDEX ix_securing_gouvernorat ON programme.securing (gouvernorat_code, status, starts_at);
CREATE INDEX ix_securing_org ON programme.securing (org_id) WHERE org_id IS NOT NULL;
CREATE INDEX ix_securing_location ON programme.securing USING gist (location);

CREATE TABLE programme.securing_disclosure (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- An account (its subject) or a regional room ('g:<code>').
    viewer            text NOT NULL,
    -- NULL: every gouvernorat (the central room's «all»).
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    kind              text NOT NULL CHECK (kind IN ('selection', 'grant')),
    opened_by         text NOT NULL,
    opened_by_name    text,
    opened_at         timestamptz NOT NULL DEFAULT now(),
    closed_at         timestamptz,
    closed_by         text,
    closed_by_name    text,
    close_reason      text
);
CREATE INDEX ix_securing_disclosure_open ON programme.securing_disclosure (viewer) WHERE closed_at IS NULL;

CREATE TABLE programme.securing_resource (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    securing_id   uuid NOT NULL REFERENCES programme.securing(id) ON DELETE CASCADE,
    kind          text NOT NULL CHECK (kind IN ('agent', 'vehicle')),
    agent_id      uuid REFERENCES ops.field_agent(id),
    resource_id   uuid REFERENCES ops.resource(id),
    label         text NOT NULL,
    post          text NOT NULL DEFAULT '' CHECK (char_length(post) <= 120),
    starts_at     timestamptz NOT NULL,
    ends_at       timestamptz NOT NULL,
    arrived_at    timestamptz,
    away_count    smallint NOT NULL DEFAULT 0,
    away           boolean NOT NULL DEFAULT false,
    created_by    text NOT NULL,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_securing_resource_kind CHECK (
        (kind = 'agent' AND agent_id IS NOT NULL AND resource_id IS NULL)
        OR (kind = 'vehicle' AND resource_id IS NOT NULL AND agent_id IS NULL)),
    CONSTRAINT ck_securing_resource_dates CHECK (ends_at > starts_at)
);
CREATE INDEX ix_securing_resource ON programme.securing_resource (securing_id);
CREATE INDEX ix_securing_resource_agent ON programme.securing_resource (agent_id) WHERE agent_id IS NOT NULL;
CREATE INDEX ix_securing_resource_vehicle ON programme.securing_resource (resource_id) WHERE resource_id IS NOT NULL;

CREATE TABLE programme.securing_document (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    securing_id   uuid NOT NULL REFERENCES programme.securing(id) ON DELETE CASCADE,
    name          text NOT NULL CHECK (char_length(name) BETWEEN 1 AND 160),
    content_type  text NOT NULL,
    size          integer NOT NULL CHECK (size > 0),
    storage_key   text NOT NULL UNIQUE,
    digest        text NOT NULL CHECK (digest ~ '^[0-9a-f]{{64}}$'),
    visibility    text NOT NULL DEFAULT 'commander' CHECK (visibility IN ('room', 'commander')),
    created_by    text NOT NULL,
    created_by_name text,
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE programme.securing_case (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    securing_id   uuid NOT NULL REFERENCES programme.securing(id) ON DELETE CASCADE,
    client_id     uuid NOT NULL UNIQUE,
    at            timestamptz NOT NULL,
    kind          text NOT NULL CHECK (kind IN ('malaise', 'injury', 'fall', 'burn', 'crush', 'lost_child', 'other')),
    severity      smallint NOT NULL DEFAULT 1 CHECK (severity BETWEEN 1 AND 4),
    count         smallint NOT NULL DEFAULT 1 CHECK (count BETWEEN 1 AND 200),
    post          text NOT NULL DEFAULT '' CHECK (char_length(post) <= 120),
    note          text CHECK (char_length(note) <= 300),
    outcome       text NOT NULL DEFAULT 'treated' CHECK (outcome IN ('treated', 'evacuated', 'refused')),
    incident_id   uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    author        text NOT NULL,
    author_name   text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_securing_case ON programme.securing_case (securing_id, at);

CREATE TABLE programme.securing_log (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    securing_id   uuid NOT NULL REFERENCES programme.securing(id) ON DELETE CASCADE,
    client_id     uuid UNIQUE,
    key           text,
    at            timestamptz NOT NULL,
    kind          text NOT NULL CHECK (kind IN ('arrival', 'away', 'back', 'attendance', 'incident', 'support',
                                                'par', 'note', 'alert', 'level', 'status')),
    text          text CHECK (char_length(text) <= 500),
    resource_id   uuid REFERENCES programme.securing_resource(id) ON DELETE SET NULL,
    figure        integer,
    source        text NOT NULL CHECK (source IN ('commander', 'room', 'system')),
    author        text NOT NULL,
    author_name   text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT uq_securing_log_key UNIQUE (securing_id, key)
);
CREATE INDEX ix_securing_log ON programme.securing_log (securing_id, at);

CREATE TABLE programme.securing_report (
    securing_id     uuid PRIMARY KEY REFERENCES programme.securing(id) ON DELETE CASCADE,
    state           text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'signed', 'returned', 'approved')),
    narrative       text NOT NULL DEFAULT '' CHECK (char_length(narrative) <= 8000),
    difficulties    text NOT NULL DEFAULT '' CHECK (char_length(difficulties) <= 4000),
    recommendations text NOT NULL DEFAULT '' CHECK (char_length(recommendations) <= 4000),
    attendance      integer CHECK (attendance >= 0),
    photos          jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(photos) = 'array'),
    signed_at       timestamptz,
    signed_by       text,
    signed_by_name  text,
    device_id       uuid REFERENCES ops.staff_device(id),
    signature       text CHECK (char_length(signature) <= 20000),
    snapshot        jsonb,
    digest          text CHECK (digest ~ '^[0-9a-f]{{64}}$'),
    returned_note   text,
    reviewed_at     timestamptz,
    reviewed_by     text,
    reviewed_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_securing_report_signed CHECK ((state IN ('signed', 'approved')) = (digest IS NOT NULL))
);

CREATE TABLE programme.securing_lesson (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    securing_id   uuid NOT NULL REFERENCES programme.securing(id) ON DELETE CASCADE,
    kind          text NOT NULL CHECK (kind IN ('worked', 'improve', 'share', 'recommendation')),
    text          text NOT NULL CHECK (char_length(text) BETWEEN 3 AND 1000),
    owner         text CHECK (char_length(owner) <= 160),
    due_on        date,
    status        text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'in_progress', 'done', 'dropped')),
    proof         text CHECK (char_length(proof) <= 500),
    created_by    text NOT NULL,
    created_by_name text,
    created_at    timestamptz NOT NULL DEFAULT now(),
    updated_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_securing_lesson_follow CHECK (kind = 'recommendation' OR (due_on IS NULL AND status = 'open'))
);
CREATE INDEX ix_securing_lesson ON programme.securing_lesson (securing_id);

ALTER TABLE programme.securing_type ENABLE ROW LEVEL SECURITY;
CREATE POLICY securing_type_select ON programme.securing_type FOR SELECT USING ({_STAFF});
CREATE POLICY securing_type_write ON programme.securing_type FOR ALL
    USING (ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat()))
    WITH CHECK (ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat()));

ALTER TABLE programme.securing_disclosure ENABLE ROW LEVEL SECURITY;
CREATE POLICY securing_disclosure_select ON programme.securing_disclosure FOR SELECT USING ({_STAFF});
CREATE POLICY securing_disclosure_write ON programme.securing_disclosure FOR ALL
    USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());

ALTER TABLE programme.securing ENABLE ROW LEVEL SECURITY;
CREATE POLICY securing_select ON programme.securing FOR SELECT USING ({_SEEN});
CREATE POLICY securing_insert ON programme.securing FOR INSERT WITH CHECK ({_OWN});
CREATE POLICY securing_update ON programme.securing FOR UPDATE USING ({_OWN}) WITH CHECK ({_OWN});
CREATE POLICY securing_delete ON programme.securing FOR DELETE USING ({_OWN});
"""

_CHILDREN = (
    "securing_resource",
    "securing_document",
    "securing_case",
    "securing_log",
    "securing_report",
    "securing_lesson",
)
UPGRADE += "".join(
    f"""
ALTER TABLE programme.{t} ENABLE ROW LEVEL SECURITY;
CREATE POLICY {t}_all ON programme.{t} USING ({_CHILD}) WITH CHECK (ehimaya.scope() <> 'none');
"""
    for t in _CHILDREN
)
UPGRADE += "".join(
    f"SELECT audit.journal_attach('programme.{t}', false);\n"
    for t in ("securing_type", "securing", "securing_disclosure", *_CHILDREN)
)

# A closed or cancelled securing is frozen (Yamen 2026-11-18: «لا يحق لأحد تحيين معطيات لبرامج مغلقة»): the database
# refuses any change to it and to what it holds, whoever writes; only its lessons and recommendations are followed after.
UPGRADE += """
CREATE FUNCTION programme.securing_frozen() RETURNS trigger
LANGUAGE plpgsql SECURITY DEFINER SET search_path = pg_catalog, programme AS $$
DECLARE
    sid uuid;
    st text;
BEGIN
    IF TG_TABLE_NAME = 'securing' THEN
        IF OLD.status IN ('closed', 'cancelled') THEN
            RAISE EXCEPTION 'securing_closed' USING ERRCODE = 'check_violation';
        END IF;
    ELSE
        sid := CASE WHEN TG_OP = 'DELETE' THEN OLD.securing_id ELSE NEW.securing_id END;
        SELECT status INTO st FROM programme.securing WHERE id = sid;
        IF st IN ('closed', 'cancelled') THEN
            RAISE EXCEPTION 'securing_closed' USING ERRCODE = 'check_violation';
        END IF;
    END IF;
    IF TG_OP = 'DELETE' THEN
        RETURN OLD;
    END IF;
    RETURN NEW;
END $$;
REVOKE ALL ON FUNCTION programme.securing_frozen() FROM PUBLIC;
CREATE TRIGGER securing_frozen BEFORE UPDATE OR DELETE ON programme.securing
    FOR EACH ROW EXECUTE FUNCTION programme.securing_frozen();
"""
UPGRADE += "".join(
    f"CREATE TRIGGER {t}_frozen BEFORE INSERT OR UPDATE OR DELETE ON programme.{t} "
    "FOR EACH ROW EXECUTE FUNCTION programme.securing_frozen();\n"
    for t in _CHILDREN
    if t != "securing_lesson"
)

DOWNGRADE = """
DROP TABLE programme.securing_lesson;
DROP TABLE programme.securing_report;
DROP TABLE programme.securing_log;
DROP TABLE programme.securing_case;
DROP TABLE programme.securing_document;
DROP TABLE programme.securing_resource;
DROP TABLE programme.securing;
DROP TABLE programme.securing_disclosure;
DROP TABLE programme.securing_type;
DROP FUNCTION programme.securing_frozen();
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
