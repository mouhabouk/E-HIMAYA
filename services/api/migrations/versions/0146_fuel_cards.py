"""The Agilis cards (Yamen 2026-11-30): «في أول السنة يتم تزويد بطاقة رئيسية لكل وحدة جهوية ... لكل وسيلة بطاقة يتم
تغذيتها عند الحاجة بغض النظر عن نوعها ولكن حسب الاستهلاكات»; «المطلوب متابعة الرصيد المتبقي بكل بطاقة لكل وسيلة ...
ثم الرصيد الجملي للاستهلاكات والرصيد المتبقي للبطاقة الأساسية ثم متابعة ذلك شهريا ثم سنويا».

* ``tracking.card_load``: what is loaded on the main card of a directorate (the year's amount at its start, any extra);
* ``tracking.card_topup``: a vehicle's card fed from the main card (``topup``), money sent back to it (``return``), or
  what a vehicle's card held when the platform started following it (``opening``, not drawn from the main card);
* ``tracking.card_number``: the number printed on the main card (no vehicle) and on each vehicle's card, to find a
  card by its number (never its PIN or any secret); a replaced card takes its new number, the audit keeps the old one.

A vehicle card's balance is its top-ups minus its returns minus the vouchers used for it (each refuel is paid with the
vehicle's card); the main card's balance is its loads minus the top-ups plus the returns. A movement is never deleted:
it is cancelled with its reason, and a cancelled one is closed for every surface.

Revision ID: 0146_fuel_cards
Revises: 0145_fuel_report
Create Date: 2026-11-30
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0146_fuel_cards"
down_revision: str | None = "0145_fuel_report"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

_OWN = "ehimaya.sees_all() OR (ehimaya.regional() AND gouvernorat_code = ehimaya.gouvernorat())"

UPGRADE = f"""
CREATE TABLE tracking.card_load (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code  smallint NOT NULL REFERENCES geo.gouvernorat(code),
    on_date           date NOT NULL,
    amount            numeric(12, 3) NOT NULL CHECK (amount > 0 AND amount < 100000000),
    note              text CHECK (char_length(note) <= 300),
    state             text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'cancelled')),
    cancel_reason     text CHECK (char_length(cancel_reason) <= 300),
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX card_load_gov_date ON tracking.card_load (gouvernorat_code, on_date);

CREATE TABLE tracking.card_topup (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code  smallint NOT NULL REFERENCES geo.gouvernorat(code),
    resource_id       uuid NOT NULL REFERENCES ops.resource(id) ON DELETE CASCADE,
    kind              text NOT NULL DEFAULT 'topup' CHECK (kind IN ('topup', 'return', 'opening')),
    on_date           date NOT NULL,
    amount            numeric(12, 3) NOT NULL CHECK (amount > 0 AND amount < 10000000),
    note              text CHECK (char_length(note) <= 300),
    state             text NOT NULL DEFAULT 'active' CHECK (state IN ('active', 'cancelled')),
    cancel_reason     text CHECK (char_length(cancel_reason) <= 300),
    created_by        text NOT NULL,
    created_by_name   text,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE INDEX card_topup_gov_date ON tracking.card_topup (gouvernorat_code, on_date);
CREATE INDEX card_topup_resource ON tracking.card_topup (resource_id, on_date);

CREATE TABLE tracking.card_number (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    gouvernorat_code  smallint NOT NULL REFERENCES geo.gouvernorat(code),
    resource_id       uuid REFERENCES ops.resource(id) ON DELETE CASCADE,
    card_no           text NOT NULL CHECK (card_no ~ '^[0-9A-Za-z][0-9A-Za-z -]{{2,28}}[0-9A-Za-z]$'),
    updated_by        text NOT NULL,
    updated_by_name   text,
    updated_at        timestamptz NOT NULL DEFAULT now()
);
CREATE UNIQUE INDEX card_number_vehicle ON tracking.card_number (resource_id) WHERE resource_id IS NOT NULL;
CREATE UNIQUE INDEX card_number_main ON tracking.card_number (gouvernorat_code) WHERE resource_id IS NULL;

ALTER TABLE tracking.card_load ENABLE ROW LEVEL SECURITY;
CREATE POLICY card_load_all ON tracking.card_load USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.card_topup ENABLE ROW LEVEL SECURITY;
CREATE POLICY card_topup_all ON tracking.card_topup USING ({_OWN}) WITH CHECK ({_OWN});
ALTER TABLE tracking.card_number ENABLE ROW LEVEL SECURITY;
CREATE POLICY card_number_all ON tracking.card_number USING ({_OWN}) WITH CHECK ({_OWN});
"""

DOWNGRADE = """
DROP TABLE tracking.card_number;
DROP TABLE tracking.card_topup;
DROP TABLE tracking.card_load;
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
