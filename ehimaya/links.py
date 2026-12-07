"""The records this platform holds for another one: a body's platform installed from the store keeps a copy of the
shared records of the integrated platform (its bodies, officials, agreements, incidents, requests, directives), only
those in its seat's scope. The contract agreed with the partner app «ء-حماية شريك» (docs/partners/vision.md §6ب):

* ``ir_link`` ties a local record to its id on the other side: (model, res_id) ↔ (source, ext_id). A record without a
  line here is local, the body's own.
* A linked record is changed only by the bridge (``upsert``), never from the screens or the API: the other side is
  its master copy (``409 linked_record``). Notes and attachments on it stay possible: they are local.
* ``upsert`` creates or changes the record through the kernel (``ehimaya.env``) as the account ``bridge@<source>``, so
  each change is in the audit log and reaches the sync feed (``/api/sync/feed``) like any other.

No system's code reads or writes ``ir_link`` (``ehimaya.guard`` grants it to none).
"""

from __future__ import annotations

from types import SimpleNamespace

import sqlalchemy as sa

SOURCES = ("integrated",)


def define(P) -> None:
    P.ir_link = sa.Table(
        "ir_link", P.meta, sa.Column("id", sa.Integer, primary_key=True), sa.Column("model", sa.String(64), nullable=False),
        sa.Column("res_id", sa.Integer, nullable=False), sa.Column("source", sa.String(32), nullable=False),
        sa.Column("ext_id", sa.String(64), nullable=False), sa.Column("at", sa.DateTime()),
        sa.UniqueConstraint("model", "res_id", name="ir_link_record"),
        sa.UniqueConstraint("model", "source", "ext_id", name="ir_link_ext"))


def bridge(source: str):
    return SimpleNamespace(id=None, login=f"bridge@{source}", name=f"الجسر ({source})", is_admin=True, room="central",
                           apps="[]", bridge=source)


def of(P, c, model: str, res_id: int) -> dict | None:
    from ehimaya import guard
    t = P.ir_link
    with guard.kernel(P, c):
        r = c.execute(sa.select(t.c.source, t.c.ext_id).where(t.c.model == model, t.c.res_id == res_id)).first()
    return dict(r._mapping) if r else None


def upsert(P, model: str, source: str, ext_id: str, vals: dict) -> dict:
    """Create or change the copy of the record ``ext_id`` of ``source``; returns {id, created}."""
    from ehimaya import guard
    from ehimaya.env import Env, UserError
    if source not in SOURCES:
        raise UserError(f"unknown source {source}", 400)
    if model not in P.models:
        raise UserError(f"unknown model {model}", 404)
    ext_id = str(ext_id).strip()[:64]
    if not ext_id:
        raise UserError("ext_id is required", 400)
    with P.engine.begin() as c:
        return upsert_in(P, Env(P, c, bridge(source)), model, source, ext_id, vals)


def upsert_in(P, env, model: str, source: str, ext_id: str, vals: dict) -> dict:
    """``upsert`` inside the transaction of ``env``: the bridge's handler of a system (ehimaya.bridge) keeps the copy
    as the system that owns the model, whatever system's code asks for it."""
    from ehimaya import guard
    from ehimaya.env import UserError
    ext_id = str(ext_id).strip()[:64]
    if not ext_id:
        raise UserError("ext_id is required", 400)
    t, c = P.ir_link, env.c
    with guard.kernel(P, c):
        r = c.execute(sa.select(t.c.res_id).where(t.c.model == model, t.c.source == source, t.c.ext_id == ext_id)).first()
    with guard.running(P, c, P.model_addon.get(model)):
        if r and env.get(model, r.res_id):
            env.write(model, r.res_id, vals)
            return {"id": r.res_id, "created": False}
        rec = env.create(model, vals)
    with guard.kernel(P, c):
        if r:  # the copy was removed here: tie the new one
            c.execute(sa.delete(t).where(t.c.model == model, t.c.source == source, t.c.ext_id == ext_id))
        c.execute(sa.insert(t).values(model=model, res_id=rec["id"], source=source, ext_id=ext_id, at=env.now))
    return {"id": rec["id"], "created": True}
