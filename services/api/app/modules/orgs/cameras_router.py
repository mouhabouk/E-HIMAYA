"""Early-warning cameras: the institution's side (its app) and the issuing office's side (the dashboard), see
``app.modules.orgs.cameras``.

``router`` (an institution's members): the cameras and their state, the trial, the written requests and the codes.
Its administrators add a camera (its bridge's key and publish token are shown once), fill the electronic form and pay
it online (``app.modules.orgs.payments``) or send a written request, withdraw a pending one and enter a code.

``payments_router`` (no sign-in): where the payment provider sends the payer back and calls the API; both only make
the API ask the provider. The simulator's checkout page ([SIM]) is served there too.

``staff_router``: the institutions readers (the room, the prevention service) see the requests, the licences and the
inventory of every institution's cameras in their scope (the map layer reads it too); the roles the system
administrator named issuers (``orgs.license_issuers``) approve, reject and revoke.
"""

import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Request, status
from fastapi.responses import HTMLResponse, RedirectResponse, Response
from geoalchemy2 import Geometry
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import as_system, get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.audit.service import actor_of
from app.modules.orgs import cameras, payments, payments_audit, service
from app.modules.orgs.domain import OrgRole
from app.modules.orgs.models import CameraLicense, CameraPayment, CameraRequest, CameraTrial, Member, Organization
from app.modules.orgs.service import CurrentUser
from app.modules.orgs.staff_router import ORG_READ_ROLES
from app.modules.settings import service as settings_service
from app.modules.settings.domain import AUDITOR_CHOICES, ISSUER_CHOICES
from app.modules.streams import camera_events
from app.modules.streams import service as streams
from app.modules.streams.domain import Source
from app.modules.streams.models import LiveStream
from app.modules.streams.schemas import FixedSourceOut

router = APIRouter(prefix="/api/v1", tags=["institutions"])
staff_router = APIRouter(prefix="/api/v1/staff/camera-licenses", tags=["staff-institutions"])
payments_router = APIRouter(prefix="/api/v1/payments", tags=["institutions"])

Session = Annotated[AsyncSession, Depends(get_session)]
# The institutions' readers, and whichever role the system administrator may name issuer (it must see what it decides).
OrgReader = Annotated[Principal, Depends(require_roles(*dict.fromkeys((*ORG_READ_ROLES, *ISSUER_CHOICES))))]
# Who may be named an issuer; the setting picks among them (checked in the handler).
IssuerCandidate = Annotated[Principal, Depends(require_roles(*ISSUER_CHOICES))]
# Who may be named an auditor of the online payments; the setting picks among them (checked in the handler).
AuditorCandidate = Annotated[Principal, Depends(require_roles(*AUDITOR_CHOICES))]

Serial = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[A-Za-z0-9._/-]{3,64}$")]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=300)]
CameraStateName = Literal["active", "trial", "inactive", "cp"]


# ---------------------------------------------------------------- bodies


class CameraIn(BaseModel):
    serial_number: Serial
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=100)]


class CameraOut(BaseModel):
    id: uuid.UUID
    label: str | None
    serial_number: str | None
    origin: Literal["staff", "org"]
    monitored_by: str
    status: str
    # active: an active licence; trial: the trial; inactive: neither (alarms kept, no one alerted); cp: a device the
    # Civil Protection registered (outside the licences).
    state: CameraStateName
    until: datetime | None
    license_id: uuid.UUID | None
    bridge_seen_at: datetime | None
    # The institution was told its bridge stopped answering (Yamen 2026-11-15): silent (no heartbeat) or stopped.
    bridge_offline: Literal["silent", "stopped"] | None = None
    bridge_offline_at: datetime | None = None
    created_at: datetime


class TrialOut(BaseModel):
    serial_number: str
    started_at: datetime
    ends_at: datetime
    days_left: int


class LineIn(BaseModel):
    # How many devices; their serial numbers are optional (a seat goes to any of the institution's cameras).
    count: int | None = Field(default=None, ge=1, le=50)
    serials: list[Serial] = Field(default_factory=list, max_length=50)
    months: int = Field(ge=1, le=60)


class OrderIn(BaseModel):
    """The app's electronic form, paid online. The institution's first purchase carries the bridge (the API adds it)
    and may hold no line: the bridge alone opens the first camera's free months."""

    lines: list[LineIn] = Field(default_factory=list, max_length=10)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    # The owner accepted the terms shown in the form: the bridge's price and the first camera's free months.
    accept_terms: bool = False


class RequestIn(BaseModel):
    reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    letter_date: date
    lines: list[LineIn] = Field(default_factory=list, max_length=10)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    accept_terms: bool = False


class LineOut(BaseModel):
    count: int
    serials: list[str]
    months: int


class PaymentOut(BaseModel):
    id: uuid.UUID
    provider: Literal["sim", "clictopay", "konnect"]
    state: Literal["created", "paid", "failed", "cancelled", "refund_due", "refunded"]
    amount_millimes: int
    checkout_url: str | None
    created_at: datetime
    paid_at: datetime | None


class RequestOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str | None = None
    gouvernorat_code: int | None = None
    channel: Literal["letter", "online"]
    reference: str | None
    letter_date: date | None
    lines: list[LineOut]
    devices: int
    # The request carries the institution's bridge (its first purchase).
    bridge: bool = False
    amount_millimes: int | None
    # The latest online payment (online requests).
    payment: PaymentOut | None = None
    note: str | None
    state: Literal["awaiting_payment", "pending", "approved", "rejected", "withdrawn", "cancelled"]
    submitted_at: datetime
    decided_at: datetime | None
    payment_ref: str | None
    reason: str | None


class LicenseOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str | None = None
    request_id: uuid.UUID
    reference: str | None = None
    serials: list[str]
    devices: int
    months: int
    code_hint: str
    code_expires_at: datetime
    state: Literal["issued", "active", "ended", "revoked", "lapsed"]
    issued_at: datetime
    starts_at: datetime | None
    ends_at: datetime | None
    revoke_reason: str | None


class OverviewOut(BaseModel):
    trial: TrialOut | None
    # The institution never had a trial: its first camera opens one, once the bridge is paid.
    trial_available: bool
    trial_months: int
    # The bridge is paid (the first camera may be added); otherwise a new request carries it (``needs_bridge``,
    # false while a letter carrying it waits for the office).
    bridge_paid: bool
    needs_bridge: bool
    # The electronic form can be paid online; the price list (orgs.camera_prices) the app shows and prices with:
    # a year for a number of devices, each device beyond the largest tier, pro rata of the months.
    online_payment: bool
    prices: dict[str, Any]
    cameras: list[CameraOut]
    licenses: list[LicenseOut]
    requests: list[RequestOut]


class AddedOut(BaseModel):
    camera: CameraOut
    bridge: FixedSourceOut
    # The bridge's whole ``bridge.json`` (docs/guides/camera-bridge.md §7), shown once: the technician only fills in
    # the camera's local address, make and password before copying it to /etc/ehimaya-bridge/bridge.json (Linux) or
    # C:\ProgramData\ehimaya-bridge\bridge.json (a Windows PC); a bridge already running takes only the camera's entry.
    bridge_config: dict[str, Any]


class RedeemIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=16, max_length=40)]


class ApproveIn(BaseModel):
    # The number of the receipt of the payment, kept with the decision (an online request already has its own).
    payment_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)] | None = None


class OrderOut(BaseModel):
    request: RequestOut
    payment: PaymentOut


class ReasonIn(BaseModel):
    reason: Reason


class RequestPage(BaseModel):
    items: list[RequestOut]
    # The caller holds one of the roles named issuers: the dashboard shows the decision buttons.
    can_issue: bool


class LicensePage(BaseModel):
    items: list[LicenseOut]
    can_issue: bool


class InventoryItem(CameraOut):
    org_id: uuid.UUID
    org_name: str
    gouvernorat_code: int | None
    lat: float | None
    lon: float | None


class InventoryOut(BaseModel):
    items: list[InventoryItem]
    counts: dict[str, int]


# ---------------------------------------------------------------- helpers


def _camera_out(stream: LiveStream, state: cameras.CameraState) -> CameraOut:
    return CameraOut(
        id=stream.id,
        label=stream.label,
        serial_number=stream.serial_number,
        origin="org" if stream.origin == cameras.ORG else "staff",
        monitored_by=stream.monitored_by,
        status=stream.status,
        state=state.state,
        until=state.until,
        license_id=state.licence_id,
        bridge_seen_at=stream.bridge_seen_at,
        bridge_offline=stream.bridge_offline_reason,
        bridge_offline_at=stream.bridge_offline_at,
        created_at=stream.created_at,
    )


def _payment_out(row: CameraPayment) -> PaymentOut:
    return PaymentOut(
        id=row.id,
        provider=row.provider,
        state=row.state,
        amount_millimes=row.amount_millimes,
        checkout_url=row.checkout_url if row.state == payments.CREATED else None,
        created_at=row.created_at,
        paid_at=row.paid_at,
    )


async def _latest_payments(session: AsyncSession, request_ids: list[uuid.UUID]) -> dict[uuid.UUID, CameraPayment]:
    out: dict[uuid.UUID, CameraPayment] = {}
    if request_ids:
        for row in await session.scalars(
            select(CameraPayment)
            .where(CameraPayment.request_id.in_(request_ids))
            .order_by(CameraPayment.created_at.desc())
        ):
            out.setdefault(row.request_id, row)
    return out


def _request_out(
    row: CameraRequest, org: Organization | None = None, payment: CameraPayment | None = None
) -> RequestOut:
    return RequestOut(
        id=row.id,
        org_id=row.org_id,
        org_name=org.name if org else None,
        gouvernorat_code=org.gouvernorat_code if org else None,
        channel=row.channel,
        reference=row.reference,
        letter_date=row.letter_date,
        lines=[
            LineOut(
                count=int(line.get("count") or len(line.get("serials") or [])),
                serials=list(line.get("serials") or []),
                months=int(line["months"]),
            )
            for line in row.lines
        ],
        devices=cameras.devices(row.lines),
        bridge=row.bridge,
        amount_millimes=row.amount_millimes,
        payment=_payment_out(payment) if payment is not None else None,
        note=row.note,
        state=row.state,
        submitted_at=row.submitted_at,
        decided_at=row.decided_at,
        payment_ref=row.payment_ref,
        reason=row.reason,
    )


def _license_out(row: CameraLicense, org: Organization | None = None, reference: str | None = None) -> LicenseOut:
    return LicenseOut(
        id=row.id,
        org_id=row.org_id,
        org_name=org.name if org else None,
        request_id=row.request_id,
        reference=reference,
        serials=list(row.serials),
        devices=row.seats,
        months=row.months,
        code_hint=row.code_hint,
        code_expires_at=row.code_expires_at,
        state=row.state,
        issued_at=row.issued_at,
        starts_at=row.starts_at,
        ends_at=row.ends_at,
        revoke_reason=row.revoke_reason,
    )


async def _org_streams(session: AsyncSession, org_id: uuid.UUID) -> list[LiveStream]:
    async with as_system(session):
        return list(
            await session.scalars(
                select(LiveStream)
                .where(
                    LiveStream.org_id == org_id,
                    LiveStream.source == "camera",
                    LiveStream.status.in_(cameras.OPEN_STREAM),
                )
                .order_by(LiveStream.created_at)
            )
        )


async def _overview(session: AsyncSession, org: Organization) -> OverviewOut:
    now = datetime.now(UTC)
    trial = await cameras.trial_of(session, org)
    licences = list(
        await session.scalars(
            select(CameraLicense).where(CameraLicense.org_id == org.id).order_by(CameraLicense.issued_at.desc())
        )
    )
    requests = list(
        await session.scalars(
            select(CameraRequest).where(CameraRequest.org_id == org.id).order_by(CameraRequest.submitted_at.desc())
        )
    )
    own_trial = trial if trial is not None and trial.org_id == org.id else None
    streams = await _org_streams(session, org.id)
    states = cameras.assign(streams, own_trial, licences, now)
    paid = await _latest_payments(session, [r.id for r in requests])
    return OverviewOut(
        trial=TrialOut(
            serial_number=trial.serial_number,
            started_at=trial.started_at,
            ends_at=trial.ends_at,
            days_left=max(0, (trial.ends_at - now).days),
        )
        if trial is not None
        else None,
        trial_available=trial is None,
        trial_months=await settings_service.threshold(session, "orgs.camera_trial_months"),
        bridge_paid=await cameras.bridge_paid(session, org),
        needs_bridge=await cameras.needs_bridge(session, org),
        online_payment=payments.available(),
        prices=await cameras.prices(session),
        cameras=[_camera_out(s, states[s.id]) for s in streams],
        licenses=[_license_out(lic) for lic in licences],
        requests=[_request_out(r, payment=paid.get(r.id)) for r in requests],
    )


async def _check_issuer(session: AsyncSession, principal: Principal) -> None:
    if not {r.value for r in principal.roles} & await cameras.issuer_roles(session):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_license_issuer")


async def _can_issue(session: AsyncSession, principal: Principal) -> bool:
    return bool({r.value for r in principal.roles} & await cameras.issuer_roles(session))


def _in_scope(principal: Principal, org: Organization) -> None:
    if not principal.is_national and org.gouvernorat_code != principal.gouvernorat_code:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


# ---------------------------------------------------------------- the institution


@router.get("/orgs/{org_id}/cameras", response_model=OverviewOut)
async def overview(org_id: uuid.UUID, user: CurrentUser, session: Session) -> OverviewOut:
    """The institution's early-warning cameras, their state, the trial, the licences and the written requests."""
    org, _ = await service.membership(session, user, org_id)
    out = await _overview(session, org)
    await session.commit()
    return out


@router.post("/orgs/{org_id}/cameras", response_model=AddedOut, status_code=status.HTTP_201_CREATED)
async def add_camera(org_id: uuid.UUID, body: CameraIn, user: CurrentUser, session: Session) -> AddedOut:
    """Add a thermal camera by its serial number: the first one opens the trial, any other needs an active licence
    that lists it. The bridge's key and the publish token are shown once."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN, lock=True)
    service.require_active(org)
    if org.gouvernorat_code is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "org_without_gouvernorat")
    serial = cameras.normalize_serial(body.serial_number)
    now = datetime.now(UTC)
    async with as_system(session):
        taken = await session.scalar(
            select(LiveStream.id).where(
                func.upper(LiveStream.serial_number) == serial, LiveStream.status.in_(cameras.OPEN_STREAM)
            )
        )
    if taken is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "serial_in_use")
    trial = await cameras.admit_camera(session, org, serial, now)
    lat, lon = (
        await session.execute(
            select(
                func.ST_Y(cast(Organization.location, Geometry)), func.ST_X(cast(Organization.location, Geometry))
            ).where(Organization.id == org.id)
        )
    ).one()
    spec = streams.FixedSource(Source.CAMERA, body.label, org.gouvernorat_code, lat, lon, org_id=org.id)
    async with as_system(session):
        stream, token = await streams.register_fixed(session, spec, user.actor)
        stream.origin, stream.serial_number = cameras.ORG, serial
        key = camera_events.new_key()
        stream.event_key_enc = camera_events.seal(key)
        if trial is not None:
            await session.flush()
            trial.stream_id = stream.id
        await session.flush()
        await cameras.recompute(session, org.id, now)
    await audit.record(
        session,
        actor=user.actor,
        action="org.camera.add",
        target=f"org:{org.id}",
        details={"stream": str(stream.id), "serial": serial, "trial": trial is not None},
    )
    _, _, _, states = await cameras._org_state(session, org.id, now)
    camera = _camera_out(stream, states[stream.id])
    bridge = FixedSourceOut(
        id=stream.id,
        path=stream.path,
        publish_url_rtsp=streams.rtsp_publish_url(stream),
        publish_url_rtmp=streams.rtmp_publish_url(stream),
        publish_token=token,
        event_key=key,
    )
    await session.commit()
    return AddedOut(camera=camera, bridge=bridge, bridge_config=bridge_config(bridge, serial))


def bridge_config(bridge: FixedSourceOut, serial: str) -> dict[str, Any]:
    publish = bridge.publish_url_rtsp
    return {
        "api_url": get_settings().api_public_url.rstrip("/"),
        "listen": "0.0.0.0",  # noqa: S104 (the institution's network; the guide's firewall step narrows it)
        "port": 8099,
        # No "queue": the bridge keeps it in its computer's own folder (Linux /var/lib/ehimaya-bridge, a Windows PC
        # C:\ProgramData\ehimaya-bridge), so the same file serves either (Yamen 2026-11-15: a PC as the bridge).
        "heartbeat_s": 300,
        "stream_after_alarm_s": 600,
        "cameras": [
            {
                "camera": str(bridge.id),
                "key": bridge.event_key,
                "serial_number": serial,
                "vendor": "hikvision",
                "host": "192.168.1.64",
                "user": "bridge",
                "password": "CAMERA_PASSWORD",
                "snapshot_channel": "201",
                "rtsp_url": "rtsp://bridge:CAMERA_PASSWORD@192.168.1.64:554/Streaming/Channels/202",
                "publish_url": f"{publish}?token={bridge.publish_token}",
            }
        ],
    }


async def _purchase(
    session: AsyncSession, org: Organization, body_lines: list[LineIn], accepted: bool
) -> tuple[list[dict[str, Any]], bool]:
    """The lines of a purchase and whether it carries the bridge: the institution's first purchase does, and may then
    hold no line (the bridge alone, for the first camera's free months). The owner must accept the terms shown."""
    if not accepted:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "terms_not_accepted")
    lines = cameras.clean_lines([line.model_dump() for line in body_lines])
    bridge = await cameras.needs_bridge(session, org)
    if not lines and not bridge:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "lines_required")
    return lines, bridge


@router.post("/orgs/{org_id}/camera-requests", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
async def send_request(org_id: uuid.UUID, body: RequestIn, user: CurrentUser, session: Session) -> RequestOut:
    """The written request: the formal letter's reference and date, and its lines (serial numbers and months)."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN)
    service.require_active(org)
    if body.letter_date > datetime.now(UTC).date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "letter_in_future")
    lines, bridge = await _purchase(session, org, body.lines, body.accept_terms)
    row = CameraRequest(
        org_id=org.id,
        reference=body.reference,
        letter_date=body.letter_date,
        lines=lines,
        bridge=bridge,
        terms_accepted_at=datetime.now(UTC),
        note=body.note or None,
        state=cameras.PENDING,
        submitted_by=user.user_id,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    await audit.record(
        session,
        actor=user.actor,
        action="org.camera_request.send",
        target=f"org:{org.id}",
        details={
            "request": str(row.id),
            "lines": len(lines),
            "devices": sum(len(x["serials"]) for x in lines),
            "bridge": bridge,
        },
    )
    out = _request_out(row)
    await session.commit()
    return out


@router.post("/orgs/{org_id}/camera-orders", response_model=OrderOut, status_code=status.HTTP_201_CREATED)
async def order(org_id: uuid.UUID, body: OrderIn, user: CurrentUser, session: Session) -> OrderOut:
    """The electronic form: lines of devices and months, priced, then paid at the payment provider (the app opens
    ``payment.checkout_url``). No letter and no visit to the office."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN)
    service.require_active(org)
    if not payments.available():
        raise HTTPException(status.HTTP_409_CONFLICT, "online_payment_off")
    submitter = await session.get(Member, (org.id, user.user_id))
    if cameras.contact_address(org, submitter.email if submitter else None) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "org_without_email")
    lines, bridge = await _purchase(session, org, body.lines, body.accept_terms)
    row = CameraRequest(
        org_id=org.id,
        channel=cameras.ONLINE,
        lines=lines,
        bridge=bridge,
        terms_accepted_at=datetime.now(UTC),
        amount_millimes=await cameras.quote(session, lines, bridge),
        note=body.note or None,
        state=cameras.AWAITING_PAYMENT,
        submitted_by=user.user_id,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    payment = await payments.open_payment(session, org, row, user.user_id)
    await audit.record(
        session,
        actor=user.actor,
        action="org.camera_request.order",
        target=f"org:{org.id}",
        details={
            "request": str(row.id),
            "devices": cameras.devices(lines),
            "bridge": bridge,
            "amount": row.amount_millimes,
        },
    )
    out = OrderOut(request=_request_out(row, payment=payment), payment=_payment_out(payment))
    await session.commit()
    return out


async def _own_request(session: AsyncSession, org: Organization, request_id: uuid.UUID) -> CameraRequest:
    row = await session.scalar(
        select(CameraRequest).where(CameraRequest.id == request_id, CameraRequest.org_id == org.id).with_for_update()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


@router.post("/orgs/{org_id}/camera-requests/{request_id}/pay", response_model=PaymentOut)
async def pay_again(org_id: uuid.UUID, request_id: uuid.UUID, user: CurrentUser, session: Session) -> PaymentOut:
    """A new attempt at the provider for an unpaid online request (the earlier one failed or was abandoned)."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN)
    row = await _own_request(session, org, request_id)
    for old in await session.scalars(
        select(CameraPayment).where(CameraPayment.request_id == row.id, CameraPayment.state == payments.CREATED)
    ):
        await payments.check(session, old)
        if old.state == payments.CREATED:
            old.state, old.updated_at = payments.CANCELLED, datetime.now(UTC)
    if row.state != cameras.AWAITING_PAYMENT:
        raise HTTPException(status.HTTP_409_CONFLICT, f"request_{row.state}")
    payment = await payments.open_payment(session, org, row, user.user_id)
    out = _payment_out(payment)
    await session.commit()
    return out


@router.get("/orgs/{org_id}/camera-requests/{request_id}", response_model=RequestOut)
async def request_state(org_id: uuid.UUID, request_id: uuid.UUID, user: CurrentUser, session: Session) -> RequestOut:
    """The request and its latest payment; an open payment is checked with the provider first (the app calls this
    when the payer comes back from the checkout page)."""
    org, _ = await service.membership(session, user, org_id)
    row = await _own_request(session, org, request_id)
    latest = (await _latest_payments(session, [row.id])).get(row.id)
    if latest is not None:
        async with as_system(session):
            await payments.check(session, latest)
    out = _request_out(row, payment=latest)
    await session.commit()
    return out


@router.post("/orgs/{org_id}/camera-requests/{request_id}/withdraw", response_model=RequestOut)
async def withdraw_request(org_id: uuid.UUID, request_id: uuid.UUID, user: CurrentUser, session: Session) -> RequestOut:
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN)
    row = await session.scalar(
        select(CameraRequest).where(CameraRequest.id == request_id, CameraRequest.org_id == org.id).with_for_update()
    )
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if row.state == cameras.AWAITING_PAYMENT:  # an online form never paid
        for payment in await session.scalars(
            select(CameraPayment).where(CameraPayment.request_id == row.id, CameraPayment.state == payments.CREATED)
        ):
            payment.state, payment.updated_at = payments.CANCELLED, datetime.now(UTC)
        row.state = cameras.CANCELLED
    elif row.state != cameras.PENDING or row.channel == cameras.ONLINE:  # a paid request waits for its decision
        raise HTTPException(status.HTTP_409_CONFLICT, f"request_{row.state}")
    else:
        row.state = cameras.WITHDRAWN
    await audit.record(session, actor=user.actor, action="org.camera_request.withdraw", target=f"org:{org.id}")
    out = _request_out(row)
    await session.commit()
    return out


@router.post("/orgs/{org_id}/camera-licenses/redeem", response_model=LicenseOut)
async def redeem(org_id: uuid.UUID, body: RedeemIn, user: CurrentUser, session: Session) -> LicenseOut:
    """Enter a code received by e-mail: its devices warn from today for its months."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN, lock=True)
    try:
        lic = await cameras.redeem(session, org, body.code, user.user_id)
    except HTTPException as exc:
        if exc.detail == "code_expired":
            await session.commit()  # keep the code's lapsed state
        raise
    await audit.record(
        session,
        actor=user.actor,
        action="org.camera_license.redeem",
        target=f"org:{org.id}",
        details={"license": str(lic.id), "devices": lic.seats, "months": lic.months},
    )
    out = _license_out(lic)
    await session.commit()
    return out


# ---------------------------------------------------------------- the issuing office


def _scoped(query, principal: Principal, gouvernorat: int | None):  # type: ignore[no-untyped-def]
    if not principal.is_national:
        return query.where(Organization.gouvernorat_code == principal.gouvernorat_code)
    if gouvernorat is not None:
        return query.where(Organization.gouvernorat_code == gouvernorat)
    return query


@staff_router.get("/requests", response_model=RequestPage)
async def staff_requests(
    principal: OrgReader,
    session: Session,
    state: Literal["awaiting_payment", "pending", "approved", "rejected", "withdrawn", "cancelled", "all"] = "pending",
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> RequestPage:
    query = select(CameraRequest, Organization).join(Organization, Organization.id == CameraRequest.org_id)
    if state != "all":
        query = query.where(CameraRequest.state == state)
    query = _scoped(query, principal, gouvernorat)
    rows = (await session.execute(query.order_by(CameraRequest.submitted_at.desc()).limit(limit))).all()
    await audit.record(session, actor=actor_of(principal), action="camera_request.list", target="camera-requests")
    paid = await _latest_payments(session, [r.id for r, _ in rows])
    page = RequestPage(
        items=[_request_out(r, o, paid.get(r.id)) for r, o in rows], can_issue=await _can_issue(session, principal)
    )
    await session.commit()
    return page


async def _staff_request(
    session: AsyncSession, principal: Principal, request_id: uuid.UUID
) -> tuple[CameraRequest, Organization]:
    row = (
        await session.execute(
            select(CameraRequest, Organization)
            .join(Organization, Organization.id == CameraRequest.org_id)
            .where(CameraRequest.id == request_id)
            .with_for_update(of=CameraRequest)
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    request, org = row
    _in_scope(principal, org)
    if request.state != cameras.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, f"request_{request.state}")
    return request, org


@staff_router.post("/requests/{request_id}/approve", response_model=list[LicenseOut])
async def approve(
    request_id: uuid.UUID, body: ApproveIn, principal: IssuerCandidate, session: Session
) -> list[LicenseOut]:
    """Approve a paid request: the system generates one code per line and mails them to the institution."""
    await _check_issuer(session, principal)
    request, org = await _staff_request(session, principal, request_id)
    submitter = await session.get(Member, (org.id, request.submitted_by))
    address = cameras.contact_address(org, submitter.email if submitter else None)
    if address is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "org_without_email")
    payment_ref = body.payment_ref or request.payment_ref
    if payment_ref is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "payment_ref_required")
    actor = actor_of(principal)
    issued = await cameras.approve(session, org, request, actor, payment_ref, address)
    await audit.record(
        session,
        actor=actor,
        action="camera_request.approve",
        target=f"org:{org.id}",
        details={"request": str(request.id), "licenses": [str(lic.id) for lic, _ in issued]},
    )
    out = [_license_out(lic, org, request.reference) for lic, _ in issued]
    await session.commit()
    return out


@staff_router.post("/requests/{request_id}/reject", response_model=RequestOut)
async def reject(request_id: uuid.UUID, body: ReasonIn, principal: IssuerCandidate, session: Session) -> RequestOut:
    await _check_issuer(session, principal)
    request, org = await _staff_request(session, principal, request_id)
    actor = actor_of(principal)
    await cameras.reject(session, org, request, actor, body.reason)
    await audit.record(
        session,
        actor=actor,
        action="camera_request.reject",
        target=f"org:{org.id}",
        details={"request": str(request.id)},
    )
    out = _request_out(request, org)
    await session.commit()
    return out


@staff_router.get("", response_model=LicensePage)
async def staff_licenses(
    principal: OrgReader,
    session: Session,
    state: Literal["issued", "active", "ended", "revoked", "lapsed", "all"] = "all",
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> LicensePage:
    query = (
        select(CameraLicense, Organization, CameraRequest.reference)
        .join(Organization, Organization.id == CameraLicense.org_id)
        .join(CameraRequest, CameraRequest.id == CameraLicense.request_id)
    )
    if state != "all":
        query = query.where(CameraLicense.state == state)
    query = _scoped(query, principal, gouvernorat)
    rows = (await session.execute(query.order_by(CameraLicense.issued_at.desc()).limit(limit))).all()
    await audit.record(session, actor=actor_of(principal), action="camera_license.list", target="camera-licenses")
    page = LicensePage(
        items=[_license_out(lic, o, ref) for lic, o, ref in rows], can_issue=await _can_issue(session, principal)
    )
    await session.commit()
    return page


@staff_router.post("/{license_id}/revoke", response_model=LicenseOut)
async def revoke(license_id: uuid.UUID, body: ReasonIn, principal: IssuerCandidate, session: Session) -> LicenseOut:
    """Withdraw an activation (a code not used yet, or an active licence): its devices stop warning at once."""
    await _check_issuer(session, principal)
    row = (
        await session.execute(
            select(CameraLicense, Organization)
            .join(Organization, Organization.id == CameraLicense.org_id)
            .where(CameraLicense.id == license_id)
            .with_for_update(of=CameraLicense)
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    lic, org = row
    _in_scope(principal, org)
    if lic.state not in (cameras.ISSUED, cameras.ACTIVE):
        raise HTTPException(status.HTTP_409_CONFLICT, f"license_{lic.state}")
    actor = actor_of(principal)
    await cameras.revoke(session, lic, actor, body.reason)
    await audit.record(
        session, actor=actor, action="camera_license.revoke", target=f"org:{org.id}", details={"license": str(lic.id)}
    )
    out = _license_out(lic, org)
    await session.commit()
    return out


# ---------------------------------------------------------------- the auditor's panel (Yamen 2026-11-15)


class AuditRowOut(BaseModel):
    id: uuid.UUID
    created_at: datetime
    paid_at: datetime | None
    org_id: uuid.UUID
    org_name: str
    org_identifier: str
    gouvernorat_code: int | None
    gouvernorat_name: str | None
    request_id: uuid.UUID
    request_state: str
    devices: int
    bridge: bool
    months: list[int]
    provider: str
    provider_ref: str | None
    amount_millimes: int
    state: str
    amount_matches: bool
    issued: bool
    flags: list[str]


class PriceChangeOut(BaseModel):
    at: datetime
    actor: str
    reason: str | None
    before: Any
    after: Any


class AuditOut(BaseModel):
    date_from: date
    date_to: date
    items: list[AuditRowOut]
    totals: dict[str, dict[str, int]]
    flagged: int
    truncated: bool
    prices: dict[str, Any]
    prices_updated_by: str | None
    prices_updated_at: datetime | None
    price_changes: list[PriceChangeOut]


async def _check_auditor(session: AsyncSession, principal: Principal) -> None:
    if not {r.value for r in principal.roles} & await payments_audit.auditor_roles(session):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_payment_auditor")


async def _audit_report(
    session: AsyncSession,
    principal: Principal,
    date_from: date | None,
    date_to: date | None,
    gouvernorat: int | None,
    state: str | None,
    provider: str | None,
) -> payments_audit.Report:
    await _check_auditor(session, principal)
    end = date_to or datetime.now(UTC).date()
    start = date_from or end - timedelta(days=30)
    if start > end or (end - start).days > 366:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "period_invalid")
    scope = gouvernorat if principal.is_national else principal.gouvernorat_code
    return await payments_audit.report(session, start, end, scope, state, provider)


AuditState = Literal["created", "paid", "failed", "cancelled", "refund_due", "refunded"]
AuditProvider = Literal["sim", "clictopay", "konnect"]


@staff_router.get("/payments", response_model=AuditOut)
async def payments_audit_panel(
    principal: AuditorCandidate,
    session: Session,
    date_from: date | None = None,
    date_to: date | None = None,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    state: AuditState | None = None,
    provider: AuditProvider | None = None,
) -> AuditOut:
    """The auditor's panel: the payments of a period (30 days by default) with their checks, the totals by state,
    the price list in force and each change of it."""
    found = await _audit_report(session, principal, date_from, date_to, gouvernorat, state, provider)
    await audit.record(
        session,
        actor=actor_of(principal),
        action="camera_payment.audit",
        target="camera-payments",
        details={"from": str(found.date_from), "to": str(found.date_to), "rows": len(found.rows)},
    )
    out = AuditOut(
        date_from=found.date_from,
        date_to=found.date_to,
        items=[AuditRowOut.model_validate(row, from_attributes=True) for row in found.rows],
        totals=found.totals,
        flagged=found.flagged,
        truncated=found.truncated,
        prices=found.prices,
        prices_updated_by=found.prices_updated_by,
        prices_updated_at=found.prices_updated_at,
        price_changes=[PriceChangeOut.model_validate(c, from_attributes=True) for c in found.price_changes],
    )
    await session.commit()
    return out


@staff_router.get("/payments/export")
async def payments_audit_export(
    principal: AuditorCandidate,
    session: Session,
    format: Literal["xlsx", "pdf"] = "xlsx",
    date_from: date | None = None,
    date_to: date | None = None,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    state: AuditState | None = None,
    provider: AuditProvider | None = None,
) -> Response:
    """The same panel as an Excel workbook (payments, totals, prices) or a PDF with the printed footer."""
    found = await _audit_report(session, principal, date_from, date_to, gouvernorat, state, provider)
    await audit.record(
        session,
        actor=actor_of(principal),
        action="camera_payment.export",
        target="camera-payments",
        details={"from": str(found.date_from), "to": str(found.date_to), "rows": len(found.rows), "format": format},
    )
    await session.commit()
    stem = f"ehimaya-camera-payments-{found.date_from}-{found.date_to}"
    if format == "xlsx":
        return Response(
            payments_audit.render_xlsx(found),
            media_type="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
            headers={"Content-Disposition": f'attachment; filename="{stem}.xlsx"'},
        )
    return Response(
        payments_audit.render_pdf(found),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{stem}.pdf"'},
    )


@staff_router.post("/payments/{payment_id}/refunded", response_model=AuditRowOut)
async def payment_refunded(
    payment_id: uuid.UUID, body: ReasonIn, principal: AuditorCandidate, session: Session
) -> AuditRowOut:
    """The auditor records that a payment due back (paid after a cancellation, or a rejected paid request) was
    refunded at the provider; the reason holds the refund's reference."""
    await _check_auditor(session, principal)
    async with as_system(session):
        row = (
            await session.execute(
                select(CameraPayment, Organization)
                .join(Organization, Organization.id == CameraPayment.org_id)
                .where(CameraPayment.id == payment_id)
                .with_for_update(of=CameraPayment)
            )
        ).first()
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
        payment, org = row
        _in_scope(principal, org)
        if payment.state != payments.REFUND_DUE:
            raise HTTPException(status.HTTP_409_CONFLICT, f"payment_{payment.state}")
        payment.state, payment.updated_at = payments.REFUNDED, datetime.now(UTC)
        await session.flush()
    await audit.record(
        session,
        actor=actor_of(principal),
        action="camera_payment.refunded",
        target=f"org:{org.id}",
        reason=body.reason,
        details={"payment": str(payment.id), "millimes": payment.amount_millimes},
    )
    found = await payments_audit.report(
        session, payment.created_at.date(), payment.created_at.date(), org.gouvernorat_code
    )
    out = next(AuditRowOut.model_validate(r, from_attributes=True) for r in found.rows if r.id == payment.id)
    await session.commit()
    return out


@staff_router.get("/cameras", response_model=InventoryOut)
async def inventory(
    principal: OrgReader,
    session: Session,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
) -> InventoryOut:
    """Every institution's camera in scope with its state (active, trial, not activated, Civil Protection's), for the
    inventory table and the interactive map's layer."""
    now = datetime.now(UTC)
    geom = cast(LiveStream.last_location, Geometry)
    query = (
        select(LiveStream, Organization, func.ST_Y(geom), func.ST_X(geom))
        .join(Organization, Organization.id == LiveStream.org_id)
        .where(LiveStream.source == "camera", LiveStream.status.in_(cameras.OPEN_STREAM))
    )
    query = _scoped(query, principal, gouvernorat)
    rows = (await session.execute(query.order_by(Organization.name, LiveStream.created_at).limit(5000))).all()
    org_ids = {o.id for _, o, _, _ in rows}
    licences: dict[uuid.UUID, list[CameraLicense]] = {}
    trials: dict[uuid.UUID, CameraTrial] = {}
    if org_ids:
        for lic in await session.scalars(
            select(CameraLicense).where(CameraLicense.org_id.in_(org_ids), CameraLicense.state == cameras.ACTIVE)
        ):
            licences.setdefault(lic.org_id, []).append(lic)
        for trial in await session.scalars(select(CameraTrial).where(CameraTrial.org_id.in_(org_ids))):
            if trial.org_id is not None:
                trials[trial.org_id] = trial
    per_org: dict[uuid.UUID, list[LiveStream]] = {}
    for stream, org, _, _ in rows:
        per_org.setdefault(org.id, []).append(stream)
    states: dict[uuid.UUID, cameras.CameraState] = {}
    for oid, group in per_org.items():
        states.update(cameras.assign(group, trials.get(oid), licences.get(oid, []), now))
    items: list[InventoryItem] = []
    counts = {"active": 0, "trial": 0, "inactive": 0, "cp": 0}
    for stream, org, lat, lon in rows:
        state = states[stream.id]
        counts[state.state] += 1
        items.append(
            InventoryItem(
                **_camera_out(stream, state).model_dump(),
                org_id=org.id,
                org_name=org.name,
                gouvernorat_code=org.gouvernorat_code,
                lat=lat,
                lon=lon,
            )
        )
    await audit.record(session, actor=actor_of(principal), action="camera_license.inventory", target="camera-licenses")
    await session.commit()
    return InventoryOut(items=items, counts=counts)


# ---------------------------------------------------------------- the payment provider's side (no sign-in)


_PAGE = """<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width,initial-scale=1"><title>e-Himaya</title>
<style>
body{{font-family:system-ui,"Noto Sans Arabic",sans-serif;background:#f5f7fb;color:#182038;margin:0;padding:24px}}
main{{max-width:480px;margin:40px auto;background:#fff;border:1px solid #e3e7ef;border-radius:18px;padding:24px}}
h1{{font-size:22px;margin:0 0 8px}}p{{line-height:1.7}}
.sim{{background:#fff4dc;color:#8a5a00;border-radius:999px;padding:2px 10px;font-weight:700;font-size:13px}}
button{{font:inherit;font-size:16px;padding:12px 18px;border-radius:12px;border:0;margin:6px 0;width:100%}}
.pay{{background:#188038;color:#fff}}.fail{{background:#e3e7ef}}
</style></head><body><main>{body}</main></body></html>"""


async def _payment(session: AsyncSession, payment_id: uuid.UUID) -> CameraPayment:
    row = await session.scalar(select(CameraPayment).where(CameraPayment.id == payment_id).with_for_update())
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


@payments_router.get("/return/{payment_id}", response_class=HTMLResponse, include_in_schema=False)
async def payment_return(payment_id: uuid.UUID, session: Session) -> HTMLResponse:
    """Where the provider sends the payer back: the API asks the provider, then says what happened."""
    async with as_system(session):
        payment = await payments.check(session, await _payment(session, payment_id))
        state = payment.state
    await session.commit()
    if state == payments.PAID:
        text = (
            "<h1>تمّ الدفع · Paiement reçu</h1><p>تصلكم رموز التفعيل بالبريد الإلكتروني. عودوا إلى تطبيق ء-حماية.</p>"
            "<p>Les codes d'activation vous parviennent par e-mail. Revenez à l'application e-Himaya.</p>"
        )
    elif state == payments.CREATED:
        text = "<h1>الدفع قيد التأكيد · Paiement en cours</h1><p>عودوا إلى التطبيق بعد قليل.</p>"
    else:
        text = "<h1>لم يتمّ الدفع · Paiement non abouti</h1><p>يمكنكم إعادة المحاولة من التطبيق.</p>"
    return HTMLResponse(_PAGE.format(body=text))


@payments_router.api_route("/notify/{payment_id}", methods=["GET", "POST"], include_in_schema=False)
async def payment_notify(payment_id: uuid.UUID, session: Session) -> dict[str, bool]:
    """The provider's call (webhook): its content is ignored; the API asks the provider itself."""
    async with as_system(session):
        await payments.check(session, await _payment(session, payment_id))
    await session.commit()
    return {"ok": True}


def _sim_only() -> None:
    if get_settings().payment_provider != "sim":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


@payments_router.get("/sim/{payment_id}", response_class=HTMLResponse, include_in_schema=False)
async def sim_checkout(payment_id: uuid.UUID, session: Session) -> HTMLResponse:
    """SIMULATION: the checkout page of the simulated provider (never in production)."""
    _sim_only()
    async with as_system(session):
        payment = await _payment(session, payment_id)
        amount = payment.amount_millimes / 1000
    await session.commit()
    body = (
        '<p><span class="sim">[SIM] محاكاة · simulation</span></p>'
        f"<h1>دفع إلكتروني · Paiement en ligne</h1><p>المبلغ · Montant : <b>{amount:,.3f} TND</b></p>"
        "<p>صفحة محاكاة لبوابة الدفع: لا تُطلب بطاقة ولا يُقتطع أي مبلغ.</p>"
        f'<form method="post" action="{payment_id}/paid"><button class="pay">ادفع · Payer [SIM]</button></form>'
        f'<form method="post" action="{payment_id}/failed">'
        '<button class="fail">رفض البطاقة · Refus [SIM]</button></form>'
    )
    return HTMLResponse(_PAGE.format(body=body))


@payments_router.post("/sim/{payment_id}/{outcome}", include_in_schema=False)
async def sim_settle(
    payment_id: uuid.UUID, outcome: Literal["paid", "failed"], session: Session, request: Request
) -> RedirectResponse:
    """SIMULATION: the simulated provider's answer, then back to the return page like a real provider."""
    _sim_only()
    async with as_system(session):
        payment = await _payment(session, payment_id)
        await payments.settle(session, payment, outcome)
    await session.commit()
    return RedirectResponse(f"{get_settings().api_public_url}/api/v1/payments/return/{payment_id}", status_code=303)
