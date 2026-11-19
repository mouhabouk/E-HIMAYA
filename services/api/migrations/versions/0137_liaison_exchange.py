"""The automatic link with the partner bodies that have a system, OS20-1 (Yamen, 2026-11-19: «أعجبتني الفكرة بإمكانك
استغلالها عند كل تدخل»; «إلى أن تتم عملية الاتفاق مع الجهات يمكن لمدير النظام حجبها وقتيا»; docs/phase-os20-1).

The phone stays the link with every body (OS20). The channel becomes a property of a body:

* ``two_way``: the body's system receives a report shared by the room and answers it (received, accepted with its
  means and arrival, en route, on scene, short messages), and offers incidents or support requests to the room;
* ``notify``: the body receives and acknowledges, nothing more;
* ``trial``: a trial of the link with a simulated partner [SIM], never relied upon;
* ``phone``: the phone only, as before (the default of every body).

* ``liaison.agreement``: the agreement of a body: the channel's endpoint, the HMAC key (encrypted), its expiry, the data
  profile (what is sent, what only with a written reason, what never), the receipt window and attempts, the last
  connection test.
* ``liaison.share``: a report shared with a party, one per party (the party itself is unique per body and report,
  ``uq_party``): the fields sent, the reason for the personal ones, its state and the partner's answers.
* ``liaison.message``: the short messages of a share, both ways.
* ``liaison.exchange``: every message sent and received, as it went, with its delivery, signature and attempts. A log:
  never edited by a person, kept with the report.
* ``liaison.inbound``: an incident or a support request a body offers. Nothing enters the room without an agent:
  a report is created with the body as its source, it is linked to a nearby report, or declined with a reason.

A report entered from an offer is a room report whose intake channel is ``partner``.

Revision ID: 0137_liaison_exchange
Revises: 0136_split_buttons, 0136_tracking (it joins the two heads)
Create Date: 2026-11-19
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0137_liaison_exchange"
down_revision: str | tuple[str, ...] | None = ("0136_split_buttons", "0136_tracking")
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_READ = f"gouvernorat_code IS NULL OR {_OWN}"

UPGRADE = f"""
ALTER TABLE liaison.body ADD COLUMN channel text NOT NULL DEFAULT 'phone'
    CHECK (channel IN ('two_way', 'notify', 'trial', 'phone'));

CREATE TABLE liaison.agreement (
    body_id          uuid PRIMARY KEY REFERENCES liaison.body(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    reference        text CHECK (char_length(reference) <= 200),
    signed_on        date,
    endpoint         text CHECK (endpoint ~ '^https://[^ ]{{4,}}$' AND length(endpoint) <= 308),
    key_id           text CHECK (key_id ~ '^[A-Za-z0-9_-]{{8,64}}$'),
    key_enc          bytea,
    key_expires_on   date,
    profile          jsonb NOT NULL DEFAULT '{{}}',
    receipt_window_s smallint NOT NULL DEFAULT 60 CHECK (receipt_window_s BETWEEN 10 AND 600),
    attempts         smallint NOT NULL DEFAULT 3 CHECK (attempts BETWEEN 1 AND 10),
    tested_at        timestamptz,
    test_ok          boolean,
    test_detail      text CHECK (char_length(test_detail) <= 300),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    updated_by_name  text CHECK (char_length(updated_by_name) <= 200),
    version          integer NOT NULL DEFAULT 1
);
CREATE UNIQUE INDEX uq_agreement_key ON liaison.agreement (key_id) WHERE key_id IS NOT NULL;

CREATE TABLE liaison.share (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    party_id         uuid NOT NULL UNIQUE REFERENCES liaison.party(id) ON DELETE CASCADE,
    incident_id      uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    body_id          uuid NOT NULL REFERENCES liaison.body(id),
    channel          text NOT NULL CHECK (channel IN ('two_way', 'notify', 'trial')),
    fields           text[] NOT NULL,
    reason           text CHECK (char_length(reason) <= 300),
    note             text CHECK (char_length(note) <= 500),
    state            text NOT NULL DEFAULT 'pending'
        CHECK (state IN ('pending', 'received', 'accepted', 'en_route', 'on_scene', 'declined')),
    sent_at          timestamptz NOT NULL DEFAULT now(),
    received_at      timestamptz,
    accepted_at      timestamptz,
    means            text CHECK (char_length(means) <= 200),
    eta_at           timestamptz,
    en_route_at      timestamptz,
    on_scene_at      timestamptz,
    declined_at      timestamptz,
    declined_reason  text CHECK (char_length(declined_reason) <= 300),
    attempts         smallint NOT NULL DEFAULT 0,
    call_bar_at      timestamptz,
    simulated        boolean NOT NULL DEFAULT false,
    by_name          text CHECK (char_length(by_name) <= 200),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_share_incident ON liaison.share (incident_id);

CREATE TABLE liaison.message (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    share_id         uuid NOT NULL REFERENCES liaison.share(id) ON DELETE CASCADE,
    incident_id      uuid NOT NULL REFERENCES ops.incident(id) ON DELETE CASCADE,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    direction        text NOT NULL CHECK (direction IN ('out', 'in')),
    text             text NOT NULL CHECK (char_length(text) BETWEEN 1 AND 500),
    by_name          text CHECK (char_length(by_name) <= 200),
    at               timestamptz NOT NULL DEFAULT now(),
    received_at      timestamptz
);
CREATE INDEX ix_message_share ON liaison.message (share_id, at);

CREATE TABLE liaison.exchange (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    body_id          uuid REFERENCES liaison.body(id),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    incident_id      uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    share_id         uuid REFERENCES liaison.share(id) ON DELETE SET NULL,
    message_id       uuid REFERENCES liaison.message(id) ON DELETE SET NULL,
    direction        text NOT NULL CHECK (direction IN ('out', 'in')),
    event            text NOT NULL CHECK (event ~ '^[a-z_]+\\.[a-z_]+$'),
    idempotency_key  text NOT NULL CHECK (char_length(idempotency_key) BETWEEN 4 AND 120),
    payload          jsonb NOT NULL,
    signature_ok     boolean,
    delivery         text NOT NULL DEFAULT 'pending'
        CHECK (delivery IN ('pending', 'received', 'refused', 'accepted', 'stale')),
    attempts         smallint NOT NULL DEFAULT 0,
    next_attempt_at  timestamptz,
    received_at      timestamptz,
    error            text CHECK (char_length(error) <= 300),
    simulated        boolean NOT NULL DEFAULT false,
    by_name          text CHECK (char_length(by_name) <= 200),
    at               timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX uq_exchange_key ON liaison.exchange (direction, coalesce(body_id, '00000000-0000-0000-0000-000000000000'), idempotency_key);
CREATE INDEX ix_exchange_at ON liaison.exchange (at DESC);
CREATE INDEX ix_exchange_pending ON liaison.exchange (next_attempt_at) WHERE delivery = 'pending' AND direction = 'out';

CREATE TABLE liaison.inbound (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    body_id          uuid NOT NULL REFERENCES liaison.body(id),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    exchange_id      uuid REFERENCES liaison.exchange(id) ON DELETE SET NULL,
    kind             text NOT NULL CHECK (kind IN ('incident', 'support')),
    category         text CHECK (char_length(category) <= 40),
    title            text NOT NULL CHECK (char_length(title) BETWEEN 2 AND 200),
    description      text CHECK (char_length(description) <= 2000),
    address          text CHECK (char_length(address) <= 200),
    location         geography(POINT, 4326),
    their_ref        text CHECK (char_length(their_ref) <= 120),
    received_at      timestamptz NOT NULL DEFAULT now(),
    state            text NOT NULL DEFAULT 'new' CHECK (state IN ('new', 'created', 'linked', 'declined')),
    decided_at       timestamptz,
    decided_by_name  text CHECK (char_length(decided_by_name) <= 200),
    report_id        uuid REFERENCES reports.report(id) ON DELETE SET NULL,
    incident_id      uuid REFERENCES ops.incident(id) ON DELETE SET NULL,
    decline_reason   text CHECK (char_length(decline_reason) <= 300),
    simulated        boolean NOT NULL DEFAULT false
);
CREATE INDEX ix_inbound_state ON liaison.inbound (state, received_at DESC);

-- A report entered from a body's offer: a room report whose intake channel is the partner.
ALTER TABLE reports.report DROP CONSTRAINT ck_report_intake;
ALTER TABLE reports.report ADD CONSTRAINT ck_report_intake CHECK (
    (source = 'room') = (intake_channel IS NOT NULL AND entered_by IS NOT NULL)
    AND (intake_channel IS NULL OR intake_channel IN ('phone', 'radio', 'in_person', 'other', 'partner'))
);

ALTER TABLE liaison.agreement ENABLE ROW LEVEL SECURITY;
CREATE POLICY agreement_read ON liaison.agreement FOR SELECT USING ({_READ});
CREATE POLICY agreement_write ON liaison.agreement FOR INSERT WITH CHECK (ehimaya.sees_all());
CREATE POLICY agreement_update ON liaison.agreement FOR UPDATE USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());
ALTER TABLE liaison.share ENABLE ROW LEVEL SECURITY;
CREATE POLICY share_own ON liaison.share USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE liaison.message ENABLE ROW LEVEL SECURITY;
CREATE POLICY message_own ON liaison.message USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE liaison.exchange ENABLE ROW LEVEL SECURITY;
CREATE POLICY exchange_own ON liaison.exchange USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE liaison.inbound ENABLE ROW LEVEL SECURITY;
CREATE POLICY inbound_own ON liaison.inbound USING ({_OWN}) WITH CHECK ({_OWN});

-- The change journal: the messages, the log and the offers keep no value (texts, names, places).
SELECT audit.journal_attach('liaison.agreement', true);
SELECT audit.journal_attach('liaison.share', false);
SELECT audit.journal_attach('liaison.message', true);
SELECT audit.journal_attach('liaison.exchange', true);
SELECT audit.journal_attach('liaison.inbound', true);
"""

DOWNGRADE = """
UPDATE reports.report SET intake_channel = 'other' WHERE intake_channel = 'partner';
ALTER TABLE reports.report DROP CONSTRAINT ck_report_intake;
ALTER TABLE reports.report ADD CONSTRAINT ck_report_intake CHECK (
    (source = 'room') = (intake_channel IS NOT NULL AND entered_by IS NOT NULL)
    AND (intake_channel IS NULL OR intake_channel IN ('phone', 'radio', 'in_person', 'other'))
);
DROP TABLE liaison.inbound;
DROP TABLE liaison.exchange;
DROP TABLE liaison.message;
DROP TABLE liaison.share;
DROP TABLE liaison.agreement;
ALTER TABLE liaison.body DROP COLUMN channel;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
