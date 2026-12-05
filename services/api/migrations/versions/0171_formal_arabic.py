"""The dialect report in standard Arabic starts stopped (reports 15-21, report 21, ص1; approved by Yamen 2026-12-05).

The analysis pipeline renders a report or a recording in Tunisian dialect in Modern Standard Arabic beside the original
(catalogue tab ``ai_settings.formal_ar``). It is optional: a rule «hidden for everyone» stops it until the system
administrator shows it from the permissions page. The translation of the other languages
(``ai_settings.more_languages``) starts on.

Revision ID: 0171_formal_arabic
Revises: 0170_forest_sensors
Create Date: 2026-12-05
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0171_formal_arabic"
down_revision: str | None = "0170_forest_sensors"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
INSERT INTO access.feature_rule (feature_key, effect, target_kind, target, target_name, reason, created_by, created_by_name)
SELECT 'ai_settings.formal_ar', 'hide', 'everyone', '*', 'الجميع',
       'صياغة اللهجة بالفصحى اختيارية: موقوفة حتى يكشفها مدير النظام (التقرير 21، ص1)', 'migration:0171', 'ء-حماية'
 WHERE NOT EXISTS (
     SELECT 1 FROM access.feature_rule WHERE feature_key = 'ai_settings.formal_ar' AND target_kind = 'everyone');
"""

DOWNGRADE = """
DELETE FROM access.feature_rule WHERE feature_key = 'ai_settings.formal_ar' AND created_by = 'migration:0171';
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
