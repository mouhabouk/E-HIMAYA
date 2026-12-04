"""Crisis management, phase 3c (Yamen 2026-12-04): the accounts manager of a partner body.

The system administrator names, for each body working inside the platform, one accounts manager among its active
members (proposed by the body's head) and the cap on the number of its accounts. The manager then submits and keeps
the list of the body's own members from the body's window (until then the room entered it); the system administrator
still accepts or refuses every account.

* liaison.body.accounts_cap: the most accounts the body may hold at once (waiting or active); NULL, no cap set.
* liaison.body_account.manager: the body's accounts manager (one per body), with who proposed it and who named it;
  requested_via says whether a member was entered by the room or submitted by the body's manager.

Revision ID: 0152_body_accounts_manager
Revises: 0151_body_push
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0152_body_accounts_manager"
down_revision: str | None = "0151_body_push"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE liaison.body ADD COLUMN accounts_cap smallint CHECK (accounts_cap BETWEEN 1 AND 500);

ALTER TABLE liaison.body_account
    ADD COLUMN manager               boolean NOT NULL DEFAULT false,
    ADD COLUMN manager_proposed_by   text CHECK (char_length(manager_proposed_by) BETWEEN 2 AND 200),
    ADD COLUMN manager_named_by_name text,
    ADD COLUMN manager_named_at      timestamptz,
    ADD COLUMN requested_via         text NOT NULL DEFAULT 'room' CHECK (requested_via IN ('room', 'manager')),
    ADD CONSTRAINT body_account_manager_named CHECK (
        NOT manager OR (status IN ('active', 'suspended') AND manager_named_at IS NOT NULL)
    );
CREATE UNIQUE INDEX ux_body_account_manager ON liaison.body_account (body_id) WHERE manager;
"""

DOWNGRADE = """
DROP INDEX liaison.ux_body_account_manager;
ALTER TABLE liaison.body_account
    DROP CONSTRAINT body_account_manager_named,
    DROP COLUMN requested_via,
    DROP COLUMN manager_named_at,
    DROP COLUMN manager_named_by_name,
    DROP COLUMN manager_proposed_by,
    DROP COLUMN manager;
ALTER TABLE liaison.body DROP COLUMN accounts_cap;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
