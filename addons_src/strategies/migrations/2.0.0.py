"""From strategies 1.0.0 to 2.0.0: the programmes and actions of the first version are kept.

* a programme gets its code (PRG-<year>-NN), the kind «other» and validity dates from its years (1 January of the
  first, 31 December of the last); a draft stays a draft, a running programme is approved (the hourly cycle runs or
  ends it by its dates), a done one has ended; its totals start at zero (it had no points);
* an action keeps its programme, name, owner and progress, which gives its state (done at 100%).
"""

import datetime as dt

import sqlalchemy as sa

STATE = {"draft": "draft", "running": "approved", "done": "ended"}


def migrate(conn):
    p = sa.table("strategies_programme", sa.column("id"), sa.column("year_start"), sa.column("year_end"), sa.column("state"),
                 sa.column("code"), sa.column("kind"), sa.column("valid_from", sa.Date), sa.column("valid_to", sa.Date),
                 sa.column("version"), *[sa.column(c) for c in ("points_count", "open_points", "no_position", "governorates_count",
                                                                 "staff_total", "lifeguards_total")])
    seen = {}
    for r in conn.execute(sa.select(p.c.id, p.c.year_start, p.c.year_end, p.c.state).order_by(p.c.id)).fetchall():
        y1 = r.year_start or r.year_end or 2025
        y2 = r.year_end or y1
        seen[y1] = seen.get(y1, 0) + 1
        state = STATE.get(r.state or "draft", "draft")
        conn.execute(sa.update(p).where(p.c.id == r.id).values(
            code=f"PRG-{y1}-{seen[y1]:02d}", kind="other", valid_from=dt.date(y1, 1, 1), valid_to=dt.date(y2, 12, 31), state=state,
            version=0 if state == "draft" else 1, points_count=0, open_points=0, no_position=0, governorates_count=0,
            staff_total=0, lifeguards_total=0))
    a = sa.table("strategies_action", sa.column("id"), sa.column("progress"), sa.column("state"))
    for r in conn.execute(sa.select(a.c.id, a.c.progress)).fetchall():
        prog = r.progress or 0
        conn.execute(sa.update(a).where(a.c.id == r.id).values(state="done" if prog >= 100 else "doing" if prog > 0 else "todo"))
