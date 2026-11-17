"""Hospital capacity and shelters, OS5 (Yamen 2026-11-17; additions/32-hospital-capacity, docs/phase-os5/design-os5.md).

A hospital is an institution of kind «health» of the portal, and a place of the hospital layer of the field survey: one
account (the app's and the portal's) is activated by the system administrator for the people named on the nominative
list the institution's general manager sends; the live capacity opens only inside an activated crisis axis.

* ``cap.kind_setting``: the institution kinds of the portal's drop-down, in the administrator's hands (shown, order,
  name, icon), with the drop-down itself (``cap.kind_menu``).
* ``cap.nominal_list``: the lists sent by the general manager of an institution, the only people activated.
* ``cap.account_request``: a request («I represent a hospital») from the app or the portal, activated (a member of the
  institution with what they may do), refused or suspended by the administrator.
* ``cap.hospital``: the card of a hospital, one per place of the survey layer (never a copy of its location).
* ``cap.bed_type`` / ``cap.specialty``: the shared lists (the six base beds, the epidemic ones, those added).
* ``cap.proposal``: what the portal sends to the field survey (a new hospital, a wrong location, a deletion).
* ``cap.activation``: «hospital capacity» activated in a crisis axis, for its gouvernorats.
* ``cap.status``: each entry of a hospital's live capacity in an activation (history kept, archived with the axis).
* ``cap.transport``: a hospital's request to the Civil Protection in a health crisis.
* ``cap.choice``: the hospital a crew chose, with the ranking it saw.
* ``crisis.shelter.kind``: a shelter or an isolation centre (health crisis), still updated by the Civil Protection.

Revision ID: 0124_hospital_capacity
Revises: 0123_unit_log
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0124_hospital_capacity"
down_revision: str | None = "0123_unit_log"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_TABLES = (
    "kind_setting",
    "kind_menu",
    "nominal_list",
    "account_request",
    "bed_type",
    "specialty",
    "hospital",
    "proposal",
    "activation",
    "status",
    "transport",
    "choice",
)

UPGRADE = """
CREATE SCHEMA cap;

CREATE TABLE cap.kind_setting (
    kind        text PRIMARY KEY,
    shown       boolean NOT NULL DEFAULT true,
    in_menu     boolean NOT NULL DEFAULT false,
    sort        smallint NOT NULL,
    label_ar    text CHECK (char_length(label_ar) <= 80),
    label_fr    text CHECK (char_length(label_fr) <= 80),
    label_en    text CHECK (char_length(label_en) <= 80),
    icon        text CHECK (char_length(icon) <= 40),
    updated_by  text,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cap.kind_menu (
    id          smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    shown       boolean NOT NULL DEFAULT true,
    updated_by  text,
    updated_at  timestamptz NOT NULL DEFAULT now()
);
INSERT INTO cap.kind_menu (id) VALUES (1);

CREATE TABLE cap.nominal_list (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id        uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    director_name text NOT NULL CHECK (char_length(director_name) BETWEEN 2 AND 120),
    sent_on       date NOT NULL,
    entries       jsonb NOT NULL DEFAULT '[]' CHECK (jsonb_typeof(entries) = 'array'),
    source        text NOT NULL CHECK (source IN ('portal', 'dashboard')),
    recorded_by   text NOT NULL,
    recorded_by_name text,
    created_at    timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_cap_nominal_list_org ON cap.nominal_list (org_id, created_at DESC);

CREATE TABLE cap.account_request (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid NOT NULL REFERENCES identity.account(user_id) ON DELETE CASCADE,
    kind          text NOT NULL DEFAULT 'health',
    full_name     text NOT NULL CHECK (char_length(full_name) BETWEEN 2 AND 120),
    phone         text NOT NULL CHECK (char_length(phone) BETWEEN 6 AND 20),
    title         text NOT NULL CHECK (char_length(title) BETWEEN 2 AND 120),
    org_id        uuid REFERENCES org.organization(id) ON DELETE SET NULL,
    org_name      text CHECK (char_length(org_name) <= 200),
    source        text NOT NULL CHECK (source IN ('app', 'portal')),
    status        text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'refused', 'suspended')),
    role          text CHECK (role IN ('admin', 'editor', 'member')),
    can_card      boolean NOT NULL DEFAULT false,
    can_capacity  boolean NOT NULL DEFAULT false,
    can_delete    boolean NOT NULL DEFAULT false,
    reason        text CHECK (char_length(reason) <= 500),
    decided_by    text,
    decided_by_name text,
    decided_at    timestamptz,
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_cap_request_active CHECK (status <> 'active' OR (org_id IS NOT NULL AND role IS NOT NULL))
);
CREATE INDEX ix_cap_request_status ON cap.account_request (status, created_at);
CREATE UNIQUE INDEX uq_cap_request_open ON cap.account_request (user_id) WHERE status = 'pending';
CREATE UNIQUE INDEX uq_cap_request_grant ON cap.account_request (user_id, org_id) WHERE status IN ('active', 'suspended');

CREATE TABLE cap.bed_type (
    key         text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{1,39}$'),
    name_ar     text NOT NULL CHECK (char_length(name_ar) BETWEEN 2 AND 60),
    name_fr     text,
    name_en     text,
    family      text NOT NULL CHECK (family IN ('base', 'epidemic', 'added')),
    sort        smallint NOT NULL DEFAULT 100,
    created_by  text NOT NULL DEFAULT 'system',
    created_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE cap.specialty (
    id          uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    name        text NOT NULL CHECK (char_length(name) BETWEEN 2 AND 80),
    merged_into uuid REFERENCES cap.specialty(id),
    created_by  text NOT NULL,
    created_at  timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_cap_specialty_name ON cap.specialty (lower(name)) WHERE merged_into IS NULL;

CREATE TABLE cap.hospital (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    feature_id       uuid NOT NULL UNIQUE REFERENCES geo.layer_feature(id),
    org_id           uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    category         text NOT NULL DEFAULT 'regional'
                     CHECK (category IN ('university', 'regional', 'district', 'local', 'private', 'military', 'other')),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    reception_phone  text CHECK (char_length(reception_phone) <= 20),
    er_phone         text CHECK (char_length(er_phone) <= 20),
    beds_total       jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(beds_total) = 'object'),
    specialties      uuid[] NOT NULL DEFAULT '{}' CHECK (cardinality(specialties) <= 80),
    er_entrance      geography(POINT, 4326),
    version          integer NOT NULL DEFAULT 1,
    reminded_at      timestamptz,
    archived_at      timestamptz,
    archive_reason   text CHECK (char_length(archive_reason) <= 500),
    updated_by       text,
    updated_by_name  text,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    created_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_cap_hospital_archived CHECK ((archived_at IS NULL) = (archive_reason IS NULL))
);
CREATE INDEX ix_cap_hospital_org ON cap.hospital (org_id);
CREATE INDEX ix_cap_hospital_gouvernorat ON cap.hospital (gouvernorat_code);

CREATE TABLE cap.proposal (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind          text NOT NULL CHECK (kind IN ('new', 'location', 'delete', 'card')),
    org_id        uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    hospital_id   uuid REFERENCES cap.hospital(id) ON DELETE CASCADE,
    name          text CHECK (char_length(name) <= 200),
    location      geography(POINT, 4326),
    note          text CHECK (char_length(note) <= 500),
    payload       jsonb NOT NULL DEFAULT '{}',
    status        text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'accepted', 'refused')),
    decided_by_name text,
    decided_at    timestamptz,
    created_by    uuid NOT NULL REFERENCES identity.account(user_id),
    created_at    timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ck_cap_proposal_new CHECK (kind <> 'new' OR (name IS NOT NULL AND location IS NOT NULL)),
    CONSTRAINT ck_cap_proposal_hospital CHECK (kind = 'new' OR hospital_id IS NOT NULL)
);
CREATE INDEX ix_cap_proposal_status ON cap.proposal (status, created_at);

CREATE TABLE cap.activation (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    axis_id         uuid NOT NULL UNIQUE REFERENCES crisis.axis(id) ON DELETE CASCADE,
    gouvernorats    smallint[] NOT NULL CHECK (cardinality(gouvernorats) BETWEEN 1 AND 24),
    health          boolean NOT NULL DEFAULT false,
    activated_by    text NOT NULL,
    activated_by_name text,
    activated_at    timestamptz NOT NULL DEFAULT now(),
    stopped_at      timestamptz,
    stopped_by_name text
);

CREATE TABLE cap.status (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    hospital_id     uuid NOT NULL REFERENCES cap.hospital(id) ON DELETE CASCADE,
    activation_id   uuid NOT NULL REFERENCES cap.activation(id) ON DELETE CASCADE,
    er_status       text NOT NULL CHECK (er_status IN ('normal', 'saturated', 'closed')),
    beds_free       jsonb NOT NULL DEFAULT '{}' CHECK (jsonb_typeof(beds_free) = 'object'),
    note            text CHECK (char_length(note) <= 280),
    oxygen_stock_l  integer CHECK (oxygen_stock_l >= 0),
    oxygen_daily_l  integer CHECK (oxygen_daily_l >= 0),
    admissions      integer CHECK (admissions >= 0),
    discharges      integer CHECK (discharges >= 0),
    transfers       integer CHECK (transfers >= 0),
    staff_absent    integer CHECK (staff_absent >= 0),
    at              timestamptz NOT NULL DEFAULT now(),
    by_user         uuid REFERENCES identity.account(user_id) ON DELETE SET NULL,
    by_name         text
);
CREATE INDEX ix_cap_status_hospital ON cap.status (hospital_id, activation_id, at DESC);

CREATE TABLE cap.transport (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    activation_id   uuid NOT NULL REFERENCES cap.activation(id) ON DELETE CASCADE,
    hospital_id     uuid NOT NULL REFERENCES cap.hospital(id) ON DELETE CASCADE,
    kind            text NOT NULL CHECK (kind IN ('patient_transfer', 'oxygen_escort', 'disinfection', 'other')),
    to_hospital_id  uuid REFERENCES cap.hospital(id) ON DELETE SET NULL,
    patients        smallint CHECK (patients BETWEEN 0 AND 200),
    detail          text CHECK (char_length(detail) <= 500),
    status          text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'accepted', 'done', 'refused')),
    created_by      uuid REFERENCES identity.account(user_id) ON DELETE SET NULL,
    created_by_name text,
    created_at      timestamptz NOT NULL DEFAULT now(),
    decided_by_name text,
    decided_at      timestamptz
);
CREATE INDEX ix_cap_transport_activation ON cap.transport (activation_id, status);

CREATE TABLE cap.choice (
    id              uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    assignment_id   uuid NOT NULL REFERENCES ops.assignment(id) ON DELETE CASCADE,
    feature_id      uuid NOT NULL REFERENCES geo.layer_feature(id),
    bed             text,
    rank            smallint NOT NULL,
    ranking         uuid[] NOT NULL CHECK (cardinality(ranking) BETWEEN 1 AND 12),
    in_axis         boolean NOT NULL,
    chosen_by       text NOT NULL,
    chosen_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_cap_choice_assignment ON cap.choice (assignment_id);

ALTER TABLE crisis.shelter ADD COLUMN kind text NOT NULL DEFAULT 'shelter' CHECK (kind IN ('shelter', 'isolation'));

INSERT INTO cap.kind_setting (kind, sort) VALUES
    ('health', 0),
    ('tourism', 1),
    ('education', 2),
    ('industrial', 3),
    ('energy', 4),
    ('social_care', 5),
    ('public_admin', 6),
    ('culture_sport', 7),
    ('commercial', 8),
    ('transport', 9),
    ('religious', 10),
    ('other', 11);

INSERT INTO cap.bed_type (key, name_ar, name_fr, name_en, family, sort) VALUES
    ('icu', 'إنعاش', 'Réanimation', 'Intensive care', 'base', 0),
    ('emergency', 'استعجالي', 'Urgences', 'Emergency', 'base', 1),
    ('burns', 'حروق', 'Brûlés', 'Burns', 'base', 2),
    ('paediatric', 'أطفال', 'Pédiatrie', 'Paediatric', 'base', 3),
    ('maternity', 'توليد', 'Maternité', 'Maternity', 'base', 4),
    ('ventilator', 'أجهزة تنفس', 'Respirateurs', 'Ventilators', 'base', 5),
    ('epidemic', 'أسرّة الوباء', 'Lits épidémie', 'Epidemic beds', 'epidemic', 6),
    ('oxygen', 'أسرّة أكسجين', 'Lits oxygène', 'Oxygen beds', 'epidemic', 7),
    ('epidemic_icu', 'إنعاش وبائي', 'Réanimation épidémie', 'Epidemic intensive care', 'epidemic', 8),
    ('isolation', 'عزل', 'Isolement', 'Isolation', 'epidemic', 9);
""" + "".join(
    f"""ALTER TABLE cap.{t} ENABLE ROW LEVEL SECURITY;
CREATE POLICY {t}_all ON cap.{t} USING (ehimaya.scope() <> 'none') WITH CHECK (ehimaya.scope() <> 'none');
SELECT audit.journal_attach('cap.{t}', false);
"""
    for t in _TABLES
)

DOWNGRADE = """
ALTER TABLE crisis.shelter DROP COLUMN kind;
DROP SCHEMA cap CASCADE;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
