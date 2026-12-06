"""The audit log of the changes: who changed what, when, from where, and what the values were before and after.

Every creation, change and deletion of a record goes through the kernel (``ehimaya.env``, the record routes, the
reset of a system's data), and the kernel writes one line for it in ``ir_audit``:

* the time, the account (id and login), its IP address, the system and the model, the record, the operation
  (``create``, ``write``, ``delete``, ``wipe``, ``account`` for the accounts and their sign-in, or ``store``
  for what was installed, approved, updated, rolled back or purged from the store);
* the fields that changed, each with its value before and after. An encrypted field is never copied here: the line
  says only that it changed (``"•••"``), so the log does not undo the encryption; nor are the phone numbers;
* a chain: each line carries the keyed hash (HMAC-SHA256, with a key derived from the data key in ``var/``) of its
  content and of the line before. A line changed or removed in the database breaks the chain from there on, and
  ``./eh audit-verify`` says where. Without the data key, a line cannot be forged so that the chain still holds.

What the chain does not see by itself: lines cut off at the end. ``./eh audit-verify`` prints the head of the chain
(the last line and its hash); kept outside the server (a weekly note, the backups), it shows such a cut later.

No system's code reads or writes this table (``ehimaya.guard`` grants it to none): the kernel writes it, as the
kernel, inside the same transaction as the change, so a change undone is never in the log, and a change made is.
"""

from __future__ import annotations

import contextvars
import datetime as dt
import hashlib
import hmac
import json

import sqlalchemy as sa

MASK = "•••"
GENESIS = "0" * 64
SKIP = {"create_date", "write_date"}
MAX_TEXT = 500
OPS = ("create", "write", "delete", "wipe", "account", "store")
_LOCK = 727274  # the advisory lock that keeps the chain in order on PostgreSQL

# the address of the request being served (set by the server for each request, read when a line is written)
ip_var: contextvars.ContextVar[str | None] = contextvars.ContextVar("eh_audit_ip", default=None)


def define(P) -> None:
    P.ir_audit = sa.Table(
        "ir_audit", P.meta, sa.Column("id", sa.Integer, primary_key=True), sa.Column("at", sa.DateTime(), index=True),
        sa.Column("user_id", sa.Integer, index=True), sa.Column("login", sa.String(128)), sa.Column("ip", sa.String(64)),
        sa.Column("addon", sa.String(64), index=True), sa.Column("model", sa.String(64), index=True),
        sa.Column("res_id", sa.Integer, index=True), sa.Column("op", sa.String(16)), sa.Column("changes", sa.Text()),
        sa.Column("prev", sa.String(64)), sa.Column("hash", sa.String(64)))


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def _key() -> bytes:
    from ehimaya import crypto
    return crypto._key(b"audit-chain")


def _value(v):
    if v is None or isinstance(v, (bool, int, float)):
        return v
    s = v.isoformat(sep=" ") if isinstance(v, dt.datetime) else v.isoformat() if isinstance(v, dt.date) else str(v)
    return s if len(s) <= MAX_TEXT else s[:MAX_TEXT] + "…"


def _masked(P, model: str | None) -> set[str]:
    cls = P.models.get(model) if model else None
    if cls is None:
        return {"password", "phone", "totp_secret", "totp_pending", "recovery"} if model == "ir_user" else set()
    return {n for n, f in cls._fields.items() if getattr(f, "encrypted", False)}


def diff(P, model: str | None, before: dict | None, after: dict | None) -> dict:
    """The fields that differ, {name: [before, after]}; the encrypted ones only as changed."""
    before, after = before or {}, after or {}
    hidden = _masked(P, model)
    out = {}
    for k in sorted(set(before) | set(after)):
        if k in SKIP or k == "id" or k.endswith("__bi"):
            continue
        a, b = before.get(k), after.get(k)
        if a == b:
            continue
        out[k] = [MASK if a is not None else None, MASK if b is not None else None] if k in hidden else [_value(a), _value(b)]
    return out


def _digest(prev: str, row: dict) -> str:
    body = json.dumps([prev, row["at"].isoformat(sep=" ") if row["at"] else None, row["user_id"], row["login"],
                       row["ip"], row["addon"], row["model"], row["res_id"], row["op"], row["changes"]],
                      ensure_ascii=False, separators=(",", ":"))
    return hmac.new(_key(), body.encode(), hashlib.sha256).hexdigest()


def record(P, c, op: str, model: str | None, res_id: int | None, changes: dict, user=None, addon: str | None = None,
           at=None) -> None:
    """Write one line of the log, as the kernel, in the transaction ``c`` of the change."""
    from ehimaya import guard
    if op not in OPS:
        raise ValueError(op)
    if op == "write" and not changes:
        return
    with guard.kernel(P, c):
        if c.dialect.name == "postgresql":
            c.execute(sa.select(sa.func.pg_advisory_xact_lock(_LOCK)))
        t = P.ir_audit
        last = c.execute(sa.select(t.c.hash).order_by(t.c.id.desc()).limit(1)).first()
        row = {"at": at or _now(), "user_id": getattr(user, "id", None), "login": getattr(user, "login", None) or "system",
               "ip": ip_var.get(), "addon": addon or (P.model_addon.get(model) if model else None), "model": model,
               "res_id": res_id, "op": op, "changes": json.dumps(changes, ensure_ascii=False, default=str, sort_keys=True)}
        prev = last.hash if last else GENESIS
        c.execute(sa.insert(t).values(**row, prev=prev, hash=_digest(prev, row)))


def verify(P) -> dict:
    """Walk the chain: the first line that does not hold, and the head (last id and hash) to keep outside."""
    t = P.ir_audit
    prev, n, head = GENESIS, 0, None
    with P.engine.connect() as c:
        for r in c.execute(sa.select(t).order_by(t.c.id)).yield_per(2000):
            row = dict(r._mapping)
            if row["prev"] != prev:
                return {"ok": False, "lines": n, "broken_at": row["id"], "why": "a line before it was removed or changed"}
            if row["hash"] != _digest(prev, row):
                return {"ok": False, "lines": n, "broken_at": row["id"], "why": "this line was changed"}
            prev, n, head = row["hash"], n + 1, row["id"]
    return {"ok": True, "lines": n, "head_id": head, "head_hash": prev}


def feed(P, since: int, limit: int) -> list[dict]:
    """The record changes after the line ``since``, in order (the sync cursor); not the accounts' lines."""
    t = P.ir_audit
    with P.engine.connect() as c:
        rows = c.execute(sa.select(t.c.id, t.c.at, t.c.op, t.c.addon, t.c.model, t.c.res_id)
                         .where(t.c.id > since, t.c.op.in_(("create", "write", "delete", "wipe")))
                         .order_by(t.c.id).limit(limit))
        return [dict(r._mapping) for r in rows]


def search(P, model=None, res_id=None, login=None, addon=None, op=None, since=None, until=None, limit=200,
           offset=0) -> dict:
    t = P.ir_audit
    cond = sa.true()
    if model:
        cond &= t.c.model == model
    if res_id:
        cond &= t.c.res_id == int(res_id)
    if login:
        cond &= t.c.login == login.strip().lower()
    if addon:
        cond &= t.c.addon == addon
    if op:
        cond &= t.c.op == op
    if since:
        cond &= t.c.at >= since
    if until:
        cond &= t.c.at <= until
    limit = max(1, min(int(limit), 5000))
    with P.engine.connect() as c:
        total = c.execute(sa.select(sa.func.count()).select_from(t).where(cond)).scalar()
        rows = c.execute(sa.select(t).where(cond).order_by(t.c.id.desc()).limit(limit).offset(max(0, int(offset))))
        lines = [{**{k: v for k, v in r._mapping.items() if k not in ("prev", "hash")},
                  "changes": json.loads(r.changes or "{}")} for r in rows]
    return {"total": total, "lines": lines}
