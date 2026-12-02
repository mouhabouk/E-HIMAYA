"""After install or update: the national alert rules at first (fire danger 3, gust 70 km/h, rain 50 mm in 24 h and
20 mm in an hour). Idempotent: a rule already there is kept as the room set it."""

import datetime as dt

import sqlalchemy as sa

DEFAULTS = (("fire_danger", 3, "medium"), ("wind_gust", 70, "medium"), ("rain_24h", 50, "medium"), ("rain_1h", 20, "high"))


def post_install(P, c):
    t = P.tables["forecast.rule"]
    have = {r.metric for r in c.execute(sa.select(t.c.metric).where(t.c.governorate_id.is_(None)))}
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    rows = [{"governorate_id": None, "metric": m, "threshold": thr, "severity": sev, "enabled": "yes", "updated_by": "system",
             "create_date": now, "write_date": now} for m, thr, sev in DEFAULTS if m not in have]
    if rows:
        c.execute(sa.insert(t), rows)
