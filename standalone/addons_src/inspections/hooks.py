"""After install or update: the first calculation model, the general recommendations of the mission orders and the
disclosure policy of the existing system, once (the general inspectorate edits them after)."""

import datetime as dt
import json

import sqlalchemy as sa


def post_install(P, c):
    mod = P.modules["inspections"]
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    stamp = {"create_date": now, "write_date": now}
    t = P.tables["inspections.profile"]
    if not c.execute(sa.select(sa.func.count()).select_from(t)).scalar():
        cfg = mod.DEFAULT_PROFILE
        c.execute(sa.insert(t).values(name="النموذج العام: المراكز والفرق", version=1, active="yes", created_by="المنظومة",
                                      config=json.dumps(cfg, ensure_ascii=False), summary=mod.Profile._summary(cfg), **stamp))
    t = P.tables["inspections.order_note"]
    if not c.execute(sa.select(sa.func.count()).select_from(t)).scalar():
        c.execute(sa.insert(t), [{"position": i, "text": x, **stamp} for i, x in enumerate(mod.DEFAULT_NOTES, 1)])
    t = P.tables["inspections.policy"]
    if not c.execute(sa.select(sa.func.count()).select_from(t)).scalar():
        c.execute(sa.insert(t).values(name="سياسة الإطلاع على تفقدات غرف العمليات", **mod.DEFAULT_POLICY, **stamp))
