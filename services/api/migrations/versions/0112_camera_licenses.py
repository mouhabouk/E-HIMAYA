"""Early-warning cameras of the institutions: the trial, the written request, the activation codes (Yamen 2026-11-14,
docs/guides/early-warning-cameras.md).

* ``reports.live_stream`` gains the camera's serial number (from its plate, fixed in the written request), who added
  it (``origin``: ``staff`` for a device the Civil Protection registered, ``org`` for one the institution added from
  its app) and ``active_until``: an institution's camera warns only while it is in its trial or in an active licence;
  after that its alarms are kept and alert no one, and the app and the dashboard show «not activated».
* ``org.camera_trial``: one trial of one camera per institution, held by its identifier (tax number or RNE), so a new
  account of the same institution gets no second trial. The trial stays when the institution is removed. It opens only
  once the institution paid for its bridge (Yamen 2026-11-15): the first purchase carries the bridge, and the first
  camera then warns free for ``orgs.camera_trial_months`` (3).
* ``org.camera_request``: the institution's request and its lines (a number of devices, optionally their serial
  numbers, and a number of months). Two channels: ``letter`` (the formal letter's reference and date, paid at the
  office, decided by the administrative role the system administrator chooses, ``orgs.license_issuers``) and
  ``online`` (the electronic form of the app, paid online; the codes go out on payment, or wait for an issuer above
  ``orgs.camera_auto_issue_max`` devices). ``bridge``: the request carries the bridge (the institution's first
  purchase; it may then hold no line, the bridge alone for the free months); ``terms_accepted_at``: when the owner
  accepted the terms shown in the form (the bridge's price and the free months).
* ``org.camera_payment``: the online payment of a request at the payment provider (ClicToPay, Konnect, or the
  simulator), confirmed by asking the provider, never by trusting the redirect.
* ``org.camera_license``: one per line of an approved request. The system generates a code, mails it to the
  institution and keeps only its blind index and its last four characters; the code is used once, by that institution,
  within ``orgs.camera_code_days`` (7). Redeemed, it activates ``seats`` devices for its months: the listed serial
numbers first, then the institution's other cameras in the order they were added. Reminders go
  out 7 days and 1 day before the end, and a notice when the alerts stop.

Revision ID: 0112_camera_licenses
Revises: 0111_coverage_followups
Create Date: 2026-11-14
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0112_camera_licenses"
down_revision: str | None = "0111_coverage_followups"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE reports.live_stream
    ADD COLUMN serial_number text CHECK (serial_number ~ '^[A-Za-z0-9._/-]{3,64}$'),
    ADD COLUMN origin        text NOT NULL DEFAULT 'staff' CHECK (origin IN ('staff', 'org')),
    ADD COLUMN active_until  timestamptz,
    ADD CONSTRAINT ck_live_stream_org_origin CHECK (
        origin = 'staff' OR (org_id IS NOT NULL AND source = 'camera' AND serial_number IS NOT NULL));
-- A device is in one institution at a time (an ended stream frees its serial number).
CREATE UNIQUE INDEX ux_live_stream_serial ON reports.live_stream (upper(serial_number))
    WHERE serial_number IS NOT NULL AND status IN ('pending', 'live');
CREATE INDEX ix_live_stream_org_cameras ON reports.live_stream (org_id) WHERE org_id IS NOT NULL;

CREATE TABLE org.camera_trial (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    identifier_type  text NOT NULL CHECK (identifier_type IN ('mf', 'rne')),
    identifier       text NOT NULL,
    org_id           uuid REFERENCES org.organization(id) ON DELETE SET NULL,
    stream_id        uuid REFERENCES reports.live_stream(id) ON DELETE SET NULL,
    serial_number    text NOT NULL,
    started_at       timestamptz NOT NULL DEFAULT now(),
    ends_at          timestamptz NOT NULL,
    reminded_7_at    timestamptz,
    reminded_1_at    timestamptz,
    ended_notice_at  timestamptz,
    CONSTRAINT ux_camera_trial_identifier UNIQUE (identifier_type, identifier),
    CONSTRAINT ck_camera_trial_period CHECK (ends_at > started_at)
);
CREATE INDEX ix_camera_trial_org ON org.camera_trial (org_id);
-- One trial per device as well, whatever the institution.
CREATE UNIQUE INDEX ux_camera_trial_serial ON org.camera_trial (upper(serial_number));
CREATE INDEX ix_camera_trial_due ON org.camera_trial (ends_at) WHERE ended_notice_at IS NULL;

CREATE TABLE org.camera_request (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id        uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    channel       text NOT NULL DEFAULT 'letter' CHECK (channel IN ('letter', 'online')),
    reference     text CHECK (char_length(reference) BETWEEN 1 AND 60),
    letter_date   date,
    -- [{"count": 3, "serials": ["DS2TD...", ...], "months": 12}, ...]; serials may be fewer than count, or none
    lines         jsonb NOT NULL CHECK (jsonb_typeof(lines) = 'array' AND jsonb_array_length(lines) BETWEEN 0 AND 10),
    bridge        boolean NOT NULL DEFAULT false,
    terms_accepted_at timestamptz,
    amount_millimes bigint CHECK (amount_millimes >= 0),
    note          text CHECK (char_length(note) <= 500),
    state         text NOT NULL DEFAULT 'pending' CHECK (
        state IN ('awaiting_payment', 'pending', 'approved', 'rejected', 'withdrawn', 'cancelled')),
    submitted_by  uuid NOT NULL REFERENCES identity.account(user_id),
    submitted_at  timestamptz NOT NULL DEFAULT now(),
    decided_by    text,
    decided_at    timestamptz,
    payment_ref   text CHECK (char_length(payment_ref) <= 60),
    reason        text CHECK (char_length(reason) <= 300),
    CONSTRAINT ck_camera_request_decided CHECK ((state IN ('approved', 'rejected')) = (decided_at IS NOT NULL)),
    CONSTRAINT ck_camera_request_approved CHECK (state <> 'approved' OR payment_ref IS NOT NULL),
    CONSTRAINT ck_camera_request_rejected CHECK (state <> 'rejected' OR reason IS NOT NULL),
    CONSTRAINT ck_camera_request_letter CHECK (channel = 'online' OR (reference IS NOT NULL AND letter_date IS NOT NULL)),
    CONSTRAINT ck_camera_request_online CHECK (channel = 'letter' OR amount_millimes IS NOT NULL),
    CONSTRAINT ck_camera_request_something CHECK (bridge OR jsonb_array_length(lines) >= 1)
);
CREATE INDEX ix_camera_request_org ON org.camera_request (org_id, submitted_at DESC);
CREATE INDEX ix_camera_request_pending ON org.camera_request (submitted_at) WHERE state = 'pending';

CREATE TABLE org.camera_license (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id           uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    request_id       uuid NOT NULL REFERENCES org.camera_request(id) ON DELETE CASCADE,
    line             smallint NOT NULL CHECK (line BETWEEN 0 AND 9),
    serials          text[] NOT NULL CHECK (cardinality(serials) <= 50),
    seats            smallint NOT NULL CHECK (seats BETWEEN 1 AND 50),
    months           smallint NOT NULL CHECK (months BETWEEN 1 AND 60),
    code_hash        bytea NOT NULL UNIQUE,
    code_hint        text NOT NULL CHECK (char_length(code_hint) = 4),
    code_expires_at  timestamptz NOT NULL,
    state            text NOT NULL DEFAULT 'issued' CHECK (state IN ('issued', 'active', 'ended', 'revoked', 'lapsed')),
    issued_by        text NOT NULL,
    issued_at        timestamptz NOT NULL DEFAULT now(),
    redeemed_by      uuid REFERENCES identity.account(user_id),
    starts_at        timestamptz,
    ends_at          timestamptz,
    revoked_by       text,
    revoked_at       timestamptz,
    revoke_reason    text CHECK (char_length(revoke_reason) <= 300),
    reminded_7_at    timestamptz,
    reminded_1_at    timestamptz,
    ended_notice_at  timestamptz,
    CONSTRAINT ux_camera_license_line UNIQUE (request_id, line),
    CONSTRAINT ck_camera_license_redeemed CHECK (
        (state IN ('issued', 'lapsed')) = (starts_at IS NULL) AND (starts_at IS NULL) = (ends_at IS NULL)),
    CONSTRAINT ck_camera_license_revoked CHECK ((state = 'revoked') = (revoked_at IS NOT NULL)),
    CONSTRAINT ck_camera_license_seats CHECK (seats >= cardinality(serials))
);
CREATE INDEX ix_camera_license_org ON org.camera_license (org_id, issued_at DESC);
CREATE INDEX ix_camera_license_due ON org.camera_license (ends_at) WHERE state = 'active';
CREATE INDEX ix_camera_license_code_due ON org.camera_license (code_expires_at) WHERE state = 'issued';

CREATE TABLE org.camera_payment (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    org_id           uuid NOT NULL REFERENCES org.organization(id) ON DELETE CASCADE,
    request_id       uuid NOT NULL REFERENCES org.camera_request(id) ON DELETE CASCADE,
    provider         text NOT NULL CHECK (provider IN ('sim', 'clictopay', 'konnect')),
    amount_millimes  bigint NOT NULL CHECK (amount_millimes > 0),
    state            text NOT NULL DEFAULT 'created' CHECK (
        state IN ('created', 'paid', 'failed', 'cancelled', 'refund_due', 'refunded')),
    provider_ref     text CHECK (char_length(provider_ref) <= 120),
    checkout_url     text CHECK (char_length(checkout_url) <= 2000),
    created_by       uuid NOT NULL REFERENCES identity.account(user_id),
    created_at       timestamptz NOT NULL DEFAULT now(),
    paid_at          timestamptz,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CONSTRAINT ux_camera_payment_ref UNIQUE (provider, provider_ref),
    CONSTRAINT ck_camera_payment_paid CHECK ((state IN ('paid', 'refund_due', 'refunded')) = (paid_at IS NOT NULL))
);
CREATE INDEX ix_camera_payment_request ON org.camera_payment (request_id, created_at DESC);
CREATE INDEX ix_camera_payment_open ON org.camera_payment (created_at) WHERE state = 'created';

-- The change journal (migration 0097), like every table of its schema.
SELECT audit.journal_attach('org.camera_trial'::regclass, false);
SELECT audit.journal_attach('org.camera_request'::regclass, false);
SELECT audit.journal_attach('org.camera_license'::regclass, false);
SELECT audit.journal_attach('org.camera_payment'::regclass, false);
"""

DOWNGRADE = """
DROP TABLE org.camera_payment;
DROP TABLE org.camera_license;
DROP TABLE org.camera_request;
DROP TABLE org.camera_trial;
DROP INDEX reports.ix_live_stream_org_cameras;
DROP INDEX reports.ux_live_stream_serial;
ALTER TABLE reports.live_stream
    DROP CONSTRAINT ck_live_stream_org_origin,
    DROP COLUMN serial_number,
    DROP COLUMN origin,
    DROP COLUMN active_until;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
