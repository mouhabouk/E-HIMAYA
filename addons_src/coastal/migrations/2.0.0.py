"""From coastal 1.0.0 to 2.0.0: beaches and rescues are kept as they were.

* a beach keeps its name, governorate, guard and flag; its place, sea bearing and crowd are left to fill;
* a rescue keeps its beach, time, persons and outcome; one without a time takes the time it was written, one without
  a number of persons counts one, one without an outcome is «saved».
"""

import sqlalchemy as sa


def migrate(conn):
    r = sa.table("coastal_rescue", sa.column("id"), sa.column("persons"), sa.column("outcome"),
                 sa.column("at", sa.DateTime), sa.column("create_date", sa.DateTime))
    for row in conn.execute(sa.select(r.c.id, r.c.persons, r.c.outcome, r.c.at, r.c.create_date)).fetchall():
        conn.execute(sa.update(r).where(r.c.id == row.id).values(
            at=row.at or row.create_date, persons=row.persons or 1, outcome=row.outcome or "saved"))
