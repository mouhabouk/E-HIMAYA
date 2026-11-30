"""The fuel month: what was written, what the GPS read, what is kept for the accounts (Yamen 2026-11-30, the ideas of
the Sfax «Gazoil» application joined to the platform; additions/42-gasoil).

* ``tracking.fuel_month``: one month of a gouvernorat's fuel budget: what was left from the month before, the amount
  allocated, the extra, the balance of the Agilis card typed at the end of the month and the reason of a gap; open,
  then closed. Closing freezes the month and its lines (the closed-record rule).
* ``tracking.fuel_line``: one vehicle in that month. While the month is open it holds only what people type there:
  the tank at the start of the first month and at the end of each month, a vehicle out of service, and the decision
  on a disagreement between the odometer written and the GPS (the km kept, its reason, who decided). Closing writes
  the figures kept: the km written and read, the coverage of the tracker, the km and hours kept, the refuels, the
  litres kept and their cost. The accounts read these figures only.
* ``tracking.settings.gap_pct`` / ``coverage_pct``: above this gap between the km written and the GPS, the line waits
  for a decision; under this coverage of the month by the tracker, the GPS does not count.
* ``tracking.kind_rule.fuel_lh``: the norm in litres per hour of a vehicle type's engine or pump, beside L/100 km.
* ``ops.assignment.hours_start`` / ``hours_end``: the engine or pump hour meter before and after the mission.
* ``ops.vehicle_event.parts``: the spare parts of a stay in the workshop, by name, reference, quantity and unit price
  (Yamen 2026-11-30); when every part has its price, their sum is the cost of the parts.
* ``inv.kit_item.unit_price`` and ``inv.record_price``: the price of one unit of each consumable, set by the
  maintenance department (a record field that no kit item answers to has its own price, water for instance).

Revision ID: 0142_fuel_months
Revises: 0141_field_drawing
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0142_fuel_months"
down_revision: str | None = "0141_field_drawing"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_RECORD_KEYS = (
    "'water_m3', 'foam_l', 'powder_kg', 'co2_kg', 'extinguishers', 'oxygen_l', 'sandbags', 'absorbent_kg'"
)

UPGRADE = f"""
ALTER TABLE tracking.settings
    ADD COLUMN gap_pct smallint NOT NULL DEFAULT 20 CHECK (gap_pct BETWEEN 1 AND 100),
    ADD COLUMN coverage_pct smallint NOT NULL DEFAULT 90 CHECK (coverage_pct BETWEEN 10 AND 100);

ALTER TABLE tracking.kind_rule
    ADD COLUMN fuel_lh numeric(5, 1) CHECK (fuel_lh > 0 AND fuel_lh < 200);
-- [SIM] the maintenance department sets the real norms.
UPDATE tracking.kind_rule SET fuel_lh = 12 WHERE kind IN ('fire_engine', 'water_tanker');

ALTER TABLE ops.assignment
    ADD COLUMN hours_start numeric(8, 1) CHECK (hours_start BETWEEN 0 AND 1000000),
    ADD COLUMN hours_end numeric(8, 1) CHECK (hours_end BETWEEN 0 AND 1000000),
    ADD CONSTRAINT ck_assignment_hours CHECK (hours_end IS NULL OR hours_start IS NULL OR hours_end >= hours_start);

ALTER TABLE ops.vehicle_event
    ADD COLUMN parts jsonb CHECK (parts IS NULL OR (jsonb_typeof(parts) = 'array' AND jsonb_array_length(parts) <= 60));

ALTER TABLE inv.kit_item ADD COLUMN unit_price numeric(10, 3) CHECK (unit_price >= 0);
CREATE TABLE inv.record_price (
    key         text PRIMARY KEY CHECK (key IN ({_RECORD_KEYS})),
    unit_price  numeric(10, 3) NOT NULL CHECK (unit_price >= 0),
    updated_by  text,
    updated_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE tracking.fuel_month (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    month            date NOT NULL CHECK (extract(day FROM month) = 1),
    carry_in         numeric(12, 3) CHECK (carry_in >= -1000000 AND carry_in <= 100000000),
    allocation       numeric(12, 3) NOT NULL DEFAULT 0 CHECK (allocation BETWEEN 0 AND 100000000),
    extra            numeric(12, 3) NOT NULL DEFAULT 0 CHECK (extra BETWEEN 0 AND 100000000),
    agilis_balance   numeric(12, 3) CHECK (agilis_balance BETWEEN -1000000 AND 100000000),
    gap_reason       text CHECK (char_length(btrim(gap_reason)) BETWEEN 3 AND 500),
    price            numeric(8, 3),
    consumed         numeric(12, 3),
    litres           numeric(10, 1),
    state            text NOT NULL DEFAULT 'open' CHECK (state IN ('open', 'closed')),
    closed_at        timestamptz,
    closed_by        text,
    closed_by_name   text,
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (gouvernorat_code, month),
    CHECK (state <> 'closed' OR (closed_at IS NOT NULL AND consumed IS NOT NULL AND price IS NOT NULL))
);

CREATE TABLE tracking.fuel_line (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    month_id         uuid NOT NULL REFERENCES tracking.fuel_month(id) ON DELETE CASCADE,
    resource_id      uuid NOT NULL REFERENCES ops.resource(id),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    -- Typed while the month is open.
    tank_start_l     numeric(7, 1) CHECK (tank_start_l BETWEEN 0 AND 2000),
    tank_end_l       numeric(7, 1) CHECK (tank_end_l BETWEEN 0 AND 2000),
    out_reason       text CHECK (char_length(btrim(out_reason)) BETWEEN 3 AND 300),
    decided_km       integer CHECK (decided_km BETWEEN 0 AND 100000),
    decided_reason   text CHECK (char_length(btrim(decided_reason)) BETWEEN 3 AND 500),
    decided_by       text,
    decided_by_name  text,
    decided_at       timestamptz,
    -- Written when the month closes: the figures kept.
    km_declared      integer,
    km_gps           integer,
    coverage         smallint,
    km_kept          integer,
    hours_kept       numeric(8, 1),
    refuel_l         numeric(8, 1),
    litres_kept      numeric(8, 1),
    cost             numeric(12, 3),
    status           text CHECK (status IN ('match', 'decided', 'no_gps', 'idle', 'out')),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (month_id, resource_id),
    CHECK (decided_km IS NULL OR decided_reason IS NOT NULL)
);
CREATE INDEX ix_tracking_fuel_line_resource ON tracking.fuel_line (resource_id);

ALTER TABLE inv.record_price ENABLE ROW LEVEL SECURITY;
CREATE POLICY record_price_select ON inv.record_price FOR SELECT USING (true);
CREATE POLICY record_price_write ON inv.record_price FOR ALL USING (ehimaya.sees_all()) WITH CHECK (ehimaya.sees_all());

ALTER TABLE tracking.fuel_month ENABLE ROW LEVEL SECURITY;
CREATE POLICY fuel_month_all ON tracking.fuel_month USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.fuel_line ENABLE ROW LEVEL SECURITY;
CREATE POLICY fuel_line_all ON tracking.fuel_line USING ({_OWN}) WITH CHECK ({_OWN});
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DROP TABLE tracking.fuel_line, tracking.fuel_month, inv.record_price;
ALTER TABLE inv.kit_item DROP COLUMN unit_price;
ALTER TABLE ops.vehicle_event DROP COLUMN parts;
ALTER TABLE ops.assignment DROP CONSTRAINT ck_assignment_hours, DROP COLUMN hours_end, DROP COLUMN hours_start;
ALTER TABLE tracking.kind_rule DROP COLUMN fuel_lh;
ALTER TABLE tracking.settings DROP COLUMN coverage_pct, DROP COLUMN gap_pct;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
