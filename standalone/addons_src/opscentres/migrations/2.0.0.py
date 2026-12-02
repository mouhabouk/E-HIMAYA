"""From opscentres 1.0.0 to 2.0.0: the centres stay as they are; the existing shifts become handed-over shifts of
their day (their state, start and handover note are filled in), so that no centre starts with two open shifts."""

import datetime as dt

import sqlalchemy as sa


def migrate(conn):
    t = sa.table("opscentres_shift", sa.column("id"), sa.column("date"), sa.column("state"), sa.column("started_at"),
                 sa.column("ended_at"), sa.column("handover"))
    for r in conn.execute(sa.select(t.c.id, t.c.date, t.c.state)).fetchall():
        if r.state:
            continue
        day = r.date
        if isinstance(day, str):  # SQLite returns the untyped column as text
            day = dt.date.fromisoformat(day[:10])
        start = dt.datetime.combine(day, dt.time()) if day else None
        conn.execute(sa.update(t).where(t.c.id == r.id).values(
            state="closed", started_at=start, ended_at=start + dt.timedelta(days=1) if start else None,
            handover="مناوبة سابقة نُقلت من الإصدار 1.0.0"))
