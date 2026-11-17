"""The auditor's window, AU1 (Yamen 2026-11-17; additions/38-auditor, docs/phase-au/design-au.md).

The window itself reads what already exists (the change journal, the audit log, the accounts, the permission rules,
the shifts and the resources); this migration adds only the notes and recommendations the auditor sends, and their
receipts:

* ``register.auditor_note``: one note or recommendation, by whom, when, about which change of the journal.
* ``register.auditor_note_recipient``: one row per recipient account, with the first opening (the receipt), the last
  one and the count, so that the auditor sees who opened it and when, and who has not.

Row level security: open to the signed-in scopes; the API keeps a recipient to their own notes and an auditor to the
notes of their scope. Both tables are in the change journal (the note's text as a personal row: traced, not stored).

Revision ID: 0129_auditor
Revises: 0127_forecast_sources
Create Date: 2026-11-17
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0129_auditor"
down_revision: str | None = "0127_forecast_sources"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE register.auditor_note (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    kind             text NOT NULL CHECK (kind IN ('note', 'recommendation')),
    subject          text NOT NULL CHECK (length(subject) BETWEEN 3 AND 200),
    body             text NOT NULL CHECK (length(body) BETWEEN 1 AND 5000),
    change_id        bigint,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_auditor_note_created ON register.auditor_note (created_at DESC);

CREATE TABLE register.auditor_note_recipient (
    note_id          uuid NOT NULL REFERENCES register.auditor_note(id) ON DELETE CASCADE,
    account_id       text NOT NULL,
    name             text,
    roles            text,
    gouvernorat_code smallint REFERENCES geo.gouvernorat(code),
    delivered_at     timestamptz NOT NULL DEFAULT now(),
    opened_at        timestamptz,
    last_opened_at   timestamptz,
    opens            integer NOT NULL DEFAULT 0 CHECK (opens >= 0),
    PRIMARY KEY (note_id, account_id)
);
CREATE INDEX ix_auditor_note_recipient_account ON register.auditor_note_recipient (account_id, delivered_at DESC);

ALTER TABLE register.auditor_note ENABLE ROW LEVEL SECURITY;
CREATE POLICY auditor_note_all ON register.auditor_note
    USING (ehimaya.scope() <> 'none') WITH CHECK (ehimaya.scope() <> 'none');
ALTER TABLE register.auditor_note_recipient ENABLE ROW LEVEL SECURITY;
CREATE POLICY auditor_note_recipient_all ON register.auditor_note_recipient
    USING (ehimaya.scope() <> 'none') WITH CHECK (ehimaya.scope() <> 'none');

SELECT audit.journal_attach('register.auditor_note', true);
SELECT audit.journal_attach('register.auditor_note_recipient', false);
"""

DOWNGRADE = """
DROP TABLE register.auditor_note_recipient;
DROP TABLE register.auditor_note;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
