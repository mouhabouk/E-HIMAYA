"""A closed crisis axis, a national memory for the partner bodies (Yamen 2026-12-04, 0157).

«The axis stays open until the commander closes it himself, and he opens it when he is asked, read-only, for
reference: a national memory for the bodies.» The commander opens a closed axis to the body that asked for it (or to
all the bodies), with the request it answers; the body reads it in its window. An opening is withdrawn with its
reason, never deleted, and the axis itself changes no more (closed/rules.py).

What a body reads is the closing record only: the figures, the duration and the summary, the gouvernorats, never a
name, a phone number, a victim or an intervention.
"""

import uuid
from datetime import datetime
from typing import Annotated

from pydantic import BaseModel, StringConstraints
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.crisis.models import Axis, AxisShare
from app.modules.crisis.service import codes_of, conflict, error, not_found, now
from app.modules.liaison.models import Body

Text = Annotated[str, StringConstraints(strip_whitespace=True)]


class AxisShareIn(BaseModel):
    #: The body that asked; none opens the axis to all the bodies.
    body_id: uuid.UUID | None = None
    #: The request it answers: who asked, when and how.
    request: Annotated[Text, StringConstraints(min_length=3, max_length=500)]


class AxisShareWithdrawIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=3, max_length=500)]


class AxisShareOut(BaseModel):
    id: str
    axis_id: str
    body_id: str | None
    body_name: str | None
    request: str
    status: str
    shared_by_name: str | None
    shared_at: datetime
    withdrawn_by_name: str | None
    withdrawn_at: datetime | None
    withdraw_reason: str | None


class MemoryAxisOut(BaseModel):
    """A closed axis as a body reads it: its closing record, nothing personal."""

    axis_id: str
    number: str
    name: str
    kind: str
    scope: str
    level: int
    gouvernorats: list[int]
    opened_at: datetime
    closed_at: datetime | None
    #: «partial» (the commander may reopen it) or «final».
    closure: str | None
    hours: float | None
    summary: str | None
    figures: dict[str, object]
    shared_at: datetime


async def _names(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    return {b.id: b.name for b in await session.scalars(select(Body).where(Body.id.in_(ids)))}


def out(row: AxisShare, names: dict[uuid.UUID, str]) -> AxisShareOut:
    return AxisShareOut(
        id=str(row.id),
        axis_id=str(row.axis_id),
        body_id=str(row.body_id) if row.body_id else None,
        body_name=names.get(row.body_id) if row.body_id else None,
        request=row.request,
        status=row.status,
        shared_by_name=row.shared_by_name,
        shared_at=row.shared_at,
        withdrawn_by_name=row.withdrawn_by_name,
        withdrawn_at=row.withdrawn_at,
        withdraw_reason=row.withdraw_reason,
    )


async def listing(session: AsyncSession, axis: Axis, q: str | None, withdrawn: bool) -> list[AxisShareOut]:
    query = select(AxisShare).where(AxisShare.axis_id == axis.id)
    if not withdrawn:
        query = query.where(AxisShare.status == "shared")
    rows = list(await session.scalars(query.order_by(AxisShare.shared_at.desc())))
    names = await _names(session, {r.body_id for r in rows if r.body_id})
    items = [out(r, names) for r in rows]
    term = (q or "").strip().lower()
    if term:
        items = [i for i in items if term in f"{i.body_name or ''} {i.request}".lower()]
    return items


async def share(session: AsyncSession, principal: Principal, axis: Axis, body: AxisShareIn) -> AxisShareOut:
    if axis.status != "closed":
        raise conflict("axis_not_closed")
    if axis.parent_id is not None:
        raise conflict("share_the_national_axis")
    names: dict[uuid.UUID, str] = {}
    if body.body_id is not None:
        partner = await session.get(Body, body.body_id)
        if partner is None or partner.status != "active":
            raise error(422, "unknown_body")
        names[partner.id] = partner.name
    same = select(AxisShare.id).where(AxisShare.axis_id == axis.id, AxisShare.status == "shared")
    same = same.where(AxisShare.body_id == body.body_id if body.body_id else AxisShare.body_id.is_(None))
    if await session.scalar(same) is not None:
        raise conflict("already_shared")
    row = AxisShare(
        axis_id=axis.id,
        body_id=body.body_id,
        request=body.request,
        shared_by=audit.actor_of(principal),
        shared_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.axis_shared",
        target=f"axis:{axis.id}",
        reason=body.request,
        details={"share_id": str(row.id), "body_id": str(body.body_id) if body.body_id else "all"},
    )
    await session.refresh(row)
    return out(row, names)


async def withdraw(
    session: AsyncSession, principal: Principal, axis: Axis, share_id: uuid.UUID, reason: str
) -> AxisShareOut:
    row = await session.get(AxisShare, share_id, with_for_update=True)
    if row is None or row.axis_id != axis.id:
        raise not_found("share_not_found")
    if row.status != "shared":
        raise conflict("closed_record")
    at = now()
    row.status, row.withdrawn_at, row.withdraw_reason, row.updated_at = "withdrawn", at, reason, at
    row.withdrawn_by_name = audit.name_of(principal)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.axis_share_withdrawn",
        target=f"axis:{axis.id}",
        reason=reason,
        details={"share_id": str(row.id)},
    )
    return out(row, await _names(session, {row.body_id} if row.body_id else set()))


async def for_body(session: AsyncSession, body_id: uuid.UUID, q: str | None) -> list[MemoryAxisOut]:
    """The closed axes opened to the body (or to all the bodies), newest closing first; run as the system."""
    rows = (
        await session.execute(
            select(Axis, AxisShare.shared_at)
            .join(AxisShare, AxisShare.axis_id == Axis.id)
            .where(
                AxisShare.status == "shared",
                or_(AxisShare.body_id == body_id, AxisShare.body_id.is_(None)),
                Axis.status == "closed",
            )
            .order_by(Axis.closed_at.desc().nullslast())
        )
    ).all()
    seen: dict[uuid.UUID, MemoryAxisOut] = {}
    for axis, shared_at in rows:
        if axis.id in seen:
            seen[axis.id].shared_at = min(seen[axis.id].shared_at, shared_at)
            continue
        closing = dict(axis.closing or {})
        hours = closing.pop("hours", None)
        summary = closing.pop("summary", None)
        seen[axis.id] = MemoryAxisOut(
            axis_id=str(axis.id),
            number=axis.number,
            name=axis.name,
            kind=axis.kind,
            scope=axis.scope,
            level=axis.level,
            gouvernorats=await codes_of(session, axis),
            opened_at=axis.opened_at,
            closed_at=axis.closed_at,
            closure=axis.closure,
            hours=hours,
            summary=summary,
            figures={k: v for k, v in closing.items() if isinstance(v, int | float)},
            shared_at=shared_at,
        )
    items = list(seen.values())
    term = (q or "").strip().lower()
    if term:
        items = [i for i in items if term in f"{i.number} {i.name} {i.summary or ''}".lower()]
    return items


_CLOSURE_AR = {"partial": "جزئي", "final": "نهائي"}
_STATUS_AR = {"shared": "مفتوح للجهة", "withdrawn": "مسحوب"}


def shares_book(rows: list[AxisShareOut]) -> table_export.Book:
    head = ["الجهة", "الطلب", "الحالة", "فتحه", "تاريخ الفتح", "سبب السحب"]
    return table_export.single(
        "فتح المحور المغلق للجهات",
        head,
        [
            [
                r.body_name or "كل الجهات",
                r.request,
                _STATUS_AR.get(r.status, r.status),
                r.shared_by_name or "",
                r.shared_at,
                r.withdraw_reason or "",
            ]
            for r in rows
        ],
    )


def memory_book(rows: list[MemoryAxisOut]) -> table_export.Book:
    head = ["المحور", "الاسم", "النوع", "الفتح", "الإغلاق", "نوع الإغلاق", "المدة (ساعة)", "الحوصلة"]
    return table_export.single(
        "ذاكرة المحاور المغلقة",
        head,
        [
            [
                r.number,
                r.name,
                r.kind,
                r.opened_at,
                r.closed_at or "",
                _CLOSURE_AR.get(r.closure or "", ""),
                r.hours or "",
                r.summary or "",
            ]
            for r in rows
        ],
    )
