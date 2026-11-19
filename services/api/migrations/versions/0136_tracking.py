"""The link with the Office's Traccar server, OS11 package A (Yamen 2026-11-17/19; additions/31-traccar).

* ``tracking.link``: the one link (address, read-only token encrypted, transfer mode chosen by the system administrator:
  pull by default, or push from Traccar's forwarding with a shared secret kept as a SHA-256 hash), its thresholds and
  its health. Left out of the change journal (a secret's holder): every change is in the audit log.
* ``tracking.grp``: the Traccar groups (a gouvernorat or a central department) and the gouvernorat each stands for.
* ``tracking.device``: the Traccar devices and the vehicle each is on (the Office's internal number, ``ops.resource
  .code``). The device's phone number, SIM, IP and cells are never stored.
* ``tracking.fix``: the last fix of each vehicle from its tracker (place, speed, time, motion, engine, odometer,
  voltage, accuracy only); a measurement, left out of the change journal like ``ops.crew_position``.
* ``ops.resource.location_source``: who gave the vehicle's position (``tracker`` or ``phone``), and
  ``ops.resource.positioning``: how it is placed, chosen on its fleet card (``gps``, ``phone`` or ``none``: it stays a
  resource of its unit without appearing on the map).

Revision ID: 0136_tracking
Revises: 0134_training
Create Date: 2026-11-19
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0136_tracking"
down_revision: str | None = "0135_report_csv"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
ALTER TABLE ops.resource
    ADD COLUMN location_source text CHECK (location_source IN ('tracker', 'phone')),
    ADD COLUMN positioning text NOT NULL DEFAULT 'phone' CHECK (positioning IN ('gps', 'phone', 'none'));
UPDATE ops.resource SET location_source = 'phone' WHERE location_at IS NOT NULL;

CREATE SCHEMA tracking;

CREATE TABLE tracking.link (
    id                smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    base_url          text CHECK (base_url ~ '^https://'),
    token_enc         bytea,
    enabled           boolean NOT NULL DEFAULT false,
    mode              text NOT NULL DEFAULT 'pull' CHECK (mode IN ('pull', 'push')),
    push_secret_hash  text CHECK (push_secret_hash ~ '^[0-9a-f]{{64}}$'),
    last_push_at      timestamptz,
    poll_s            smallint NOT NULL DEFAULT 30 CHECK (poll_s BETWEEN 15 AND 600),
    silence_s         smallint NOT NULL DEFAULT 120 CHECK (silence_s BETWEEN 30 AND 3600),
    divergence_m      smallint NOT NULL DEFAULT 500 CHECK (divergence_m BETWEEN 100 AND 5000),
    down_after_s      smallint NOT NULL DEFAULT 300 CHECK (down_after_s BETWEEN 60 AND 3600),
    stale_days        smallint NOT NULL DEFAULT 7 CHECK (stale_days BETWEEN 1 AND 90),
    server_version    text CHECK (char_length(server_version) <= 20),
    last_ok_at        timestamptz,
    last_error        text CHECK (char_length(last_error) <= 40),
    last_error_at     timestamptz,
    last_fix_at       timestamptz,
    down_since        timestamptz,
    devices_synced_at timestamptz,
    updated_by_name   text,
    updated_at        timestamptz NOT NULL DEFAULT now()
);
INSERT INTO tracking.link (id) VALUES (1);

CREATE TABLE tracking.grp (
    traccar_id       integer PRIMARY KEY,
    name             text NOT NULL CHECK (char_length(name) <= 120),
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    set_by           text NOT NULL DEFAULT 'auto' CHECK (set_by IN ('auto', 'admin')),
    updated_at       timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE tracking.device (
    traccar_id       integer PRIMARY KEY,
    unique_id        text NOT NULL CHECK (char_length(unique_id) <= 64),
    name             text NOT NULL CHECK (char_length(name) <= 120),
    model            text CHECK (char_length(model) <= 80),
    category         text CHECK (char_length(category) <= 40),
    group_id         integer,
    traccar_state    text CHECK (char_length(traccar_state) <= 20),
    last_update      timestamptz,
    disabled         boolean NOT NULL DEFAULT false,
    resource_id      uuid UNIQUE REFERENCES ops.resource(id) ON DELETE SET NULL,
    matched_by       text CHECK (matched_by IN ('auto', 'admin')),
    ignored          boolean NOT NULL DEFAULT false,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    seen_at          timestamptz NOT NULL DEFAULT now(),
    updated_by_name  text,
    updated_at       timestamptz NOT NULL DEFAULT now(),
    CHECK (NOT (ignored AND resource_id IS NOT NULL))
);
CREATE INDEX ix_tracking_device_gouvernorat ON tracking.device (gouvernorat_code);

CREATE TABLE tracking.fix (
    resource_id      uuid PRIMARY KEY REFERENCES ops.resource(id) ON DELETE CASCADE,
    device_id        integer NOT NULL,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    at               timestamptz NOT NULL,
    location         geography(Point, 4326) NOT NULL,
    lat              double precision NOT NULL,
    lon              double precision NOT NULL,
    kmh              smallint NOT NULL DEFAULT 0,
    course           smallint,
    motion           boolean,
    ignition         boolean,
    odometer_km      numeric(10, 1),
    odometer_source  text CHECK (odometer_source IN ('can', 'device', 'traccar')),
    power_v          double precision,
    sat              smallint,
    hdop             double precision,
    received_at      timestamptz NOT NULL DEFAULT now()
);

ALTER TABLE tracking.device ENABLE ROW LEVEL SECURITY;
CREATE POLICY device_all ON tracking.device USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.fix ENABLE ROW LEVEL SECURITY;
CREATE POLICY fix_all ON tracking.fix USING ({_OWN}) WITH CHECK ({_OWN});
SELECT audit.journal_attach('tracking.grp', false);
SELECT audit.journal_attach('tracking.device', false);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DROP SCHEMA tracking CASCADE;
ALTER TABLE ops.resource DROP COLUMN positioning, DROP COLUMN location_source;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
