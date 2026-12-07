"""The queue of events between the systems (platform 1.12.0).

A listener (``[[on]]`` in a manifest) runs inside the transaction of the change: what must hold at once (a vehicle back
from a mission) stays there. Everything that may come a moment later goes through this queue instead:

* **An event** is one line of ``ir_event``, written by the kernel in the same transaction as the change (a change undone
  leaves no event, a change made always has one: the "outbox"). The kernel writes one for each new record
  (``<model>.create``) and each change of state (``<model>.state``, with ``from``, ``to`` and the note); a system adds its
  own with ``env.emit("name", {...})`` (topic ``<system>.name``).
* **A subscription** is ``[[subscribe]] topic = "opscentres.incident.state"`` (a trailing ``*`` takes a family of topics)
  and ``function`` in the system's models.py. A system subscribes to itself and to the systems it depends on only, like
  everything else it reads (the independence contract); another topic is refused when the system is checked.
* **A delivery** (``ir_event_delivery``) is made for each subscriber when the event is written. The dispatcher, run with
  the periodic jobs, gives each delivery its own transaction, as the subscribing system: ``function(env, event)``, where
  ``event`` is ``{"id", "topic", "model", "res_id", "at", "payload"}``. A subscriber that fails never touches the change
  that made the event nor the other subscribers: its delivery is tried again later (30 s, 1, 2, 4, 8 minutes), then
  marked failed, for the administrator to see and send again. With several server processes on PostgreSQL, a delivery is
  taken by one of them only (``FOR UPDATE SKIP LOCKED``).
* Events whose deliveries are all done are deleted after ``EH_EVENTS_KEEP_DAYS`` days (30 by default).

No system reads or writes these tables (``ehimaya.guard``): the kernel writes them, the subscribers receive the payload.
"""
import datetime as dt
import fnmatch
import json
import os

import sqlalchemy as sa

MAX_ATTEMPTS = 6
BACKOFF = (30, 60, 120, 240, 480)  # seconds before the next attempt


def define(P) -> None:
    m = P.meta
    P.ir_event = sa.Table("ir_event", m, sa.Column("id", sa.Integer, primary_key=True),
                          sa.Column("at", sa.DateTime(), index=True), sa.Column("topic", sa.String(128), index=True),
                          sa.Column("model", sa.String(64)), sa.Column("res_id", sa.Integer),
                          sa.Column("addon", sa.String(64)), sa.Column("payload", sa.Text()))
    P.ir_event_delivery = sa.Table("ir_event_delivery", m, sa.Column("id", sa.Integer, primary_key=True),
                                   sa.Column("event_id", sa.Integer, index=True), sa.Column("addon", sa.String(64)),
                                   sa.Column("function", sa.String(128)), sa.Column("state", sa.String(16), index=True),
                                   sa.Column("attempts", sa.Integer), sa.Column("next_at", sa.DateTime(), index=True),
                                   sa.Column("done_at", sa.DateTime()), sa.Column("error", sa.Text()))


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def owner(topic: str) -> str:
    return topic.split(".", 1)[0]


def subscriptions(P) -> list[dict]:
    """[{addon, topic, function}] of the installed systems."""
    return [{"addon": k, "topic": s["topic"], "function": s["function"]}
            for k, man in sorted(P.manifests.items()) for s in man.get("subscribe", [])
            if s.get("topic") and s.get("function")]


def allowed(P, key: str, topic: str) -> bool:
    """A system subscribes to itself and to the systems it depends on, never beyond."""
    return owner(topic) in P.closure(key)


def contract_errors(P, key: str) -> list[str]:
    return [f"subscription to {s.get('topic')} outside the systems {key} depends on"
            for s in P.manifests.get(key, {}).get("subscribe", []) if not allowed(P, key, str(s.get("topic", "")))]


def emit(P, c, topic: str, model: str | None, res_id: int | None, payload: dict | None = None, addon: str | None = None,
         at=None) -> int | None:
    """Write an event and its deliveries in the transaction ``c``, as the kernel. Nothing when nobody subscribes."""
    from ehimaya import guard
    subs = [s for s in subscriptions(P) if fnmatch.fnmatchcase(topic, s["topic"])
            and allowed(P, s["addon"], topic)]
    if not subs:
        return None
    at = at or _now()
    with guard.kernel(P, c):
        eid = c.execute(sa.insert(P.ir_event).values(
            at=at, topic=topic, model=model, res_id=res_id, addon=addon or owner(topic),
            payload=json.dumps(payload or {}, ensure_ascii=False, default=str))).inserted_primary_key[0]
        for s in subs:
            c.execute(sa.insert(P.ir_event_delivery).values(event_id=eid, addon=s["addon"], function=s["function"],
                                                            state="pending", attempts=0, next_at=at))
    return eid


def _event(row) -> dict:
    return {"id": row.id, "topic": row.topic, "model": row.model, "res_id": row.res_id,
            "at": row.at.isoformat() if row.at else None, "payload": json.loads(row.payload or "{}")}


def dispatch(P, now=None, limit: int = 200) -> dict:
    """Deliver what is due. Returns {"done", "retry", "failed"}."""
    from ehimaya import guard
    from ehimaya.env import Env
    now = now or _now()
    d, e = P.ir_event_delivery, P.ir_event
    out = {"done": 0, "retry": 0, "failed": 0}
    pg = P.engine.dialect.name == "postgresql"
    for _ in range(limit):
        with P.engine.begin() as c:
            stmt = (sa.select(d, e).join(e, e.c.id == d.c.event_id)
                    .where((d.c.state == "pending") & (d.c.next_at <= now)).order_by(d.c.next_at, d.c.id).limit(1))
            if pg:
                stmt = stmt.with_for_update(skip_locked=True, of=d)
            row = c.execute(stmt).first()
            if row is None:
                break
            fn = getattr(P.modules.get(row.addon), row.function, None)
            ev = {"id": row.event_id, "topic": row.topic, "model": row.model, "res_id": row.res_id,
                  "at": row.at.isoformat() if row.at else None, "payload": json.loads(row.payload or "{}")}
            error = None
            if fn is None or row.addon not in P.manifests:
                error = f"{row.addon}.{row.function} is not installed"
            else:
                sp = c.begin_nested()
                try:
                    with guard.running(P, c, row.addon):
                        fn(Env(P, c, now=now), ev)
                    sp.commit()
                except Exception as ex:  # the subscriber's failure is its own
                    sp.rollback()
                    error = f"{type(ex).__name__}: {ex}"[:2000]
            n = (row.attempts or 0) + 1
            if error is None:
                vals = {"state": "done", "attempts": n, "done_at": now, "error": None}
                out["done"] += 1
            elif n >= MAX_ATTEMPTS:
                vals = {"state": "failed", "attempts": n, "error": error}
                out["failed"] += 1
            else:
                vals = {"attempts": n, "next_at": now + dt.timedelta(seconds=BACKOFF[n - 1]), "error": error}
                out["retry"] += 1
            c.execute(sa.update(d).where(d.c.id == row[0]).values(**vals))
    return out


def retry(P, delivery_id: int, by: str) -> None:
    from ehimaya import audit
    d = P.ir_event_delivery
    with P.engine.begin() as c:
        row = c.execute(sa.select(d).where(d.c.id == delivery_id)).first()
        if row is None or row.state != "failed":
            raise ValueError("only a failed delivery is sent again")
        c.execute(sa.update(d).where(d.c.id == delivery_id).values(state="pending", attempts=0, next_at=_now()))
        audit.record(P, c, "account", "ir_event_delivery", delivery_id, {"retry": [row.error, by]})


def prune(P, now=None) -> int:
    """Delete the events older than ``EH_EVENTS_KEEP_DAYS`` days whose deliveries are all done."""
    now = now or _now()
    days = int(os.environ.get("EH_EVENTS_KEEP_DAYS") or 30)
    e, d = P.ir_event, P.ir_event_delivery
    open_ = sa.select(d.c.event_id).where(d.c.state != "done")
    with P.engine.begin() as c:
        ids = [r.id for r in c.execute(sa.select(e.c.id).where((e.c.at < now - dt.timedelta(days=days))
                                                                & e.c.id.not_in(open_)).limit(5000))]
        if ids:
            c.execute(sa.delete(d).where(d.c.event_id.in_(ids)))
            c.execute(sa.delete(e).where(e.c.id.in_(ids)))
    return len(ids)


def state(P, limit: int = 100) -> dict:
    """For the administrator: the subscriptions, the deliveries by state, the failed ones, the latest events."""
    e, d = P.ir_event, P.ir_event_delivery
    with P.engine.connect() as c:
        counts = {r.state: r.n for r in c.execute(sa.select(d.c.state, sa.func.count().label("n")).group_by(d.c.state))}
        failed = [{**dict(r._mapping), "topic": r.topic} for r in c.execute(
            sa.select(d, e.c.topic, e.c.res_id, e.c.at.label("event_at")).join(e, e.c.id == d.c.event_id)
            .where(d.c.state.in_(["failed", "pending"]) & (d.c.attempts > 0)).order_by(d.c.id.desc()).limit(limit))]
        latest = [_event(r) | {"deliveries": []} for r in c.execute(sa.select(e).order_by(e.c.id.desc()).limit(limit))]
        if latest:
            by = {x["id"]: x for x in latest}
            for r in c.execute(sa.select(d).where(d.c.event_id.in_(list(by)))):
                by[r.event_id]["deliveries"].append({"id": r.id, "addon": r.addon, "state": r.state, "attempts": r.attempts})
    return {"subscriptions": subscriptions(P), "counts": counts, "failing": failed, "latest": latest}
