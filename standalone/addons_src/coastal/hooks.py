"""After install or update: the one record of the national drowning risk rules, with its defaults. Idempotent."""

import datetime as dt

import sqlalchemy as sa


def post_install(P, c):
    t = P.tables["coastal.setting"]
    if c.execute(sa.select(sa.func.count()).select_from(t)).scalar():
        return
    cls = P.models["coastal.setting"]
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    vals = {k: f.default for k, f in cls._fields.items() if f.default is not None and not callable(f.default)}
    c.execute(sa.insert(t).values(**vals, create_date=now, write_date=now))
