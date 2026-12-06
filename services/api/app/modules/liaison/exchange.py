"""The automatic link with the partner bodies that have a system, OS20-1 (docs/phase-os20-1/design-os20-1.md).

The phone stays the link with every body (OS20). A body whose agreement is signed gets a channel:

* ``two_way``: a report the room shares reaches the body's system, which answers it: received (the signature checked),
  accepted with its means and expected arrival, en route, on scene, and short messages both ways. The body may also
  offer an incident or ask for support: the offer waits in the room's inbox, nothing enters without an agent.
* ``notify``: the body receives and acknowledges, nothing more.
* ``trial``: the link tried with a simulated partner [SIM] that answers inside the server; never relied upon.
* ``phone``: the phone only (the default).

Sharing is the agent's decision, never automatic, and sends only what the body's data profile allows: the kind, the
place and the time always; the reporter and the photos only with a written reason, recorded. Every message goes as
JSON with the CAP 1.2 document of the report (OS1, scope «Restricted»), signed HMAC-SHA256 with the body's key, over
mutual TLS, with an idempotency key; it is retried every 30 seconds. When the body has not acknowledged after the
agreement's attempts or window (3 in 60 seconds), the share asks the room to call the body: the red bar of the report,
which uses the phone flow of OS20 as it is. The attempts go on.

Hidden by the system administrator (``idea.liaison_exchange``, until the agreements are signed), every body reads as
phone only, the routes are refused, the loop stops and the partners' calls are answered 503; nothing is deleted.
"""

import asyncio
import hashlib
import hmac
import json
import secrets
import ssl
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import structlog
from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.config import get_settings
from app.core.crypto import get_cipher
from app.core.security import Principal
from app.modules.liaison.models import Agreement, Body, Exchange, Inbound, Message, Party, Share
from app.modules.ops.models import Assignment, CasualtyCount, Incident

log = structlog.get_logger()

FIELDS: tuple[str, ...] = (
    "kind",
    "location",
    "time",
    "casualties",
    "means",
    "description",
    "warnings",
    "photos",
    "reporter",
)
ALWAYS: tuple[str, ...] = ("kind", "location", "time")
#: Personal: never sent without a written reason, whatever the agreement says.
PERSONAL: tuple[str, ...] = ("photos", "reporter")
DEFAULT_PROFILE: dict[str, str] = {
    "kind": "send",
    "location": "send",
    "time": "send",
    "casualties": "send",
    "means": "send",
    "description": "send",
    "warnings": "send",
    "photos": "reason",
    "reporter": "never",
}
AUTOMATIC = ("two_way", "notify", "trial")
#: «ء-حماية شريك» (0172): a body inside the platform answers from its members' app; no endpoint, no signature.
APP = "app"
#: The channels whose shares carry short messages both ways.
MESSAGING = ("two_way", "trial", APP)
KEY_CONTEXT = "liaison.agreement.key"
RETRY_S = 30
MAX_ATTEMPTS = 40
TIMEOUT_S = 5.0
CLOCK_SKEW = timedelta(minutes=5)
EXPIRY_WARNING = timedelta(days=30)
SIM_ACCEPT_S = 20
SIM_EN_ROUTE_S = 45
SIM_ETA_MIN = 12
CLOSED_INCIDENT = ("closed", "dissolved")
SHARE_EVENTS = {"share.received", "share.accepted", "share.declined", "share.en_route", "share.on_scene"}
OFFER_EVENTS = {"incident.offered": "incident", "support.requested": "support"}
#: The order of a share's states: an answer never moves it back.
ORDER = {"pending": 0, "received": 1, "accepted": 2, "en_route": 3, "on_scene": 4, "declined": 5}

#: Tests replace the transport of the bodies' endpoints (httpx.MockTransport).
transport: httpx.AsyncBaseTransport | None = None


def _now() -> datetime:
    return datetime.now(UTC)


def channel_of(body: Body) -> str:
    """The body's channel: its agreement's link, else its own app when the body is inside the platform («ء-حماية
    شريك», 0172: the share waits in the server and rings its members), else the phone."""
    if body.channel in AUTOMATIC:
        return body.channel
    return APP if body.mode == "inside" and body.status == "active" else "phone"


def moves(current: str | None, target: str) -> bool:
    """A share's or a request's answer never moves it back: received only first, declined at any step but once."""
    now = current or "pending"
    if target == "received":
        return now == "pending"
    return ORDER.get(target, -1) > ORDER.get(now, 0) or (target == "declined" and now != "declined")


# ---------------------------------------------------------------- the profile and the keys


def profile_of(agreement: Agreement | None) -> dict[str, str]:
    """The agreement's profile over the defaults; the three first fields always sent, the personal ones never without a
    reason."""
    raw = dict(agreement.profile) if agreement is not None and agreement.profile else {}
    out = {f: str(raw.get(f, DEFAULT_PROFILE[f] if agreement is None or not raw else "never")) for f in FIELDS}
    for f in ALWAYS:
        out[f] = "send"
    for f in PERSONAL:
        if out[f] == "send":
            out[f] = "reason"
    return out


def new_secret() -> tuple[str, str]:
    return "eh_" + secrets.token_urlsafe(12).replace("-", "_"), secrets.token_hex(32)


def secret_of(agreement: Agreement) -> str | None:
    if agreement.key_enc is None:
        return None
    return get_cipher().decrypt(agreement.key_enc, context=KEY_CONTEXT)


def sign(secret: str, timestamp: str, raw: bytes) -> str:
    """The signature of a message: HMAC-SHA256 of «timestamp.body» with the body's key."""
    return "sha256=" + hmac.new(bytes.fromhex(secret), timestamp.encode() + b"." + raw, hashlib.sha256).hexdigest()


def signature_valid(secret: str, timestamp: str, raw: bytes, signature: str) -> bool:
    return hmac.compare_digest(sign(secret, timestamp, raw), signature or "")


def headers_for(agreement: Agreement, secret: str, raw: bytes, key: str, now: datetime) -> dict[str, str]:
    timestamp = str(int(now.timestamp()))
    return {
        "Content-Type": "application/json",
        "X-Ehimaya-Key-Id": agreement.key_id or "",
        "X-Ehimaya-Timestamp": timestamp,
        "X-Ehimaya-Signature": sign(secret, timestamp, raw),
        "Idempotency-Key": key,
    }


def _ssl_context() -> ssl.SSLContext | bool:
    settings = get_settings()
    if not settings.liaison_client_cert_file and not settings.liaison_ca_file:
        return True
    context = ssl.create_default_context(cafile=settings.liaison_ca_file)
    if settings.liaison_client_cert_file:
        context.load_cert_chain(settings.liaison_client_cert_file, settings.liaison_client_key_file)
    return context


# ---------------------------------------------------------------- what a share carries


async def _point(session: AsyncSession, incident: Incident) -> tuple[float, float] | None:
    if incident.centroid is None:
        return None
    row = (
        await session.execute(
            select(func.ST_Y(cast(Incident.centroid, Geometry)), func.ST_X(cast(Incident.centroid, Geometry))).where(
                Incident.id == incident.id
            )
        )
    ).one_or_none()
    return None if row is None or row[0] is None else (round(float(row[0]), 5), round(float(row[1]), 5))


async def incident_data(
    session: AsyncSession, incident: Incident, fields: list[str], note: str | None
) -> dict[str, Any]:
    """The report as the body receives it: only the fields given."""
    out: dict[str, Any] = {"ref": str(incident.id), "title": incident.title, "status": incident.status}
    if "kind" in fields:
        out["kind"] = {
            "category": incident.category,
            "classification": incident.classification,
            "priority": incident.severity,
            "level": str(incident.op_level.value if hasattr(incident.op_level, "value") else incident.op_level),
        }
    if "location" in fields:
        point = await _point(session, incident)
        out["location"] = {
            "lat": point[0] if point else None,
            "lon": point[1] if point else None,
            "gouvernorat_code": incident.gouvernorat_code,
            "delegation_id": incident.delegation_id,
        }
    if "time" in fields:
        out["opened_at"] = incident.opened_at.isoformat() if incident.opened_at else None
    if "casualties" in fields:
        count = await session.scalar(select(CasualtyCount).where(CasualtyCount.incident_id == incident.id))
        out["casualties"] = (
            {
                "injured_light": count.injured_light,
                "injured_serious": count.injured_serious,
                "deceased": count.deceased,
                "trapped": count.trapped,
                "rescued": count.rescued,
            }
            if count is not None
            else None
        )
    if "means" in fields:
        rows = (
            await session.execute(
                select(Assignment.kind, Assignment.status, Assignment.en_route_at, Assignment.on_scene_at).where(
                    Assignment.incident_id == incident.id, Assignment.cancelled_at.is_(None)
                )
            )
        ).all()
        out["means"] = [
            {
                "kind": k,
                "status": s,
                "en_route_at": e.isoformat() if e else None,
                "on_scene_at": o.isoformat() if o else None,
            }
            for k, s, e, o in rows
        ]
    if "description" in fields:
        out["description"] = note
    if "warnings" in fields:
        from app.modules.address_warnings import service as address_warnings

        try:
            found = await address_warnings.warnings(session, incident, team=True)
            out["warnings"] = [
                {"category": w.category_name or w.category, "critical": w.critical, "distance_m": w.distance_m}
                for w in found.items
                if not w.personal
            ]
        except Exception:  # the warnings are a help, never a reason not to share
            log.warning("liaison.share_warnings_unreadable", incident_id=str(incident.id), exc_info=True)
            out["warnings"] = []
    if "photos" in fields:
        photo_rows = (
            await session.execute(
                text(
                    "SELECT m.id, m.created_at FROM reports.media m JOIN reports.report r ON r.id = m.report_id "
                    "WHERE r.incident_id = :id AND m.kind = 'photo' ORDER BY m.created_at LIMIT 20"
                ),
                {"id": incident.id},
            )
        ).all()
        # References only: the body asks the room for the pictures under the agreement.
        out["photos"] = [{"id": str(i), "taken_at": t.isoformat() if t else None} for i, t in photo_rows]
    if "reporter" in fields:
        reporter_rows = (
            await session.execute(
                text("SELECT tracking_code, source FROM reports.report WHERE incident_id = :id ORDER BY received_at"),
                {"id": incident.id},
            )
        ).all()
        # The reporters' identity stays with the room; the body calls the room back about a report it names.
        out["reporter"] = [{"tracking_code": c, "source": s} for c, s in reporter_rows]
    return out


def cap_of(incident: Incident, body: Body, data: dict[str, Any], now: datetime) -> str:
    """The CAP 1.2 document of a shared report (OS1), restricted to the body."""
    from app.modules.notify import cap

    loc = data.get("location") or {}
    circles = [(loc["lat"], loc["lon"], 0.5)] if loc.get("lat") is not None else []
    title = incident.title or incident.category
    draft = cap.Draft(
        identifier=f"e-himaya.liaison.{incident.id}.{body.id}.{int(now.timestamp())}",
        msg_type="Alert",
        status="Actual",
        sent=now,
        expires=now + timedelta(hours=12),
        category="Fire" if incident.category == "fire" else "Rescue",
        event_key="other",
        severity="Severe" if (incident.severity or 0) >= 70 else "Moderate",
        urgency="Immediate",
        certainty="Observed",
        response="Monitor",
        headline={"ar": title, "fr": title},
        description={"ar": str(data.get("description") or "")},
        instruction={},
        area=cap.Area(desc={"ar": f"ولاية {incident.gouvernorat_code or ''}".strip()}, circles=circles),
        web_id=str(incident.id),
        scope="Restricted",
        restriction=f"Partner body: {body.name}",
    )
    settings = {
        "sender": get_settings().liaison_sender,
        "sender_name": {"ar": "الديوان الوطني للحماية المدنية", "fr": "Office National de la Protection Civile"},
        "contact": None,
    }
    return cap.render(draft, settings)


def envelope(event: str, key: str, body: Body, now: datetime, data: dict[str, Any]) -> dict[str, Any]:
    """The message: an EDXL-DE like envelope around the event and its content."""
    return {
        "distribution": {
            "id": key,
            "sender": get_settings().liaison_sender,
            "recipient": str(body.id),
            "sent": now.isoformat(),
            "status": "Actual" if channel_of(body) != "trial" else "Exercise",
            "kind": "Report",
        },
        "event": event,
        **data,
    }


# ---------------------------------------------------------------- delivery


async def _agreement(session: AsyncSession, body_id: uuid.UUID) -> Agreement | None:
    return await session.get(Agreement, body_id)


async def queue(
    session: AsyncSession,
    body: Body,
    event: str,
    data: dict[str, Any],
    *,
    key: str,
    incident_id: uuid.UUID | None = None,
    share_id: uuid.UUID | None = None,
    message_id: uuid.UUID | None = None,
    gouvernorat: int | None = None,
    by_name: str | None = None,
) -> Exchange:
    now = _now()
    ex = Exchange(
        body_id=body.id,
        gouvernorat_code=gouvernorat if gouvernorat is not None else body.gouvernorat_code,
        incident_id=incident_id,
        share_id=share_id,
        message_id=message_id,
        direction="out",
        event=event,
        idempotency_key=key,
        payload=envelope(event, key, body, now, data),
        delivery="pending",
        next_attempt_at=now,
        simulated=channel_of(body) == "trial",
        by_name=by_name,
        at=now,
    )
    session.add(ex)
    await session.flush()
    return ex


async def _post(url: str, raw: bytes, headers: dict[str, str]) -> httpx.Response:
    if transport is not None:
        async with httpx.AsyncClient(transport=transport, timeout=TIMEOUT_S) as client:
            return await client.post(url, content=raw, headers=headers)
    async with httpx.AsyncClient(verify=_ssl_context(), timeout=TIMEOUT_S) as client:  # pragma: no cover
        return await client.post(url, content=raw, headers=headers)


async def deliver(session: AsyncSession, ex: Exchange) -> bool:
    """One attempt; True once the body acknowledged it (the trial channel answers at once)."""
    if ex.delivery != "pending" or ex.body_id is None:
        return ex.delivery == "received"
    body = await session.get(Body, ex.body_id)
    now = _now()
    if body is None:
        return False
    if ex.incident_id is not None:
        incident = await session.get(Incident, ex.incident_id)
        if incident is not None and incident.status in CLOSED_INCIDENT and ex.event != "incident.closed":
            ex.delivery, ex.next_attempt_at, ex.error = "stale", None, "incident_closed"
            return False
    ex.attempts += 1
    ok, error = False, None
    if channel_of(body) == "trial":
        ok = True
    elif channel_of(body) == APP:
        # Kept in the server for the body's app: received at once, the members' phones rung.
        ok = True
        if ex.share_id is not None:
            from app.modules.liaison import body_push

            await body_push.notify_request(session, body.id, ex.share_id)
    elif channel_of(body) == "phone":
        error = "phone_only"
    else:
        agreement = await _agreement(session, body.id)
        secret = secret_of(agreement) if agreement is not None else None
        if agreement is None or not agreement.endpoint or secret is None:
            error = "no_endpoint"
        else:
            raw = json.dumps(ex.payload, ensure_ascii=False, separators=(",", ":")).encode()
            try:
                r = await _post(agreement.endpoint, raw, headers_for(agreement, secret, raw, ex.idempotency_key, now))
                answer = r.content
                stamp = r.headers.get("X-Ehimaya-Timestamp", "")
                if r.status_code // 100 != 2:
                    error = f"http_{r.status_code}"
                elif not signature_valid(secret, stamp, answer, r.headers.get("X-Ehimaya-Signature", "")):
                    error = "answer_signature"
                elif not (r.json() or {}).get("received"):
                    error = "not_received"
                else:
                    ok = True
            except (httpx.HTTPError, ssl.SSLError, ValueError) as e:
                error = type(e).__name__[:60]
    if ok:
        ex.delivery, ex.received_at, ex.signature_ok, ex.error, ex.next_attempt_at = "received", now, True, None, None
        await _received(session, ex, now)
    else:
        ex.error = error
        ex.next_attempt_at = now + timedelta(seconds=RETRY_S) if ex.attempts < MAX_ATTEMPTS else None
        if ex.next_attempt_at is None:
            ex.delivery = "stale"
    if ex.share_id is not None and ex.event in ("incident.shared", "incident.notified"):
        share = await session.get(Share, ex.share_id)
        if share is not None:
            share.attempts = ex.attempts
            await _call_bar(session, share, now)
    await session.flush()
    return ok


async def _received(session: AsyncSession, ex: Exchange, now: datetime) -> None:
    if ex.message_id is not None:
        message = await session.get(Message, ex.message_id)
        if message is not None and message.received_at is None:
            message.received_at = now
    if ex.share_id is not None and ex.event in ("incident.shared", "incident.notified"):
        share = await session.get(Share, ex.share_id)
        # The app's share stays pending until a member records its receipt (the server holding it is not the body).
        if share is not None and share.state == "pending" and share.channel != APP:
            share.state, share.received_at, share.updated_at = "received", now, now


async def _call_bar(session: AsyncSession, share: Share, now: datetime) -> None:
    if share.state != "pending" or share.call_bar_at is not None:
        return
    agreement = await _agreement(session, share.body_id)
    window = timedelta(seconds=agreement.receipt_window_s if agreement else 60)
    attempts = agreement.attempts if agreement else 3
    if share.attempts >= attempts or now - share.sent_at >= window:
        share.call_bar_at = now


async def call_now(session: AsyncSession, share: Share, now: datetime) -> bool:
    if share.state != "pending":
        return False
    if share.call_bar_at is not None:
        return True
    agreement = await _agreement(session, share.body_id)
    window = timedelta(seconds=agreement.receipt_window_s if agreement else 60)
    return share.attempts >= (agreement.attempts if agreement else 3) or now - share.sent_at >= window


# ---------------------------------------------------------------- the simulated partner [SIM]


async def _sim_answer(session: AsyncSession, share: Share, event: str, data: dict[str, Any], now: datetime) -> None:
    body = await session.get(Body, share.body_id)
    assert body is not None
    key = f"sim-{share.id}-{event}"
    session.add(
        Exchange(
            body_id=body.id,
            gouvernorat_code=share.gouvernorat_code,
            incident_id=share.incident_id,
            share_id=share.id,
            direction="in",
            event=event,
            idempotency_key=key,
            payload={"event": event, "share": str(share.id), "at": now.isoformat(), "data": data, "simulated": True},
            signature_ok=True,
            delivery="accepted",
            attempts=1,
            received_at=now,
            simulated=True,
            at=now,
        )
    )
    await apply_share_event(session, share, event, data, now)


async def simulate(session: AsyncSession, now: datetime | None = None) -> int:
    """The trial partner answers the shares of the trial channel: accepted, en route, on scene [SIM]."""
    now = now or _now()
    moved = 0
    shares = await session.scalars(
        select(Share).where(
            Share.channel == "trial", Share.state.in_(("received", "accepted", "en_route")), Share.simulated.is_(True)
        )
    )
    for share in shares:
        incident = await session.get(Incident, share.incident_id)
        if incident is None or incident.status in CLOSED_INCIDENT:
            continue
        if (
            share.state == "received"
            and share.received_at
            and now - share.received_at >= timedelta(seconds=SIM_ACCEPT_S)
        ):
            await _sim_answer(
                session, share, "share.accepted", {"means": "[SIM] فريق المداومة", "eta_min": SIM_ETA_MIN}, now
            )
        elif (
            share.state == "accepted"
            and share.accepted_at
            and now - share.accepted_at >= timedelta(seconds=SIM_EN_ROUTE_S - SIM_ACCEPT_S)
        ):
            await _sim_answer(session, share, "share.en_route", {}, now)
        elif share.state == "en_route" and share.eta_at and now >= share.eta_at:
            await _sim_answer(session, share, "share.on_scene", {}, now)
        else:
            continue
        moved += 1
    await session.flush()
    return moved


# ---------------------------------------------------------------- the answers of a body


async def apply_share_event(
    session: AsyncSession, share: Share, event: str, data: dict[str, Any], now: datetime
) -> bool:
    """A body's answer on a share; never moves it back, never after the report closed."""
    incident = await session.get(Incident, share.incident_id)
    if incident is None or incident.status in CLOSED_INCIDENT:
        return False
    target = event.split(".", 1)[1]
    if not moves(share.state, target):
        return False
    if target == "received":
        share.state, share.received_at = "received", now
    else:
        share.received_at = share.received_at or now
        if target == "accepted":
            share.accepted_at = now
            share.means = str(data.get("means") or "")[:200] or None
            eta = data.get("eta_min")
            if isinstance(eta, int) and 0 <= eta <= 1440:
                share.eta_at = now + timedelta(minutes=eta)
        elif target == "en_route":
            share.accepted_at = share.accepted_at or now
            share.en_route_at = now
        elif target == "on_scene":
            share.accepted_at = share.accepted_at or now
            share.en_route_at = share.en_route_at or now
            share.on_scene_at = now
        elif target == "declined":
            share.declined_at = now
            share.declined_reason = str(data.get("reason") or "")[:300] or None
        share.state = target
    share.updated_at = now
    return True


# ---------------------------------------------------------------- the loop


async def tick(session: AsyncSession, now: datetime | None = None) -> int:
    """Deliver what is due, raise the call bars, let the trial partner answer."""
    now = now or _now()
    due = list(
        await session.scalars(
            select(Exchange)
            .where(Exchange.direction == "out", Exchange.delivery == "pending", Exchange.next_attempt_at <= now)
            .order_by(Exchange.next_attempt_at)
            .limit(50)
        )
    )
    for ex in due:
        await deliver(session, ex)
    for share in await session.scalars(select(Share).where(Share.state == "pending", Share.call_bar_at.is_(None))):
        await _call_bar(session, share, now)
    await simulate(session, now)
    await session.flush()
    return len(due)


async def exchange_forever(sessionmaker: async_sessionmaker[AsyncSession], interval_s: float = 5) -> None:
    """Worker loop ``liaison-exchange``: stops with its axis (``idea.liaison_exchange``)."""
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                await tick(session)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("liaison.exchange_failed")
        await asyncio.sleep(interval_s)


# ---------------------------------------------------------------- the partners' calls


class Refused(Exception):
    def __init__(self, code: int, detail: str) -> None:
        self.code, self.detail = code, detail


async def _log_refused(
    session: AsyncSession, body: Body | None, payload: dict[str, Any], key: str, error: str, signature: bool | None
) -> None:
    session.add(
        Exchange(
            body_id=body.id if body else None,
            gouvernorat_code=body.gouvernorat_code if body else None,
            direction="in",
            event=str(payload.get("event") or "unknown.event") if _event_ok(payload.get("event")) else "unknown.event",
            idempotency_key=(key or secrets.token_hex(8))[:120],
            payload=payload if len(json.dumps(payload)) < 20_000 else {"truncated": True},
            signature_ok=signature,
            delivery="refused",
            attempts=1,
            received_at=_now(),
            error=error,
        )
    )
    await session.flush()


def _event_ok(event: object) -> bool:
    return (
        isinstance(event, str)
        and len(event) <= 60
        and event.count(".") == 1
        and event.replace(".", "").replace("_", "").isalpha()
        and event.islower()
    )


async def receive(
    session: AsyncSession, raw: bytes, header: Callable[[str], str | None]
) -> tuple[bytes, dict[str, str]]:
    """A body's call: its key, its signature, its idempotency key, then the event. Answers the signed receipt."""
    key_id = header("X-Ehimaya-Key-Id") or ""
    stamp = header("X-Ehimaya-Timestamp") or ""
    signature = header("X-Ehimaya-Signature") or ""
    idem = (header("Idempotency-Key") or "")[:120]
    try:
        payload = json.loads(raw.decode("utf-8")) if raw else {}
        if not isinstance(payload, dict):
            raise ValueError
    except (ValueError, UnicodeDecodeError):
        payload = {"unreadable": True}
    agreement = await session.scalar(select(Agreement).where(Agreement.key_id == key_id)) if key_id else None
    body = await session.get(Body, agreement.body_id) if agreement is not None else None
    secret = secret_of(agreement) if agreement is not None else None
    if agreement is None or body is None or secret is None:
        await _log_refused(session, None, payload, idem, "unknown_key", None)
        raise Refused(status.HTTP_401_UNAUTHORIZED, "unknown_key")
    if not signature_valid(secret, stamp, raw, signature):
        await _log_refused(session, body, payload, idem, "bad_signature", False)
        raise Refused(status.HTTP_401_UNAUTHORIZED, "bad_signature")
    try:
        at = datetime.fromtimestamp(int(stamp), UTC)
    except ValueError:
        at = datetime.fromtimestamp(0, UTC)
    now = _now()
    if abs(now - at) > CLOCK_SKEW:
        await _log_refused(session, body, payload, idem, "clock_skew", True)
        raise Refused(status.HTTP_401_UNAUTHORIZED, "clock_skew")
    if agreement.key_expires_on is not None and agreement.key_expires_on < now.date():
        await _log_refused(session, body, payload, idem, "key_expired", True)
        raise Refused(status.HTTP_401_UNAUTHORIZED, "key_expired")

    def answer(out: dict[str, Any]) -> tuple[bytes, dict[str, str]]:
        data = json.dumps(out, separators=(",", ":")).encode()
        stamp_out = str(int(now.timestamp()))
        return data, {"X-Ehimaya-Timestamp": stamp_out, "X-Ehimaya-Signature": sign(secret, stamp_out, data)}

    if len(idem) < 4:
        await _log_refused(session, body, payload, idem, "idempotency_key", True)
        raise Refused(status.HTTP_400_BAD_REQUEST, "idempotency_key")
    seen = await session.scalar(
        select(Exchange).where(
            Exchange.direction == "in", Exchange.body_id == body.id, Exchange.idempotency_key == idem
        )
    )
    if seen is not None:
        return answer({"received": True, "id": str(seen.id), "duplicate": True})
    if channel_of(body) != "two_way":
        await _log_refused(session, body, payload, idem, "channel", True)
        raise Refused(status.HTTP_403_FORBIDDEN, "channel")
    event = payload.get("event")
    data = payload.get("data") if isinstance(payload.get("data"), dict) else {}
    assert isinstance(data, dict)
    if not _event_ok(event) or (event not in SHARE_EVENTS and event not in OFFER_EVENTS and event != "message.sent"):
        await _log_refused(session, body, payload, idem, "unknown_event", True)
        raise Refused(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_event")
    assert isinstance(event, str)
    ex = Exchange(
        body_id=body.id,
        gouvernorat_code=body.gouvernorat_code,
        direction="in",
        event=event,
        idempotency_key=idem,
        payload=payload,
        signature_ok=True,
        delivery="accepted",
        attempts=1,
        received_at=now,
        at=now,
    )
    if event in SHARE_EVENTS or event == "message.sent":
        share = None
        try:
            share = await session.get(Share, uuid.UUID(str(payload.get("share"))))
        except ValueError:
            share = None
        if share is None or share.body_id != body.id:
            await _log_refused(session, body, payload, idem, "unknown_share", True)
            raise Refused(status.HTTP_404_NOT_FOUND, "unknown_share")
        ex.share_id, ex.incident_id, ex.gouvernorat_code = share.id, share.incident_id, share.gouvernorat_code
        incident = await session.get(Incident, share.incident_id)
        if incident is None or incident.status in CLOSED_INCIDENT:
            # Kept in the log; the closed report is not changed.
            ex.delivery, ex.error = "stale", "incident_closed"
        elif event == "message.sent":
            text_ = str(data.get("text") or "").strip()[:500]
            if not text_:
                await _log_refused(session, body, payload, idem, "empty_message", True)
                raise Refused(status.HTTP_422_UNPROCESSABLE_CONTENT, "empty_message")
            message = Message(
                share_id=share.id,
                incident_id=share.incident_id,
                gouvernorat_code=share.gouvernorat_code,
                direction="in",
                text=text_,
                by_name=body.name[:200],
                at=now,
                received_at=now,
            )
            session.add(message)
            await session.flush()
            ex.message_id = message.id
        else:
            await apply_share_event(session, share, event, data, now)
        session.add(ex)
        await session.flush()
        return answer({"received": True, "id": str(ex.id)})
    # An offer: it waits in the inbox of the room of the place (the body's own when no place is given).
    session.add(ex)
    await session.flush()
    inbound = await _offer(session, body, ex, OFFER_EVENTS[event], data, payload, now, simulated=False)
    return answer({"received": True, "id": str(ex.id), "offer": str(inbound.id)})


async def _offer(
    session: AsyncSession,
    body: Body,
    ex: Exchange | None,
    kind: str,
    data: dict[str, Any],
    payload: dict[str, Any],
    now: datetime,
    *,
    simulated: bool,
) -> Inbound:
    from app.modules.reports.service import locate_gouvernorat

    lat, lon = data.get("lat"), data.get("lon")
    point = None
    gouvernorat = body.gouvernorat_code
    if isinstance(lat, int | float) and isinstance(lon, int | float) and -90 <= lat <= 90 and -180 <= lon <= 180:
        point = func.ST_SetSRID(func.ST_MakePoint(float(lon), float(lat)), 4326)
        gouvernorat = await locate_gouvernorat(session, float(lat), float(lon)) or gouvernorat
    category = data.get("category")
    inbound = Inbound(
        body_id=body.id,
        gouvernorat_code=gouvernorat,
        exchange_id=ex.id if ex else None,
        kind=kind,
        category=category if isinstance(category, str) and category.isidentifier() and len(category) <= 40 else None,
        title=(str(data.get("title") or "").strip() or "—")[:200].ljust(2, "."),
        description=str(data.get("description") or "")[:2000] or None,
        address=str(data.get("address") or "")[:200] or None,
        location=point,
        their_ref=str(payload.get("ref") or data.get("ref") or "")[:120] or None,
        received_at=now,
        simulated=simulated,
    )
    session.add(inbound)
    if ex is not None:
        ex.gouvernorat_code = gouvernorat
    await session.flush()
    await session.refresh(inbound)  # the place and the defaults come from the database
    return inbound


def expiring(agreement: Agreement | None, today: date | None = None) -> bool:
    if agreement is None or agreement.key_expires_on is None:
        return False
    return agreement.key_expires_on - (today or _now().date()) <= EXPIRY_WARNING


def require_open(incident: Incident) -> None:
    if incident.status in CLOSED_INCIDENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")


def national_keeper(principal: Principal) -> None:
    """The agreements are national: the central room's operations manager keeps them."""
    from app.core.security import Role

    if not principal.is_national or Role.OPS_MANAGER not in principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_only")


async def party_of(session: AsyncSession, incident: Incident, party_id: uuid.UUID) -> tuple[Party, Body]:
    party = await session.get(Party, party_id)
    if party is None or party.incident_id != incident.id or party.removed_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "party_not_found")
    body = await session.get(Body, party.body_id)
    assert body is not None
    return party, body


def short_key(*parts: object) -> str:
    return "-".join(str(p) for p in parts)[:120]
