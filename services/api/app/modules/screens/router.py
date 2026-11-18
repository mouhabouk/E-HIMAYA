"""OS17 routes (docs/phase-os17/design-os17.md).

The dashboard (``/api/v1/staff/screens``, tab «شاشات العرض» of the fleet page): the screens of the caller's scope, the
pairing of a television by the code it shows, its settings, its preview, its revocation; and what the room writes for
the screens (the cards of important facts and the lines of the news bar).

The television (``/api/v1/screen``, no agent sign-in): it asks for a code, collects its own token once a room chief
typed that code, then reads its board with the token. The axis stopped for everyone, or the display hidden for
everyone in its gouvernorat, answers 403 ``screen_stopped`` and the television says so; nothing is deleted.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from pydantic import BaseModel, ConfigDict, Field, StringConstraints, model_validator
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system, get_session
from app.core.ratelimit import enforce, opaque
from app.core.security import Principal, require_roles
from app.modules.audit import service as audit
from app.modules.ops.models import Unit
from app.modules.screens import domain, service
from app.modules.screens.models import DisplayItem, DisplayItemKind, DisplayKindHidden, DisplayPairing, DisplayScreen

staff_router = APIRouter(prefix="/api/v1/staff/screens", tags=["staff", "screens"])
device_router = APIRouter(prefix="/api/v1/screen", tags=["screens"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*domain.READ_ROLES))]
Manager = Annotated[Principal, Depends(require_roles(*domain.MANAGE_ROLES))]
Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]
Text = Annotated[str, StringConstraints(strip_whitespace=True, max_length=domain.TEXT_MAX)]
PAIR_LIMIT, PAIR_WINDOW_S = 12, 600
CLAIM_LIMIT, CLAIM_WINDOW_S = 20, 600


def _not_found() -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


def _scope(principal: Principal, code: int | None) -> None:
    """A gouvernorat's screens, axes and items are its own (Yamen 2026-11-17: «لا دخل لباقي الجهات بإعدادات جهات
    أخرى»); what has no gouvernorat (the central room's screen, axes and lines) is the central room's."""
    allowed = principal.is_national if code is None else principal.can_access_gouvernorat(code)
    if not allowed:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")


def _own(principal: Principal, code: int | None) -> None:
    """What a room changes is its own: a gouvernorat its screens, axes and lines; the central room its own screen,
    the national axes and its directives. The central room reads every gouvernorat's bar but changes none of it
    (Yamen 2026-11-17)."""
    _scope(principal, code)
    if code is not None and principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "screen_regional")


def _govs(code: int | None) -> list[int] | None:
    return [code] if code is not None else None


async def _unit(session: AsyncSession, principal: Principal, unit_id: uuid.UUID) -> Unit:
    unit = await session.get(Unit, unit_id)
    if unit is None:
        raise _not_found()
    _scope(principal, unit.gouvernorat_code)
    return unit


async def _screen(session: AsyncSession, principal: Principal, screen_id: uuid.UUID) -> DisplayScreen:
    screen = await session.get(DisplayScreen, screen_id)
    if screen is None or screen.revoked_at is not None:
        raise _not_found()
    _scope(principal, screen.gouvernorat_code)
    return screen


async def _units_of(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, Unit]:
    if not ids:
        return {}
    return {u.id: u for u in await session.scalars(select(Unit).where(Unit.id.in_(ids)))}


# ---------------------------------------------------------------- the dashboard: screens


class PairIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    code: Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=12)]
    name: Name
    content: domain.Content = "centre"
    unit_id: uuid.UUID | None = None
    gouvernorat_code: int | None = Field(default=None, ge=1, le=99)
    settings: domain.ScreenSettings = Field(default_factory=domain.ScreenSettings)

    @model_validator(mode="after")
    def _target(self) -> "PairIn":
        if self.content == "centre" and self.unit_id is None:
            raise ValueError("a centre screen names its centre")
        return self


class ScreenPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    name: Name | None = None
    settings: domain.ScreenSettings | None = None


@staff_router.get("")
async def screens(
    principal: Reader, session: Session, gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None
) -> list[dict[str, Any]]:
    """The screens of the caller's scope (a regional caller: their gouvernorat)."""
    q = select(DisplayScreen).where(DisplayScreen.revoked_at.is_(None)).order_by(DisplayScreen.created_at)
    if gouvernorat is not None:
        _scope(principal, gouvernorat)
        q = q.where(DisplayScreen.gouvernorat_code == gouvernorat)
    elif not principal.is_national:
        q = q.where(DisplayScreen.gouvernorat_code == principal.gouvernorat_code)
    rows = list(await session.scalars(q))
    units = await _units_of(session, {s.unit_id for s in rows if s.unit_id})
    now = datetime.now(UTC)
    return [service.screen_out(s, units.get(s.unit_id) if s.unit_id else None, now) for s in rows]


@staff_router.post("", status_code=status.HTTP_201_CREATED)
async def pair(principal: Manager, session: Session, body: PairIn) -> dict[str, Any]:
    """«ربط شاشة»: the code the television shows binds it to a centre (or to the gouvernorat) of the caller's scope."""
    await enforce(f"screen-claim:{opaque(principal.subject)}", CLAIM_LIMIT, CLAIM_WINDOW_S)
    code = domain.normalise_code(body.code)
    if code is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "screen_code_invalid")
    now = datetime.now(UTC)
    unit = None
    gouvernorat: int | None
    if body.content == "centre":
        assert body.unit_id is not None
        unit = await _unit(session, principal, body.unit_id)
        gouvernorat = unit.gouvernorat_code
    elif body.content == "national":
        _scope(principal, None)
        gouvernorat = None
    else:
        gouvernorat = body.gouvernorat_code or principal.gouvernorat_code or 0
        if not gouvernorat:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
        _scope(principal, gouvernorat)
    pairing = await session.scalar(
        select(DisplayPairing).where(DisplayPairing.code_hash == domain.fingerprint(code)).with_for_update()
    )
    if pairing is None or pairing.expires_at <= now:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "screen_code_unknown")
    if pairing.screen_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "screen_code_used")
    screen = DisplayScreen(
        name=body.name,
        content=body.content,
        unit_id=unit.id if unit else None,
        gouvernorat_code=gouvernorat,
        settings=body.settings.model_dump(),
        paired_by=audit.actor_of(principal),
        paired_by_name=audit.name_of(principal),
        device_label=pairing.device_label,
    )
    session.add(screen)
    await session.flush()
    pairing.screen_id = screen.id
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.pair",
        target=str(screen.id),
        details={"content": screen.content, "unit_id": str(unit.id) if unit else None},
        gouvernorats=_govs(gouvernorat),
    )
    await session.commit()
    await session.refresh(screen)
    return service.screen_out(screen, unit, now)


@staff_router.patch("/{screen_id}")
async def update(principal: Reader, session: Session, screen_id: uuid.UUID, body: ScreenPatch) -> dict[str, Any]:
    screen = await _screen(session, principal, screen_id)
    _own(principal, screen.gouvernorat_code)
    if body.version != screen.version:
        raise HTTPException(status.HTTP_409_CONFLICT, "version_conflict")
    if body.name is not None:
        screen.name = body.name
    if body.settings is not None:
        screen.settings = body.settings.model_dump()
    screen.version += 1
    screen.updated_at = datetime.now(UTC)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.update",
        target=str(screen.id),
        gouvernorats=_govs(screen.gouvernorat_code),
    )
    await session.commit()
    units = await _units_of(session, {screen.unit_id} if screen.unit_id else set())
    return service.screen_out(screen, units.get(screen.unit_id) if screen.unit_id else None, datetime.now(UTC))


@staff_router.delete("/{screen_id}", status_code=status.HTTP_204_NO_CONTENT)
async def revoke(principal: Manager, session: Session, screen_id: uuid.UUID) -> Response:
    """«سحب الربط»: the device's token stops at once; the television goes back to its pairing code."""
    screen = await _screen(session, principal, screen_id)
    screen.revoked_at = datetime.now(UTC)
    screen.revoked_by_name = audit.name_of(principal)
    screen.token_hash = None
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.revoke",
        target=str(screen.id),
        gouvernorats=_govs(screen.gouvernorat_code),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@staff_router.get("/{screen_id}/board")
async def preview(principal: Reader, session: Session, screen_id: uuid.UUID) -> dict[str, Any]:
    """«معاينة»: what the screen shows now, as the room sees it from the dashboard."""
    screen = await _screen(session, principal, screen_id)
    async with as_system(session):
        return await service.board(session, screen)


# ---------------------------------------------------------------- the dashboard: what the room writes


class ItemText(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=domain.TEXT_MAX)]
    fr: Text | None = None
    en: Text | None = None


KindKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,39}$")]
KindName = Annotated[str, StringConstraints(strip_whitespace=True, max_length=domain.KIND_NAME_MAX)]


class KindNames(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=domain.KIND_NAME_MAX)]
    fr: KindName | None = None
    en: KindName | None = None


class KindIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: KindNames
    place: domain.Place = "ticker"
    tone: domain.Tone = "navy"
    icon: domain.IconName = "campaign"
    # The central room only: an axis whose lines draw the eye (a band on the board, first in the bar).
    urgent: bool = False


class KindPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    name: KindNames | None = None
    place: domain.Place | None = None
    tone: domain.Tone | None = None
    icon: domain.IconName | None = None
    sort: int | None = Field(default=None, ge=0, le=999)
    active: bool | None = None


@staff_router.get("/kinds")
async def kinds(
    principal: Reader, session: Session, gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None
) -> list[dict[str, Any]]:
    """The axes a room writes under, in their order: the national ones and those of its gouvernorat (a national
    caller without a gouvernorat: every axis)."""
    q = (
        select(DisplayItemKind)
        .where(DisplayItemKind.removed_at.is_(None))
        .order_by(DisplayItemKind.sort, DisplayItemKind.key)
    )
    g = gouvernorat if gouvernorat is not None else (None if principal.is_national else principal.gouvernorat_code)
    if g is not None:
        _scope(principal, g)
        q = q.where(or_(DisplayItemKind.gouvernorat_code.is_(None), DisplayItemKind.gouvernorat_code == g))
    hidden = await _hidden(session, g)
    return [service.kind_out(k) | {"hidden": k.key in hidden} for k in await session.scalars(q)]


async def _hidden(session: AsyncSession, room: int | None) -> set[str]:
    """The built-in axes a room (a gouvernorat, or None: the central room) hid for itself."""
    rows = await session.scalars(
        select(DisplayKindHidden.kind).where(DisplayKindHidden.gouvernorat_code.is_not_distinct_from(room))
    )
    return set(rows)


def _room(principal: Principal) -> int | None:
    """The room of a manager: their gouvernorat, or None for the central room."""
    if principal.is_national:
        return None
    if principal.gouvernorat_code is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    return principal.gouvernorat_code


async def _withdraw_under(session: AsyncSession, principal: Principal, kind: str, room: int | None) -> int:
    """The cascade (Yamen 2026-11-18): the lines of this room only, still on the screens under the axis, are withdrawn
    one by one, each in the audit; no other room's line is touched."""
    now = datetime.now(UTC)
    name = audit.name_of(principal)
    lines = await session.scalars(
        select(DisplayItem).where(
            DisplayItem.kind == kind, DisplayItem.gouvernorat_code.is_not_distinct_from(room), service.live(now)
        )
    )
    count = 0
    for item in lines:
        item.withdrawn_at = now
        item.withdrawn_by_name = name
        count += 1
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="screen.item_withdraw",
            target=str(item.id),
            details={"cascade": kind},
            gouvernorats=_govs(item.gouvernorat_code) or item.targets,
        )
    return count


@staff_router.post("/kinds/{kind_key}/hide", status_code=status.HTTP_204_NO_CONTENT)
async def hide_kind(principal: Manager, session: Session, kind_key: KindKey) -> Response:
    """«إخفاء عندنا» (Yamen 2026-11-18): a room hides a built-in axis for itself, after a warning; its own lines under
    it are withdrawn, the other rooms keep the axis and their lines."""
    room = _room(principal)
    kind = await session.get(DisplayItemKind, kind_key)
    if kind is None or kind.removed_at is not None:
        raise _not_found()
    if not kind.builtin or kind.urgent:
        raise HTTPException(status.HTTP_409_CONFLICT, "screen_kind_not_builtin")
    if kind_key in await _hidden(session, room):
        return Response(status_code=status.HTTP_204_NO_CONTENT)
    withdrawn = await _withdraw_under(session, principal, kind.key, room)
    session.add(DisplayKindHidden(kind=kind.key, gouvernorat_code=room, hidden_by_name=audit.name_of(principal)))
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.kind_hide",
        target=kind.key,
        details={"withdrawn": withdrawn},
        gouvernorats=_govs(room),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@staff_router.delete("/kinds/{kind_key}/hide", status_code=status.HTTP_204_NO_CONTENT)
async def show_kind(principal: Manager, session: Session, kind_key: KindKey) -> Response:
    """«إظهار»: the room takes the built-in axis back."""
    room = _room(principal)
    row = await session.scalar(
        select(DisplayKindHidden).where(
            DisplayKindHidden.kind == kind_key, DisplayKindHidden.gouvernorat_code.is_not_distinct_from(room)
        )
    )
    if row is None:
        raise _not_found()
    await session.delete(row)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.kind_show",
        target=kind_key,
        gouvernorats=_govs(room),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@staff_router.post("/kinds", status_code=status.HTTP_201_CREATED)
async def add_kind(principal: Manager, session: Session, body: KindIn) -> dict[str, Any]:
    """«إضافة محور»: a regional manager adds an axis of their gouvernorat only; the central room a national one."""
    gouvernorat = None if principal.is_national else principal.gouvernorat_code
    if principal.is_national is False and gouvernorat is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    if body.urgent and gouvernorat is not None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "screen_kind_central")
    last = await session.scalar(select(func.max(DisplayItemKind.sort)))
    kind = DisplayItemKind(
        key=f"k_{uuid.uuid4().hex[:10]}",
        name={k: v for k, v in body.name.model_dump().items() if v},
        place=body.place,
        tone=body.tone,
        icon=body.icon,
        sort=min(999, (last or 0) + 10),
        active=True,
        builtin=False,
        urgent=body.urgent,
        gouvernorat_code=gouvernorat,
        updated_by_name=audit.name_of(principal),
    )
    session.add(kind)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.kind_add",
        target=kind.key,
        details={"place": kind.place, "urgent": kind.urgent},
        gouvernorats=_govs(gouvernorat),
    )
    await session.commit()
    await session.refresh(kind)
    return service.kind_out(kind)


@staff_router.patch("/kinds/{kind_key}")
async def update_kind(principal: Manager, session: Session, kind_key: KindKey, body: KindPatch) -> dict[str, Any]:
    """Rename a kind, change its tone, icon, place or order, or set it aside (its items stay)."""
    kind = await session.get(DisplayItemKind, kind_key)
    if kind is None or kind.removed_at is not None:
        raise _not_found()
    # A national axis is the central room's; a gouvernorat's axis is its own.
    _own(principal, kind.gouvernorat_code)
    if kind.version != body.version:
        raise HTTPException(status.HTTP_409_CONFLICT, "version_conflict")
    changes = body.model_dump(exclude_unset=True, exclude={"version"})
    if "name" in changes and body.name is not None:
        kind.name = {k: v for k, v in body.name.model_dump().items() if v}
    for field in ("place", "tone", "icon", "sort", "active"):
        value = getattr(body, field)
        if field in changes and value is not None:
            setattr(kind, field, value)
    kind.version += 1
    kind.updated_by_name = audit.name_of(principal)
    kind.updated_at = datetime.now(UTC)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.kind_update",
        target=kind.key,
        details={"fields": sorted(changes)},
        gouvernorats=_govs(kind.gouvernorat_code),
    )
    await session.commit()
    await session.refresh(kind)
    return service.kind_out(kind)


@staff_router.delete("/kinds/{kind_key}", status_code=status.HTTP_204_NO_CONTENT)
async def remove_kind(principal: Manager, session: Session, kind_key: KindKey) -> Response:
    """«حذف محور» in cascade (Yamen 2026-11-18): the room takes away an axis it added, after a warning; the lines of
    this room still on the screens under it are withdrawn one by one. An axis is one room's (a gouvernorat's, or the
    central room's), so no other room's lines are touched. A built-in axis is only set aside."""
    kind = await session.get(DisplayItemKind, kind_key)
    if kind is None or kind.removed_at is not None:
        raise _not_found()
    _own(principal, kind.gouvernorat_code)
    if kind.builtin:
        raise HTTPException(status.HTTP_409_CONFLICT, "screen_kind_builtin")
    withdrawn = await _withdraw_under(session, principal, kind.key, kind.gouvernorat_code)
    now = datetime.now(UTC)
    kind.removed_at = now
    kind.active = False
    kind.version += 1
    kind.updated_by_name = audit.name_of(principal)
    kind.updated_at = now
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.kind_remove",
        target=kind.key,
        details={"withdrawn": withdrawn},
        gouvernorats=_govs(kind.gouvernorat_code),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _active_kind(session: AsyncSession, key: str, gouvernorat: int | None) -> DisplayItemKind:
    """An axis a line of this gouvernorat (None: of the central room) may be written under: active, national or of
    this gouvernorat; an urgent axis, or one the central room added, for the central room's lines only
    (Yamen 2026-11-18). The built-in axes stay common to every room."""
    kind = await session.get(DisplayItemKind, key)
    if (
        kind is None
        or not kind.active
        or kind.removed_at is not None
        or kind.gouvernorat_code not in (None, gouvernorat)
    ):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "screen_kind_unknown")
    if gouvernorat is not None and (kind.urgent or (kind.gouvernorat_code is None and not kind.builtin)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "screen_kind_central")
    if kind.key in await _hidden(session, gouvernorat):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "screen_kind_unknown")
    return kind


class ItemIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: KindKey
    text: ItemText
    unit_id: uuid.UUID | None = None
    gouvernorat_code: int | None = Field(default=None, ge=1, le=99)
    # The central room: the gouvernorats a line goes to, or all of them.
    targets: list[Annotated[int, Field(ge=1, le=99)]] | None = Field(default=None, max_length=30)
    everywhere: bool = False
    starts_at: datetime | None = None
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def _period(self) -> "ItemIn":
        if self.ends_at is not None and self.starts_at is not None and self.ends_at <= self.starts_at:
            raise ValueError("ends before it starts")
        return self


@staff_router.get("/items")
async def items(
    principal: Reader, session: Session, gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None
) -> list[dict[str, Any]]:
    """What is on the screens now or later (withdrawn and ended items are left out)."""
    now = datetime.now(UTC)
    q = select(DisplayItem).where(service.live(now)).order_by(DisplayItem.starts_at.desc()).limit(200)
    # A gouvernorat reads its own lines and the central room's sent to it; the central room reads them all.
    g = gouvernorat if gouvernorat is not None else (None if principal.is_national else principal.gouvernorat_code)
    if g is not None:
        _scope(principal, g)
        q = q.where(service.seen_by(g))
    rows = list(await session.scalars(q))
    units = await _units_of(session, {i.unit_id for i in rows if i.unit_id})
    return [service.item_out(i, units.get(i.unit_id) if i.unit_id else None) for i in rows]


@staff_router.post("/items", status_code=status.HTTP_201_CREATED)
async def add_item(principal: Reader, session: Session, body: ItemIn) -> dict[str, Any]:
    """A room agent writes for the screens: an important fact (a card) or a line of the news bar. A gouvernorat writes
    for its own screens; the central room for one gouvernorat, several, or all of them."""
    unit = None
    gouvernorat: int | None
    targets: list[int] | None = None
    if body.unit_id is not None:
        unit = await _unit(session, principal, body.unit_id)
        gouvernorat = unit.gouvernorat_code
    elif principal.is_national:
        gouvernorat = None
        if not body.everywhere:
            targets = sorted(set(body.targets or ([body.gouvernorat_code] if body.gouvernorat_code else [])))
            if not targets:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    else:
        if body.everywhere or body.targets:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
        gouvernorat = body.gouvernorat_code or principal.gouvernorat_code or 0
        if not gouvernorat:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
        _scope(principal, gouvernorat)
    await _active_kind(session, body.kind, gouvernorat)
    now = datetime.now(UTC)
    text = {k: v for k, v in body.text.model_dump().items() if v}
    item = DisplayItem(
        gouvernorat_code=gouvernorat,
        targets=targets,
        unit_id=unit.id if unit else None,
        kind=body.kind,
        text=text,
        starts_at=body.starts_at or now,
        ends_at=body.ends_at,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(item)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.item_add",
        target=str(item.id),
        details={"kind": item.kind, "central": gouvernorat is None, "everywhere": body.everywhere},
        gouvernorats=_govs(gouvernorat) or targets,
    )
    await session.commit()
    await session.refresh(item)
    return service.item_out(item, unit)


class ItemPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    version: int
    kind: KindKey | None = None
    text: ItemText | None = None
    ends_at: datetime | None = None
    # The central room narrows (or widens) the gouvernorats its line goes to; an empty list is a withdrawal.
    targets: list[Annotated[int, Field(ge=1, le=99)]] | None = Field(default=None, min_length=1, max_length=30)
    everywhere: bool = False


@staff_router.patch("/items/{item_id}")
async def update_item(principal: Reader, session: Session, item_id: uuid.UUID, body: ItemPatch) -> dict[str, Any]:
    """«تحيين»: the room corrects a line, changes its kind or its end; the screens show it at their next reading."""
    item = await session.get(DisplayItem, item_id)
    if item is None or item.withdrawn_at is not None:
        raise _not_found()
    _own(principal, item.gouvernorat_code)
    if item.version != body.version:
        raise HTTPException(status.HTTP_409_CONFLICT, "version_conflict")
    changes = body.model_dump(exclude_unset=True, exclude={"version"})
    if body.kind is not None:
        await _active_kind(session, body.kind, item.gouvernorat_code)
        item.kind = body.kind
    if body.text is not None:
        item.text = {k: v for k, v in body.text.model_dump().items() if v}
    if "ends_at" in changes:
        if body.ends_at is not None and body.ends_at <= item.starts_at:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_period")
        item.ends_at = body.ends_at
    before = item.targets
    if body.targets is not None or body.everywhere:
        # Only the central room's line has gouvernorats to go to (Yamen 2026-11-18: take one gouvernorat off it).
        if item.gouvernorat_code is not None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "screen_targets_central")
        item.targets = None if body.everywhere else sorted(set(body.targets or []))
    now = datetime.now(UTC)
    item.version += 1
    item.updated_at = now
    item.updated_by_name = audit.name_of(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.item_update",
        target=str(item.id),
        details={"fields": sorted(changes), "kind": item.kind},
        gouvernorats=_govs(item.gouvernorat_code) or sorted(set(before or []) | set(item.targets or [])) or None,
    )
    await session.commit()
    await session.refresh(item)
    unit = await session.get(Unit, item.unit_id) if item.unit_id else None
    return service.item_out(item, unit)


@staff_router.delete("/items/{item_id}", status_code=status.HTTP_204_NO_CONTENT)
async def withdraw_item(principal: Reader, session: Session, item_id: uuid.UUID) -> Response:
    item = await session.get(DisplayItem, item_id)
    if item is None or item.withdrawn_at is not None:
        raise _not_found()
    _own(principal, item.gouvernorat_code)
    item.withdrawn_at = datetime.now(UTC)
    item.withdrawn_by_name = audit.name_of(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="screen.item_withdraw",
        target=str(item.id),
        gouvernorats=_govs(item.gouvernorat_code),
    )
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- the television


def _client(request: Request) -> str:
    return opaque(request.client.host if request.client else "unknown")


def _device_label(user_agent: str | None) -> str | None:
    if not user_agent:
        return None
    ua = user_agent.lower()
    for needle, label in (
        ("android tv", "Android TV"),
        ("smart-tv", "Smart TV"),
        ("smarttv", "Smart TV"),
        ("tizen", "Samsung TV"),
        ("webos", "LG TV"),
        ("crkey", "Chromecast"),
        ("firefox", "Firefox"),
        ("edg/", "Edge"),
        ("chrome", "Chrome"),
        ("safari", "Safari"),
    ):
        if needle in ua:
            return label
    return None


@device_router.post("/pairings", status_code=status.HTTP_201_CREATED)
async def new_pairing(
    request: Request, session: Session, user_agent: Annotated[str | None, Header()] = None
) -> dict[str, Any]:
    """The television asks for a code to show (valid ten minutes) and keeps the secret that collects its token."""
    await enforce(f"screen-pair:{_client(request)}", PAIR_LIMIT, PAIR_WINDOW_S)
    if await features_off():
        raise HTTPException(status.HTTP_403_FORBIDDEN, "screen_stopped")
    now = datetime.now(UTC)
    secret = domain.new_secret()
    async with as_system(session):
        for _ in range(5):
            code = domain.new_code()
            taken = await session.scalar(
                select(DisplayPairing.id).where(DisplayPairing.code_hash == domain.fingerprint(code))
            )
            if taken is None:
                break
        else:  # pragma: no cover - 31^6 codes
            raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "try_again")
        pairing = DisplayPairing(
            code_hash=domain.fingerprint(code),
            secret_hash=domain.fingerprint(secret),
            expires_at=now + domain.PAIRING_TTL,
            device_label=_device_label(user_agent),
        )
        session.add(pairing)
        await session.flush()
        pid = pairing.id
    await session.commit()
    return {"id": str(pid), "code": domain.shown_code(code), "secret": secret, "expires_at": now + domain.PAIRING_TTL}


@device_router.get("/pairings/{pairing_id}")
async def pairing_state(
    request: Request,
    session: Session,
    pairing_id: uuid.UUID,
    x_pairing_secret: Annotated[str, Header(max_length=100)],
) -> dict[str, Any]:
    """«waiting» until the code is typed, then «paired» with the device token, given once; «expired» after."""
    await enforce(f"screen-poll:{_client(request)}", 240, 600)
    now = datetime.now(UTC)
    async with as_system(session):
        pairing = await session.get(DisplayPairing, pairing_id, with_for_update=True)
        if pairing is None or not _same(pairing.secret_hash, domain.fingerprint(x_pairing_secret)):
            raise _not_found()
        if pairing.screen_id is None:
            return {"status": "expired" if pairing.expires_at <= now else "waiting"}
        if pairing.delivered_at is not None:
            return {"status": "expired"}
        screen = await session.get(DisplayScreen, pairing.screen_id)
        if screen is None or screen.revoked_at is not None:
            return {"status": "expired"}
        token = domain.new_secret()
        screen.token_hash = domain.fingerprint(token)
        screen.last_seen_at = now
        pairing.delivered_at = now
        name = screen.name
    await session.commit()
    return {"status": "paired", "token": token, "name": name}


def _same(a: str, b: str) -> bool:
    import hmac

    return hmac.compare_digest(a, b)


async def features_off() -> bool:
    from app.modules.features import service as features

    return await features.off(domain.AXIS)


@device_router.get("/board")
async def device_board(
    request: Request,
    session: Session,
    x_screen_token: Annotated[str, Header(max_length=100)],
) -> dict[str, Any]:
    """The board of the screen holding this token (its centre or its gouvernorat only)."""
    await enforce(f"screen-board:{_client(request)}", 120, 60)
    now = datetime.now(UTC)
    async with as_system(session):
        screen = await session.scalar(
            select(DisplayScreen).where(
                DisplayScreen.token_hash == domain.fingerprint(x_screen_token), DisplayScreen.revoked_at.is_(None)
            )
        )
        if screen is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "screen_unpaired")
        if await service.stopped(screen.gouvernorat_code, now):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "screen_stopped")
        if screen.last_seen_at is None or now - screen.last_seen_at >= domain.SEEN_EVERY:
            screen.last_seen_at = now
        out = await service.board(session, screen, now)
    await session.commit()
    return out
