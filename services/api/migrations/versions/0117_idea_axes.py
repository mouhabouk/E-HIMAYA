"""Every axis in the administrator's hands (Yamen 2026-11-15/16; docs/phase-ax/design-ax.md).

The CAP 1.2 export (OS1) is shown or stopped on the permissions page as the axis ``idea.cap``, like every axis, instead
of its own switch in the settings: the switch ``enabled`` leaves the setting ``alerts.cap`` and, unless it was on, the
axis starts stopped for everyone (a rule the administrator revokes to show it). Its parameters stay in the settings.

Revision ID: 0117_idea_axes
Revises: 0116_fire_readiness
Create Date: 2026-11-16
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0117_idea_axes"
down_revision: str | None = "0116_fire_readiness"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
INSERT INTO access.feature_rule (feature_key, effect, target_kind, target, target_name, reason, created_by, created_by_name)
SELECT 'idea.cap', 'hide', 'everyone', '*', 'الجميع',
       'تصدير CAP كان موقوفا في الإعدادات؛ نُقل مفتاحه إلى الصلاحيات (2026-11-16)', 'migration:0117', 'ء-حماية'
 WHERE NOT EXISTS (
     SELECT 1 FROM platform.setting WHERE key = 'alerts.cap' AND (value ->> 'enabled')::boolean IS TRUE);

UPDATE platform.setting SET value = value - 'enabled' WHERE key = 'alerts.cap';
"""

DOWNGRADE = """
UPDATE platform.setting s
   SET value = s.value || jsonb_build_object('enabled', NOT EXISTS (
       SELECT 1 FROM access.feature_rule r
        WHERE r.feature_key = 'idea.cap' AND r.target_kind = 'everyone' AND r.revoked_at IS NULL))
 WHERE s.key = 'alerts.cap';
DELETE FROM access.feature_rule WHERE feature_key LIKE 'idea.%';
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
