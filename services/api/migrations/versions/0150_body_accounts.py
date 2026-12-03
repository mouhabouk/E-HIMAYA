"""Crisis management, phase 3 (Yamen 2026-12-03): the accounts of a partner body working inside the platform.

* liaison.body_account: a member of a body, asked for on the body's behalf (its manager's list, entered by the room)
  and decided by the system administrator alone. Accepted, it becomes a staff account of the role partner_body: a
  username, a temporary password changed at the first sign-in and the generated code of an authenticator app
  (Keycloak required actions). Status pending, active, suspended (by the administrator, or at once for every account of
  the body when the body goes back to "contacted" or is archived; nothing is deleted) or refused (with its reason).

Revision ID: 0150_body_accounts
Revises: 0149_crisis_lessons
Create Date: 2026-12-03
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0150_body_accounts"
down_revision: str | None = "0149_crisis_lessons"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_READ = f"gouvernorat_code IS NULL OR {_OWN}"

UPGRADE = f"""
CREATE TABLE liaison.body_account (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    body_id           uuid NOT NULL REFERENCES liaison.body(id) ON DELETE CASCADE,
    gouvernorat_code  smallint REFERENCES geo.gouvernorat(code),
    full_name         text NOT NULL CHECK (char_length(full_name) BETWEEN 2 AND 200),
    username          text NOT NULL CHECK (username ~ '^[a-z0-9][a-z0-9._-]{{2,59}}$'),
    email             text CHECK (char_length(email) <= 254),
    phone             text CHECK (char_length(phone) <= 30),
    title             text CHECK (char_length(title) <= 200),
    sub_unit          text CHECK (char_length(sub_unit) <= 200),
    status            text NOT NULL DEFAULT 'pending' CHECK (status IN ('pending', 'active', 'suspended', 'refused')),
    account_id        text UNIQUE,
    reason            text CHECK (char_length(reason) <= 500),
    requested_by      text NOT NULL,
    requested_by_name text,
    requested_at      timestamptz NOT NULL DEFAULT now(),
    decided_by_name   text,
    decided_at        timestamptz,
    updated_by_name   text,
    updated_at        timestamptz NOT NULL DEFAULT now(),
    version           integer NOT NULL DEFAULT 1,
    CHECK (status = 'pending' OR decided_at IS NOT NULL),
    CHECK (status <> 'refused' OR reason IS NOT NULL),
    CHECK (status NOT IN ('active', 'suspended') OR account_id IS NOT NULL)
);
CREATE INDEX ix_body_account_body ON liaison.body_account (body_id, requested_at);
CREATE INDEX ix_body_account_pending ON liaison.body_account (requested_at) WHERE status = 'pending';
CREATE UNIQUE INDEX ux_body_account_username ON liaison.body_account (username) WHERE status <> 'refused';

ALTER TABLE liaison.body_account ENABLE ROW LEVEL SECURITY;
CREATE POLICY body_account_read ON liaison.body_account FOR SELECT USING ({_READ});
CREATE POLICY body_account_insert ON liaison.body_account FOR INSERT WITH CHECK ({_OWN});
CREATE POLICY body_account_update ON liaison.body_account FOR UPDATE USING ({_OWN}) WITH CHECK ({_OWN});
"""

DOWNGRADE = """
DROP TABLE liaison.body_account;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
