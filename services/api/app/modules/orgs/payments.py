"""Online payment of the early-warning cameras' requests (Yamen 2026-11-15, docs/guides/early-warning-cameras.md §2ج).

The institution fills the electronic form in its app; the API prices it (``cameras.quote``), opens a payment at the
provider and gives the app the provider's checkout page. The payer comes back to ``/api/v1/payments/return/{id}``,
and the provider may call ``/api/v1/payments/notify/{id}``: neither is trusted. Both only make the API ask the
provider for the payment's state (server to server, with the merchant's credentials); a paid payment then settles
the request: its codes go out at once, or the request waits for an issuer when it holds more than
``orgs.camera_auto_issue_max`` devices.

Providers (``PAYMENT_PROVIDER``):

* ``clictopay``: the card gateway of the Société Monétique Tunisie (``register.do`` then
  ``getOrderStatusExtended.do``; amounts in millimes, currency 788).
* ``konnect``: Konnect Network (``payments/init-payment`` then ``payments/{ref}``; cards, e-DINAR, wallets).
* ``sim``: SIMULATION. The checkout page is served by the API itself and says so in amber; refused in production.
* ``none``: no online form, written letters only.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Literal, Protocol

import httpx
import structlog
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import Settings, get_settings
from app.modules.audit import service as audit
from app.modules.notify import outbox
from app.modules.orgs import cameras
from app.modules.orgs.models import CameraPayment, CameraRequest, Member, Organization
from app.modules.settings import service as settings_service

log = structlog.get_logger()

Outcome = Literal["paid", "failed", "pending"]
ACTOR = "system:online-payment"
CREATED, PAID, FAILED, CANCELLED = "created", "paid", "failed", "cancelled"
REFUND_DUE, REFUNDED = "refund_due", "refunded"
# A payment cancelled here (the request withdrawn, or never paid in time) may still be paid at the provider: it is
# still asked, and a late payment is recorded as due back, never lost.
OPEN = (CREATED, CANCELLED)
TIMEOUT = httpx.Timeout(15)


@dataclass(frozen=True, slots=True)
class Checkout:
    provider_ref: str
    url: str


class Provider(Protocol):
    name: str

    async def start(self, payment: CameraPayment, description: str, return_url: str, notify_url: str) -> Checkout: ...

    async def outcome(self, payment: CameraPayment) -> Outcome: ...


class SimProvider:
    """SIMULATION: the API's own checkout page (amber [SIM]); the page's buttons settle the payment directly."""

    name = "sim"

    def __init__(self, settings: Settings) -> None:
        self._base = settings.api_public_url

    async def start(self, payment: CameraPayment, description: str, return_url: str, notify_url: str) -> Checkout:
        return Checkout(f"SIM-{payment.id.hex[:12].upper()}", f"{self._base}/api/v1/payments/sim/{payment.id}")

    async def outcome(self, payment: CameraPayment) -> Outcome:
        return "pending"


class ClicToPayProvider:
    """SMT ClicToPay REST (``register.do`` / ``getOrderStatusExtended.do``); order status 2 = paid, 6 = declined."""

    name = "clictopay"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not (settings.clictopay_user and settings.clictopay_password):
            raise RuntimeError("CLICTOPAY_USER and CLICTOPAY_PASSWORD are required")
        self._url = settings.clictopay_url
        self._auth = {"userName": settings.clictopay_user, "password": settings.clictopay_password.get_secret_value()}
        self._client = client

    async def _call(self, method: str, params: dict[str, str]) -> dict[str, object]:
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            response = await http.post(f"{self._url}/{method}", data={**self._auth, **params})
        response.raise_for_status()
        body = response.json()
        if not isinstance(body, dict):
            raise RuntimeError("clictopay: unexpected answer")
        return body

    async def start(self, payment: CameraPayment, description: str, return_url: str, notify_url: str) -> Checkout:
        body = await self._call(
            "register.do",
            {
                "orderNumber": payment.id.hex[:32],
                "amount": str(payment.amount_millimes),
                "currency": "788",
                "returnUrl": return_url,
                "failUrl": return_url,
                "description": description[:99],
                "language": "fr",
            },
        )
        if str(body.get("errorCode", "0")) not in ("0", ""):
            log.warning("payment.clictopay_refused", code=body.get("errorCode"))
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "payment_provider_refused")
        return Checkout(str(body["orderId"]), str(body["formUrl"]))

    async def outcome(self, payment: CameraPayment) -> Outcome:
        body = await self._call("getOrderStatusExtended.do", {"orderId": payment.provider_ref or ""})
        state = body.get("orderStatus", body.get("OrderStatus"))
        amount = body.get("amount", body.get("Amount"))
        if str(state) == "2":
            if amount is not None and int(str(amount)) != payment.amount_millimes:
                log.error("payment.amount_mismatch", payment=str(payment.id))
                return "failed"
            return "paid"
        return "failed" if str(state) in ("3", "4", "6") else "pending"


class KonnectProvider:
    """Konnect Network (``payments/init-payment`` / ``payments/{paymentRef}``); status ``completed`` = paid."""

    name = "konnect"

    def __init__(self, settings: Settings, client: httpx.AsyncClient | None = None) -> None:
        if not (settings.konnect_api_key and settings.konnect_wallet_id):
            raise RuntimeError("KONNECT_API_KEY and KONNECT_WALLET_ID are required")
        self._url = settings.konnect_url
        self._headers = {"x-api-key": settings.konnect_api_key.get_secret_value()}
        self._wallet = settings.konnect_wallet_id
        self._client = client

    async def start(self, payment: CameraPayment, description: str, return_url: str, notify_url: str) -> Checkout:
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            response = await http.post(
                f"{self._url}/payments/init-payment",
                headers=self._headers,
                json={
                    "receiverWalletId": self._wallet,
                    "token": "TND",
                    "amount": payment.amount_millimes,
                    "type": "immediate",
                    "description": description[:280],
                    "acceptedPaymentMethods": ["bank_card", "e-DINAR", "wallet"],
                    "lifespan": 60,
                    "checkoutForm": False,
                    "addPaymentFeesToAmount": False,
                    "orderId": str(payment.id),
                    "webhook": notify_url,
                    "successUrl": return_url,
                    "failUrl": return_url,
                    "theme": "light",
                },
            )
        if response.status_code >= 400:
            log.warning("payment.konnect_refused", status=response.status_code)
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "payment_provider_refused")
        body = response.json()
        return Checkout(str(body["paymentRef"]), str(body["payUrl"]))

    async def outcome(self, payment: CameraPayment) -> Outcome:
        async with self._client or httpx.AsyncClient(timeout=TIMEOUT) as http:
            response = await http.get(f"{self._url}/payments/{payment.provider_ref}", headers=self._headers)
        response.raise_for_status()
        found = response.json().get("payment") or {}
        if found.get("status") == "completed":
            if int(found.get("amount", payment.amount_millimes)) != payment.amount_millimes:
                log.error("payment.amount_mismatch", payment=str(payment.id))
                return "failed"
            return "paid"
        return "failed" if found.get("status") in ("failed", "expired", "cancelled") else "pending"


def provider(settings: Settings | None = None) -> Provider | None:
    settings = settings or get_settings()
    match settings.payment_provider:
        case "sim":
            return SimProvider(settings)
        case "clictopay":
            return ClicToPayProvider(settings)
        case "konnect":
            return KonnectProvider(settings)
        case _:
            return None


def available() -> bool:
    return get_settings().payment_provider != "none"


# ---------------------------------------------------------------- the steps


async def open_payment(
    session: AsyncSession, org: Organization, request: CameraRequest, user_id: uuid.UUID
) -> CameraPayment:
    """A new payment of the request's amount at the provider; the app opens its ``checkout_url``."""
    chosen = provider()
    if chosen is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "online_payment_off")
    if request.state != cameras.AWAITING_PAYMENT or not request.amount_millimes:
        raise HTTPException(status.HTTP_409_CONFLICT, f"request_{request.state}")
    payment = CameraPayment(
        org_id=org.id,
        request_id=request.id,
        provider=chosen.name,
        amount_millimes=request.amount_millimes,
        state=CREATED,
        created_by=user_id,
    )
    session.add(payment)
    await session.flush()
    base = get_settings().api_public_url
    checkout = await chosen.start(
        payment,
        f"e-Himaya - {org.name} - {cameras.devices(request.lines)} camera(s)",
        f"{base}/api/v1/payments/return/{payment.id}",
        f"{base}/api/v1/payments/notify/{payment.id}",
    )
    payment.provider_ref, payment.checkout_url = checkout.provider_ref, checkout.url
    await session.flush()
    return payment


async def check(session: AsyncSession, payment: CameraPayment) -> CameraPayment:
    """Ask the provider, then settle. A provider that does not answer leaves the payment as it was."""
    if payment.state not in OPEN:
        return payment
    chosen = provider()
    if chosen is None or chosen.name != payment.provider:
        return payment
    try:
        result = await chosen.outcome(payment)
    except (httpx.HTTPError, ValueError, KeyError) as exc:
        log.warning("payment.check_failed", payment=str(payment.id), error=type(exc).__name__)
        return payment
    if result != "pending":
        await settle(session, payment, result)
    return payment


async def settle(session: AsyncSession, payment: CameraPayment, result: Outcome) -> None:
    """The provider's answer: a paid payment issues the codes (or hands the request to an issuer)."""
    if payment.state not in OPEN or result == "pending":
        return
    now = datetime.now(UTC)
    if result == FAILED:
        if payment.state == CREATED:
            payment.state, payment.updated_at = FAILED, now
        return
    payment.updated_at = now
    if payment.state == CANCELLED:  # paid at the provider after the cancel here: the money goes back
        payment.state, payment.paid_at = REFUND_DUE, now
        log.warning("payment.paid_after_cancel", payment=str(payment.id))
        return
    payment.state, payment.paid_at = PAID, now
    request = await session.scalar(
        select(CameraRequest).where(CameraRequest.id == payment.request_id).with_for_update()
    )
    org = await session.get(Organization, payment.org_id)
    if request is None or org is None:  # pragma: no cover - cascades
        return
    request.payment_ref = f"{payment.provider}:{payment.provider_ref}"[:60]
    if request.state != cameras.AWAITING_PAYMENT:  # cancelled meanwhile: the money goes back
        payment.state = REFUND_DUE
        log.warning("payment.paid_after_cancel", payment=str(payment.id))
        return
    limit = await settings_service.threshold(session, "orgs.camera_auto_issue_max")
    if cameras.devices(request.lines) <= limit:
        submitter = await session.get(Member, (org.id, request.submitted_by))
        address = cameras.contact_address(org, submitter.email if submitter else None)
        if address is not None:
            issued = await cameras.approve(session, org, request, ACTOR, request.payment_ref, address)
            await audit.record(
                session,
                actor=ACTOR,
                action="camera_request.approve",
                target=f"org:{org.id}",
                details={"request": str(request.id), "licenses": [str(lic.id) for lic, _ in issued], "online": True},
            )
            return
    request.state = cameras.PENDING  # paid, waiting for an issuer
    await cameras.tell(
        session,
        org.id,
        "camera_request",
        {"request_id": str(request.id), "state": cameras.PENDING},
        outbox.localized(
            "ء-حماية: وصل الدفع",
            "e-Himaya : paiement reçu",
            "e-Himaya: payment received",
        ),
        outbox.localized(
            "وصل دفعكم. يراجع الطلبَ المكلَّف بالإصدار ثم تصلكم الرموز بالبريد.",
            "Paiement reçu. La demande est examinée, puis les codes vous parviennent par e-mail.",
            "Payment received. The request is reviewed, then the codes are e-mailed.",
        ),
    )
