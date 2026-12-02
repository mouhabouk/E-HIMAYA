"""From disasters 1.0.0 to 2.0.0: the crises of the first version become axes, the exercises stay exercises.

* the kinds are renamed (fire -> forest_fire, quake -> earthquake, industrial -> technological), the colours become
  levels (green 1, yellow 2, orange 3, red 4), active or recovery = open, closed = closed;
* each axis gets its number AX-<year>-<n> in the order it was written, its scope (regional with a governorate,
  national without), its opening at its old start, its counters at zero;
* an exercise keeps its name, governorate, scenario and score; its date becomes its planned start at 09:00, ended if
  past, draft otherwise, for two hours.
"""

import datetime as dt

import sqlalchemy as sa

KIND = {"fire": "forest_fire", "quake": "earthquake", "industrial": "technological"}
LEVEL = {"green": "1", "yellow": "2", "orange": "3", "red": "4"}
HOURS = {"1": 24, "2": 12, "3": 6, "4": 2}


def migrate(conn):
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    ax = sa.table("disasters_crisis", *[sa.column(c) for c in (
        "id", "kind", "level", "state", "status", "governorate_id", "number", "scope_kind", "opened_by",
        "incidents_count", "occupants", "evacuated", "needs_open", "closing")],
        *[sa.column(c, sa.DateTime) for c in ("started_at", "create_date", "opened_at", "closed_at", "next_sitrep_at")])
    seq = {}
    for r in conn.execute(sa.select(ax).order_by(ax.c.id)).fetchall():
        opened = r.started_at or r.create_date or now
        seq[opened.year] = seq.get(opened.year, 0) + 1
        level = LEVEL.get(r.level, r.level if r.level in HOURS else "1")
        closed = r.state == "closed"
        conn.execute(sa.update(ax).where(ax.c.id == r.id).values(
            kind=KIND.get(r.kind, r.kind or "other"), level=level, status="closed" if closed else "open",
            number=f"AX-{opened.year}-{seq[opened.year]:03d}", scope_kind="regional" if r.governorate_id else "national",
            opened_at=opened, opened_by="الإصدار الأول", closed_at=(r.create_date or opened) if closed else None,
            next_sitrep_at=None if closed else now + dt.timedelta(hours=HOURS[level]),
            incidents_count=0, occupants=0, evacuated=0, needs_open=0, closing=None))
    dr = sa.table("disasters_drill", *[sa.column(c) for c in ("id", "status", "duration_min")], sa.column("date", sa.Date),
                  sa.column("planned_start", sa.DateTime))
    for r in conn.execute(sa.select(dr.c.id, dr.c.date)).fetchall():
        d = r.date
        start = dt.datetime.combine(d, dt.time(9)) if d else None
        conn.execute(sa.update(dr).where(dr.c.id == r.id).values(
            planned_start=start, duration_min=120, status="ended" if start and start < now else "draft"))
