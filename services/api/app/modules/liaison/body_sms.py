"""«ء-حماية شريك»: a body member answers a request by short SMS when there is no internet (Yamen 2026-12-06).

The app opens the SMS app with a ready message to the platform's number (the same as the citizens' ``EH1`` reports,
the crews' ``EH2`` steps and the volunteers' ``EH3`` answers) and the member presses Send; the gateway posts it to
``POST /internal/sms/inbound``:

``EH4 <member> <request> <code> <eta> <unix time> <signature>``

* ``member``: the body account (32 hex digits, a UUID without dashes); ``request``: the share or the offer asked of
  the body (the same id as ``POST /body/requests/{request_id}/answer``);
* ``code``: one letter per step, the short codes of the idea: ``R`` received, ``A`` accepted, ``E`` en route,
  ``S`` on scene, ``D`` declined;
* ``eta``: minutes to arrive for ``A`` (0 to 1440), ``0`` otherwise;
* ``signature``: the first 16 hex digits of HMAC-SHA256(the member's key, ``EH4|member|request|code|eta|time``).
  The key is the member's own (``POST /api/v1/staff/body/sms-key``), encrypted at rest on both sides.

A message is applied as the app's answer would be (``body_requests.answer``: the same steps, the same refusals, the
same push and record). A wrong signature, a message older than 12 hours, not newer than the last one applied (a
replay), a member no longer active, or ``partner_body_requests.sms`` withheld is ignored, never an error the gateway
would retry.
"""

import hashlib
import hmac
import re
import secrets
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Literal

import structlog
from fastapi import HTTPException
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, Realm, Role
from app.modules.features import service as features
from app.modules.liaison import body_requests, schemas
from app.modules.liaison.models import Body, BodyAccount

log = structlog.get_logger()

FEATURE = "partner_body_requests.sms"
PREFIX = "EH4"
CODES: dict[str, schemas.AnswerState] = {
    "R": "received",
    "A": "accepted",
    "E": "en_route",
    "S": "on_scene",
    "D": "declined",
}
# A short SMS carries no reason: the room reads this one and asks the body in a message if it needs more.
SMS_REASON = "رفض برسالة قصيرة دون إنترنت"
_BODY = re.compile(
    r"^\s*EH4\s+(?P<member>[0-9a-f]{32})\s+(?P<request>[0-9a-f]{32})\s+(?P<code>[RAESD])\s+"
    r"(?P<eta>\d{1,4})\s+(?P<ts>\d{9,11})\s+(?P<sig>[0-9a-f]{16})\s*$",
    re.IGNORECASE,
)
MAX_AGE = timedelta(hours=12)
CLOCK_SKEW = timedelta(minutes=5)


@dataclass(frozen=True)
class BodySms:
    member_id: uuid.UUID
    request_id: uuid.UUID
    state: schemas.AnswerState
    eta: int
    at: datetime
    signed: str
    signature: str


@dataclass(frozen=True)
class Outcome:
    status: Literal["applied", "ignored"]
    reason: str | None = None


def is_body_sms(text: str) -> bool:
    return (text or "").lstrip()[:4].upper() == f"{PREFIX} "


def parse(text: str) -> BodySms | None:
    m = _BODY.match(text or "")
    if m is None:
        return None
    member, request = m["member"].lower(), m["request"].lower()
    code = m["code"].upper()
    signed = "|".join((PREFIX, member, request, code, m["eta"], m["ts"]))
    return BodySms(
        member_id=uuid.UUID(member),
        request_id=uuid.UUID(request),
        state=CODES[code],
        eta=int(m["eta"]),
        at=datetime.fromtimestamp(int(m["ts"]), UTC),
        signed=signed,
        signature=m["sig"].lower(),
    )


def sign(key: str, signed: str) -> str:
    return hmac.new(key.encode(), signed.encode(), hashlib.sha256).hexdigest()[:16]


def new_key() -> str:
    return secrets.token_hex(16)


def principal_of(account: BodyAccount) -> Principal:
    """The member as the app's token would name it, for the record and the administrator's rules."""
    return Principal(
        subject=account.account_id or "",
        realm=Realm.STAFF,
        roles=frozenset({Role.PARTNER_BODY}),
        gouvernorat_code=account.gouvernorat_code,
    )


async def receive(session: AsyncSession, text: str, now: datetime | None = None) -> Outcome:
    """Applies a signed EH4 message in the caller's (system) session; the caller commits."""
    message = parse(text)
    if message is None:
        return Outcome("ignored", "not_a_body_message")
    now = now or datetime.now(UTC)
    account = await session.get(BodyAccount, message.member_id, with_for_update=True)
    if account is None or account.sms_key is None or account.account_id is None:
        return Outcome("ignored", "unknown_member")
    if not hmac.compare_digest(sign(account.sms_key, message.signed), message.signature):
        log.warning("body_sms.bad_signature")
        return Outcome("ignored", "invalid_signature")
    if message.at > now + CLOCK_SKEW or now - message.at > MAX_AGE:
        return Outcome("ignored", "too_old")
    if account.sms_last_at is not None and message.at <= account.sms_last_at:
        return Outcome("ignored", "replayed")
    body = await session.get(Body, account.body_id)
    if account.status != "active" or body is None or body.status != "active" or body.mode != "inside":
        return Outcome("ignored", "body_account_inactive")
    principal = principal_of(account)
    if await features.withheld(principal, FEATURE):
        return Outcome("ignored", "feature_hidden")
    data = body_requests.BodyAnswerIn(
        state=message.state,
        eta_min=message.eta if message.state == "accepted" and message.eta else None,
        reason=SMS_REASON if message.state == "declined" else None,
    )
    try:
        async with session.begin_nested():
            await body_requests.answer(session, principal, account, body, message.request_id, data, via="sms")
    except HTTPException as exc:
        return Outcome("ignored", str(exc.detail))
    account.sms_last_at = message.at
    return Outcome("applied")
