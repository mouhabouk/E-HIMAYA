"""Continuous training of the agents, OS16 (Yamen 2026-11-18; additions/40-staff-training, docs/phase-os16/design-os16.md).

A tab of the personnel management («التكوين المستمر»): short lessons, a bank of questions with their answers, short
videos and PDF files, each tied to the specialities of the register (``inv.category`` of kind skill) and to the kinds
of training; quizzes taken offline in the staff app; lessons assigned before a certificate ends (``inv.agent_skill
.cert_expires``), by a campaign or for a new recruit; the results sheet of a period.

* ``training.kind``: the kinds of training (refresher before renewal, campaign, induction, free review), [SIM] until
  the Civil Protection school gives its own; the administrator adds or stops one.
* ``training.setting``: the national rules (days before the end of a certificate, pass mark, attempts ...), [SIM].
* ``training.unit_head``: the agent who heads a centre and receives its alerts.
* ``training.topic``: the axes of the library (Yamen: «ضمن محاور بشكل حرفي»), a tree of at most three levels
  (first aid › bleeding › pressure dressings). Each lesson of the information library, each question of the bank and
  each video or PDF sits in one axis or more; an axis is shown, hidden or withdrawn like the content. [SIM] axes seeded
  until the school gives its own programme.
* ``training.media``: a short video or a PDF, uploaded through tus, with its version, its chapters and whether it is
  shown, hidden or withdrawn.
* ``training.lesson`` and ``training.lesson_question``: a lesson (paragraphs, media, quiz rules) and the questions of
  the bank it draws from.
* ``training.question``: a question of the bank with its options, the right answer, the explanation and its
  reference; drafted by hand, from the school's file or by the local model (reviewed before use).
* ``training.campaign``: lessons sent to a target (specialities, centres, agents) with a due date.
* ``training.assignment``: a lesson an agent must take, why, and by when.
* ``training.attempt``: a quiz taken (offline too: the phone's own id keeps it once), with a snapshot of the questions.
* ``training.slot``: an optional training time booked inside a duty of a centre.
* ``training.device_sync``: the revision of the library each phone last downloaded (who is in step).
* ``training.suggestion``: what the local tools propose (a campaign topic, a missing lesson, a lesson for an agent),
  accepted or dismissed by a person.

National content has no gouvernorat (``gouvernorat_code`` NULL): every room reads it, only a national account writes
it. Regional content, assignments and results follow the gouvernorat, like the personnel (migration 0096).

Revision ID: 0132_training
Revises: 0131_display_screens
Create Date: 2026-11-18
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0132_training"
down_revision: str | None = "0131_display_screens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_READ = f"gouvernorat_code IS NULL OR {_OWN}"

_SHARED = ("topic", "media", "lesson", "question", "campaign")
_OWNED = ("device_sync", "unit_head", "assignment", "attempt", "slot", "suggestion")

_POLICIES = "\n".join(
    [f"ALTER TABLE training.{t} ENABLE ROW LEVEL SECURITY;" for t in _SHARED + _OWNED]
    + [f"CREATE POLICY {t}_all ON training.{t} USING ({_READ}) WITH CHECK ({_OWN});" for t in _SHARED]
    + [f"CREATE POLICY {t}_all ON training.{t} USING ({_OWN}) WITH CHECK ({_OWN});" for t in _OWNED]
    + [
        f"SELECT audit.journal_attach('training.{t}', false);"
        for t in (
            "kind",
            "setting",
            "unit_head",
            "topic",
            "media",
            "lesson",
            "question",
            "campaign",
            "assignment",
            "slot",
            "lesson_question",
            "suggestion",
        )
    ]
)

UPGRADE = f"""
CREATE SCHEMA training;

CREATE TABLE training.kind (
    key         text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{{1,39}}$'),
    label_ar    text NOT NULL CHECK (char_length(label_ar) BETWEEN 1 AND 80),
    label_fr    text NOT NULL CHECK (char_length(label_fr) BETWEEN 1 AND 80),
    label_en    text NOT NULL CHECK (char_length(label_en) BETWEEN 1 AND 80),
    -- What the kind does: assigned before a certificate ends, chosen by a campaign, given once to a new recruit, or
    -- browsed only.
    assign      text NOT NULL CHECK (assign IN ('cert', 'campaign', 'induction', 'none')),
    active      boolean NOT NULL DEFAULT true,
    sort        smallint NOT NULL DEFAULT 0,
    updated_by_name text,
    updated_at  timestamptz NOT NULL DEFAULT now()
);
INSERT INTO training.kind (key, label_ar, label_fr, label_en, assign, sort) VALUES
    ('refresher', 'رسكلة قبل تجديد الشهادة', 'Recyclage avant renouvellement', 'Refresher before renewal', 'cert', 1),
    ('campaign', 'حملة', 'Campagne', 'Campaign', 'campaign', 2),
    ('induction', 'تكوين أساسي للمنتدبين', 'Formation des recrues', 'Induction of recruits', 'induction', 3),
    ('free', 'مراجعة حرّة', 'Révision libre', 'Free review', 'none', 4);

CREATE TABLE training.setting (
    id              smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    assign_days     smallint NOT NULL DEFAULT 60 CHECK (assign_days BETWEEN 7 AND 365),
    remind_days     smallint NOT NULL DEFAULT 30 CHECK (remind_days BETWEEN 1 AND 365),
    alert_days      smallint NOT NULL DEFAULT 15 CHECK (alert_days BETWEEN 0 AND 365),
    pass_pct        smallint NOT NULL DEFAULT 80 CHECK (pass_pct BETWEEN 50 AND 100),
    max_attempts    smallint NOT NULL DEFAULT 3 CHECK (max_attempts BETWEEN 1 AND 10),
    quiz_size       smallint NOT NULL DEFAULT 6 CHECK (quiz_size BETWEEN 3 AND 10),
    validity_months smallint NOT NULL DEFAULT 24 CHECK (validity_months BETWEEN 1 AND 120),
    -- How many intervention reports name the same difficulty before a campaign is proposed.
    campaign_repeat smallint NOT NULL DEFAULT 3 CHECK (campaign_repeat BETWEEN 2 AND 50),
    -- Bumped at every change of what the agents may read (an axis, a lesson, a question, a medium): the staff app
    -- keeps the library offline and downloads it again only when this number moved (ETag of /crew/training/library).
    library_rev     bigint NOT NULL DEFAULT 0,
    updated_by_name text,
    updated_at      timestamptz NOT NULL DEFAULT now()
);
INSERT INTO training.setting (id) VALUES (1);

CREATE TABLE training.unit_head (
    unit_id          uuid PRIMARY KEY REFERENCES ops.unit(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    agent_id         uuid NOT NULL REFERENCES inv.agent(id) ON DELETE CASCADE,
    set_by_name      text,
    set_at           timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE training.topic (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    -- The seeded axes keep a key (the campaign proposals point to them); an axis a person adds has none.
    key              text UNIQUE CHECK (key ~ '^[a-z][a-z0-9_]{{1,39}}$'),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    parent_id        uuid REFERENCES training.topic(id) ON DELETE RESTRICT,
    name_ar          text NOT NULL CHECK (char_length(name_ar) BETWEEN 2 AND 120),
    name_fr          text CHECK (char_length(name_fr) <= 120),
    name_en          text CHECK (char_length(name_en) <= 120),
    summary          text CHECK (char_length(summary) <= 500),
    skill_keys       text[] NOT NULL DEFAULT '{{}}',
    sort             smallint NOT NULL DEFAULT 0,
    visibility       text NOT NULL DEFAULT 'shown' CHECK (visibility IN ('shown', 'hidden', 'withdrawn')),
    visibility_reason text CHECK (char_length(visibility_reason) <= 500),
    visibility_by_name text,
    visibility_at    timestamptz,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (parent_id IS NULL OR parent_id <> id)
);
CREATE INDEX ix_training_topic_parent ON training.topic (parent_id);
INSERT INTO training.topic (key, name_ar, name_fr, name_en, skill_keys, sort, created_by) VALUES
    ('first_aid', 'الإسعافات الأولية', 'Premiers secours', 'First aid', '{{advanced_first_aid}}', 1, 'system'),
    ('fire', 'مكافحة الحرائق', 'Lutte contre l''incendie', 'Firefighting', '{{}}', 2, 'system'),
    ('rescue', 'الإنقاذ', 'Sauvetage', 'Rescue', '{{}}', 3, 'system'),
    ('hazmat', 'المواد الخطرة', 'Matières dangereuses', 'Hazardous materials', '{{hazmat}}', 4, 'system'),
    ('road', 'السياقة والتموقع على الطريق', 'Conduite et positionnement', 'Driving and road positioning',
     '{{heavy_driver}}', 5, 'system'),
    ('safety', 'السلامة الشخصية والاتصال', 'Sécurité et transmissions', 'Personal safety and radio', '{{}}', 6, 'system');
INSERT INTO training.topic (key, parent_id, name_ar, name_fr, name_en, skill_keys, sort, created_by)
SELECT c.key, p.id, c.name_ar, c.name_fr, c.name_en, c.skills::text[], c.sort, 'system'
FROM (VALUES
    ('bleeding', 'first_aid', 'النزيف والضمادات', 'Hémorragies et pansements', 'Bleeding and dressings', '{{}}', 1),
    ('cpr', 'first_aid', 'الإنعاش القلبي الرئوي', 'Réanimation cardio-pulmonaire', 'CPR', '{{}}', 2),
    ('cpr_child', 'first_aid', 'الإنعاش عند الطفل والرضيع', 'RCP de l''enfant et du nourrisson', 'Child and infant CPR',
     '{{advanced_first_aid}}', 3),
    ('fractures', 'first_aid', 'الكسور ونقل المصاب', 'Fractures et relevage', 'Fractures and lifting', '{{}}', 4),
    ('building_fire', 'fire', 'حرائق المباني والتهوية', 'Feux de bâtiment et ventilation', 'Building fires and ventilation',
     '{{}}', 1),
    ('ev_fire', 'fire', 'حرائق المركبات الكهربائية', 'Feux de véhicules électriques', 'Electric vehicle fires', '{{}}', 2),
    ('forest_fire', 'fire', 'حرائق الغابات', 'Feux de forêt', 'Forest fires', '{{}}', 3),
    ('rope', 'rescue', 'الإنقاذ بالحبال والمرتفعات', 'Sauvetage en hauteur', 'Rope and high-angle rescue',
     '{{rope_rescue,high_angle}}', 1),
    ('water', 'rescue', 'الإنقاذ المائي والغوص', 'Sauvetage aquatique et plongée', 'Water rescue and diving',
     '{{swift_water,diving}}', 2),
    ('usar', 'rescue', 'البحث تحت الأنقاض', 'Recherche sous décombres', 'Search under rubble', '{{usar}}', 3),
    ('hazmat_id', 'hazmat', 'التعرّف على المواد الخطرة', 'Identification des matières', 'Identifying the materials',
     '{{}}', 1),
    ('decon', 'hazmat', 'الحماية وإزالة التلوث', 'Protection et décontamination', 'Protection and decontamination',
     '{{}}', 2),
    ('highway', 'road', 'التموقع على الطريق السيارة', 'Positionnement sur autoroute', 'Highway positioning', '{{}}', 1),
    ('emergency_driving', 'road', 'السياقة الاستعجالية', 'Conduite d''urgence', 'Emergency driving', '{{}}', 2),
    ('breathing', 'safety', 'جهاز التنفس', 'Appareil respiratoire', 'Breathing apparatus', '{{}}', 1),
    ('radio', 'safety', 'الاتصال اللاسلكي', 'Transmissions radio', 'Radio procedure', '{{}}', 2)
) AS c(key, parent, name_ar, name_fr, name_en, skills, sort)
JOIN training.topic p ON p.key = c.parent;

CREATE TABLE training.media (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    kind             text NOT NULL CHECK (kind IN ('video', 'pdf')),
    title            text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 200),
    skill_keys       text[] NOT NULL DEFAULT '{{}}',
    kind_keys        text[] NOT NULL DEFAULT '{{}}',
    topic_ids        uuid[] NOT NULL DEFAULT '{{}}',
    source           text CHECK (char_length(source) <= 200),
    upload_id        text UNIQUE,
    object_key       text,
    -- The light copy the phones download (the original when the server cannot make one), and the thumbnail.
    mobile_key       text,
    thumb_key        text,
    content_type     text NOT NULL,
    sha256           text NOT NULL CHECK (sha256 ~ '^[0-9a-f]{{64}}$'),
    bytes            bigint NOT NULL CHECK (bytes > 0),
    mobile_bytes     bigint,
    duration_s       integer CHECK (duration_s >= 0),
    pages            integer CHECK (pages >= 0),
    chapters         jsonb NOT NULL DEFAULT '[]',
    version          smallint NOT NULL DEFAULT 1,
    replaces_id      uuid REFERENCES training.media(id) ON DELETE SET NULL,
    state            text NOT NULL DEFAULT 'uploading'
                     CHECK (state IN ('uploading', 'verifying', 'processing', 'ready', 'rejected')),
    visibility       text NOT NULL DEFAULT 'shown' CHECK (visibility IN ('shown', 'hidden', 'withdrawn')),
    visibility_reason text CHECK (char_length(visibility_reason) <= 500),
    visibility_by_name text,
    visibility_at    timestamptz,
    published        boolean NOT NULL DEFAULT false,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_training_media_state ON training.media (state) WHERE state IN ('verifying', 'processing');

CREATE TABLE training.lesson (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    title            text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 200),
    summary          text CHECK (char_length(summary) <= 1000),
    skill_keys       text[] NOT NULL DEFAULT '{{}}',
    min_level        smallint NOT NULL DEFAULT 0 CHECK (min_level BETWEEN 0 AND 9),
    kind_keys        text[] NOT NULL DEFAULT '{{}}',
    topic_ids        uuid[] NOT NULL DEFAULT '{{}}',
    minutes          smallint NOT NULL DEFAULT 8 CHECK (minutes BETWEEN 1 AND 30),
    -- [{{"title": ..., "body": ...}}], at most 12 paragraphs.
    paragraphs       jsonb NOT NULL DEFAULT '[]',
    media_ids        uuid[] NOT NULL DEFAULT '{{}}',
    pass_pct         smallint CHECK (pass_pct BETWEEN 50 AND 100),
    quiz_size        smallint CHECK (quiz_size BETWEEN 3 AND 10),
    max_attempts     smallint CHECK (max_attempts BETWEEN 1 AND 10),
    validity_months  smallint CHECK (validity_months BETWEEN 1 AND 120),
    offline          boolean NOT NULL DEFAULT true,
    -- An update of published content waits here, unseen by the agents, until a person publishes it (Yamen: «المزامنة
    -- مع ما تم تحيينه مع ما هو منشور»); the agents keep the published version meanwhile.
    pending          jsonb,
    pending_by_name  text,
    pending_at       timestamptz,
    state            text NOT NULL DEFAULT 'draft' CHECK (state IN ('draft', 'published', 'archived')),
    visibility       text NOT NULL DEFAULT 'shown' CHECK (visibility IN ('shown', 'hidden', 'withdrawn')),
    visibility_reason text CHECK (char_length(visibility_reason) <= 500),
    visibility_by_name text,
    visibility_at    timestamptz,
    version          integer NOT NULL DEFAULT 1,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    published_at     timestamptz,
    updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE training.question (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    skill_keys       text[] NOT NULL DEFAULT '{{}}',
    topic_ids        uuid[] NOT NULL DEFAULT '{{}}',
    text             text NOT NULL CHECK (char_length(text) BETWEEN 5 AND 500),
    options          jsonb NOT NULL,
    correct          smallint NOT NULL CHECK (correct BETWEEN 0 AND 5),
    explanation      text CHECK (char_length(explanation) <= 1000),
    -- {{"lesson_id", "paragraph", "media_id", "second", "page"}}: where the answer is explained.
    ref              jsonb NOT NULL DEFAULT '{{}}',
    tags             text[] NOT NULL DEFAULT '{{}}',
    difficulty       text NOT NULL DEFAULT 'medium' CHECK (difficulty IN ('easy', 'medium', 'hard')),
    origin           text NOT NULL CHECK (origin IN ('school', 'manual', 'ai')),
    review           text NOT NULL DEFAULT 'approved' CHECK (review IN ('pending', 'approved', 'rejected')),
    review_reason    text CHECK (char_length(review_reason) <= 500),
    reviewed_by_name text,
    reviewed_at      timestamptz,
    pending          jsonb,
    pending_by_name  text,
    pending_at       timestamptz,
    active           boolean NOT NULL DEFAULT true,
    visibility       text NOT NULL DEFAULT 'shown' CHECK (visibility IN ('shown', 'hidden', 'withdrawn')),
    visibility_reason text CHECK (char_length(visibility_reason) <= 500),
    version          integer NOT NULL DEFAULT 1,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (jsonb_typeof(options) = 'array' AND jsonb_array_length(options) BETWEEN 2 AND 6),
    CHECK (correct < jsonb_array_length(options))
);

CREATE INDEX ix_training_media_topics ON training.media USING gin (topic_ids);
CREATE INDEX ix_training_lesson_topics ON training.lesson USING gin (topic_ids);
CREATE INDEX ix_training_question_topics ON training.question USING gin (topic_ids);

CREATE TABLE training.lesson_question (
    lesson_id   uuid NOT NULL REFERENCES training.lesson(id) ON DELETE CASCADE,
    question_id uuid NOT NULL REFERENCES training.question(id) ON DELETE CASCADE,
    position    smallint NOT NULL DEFAULT 0,
    PRIMARY KEY (lesson_id, question_id)
);
CREATE INDEX ix_lesson_question_question ON training.lesson_question (question_id);

CREATE TABLE training.campaign (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    title            text NOT NULL CHECK (char_length(title) BETWEEN 3 AND 200),
    source_kind      text NOT NULL CHECK (source_kind IN ('incident', 'protocol', 'season', 'ai', 'other')),
    source_ref       text CHECK (char_length(source_ref) <= 200),
    incident_id      uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    lesson_ids       uuid[] NOT NULL,
    skill_keys       text[] NOT NULL DEFAULT '{{}}',
    unit_ids         uuid[] NOT NULL DEFAULT '{{}}',
    agent_ids        uuid[] NOT NULL DEFAULT '{{}}',
    target_gouvernorats smallint[] NOT NULL DEFAULT '{{}}',
    due              date NOT NULL,
    state            text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'closed')),
    assigned         integer NOT NULL DEFAULT 0,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    closed_at        timestamptz
);

CREATE TABLE training.assignment (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    agent_id         uuid NOT NULL REFERENCES inv.agent(id) ON DELETE CASCADE,
    unit_id          uuid REFERENCES ops.unit(id) ON DELETE SET NULL,
    lesson_id        uuid NOT NULL REFERENCES training.lesson(id) ON DELETE CASCADE,
    reason           text NOT NULL CHECK (reason IN ('cert', 'campaign', 'induction', 'suggested', 'manual')),
    campaign_id      uuid REFERENCES training.campaign(id) ON DELETE SET NULL,
    skill_key        text,
    cert_expires     date,
    assigned_at      timestamptz NOT NULL DEFAULT now(),
    due              date,
    state            text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'done', 'cancelled')),
    done_at          timestamptz,
    best_pct         smallint,
    attempts         smallint NOT NULL DEFAULT 0,
    reminded_at      timestamptz,
    alerted_at       timestamptz,
    failed_alerted_at timestamptz,
    cancelled_reason text CHECK (char_length(cancelled_reason) <= 500)
);
CREATE INDEX ix_training_assignment_agent ON training.assignment (agent_id, state);
CREATE INDEX ix_training_assignment_scope ON training.assignment (gouvernorat_code, state, due);
-- One open assignment of a lesson per agent.
CREATE UNIQUE INDEX uq_training_assignment_open ON training.assignment (agent_id, lesson_id) WHERE state = 'open';

CREATE TABLE training.attempt (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    agent_id         uuid NOT NULL REFERENCES inv.agent(id) ON DELETE CASCADE,
    lesson_id        uuid NOT NULL REFERENCES training.lesson(id) ON DELETE CASCADE,
    assignment_id    uuid REFERENCES training.assignment(id) ON DELETE SET NULL,
    -- The phone's own id of the attempt: sent twice (offline queue), kept once.
    local_id         text NOT NULL CHECK (char_length(local_id) BETWEEN 8 AND 64),
    practice         boolean NOT NULL DEFAULT false,
    taken_at         timestamptz NOT NULL,
    received_at      timestamptz NOT NULL DEFAULT now(),
    -- [{{"question_id", "version", "text", "options", "correct", "choice", "paragraph"}}]
    answers          jsonb NOT NULL,
    score_pct        smallint NOT NULL CHECK (score_pct BETWEEN 0 AND 100),
    passed           boolean NOT NULL,
    UNIQUE (agent_id, local_id)
);
CREATE INDEX ix_training_attempt_lesson ON training.attempt (lesson_id, taken_at);
CREATE INDEX ix_training_attempt_scope ON training.attempt (gouvernorat_code, taken_at);

CREATE TABLE training.slot (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    unit_id          uuid NOT NULL REFERENCES ops.unit(id) ON DELETE CASCADE,
    starts_at        timestamptz NOT NULL,
    minutes          smallint NOT NULL DEFAULT 25 CHECK (minutes BETWEEN 10 AND 240),
    lesson_ids       uuid[] NOT NULL DEFAULT '{{}}',
    note             text CHECK (char_length(note) <= 300),
    state            text NOT NULL DEFAULT 'planned' CHECK (state IN ('planned', 'cancelled', 'done')),
    cancelled_reason text CHECK (char_length(cancelled_reason) <= 300),
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_training_slot_unit ON training.slot (unit_id, starts_at);

-- The revision of the library each phone last downloaded: the training team sees which phones are in step with
-- what is published.
CREATE TABLE training.device_sync (
    device_id        uuid PRIMARY KEY REFERENCES ops.staff_device(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    rev              bigint NOT NULL,
    lessons          integer NOT NULL DEFAULT 0,
    media            integer NOT NULL DEFAULT 0,
    synced_at        timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE training.suggestion (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    kind             text NOT NULL CHECK (kind IN ('campaign', 'lesson_needed', 'agent_lesson')),
    -- One open suggestion per subject (a difficulty, an agent and a lesson).
    subject          text NOT NULL CHECK (char_length(subject) <= 200),
    title            text NOT NULL CHECK (char_length(title) <= 200),
    detail           text CHECK (char_length(detail) <= 1000),
    evidence         jsonb NOT NULL DEFAULT '{{}}',
    agent_id         uuid REFERENCES inv.agent(id) ON DELETE CASCADE,
    lesson_id        uuid REFERENCES training.lesson(id) ON DELETE CASCADE,
    state            text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'accepted', 'dismissed')),
    reason           text CHECK (char_length(reason) <= 500),
    decided_by_name  text,
    decided_at       timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_training_suggestion_open ON training.suggestion (gouvernorat_code, kind, subject)
    WHERE state = 'open';

{_POLICIES}
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = "DROP SCHEMA training CASCADE;"


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
