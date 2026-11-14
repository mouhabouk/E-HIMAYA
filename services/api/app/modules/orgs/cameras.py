"""Early-warning cameras of the institutions: the trial, the written request, the activation codes (Yamen 2026-11-14,
docs/guides/early-warning-cameras.md).

* **Trial.** An institution adds its first thermal camera from its app (serial number and a name): it warns for
  ``orgs.camera_trial_days`` (30). One trial per institution, held by its tax or RNE identifier, so a new account of
  the same institution gets no second one.
* **Written request.** After (or before) the trial, the owner sends from the app the reference and date of the
  formal letter and its lines: each line lists the serial numbers of the devices and a number of months (e.g. two
  devices for 12 months and three for 24). The letter itself goes to the Civil Protection on paper as usual.
* **Approval and codes.** The administrative role the system administrator chose (``orgs.license_issuers``)
  approves the request once paid (the receipt's number is recorded) or rejects it with a reason. On approval the
  system generates one code per line and mails them to the institution; only a blind index and the last four
  characters are kept. A code is used once, by that institution, within ``orgs.camera_code_days`` (7).
* **Activation.** The owner enters the code in the app: the licence's serial numbers warn for its months from that
  day. A camera warns while it is in its trial or in an active licence that lists its serial number; otherwise it is
  «not activated»: its alarms are stored (the bridge's events, the frames) and alert no one. The issuing role can
  revoke a licence with a reason.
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
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.crypto import get_cipher
from app.core.db import as_system
from app.modules.notify import outbox
from app.modules.orgs.domain import OrgRole
from app.modules.orgs.models import CameraLicense, CameraRequest, CameraTrial, Member, Organization
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service
from app.modules.streams.models import LiveStream

log = structlog.get_logger()

ORG, STAFF = "org", "staff"
ISSUED, ACTIVE, ENDED, REVOKED, LAPSED = "issued", "active", "ended", "revoked", "lapsed"
PENDING, APPROVED, REJECTED, WITHDRAWN = "pending", "approved", "rejected", "withdrawn"
OPEN_STREAM = ("pending", "live")
# No 0/O, 1/I/L: the code is typed from an e-mail.
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_GROUPS, GROUP_LEN = 4, 4
CODE_CONTEXT = "org.camera_license.code"
REMIND_DAYS = (7, 1)  # days before the end
INTERVAL_S = 600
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


async def recompute(session: AsyncSession, org_id: uuid.UUID, now: datetime | None = None) -> list[LiveStream]:
    """Set ``active_until`` of every open camera the institution added, from its trial and its active licences."""
    now = now or datetime.now(UTC)
    async with as_system(session):
        streams = list(
            await session.scalars(
                select(LiveStream)
                .where(LiveStream.org_id == org_id, LiveStream.origin == ORG, LiveStream.status.in_(OPEN_STREAM))
                .with_for_update()
            )
        )
    trial = await session.scalar(select(CameraTrial).where(CameraTrial.org_id == org_id))
    licences = list(
        await session.scalars(
            select(CameraLicense).where(CameraLicense.org_id == org_id, CameraLicense.state == ACTIVE)
        )
    )
    for stream in streams:
        until: datetime | None = None
        if trial is not None and trial.stream_id == stream.id:
            until = trial.ends_at
        serial = normalize_serial(stream.serial_number or "")
        for lic in licences:
            if lic.ends_at is not None and serial in lic.serials:
                until = lic.ends_at if until is None else max(until, lic.ends_at)
        stream.active_until = until
    return streams


def state_of(
    stream: LiveStream, trial: CameraTrial | None, licences: Iterable[CameraLicense], now: datetime
) -> CameraState:
    if stream.origin != ORG:
        return CameraState("cp", None, None)
    serial = normalize_serial(stream.serial_number or "")
    best: CameraLicense | None = None
    for lic in licences:
        if lic.state == ACTIVE and lic.ends_at is not None and lic.ends_at > now and serial in lic.serials:
            if best is None or (best.ends_at is not None and lic.ends_at > best.ends_at):
                best = lic
    if best is not None:
        return CameraState("active", best.ends_at, best.id)
    if trial is not None and trial.stream_id == stream.id and trial.ends_at > now:
        return CameraState("trial", trial.ends_at, None)
    return CameraState("inactive", stream.active_until, None)


# ---------------------------------------------------------------- the institution's steps


async def trial_of(session: AsyncSession, org: Organization) -> CameraTrial | None:
    return await session.scalar(
        select(CameraTrial).where(
            CameraTrial.identifier_type == org.identifier_type, CameraTrial.identifier == org.identifier
        )
    )


async def admit_camera(session: AsyncSession, org: Organization, serial: str, now: datetime) -> CameraTrial | None:
    """Check that the institution may add this device: its first camera opens the trial (returned, to be tied to the
    stream once created); any other needs an active licence listing its serial number."""
    licences = await session.scalars(
        select(CameraLicense).where(CameraLicense.org_id == org.id, CameraLicense.state == ACTIVE)
    )
    if any(serial in lic.serials for lic in licences):
        return None
    if await trial_of(session, org) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "camera_not_licensed")
    days = await settings_service.threshold(session, "orgs.camera_trial_days")
    trial = CameraTrial(
        identifier_type=org.identifier_type,
        identifier=org.identifier,
        org_id=org.id,
        serial_number=serial,
        started_at=now,
        ends_at=now + timedelta(days=days),
    )
    session.add(trial)
    return trial


def clean_lines(lines: list[dict[str, Any]]) -> list[dict[str, Any]]:
    """Upper-case serial numbers, no device twice in one request."""
    seen: set[str] = set()
    out: list[dict[str, Any]] = []
    for line in lines:
        serials = [normalize_serial(s) for s in line["serials"]]
        for serial in serials:
            if serial in seen:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "duplicate_serial")
            seen.add(serial)
        out.append({"serials": serials, "months": int(line["months"])})
    return out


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
    """Approve a paid request: one licence and one code per line, mailed to the institution (codes never stored)."""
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
            serials=list(line["serials"]),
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
    outbox.email(session, address, *_codes_mail(org, request, issued, now + timedelta(days=days)))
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
        outbox.localized(
            "أُرسلت رموز التفعيل إلى البريد الإلكتروني للمؤسسة. أدخلها في التطبيق خلال الأجل.",
            "Les codes d'activation ont été envoyés par e-mail. Saisissez-les dans l'application.",
            "The activation codes were e-mailed to the institution. Enter them in the app.",
        ),
    )
    return issued


def _codes_mail(
    org: Organization, request: CameraRequest, issued: list[tuple[CameraLicense, str]], until: datetime
) -> tuple[str, str]:
    rows = []
    for lic, code in issued:
        rows.append(
            f"- {code} : {len(lic.serials)} جهاز/appareil(s), {lic.months} شهر/mois\n  " + ", ".join(lic.serials)
        )
    text = (
        f"{org.name}\n\n"
        f"قُبل طلبكم المرجع {request.reference} المؤرخ في {request.letter_date.isoformat()}.\n"
        f"Votre demande {request.reference} du {request.letter_date.isoformat()} est acceptée.\n\n"
        + "\n".join(rows)
        + f"\n\nأدخلوا كل رمز في تطبيق ء-حماية (فضاء المؤسسة ← كاميرات الإنذار المبكر) قبل {until.date().isoformat()}."
        f"\nSaisissez chaque code dans l'application e-Himaya avant le {until.date().isoformat()}."
        "\nكل رمز صالح لمرة واحدة ولمؤسستكم فقط. Chaque code ne sert qu'une fois, pour votre établissement."
    )
    return "ء-حماية: رموز تفعيل كاميرات الإنذار المبكر / codes d'activation", text


async def reject(session: AsyncSession, org: Organization, request: CameraRequest, actor: str, reason: str) -> None:
    request.state, request.decided_by, request.decided_at, request.reason = REJECTED, actor, datetime.now(UTC), reason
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
    for org_id in touched:
        await recompute(session, org_id, now)
    await session.flush()
    return done


async def _licensed(session: AsyncSession, trial: CameraTrial) -> bool:
    licences = await session.scalars(
        select(CameraLicense).where(CameraLicense.org_id == trial.org_id, CameraLicense.state == ACTIVE)
    )
    serial = normalize_serial(trial.serial_number)
    return any(serial in lic.serials for lic in licences)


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
