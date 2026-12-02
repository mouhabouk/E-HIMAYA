"""After install or update: the intervals of each governorate, the defaults at first. Idempotent."""

import datetime as dt

import sqlalchemy as sa

DEFAULTS = {"hot_s": 600, "warm_s": 900, "grace_s": 60}


def post_install(P, c):
    gov, st = P.tables["base.governorate"], P.tables["par.setting"]
    have = {r.governorate_id for r in c.execute(sa.select(st.c.governorate_id))}
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    rows = [{"governorate_id": r.id, **DEFAULTS, "create_date": now, "write_date": now}
            for r in c.execute(sa.select(gov.c.id).order_by(gov.c.code)) if r.id not in have]
    if rows:
        c.execute(sa.insert(st), rows)
