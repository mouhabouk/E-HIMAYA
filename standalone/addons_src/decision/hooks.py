"""After install or update: the declared rules of the existing system, once (the central room tunes them after)."""

import datetime as dt

import sqlalchemy as sa


def post_install(P, c):
    t = P.tables["decision.rule"]
    if c.execute(sa.select(sa.func.count()).select_from(t)).scalar():
        return
    mod = P.modules["decision"]
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    c.execute(sa.insert(t), [{"category": cat, "classification": cl, "min_severity": sev, "resource_kind": kind, "count": n,
                              "reason": why, "active": "yes", "create_date": now, "write_date": now}
                             for cat, cl, sev, kind, n, why in mod.DEFAULT_RULES])
