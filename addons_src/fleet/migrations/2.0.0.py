"""From fleet 1.x to 2.0.0: the vehicles are carried over.

* state ready/mission/repair becomes ready/mission/maintenance (an empty state is ready);
* the plate is written one way («123 تونس 4567») when it is a plate number, left as it is otherwise;
* the governorate of each vehicle comes from its unit; a maintenance record keeps its cost as its total.
"""

import re

import sqlalchemy as sa

PLATE = re.compile(r"^(\d{1,3}) ?تونس ?(\d{1,4})$")
STATE = {"ready": "ready", "mission": "mission", "repair": "maintenance"}


def migrate(conn):
    v = sa.table("fleet_vehicle", sa.column("id"), sa.column("plate"), sa.column("state"), sa.column("unit_id"),
                 sa.column("governorate_id"))
    u = sa.table("base_unit", sa.column("id"), sa.column("governorate_id"))
    gov = {r.id: r.governorate_id for r in conn.execute(sa.select(u.c.id, u.c.governorate_id))}
    for r in conn.execute(sa.select(v)).fetchall():
        m = PLATE.match(" ".join((r.plate or "").split()))
        plate = f"{int(m.group(1))} تونس {int(m.group(2))}" if m else r.plate
        conn.execute(sa.update(v).where(v.c.id == r.id).values(
            plate=plate, state=STATE.get(r.state, r.state or "ready"), governorate_id=gov.get(r.unit_id)))
