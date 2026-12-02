"""After install or update: one operational level per governorate, normal at first. Idempotent."""

import datetime as dt

import sqlalchemy as sa


def post_install(P, c):
    gov, lvl = P.tables["base.governorate"], P.tables["opscentres.level"]
    have = {r.governorate_id for r in c.execute(sa.select(lvl.c.governorate_id))}
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    rows = [{"governorate_id": r.id, "level": "normal", "since": now, "create_date": now, "write_date": now}
            for r in c.execute(sa.select(gov.c.id).order_by(gov.c.code)) if r.id not in have]
    if rows:
        c.execute(sa.insert(lvl), rows)
