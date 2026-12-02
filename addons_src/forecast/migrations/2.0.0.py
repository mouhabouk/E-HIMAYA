"""From forecast 1.0.0 to 2.0.0: the stations and bulletins of the first version are kept.

* a station is a station read by hand;
* a bulletin of 1.0.0 was already given out: it becomes published, numbered BM-<year>-<n> in the order it was written.
"""

import sqlalchemy as sa


def migrate(conn):
    st = sa.table("forecast_station", sa.column("source"))
    conn.execute(sa.update(st).values(source="manual"))
    b = sa.table("forecast_bulletin", sa.column("id"), sa.column("status"), sa.column("number"), sa.column("date", sa.Date))
    seq = {}
    for r in conn.execute(sa.select(b.c.id, b.c.date).order_by(b.c.id)).fetchall():
        year = r.date.year if r.date else 0
        seq[year] = seq.get(year, 0) + 1
        conn.execute(sa.update(b).where(b.c.id == r.id).values(status="published", number=f"BM-{year}-{seq[year]:04d}"))
