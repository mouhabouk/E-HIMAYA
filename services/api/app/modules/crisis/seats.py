"""The partner bodies' seats in the crisis committee (0156, Yamen 2026-12-04, partner roles proposal, part five).

While crisis management is active on an axis (the head of the central room's activation, crisis_command), the room
that manages the axis opens a seat for each body the crisis needs: the body, its sub-unit (maritime guard, land guard,
public security ...), its field of intervention (the whole crisis area, the coast, listed delegations, or on order
only) and the incident categories it receives. The seat is given to a member of the body (its account inside the
platform) or to a named person reached by phone.

* Updates: each seat writes structured updates on its own field only (done, means engaged, needs, difficulties, tally),
  shared with the other seats or for the committee only. A body reached by phone has its update recorded by the room.
* Automatic attachment: a switch of the axis, off by default (it changes the rule «nothing is attached automatically»).
  On, an intervention inside the axis area, of a category that fits its kind and opened after the axis, is attached by
  itself (the room still detaches it with a written reason, as before).
* Routing: every intervention attached to the axis is routed to the active seats whose field covers it, for
  information or as a request to intervene (the axis' choice); the body records its receipt.
* Freezing: a seat whose role is over is frozen with its reason (its updates stay); when the crisis ends, the loop
  freezes the seats still open. The axis closed, everything is read-only (closed/rules.py).

Defaults of the proposal's open questions (to be confirmed by Yamen): a body's request to another body goes through
the room (no direct channel between bodies); a body never sees our teams' positions, the reporter or another body's
committee-only updates.
"""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from fastapi import status
from pydantic import BaseModel, Field, StringConstraints, model_validator
from sqlalchemy import and_, exists, func, or_, select, text, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.crisis import domain
from app.modules.crisis.models import Axis, AxisIncident, Dismissal, Seat, SeatRouting, SeatUpdate
from app.modules.crisis.service import add_event, attach, codes_of, conflict, error, not_found, now
from app.modules.crisis_command.models import Activation
from app.modules.geo.models import Delegation
from app.modules.liaison.models import Body, BodyAccount
from app.modules.ops.models import CasualtyCount, Incident

Zone = Literal["crisis_area", "coast", "delegations", "on_order"]
Route = Literal["info", "request"]
Visibility = Literal["shared", "committee"]
Channel = Literal["system", "phone", "radio"]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]
LongText = Annotated[Text, StringConstraints(max_length=2000)]

#: Every incident category a seat may receive (those the axes know).
#: Not a category: every intervention with casualties (injured, dead or trapped), whatever its category; the field of
#: the regional health directorate (Yamen, 2026-12-04), which receives the counts only, never an identity.
CASUALTIES = "casualties"
CATEGORIES: frozenset[str] = frozenset().union(*domain.COMPATIBLE.values()) | {CASUALTIES}
#: The means a seat counts (persons, vehicles, aircraft, boats, machines).
MEANS = ("personnel", "vehicles", "aircraft", "boats", "machines")
#: A coastal intervention: within this distance of a beach of the coastal system.
COAST_M = 3000
#: The interventions the automatic attachment takes in one pass for one axis.
AUTO_BATCH = 50
SYSTEM_NAME = "الإلحاق الآلي"


class Preset(BaseModel):
    """A sub-unit and its field, proposed when a seat is opened (the proposal's table); the room adjusts it."""

    body_hint: str
    sub_unit: str
    zone: Zone
    zone_label: str
    categories: list[str]


PRESETS: tuple[Preset, ...] = (
    Preset(
        body_hint="الحرس الوطني",
        sub_unit="الحرس البري",
        zone="crisis_area",
        zone_label="خارج المناطق البلدية (الطرقات بين المدن، الأرياف)",
        categories=["traffic_accident", "landslide", "sos"],
    ),
    Preset(
        body_hint="الحرس الوطني",
        sub_unit="الحرس البحري",
        zone="coast",
        zone_label="الشريط الساحلي والموانئ والبحر",
        categories=["drowning"],
    ),
    Preset(
        body_hint="الشرطة",
        sub_unit="الأمن العمومي والمرور",
        zone="delegations",
        zone_label="داخل المناطق البلدية",
        categories=["traffic_accident", "sos"],
    ),
    Preset(
        body_hint="الجيش الوطني",
        sub_unit="الهندسة",
        zone="on_order",
        zone_label="حيث يُطلب فقط: يصله ما يوجّهه المدير بأمر",
        categories=[],
    ),
    Preset(
        body_hint="إدارة الغابات",
        sub_unit="الدائرة الجهوية للغابات",
        zone="crisis_area",
        zone_label="المجال الغابي وحزامه",
        categories=["fire"],
    ),
    Preset(
        body_hint="التجهيز",
        sub_unit="الطرقات والمنشآت المائية",
        zone="crisis_area",
        zone_label="الطرقات المرقّمة والجسور ومساحة الأزمة",
        categories=["landslide", "flood"],
    ),
    Preset(
        body_hint="الصحة",
        sub_unit="الإدارة الجهوية للصحة",
        zone="crisis_area",
        zone_label="كامل مساحة الأزمة: مستشفيات الولاية والتنسيق مع SAMU",
        categories=["medical", "chemical_leak", CASUALTIES],
    ),
)


# ---------------------------------------------------------------- shapes


class SeatIn(BaseModel):
    body_id: uuid.UUID
    sub_unit: Annotated[Text, StringConstraints(min_length=2, max_length=120)] | None = None
    zone: Zone = "crisis_area"
    zone_label: Annotated[Text, StringConstraints(max_length=200)] | None = None
    delegation_ids: list[int] = Field(default_factory=list, max_length=60)
    categories: list[str] = Field(default_factory=list, max_length=20)
    account_id: uuid.UUID | None = None
    holder_name: Annotated[Text, StringConstraints(min_length=2, max_length=200)] | None = None
    holder_phone: Annotated[Text, StringConstraints(min_length=4, max_length=40)] | None = None


class SeatPatch(BaseModel):
    sub_unit: Annotated[Text, StringConstraints(min_length=2, max_length=120)] | None = None
    zone: Zone | None = None
    zone_label: Annotated[Text, StringConstraints(max_length=200)] | None = None
    delegation_ids: list[int] | None = Field(default=None, max_length=60)
    categories: list[str] | None = Field(default=None, max_length=20)
    account_id: uuid.UUID | None = None
    holder_name: Annotated[Text, StringConstraints(min_length=2, max_length=200)] | None = None
    holder_phone: Annotated[Text, StringConstraints(min_length=4, max_length=40)] | None = None


class SeatFreezeIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=500)]


class AutoAttachIn(BaseModel):
    auto_attach: bool
    auto_route: Route = "info"


class SeatOut(BaseModel):
    id: str
    axis_id: str
    body_id: str
    body_name: str
    sub_unit: str | None
    zone: Zone
    zone_label: str | None
    delegation_ids: list[int]
    delegation_names: list[str]
    categories: list[str]
    account_id: str | None
    holder: str | None
    holder_phone: str | None
    status: Literal["active", "frozen"]
    freeze_reason: str | None
    opened_by_name: str | None
    opened_at: datetime
    updated_by_name: str | None
    updated_at: datetime
    updates: int = 0
    last_update_at: datetime | None = None
    routed: int = 0
    unreceived: int = 0


class SeatsOut(BaseModel):
    crisis_active: bool
    auto_attach: bool
    auto_route: Route
    can_manage: bool
    can_record: bool
    items: list[SeatOut]
    presets: list[Preset]


class Means(BaseModel):
    personnel: int = Field(default=0, ge=0, le=100000)
    vehicles: int = Field(default=0, ge=0, le=10000)
    aircraft: int = Field(default=0, ge=0, le=1000)
    boats: int = Field(default=0, ge=0, le=1000)
    machines: int = Field(default=0, ge=0, le=10000)


class SeatUpdateIn(BaseModel):
    done: LongText | None = None
    means: Means = Field(default_factory=Means)
    needs: LongText | None = None
    difficulties: LongText | None = None
    tally: LongText | None = None
    visibility: Visibility = "shared"
    # The room records a body reached by phone or radio; a member writing from its window is always «system».
    channel: Channel = "phone"

    @model_validator(mode="after")
    def _something(self) -> "SeatUpdateIn":
        texts = [v for v in (self.done, self.needs, self.difficulties, self.tally) if v]
        if not texts and not any(self.means.model_dump().values()):
            raise ValueError("empty_update")
        return self


class SeatArchiveIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=500)]


class SeatUpdateOut(BaseModel):
    id: str
    seat_id: str
    axis_id: str
    body_id: str
    body_name: str
    sub_unit: str | None
    done: str | None
    means: Means
    needs: str | None
    difficulties: str | None
    tally: str | None
    visibility: Visibility
    channel: Channel
    posted_by_name: str | None
    posted_at: datetime
    status: Literal["active", "archived"]
    archive_reason: str | None


class RoutingOut(BaseModel):
    """An intervention routed to a seat: the facts only (no reporter, no title, no team position)."""

    seat_id: str
    body_name: str
    sub_unit: str | None
    incident_id: str
    category: str
    gouvernorat_code: int | None
    delegation: str | None
    lat: float | None
    lon: float | None
    opened_at: datetime
    incident_status: str
    injured: int = 0
    deceased: int = 0
    rescued: int = 0
    mode: Route
    routed_at: datetime
    received_at: datetime | None
    received_by_name: str | None


# ---------------------------------------------------------------- crisis state


def _root(axis: Axis) -> uuid.UUID:
    return axis.parent_id or axis.id


async def crisis_active(session: AsyncSession, axis: Axis) -> bool:
    """Is crisis management active on the axis (or on its national root)?"""
    if axis.status != "open":
        return False
    found = await session.scalar(
        select(Activation.id)
        .where(Activation.state == "active", Activation.axis_id.in_({axis.id, _root(axis)}))
        .limit(1)
    )
    return found is not None


def can_manage(principal: Principal, axis: Axis) -> bool:
    return domain.can_manage_axis(principal, axis.gouvernorat_code)


def can_record(principal: Principal, axis: Axis) -> bool:
    return domain.can_record_bodies(principal, axis.gouvernorat_code)


# ---------------------------------------------------------------- seats


async def _check_seat(session: AsyncSession, seat: Seat) -> None:
    unknown = set(seat.categories) - CATEGORIES
    if unknown:
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_category")
    if len(set(seat.categories)) != len(seat.categories):
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "duplicate_category")
    if seat.zone == "delegations":
        if not seat.delegation_ids:
            raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "delegations_required")
        found = await session.scalar(
            select(func.count()).select_from(Delegation).where(Delegation.id.in_(seat.delegation_ids))
        )
        if found != len(set(seat.delegation_ids)):
            raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_delegation")
    else:
        seat.delegation_ids = []
    if seat.account_id is not None:
        account = await session.get(BodyAccount, seat.account_id)
        if account is None or account.body_id != seat.body_id or account.status != "active":
            raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "account_not_of_body")


async def add(session: AsyncSession, principal: Principal, axis: Axis, body: SeatIn) -> Seat:
    if not await crisis_active(session, axis):
        raise conflict("crisis_not_active")
    partner = await session.get(Body, body.body_id)
    if partner is None or partner.status != "active":
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_body")
    taken = await session.scalar(
        select(Seat.id).where(
            Seat.axis_id == axis.id,
            Seat.body_id == body.body_id,
            Seat.status == "active",
            func.coalesce(Seat.sub_unit, "") == (body.sub_unit or ""),
        )
    )
    if taken is not None:
        raise conflict("seat_taken")
    row = Seat(
        axis_id=axis.id,
        body_id=body.body_id,
        sub_unit=body.sub_unit,
        zone=body.zone,
        zone_label=body.zone_label or None,
        delegation_ids=sorted(set(body.delegation_ids)),
        categories=list(body.categories),
        account_id=body.account_id,
        holder_name=body.holder_name,
        holder_phone=body.holder_phone,
        opened_by=audit.actor_of(principal),
        opened_by_name=audit.name_of(principal),
    )
    await _check_seat(session, row)
    session.add(row)
    await session.flush()
    await add_event(
        session, axis.id, principal, "seat_opened", {"seat_id": str(row.id), "body": partner.name, "sub": row.sub_unit}
    )
    await _audit(session, principal, row, "crisis.seat_opened")
    await session.refresh(row)
    return row


async def get(session: AsyncSession, seat_id: uuid.UUID, *, lock: bool = False) -> Seat:
    row = await session.get(Seat, seat_id, with_for_update=lock)
    if row is None:
        raise not_found("seat_not_found")
    return row


async def edit(session: AsyncSession, principal: Principal, row: Seat, body: SeatPatch) -> Seat:
    if row.status != "active":
        raise conflict("closed_record")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value if value != "" else None)
    if row.delegation_ids is None:
        row.delegation_ids = []
    if row.categories is None:
        row.categories = []
    await _check_seat(session, row)
    row.updated_by_name, row.updated_at = audit.name_of(principal), now()
    await session.flush()
    await _audit(session, principal, row, "crisis.seat_updated")
    await session.refresh(row)
    return row


async def freeze(session: AsyncSession, principal: Principal | None, row: Seat, reason: str) -> Seat:
    if row.status != "active":
        raise conflict("closed_record")
    row.status, row.freeze_reason = "frozen", reason
    row.updated_by_name, row.updated_at = audit.name_of(principal) or SYSTEM_NAME, now()
    await session.flush()
    await add_event(session, row.axis_id, principal, "seat_frozen", {"seat_id": str(row.id), "reason": reason})
    await _audit(session, principal, row, "crisis.seat_frozen")
    return row


async def _audit(session: AsyncSession, principal: Principal | None, row: Seat, action: str) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=action,
        target=f"axis:{row.axis_id}",
        details={"seat_id": str(row.id), "body_id": str(row.body_id), "status": row.status},
    )


async def listing(session: AsyncSession, axis: Axis, q: str | None, frozen: bool) -> list[Seat]:
    query = select(Seat).join(Body, Body.id == Seat.body_id).where(Seat.axis_id == axis.id)
    if not frozen:
        query = query.where(Seat.status == "active")
    term = (q or "").strip()
    if term:
        like = f"%{term}%"
        query = query.where(
            or_(
                Body.name.ilike(like),
                Seat.sub_unit.ilike(like),
                Seat.zone_label.ilike(like),
                Seat.holder_name.ilike(like),
            )
        )
    return list(await session.scalars(query.order_by(Seat.status, Body.name, Seat.sub_unit)))


async def seats_out(session: AsyncSession, rows: list[Seat]) -> list[SeatOut]:
    if not rows:
        return []
    ids = [r.id for r in rows]
    bodies = dict(
        (await session.execute(select(Body.id, Body.name).where(Body.id.in_({r.body_id for r in rows})))).all()
    )
    accounts = {
        a.id: a
        for a in await session.scalars(
            select(BodyAccount).where(BodyAccount.id.in_({r.account_id for r in rows if r.account_id}))
        )
    }
    wanted = {d for r in rows for d in r.delegation_ids}
    names = (
        dict((await session.execute(select(Delegation.id, Delegation.name_ar).where(Delegation.id.in_(wanted)))).all())
        if wanted
        else {}
    )
    counts = {
        sid: (n, last)
        for sid, n, last in (
            await session.execute(
                select(SeatUpdate.seat_id, func.count(), func.max(SeatUpdate.posted_at))
                .where(SeatUpdate.seat_id.in_(ids), SeatUpdate.status == "active")
                .group_by(SeatUpdate.seat_id)
            )
        )
    }
    routed = {
        sid: (n, waiting)
        for sid, n, waiting in (
            await session.execute(
                select(
                    SeatRouting.seat_id,
                    func.count(),
                    func.count().filter(SeatRouting.received_at.is_(None)),
                )
                .where(SeatRouting.seat_id.in_(ids))
                .group_by(SeatRouting.seat_id)
            )
        )
    }
    out = []
    for r in rows:
        account = accounts.get(r.account_id) if r.account_id else None
        n, last = counts.get(r.id, (0, None))
        routed_n, waiting = routed.get(r.id, (0, 0))
        out.append(
            SeatOut(
                id=str(r.id),
                axis_id=str(r.axis_id),
                body_id=str(r.body_id),
                body_name=bodies.get(r.body_id, ""),
                sub_unit=r.sub_unit,
                zone=r.zone,
                zone_label=r.zone_label,
                delegation_ids=list(r.delegation_ids),
                delegation_names=[names[d] for d in r.delegation_ids if d in names],
                categories=list(r.categories),
                account_id=str(r.account_id) if r.account_id else None,
                holder=account.full_name if account else r.holder_name,
                holder_phone=(account.phone if account else None) or r.holder_phone,
                status=r.status,
                freeze_reason=r.freeze_reason,
                opened_by_name=r.opened_by_name,
                opened_at=r.opened_at,
                updated_by_name=r.updated_by_name,
                updated_at=r.updated_at,
                updates=n,
                last_update_at=last,
                routed=routed_n,
                unreceived=waiting,
            )
        )
    return out


_ZONE_AR = {
    "crisis_area": "كامل مساحة الأزمة",
    "coast": "الشريط الساحلي",
    "delegations": "معتمديات محدّدة",
    "on_order": "بأمر فقط",
}


def seats_book(items: list[SeatOut]) -> table_export.Book:
    head = [
        "الجهة",
        "الوحدة الفرعية",
        "المجال",
        "النطاق",
        "الأصناف",
        "الممثّل",
        "الهاتف",
        "الحيثيات",
        "البلاغات",
        "الحالة",
    ]
    return table_export.single(
        "تمثيلية الجهات في لجنة الأزمة",
        head,
        [
            [
                s.body_name,
                s.sub_unit or "",
                _ZONE_AR[s.zone],
                "، ".join([*(s.delegation_names), *([s.zone_label] if s.zone_label else [])]),
                "، ".join(s.categories),
                s.holder or "",
                s.holder_phone or "",
                s.updates,
                s.routed,
                "مجمّد" if s.status == "frozen" else "مفعّل",
            ]
            for s in items
        ],
    )


async def set_auto(session: AsyncSession, principal: Principal, axis: Axis, body: AutoAttachIn) -> None:
    if body.auto_attach and not await crisis_active(session, axis):
        raise conflict("crisis_not_active")
    axis.auto_attach, axis.auto_route, axis.updated_at = body.auto_attach, body.auto_route, now()
    await add_event(session, axis.id, principal, "auto_attach", {"on": body.auto_attach, "route": body.auto_route})
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.auto_attach",
        target=f"axis:{axis.id}",
        details={"on": body.auto_attach, "route": body.auto_route},
    )
    await session.flush()


# ---------------------------------------------------------------- updates


def update_out(row: SeatUpdate, seat: Seat, body_name: str) -> SeatUpdateOut:
    return SeatUpdateOut(
        id=str(row.id),
        seat_id=str(row.seat_id),
        axis_id=str(row.axis_id),
        body_id=str(row.body_id),
        body_name=body_name,
        sub_unit=seat.sub_unit,
        done=row.done,
        means=Means(**{k: int(row.means.get(k, 0)) for k in MEANS}),
        needs=row.needs,
        difficulties=row.difficulties,
        tally=row.tally,
        visibility=row.visibility,
        channel=row.channel,
        posted_by_name=row.posted_by_name,
        posted_at=row.posted_at,
        status=row.status,
        archive_reason=row.archive_reason,
    )


async def post_update(
    session: AsyncSession, principal: Principal, seat: Seat, body: SeatUpdateIn, channel: str
) -> SeatUpdate:
    if seat.status != "active":
        raise conflict("seat_frozen")
    axis = await session.get(Axis, seat.axis_id)
    if axis is None or axis.status != "open":
        raise conflict("axis_closed")
    means = {k: v for k, v in body.means.model_dump().items() if v}
    row = SeatUpdate(
        seat_id=seat.id,
        axis_id=seat.axis_id,
        body_id=seat.body_id,
        done=body.done or None,
        means=means,
        needs=body.needs or None,
        difficulties=body.difficulties or None,
        tally=body.tally or None,
        visibility=body.visibility,
        channel=channel,
        posted_by=audit.actor_of(principal),
        posted_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await add_event(
        session, seat.axis_id, principal, "seat_update", {"seat_id": str(seat.id), "update_id": str(row.id)}
    )
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.seat_update_posted",
        target=f"axis:{seat.axis_id}",
        details={"seat_id": str(seat.id), "update_id": str(row.id), "channel": channel},
    )
    await session.refresh(row)
    return row


async def get_update(session: AsyncSession, update_id: uuid.UUID) -> SeatUpdate:
    row = await session.get(SeatUpdate, update_id, with_for_update=True)
    if row is None:
        raise not_found("update_not_found")
    return row


async def archive_update(session: AsyncSession, principal: Principal, row: SeatUpdate, reason: str) -> SeatUpdate:
    if row.status != "active":
        raise conflict("closed_record")
    row.status, row.archive_reason = "archived", reason
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.seat_update_archived",
        target=f"axis:{row.axis_id}",
        reason=reason,
        details={"update_id": str(row.id)},
    )
    await session.refresh(row)
    return row


async def updates(
    session: AsyncSession,
    axis_id: uuid.UUID,
    *,
    q: str | None = None,
    archived: bool = False,
    seat_id: uuid.UUID | None = None,
    for_body: uuid.UUID | None = None,
) -> list[SeatUpdateOut]:
    """The updates of an axis, newest first. ``for_body``: what a body sees (its own, and the others' shared ones)."""
    query = (
        select(SeatUpdate, Seat, Body.name)
        .join(Seat, Seat.id == SeatUpdate.seat_id)
        .join(Body, Body.id == SeatUpdate.body_id)
        .where(SeatUpdate.axis_id == axis_id)
    )
    if not archived:
        query = query.where(SeatUpdate.status == "active")
    if seat_id is not None:
        query = query.where(SeatUpdate.seat_id == seat_id)
    if for_body is not None:
        query = query.where(or_(SeatUpdate.body_id == for_body, SeatUpdate.visibility == "shared"))
    term = (q or "").strip()
    if term:
        like = f"%{term}%"
        query = query.where(
            or_(
                SeatUpdate.done.ilike(like),
                SeatUpdate.needs.ilike(like),
                SeatUpdate.difficulties.ilike(like),
                SeatUpdate.tally.ilike(like),
                Body.name.ilike(like),
                Seat.sub_unit.ilike(like),
            )
        )
    rows = (await session.execute(query.order_by(SeatUpdate.posted_at.desc()).limit(500))).all()
    return [update_out(u, s, name) for u, s, name in rows]


_VIS_AR = {"shared": "مشتركة", "committee": "للجنة فقط"}
_CHANNEL_AR = {"system": "المنظومة", "phone": "الهاتف", "radio": "اللاسلكي"}
_MEANS_AR = {"personnel": "أفراد", "vehicles": "عربات", "aircraft": "طائرات", "boats": "زوارق", "machines": "آليات"}


def _means_text(m: Means) -> str:
    return "، ".join(f"{_MEANS_AR[k]} {v}" for k, v in m.model_dump().items() if v)


def updates_book(items: list[SeatUpdateOut]) -> table_export.Book:
    head = [
        "الساعة",
        "الجهة",
        "الوحدة",
        "ما أُنجز",
        "الوسائل",
        "الحاجيات",
        "الصعوبات",
        "الحصيلة",
        "الاطّلاع",
        "الوسيلة",
        "كتبها",
    ]
    return table_export.single(
        "حيثيات الجهات",
        head,
        [
            [
                u.posted_at,
                u.body_name,
                u.sub_unit or "",
                u.done or "",
                _means_text(u.means),
                u.needs or "",
                u.difficulties or "",
                u.tally or "",
                _VIS_AR[u.visibility],
                _CHANNEL_AR[u.channel],
                u.posted_by_name or "",
            ]
            for u in items
        ],
    )


# ---------------------------------------------------------------- routing


async def routings(session: AsyncSession, axis_id: uuid.UUID, *, seat_id: uuid.UUID | None = None) -> list[RoutingOut]:
    query = (
        select(SeatRouting, Seat, Body.name, Incident, Delegation.name_ar)
        .join(Seat, Seat.id == SeatRouting.seat_id)
        .join(Body, Body.id == Seat.body_id)
        .join(Incident, Incident.id == SeatRouting.incident_id)
        .outerjoin(Delegation, Delegation.id == Incident.delegation_id)
        .where(SeatRouting.axis_id == axis_id)
    )
    if seat_id is not None:
        query = query.where(SeatRouting.seat_id == seat_id)
    rows = (await session.execute(query.order_by(SeatRouting.routed_at.desc()).limit(500))).all()
    if not rows:
        return []
    ids = {i.id for _, _, _, i, _ in rows}
    points = {
        i: (lat, lon)
        for i, lat, lon in (
            await session.execute(
                text(
                    "SELECT id, ST_Y(centroid::geometry), ST_X(centroid::geometry) FROM ops.incident "
                    "WHERE id = ANY(:ids) AND centroid IS NOT NULL"
                ),
                {"ids": list(ids)},
            )
        )
    }
    counts = {
        c.incident_id: c for c in await session.scalars(select(CasualtyCount).where(CasualtyCount.incident_id.in_(ids)))
    }
    out = []
    for r, seat, name, incident, delegation in rows:
        lat, lon = points.get(incident.id, (None, None))
        c = counts.get(incident.id)
        out.append(
            RoutingOut(
                seat_id=str(seat.id),
                body_name=name,
                sub_unit=seat.sub_unit,
                incident_id=str(incident.id),
                category=incident.category,
                gouvernorat_code=incident.gouvernorat_code,
                delegation=delegation,
                lat=lat,
                lon=lon,
                opened_at=incident.opened_at,
                incident_status=incident.status,
                injured=_injured(c),
                deceased=(c.deceased or 0) if c else 0,
                rescued=(c.rescued or 0) if c else 0,
                mode=r.mode,
                routed_at=r.routed_at,
                received_at=r.received_at,
                received_by_name=r.received_by_name,
            )
        )
    return out


def _injured(c: CasualtyCount | None) -> int:
    if c is None:
        return 0
    return (c.injured_light or 0) + (c.injured_serious or 0)


_MODE_AR = {"info": "للعلم", "request": "طلب تدخّل"}


def routings_book(items: list[RoutingOut]) -> table_export.Book:
    head = ["ساعة التوجيه", "الجهة", "الوحدة", "الصنف", "المعتمدية", "ساعة البلاغ", "النوع", "الاستلام"]
    return table_export.single(
        "البلاغات الموجّهة إلى الجهات",
        head,
        [
            [
                r.routed_at,
                r.body_name,
                r.sub_unit or "",
                r.category,
                r.delegation or "",
                r.opened_at,
                _MODE_AR[r.mode],
                r.received_at or "لم يُستلم",
            ]
            for r in items
        ],
    )


async def receive(session: AsyncSession, principal: Principal, seat: Seat, incident_id: uuid.UUID) -> None:
    row = await session.get(SeatRouting, (seat.id, incident_id), with_for_update=True)
    if row is None:
        raise not_found("routing_not_found")
    if row.received_at is not None:
        return
    row.received_at, row.received_by_name = now(), audit.name_of(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.seat_routing_received",
        target=f"axis:{seat.axis_id}",
        details={"seat_id": str(seat.id), "incident_id": str(incident_id)},
    )
    await session.flush()


# ---------------------------------------------------------------- the loop


def _covers(seat: Seat) -> Any:
    """The SQL condition of an intervention inside the seat's field."""
    conditions: list[Any] = []
    kinds = [c for c in seat.categories if c != CASUALTIES]
    if CASUALTIES in seat.categories:
        hurt = (
            select(CasualtyCount.incident_id)
            .where(
                CasualtyCount.incident_id == Incident.id,
                CasualtyCount.injured_light
                + CasualtyCount.injured_serious
                + CasualtyCount.deceased
                + CasualtyCount.trapped
                > 0,
            )
            .exists()
        )
        conditions.append(or_(Incident.category.in_(kinds), hurt) if kinds else hurt)
    elif kinds:
        conditions.append(Incident.category.in_(kinds))
    if seat.zone == "coast":
        conditions.append(
            text(
                "EXISTS (SELECT 1 FROM coastal.beach b JOIN geo.layer_feature f ON f.id = b.feature_id "
                "WHERE ST_DWithin(f.location, ops.incident.centroid, :coast_m))"
            ).bindparams(coast_m=COAST_M)
        )
    elif seat.zone == "delegations":
        conditions.append(Incident.delegation_id.in_(seat.delegation_ids or [-1]))
    return and_(*conditions) if conditions else None


async def _route(session: AsyncSession, seat: Seat, axis: Axis) -> int:
    if seat.zone == "on_order":
        return 0
    family = select(Axis.id).where(or_(Axis.id == seat.axis_id, Axis.parent_id == seat.axis_id))
    attached = select(AxisIncident.incident_id).where(
        AxisIncident.axis_id.in_(family), AxisIncident.detached_at.is_(None)
    )
    done = select(SeatRouting.incident_id).where(SeatRouting.seat_id == seat.id)
    query = select(Incident.id).where(Incident.id.in_(attached), Incident.id.not_in(done))
    covers = _covers(seat)
    if covers is not None:
        query = query.where(covers)
    ids = list(await session.scalars(query.limit(AUTO_BATCH)))
    for incident_id in ids:
        session.add(SeatRouting(seat_id=seat.id, incident_id=incident_id, axis_id=seat.axis_id, mode=axis.auto_route))
    if ids:
        await session.flush()
        await add_event(session, seat.axis_id, None, "seat_routed", {"seat_id": str(seat.id), "count": len(ids)})
    return len(ids)


async def _auto_attach(session: AsyncSession, axis: Axis) -> int:
    taken = (
        select(AxisIncident.incident_id)
        .join(Axis, Axis.id == AxisIncident.axis_id)
        .where(AxisIncident.detached_at.is_(None), Axis.status == "open")
    )
    # A detached intervention stays detached: the room's written reason is kept, never overruled by the loop.
    detached = select(AxisIncident.incident_id).where(AxisIncident.axis_id == axis.id)
    dismissed = select(Dismissal.incident_id).where(Dismissal.axis_id == axis.id)
    categories = sorted(domain.COMPATIBLE.get(axis.kind, domain.COMPATIBLE["other"]))
    query = select(Incident.id).where(
        Incident.status == "open",
        Incident.category.in_(categories),
        Incident.opened_at >= axis.opened_at,
        Incident.id.not_in(taken),
        Incident.id.not_in(detached),
        Incident.id.not_in(dismissed),
    )
    if axis.area is not None:
        area = select(Axis.area).where(Axis.id == axis.id).scalar_subquery()
        query = query.where(or_(func.ST_Intersects(Incident.centroid, area), func.ST_Intersects(Incident.area, area)))
    else:
        query = query.where(Incident.gouvernorat_code.in_(await codes_of(session, axis) or [-1]))
    if axis.gouvernorat_code is not None:
        # Greater Tunis exercise (2026-12-05): a gouvernorat's sub-axis keeps the root's wide area, so its area also
        # covers the neighbouring gouvernorats; it takes its own interventions only (attach() refuses the others, and
        # the refusal stopped the whole loop for every axis).
        query = query.where(
            or_(Incident.gouvernorat_code.is_(None), Incident.gouvernorat_code == axis.gouvernorat_code)
        )
    # A national root attaches an intervention to the open sub-axis of its gouvernorat, where that room works on it;
    # a gouvernorat whose part was closed on its own has left the crisis, its new interventions stay out.
    parts = list(await session.scalars(select(Axis).where(Axis.parent_id == axis.id)))
    children = {a.gouvernorat_code: a for a in parts if a.status == "open"}
    left = [a.gouvernorat_code for a in parts if a.status != "open" and a.gouvernorat_code is not None]
    if left:
        query = query.where(or_(Incident.gouvernorat_code.is_(None), Incident.gouvernorat_code.not_in(left)))
    rows = (
        await session.execute(
            query.add_columns(Incident.gouvernorat_code).order_by(Incident.opened_at).limit(AUTO_BATCH)
        )
    ).all()
    count = 0
    for incident_id, code in rows:
        target = children.get(code, axis)
        if await attach(session, None, target, incident_id):
            count += 1
            await audit.record(
                session,
                actor=audit.actor_of(None),
                action="crisis.incident_auto_attached",
                target=str(target.id),
                details={"number": target.number, "incident_id": str(incident_id)},
            )
    return count


async def tick(session: AsyncSession) -> dict[str, int]:
    """Freeze the seats of an ended crisis, attach the incoming interventions where the switch is on, route the attached
    ones to the seats whose field covers them. Runs with the system scope."""
    result = {"frozen": 0, "attached": 0, "routed": 0}
    axes = list(
        await session.scalars(
            select(Axis)
            .where(
                Axis.status == "open",
                or_(Axis.auto_attach.is_(True), exists().where(Seat.axis_id == Axis.id, Seat.status == "active")),
            )
            .with_for_update(skip_locked=True)
        )
    )
    for axis in axes:
        active = await crisis_active(session, axis)
        if not active:
            for seat in await session.scalars(select(Seat).where(Seat.axis_id == axis.id, Seat.status == "active")):
                await freeze(session, None, seat, "انتهت إدارة الأزمة على المحور")
                result["frozen"] += 1
            if axis.auto_attach:
                axis.auto_attach = False
                await add_event(session, axis.id, None, "auto_attach", {"on": False, "reason": "crisis_ended"})
            continue
        if axis.auto_attach:
            result["attached"] += await _auto_attach(session, axis)
        for seat in list(await session.scalars(select(Seat).where(Seat.axis_id == axis.id, Seat.status == "active"))):
            result["routed"] += await _route(session, seat, axis)
    return result


# ---------------------------------------------------------------- the body's window


def member_seats_query(account: BodyAccount) -> Any:
    """The seats a member of a body holds: given to it by name, or to its body (and its sub-unit) with no one named."""
    own_sub = or_(Seat.sub_unit.is_(None), Seat.sub_unit == account.sub_unit) if account.sub_unit else true()
    return (
        select(Seat)
        .join(Axis, Axis.id == Seat.axis_id)
        .where(
            Seat.body_id == account.body_id,
            Seat.status == "active",
            Axis.status == "open",
            or_(Seat.account_id == account.id, and_(Seat.account_id.is_(None), own_sub)),
        )
    )


async def memory_section(session: AsyncSession, ids: list[uuid.UUID]) -> str:
    """Report 15 (ح9): the partner bodies of the closing in the national memory: each seat with its body (and the
    country of a foreign team), its sub-unit, the means of its last update and the receipt of the decisions addressed
    to it. Names of bodies only, no person."""
    from app.modules.crisis.models import DirectiveTarget

    seats = (
        await session.execute(
            select(Seat, Body.name, Body.country)
            .join(Body, Body.id == Seat.body_id)
            .where(Seat.axis_id.in_(ids))
            .order_by(Seat.opened_at)
        )
    ).all()
    if not seats:
        return ""
    last = {
        u.seat_id: u
        for u in await session.scalars(
            select(SeatUpdate)
            .where(SeatUpdate.axis_id.in_(ids), SeatUpdate.status == "active")
            .order_by(SeatUpdate.posted_at)
        )
    }
    receipts: dict[uuid.UUID, tuple[int, int]] = {}
    for body_id, total, received in await session.execute(
        select(
            DirectiveTarget.body_id,
            func.count(),
            func.count().filter(DirectiveTarget.status != "issued"),
        )
        .where(DirectiveTarget.axis_id.in_(ids))
        .group_by(DirectiveTarget.body_id)
    ):
        receipts[body_id] = (int(total), int(received))
    lines = ["| الجهة | الوحدة | الوسائل المسخّرة | القرارات المستلمة |", "|---|---|---|---|"]
    for seat, name, country in seats:
        update = last.get(seat.id)
        means = _means_text(Means.model_validate(update.means or {})) if update else ""
        total, received = receipts.get(seat.body_id, (0, 0))
        who = (f"{name} ({country})" if country else name).replace("|", "/")
        lines.append(f"| {who} | {seat.sub_unit or '—'} | {means or '—'} | {received} / {total} |")
    return "\n".join(lines)
