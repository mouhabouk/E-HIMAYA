"""After install or update: the classification, the requirements and the readiness of the institutions that have none
yet (those of the first version)."""

import sqlalchemy as sa

from ehimaya.env import SYSTEM, Env


def post_install(P, c):
    t = P.tables["orgs.org"]
    mod = P.modules["orgs"]
    env = Env(P, c, SYSTEM)
    for r in c.execute(sa.select(t.c.id).where(t.c.family.is_(None))).fetchall():
        mod.recompute(env, r.id)
