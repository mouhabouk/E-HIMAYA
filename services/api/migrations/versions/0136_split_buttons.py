"""قاعدة الأزرار (Yamen 2026-11-19): the buttons that held add, edit and delete of a page together are split into the
page's own keys (``<page>.add``, ``<page>.edit``, ``<page>.delete``), so the administrator reveals or withholds each one
apart. Every grant, hiding and suspension of an old key is copied onto each of its new keys, so nobody gains or loses
anything on the day of the change; an old key gone from the catalogue loses its rows once copied.

Revision ID: 0136_split_buttons
Revises: 0135_report_csv
Create Date: 2026-11-19
"""

from collections.abc import Sequence

import sqlalchemy as sa
from alembic import op

revision: str = "0136_split_buttons"
down_revision: str | None = "0135_report_csv"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

# old key: its new keys (add, edit, delete, as far as the old key held them). An old key among them stays.
SPLITS: tuple[tuple[str, tuple[str, ...]], ...] = (
    ("call_cards.edit", ("call_cards.add", "call_cards.edit", "call_cards.delete")),
    ("address_warnings.edit", ("address_warnings.add", "address_warnings.edit", "address_warnings.delete")),
    ("map.places", ("map.add", "map.edit", "map.delete")),
    ("sensors.manage", ("sensors.add", "sensors.edit")),
    ("towers.manage", ("towers.add", "towers.edit")),
    ("resources.manage", ("resources.add", "resources.edit", "resources.delete")),
    ("inventory.agents_edit", ("inventory.add", "inventory.edit", "inventory.delete")),
    ("fleet.edit", ("fleet.add", "fleet.edit", "fleet.delete")),
    ("consumables.manage", ("consumables.add", "consumables.edit", "consumables.delete")),
    ("field_agents.manage", ("field_agents.add", "field_agents.edit")),
    ("schedule.edit", ("schedule.add", "schedule.edit", "schedule.delete")),
    ("schedule_exchange.post", ("schedule_exchange.add", "schedule_exchange.delete")),
    ("drill.plan", ("drill.add", "drill.edit")),
    ("axes.manage", ("axes.add", "axes.edit")),
    ("register.edit", ("register.add", "register.edit", "register.delete")),
    ("programmes.edit", ("programmes.add", "programmes.edit", "programmes.delete")),
    ("securings.edit", ("securings.add", "securings.edit", "securings.delete")),
    ("strategies.manage", ("strategies.edit", "strategies.delete")),
    ("snacr.special", ("snacr.edit", "snacr.delete")),
    ("notifications.draft", ("notifications.add", "notifications.edit", "notifications.delete")),
    ("forecast_sources.points", ("forecast_sources.add", "forecast_sources.edit")),
    ("safety_tips.edit", ("safety_tips.add", "safety_tips.edit", "safety_tips.delete")),
    ("emergency_guide.edit", ("emergency_guide.add", "emergency_guide.edit")),
    ("personnel.edit", ("personnel.add", "personnel.edit", "personnel.delete")),
    ("training.topics", ("training.add", "training.topics", "training.delete")),
    ("inspections.plan", ("inspections.add", "inspections.delete")),
    ("medical_committee.manage", ("medical_committee.edit", "medical_committee.delete")),
    ("rewards.rules", ("rewards.add", "rewards.edit", "rewards.delete")),
    ("certificates.review", ("certificates.review", "certificates.delete")),
    ("prevention.visits", ("prevention.add", "prevention.edit", "prevention.delete")),
    ("report_templates.edit", ("report_templates.add", "report_templates.edit", "report_templates.delete")),
    ("memory.author", ("memory.add", "memory.edit", "memory.delete")),
    ("field_survey.layers", ("field_survey.add", "field_survey.edit")),
    ("references.manage", ("references.add", "references.edit")),
    ("settings.cap_partners", ("settings.add", "settings.delete")),
    ("field_roster.swap", ("field_roster.add", "field_roster.edit", "field_roster.delete")),
    ("field_kit.manage", ("field_kit.add", "field_kit.edit", "field_kit.delete")),
    ("field_survey_app.capture", ("field_survey_app.add", "field_survey_app.delete")),
)

COLUMNS = (
    "effect, target_kind, target, target_name, gouvernorat_code, reason, starts_at, ends_at, created_by, "
    "created_by_name, created_at, revoked_at, revoked_by_name, revoke_reason, profile_id, profile_assignment_id, message"
)
COPY = sa.text(
    f"INSERT INTO access.feature_rule (feature_key, {COLUMNS}) "  # noqa: S608  (a constant list of columns)
    f"SELECT :new, {COLUMNS} FROM access.feature_rule WHERE feature_key = :old"
)
RENAME = sa.text("UPDATE access.feature_rule SET feature_key = :new WHERE feature_key = :old")
DROP = sa.text("DELETE FROM access.feature_rule WHERE feature_key = :key")


def upgrade() -> None:
    for old, news in SPLITS:
        for new in news:
            if new != old:
                op.execute(COPY.bindparams(new=new, old=old))
        if old not in news:
            op.execute(DROP.bindparams(key=old))


def downgrade() -> None:
    for old, news in SPLITS:
        rest = [n for n in news if n != old]
        if old not in news:
            op.execute(RENAME.bindparams(new=old, old=rest[0]))
            rest = rest[1:]
        for new in rest:
            op.execute(DROP.bindparams(key=new))
