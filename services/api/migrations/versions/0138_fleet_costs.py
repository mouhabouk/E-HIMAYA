"""OS11 package B: the odometer board and its correction, oil changes, fuel vouchers and the costs of the vehicles
(Yamen 2026-11-19; additions/31-traccar, screens 9, 12-14, 19-22).

* ``tracking.settings``: one row, the oil reminders (default plan, first reminder, step, the litres a car or a truck
  takes), the price of a litre of fuel and the delays (a voucher late, a manual reading too old, an overrun the central
  directorate hears of).
* ``tracking.kind_rule``: per vehicle type, its oil plan, its fuel norm (L/100 km) and the size of its tank.
* ``tracking.odo_day``: the odometer of every vehicle once a day (the one its card holds: the tracker's, corrected,
  or the reading the unit typed), so a distance between two dates survives the 90 days Traccar keeps; a measurement,
  left out of the change journal like ``tracking.fix``.
* ``tracking.odo_fix``: the corrections of a tracker's odometer by the system administrator: the right reading, its
  date and the gap kept and added to every later reading. Append-only: a correction is undone by another.
* ``tracking.oil_change``: the oil changes the room records; the first of a vehicle starts the count.
* ``tracking.voucher``: the fuel vouchers (number, litres authorised, vehicle), used once at the refuel that closes them,
  or cancelled.

Revision ID: 0138_fleet_costs
Revises: 0137_merge_heads
Create Date: 2026-11-19
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0138_fleet_costs"
down_revision: str | None = "0137_merge_heads"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"
_KINDS = (
    "'fire_engine', 'water_tanker', 'ambulance', 'rescue_vehicle', 'heavy_equipment', 'drone', 'large_extinguisher', "
    "'boat', 'command_vehicle', 'other'"
)

UPGRADE = f"""
CREATE TABLE tracking.settings (
    id                 smallint PRIMARY KEY DEFAULT 1 CHECK (id = 1),
    oil_default_km     integer NOT NULL DEFAULT 10000 CHECK (oil_default_km BETWEEN 1000 AND 100000),
    oil_first_km       integer NOT NULL DEFAULT 500 CHECK (oil_first_km BETWEEN 50 AND 5000),
    oil_step_km        integer NOT NULL DEFAULT 100 CHECK (oil_step_km BETWEEN 10 AND 1000),
    oil_car_l          numeric(5, 1) NOT NULL DEFAULT 7 CHECK (oil_car_l > 0 AND oil_car_l <= 100),
    oil_truck_l        numeric(5, 1) NOT NULL DEFAULT 22 CHECK (oil_truck_l > 0 AND oil_truck_l <= 100),
    fuel_price         numeric(8, 3) NOT NULL DEFAULT 2.205 CHECK (fuel_price > 0 AND fuel_price < 100),
    voucher_late_days  smallint NOT NULL DEFAULT 7 CHECK (voucher_late_days BETWEEN 1 AND 90),
    reading_days       smallint NOT NULL DEFAULT 30 CHECK (reading_days BETWEEN 1 AND 365),
    central_over_days  smallint NOT NULL DEFAULT 7 CHECK (central_over_days BETWEEN 1 AND 90),
    odo_kept_on        date,
    updated_by_name    text,
    updated_at         timestamptz NOT NULL DEFAULT now()
);
INSERT INTO tracking.settings (id) VALUES (1);

CREATE TABLE tracking.kind_rule (
    kind        text PRIMARY KEY CHECK (kind IN ({_KINDS})),
    oil_km      integer CHECK (oil_km BETWEEN 1000 AND 100000),
    fuel_l100   numeric(5, 1) CHECK (fuel_l100 > 0 AND fuel_l100 < 200),
    tank_l      integer CHECK (tank_l BETWEEN 10 AND 2000),
    updated_at  timestamptz NOT NULL DEFAULT now()
);
-- [SIM] the Office gives the real norms; the maintenance department sets them in the settings.
INSERT INTO tracking.kind_rule (kind, oil_km, fuel_l100, tank_l) VALUES
    ('fire_engine', 10000, 38, 150), ('water_tanker', 10000, 42, 150), ('ambulance', 8000, 14, 80),
    ('rescue_vehicle', 10000, 30, 150), ('command_vehicle', 10000, 10, 70);

CREATE TABLE tracking.odo_day (
    resource_id      uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    day              date NOT NULL,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    km               integer NOT NULL CHECK (km >= 0),
    source           text NOT NULL CHECK (source IN ('tracker', 'card')),
    corrected        boolean NOT NULL DEFAULT false,
    PRIMARY KEY (resource_id, day)
);
CREATE INDEX ix_tracking_odo_day_day ON tracking.odo_day (day);

CREATE TABLE tracking.odo_fix (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resource_id      uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    read_at          timestamptz NOT NULL,
    tracker_km       numeric(10, 1) NOT NULL CHECK (tracker_km >= 0),
    correct_km       integer NOT NULL CHECK (correct_km >= 0),
    offset_km        integer NOT NULL,
    reason           text NOT NULL CHECK (char_length(btrim(reason)) BETWEEN 3 AND 300),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_tracking_odo_fix_resource ON tracking.odo_fix (resource_id, read_at DESC);
-- Append-only: a correction is undone by another one, never edited or removed (the audit of the odometer).
CREATE FUNCTION tracking.odo_fix_frozen() RETURNS trigger LANGUAGE plpgsql AS $$
BEGIN
    RAISE EXCEPTION 'record_closed' USING ERRCODE = 'EH409';
END $$;
CREATE TRIGGER odo_fix_frozen BEFORE UPDATE OR DELETE ON tracking.odo_fix
    FOR EACH ROW WHEN (current_setting('ehimaya.scope', true) IS DISTINCT FROM 'system')
    EXECUTE FUNCTION tracking.odo_fix_frozen();

CREATE TABLE tracking.oil_change (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    resource_id      uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    done_on          date NOT NULL,
    odometer_km      integer NOT NULL CHECK (odometer_km >= 0),
    plan_km          integer NOT NULL CHECK (plan_km BETWEEN 1000 AND 100000),
    grade            text CHECK (char_length(grade) <= 40),
    litres           numeric(6, 1) CHECK (litres > 0 AND litres <= 200),
    cost             numeric(12, 3) CHECK (cost >= 0),
    note             text CHECK (char_length(note) <= 300),
    created_by       text NOT NULL,
    created_by_name  text,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX ix_tracking_oil_change_resource ON tracking.oil_change (resource_id, done_on DESC, created_at DESC);

CREATE TABLE tracking.voucher (
    id               uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code smallint NOT NULL REFERENCES geo.gouvernorat(code),
    year             smallint NOT NULL,
    seq              integer NOT NULL CHECK (seq > 0),
    number           text NOT NULL CHECK (char_length(number) <= 20),
    resource_id      uuid NOT NULL REFERENCES ops.resource(id),
    litres           integer NOT NULL CHECK (litres BETWEEN 1 AND 2000),
    issued_on        date NOT NULL,
    issued_by        text NOT NULL,
    issued_by_name   text,
    state            text NOT NULL DEFAULT 'issued' CHECK (state IN ('issued', 'used', 'cancelled')),
    used_on          date,
    litres_given     numeric(7, 1) CHECK (litres_given > 0),
    odometer_km      integer CHECK (odometer_km >= 0),
    price            numeric(8, 3),
    cost             numeric(12, 3),
    station          text CHECK (char_length(station) <= 120),
    used_by_name     text,
    cancel_reason    text CHECK (char_length(cancel_reason) <= 300),
    closed_at        timestamptz,
    created_at       timestamptz NOT NULL DEFAULT now(),
    updated_at       timestamptz NOT NULL DEFAULT now(),
    UNIQUE (gouvernorat_code, year, seq),
    CHECK (litres_given IS NULL OR litres_given <= litres),
    CHECK (state <> 'used' OR (used_on IS NOT NULL AND litres_given IS NOT NULL)),
    CHECK (state <> 'cancelled' OR cancel_reason IS NOT NULL)
);
CREATE INDEX ix_tracking_voucher_resource ON tracking.voucher (resource_id, issued_on DESC);
CREATE INDEX ix_tracking_voucher_state ON tracking.voucher (gouvernorat_code, state, issued_on DESC);

ALTER TABLE tracking.odo_day ENABLE ROW LEVEL SECURITY;
CREATE POLICY odo_day_all ON tracking.odo_day USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.odo_fix ENABLE ROW LEVEL SECURITY;
CREATE POLICY odo_fix_all ON tracking.odo_fix USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.oil_change ENABLE ROW LEVEL SECURITY;
CREATE POLICY oil_change_all ON tracking.oil_change USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.voucher ENABLE ROW LEVEL SECURITY;
CREATE POLICY voucher_all ON tracking.voucher USING ({_OWN}) WITH CHECK ({_OWN});

-- The odometer correction is the system administrator's (Yamen 2026-11-19): the maintenance department, whose role the
-- button lends, holds it only when the administrator grants it to an account (an account's grant wins over this rule).
INSERT INTO access.feature_rule (feature_key, effect, target_kind, target, target_name, reason, created_by,
                                 created_by_name)
VALUES ('tracking.odo_fix', 'hide', 'role', 'maintenance_officer', 'إدارة الصيانة',
        'تصحيح العدّاد بيد مدير النظام أو من يمنحه الزر', 'system', 'e-Himaya');
"""  # noqa: S608 (constant SQL fragments, nothing is interpolated from input)

DOWNGRADE = """
DELETE FROM access.feature_rule WHERE feature_key = 'tracking.odo_fix' AND created_by = 'system';
DROP TABLE tracking.voucher, tracking.oil_change, tracking.odo_fix, tracking.odo_day, tracking.kind_rule,
    tracking.settings;
DROP FUNCTION tracking.odo_fix_frozen();
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
