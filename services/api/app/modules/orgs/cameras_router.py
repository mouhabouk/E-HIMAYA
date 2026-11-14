"""Early-warning cameras: the institution's side (its app) and the issuing office's side (the dashboard), see
``app.modules.orgs.cameras``.

``router`` (an institution's members): the cameras and their state, the trial, the written requests and the codes.
Its administrators add a camera (its bridge's key and publish token are shown once), send a request, withdraw a
pending one and enter a code.

``staff_router``: the institutions readers (the room, the prevention service) see the requests, the licences and the
inventory of every institution's cameras in their scope (the map layer reads it too); the roles the system
administrator named issuers (``orgs.license_issuers``) approve, reject and revoke.
"""

import uuid
from datetime import UTC, date, datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from geoalchemy2 import Geometry
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import as_system, get_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.audit.service import actor_of
from app.modules.orgs import cameras, service
from app.modules.orgs.domain import OrgRole
from app.modules.orgs.models import CameraLicense, CameraRequest, CameraTrial, Member, Organization
from app.modules.orgs.service import CurrentUser
from app.modules.orgs.staff_router import ORG_READ_ROLES
from app.modules.settings import service as settings_service
from app.modules.settings.domain import ISSUER_CHOICES
from app.modules.streams import camera_events
from app.modules.streams import service as streams
from app.modules.streams.domain import Source
from app.modules.streams.models import LiveStream
from app.modules.streams.schemas import FixedSourceOut

router = APIRouter(prefix="/api/v1", tags=["institutions"])
staff_router = APIRouter(prefix="/api/v1/staff/camera-licenses", tags=["staff-institutions"])

Session = Annotated[AsyncSession, Depends(get_session)]
# The institutions' readers, and whichever role the system administrator may name issuer (it must see what it decides).
OrgReader = Annotated[Principal, Depends(require_roles(*dict.fromkeys((*ORG_READ_ROLES, *ISSUER_CHOICES))))]
# Who may be named an issuer; the setting picks among them (checked in the handler).
IssuerCandidate = Annotated[Principal, Depends(require_roles(*ISSUER_CHOICES))]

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
    created_at: datetime


class TrialOut(BaseModel):
    serial_number: str
    started_at: datetime
    ends_at: datetime
    days_left: int


class LineIn(BaseModel):
    serials: list[Serial] = Field(min_length=1, max_length=50)
    months: int = Field(ge=1, le=60)


class RequestIn(BaseModel):
    reference: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]
    letter_date: date
    lines: list[LineIn] = Field(min_length=1, max_length=10)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class LineOut(BaseModel):
    serials: list[str]
    months: int


class RequestOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str | None = None
    gouvernorat_code: int | None = None
    reference: str
    letter_date: date
    lines: list[LineOut]
    devices: int
    note: str | None
    state: Literal["pending", "approved", "rejected", "withdrawn"]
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
    # The institution never had a trial: its first camera opens one.
    trial_available: bool
    trial_days: int
    cameras: list[CameraOut]
    licenses: list[LicenseOut]
    requests: list[RequestOut]


class AddedOut(BaseModel):
    camera: CameraOut
    bridge: FixedSourceOut
    # The bridge's whole ``bridge.json`` (docs/guides/camera-bridge.md §7), shown once: the technician only fills in
    # the camera's local address, make and password before copying it to /etc/ehimaya-bridge/bridge.json.
    bridge_config: dict[str, Any]


class RedeemIn(BaseModel):
    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=16, max_length=40)]


class ApproveIn(BaseModel):
    # The number of the receipt of the payment, kept with the decision.
    payment_ref: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=60)]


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
        created_at=stream.created_at,
    )


def _request_out(row: CameraRequest, org: Organization | None = None) -> RequestOut:
    return RequestOut(
        id=row.id,
        org_id=row.org_id,
        org_name=org.name if org else None,
        gouvernorat_code=org.gouvernorat_code if org else None,
        reference=row.reference,
        letter_date=row.letter_date,
        lines=[LineOut(serials=list(line["serials"]), months=int(line["months"])) for line in row.lines],
        devices=sum(len(line["serials"]) for line in row.lines),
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
        devices=len(row.serials),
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
        trial_days=await settings_service.threshold(session, "orgs.camera_trial_days"),
        cameras=[_camera_out(s, cameras.state_of(s, own_trial, licences, now)) for s in streams],
        licenses=[_license_out(lic) for lic in licences],
        requests=[_request_out(r) for r in requests],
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
    licences = list(await session.scalars(select(CameraLicense).where(CameraLicense.org_id == org.id)))
    own_trial = trial or await cameras.trial_of(session, org)
    camera = _camera_out(stream, cameras.state_of(stream, own_trial, licences, now))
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
        "queue": "/var/lib/ehimaya-bridge/queue.sqlite3",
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


@router.post("/orgs/{org_id}/camera-requests", response_model=RequestOut, status_code=status.HTTP_201_CREATED)
async def send_request(org_id: uuid.UUID, body: RequestIn, user: CurrentUser, session: Session) -> RequestOut:
    """The written request: the formal letter's reference and date, and its lines (serial numbers and months)."""
    org, _ = await service.membership(session, user, org_id, OrgRole.ADMIN)
    service.require_active(org)
    if body.letter_date > datetime.now(UTC).date():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "letter_in_future")
    lines = cameras.clean_lines([line.model_dump() for line in body.lines])
    row = CameraRequest(
        org_id=org.id,
        reference=body.reference,
        letter_date=body.letter_date,
        lines=lines,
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
        details={"request": str(row.id), "lines": len(lines), "devices": sum(len(x["serials"]) for x in lines)},
    )
    out = _request_out(row)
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
    if row.state != cameras.PENDING:
        raise HTTPException(status.HTTP_409_CONFLICT, f"request_{row.state}")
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
        details={"license": str(lic.id), "devices": len(lic.serials), "months": lic.months},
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
    state: Literal["pending", "approved", "rejected", "withdrawn", "all"] = "pending",
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 100,
) -> RequestPage:
    query = select(CameraRequest, Organization).join(Organization, Organization.id == CameraRequest.org_id)
    if state != "all":
        query = query.where(CameraRequest.state == state)
    query = _scoped(query, principal, gouvernorat)
    rows = (await session.execute(query.order_by(CameraRequest.submitted_at.desc()).limit(limit))).all()
    await audit.record(session, actor=actor_of(principal), action="camera_request.list", target="camera-requests")
    page = RequestPage(items=[_request_out(r, o) for r, o in rows], can_issue=await _can_issue(session, principal))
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
    actor = actor_of(principal)
    issued = await cameras.approve(session, org, request, actor, body.payment_ref, address)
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
    items: list[InventoryItem] = []
    counts = {"active": 0, "trial": 0, "inactive": 0, "cp": 0}
    for stream, org, lat, lon in rows:
        state = cameras.state_of(stream, trials.get(org.id), licences.get(org.id, []), now)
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
