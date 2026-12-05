"""Early-warning cameras of the institutions: the trial, the written request, the activation codes (Yamen 2026-11-14,
docs/guides/early-warning-cameras.md).

* **Bridge and trial** (Yamen 2026-11-15). The cameras need the institution's bridge, which is paid: the first purchase
  carries it (``orgs.camera_prices.bridge_tnd``, once), alone or with licences. Once the bridge is paid, the
  institution adds its first thermal camera from its app (serial number and a name): it warns free for
  ``orgs.camera_trial_months`` (3). The form says so and the owner accepts these terms before paying. One trial per
  institution, held by its tax or RNE identifier (not by the app or
  the account), so removing the app, the account or the institution and starting again gets no second one; and one
  trial per device (its serial number), whatever the institution.
* **Request.** After (or before) the trial, the owner asks for codes from the app, in one of two ways:

  - **Electronic form, paid online** (Yamen 2026-11-15): lines of a number of devices and a number of months (their
    serial numbers are optional), the price computed from the price list ``orgs.camera_prices``, and the payment at the
    provider (``app.modules.orgs.payments``). Once the provider confirms the payment, the codes go out at once, or
    wait for an issuer when the request holds more than ``orgs.camera_auto_issue_max`` devices.
  - **Formal letter**: its reference and date and the same lines; the letter goes on paper and is paid at the office.
* **Approval and codes.** The administrative role the system administrator chose (``orgs.license_issuers``)
  approves the request once paid (the receipt's number is recorded) or rejects it with a reason. On approval the
  system generates one code per line and mails them to the institution; only a blind index and the last four
  characters are kept. A code is used once, by that institution, within ``orgs.camera_code_days`` (7).
* **Activation.** The owner enters the code in the app: the licence's ``seats`` devices warn for its months from that
  day, its listed serial numbers first, then the institution's other cameras in the order they were added (a camera
  still in its trial takes a seat last). A camera warns while it is in its trial or holds a seat; otherwise it is
  «not activated»: its alarms are stored (the bridge's events, the frames) and alert no one. The issuing role can
  revoke a licence with a reason.
* **Bridge offline** (Yamen 2026-11-15). When a bridge of an activated camera sends no heartbeat for
  ``orgs.bridge_offline_minutes`` (15), or says it is being stopped (the computer shut down, the service stopped), the
  institution's administrators and safety officers get a notice and the institution an e-mail, once, and again when it
  answers. The notice says so explicitly: the bridge is inside the institution and under its responsibility, the
  cameras do not warn meanwhile, and the Civil Protection, a partner of the warning and not an insurer, is not told.
* **Reminders.** 7 days and 1 day before the end of a trial or a licence, the institution's administrators and safety
  officers get a notice in the app and the institution an e-mail; when the alerts stop, a last notice says so.

A device the Civil Protection registered itself (``origin = staff``) is outside this scheme and always warns.
"""

import asyncio
import calendar
import secrets
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from fastapi import HTTPException, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.crypto import get_cipher
from app.core.db import as_system
from app.modules.notify import outbox
from app.modules.orgs.domain import OrgRole
from app.modules.orgs.models import CameraLicense, CameraPayment, CameraRequest, CameraTrial, Member, Organization
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service
from app.modules.streams.models import LiveStream

log = structlog.get_logger()

ORG, STAFF = "org", "staff"
ISSUED, ACTIVE, ENDED, REVOKED, LAPSED = "issued", "active", "ended", "revoked", "lapsed"
PENDING, APPROVED, REJECTED, WITHDRAWN = "pending", "approved", "rejected", "withdrawn"
AWAITING_PAYMENT, CANCELLED = "awaiting_payment", "cancelled"
LETTER, ONLINE = "letter", "online"
OPEN_STREAM = ("pending", "live")
# No 0/O, 1/I/L: the code is typed from an e-mail.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_GROUPS, GROUP_LEN = 4, 4
CODE_CONTEXT = "org.camera_license.code"
REMIND_DAYS = (7, 1)  # days before the end
INTERVAL_S = 600
BRIDGE_INTERVAL_S = 60
SILENT, STOPPED = "silent", "stopped"
UNPAID_AFTER = timedelta(days=1)
ACTOR = "system:camera-licenses"


# ---------------------------------------------------------------- codes


def new_code() -> str:
    """``EH-XXXX-XXXX-XXXX-XXXX``: 16 characters from 31, about 79 bits."""
    groups = ["".join(secrets.choice(ALPHABET) for _ in range(GROUP_LEN)) for _ in range(CODE_GROUPS)]
    return "EH-" + "-".join(groups)


def normalize_code(raw: str) -> str:
    cleaned = "".join(ch for ch in raw.upper() if ch.isalnum())
    return cleaned.removeprefix("EH")


def code_hash(raw: str) -> bytes:
    return get_cipher().blind_index(normalize_code(raw), context=CODE_CONTEXT)


def normalize_serial(raw: str) -> str:
    return raw.strip().upper()


# ---------------------------------------------------------------- state of a camera


def warns(stream: LiveStream, now: datetime | None = None) -> bool:
    """Whether a confirmed fire of this camera alerts anyone: always for a device the Civil Protection registered;
    for one the institution added, only while it is in its trial or in an active licence."""
    if stream.origin != ORG:
        return True
    now = now or datetime.now(UTC)
    return stream.active_until is not None and stream.active_until > now


@dataclass(frozen=True, slots=True)
class CameraState:
    state: str  # active | trial | inactive | cp
    until: datetime | None
    licence_id: uuid.UUID | None


def assign(
    streams: Iterable[LiveStream], trial: CameraTrial | None, licences: Iterable[CameraLicense], now: datetime
) -> dict[uuid.UUID, CameraState]:
    """The state of each of an institution's cameras. A licence's listed serial numbers take its seats first; its other
    seats go to the institution's remaining cameras in the order they were added, a camera still in its trial last
    (it keeps the later of its trial's end and its seat's)."""
    live = sorted(
        (lic for lic in licences if lic.state == ACTIVE and lic.ends_at is not None and lic.ends_at > now),
        key=lambda lic: lic.ends_at or now,
        reverse=True,
    )
    unnamed = {lic.id: max(0, lic.seats - len(lic.serials)) for lic in live}
    out: dict[uuid.UUID, CameraState] = {}
    own = sorted((s for s in streams if s.origin == ORG), key=lambda s: s.created_at or now)
    for stream in streams:
        if stream.origin != ORG:
            out[stream.id] = CameraState("cp", None, None)

    def in_trial(stream: LiveStream) -> bool:
        return trial is not None and trial.stream_id == stream.id and trial.ends_at > now

    for stream in own:
        serial = normalize_serial(stream.serial_number or "")
        named = next((lic for lic in live if serial in lic.serials), None)
        if named is not None:
            out[stream.id] = CameraState("active", named.ends_at, named.id)
    for stream in sorted(own, key=in_trial):  # cameras out of their trial take the free seats first
        if stream.id in out:
            continue
        seat = next((lic for lic in live if unnamed[lic.id] > 0), None)
        if seat is not None:
            unnamed[seat.id] -= 1
            until = seat.ends_at
            if in_trial(stream) and trial is not None and until is not None:
                until = max(until, trial.ends_at)
            out[stream.id] = CameraState("active", until, seat.id)
        elif in_trial(stream) and trial is not None:
            out[stream.id] = CameraState("trial", trial.ends_at, None)
        else:
            out[stream.id] = CameraState("inactive", stream.active_until, None)
    return out


def free_seats(licences: Iterable[CameraLicense], states: dict[uuid.UUID, CameraState], now: datetime) -> int:
    """Seats of the active licences that no camera holds yet and no listed serial number reserves."""
    live = [lic for lic in licences if lic.state == ACTIVE and lic.ends_at is not None and lic.ends_at > now]
    held: dict[uuid.UUID, int] = {}
    for state in states.values():
        if state.licence_id is not None:
            held[state.licence_id] = held.get(state.licence_id, 0) + 1
    return sum(max(0, lic.seats - max(len(lic.serials), held.get(lic.id, 0))) for lic in live)


async def _org_state(
    session: AsyncSession, org_id: uuid.UUID, now: datetime, lock: bool = False
) -> tuple[list[LiveStream], CameraTrial | None, list[CameraLicense], dict[uuid.UUID, CameraState]]:
    query = select(LiveStream).where(
        LiveStream.org_id == org_id, LiveStream.origin == ORG, LiveStream.status.in_(OPEN_STREAM)
    )
    async with as_system(session):
        streams = list(await session.scalars(query.with_for_update() if lock else query))
    trial = await session.scalar(select(CameraTrial).where(CameraTrial.org_id == org_id))
    licences = list(
        await session.scalars(
            select(CameraLicense).where(CameraLicense.org_id == org_id, CameraLicense.state == ACTIVE)
        )
    )
    return streams, trial, licences, assign(streams, trial, licences, now)


async def recompute(session: AsyncSession, org_id: uuid.UUID, now: datetime | None = None) -> list[LiveStream]:
    """Set ``active_until`` of every open camera the institution added, from its trial and its active licences."""
    now = now or datetime.now(UTC)
    streams, _, _, states = await _org_state(session, org_id, now, lock=True)
    # The streams are the room's rows: written, and flushed, in the system's scope (RLS).
    async with as_system(session):
        for stream in streams:
            state = states[stream.id]
            stream.active_until = state.until if state.state in ("active", "trial") else None
        await session.flush()
    return streams


# ---------------------------------------------------------------- the institution's steps


async def trial_of(session: AsyncSession, org: Organization) -> CameraTrial | None:
    return await session.scalar(
        select(CameraTrial).where(
            CameraTrial.identifier_type == org.identifier_type, CameraTrial.identifier == org.identifier
        )
    )


def bridge_paid_clause() -> Any:
    """A request whose bridge is paid: an online one once its payment arrived (pending an issuer, or approved), a
    letter once approved (paid at the office)."""
    return CameraRequest.bridge.is_(True) & (
        ((CameraRequest.channel == ONLINE) & CameraRequest.state.in_((PENDING, APPROVED)))
        | ((CameraRequest.channel == LETTER) & (CameraRequest.state == APPROVED))
    )


async def bridge_paid(session: AsyncSession, org: Organization) -> bool:
    """The institution paid for its bridge (its first purchase)."""
    found = await session.scalar(
        select(CameraRequest.id).where(CameraRequest.org_id == org.id, bridge_paid_clause()).limit(1)
    )
    return found is not None


async def needs_bridge(session: AsyncSession, org: Organization) -> bool:
    """A new request carries the bridge while no paid one does, nor any letter still waiting (paid at the office)."""
    found = await session.scalar(
        select(CameraRequest.id)
        .where(
            CameraRequest.org_id == org.id,
            bridge_paid_clause()
            | (CameraRequest.bridge.is_(True) & (CameraRequest.channel == LETTER) & (CameraRequest.state == PENDING)),
        )
        .limit(1)
    )
    return found is None


async def admit_camera(session: AsyncSession, org: Organization, serial: str, now: datetime) -> CameraTrial | None:
    """Check that the institution may add this device: its first camera, once the bridge is paid, opens the trial
    (returned, to be tied to the stream once created); any other needs an active licence listing its serial number or
    a free seat."""
    _, _, licences, states = await _org_state(session, org.id, now)
    if any(serial in lic.serials for lic in licences) or free_seats(licences, states, now) > 0:
        return None
    if await trial_of(session, org) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "camera_not_licensed")
    if not await bridge_paid(session, org):
        raise HTTPException(status.HTTP_409_CONFLICT, "bridge_not_paid")
    # One trial per device too: a device already tried by any institution (or a re-created one) gets none.
    async with as_system(session):
        tried = await session.scalar(
            select(CameraTrial.id).where(func.upper(CameraTrial.serial_number) == serial).limit(1)
        )
    if tried is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "camera_trial_used")
    months = await settings_service.threshold(session, "orgs.camera_trial_months")
    trial = CameraTrial(
        identifier_type=org.identifier_type,
        identifier=org.identifier,
        org_id=org.id,
        serial_number=serial,
        started_at=now,
        ends_at=add_months(now, months),
    )
    session.add(trial)
    return trial


def clean_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Upper-case serial numbers, no device twice in one request, a count of at least its serial numbers."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for line in lines:
        serials = [normalize_serial(s) for s in line.get("serials") or []]
        for serial in serials:
            if serial in seen:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "duplicate_serial")
            seen.add(serial)
        count = int(line.get("count") or len(serials))
        if count < max(1, len(serials)):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "count_below_serials")
        out.append({"count": count, "serials": serials, "months": int(line["months"])})
    return out


def devices(lines: Iterable[dict[str, Any]]) -> int:
    return sum(int(line.get("count") or len(line.get("serials") or [])) for line in lines)


def line_price(prices: dict[str, Any], count: int, months: int) -> int:
    """Millimes for ``count`` devices over ``months``: the year price of the largest tier not above ``count``, each
    device beyond it at ``extra_device_year_tnd``, pro rata of the months."""
    tiers = sorted(prices["tiers"], key=lambda t: t["devices"])
    base = next((t for t in reversed(tiers) if t["devices"] <= count), None)
    if base is None:  # fewer devices than the smallest tier: its price per device
        year = tiers[0]["year_tnd"] / tiers[0]["devices"] * count
    else:
        year = base["year_tnd"] + (count - base["devices"]) * prices["extra_device_year_tnd"]
    total: float = year * 1000 * months / 12
    return round(total)


async def prices(session: AsyncSession) -> dict[str, Any]:
    value = await settings_service.get(session, settings_domain.CAMERA_PRICES)
    return value if isinstance(value, dict) else settings_domain.DEFAULTS[settings_domain.CAMERA_PRICES]


def bridge_price(prices: dict[str, Any]) -> int:
    """Millimes of the bridge, paid once with the institution's first purchase."""
    return round(float(prices.get("bridge_tnd") or 0) * 1000)


async def quote(session: AsyncSession, lines: Iterable[dict[str, Any]], bridge: bool = False) -> int:
    """Millimes of the lines, and of the bridge when the request carries it, from ``orgs.camera_prices``."""
    grid = await prices(session)
    total = sum(
        line_price(grid, int(line.get("count") or len(line.get("serials") or [])), int(line["months"]))
        for line in lines
    )
    return total + (bridge_price(grid) if bridge else 0)


async def redeem(session: AsyncSession, org: Organization, raw_code: str, user_id: uuid.UUID) -> CameraLicense:
    now = datetime.now(UTC)
    lic = await session.scalar(
        select(CameraLicense).where(CameraLicense.code_hash == code_hash(raw_code)).with_for_update()
    )
    # Another institution's code answers like a wrong one.
    if lic is None or lic.org_id != org.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "code_not_found")
    if lic.state != ISSUED:
        raise HTTPException(status.HTTP_409_CONFLICT, "code_used" if lic.state != LAPSED else "code_expired")
    if lic.code_expires_at <= now:
        lic.state = LAPSED
        await session.flush()
        raise HTTPException(status.HTTP_409_CONFLICT, "code_expired")
    lic.state, lic.redeemed_by, lic.starts_at = ACTIVE, user_id, now
    lic.ends_at = add_months(now, lic.months)
    await session.flush()
    await recompute(session, org.id, now)
    return lic


def add_months(at: datetime, months: int) -> datetime:
    month = at.month - 1 + months
    year, month = at.year + month // 12, month % 12 + 1
    return at.replace(year=year, month=month, day=min(at.day, calendar.monthrange(year, month)[1]))


# ---------------------------------------------------------------- the issuing office's steps


async def issuer_roles(session: AsyncSession) -> frozenset[str]:
    value = await settings_service.get(session, settings_domain.LICENSE_ISSUERS)
    return frozenset(value if isinstance(value, list) else settings_domain.DEFAULTS[settings_domain.LICENSE_ISSUERS])


def contact_address(org: Organization, fallback: str | None) -> str | None:
    return org.contact_email or fallback


async def approve(
    session: AsyncSession, org: Organization, request: CameraRequest, actor: str, payment_ref: str, address: str
) -> list[tuple[CameraLicense, str]]:
    """Approve a paid request: one licence and one code per line, mailed to the institution (codes never stored). A
    request that carries the bridge also says that the first camera now warns free for its months."""
    now = datetime.now(UTC)
    days = await settings_service.threshold(session, "orgs.camera_code_days")
    request.state, request.decided_by, request.decided_at, request.payment_ref = APPROVED, actor, now, payment_ref
    issued: list[tuple[CameraLicense, str]] = []
    for index, line in enumerate(request.lines):
        code = new_code()
        lic = CameraLicense(
            org_id=org.id,
            request_id=request.id,
            line=index,
            serials=list(line.get("serials") or []),
            seats=int(line.get("count") or len(line.get("serials") or [])),
            months=int(line["months"]),
            code_hash=code_hash(code),
            code_hint=normalize_code(code)[-4:],
            code_expires_at=now + timedelta(days=days),
            state=ISSUED,
            issued_by=actor,
            issued_at=now,
        )
        session.add(lic)
        issued.append((lic, code))
    await session.flush()
    free = await settings_service.threshold(session, "orgs.camera_trial_months") if request.bridge else 0
    outbox.email(session, address, *_codes_mail(org, request, issued, now + timedelta(days=days), free))
    if issued:
        body = outbox.localized(
            "أُرسلت رموز التفعيل إلى البريد الإلكتروني للمؤسسة. أدخلها في التطبيق خلال الأجل.",
            "Les codes d'activation ont été envoyés par e-mail. Saisissez-les dans l'application.",
            "The activation codes were e-mailed to the institution. Enter them in the app.",
        )
    else:  # the bridge alone: the first camera's free months
        body = outbox.localized(
            f"دُفع ثمن الجسر. أضف أول كاميرا حرارية من التطبيق: تعمل مجانا {free} أشهر.",
            f"Le pont est payé. Ajoutez votre première caméra thermique : {free} mois gratuits.",
            f"The bridge is paid. Add your first thermal camera: {free} months free.",
        )
    await _tell(
        session,
        org.id,
        "camera_request",
        {"request_id": str(request.id), "state": APPROVED},
        outbox.localized(
            "ء-حماية: قُبل طلب تفعيل الكاميرات",
            "e-Himaya : demande d'activation acceptée",
            "e-Himaya: camera activation approved",
        ),
        body,
    )
    return issued


def _codes_mail(
    org: Organization,
    request: CameraRequest,
    issued: list[tuple[CameraLicense, str]],
    until: datetime,
    free_months: int = 0,
) -> tuple[str, str]:
    rows = []
    for lic, code in issued:
        listed = ("\n  " + ", ".join(lic.serials)) if lic.serials else ""
        rows.append(f"- {code} : {lic.seats} جهاز/appareil(s), {lic.months} شهر/mois{listed}")
    if request.channel == ONLINE:
        head = (
            f"وصلنا دفعكم الإلكتروني (المرجع {request.payment_ref}).\n"
            f"Votre paiement en ligne est reçu (référence {request.payment_ref}).\n\n"
        )
    else:
        letter = request.letter_date.isoformat() if request.letter_date else ""
        head = (
            f"قُبل طلبكم المرجع {request.reference} المؤرخ في {letter}.\n"
            f"Votre demande {request.reference} du {letter} est acceptée.\n\n"
        )
    if request.bridge:
        head += (
            f"يشمل الطلب الجسر. أول كاميرا حرارية تضيفونها من التطبيق تعمل مجانا {free_months} أشهر.\n"
            f"La demande comprend le pont. La première caméra thermique ajoutée fonctionne {free_months} mois"
            " gratuitement.\n\n"
        )
    text = f"{org.name}\n\n" + head
    if rows:
        day = until.date().isoformat()
        text += (
            "\n".join(rows) + f"\n\nأدخلوا كل رمز في تطبيق ء-حماية (فضاء المؤسسة ← كاميرات الإنذار المبكر) قبل {day}."
            f"\nSaisissez chaque code dans l'application e-Himaya avant le {until.date().isoformat()}."
            "\nكل رمز صالح لمرة واحدة ولمؤسستكم فقط. Chaque code ne sert qu'une fois, pour votre établissement."
        )
    return "ء-حماية: رموز تفعيل كاميرات الإنذار المبكر / codes d'activation", text


async def reject(session: AsyncSession, org: Organization, request: CameraRequest, actor: str, reason: str) -> None:
    request.state, request.decided_by, request.decided_at, request.reason = REJECTED, actor, datetime.now(UTC), reason
    if request.channel == ONLINE:  # paid online: the money goes back (refunded at the provider, recorded by an auditor)
        for payment in await session.scalars(
            select(CameraPayment).where(CameraPayment.request_id == request.id, CameraPayment.state == "paid")
        ):
            payment.state, payment.updated_at = "refund_due", datetime.now(UTC)
    await _tell(
        session,
        org.id,
        "camera_request",
        {"request_id": str(request.id), "state": REJECTED},
        outbox.localized(
            "ء-حماية: رُفض طلب تفعيل الكاميرات",
            "e-Himaya : demande d'activation refusée",
            "e-Himaya: camera activation refused",
        ),
        outbox.localized(
            "افتح التطبيق لمعرفة السبب.", "Ouvrez l'application pour le motif.", "Open the app for the reason."
        ),
    )


async def revoke(session: AsyncSession, lic: CameraLicense, actor: str, reason: str) -> None:
    now = datetime.now(UTC)
    lic.state, lic.revoked_by, lic.revoked_at, lic.revoke_reason = REVOKED, actor, now, reason
    if lic.starts_at is None:  # a code not used yet: the licence never started
        lic.starts_at, lic.ends_at = now, now
    await session.flush()
    await recompute(session, lic.org_id, now)
    await _tell(
        session,
        lic.org_id,
        "camera_license",
        {"license_id": str(lic.id), "state": REVOKED},
        outbox.localized(
            "ء-حماية: سُحب تفعيل كاميرات",
            "e-Himaya : activation retirée",
            "e-Himaya: camera activation revoked",
        ),
        outbox.localized(
            "لن تنبّه هذه الكاميرات بعد الآن. افتح التطبيق للتفاصيل.",
            "Ces caméras n'alerteront plus. Ouvrez l'application.",
            "These cameras will no longer alert. Open the app.",
        ),
    )


# ---------------------------------------------------------------- notices and the worker


async def _recipients(session: AsyncSession, org_id: uuid.UUID) -> list[uuid.UUID]:
    return list(
        await session.scalars(
            select(Member.user_id).where(
                Member.org_id == org_id, (Member.role == OrgRole.ADMIN.value) | Member.safety_officer
            )
        )
    )


# The administrators and safety officers of an institution, who are told what concerns it (a reminder too, م2).
recipients = _recipients


async def _tell(
    session: AsyncSession,
    org_id: uuid.UUID,
    kind: str,
    data: dict[str, Any],
    title: outbox.Localized,
    body: outbox.Localized,
) -> None:
    for user_id in await _recipients(session, org_id):
        outbox.push(session, user_id, kind, {"org_id": str(org_id), **data}, alert=True, title=title, body=body)


def _remind_text(days: int, what: str) -> tuple[outbox.Localized, outbox.Localized]:
    title = outbox.localized(
        "ء-حماية: اقتراب انتهاء تفعيل الكاميرات",
        "e-Himaya : fin d'activation proche",
        "e-Himaya: camera activation ending",
    )
    if what == "trial":
        body = outbox.localized(
            f"تنتهي الفترة التجريبية لكاميرا الإنذار المبكر بعد {days} يوم. قدّم طلبا كتابيا للاشتراك.",
            f"L'essai de la caméra se termine dans {days} jour(s). Envoyez une demande écrite.",
            f"The camera's trial ends in {days} day(s). Send a written request.",
        )
    else:
        body = outbox.localized(
            f"ينتهي تفعيل كاميرات الإنذار المبكر بعد {days} يوم. جدّد الاشتراك لتبقى الإنذارات قائمة.",
            f"L'activation des caméras se termine dans {days} jour(s). Renouvelez-la.",
            f"The cameras' activation ends in {days} day(s). Renew it.",
        )
    return title, body


ENDED_TITLE = outbox.localized(
    "ء-حماية: توقفت إنذارات الكاميرات", "e-Himaya : alertes des caméras arrêtées", "e-Himaya: camera alerts stopped"
)
ENDED_BODY = outbox.localized(
    "انتهى التفعيل: الكاميرا غير مفعّلة ولن تنبّه أحدا. قدّم طلبا كتابيا لإعادة التفعيل.",
    "L'activation est terminée : la caméra n'alerte plus personne. Envoyez une demande écrite.",
    "Activation ended: the camera alerts no one. Send a written request to renew it.",
)


tell = _tell


async def _remind(
    session: AsyncSession, row: CameraTrial | CameraLicense, org_id: uuid.UUID, what: str, now: datetime
) -> bool:
    ends_at = row.ends_at
    if ends_at is None:
        return False
    data = {"what": what, "id": str(row.id)}
    org = await session.get(Organization, org_id)
    if ends_at <= now:
        if row.ended_notice_at is not None:
            return False
        row.ended_notice_at = now
        await _tell(session, org_id, "camera_license", {**data, "state": "ended"}, ENDED_TITLE, ENDED_BODY)
        if org is not None and org.contact_email:
            outbox.email(
                session, org.contact_email, ENDED_TITLE["ar"], f"{org.name}\n\n{ENDED_BODY['ar']}\n\n{ENDED_BODY['fr']}"
            )
        return True
    left = ends_at - now
    if left <= timedelta(days=1):
        if row.reminded_1_at is not None:
            return False
        row.reminded_1_at = row.reminded_1_at or now
        row.reminded_7_at = row.reminded_7_at or now  # a late worker or a short licence: one notice, not two
        days = 1
    elif left <= timedelta(days=7) and row.reminded_7_at is None:
        row.reminded_7_at = now
        days = 7
    else:
        return False
    title, body = _remind_text(max(1, round(left / timedelta(days=1))), what)
    await _tell(session, org_id, "camera_license", {**data, "days": days}, title, body)
    if org is not None and org.contact_email:
        outbox.email(session, org.contact_email, title["ar"], f"{org.name}\n\n{body['ar']}\n\n{body['fr']}")
    return True


async def sweep(session: AsyncSession, now: datetime | None = None) -> int:
    """Reminders, ends and lapsed codes; then the cameras' activation of every institution touched."""
    now = now or datetime.now(UTC)
    soon = now + timedelta(days=max(REMIND_DAYS))
    touched: set[uuid.UUID] = set()
    done = 0
    for lic in await session.scalars(
        select(CameraLicense)
        .where(CameraLicense.state == ISSUED, CameraLicense.code_expires_at <= now)
        .limit(200)
        .with_for_update(skip_locked=True)
    ):
        lic.state = LAPSED
        done += 1
    for lic in await session.scalars(
        select(CameraLicense)
        .where(CameraLicense.state == ACTIVE, CameraLicense.ends_at <= soon)
        .limit(200)
        .with_for_update(skip_locked=True)
    ):
        if await _remind(session, lic, lic.org_id, "license", now):
            done += 1
        if lic.ends_at is not None and lic.ends_at <= now:
            lic.state = ENDED
            touched.add(lic.org_id)
    for trial in await session.scalars(
        select(CameraTrial)
        .where(CameraTrial.ended_notice_at.is_(None), CameraTrial.ends_at <= soon, CameraTrial.org_id.is_not(None))
        .limit(200)
        .with_for_update(skip_locked=True)
    ):
        if trial.org_id is None:  # pragma: no cover - filtered above
            continue
        # A trial camera that a licence already covers needs no notice.
        covered = trial.stream_id is not None and await _licensed(session, trial)
        if covered:
            if trial.ends_at <= now:
                trial.ended_notice_at = now
            continue
        if await _remind(session, trial, trial.org_id, "trial", now):
            done += 1
        if trial.ends_at <= now:
            touched.add(trial.org_id)
    # An online request never paid: cancelled after a day (its payments are abandoned at the provider).
    for request in await session.scalars(
        select(CameraRequest)
        .where(CameraRequest.state == AWAITING_PAYMENT, CameraRequest.submitted_at <= now - UNPAID_AFTER)
        .limit(200)
        .with_for_update(skip_locked=True)
    ):
        request.state = CANCELLED
        for payment in await session.scalars(
            select(CameraPayment).where(CameraPayment.request_id == request.id, CameraPayment.state == "created")
        ):
            payment.state, payment.updated_at = "cancelled", now
        done += 1
    for org_id in touched:
        await recompute(session, org_id, now)
    await session.flush()
    return done


async def _licensed(session: AsyncSession, trial: CameraTrial) -> bool:
    """The trial's camera holds a seat of an active licence (it keeps warning after the trial)."""
    if trial.org_id is None or trial.stream_id is None:
        return False
    _, _, _, states = await _org_state(session, trial.org_id, datetime.now(UTC))
    state = states.get(trial.stream_id)
    return state is not None and state.licence_id is not None


# ---------------------------------------------------------------- the bridge that stops answering (Yamen 2026-11-15)


def _bridge_lost_text(reason: str, minutes: int, count: int) -> tuple[outbox.Localized, outbox.Localized]:
    if reason == STOPPED:
        ar = f"أُوقف جسر كاميرات مؤسستكم (أُطفئ الحاسوب أو أُوقفت الخدمة). {count} كاميرا لا تُنذر الآن."
        fr = (
            "Le pont des caméras de votre établissement a été arrêté (ordinateur éteint ou service arrêté). "
            f"{count} caméra(s) n'alertent plus."
        )
        en = (
            "Your institution's camera bridge was stopped (computer shut down or service stopped). "
            f"{count} camera(s) no longer warn."
        )
    else:
        ar = f"لم يصل نبض جسر كاميرات مؤسستكم منذ {minutes} دقيقة. {count} كاميرا لا تُنذر الآن."
        fr = (
            f"Le pont des caméras de votre établissement ne répond plus depuis {minutes} minutes. "
            f"{count} caméra(s) n'alertent plus."
        )
        en = (
            f"Your institution's camera bridge has not answered for {minutes} minutes. "
            f"{count} camera(s) no longer warn."
        )
    return (
        outbox.localized(
            "ء-حماية: انقطع اتصال جسر الكاميرات",
            "e-Himaya : le pont des caméras ne répond plus",
            "e-Himaya: the camera bridge is offline",
        ),
        outbox.localized(
            ar + " الجسر والكاميرات داخل مؤسستكم وتحت مسؤوليتها: تحققوا من الحاسوب والكهرباء والإنترنت."
            " لا تُعلَم الحماية المدنية بهذا الانقطاع: هي شريك في الإنذار وليست جهة تأمين.",
            fr + " Le pont et les caméras sont dans votre établissement et sous sa responsabilité : vérifiez"
            " l'ordinateur, le courant et l'internet. La Protection civile n'est pas informée de cette coupure :"
            " elle est partenaire de l'alerte, non un assureur.",
            en + " The bridge and the cameras are inside your institution and its responsibility: check the computer,"
            " the power and the internet. The Civil Protection is not told of this outage: it is a partner of the"
            " warning, not an insurer.",
        ),
    )


async def _still_offline(session: AsyncSession, org_id: uuid.UUID, but: Iterable[uuid.UUID]) -> bool:
    """Another camera of the institution is already offline (the institution was told once for the bridge)."""
    found = await session.scalar(
        select(LiveStream.id)
        .where(
            LiveStream.org_id == org_id,
            LiveStream.origin == ORG,
            LiveStream.bridge_offline_at.is_not(None),
            LiveStream.id.not_in(list(but)),
        )
        .limit(1)
    )
    return found is not None


async def _tell_bridge_lost(session: AsyncSession, org_id: uuid.UUID, reason: str, count: int) -> None:
    minutes = await settings_service.threshold(session, "orgs.bridge_offline_minutes")
    title, body = _bridge_lost_text(reason, minutes, count)
    await _tell(session, org_id, "camera_bridge", {"state": "offline", "what": reason}, title, body)
    org = await session.get(Organization, org_id)
    if org is not None and org.contact_email:
        outbox.email(session, org.contact_email, title["ar"] + " / " + title["fr"], "\n\n".join(body.values()))


async def bridge_offline(session: AsyncSession, streams: list[LiveStream], reason: str, now: datetime) -> int:
    """Mark the cameras offline and tell each institution once for its bridge (not again while one is still out)."""
    by_org: dict[uuid.UUID, list[LiveStream]] = {}
    for stream in streams:
        if stream.org_id is not None and stream.bridge_offline_at is None:
            by_org.setdefault(stream.org_id, []).append(stream)
    for org_id, cams in by_org.items():
        already = await _still_offline(session, org_id, [s.id for s in cams])
        for stream in cams:
            stream.bridge_offline_at, stream.bridge_offline_reason = now, reason
        if not already:
            await _tell_bridge_lost(session, org_id, reason, len(cams))
    await session.flush()
    return sum(len(c) for c in by_org.values())


async def bridge_back(session: AsyncSession, stream: LiveStream) -> None:
    """The bridge answers again: the camera is back; the institution is told once its last camera is back."""
    if stream.bridge_offline_at is None or stream.org_id is None:
        return
    stream.bridge_offline_at, stream.bridge_offline_reason = None, None
    await session.flush()
    if await _still_offline(session, stream.org_id, [stream.id]):
        return
    await _tell(
        session,
        stream.org_id,
        "camera_bridge",
        {"state": "online"},
        outbox.localized(
            "ء-حماية: عاد اتصال جسر الكاميرات",
            "e-Himaya : le pont des caméras répond à nouveau",
            "e-Himaya: the camera bridge is back",
        ),
        outbox.localized(
            "عاد اتصال جسر كاميرات مؤسستكم، والكاميرات المفعّلة تُنذر من جديد.",
            "Le pont des caméras répond à nouveau ; les caméras activées alertent de nouveau.",
            "Your camera bridge answers again; the activated cameras warn again.",
        ),
    )


async def watch_bridges(session: AsyncSession, now: datetime | None = None) -> int:
    """The activated cameras of the institutions whose bridge sent no heartbeat for ``orgs.bridge_offline_minutes``."""
    now = now or datetime.now(UTC)
    minutes = await settings_service.threshold(session, "orgs.bridge_offline_minutes")
    silent = list(
        await session.scalars(
            select(LiveStream)
            .where(
                LiveStream.origin == ORG,
                LiveStream.org_id.is_not(None),
                LiveStream.status.in_(OPEN_STREAM),
                LiveStream.bridge_offline_at.is_(None),
                LiveStream.bridge_seen_at.is_not(None),
                LiveStream.bridge_seen_at <= now - timedelta(minutes=minutes),
                LiveStream.active_until > now,
            )
            .limit(500)
            .with_for_update(skip_locked=True)
        )
    )
    return await bridge_offline(session, silent, SILENT, now) if silent else 0


async def bridges_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                async with as_system(session):
                    done = await watch_bridges(session)
            if done:
                log.info("camera_bridges.offline", count=done)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("camera_bridges.loop_failed")
        await asyncio.sleep(BRIDGE_INTERVAL_S)


async def licenses_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                async with as_system(session):
                    done = await sweep(session)
            if done:
                log.info("camera_licenses.swept", count=done)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("camera_licenses.loop_failed")
        await asyncio.sleep(INTERVAL_S)
