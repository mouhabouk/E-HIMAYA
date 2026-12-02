"""The kinds of fuel (Yamen 2026-11-30: «المهم أنه يمكن إدراج نوع المحروقات غازوال وغازوال 50 وبنزين وغيرها»).

* ``tracking.fuel_type``: gasoil, gasoil 50, unleaded petrol and any other the maintenance department adds, each with
  the price of its litre. It replaces the single ``tracking.settings.fuel_price`` (the gasoil row takes its value), so a
  price is written in one place only.
* ``tracking.kind_rule.fuel_type``: the fuel of a type of vehicle; ``ops.resource.fuel_type``: a vehicle that differs
  from its type. Neither set: gasoil.
* ``tracking.voucher.fuel_type``: the fuel a voucher gives, the vehicle's when it was issued; its refuel is costed at
  that fuel's price.
* ``tracking.fuel_line.fuel_type`` and ``price``: frozen with the month when it closes.

Revision ID: 0144_fuel_types
Revises: 0143_fuel_months
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0144_fuel_types"
down_revision: str | None = "0143_fuel_months"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE TABLE tracking.fuel_type (
    key              text PRIMARY KEY CHECK (key ~ '^[a-z][a-z0-9_]{1,29}$'),
    name             jsonb NOT NULL CHECK (jsonb_typeof(name) = 'object' AND name ? 'ar'),
    price            numeric(8, 3) NOT NULL CHECK (price > 0 AND price < 100),
    sort             smallint NOT NULL DEFAULT 100,
    active           boolean NOT NULL DEFAULT true,
    builtin          boolean NOT NULL DEFAULT false,
    updated_by_name  text,
    updated_at       timestamptz NOT NULL DEFAULT now()
);
-- Gasoil keeps the price in force; [SIM] the other prices until the maintenance department sets them.
INSERT INTO tracking.fuel_type (key, name, price, sort, builtin)
SELECT 'gasoil', '{"ar": "غازوال", "fr": "Gasoil", "en": "Diesel"}'::jsonb,
       coalesce((SELECT fuel_price FROM tracking.settings WHERE id = 1), 2.205), 10, true;
INSERT INTO tracking.fuel_type (key, name, price, sort) VALUES
    ('gasoil_50', '{"ar": "غازوال 50", "fr": "Gasoil 50", "en": "Diesel 50 ppm"}', 2.565, 20),
    ('unleaded', '{"ar": "بنزين خالٍ من الرصاص", "fr": "Essence sans plomb", "en": "Unleaded petrol"}', 2.525, 30);
ALTER TABLE tracking.settings DROP COLUMN fuel_price;

ALTER TABLE tracking.kind_rule
    ADD COLUMN fuel_type text REFERENCES tracking.fuel_type(key) ON UPDATE CASCADE;
ALTER TABLE ops.resource
    ADD COLUMN fuel_type text REFERENCES tracking.fuel_type(key) ON UPDATE CASCADE;
ALTER TABLE tracking.voucher
    ADD COLUMN fuel_type text REFERENCES tracking.fuel_type(key) ON UPDATE CASCADE;
UPDATE tracking.voucher SET fuel_type = 'gasoil';
ALTER TABLE tracking.fuel_line
    ADD COLUMN fuel_type text REFERENCES tracking.fuel_type(key) ON UPDATE CASCADE,
    ADD COLUMN price numeric(8, 3) CHECK (price > 0 AND price < 100);
UPDATE tracking.fuel_line l SET fuel_type = 'gasoil', price = m.price
FROM tracking.fuel_month m WHERE m.id = l.month_id AND m.state = 'closed';

ALTER TABLE tracking.fuel_type ENABLE ROW LEVEL SECURITY;
CREATE POLICY fuel_type_select ON tracking.fuel_type FOR SELECT USING (true);
CREATE POLICY fuel_type_write ON tracking.fuel_type FOR ALL USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());
"""

DOWNGRADE = """
ALTER TABLE tracking.settings ADD COLUMN fuel_price numeric(8, 3) NOT NULL DEFAULT 2.205;
UPDATE tracking.settings SET fuel_price = (SELECT price FROM tracking.fuel_type WHERE key = 'gasoil');
ALTER TABLE tracking.fuel_line DROP COLUMN fuel_type, DROP COLUMN price;
ALTER TABLE tracking.voucher DROP COLUMN fuel_type;
ALTER TABLE ops.resource DROP COLUMN fuel_type;
ALTER TABLE tracking.kind_rule DROP COLUMN fuel_type;
DROP TABLE tracking.fuel_type;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
