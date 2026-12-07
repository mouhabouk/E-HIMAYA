"""Internal endpoints of the sign-in codes, never routed by Caddy: the phone sign-in of the apps (phase A,
docs/phase-a/design.md §2.2) and the staff second factor by e-mail or SMS (2026-12-07, ``/internal/auth/staff-code``
below).

``POST /internal/auth/otp-sms``: the Keycloak provider ``ehimaya-phone-otp`` asks the API to send a sign-in code by
SMS through the national SMS provider (in development the ``[SIM]`` gateway notify-sim). Keycloak keeps the code
(hashed) and checks it; the API only renders the text in the user's language and sends it, and never stores it.

Signed like the SMS gateway webhook: ``X-Timestamp`` (unix seconds, at most 5 minutes old) and
``X-Signature: sha256=<hex>`` = HMAC-SHA256(OTP_SMS_SECRET, "<timestamp>.<raw body>"). 404 while OTP_SMS_SECRET is
unset, 401 on a bad signature, 429 beyond the per-number limit, 503 when no SMS provider is configured and 502 when
the provider refused the message.
"""

import hashlib
import hmac
import time
from typing import Annotated, Literal

import structlog
from fastapi import APIRouter, Header, HTTPException, Request, status
from pydantic import BaseModel, Field, ValidationError

from app.core import ratelimit
from app.core.config import get_settings
from app.core.security import Principal, Realm, Role
from app.modules.access import keycloak
from app.modules.features import service as features
from app.modules.notify.providers import get_providers, sms_simulated

log = structlog.get_logger()
router = APIRouter(include_in_schema=False)

SIGNATURE_MAX_AGE_S = 300
MAX_BODY_BYTES = 1024
# Keycloak allows 5 codes per number per hour; one more here so the two limits never disagree by a clock tick.
CODES_PER_NUMBER_PER_HOUR = 6

TEXTS = {
    "ar": "رمز الدخول إلى ء-حماية: {code}. صالح 5 دقائق. لا تعطه لأي شخص.",
    "fr": "Code de connexion e-Himaya : {code}. Valable 5 minutes. Ne le communiquez à personne.",
    "en": "e-Himaya sign-in code: {code}. Valid for 5 minutes. Never share it.",
}


class OtpSmsIn(BaseModel):
    # Tunisian mobile numbers: +216 then 8 digits starting with 2, 3, 4, 5 or 9.
    phone: str = Field(pattern=r"^\+216[23459]\d{7}$")
    code: str = Field(pattern=r"^\d{6}$")
    locale: Literal["ar", "fr", "en"] = "ar"


class OtpSmsOut(BaseModel):
    sent: bool
    # SIMULATION: true while SMS go to notify-sim (development); the app then shows a [SIM] strip.
    simulated: bool


def signature(secret: str, timestamp: str, body: bytes) -> str:
    mac = hmac.new(secret.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
    return f"sha256={mac}"


def _check_signature(timestamp: str | None, presented: str | None, body: bytes) -> None:
    secret = get_settings().otp_sms_secret
    if secret is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if not timestamp or not presented or not timestamp.isdigit():
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_signature")
    if abs(time.time() - int(timestamp)) > SIGNATURE_MAX_AGE_S:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_signature")
    expected = signature(secret.get_secret_value(), timestamp, body)
    if not hmac.compare_digest(expected.encode(), presented.strip().encode()):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_signature")


@router.post("/internal/auth/otp-sms", response_model=OtpSmsOut)
async def otp_sms(
    request: Request,
    x_timestamp: Annotated[str | None, Header(max_length=20)] = None,
    x_signature: Annotated[str | None, Header(max_length=100)] = None,
) -> OtpSmsOut:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "too_large")
    _check_signature(x_timestamp, x_signature, body)
    try:
        message = OtpSmsIn.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_body") from exc

    number_key = hashlib.sha256(message.phone.encode()).hexdigest()[:32]
    verdict = await ratelimit.check(f"otp-sms:{number_key}", CODES_PER_NUMBER_PER_HOUR, 3600)
    if verdict.exceeded:
        log.warning("otp_sms.rate_limited")
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "rate_limited")

    sms = get_providers().sms
    if not sms.configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "sms_unavailable")
    result = await sms.send(message.phone, TEXTS[message.locale].format(code=message.code))
    if not result.ok:
        log.warning("otp_sms.failed", error=result.error)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "sms_failed")
    # Never log the number or the code.
    log.info("otp_sms.sent", locale=message.locale)
    return OtpSmsOut(sent=True, simulated=sms_simulated())


# ---------------------------------------------------------------- staff second factor by a code (Yamen 2026-12-07)
#
# ``POST /internal/auth/staff-code``: the Keycloak providers ``ehimaya-email-code`` and ``ehimaya-sms-code`` (staff
# realm, next to the authenticator app) ask the API to send a member's second-factor code. Signed like otp-sms (same
# secret). Only the account's id comes in: the API reads the e-mail address or the mobile number from Keycloak itself,
# so the endpoint never writes to an address of the caller's choosing. 403 when the system administrator withholds the
# way from the member (catalogue ``sign_in.email_code`` / ``sign_in.sms_code``), 409 without an address, 429 beyond the
# limit, 503 without a directory or a provider, 502 when the provider refused the message.

STAFF_CODE_FEATURES = {"email": "sign_in.email_code", "sms": "sign_in.sms_code"}
STAFF_CODE_SUBJECT = {
    "ar": "رمز الدخول إلى ء-حماية",
    "fr": "Code de connexion e-Himaya",
    "en": "e-Himaya sign-in code",
}
STAFF_CODE_EMAIL = {
    "ar": "رمز الدخول إلى ء-حماية: {code}\nصالح 5 دقائق. لا تعطه لأي شخص.\n"
    "إذا لم تطلب هذا الرمز فأعلم مدير النظام: كلمة السر الخاصة بحسابك قد تكون معروفة لغيرك.",
    "fr": "Code de connexion e-Himaya : {code}\nValable 5 minutes. Ne le communiquez à personne.\n"
    "Si vous n'avez pas demandé ce code, prévenez l'administrateur : votre mot de passe est peut-être connu.",
    "en": "e-Himaya sign-in code: {code}\nValid for 5 minutes. Never share it.\n"
    "If you did not ask for this code, tell the administrator: your password may be known to someone else.",
}


class StaffCodeIn(BaseModel):
    user_id: str = Field(pattern=r"^[A-Za-z0-9-]{1,64}$")
    channel: Literal["email", "sms"]
    code: str = Field(pattern=r"^\d{6}$")
    locale: Literal["ar", "fr", "en"] = "ar"


class StaffCodeOut(BaseModel):
    sent: bool
    # SIMULATION: true while the message goes to a development gateway (mailpit, notify-sim): the page shows [SIM].
    simulated: bool = False
    # The masked address, shown on the sign-in page.
    to: str | None = None


def mask_email(address: str) -> str:
    local, _, domain = address.partition("@")
    host, dot, tld = domain.rpartition(".")
    return f"{local[:1]}***@{host[:1]}***{dot}{tld}" if host else f"{local[:1]}***@{domain[:1]}***"


def mask_phone(number: str) -> str:
    return f"{number[:4]} ** *** {number[-3:]}"


def email_simulated() -> bool:
    """SIMULATION: true when e-mail goes to the development mailbox mailpit."""
    return get_settings().smtp_host == "mailpit"


@router.post("/internal/auth/staff-code", response_model=StaffCodeOut)
async def staff_code(
    request: Request,
    x_timestamp: Annotated[str | None, Header(max_length=20)] = None,
    x_signature: Annotated[str | None, Header(max_length=100)] = None,
) -> StaffCodeOut:
    body = await request.body()
    if len(body) > MAX_BODY_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "too_large")
    _check_signature(x_timestamp, x_signature, body)
    try:
        message = StaffCodeIn.model_validate_json(body)
    except ValidationError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_body") from exc

    directory = keycloak.get_directory()
    if directory is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "directory_unavailable")
    try:
        account = await directory.get_account(message.user_id)
    except keycloak.DirectoryError as exc:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "directory_unavailable") from exc
    if account is None or not account.enabled:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_address")

    roles = frozenset(r for r in Role if r.value in account.roles)
    principal = Principal(
        subject=account.id,
        realm=Realm.STAFF,
        roles=roles,
        gouvernorat_code=None if account.scope_level == "national" else account.gouvernorat_code,
    )
    if await features.as_for(principal, STAFF_CODE_FEATURES[message.channel]) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)

    address = account.email if message.channel == "email" else account.phone_number
    if not address:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_address")
    providers = get_providers()
    channel = providers.email if message.channel == "email" else providers.sms
    if not channel.configured:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, f"{message.channel}_unavailable")
    account_key = hashlib.sha256(account.id.encode()).hexdigest()[:32]
    verdict = await ratelimit.check(f"staff-code:{message.channel}:{account_key}", CODES_PER_NUMBER_PER_HOUR, 3600)
    if verdict.exceeded:
        log.warning("staff_code.rate_limited", channel=message.channel)
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "rate_limited")

    if message.channel == "email":
        text = STAFF_CODE_EMAIL[message.locale].format(code=message.code)
        result = await providers.email.send(address, STAFF_CODE_SUBJECT[message.locale], text)
        simulated, masked = email_simulated(), mask_email(address)
    else:
        result = await providers.sms.send(address, TEXTS[message.locale].format(code=message.code))
        simulated, masked = sms_simulated(), mask_phone(address)
    if not result.ok:
        log.warning("staff_code.failed", channel=message.channel, error=result.error)
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"{message.channel}_failed")
    # Never log the address or the code.
    log.info("staff_code.sent", channel=message.channel, locale=message.locale)
    return StaffCodeOut(sent=True, simulated=simulated, to=masked)
