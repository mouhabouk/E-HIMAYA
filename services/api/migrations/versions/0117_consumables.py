"""Consumables and their expiry on the vehicles, OS6 (Yamen 2026-11-16; docs/phase-os6/design-os6.md).

* ``inv.kit_item``: the national list of consumable items (oxygen bottle, saline, burn dressing, AFFF foam, powder
  extinguisher ...): unit, tracked expiry or test date, and the field of the mission record it answers to with how
  many record units one item holds (a 20 l jerrycan of foam = 20 l). [SIM] until the Office sends its list.
* ``inv.kit_standard``: what a vehicle type carries: the minimum, the full quantity, essential or not. [SIM].
* ``inv.kit_lot``: what a vehicle carries now, by lot: quantity, batch, expiry date. An expired lot no longer counts.
* ``inv.kit_event``: every movement of a vehicle's kit: consumption on a mission, restock by the store, an expired
  lot withdrawn, a stock correction, the shift leader's check, an expiry warning sent.
* ``inv.restock_request``: one open request per vehicle under its minimum, closed by the store's restock.
* ``ops.assignment.kit_used``: the kit items a mission used beyond the record's fields (gloves, compresses ...).
* ``ops.shift.kit_check``: the leader's confirmation of the kit at the start of a shift.
* ``ops.assignment.odo_start_km`` / ``odo_end_km``: the vehicle's odometer before and after the mission, so the
  distance travelled is known (Yamen 2026-11-16), for the general inventory by unit and analytical accounting.

Kept apart from ``inv.stock`` on purpose: the lots of a bag are not equipment, and counting them there would show
them twice in the register's equipment figures (integration first, nothing shown twice).

Row level security: the lots, events and requests follow the vehicle's gouvernorat; the items and the standard are
national reference data written by the central room.

Revision ID: 0117_consumables
Revises: 0116_fire_readiness
Create Date: 2026-11-16
"""

import json
from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0117_consumables"
down_revision: str | None = "0116_fire_readiness"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_ALL = "ehimaya.sees_all()"
_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

# key, Arabic, French, English, unit (ar, fr, en), tracked expiry, record field, record units per item  [SIM]
ITEMS: tuple[tuple[str, str, str, str, tuple[str, str, str], bool, str | None, float], ...] = (
    ("oxygen_bottle", "قارورة أكسجين 5 ل", "Bouteille d'oxygène 5 l", "Oxygen bottle 5 l",
     ("قارورة", "bouteille", "bottle"), True, "oxygen_l", 1000),
    ("saline", "محلول ملحي 0.9% 500 مل", "Sérum physiologique 500 ml", "Saline 0.9% 500 ml",
     ("كيس", "poche", "bag"), True, None, 1),
    ("burn_dressing", "ضمادة حروق 20×20", "Pansement brûlure 20×20", "Burn dressing 20×20",
     ("قطعة", "pièce", "piece"), True, None, 1),
    ("compress", "كمادات معقمة", "Compresses stériles", "Sterile compresses",
     ("علبة", "boîte", "box"), True, None, 1),
    ("gloves", "قفازات طبية", "Gants médicaux", "Medical gloves",
     ("علبة", "boîte", "box"), True, None, 1),
    ("survival_blanket", "غطاء نجاة", "Couverture de survie", "Survival blanket",
     ("قطعة", "pièce", "piece"), False, None, 1),
    ("cervical_collar", "طوق رقبة", "Collier cervical", "Cervical collar",
     ("طقم", "jeu", "set"), False, None, 1),
    ("glucose", "سكر فموي", "Glucose oral", "Oral glucose",
     ("أنبوب", "tube", "tube"), True, None, 1),
    ("aed_pads", "لصقات مزيل الرجفان", "Électrodes de défibrillateur", "AED pads",
     ("زوج", "paire", "pair"), True, None, 1),
    ("foam", "مستحلب رغوة AFFF", "Émulseur AFFF", "AFFF foam concentrate",
     ("جركن 20 ل", "bidon 20 l", "20 l jerrycan"), True, "foam_l", 20),
    ("powder_ext", "مطفأة بودرة 9 كغ", "Extincteur à poudre 9 kg", "Powder extinguisher 9 kg",
     ("مطفأة", "extincteur", "extinguisher"), True, "powder_kg", 9),
    ("co2_ext", "مطفأة CO2 5 كغ", "Extincteur CO2 5 kg", "CO2 extinguisher 5 kg",
     ("مطفأة", "extincteur", "extinguisher"), True, "co2_kg", 5),
    ("ba_cylinder", "قارورة هواء لجهاز التنفس", "Bouteille d'ARI", "Breathing apparatus cylinder",
     ("قارورة", "bouteille", "cylinder"), True, None, 1),
    ("first_aid_bag", "حقيبة إسعاف أولي", "Sac de premiers secours", "First aid bag",
     ("حقيبة", "sac", "bag"), True, None, 1),
    ("absorbent", "مادة ماصة", "Absorbant", "Absorbent",
     ("كيس 20 كغ", "sac 20 kg", "20 kg bag"), False, "absorbent_kg", 20),
    ("sandbags", "أكياس رمل فارغة", "Sacs de sable vides", "Empty sandbags",
     ("كيس", "sac", "bag"), False, "sandbags", 1),
)  # fmt: skip

# vehicle type -> item -> (minimum, full, essential)  [SIM]
STANDARD: dict[str, dict[str, tuple[int, int, bool]]] = {
    "ambulance": {"oxygen_bottle": (2, 3, True), "saline": (4, 6, False), "burn_dressing": (4, 6, True),
                  "compress": (3, 5, False), "gloves": (2, 3, False), "survival_blanket": (4, 6, False),
                  "cervical_collar": (1, 2, True), "glucose": (2, 4, False), "aed_pads": (1, 2, True)},
    "fire_engine": {"foam": (4, 6, True), "powder_ext": (2, 2, False), "co2_ext": (1, 1, False),
                    "ba_cylinder": (4, 4, True), "first_aid_bag": (1, 1, False), "absorbent": (2, 3, False)},
    "water_tanker": {"foam": (2, 4, False), "first_aid_bag": (1, 1, False)},
    "rescue_vehicle": {"first_aid_bag": (1, 1, False), "survival_blanket": (4, 6, False),
                       "cervical_collar": (1, 2, True), "ba_cylinder": (2, 2, True), "sandbags": (20, 40, False)},
    "hazmat_vehicle": {"absorbent": (4, 6, True), "ba_cylinder": (4, 4, True), "first_aid_bag": (1, 1, False)},
}  # fmt: skip


def _q(s: str) -> str:
    return "'" + s.replace("'", "''") + "'"


def _j(value: object) -> str:
    return _q(json.dumps(value, ensure_ascii=False)) + "::jsonb"


_ITEM_ROWS = ",\n".join(
    f"({_q(k)}, {_j({'ar': ar, 'fr': fr, 'en': en})}, {_j(dict(zip(('ar', 'fr', 'en'), unit, strict=True)))}, "
    f"{'true' if exp else 'false'}, {_q(rk) if rk else 'NULL'}, {per}, {i + 1})"
    for i, (k, ar, fr, en, unit, exp, rk, per) in enumerate(ITEMS)
)
_STANDARD_ROWS = ",\n".join(
    f"({_q(cat)}, {_q(item)}, {lo}, {full}, {'true' if ess else 'false'}, {pos + 1})"
    for cat, items in STANDARD.items()
    for pos, (item, (lo, full, ess)) in enumerate(items.items())
)

UPGRADE = f"""
CREATE TABLE inv.kit_item (
    key         text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{{1,39}}$'),
    name        jsonb NOT NULL,
    unit        jsonb NOT NULL,
    expires     boolean NOT NULL DEFAULT true,
    record_key  text CHECK (record_key IN ('water_m3', 'foam_l', 'powder_kg', 'co2_kg', 'extinguishers', 'oxygen_l',
                                           'fuel_l', 'sandbags', 'absorbent_kg')),
    per_unit    real NOT NULL DEFAULT 1 CHECK (per_unit > 0 AND per_unit <= 100000),
    position    integer NOT NULL DEFAULT 0,
    active      boolean NOT NULL DEFAULT true,
    simulated   boolean NOT NULL DEFAULT true,
    updated_at  timestamptz NOT NULL DEFAULT now(),
    updated_by  text
);
INSERT INTO inv.kit_item (key, name, unit, expires, record_key, per_unit, position) VALUES
{_ITEM_ROWS};

CREATE TABLE inv.kit_standard (
    category_key text NOT NULL REFERENCES inv.category(key) ON UPDATE CASCADE ON DELETE CASCADE,
    item_key     text NOT NULL REFERENCES inv.kit_item(key) ON UPDATE CASCADE,
    min_qty      integer NOT NULL CHECK (min_qty BETWEEN 0 AND 10000),
    full_qty     integer NOT NULL CHECK (full_qty BETWEEN 1 AND 10000),
    essential    boolean NOT NULL DEFAULT false,
    position     integer NOT NULL DEFAULT 0,
    simulated    boolean NOT NULL DEFAULT true,
    updated_at   timestamptz NOT NULL DEFAULT now(),
    updated_by   text,
    PRIMARY KEY (category_key, item_key),
    CONSTRAINT ck_kit_standard_full CHECK (full_qty >= min_qty)
);
INSERT INTO inv.kit_standard (category_key, item_key, min_qty, full_qty, essential, position)
SELECT s.c, s.i, s.lo, s.hi, s.ess, s.pos
FROM (VALUES {_STANDARD_ROWS}) AS s(c, i, lo, hi, ess, pos)
JOIN inv.category c ON c.key = s.c;

CREATE TABLE inv.kit_lot (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id       uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    item_key         text NOT NULL REFERENCES inv.kit_item(key) ON UPDATE CASCADE,
    qty              integer NOT NULL CHECK (qty BETWEEN 0 AND 100000),
    batch            text CHECK (char_length(batch) BETWEEN 1 AND 40),
    expires_on       date,
    created_at       timestamptz NOT NULL DEFAULT now(),
    created_by       text,
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_kit_lot_vehicle ON inv.kit_lot (vehicle_id, item_key, expires_on);
CREATE INDEX ix_kit_lot_expiry ON inv.kit_lot (gouvernorat_code, expires_on) WHERE qty > 0;

CREATE TABLE inv.kit_event (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id       uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    kind             text NOT NULL CHECK (kind IN ('consumed', 'restocked', 'withdrawn', 'corrected', 'checked',
                                                   'warned')),
    item_key         text REFERENCES inv.kit_item(key) ON UPDATE CASCADE,
    -- Signed: what left (negative) or came into (positive) the vehicle.
    qty              integer NOT NULL DEFAULT 0,
    -- Taken from the record but no lot left to cover it (the store sees the gap, never a negative stock); a later
    -- correction of the record cancels it with a negative gap.
    gap              integer NOT NULL DEFAULT 0,
    batch            text,
    expires_on       date,
    assignment_id    uuid REFERENCES ops.assignment(id) ON DELETE SET NULL,
    incident_category text,
    shift_id         uuid REFERENCES ops.shift(id) ON DELETE SET NULL,
    reason           text CHECK (char_length(reason) <= 500),
    details          jsonb NOT NULL DEFAULT '{{}}',
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_kit_event_vehicle ON inv.kit_event (vehicle_id, created_at DESC);
CREATE INDEX ix_kit_event_assignment ON inv.kit_event (assignment_id) WHERE assignment_id IS NOT NULL;
CREATE INDEX ix_kit_event_month ON inv.kit_event (gouvernorat_code, kind, created_at);

CREATE TABLE inv.restock_request (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    vehicle_id       uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    status           text NOT NULL DEFAULT 'open' CHECK (status IN ('open', 'closed')),
    -- item -> what brings it back to its full quantity, recomputed after every movement.
    items            jsonb NOT NULL DEFAULT '{{}}',
    sources          jsonb NOT NULL DEFAULT '[]',
    essential        boolean NOT NULL DEFAULT false,
    opened_at        timestamptz NOT NULL DEFAULT now(),
    closed_at        timestamptz,
    closed_by_name   text,
    CONSTRAINT ck_restock_closed CHECK ((status = 'closed') = (closed_at IS NOT NULL))
);
CREATE UNIQUE INDEX uq_restock_open ON inv.restock_request (vehicle_id) WHERE status = 'open';
CREATE INDEX ix_restock_gouvernorat ON inv.restock_request (gouvernorat_code, status);

ALTER TABLE ops.assignment
    ADD COLUMN kit_used jsonb NOT NULL DEFAULT '{{}}',
    ADD COLUMN odo_start_km integer CHECK (odo_start_km BETWEEN 0 AND 5000000),
    ADD COLUMN odo_end_km integer CHECK (odo_end_km BETWEEN 0 AND 5000000),
    ADD CONSTRAINT ck_assignment_odo CHECK (odo_end_km IS NULL OR odo_start_km IS NULL OR odo_end_km >= odo_start_km);
ALTER TABLE ops.shift
    ADD COLUMN kit_check text CHECK (kit_check IN ('as_shown', 'different')),
    ADD COLUMN kit_note text CHECK (char_length(kit_note) <= 500),
    ADD COLUMN kit_checked_at timestamptz;

ALTER TABLE inv.kit_item ENABLE ROW LEVEL SECURITY;
CREATE POLICY kit_item_select ON inv.kit_item FOR SELECT USING (true);
CREATE POLICY kit_item_write ON inv.kit_item FOR ALL USING ({_ALL}) WITH CHECK ({_ALL});
ALTER TABLE inv.kit_standard ENABLE ROW LEVEL SECURITY;
CREATE POLICY kit_standard_select ON inv.kit_standard FOR SELECT USING (true);
CREATE POLICY kit_standard_write ON inv.kit_standard FOR ALL USING ({_ALL}) WITH CHECK ({_ALL});
ALTER TABLE inv.kit_lot ENABLE ROW LEVEL SECURITY;
CREATE POLICY kit_lot_all ON inv.kit_lot USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE inv.kit_event ENABLE ROW LEVEL SECURITY;
CREATE POLICY kit_event_all ON inv.kit_event USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE inv.restock_request ENABLE ROW LEVEL SECURITY;
CREATE POLICY restock_request_all ON inv.restock_request USING ({_OWN}) WITH CHECK ({_OWN});

SELECT audit.journal_attach('inv.kit_item', false);
SELECT audit.journal_attach('inv.kit_standard', false);
SELECT audit.journal_attach('inv.restock_request', false);
SELECT audit.journal_attach('inv.kit_lot', false);
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
ALTER TABLE ops.shift DROP COLUMN kit_check, DROP COLUMN kit_note, DROP COLUMN kit_checked_at;
ALTER TABLE ops.assignment DROP CONSTRAINT ck_assignment_odo, DROP COLUMN kit_used, DROP COLUMN odo_start_km,
    DROP COLUMN odo_end_km;
DROP TABLE inv.restock_request;
DROP TABLE inv.kit_event;
DROP TABLE inv.kit_lot;
DROP TABLE inv.kit_standard;
DROP TABLE inv.kit_item;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
