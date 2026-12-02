"""From par 1.0.0 to 2.0.0: the roll calls of the first version are kept as they were.

The roll calls of 1.0.0 were written by hand, with no incident nor assignment: the new check needs both, so the old
rows stay readable in their tables (``par_roll_call``, ``par_roll_line``) and are marked out of the zone, never under
a timer: an old «present» line becomes «out», the others too, and the old call is «out» since its start.
"""

import sqlalchemy as sa


def migrate(conn):
    t = sa.table("par_roll_call", sa.column("id"), sa.column("started_at"), sa.column("out_at"), sa.column("watch"),
                 sa.column("label"), sa.column("entered_at"), sa.column("last_confirmed_at"))
    for r in conn.execute(sa.select(t.c.id, t.c.started_at, t.c.out_at)).fetchall():
        conn.execute(sa.update(t).where(t.c.id == r.id).values(
            watch="out", out_at=r.out_at or r.started_at, entered_at=r.started_at, last_confirmed_at=r.started_at))
    line = sa.table("par_roll_line", sa.column("status"), sa.column("role"))
    conn.execute(sa.update(line).values(status="out", role="member"))
