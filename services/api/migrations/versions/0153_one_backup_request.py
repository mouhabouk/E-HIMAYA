"""Self-audit on duplication, item 4 (Yamen 2026-12-04): one reinforcement request from the scene.

A team asks for backup (or warns of a danger to the crew) from three screens: the alert buttons (``ops.crew_alert``),
the situation report (``ops.field_report.backup_needed`` / ``crew_danger``) and the leader's word in the headcount
(``par.sitrep.reinforcement``). The alert is now the one event the room watches; the report and the word write it too,
and keep a link to it. One incident may carry several requests, each with the means or partner bodies it names
(items), from several teams, in ordinary interventions as in a crisis (Yamen 2026-12-04: «التعزيز يمكن أن يكون من أكثر
من جهة لحادث واحد»).

* ops.crew_alert.source: where the request was written (``alert``, ``field_report``, ``par_sitrep``), with
  ``field_report_id`` or ``sitrep_id`` and the free ``note`` the team typed.
* Requests written before this revision by a report or a headcount word become alerts linked to them, marked as
  already seen (the room saw them on the report): nothing stored is removed or rewritten.

Revision ID: 0153_one_backup_request
Revises: 0152_agent_card
Create Date: 2026-12-04
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0153_one_backup_request"
down_revision: str | None = "0152_agent_card"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
ALTER TABLE ops.crew_alert
    ADD COLUMN source text NOT NULL DEFAULT 'alert' CHECK (source IN ('alert', 'field_report', 'par_sitrep')),
    ADD COLUMN field_report_id uuid REFERENCES ops.field_report (id) ON DELETE SET NULL,
    ADD COLUMN sitrep_id bigint REFERENCES par.sitrep (id) ON DELETE SET NULL,
    ADD COLUMN note text CHECK (char_length(note) <= 2000);
CREATE UNIQUE INDEX ux_crew_alert_report ON ops.crew_alert (field_report_id, kind) WHERE field_report_id IS NOT NULL;
CREATE UNIQUE INDEX ux_crew_alert_sitrep ON ops.crew_alert (sitrep_id) WHERE sitrep_id IS NOT NULL;

INSERT INTO ops.crew_alert (incident_id, assignment_id, kind, items, created_by, created_by_name, device_at,
                            created_at, seen_by, seen_by_name, seen_at, source, field_report_id, note)
SELECT r.incident_id, r.assignment_id, 'backup', r.backup_kinds, r.author, r.author_name, r.device_at,
       r.created_at, 'migration:0153', NULL, r.created_at, 'field_report', r.id, left(r.backup_note, 2000)
  FROM ops.field_report r
 WHERE r.backup_needed;
INSERT INTO ops.crew_alert (incident_id, assignment_id, kind, items, created_by, created_by_name, device_at,
                            created_at, seen_by, seen_by_name, seen_at, source, field_report_id)
SELECT r.incident_id, r.assignment_id, 'danger', '{}', r.author, r.author_name, r.device_at,
       r.created_at, 'migration:0153', NULL, r.created_at, 'field_report', r.id
  FROM ops.field_report r
 WHERE r.crew_danger;
INSERT INTO ops.crew_alert (incident_id, assignment_id, kind, items, created_by, created_by_name,
                            created_at, seen_by, seen_by_name, seen_at, source, sitrep_id, note)
SELECT s.incident_id, t.assignment_id, 'backup', '{}', coalesce(t.leader_subject, 'par'), s.by_name,
       s.at, 'migration:0153', NULL, s.at, 'par_sitrep', s.id, left(s.text, 2000)
  FROM par.sitrep s JOIN par.team t ON t.id = s.team_id
 WHERE s.reinforcement;
"""

DOWNGRADE = """
DELETE FROM ops.crew_alert WHERE source <> 'alert';
DROP INDEX ops.ux_crew_alert_sitrep;
DROP INDEX ops.ux_crew_alert_report;
ALTER TABLE ops.crew_alert DROP COLUMN note, DROP COLUMN sitrep_id, DROP COLUMN field_report_id, DROP COLUMN source;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
