"""OS11 routes (``/api/v1/staff/tracking``, tab «أجهزة التتبع» of the fleet page and the vehicle card of the map).

* The link (national, system administrator): the Traccar address, its read-only token (written, never read back),
  on or off, the transfer mode (pull or push) and the push secret (shown once), the thresholds; a test; reading the
  devices now.
* The push receiver (``/api/v1/tracking/traccar/positions``, outside the staff realm): Traccar's ``forward.url``, with
  the secret as a bearer token; it answers 404 while the link is off, in pull mode or its axis is stopped.
* The devices: the list of the caller's gouvernorat (all of them for a national account), the vehicle each one is on,
  a device ignored («not ours»); the Traccar groups and their gouvernorat.
* The vehicle card and its path, for the vehicles of the caller's gouvernorat (all of them for the central room and the
  inspector general), as the vehicles layer of the interactive map.
"""

import json
import secrets
import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field
from sqlalchemy import delete, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session, get_system_session
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.ops.models import Resource, Unit
from app.modules.tracking import domain, service
from app.modules.tracking.client import TraccarClient, TraccarError, check_url
from app.modules.tracking.models import Device, Fix, Group

router = APIRouter(prefix="/api/v1/staff/tracking", tags=["staff", "tracking"])
push_router = APIRouter(tags=["tracking"])
PUSH_PATH = "/api/v1/tracking/traccar/positions"
SystemSession = Annotated[AsyncSession, Depends(get_system_session)]
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.READ_ROLES))]
Admin = Annotated[Principal, Depends(require_roles(*domain.LINK_ROLES))]
Matcher = Annotated[Principal, Depends(require_roles(*domain.MATCH_ROLES))]
CardReader = Annotated[Principal, Depends(require_roles(*domain.CARD_ROLES))]


IDEA = "idea.tracking"


def _national(principal: Principal) -> None:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")


# ---------------------------------------------------------------- the link


class LinkOut(BaseModel):
    base_url: str | None
    token_set: bool
    enabled: bool
    mode: str
    push_secret_set: bool
    last_push_at: datetime | None
    poll_s: int
    silence_s: int
    divergence_m: int
    down_after_s: int
    stale_days: int
    server_version: str | None
    last_ok_at: datetime | None
    last_error: str | None
    last_error_at: datetime | None
    last_fix_at: datetime | None
    down_since: datetime | None
    devices_synced_at: datetime | None
    updated_by_name: str | None
    updated_at: datetime
    devices: int
    linked: int
    unmatched: int


class LinkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_url: str | None = Field(default=None, max_length=200)
    # Left out: the stored token stays; an empty string removes it.
    token: str | None = Field(default=None, max_length=400)
    enabled: bool | None = None
    mode: Literal["pull", "push"] | None = None
    poll_s: int | None = Field(default=None, ge=15, le=600)
    silence_s: int | None = Field(default=None, ge=30, le=3600)
    divergence_m: int | None = Field(default=None, ge=100, le=5000)
    down_after_s: int | None = Field(default=None, ge=60, le=3600)
    stale_days: int | None = Field(default=None, ge=1, le=90)


class TestIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    base_url: str | None = Field(default=None, max_length=200)
    token: str | None = Field(default=None, max_length=400)


class TestOut(BaseModel):
    ok: bool
    error: str | None = None
    version: str | None = None
    devices: int | None = None
    groups: int | None = None


async def _link_out(session: AsyncSession) -> LinkOut:
    row = await service.link(session)
    devices = list(await session.scalars(select(Device)))
    return LinkOut(
        base_url=row.base_url,
        token_set=bool(row.token),
        enabled=row.enabled,
        mode=row.mode,
        push_secret_set=bool(row.push_secret_hash),
        last_push_at=row.last_push_at,
        poll_s=row.poll_s,
        silence_s=row.silence_s,
        divergence_m=row.divergence_m,
        down_after_s=row.down_after_s,
        stale_days=row.stale_days,
        server_version=row.server_version,
        last_ok_at=row.last_ok_at,
        last_error=row.last_error,
        last_error_at=row.last_error_at,
        last_fix_at=row.last_fix_at,
        down_since=row.down_since,
        devices_synced_at=row.devices_synced_at,
        updated_by_name=row.updated_by_name,
        updated_at=row.updated_at,
        devices=len(devices),
        linked=sum(1 for d in devices if d.resource_id is not None),
        unmatched=sum(1 for d in devices if d.resource_id is None and not d.ignored),
    )


@router.get("/link", response_model=LinkOut)
async def get_link(principal: Reader, session: Session) -> LinkOut:
    return await _link_out(session)


@router.put("/link", response_model=LinkOut)
async def put_link(principal: Admin, session: Session, body: LinkIn) -> LinkOut:
    _national(principal)
    row = await service.link(session)
    changed: list[str] = []
    if body.base_url is not None:
        try:
            row.base_url = check_url(body.base_url) if body.base_url.strip() else None
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "traccar_url_https") from exc
        changed.append("base_url")
    if body.token is not None:
        row.token = body.token.strip() or None
        changed.append("token")
    for name in ("enabled", "mode", "poll_s", "silence_s", "divergence_m", "down_after_s", "stale_days"):
        value = getattr(body, name)
        if value is not None and value != getattr(row, name):
            setattr(row, name, value)
            changed.append(name)
    if row.enabled and (not row.base_url or not row.token):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "traccar_link_incomplete")
    if row.enabled and row.mode == "push" and not row.push_secret_hash:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "push_secret_missing")
    row.updated_by_name = audit.name_of(principal)
    row.updated_at = service.now()
    # The token itself never reaches the journal, only that it changed.
    await audit.record(session, actor=audit.actor_of(principal), action="tracking.link", details={"changed": changed})
    await session.commit()
    return await _link_out(session)


class SecretOut(BaseModel):
    # Shown once: written in traccar.xml as forward.header «Authorization: Bearer <secret>»; only its hash is kept.
    secret: str
    forward_url: str
    header: str


@router.post("/link/push-secret", response_model=SecretOut)
async def new_push_secret(principal: Admin, session: Session, request: Request) -> SecretOut:
    """A new push secret (the old one stops at once). Shown once, never stored in clear."""
    _national(principal)
    row = await service.link(session)
    secret = secrets.token_urlsafe(domain.PUSH_SECRET_BYTES)
    row.push_secret_hash = domain.secret_hash(secret)
    row.updated_by_name = audit.name_of(principal)
    row.updated_at = service.now()
    await audit.record(session, actor=audit.actor_of(principal), action="tracking.push_secret")
    await session.commit()
    base = str(request.base_url).rstrip("/")
    return SecretOut(secret=secret, forward_url=f"{base}{PUSH_PATH}", header=f"Authorization: Bearer {secret}")


@router.post("/link/test", response_model=TestOut)
async def test_link(principal: Admin, session: Session, body: TestIn) -> TestOut:
    _national(principal)
    row = await service.link(session)
    url = body.base_url or row.base_url
    token = body.token or row.token
    if not url or not token:
        return TestOut(ok=False, error="traccar_link_incomplete")
    try:
        client = TraccarClient(url, token)
        server = await client.server()
        devices = await client.devices()
        groups = await client.groups()
    except ValueError:
        return TestOut(ok=False, error="traccar_url_https")
    except TraccarError as exc:
        return TestOut(ok=False, error=exc.code)
    version = str(server.get("version") or "")[:20] or None
    if not body.base_url and not body.token:
        row.server_version = version
        await session.commit()
    return TestOut(ok=True, version=version, devices=len(devices), groups=len(groups))


@router.post("/sync", response_model=LinkOut)
async def sync_now(principal: Admin, session: Session) -> LinkOut:
    _national(principal)
    row = await service.link(session)
    client = service.client_of(row)
    if client is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "traccar_link_incomplete")
    at = service.now()
    try:
        await service.sync_devices(session, client, at)
    except TraccarError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"traccar_{exc.code}") from exc
    row.devices_synced_at = at
    await audit.record(session, actor=audit.actor_of(principal), action="tracking.sync")
    await session.commit()
    return await _link_out(session)


# ---------------------------------------------------------------- devices and groups


class DeviceOut(BaseModel):
    traccar_id: int
    unique_id: str
    name: str
    model: str | None
    category: str | None
    group_id: int | None
    group_name: str | None
    traccar_state: str | None
    last_update: datetime | None
    disabled: bool
    ignored: bool
    gouvernorat_code: int | None
    resource_id: uuid.UUID | None
    resource_label: str | None
    resource_code: str | None
    unit_name: str | None
    matched_by: str | None
    fix_at: datetime | None
    # A device that did not talk for more than the link's «stale_days».
    stale: bool


class DeviceIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    resource_id: uuid.UUID | None = None
    # true: «not ours», no vehicle; false: back in the list.
    ignored: bool | None = None
    unlink: bool = False


class GroupOut(BaseModel):
    traccar_id: int
    name: str
    gouvernorat_code: int | None
    set_by: str
    devices: int


class GroupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")
    gouvernorat_code: int | None


async def _devices(session: AsyncSession, principal: Principal, only: int | None = None) -> list[DeviceOut]:
    row = await service.link(session)
    groups = {g.traccar_id: g for g in await session.scalars(select(Group))}
    q = (
        select(Device, Resource, Unit, Fix.at)
        .outerjoin(Resource, Resource.id == Device.resource_id)
        .outerjoin(Unit, Unit.id == Resource.unit_id)
        .outerjoin(Fix, Fix.resource_id == Device.resource_id)
        .order_by(Device.name)
    )
    if only is not None:
        q = q.where(Device.traccar_id == only)
    if not principal.is_national:
        q = q.where(Device.gouvernorat_code == principal.gouvernorat_code)
    at = service.now()
    out: list[DeviceOut] = []
    for d, r, u, fix_at in await session.execute(q):
        g = groups.get(d.group_id) if d.group_id is not None else None
        seen = d.last_update or fix_at
        out.append(
            DeviceOut(
                traccar_id=d.traccar_id,
                unique_id=d.unique_id,
                name=d.name,
                model=d.model,
                category=d.category,
                group_id=d.group_id,
                group_name=g.name if g else None,
                traccar_state=d.traccar_state,
                last_update=d.last_update,
                disabled=d.disabled,
                ignored=d.ignored,
                gouvernorat_code=d.gouvernorat_code,
                resource_id=d.resource_id,
                resource_label=r.label if r else None,
                resource_code=r.code if r else None,
                unit_name=u.name_ar if u else None,
                matched_by=d.matched_by,
                fix_at=fix_at,
                stale=seen is None or (at - seen).days >= row.stale_days,
            )
        )
    return out


@router.get("/devices", response_model=list[DeviceOut])
async def list_devices(principal: Reader, session: Session) -> list[DeviceOut]:
    return await _devices(session, principal)


@router.get(
    "/devices/export",
    response_class=Response,
    responses={200: {"content": {m.split(";")[0]: {} for m in table_export.MEDIA_TYPES.values()}}},
)
async def export_devices(
    principal: Reader, session: Session, format: Annotated[table_export.Format, Query()] = "xlsx"
) -> Response:
    """The devices tab in CSV, Excel or PDF (the export rule of the platform)."""
    rows = [
        [
            d.name,
            d.unique_id,
            d.group_name,
            d.gouvernorat_code,
            d.resource_code,
            d.resource_label,
            d.unit_name,
            {"auto": "آلي", "admin": "يدوي"}.get(d.matched_by or "", "تجاهل" if d.ignored else "غير مربوط"),
            d.traccar_state,
            d.fix_at or d.last_update,
            d.stale,
        ]
        for d in await _devices(session, principal)
    ]
    header = [
        "الجهاز",
        "المعرّف",
        "المجموعة",
        "الولاية",
        "الرقم الداخلي",
        "الوسيلة",
        "الوحدة",
        "الربط",
        "الحالة",
        "آخر موقع",
        "صامت",
    ]
    scope = "وطني" if principal.is_national else f"الولاية {principal.gouvernorat_code}"
    return table_export.respond(
        table_export.single("أجهزة التتبع (Traccar)", header, rows, scope), format, "tracking-devices"
    )


@router.patch("/devices/{traccar_id}", response_model=DeviceOut)
async def patch_device(principal: Matcher, session: Session, traccar_id: int, body: DeviceIn) -> DeviceOut:
    device = await session.get(Device, traccar_id, with_for_update=True)
    if device is None or not (
        principal.is_national
        or (device.gouvernorat_code is not None and device.gouvernorat_code == principal.gouvernorat_code)
    ):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    before = device.resource_id
    if body.unlink or body.ignored:
        device.resource_id, device.matched_by = None, None
    if body.ignored is not None:
        device.ignored = body.ignored
    if body.resource_id is not None:
        found = (
            await session.execute(
                select(Resource, Unit.gouvernorat_code)
                .join(Unit, Unit.id == Resource.unit_id)
                .where(Resource.id == body.resource_id, Resource.retired_on.is_(None))
            )
        ).first()
        if found is None or not principal.can_access_gouvernorat(found[1]):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "resource_not_found")
        other = await session.scalar(
            select(Device).where(Device.resource_id == body.resource_id, Device.traccar_id != traccar_id)
        )
        if other is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "vehicle_has_device")
        device.resource_id, device.matched_by, device.ignored = body.resource_id, "admin", False
        device.gouvernorat_code = int(found[1])
    if before is not None and before != device.resource_id:
        await service.set_positioning(session, before, "phone")
        await session.execute(delete(Fix).where(Fix.resource_id == before))
    if device.resource_id is not None and before != device.resource_id:
        await service.set_positioning(session, device.resource_id, "gps")
    device.updated_by_name = audit.name_of(principal)
    device.updated_at = service.now()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="tracking.device",
        target=str(traccar_id),
        details={"resource_id": str(device.resource_id) if device.resource_id else None, "ignored": device.ignored},
        gouvernorats=[device.gouvernorat_code] if device.gouvernorat_code else None,
    )
    await session.commit()
    return (await _devices(session, principal, traccar_id))[0]


@router.get("/groups", response_model=list[GroupOut])
async def list_groups(principal: Admin, session: Session) -> list[GroupOut]:
    _national(principal)
    counts: dict[int, int] = {}
    for gid in await session.scalars(select(Device.group_id)):
        if gid is not None:
            counts[gid] = counts.get(gid, 0) + 1
    return [
        GroupOut(
            traccar_id=g.traccar_id,
            name=g.name,
            gouvernorat_code=g.gouvernorat_code,
            set_by=g.set_by,
            devices=counts.get(g.traccar_id, 0),
        )
        for g in await session.scalars(select(Group).order_by(Group.name))
    ]


@router.patch("/groups/{traccar_id}", response_model=GroupOut)
async def patch_group(principal: Admin, session: Session, traccar_id: int, body: GroupIn) -> GroupOut:
    _national(principal)
    group = await session.get(Group, traccar_id, with_for_update=True)
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    group.gouvernorat_code, group.set_by, group.updated_at = body.gouvernorat_code, "admin", service.now()
    for d in await session.scalars(select(Device).where(Device.group_id == traccar_id, Device.resource_id.is_(None))):
        d.gouvernorat_code = body.gouvernorat_code
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="tracking.group",
        target=str(traccar_id),
        details={"gouvernorat_code": body.gouvernorat_code},
    )
    await session.commit()
    n = len(list(await session.scalars(select(Device.traccar_id).where(Device.group_id == traccar_id))))
    return GroupOut(
        traccar_id=group.traccar_id,
        name=group.name,
        gouvernorat_code=group.gouvernorat_code,
        set_by=group.set_by,
        devices=n,
    )


# ---------------------------------------------------------------- the vehicle card and its path


class CardOut(BaseModel):
    id: uuid.UUID
    label: str
    code: str | None
    kind: str
    status: str
    year: int | None
    plate: str | None
    unit_name: str
    gouvernorat_code: int
    location: dict[str, float] | None
    location_at: datetime | None
    # "tracker" (the vehicle's device), "phone" (the leader's phone), or None when never placed.
    location_source: str | None
    # How it is placed, from its fleet card: "gps", "phone" or "none".
    positioning: str
    odometer_km: int | None
    device: dict[str, Any] | None
    tracker: dict[str, Any] | None
    mission: dict[str, Any] | None
    divergence_m: int | None
    # OS11 package B: {corrected, oil_state, oil_left_km, plan_km}, or None (no oil plan, or the oil tab stopped).
    upkeep: dict[str, Any] | None = None


class PathOut(BaseModel):
    points: list[dict[str, Any]]
    km: float
    available: bool


@router.get("/vehicles/{resource_id}", response_model=CardOut)
async def vehicle_card(principal: CardReader, session: Session, resource_id: uuid.UUID) -> CardOut:
    return CardOut(**await service.card(session, principal, resource_id))


@router.get("/vehicles/{resource_id}/path", response_model=PathOut)
async def vehicle_path(
    principal: CardReader,
    session: Session,
    resource_id: uuid.UUID,
    start: Annotated[datetime, Query(alias="from")],
    end: Annotated[datetime, Query(alias="to")],
) -> PathOut:
    return PathOut(**await service.path(session, principal, resource_id, start, end))


# ---------------------------------------------------------------- push mode (Traccar's forward.url)


class PushOut(BaseModel):
    status: str


@push_router.post(PUSH_PATH, response_model=PushOut)
async def traccar_push(
    request: Request,
    session: SystemSession,
    authorization: Annotated[str | None, Header(max_length=200)] = None,
) -> PushOut:
    row = await service.link(session)
    if not row.enabled or row.mode != "push" or await features.off(IDEA):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if not domain.push_secret_ok(row.push_secret_hash, authorization):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_secret")
    raw = await request.body()
    if len(raw) > domain.PUSH_MAX_BODY:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "too_large")
    try:
        body = json.loads(raw)
    except ValueError as exc:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_body") from exc
    if not isinstance(body, dict):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_body")
    outcome = await service.receive(session, body, service.now())
    await session.commit()
    return PushOut(status=outcome)
