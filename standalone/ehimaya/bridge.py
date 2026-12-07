"""The bridge client with the integrated platform (platform 1.14.0): the automatic link OS20-1 seen from a body.

A partner body that runs this platform (installed from the store) is, for the integrated platform, a body «with its own
system» and a signed agreement (channel ``two_way``). The contract is the integrated platform's own
(``services/api/app/modules/liaison/exchange.py``), agreed with the partner app's thread (2026-12-07):

* **Inbound:** the integrated platform posts to ``POST /api/bridge/events``: ``incident.shared``, ``incident.notified``,
  ``incident.updated``, ``incident.closed``, ``message.sent``, ``offer.taken``, ``offer.linked``, ``offer.declined``,
  ``teams.positions`` (PTN-03), ``link.test``. Each call carries the key id, a timestamp and the HMAC-SHA256 signature
  of «timestamp.body» with the agreement's key, and an idempotency key; the reverse proxy asks for the integrated
  platform's client certificate (mutual TLS). The platform checks the key, the signature, the clock (5 minutes) and
  the idempotency key, writes every call, refused or not, to ``ir_bridge``, hands the event to the installed system
  that declares it (``[[bridge]] event, function`` in its manifest, run as that system with the account
  ``bridge@integrated``), and answers a signed receipt.
* **Outbound:** a system writes ``env.bridge_send(event, payload, key)`` in the transaction of its change: the message
  waits in ``ir_bridge`` and the delivery thread posts it to ``EH_BRIDGE_URL`` (``/api/v1/partners/liaison/events``),
  signed, with its idempotency key, over mutual TLS, and checks the signature of the receipt. A network failure or a
  5xx is retried after 30 s, 1, 2, 4 and 8 minutes, then the message is marked failed for the administrator; a refusal
  (4xx: unknown share, closed report...) is final at once, with its reason.

The key's secret is only in the server's environment (``EH_BRIDGE_SECRET``, hex), never in the database. Without
``EH_BRIDGE_URL``, ``EH_BRIDGE_KEY_ID`` and ``EH_BRIDGE_SECRET`` the bridge is off: the inbound calls are answered 503
and the outbound messages wait. No system reads or writes ``ir_bridge`` (``ehimaya.guard``).
"""

from __future__ import annotations

import datetime as dt
import hashlib
import hmac
import json
import os
import re
import ssl
import urllib.error
import urllib.request

import sqlalchemy as sa

from ehimaya.events import BACKOFF, MAX_ATTEMPTS

CLOCK_SKEW = dt.timedelta(minutes=5)
MAX_BYTES = 64_000
EVENT = re.compile(r"^[a-z_]+\.[a-z_]+$")
SENDER = "ehimaya-standalone"


class Refused(Exception):
    def __init__(self, status: int, reason: str):
        super().__init__(reason)
        self.status, self.reason = status, reason


def define(P) -> None:
    P.ir_bridge = sa.Table(
        "ir_bridge", P.meta, sa.Column("id", sa.Integer, primary_key=True), sa.Column("at", sa.DateTime(), index=True),
        sa.Column("direction", sa.String(4)), sa.Column("event", sa.String(64)), sa.Column("idem", sa.String(120)),
        sa.Column("addon", sa.String(64)), sa.Column("payload", sa.Text()), sa.Column("state", sa.String(16), index=True),
        sa.Column("attempts", sa.Integer), sa.Column("next_at", sa.DateTime(), index=True),
        sa.Column("done_at", sa.DateTime()), sa.Column("error", sa.Text()), sa.Column("signature_ok", sa.Boolean()),
        sa.UniqueConstraint("direction", "idem", name="ir_bridge_idem"))


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def config() -> dict:
    """What the server's environment says; the secret never leaves this function's callers."""
    return {"url": os.environ.get("EH_BRIDGE_URL", "").strip(), "key_id": os.environ.get("EH_BRIDGE_KEY_ID", "").strip(),
            "secret": os.environ.get("EH_BRIDGE_SECRET", "").strip(), "cert": os.environ.get("EH_BRIDGE_CERT", "").strip(),
            "key": os.environ.get("EH_BRIDGE_CERT_KEY", "").strip(), "ca": os.environ.get("EH_BRIDGE_CA", "").strip()}


def enabled(cfg: dict | None = None) -> bool:
    cfg = cfg or config()
    if not (cfg["url"].startswith("https://") or os.environ.get("EH_DEV") == "1") or not cfg["key_id"]:
        return False
    try:
        return len(bytes.fromhex(cfg["secret"])) >= 16
    except ValueError:
        return False


def sign(secret: str, timestamp: str, raw: bytes) -> str:
    """The signature of a message, as the integrated platform writes it: HMAC-SHA256 of «timestamp.body»."""
    return "sha256=" + hmac.new(bytes.fromhex(secret), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()


def signature_valid(secret: str, timestamp: str, raw: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign(secret, timestamp, raw), signature or "")


def handlers(P) -> dict[str, tuple[str, str]]:
    """{event: (system, function)} of the installed systems (``[[bridge]] event, function``); the first one wins."""
    out: dict[str, tuple[str, str]] = {}
    for k, man in sorted(P.manifests.items(), key=lambda kv: kv[0]):
        for b in man.get("bridge", []):
            if b.get("event") and b.get("function"):
                out.setdefault(b["event"], (k, b["function"]))
    return out


def contract_errors(P, key: str) -> list[str]:
    """One system answers each event of the bridge: a second one is refused at its installation."""
    taken = {b["event"]: k for k, man in P.manifests.items() if k != key for b in man.get("bridge", []) if b.get("event")}
    return [f"the bridge event {b.get('event')} is already answered by {taken[b.get('event')]}"
            for b in P.manifests.get(key, {}).get("bridge", []) if b.get("event") in taken]


def _log(P, c, direction, event, idem, payload, state, error=None, signature_ok=None, addon=None, now=None) -> int:
    from ehimaya import guard
    with guard.kernel(P, c):
        return c.execute(sa.insert(P.ir_bridge).values(
            at=now or _now(), direction=direction, event=(event or "")[:64] or None, idem=idem or None, addon=addon,
            payload=json.dumps(payload, ensure_ascii=False, default=str)[:MAX_BYTES], state=state, attempts=1,
            done_at=now or _now(), error=error, signature_ok=signature_ok)).inserted_primary_key[0]


def receive(P, raw: bytes, header, now=None) -> tuple[bytes, dict]:
    """A call of the integrated platform: its key, its signature, its clock, its idempotency key, then the event.
    Returns the signed receipt; raises ``Refused`` (written to the log) otherwise."""
    from ehimaya import guard, links
    from ehimaya.env import Env, UserError
    now = now or _now()
    cfg = config()
    key_id, stamp = header("x-ehimaya-key-id") or "", header("x-ehimaya-timestamp") or ""
    signature, idem = header("x-ehimaya-signature") or "", (header("idempotency-key") or "")[:120]
    try:
        payload = json.loads(raw.decode("utf-8")) if raw else {}
        if not isinstance(payload, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        payload = {"unreadable": True}
    event = payload.get("event") if isinstance(payload.get("event"), str) else None

    def refuse(status, reason, sig=None):
        with P.engine.begin() as c:
            _log(P, c, "in", event, None, payload, "refused", reason, sig, now=now)
        raise Refused(status, reason)

    if not enabled(cfg):
        raise Refused(503, "bridge_off")
    if len(raw) > MAX_BYTES:
        refuse(413, "too_large")
    if not hmac.compare_digest(key_id, cfg["key_id"]):
        refuse(401, "unknown_key")
    if not signature_valid(cfg["secret"], stamp, raw, signature):
        refuse(401, "bad_signature", False)
    try:
        at = dt.datetime.fromtimestamp(int(stamp), dt.timezone.utc).replace(tzinfo=None)
    except (ValueError, OverflowError, OSError):
        at = dt.datetime(1970, 1, 1)
    if abs(now - at) > CLOCK_SKEW:
        refuse(401, "clock_skew", True)
    if len(idem) < 4:
        refuse(400, "idempotency_key", True)

    def answer(out: dict) -> tuple[bytes, dict]:
        data = json.dumps(out, separators=(",", ":")).encode()
        st = str(int(now.replace(tzinfo=dt.timezone.utc).timestamp()))
        return data, {"X-Ehimaya-Timestamp": st, "X-Ehimaya-Signature": sign(cfg["secret"], st, data)}

    t = P.ir_bridge
    with P.engine.connect() as c, guard.kernel(P, c):
        seen = c.execute(sa.select(t.c.id).where((t.c.direction == "in") & (t.c.idem == idem))).first()
    if seen is not None:
        return answer({"received": True, "id": str(seen.id), "duplicate": True})
    if not event or not EVENT.match(event):
        refuse(422, "unknown_event", True)
    if event == "link.test":
        with P.engine.begin() as c:
            lid = _log(P, c, "in", event, idem, payload, "received", None, True, now=now)
        return answer({"received": True, "id": str(lid)})
    target = handlers(P).get(event)
    if target is None or target[0] not in P.manifests:
        refuse(422, "unknown_event", True)
    addon, function = target
    fn = getattr(P.modules.get(addon), function, None)
    if fn is None:
        refuse(422, "unknown_event", True)
    error = None
    result = None
    with P.engine.begin() as c:
        sp = c.begin_nested()
        try:
            with guard.running(P, c, addon):
                result = fn(Env(P, c, links.bridge("integrated"), now=now), event, payload)
            sp.commit()
        except UserError as ex:
            sp.rollback()
            error = (ex.status if ex.status in (404, 409) else 422, str(ex))
        except Exception as ex:  # noqa: BLE001 - the system's failure is answered, never a crash
            sp.rollback()
            error = (422, f"{type(ex).__name__}: {ex}"[:500])
        lid = _log(P, c, "in", event, idem, payload, "refused" if error else "received",
                   error[1] if error else None, True, addon=addon, now=now)
    if error:
        raise Refused(error[0], error[1])
    return answer({"received": True, "id": str(lid), **(result if isinstance(result, dict) else {})})


def queue(P, c, event: str, payload: dict, key: str, addon: str | None = None, now=None) -> int:
    """An outbound message, in the transaction of the change that makes it (``env.bridge_send``)."""
    from ehimaya import guard
    if not EVENT.match(event or ""):
        raise ValueError(f"bad event name {event!r}")
    key = str(key)[:120]
    if len(key) < 4:
        raise ValueError("an idempotency key of 4 characters at least")
    now = now or _now()
    t = P.ir_bridge
    with guard.kernel(P, c):
        old = c.execute(sa.select(t.c.id).where((t.c.direction == "out") & (t.c.idem == key))).first()
        if old is not None:  # the same message twice is one message
            return old.id
        return c.execute(sa.insert(t).values(
            at=now, direction="out", event=event, idem=key, addon=addon,
            payload=json.dumps(payload, ensure_ascii=False, default=str), state="pending", attempts=0,
            next_at=now)).inserted_primary_key[0]


def envelope(row, now) -> dict:
    """The message: an EDXL-DE like envelope around the event and its content, as the integrated platform reads it."""
    return {"distribution": {"id": row.idem, "sender": SENDER, "recipient": "integrated", "sent": now.isoformat(),
                             "status": "Actual", "kind": "Report"},
            "event": row.event, **json.loads(row.payload or "{}")}


def _context(cfg) -> ssl.SSLContext:
    ctx = ssl.create_default_context(cafile=cfg["ca"] or None)
    if cfg["cert"]:
        ctx.load_cert_chain(cfg["cert"], cfg["key"] or None)
    return ctx


def post(url: str, raw: bytes, headers: dict, cfg: dict) -> tuple[int, bytes, dict]:
    """One HTTP call (replaced in the tests). Returns (status, body, headers)."""
    req = urllib.request.Request(url, data=raw, headers=headers, method="POST")
    ctx = _context(cfg) if url.startswith("https://") else None
    try:
        with urllib.request.urlopen(req, timeout=10, context=ctx) as r:
            return r.status, r.read(MAX_BYTES), {k.lower(): v for k, v in r.headers.items()}
    except urllib.error.HTTPError as e:
        return e.code, e.read(MAX_BYTES), {k.lower(): v for k, v in (e.headers or {}).items()}


def deliver(P, now=None, limit: int = 100) -> dict:
    """Send what is due. Returns {"sent", "retry", "failed", "off"}."""
    from ehimaya import guard
    now = now or _now()
    cfg = config()
    out = {"sent": 0, "retry": 0, "failed": 0, "off": 0}
    t = P.ir_bridge
    if not enabled(cfg):
        with P.engine.connect() as c, guard.kernel(P, c):
            out["off"] = c.execute(sa.select(sa.func.count()).select_from(t).where(
                (t.c.direction == "out") & (t.c.state == "pending"))).scalar()
        return out
    pg = P.engine.dialect.name == "postgresql"
    for _ in range(limit):
        with P.engine.begin() as c, guard.kernel(P, c):
            stmt = (sa.select(t).where((t.c.direction == "out") & (t.c.state == "pending") & (t.c.next_at <= now))
                    .order_by(t.c.next_at, t.c.id).limit(1))
            if pg:
                stmt = stmt.with_for_update(skip_locked=True)
            row = c.execute(stmt).first()
            if row is None:
                break
            raw = json.dumps(envelope(row, now), ensure_ascii=False, separators=(",", ":")).encode()
            stamp = str(int(now.replace(tzinfo=dt.timezone.utc).timestamp()))
            headers = {"Content-Type": "application/json", "X-Ehimaya-Key-Id": cfg["key_id"], "X-Ehimaya-Timestamp": stamp,
                       "X-Ehimaya-Signature": sign(cfg["secret"], stamp, raw), "Idempotency-Key": row.idem}
            final, error, ok = False, None, None
            try:
                status, body, rh = post(cfg["url"], raw, headers, cfg)
                if 200 <= status < 300:
                    ok = signature_valid(cfg["secret"], rh.get("x-ehimaya-timestamp", ""), body,
                                         rh.get("x-ehimaya-signature", ""))
                    if not ok:
                        error = "the receipt's signature does not match"
                elif 400 <= status < 500 and status not in (408, 429):
                    final = True
                    try:
                        error = f"{status} {json.loads(body or b'{}').get('detail') or ''}".strip()
                    except ValueError:
                        error = str(status)
                else:
                    error = f"{status}"
            except (OSError, ValueError, ssl.SSLError) as ex:
                error = f"{type(ex).__name__}: {ex}"[:500]
            n = (row.attempts or 0) + 1
            if error is None:
                vals = {"state": "sent", "attempts": n, "done_at": now, "error": None, "signature_ok": True}
                out["sent"] += 1
            elif final or n >= MAX_ATTEMPTS:
                vals = {"state": "failed", "attempts": n, "error": error, "signature_ok": ok}
                out["failed"] += 1
            else:
                vals = {"attempts": n, "next_at": now + dt.timedelta(seconds=BACKOFF[n - 1]), "error": error}
                out["retry"] += 1
            c.execute(sa.update(t).where(t.c.id == row.id).values(**vals))
    return out


def retry(P, row_id: int, by: str) -> None:
    from ehimaya import audit, guard
    t = P.ir_bridge
    with P.engine.begin() as c, guard.kernel(P, c):
        row = c.execute(sa.select(t).where(t.c.id == row_id)).first()
        if row is None or row.direction != "out" or row.state != "failed":
            raise ValueError("only a failed outbound message is sent again")
        c.execute(sa.update(t).where(t.c.id == row_id).values(state="pending", attempts=0, next_at=_now()))
        audit.record(P, c, "account", "ir_bridge", row_id, {"retry": [row.error, by]})


def state(P, limit: int = 100) -> dict:
    """What the administrator sees: the settings without the secret, the counts, the latest messages."""
    from ehimaya import guard
    cfg = config()
    t = P.ir_bridge
    with P.engine.connect() as c, guard.kernel(P, c):
        counts = {f"{d}:{s}": n for d, s, n in c.execute(
            sa.select(t.c.direction, t.c.state, sa.func.count()).group_by(t.c.direction, t.c.state))}
        rows = c.execute(sa.select(t).order_by(t.c.id.desc()).limit(limit)).fetchall()
    return {"enabled": enabled(cfg), "url": cfg["url"], "key_id": cfg["key_id"], "secret": bool(cfg["secret"]),
            "client_certificate": bool(cfg["cert"]), "ca": bool(cfg["ca"]),
            "handlers": {e: f"{a}.{f}" for e, (a, f) in sorted(handlers(P).items())}, "counts": counts,
            "latest": [{"id": r.id, "at": r.at, "direction": r.direction, "event": r.event, "state": r.state,
                        "attempts": r.attempts, "error": r.error, "addon": r.addon, "signature_ok": r.signature_ok}
                       for r in rows]}
