"""Air means: the water bomber and the helicopter, and the body that owns a vehicle (reports 15-21, report 15, ح1;
approved by Yamen 2026-12-05).

* ``ops.resource.kind`` and ``tracking.kind_rule.kind`` accept ``water_bomber`` and ``helicopter``; the inventory
  catalogue gains both in the ``air`` family, so the maintenance service registers them in the fleet.
* ``ops.resource.owner_body_id``: a vehicle lent by a partner body (the air force, a private company, a foreign state)
  names it, from the one register of bodies; empty for the Office's own.

Revision ID: 0166_air_means
Revises: 0165_forecast_skill
Create Date: 2026-12-05
"""

import json
from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0166_air_means"
down_revision: str | None = "0165_forecast_skill"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

OLD = (
    "'fire_engine', 'water_tanker', 'ambulance', 'rescue_vehicle', 'heavy_equipment', 'drone', 'large_extinguisher', "
    "'boat', 'command_vehicle', 'other'"
)
NEW = OLD + ", 'water_bomber', 'helicopter'"
_BOMBER = json.dumps({"ar": "طائرة إطفاء", "fr": "Bombardier d'eau", "en": "Water bomber"}, ensure_ascii=False)
_HELI = json.dumps({"ar": "مروحية", "fr": "Hélicoptère", "en": "Helicopter"}, ensure_ascii=False)
_BOMBER, _HELI = _BOMBER.replace("'", "''"), _HELI.replace("'", "''")

UPGRADE = f"""
ALTER TABLE ops.resource DROP CONSTRAINT resource_kind_check;
ALTER TABLE ops.resource ADD CONSTRAINT resource_kind_check CHECK (kind IN ({NEW}));
ALTER TABLE ops.resource ADD COLUMN owner_body_id uuid REFERENCES liaison.body (id) ON DELETE SET NULL;
ALTER TABLE tracking.kind_rule DROP CONSTRAINT kind_rule_kind_check;
ALTER TABLE tracking.kind_rule ADD CONSTRAINT kind_rule_kind_check CHECK (kind IN ({NEW}));
INSERT INTO inv.category (key, kind, family, name, specs, levels, position) VALUES
    ('water_bomber', 'vehicle', 'air', '{_BOMBER}'::jsonb, '[]'::jsonb, 0,
     (SELECT coalesce(max(position), 0) + 1 FROM inv.category)),
    ('helicopter', 'vehicle', 'air', '{_HELI}'::jsonb, '[]'::jsonb, 0,
     (SELECT coalesce(max(position), 0) + 2 FROM inv.category))
ON CONFLICT (key) DO NOTHING;
"""  # noqa: S608

DOWNGRADE = f"""
DELETE FROM inv.category WHERE key IN ('water_bomber', 'helicopter')
    AND NOT EXISTS (SELECT 1 FROM ops.resource r WHERE r.category_key = inv.category.key);
ALTER TABLE tracking.kind_rule DROP CONSTRAINT kind_rule_kind_check;
ALTER TABLE tracking.kind_rule ADD CONSTRAINT kind_rule_kind_check CHECK (kind IN ({OLD}));
ALTER TABLE ops.resource DROP COLUMN owner_body_id;
ALTER TABLE ops.resource DROP CONSTRAINT resource_kind_check;
ALTER TABLE ops.resource ADD CONSTRAINT resource_kind_check CHECK (kind IN ({OLD}));
"""  # noqa: S608


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
