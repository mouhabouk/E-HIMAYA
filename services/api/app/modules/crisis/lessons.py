"""After the crisis (0149): the lessons learned and recommendations of an axis, followed after it closes, and their
deposit into the national memory draft written at the closing."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from fastapi import status
from pydantic import BaseModel, StringConstraints
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.crisis.models import Axis, AxisLesson
from app.modules.crisis.service import conflict, error, not_found, now

Kind = Literal["lesson", "recommendation"]
Status = Literal["open", "in_progress", "done", "dropped"]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]


class AxisLessonIn(BaseModel):
    kind: Kind
    text: Annotated[Text, StringConstraints(min_length=5, max_length=2000)]
    owner: Annotated[Text, StringConstraints(min_length=2, max_length=200)] | None = None
    due_on: date | None = None


class AxisLessonPatch(BaseModel):
    text: Annotated[Text, StringConstraints(min_length=5, max_length=2000)] | None = None
    owner: Annotated[Text, StringConstraints(min_length=2, max_length=200)] | None = None
    due_on: date | None = None
    status: Literal["open", "in_progress", "done"] | None = None
    proof: Annotated[Text, StringConstraints(max_length=1000)] | None = None


class AxisLessonDropIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=500)]


class AxisLessonOut(BaseModel):
    id: str
    axis_id: str
    kind: Kind
    text: str
    owner: str | None
    due_on: date | None
    status: Status
    proof: str | None
    drop_reason: str | None
    overdue: bool
    deposited_at: datetime | None
    created_by_name: str | None
    created_at: datetime
    updated_by_name: str | None
    updated_at: datetime


class AxisLessonsDepositOut(BaseModel):
    memory_id: str
    deposited: int


def out(row: AxisLesson) -> AxisLessonOut:
    today = now().date()
    return AxisLessonOut(
        id=str(row.id),
        axis_id=str(row.axis_id),
        kind=row.kind,
        text=row.text,
        owner=row.owner,
        due_on=row.due_on,
        status=row.status,
        proof=row.proof,
        drop_reason=row.drop_reason,
        overdue=bool(row.due_on and row.due_on < today and row.status in ("open", "in_progress")),
        deposited_at=row.deposited_at,
        created_by_name=row.created_by_name,
        created_at=row.created_at,
        updated_by_name=row.updated_by_name,
        updated_at=row.updated_at,
    )


async def listing(session: AsyncSession, axis: Axis, q: str | None, dropped: bool) -> list[AxisLesson]:
    query = select(AxisLesson).where(AxisLesson.axis_id == axis.id)
    if not dropped:
        query = query.where(AxisLesson.status != "dropped")
    term = (q or "").strip()
    if term:
        like = f"%{term}%"
        query = query.where(or_(AxisLesson.text.ilike(like), AxisLesson.owner.ilike(like)))
    return list(await session.scalars(query.order_by(AxisLesson.created_at)))


async def add(session: AsyncSession, principal: Principal, axis: Axis, body: AxisLessonIn) -> AxisLesson:
    row = AxisLesson(
        axis_id=axis.id,
        kind=body.kind,
        text=body.text,
        owner=body.owner,
        due_on=body.due_on,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await _audit(session, principal, row, "crisis.lesson_added")
    await session.refresh(row)
    return row


async def get(session: AsyncSession, lesson_id: uuid.UUID) -> AxisLesson:
    row = await session.get(AxisLesson, lesson_id, with_for_update=True)
    if row is None:
        raise not_found("lesson_not_found")
    return row


async def edit(session: AsyncSession, principal: Principal, row: AxisLesson, body: AxisLessonPatch) -> AxisLesson:
    if row.status == "dropped":
        raise conflict("closed_record")
    for field, value in body.model_dump(exclude_unset=True).items():
        setattr(row, field, value)
    if row.status == "done" and not (row.proof or "").strip():
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "proof_required")
    row.updated_by_name, row.updated_at = audit.name_of(principal), now()
    await session.flush()
    await _audit(session, principal, row, "crisis.lesson_updated")
    await session.refresh(row)
    return row


async def drop(session: AsyncSession, principal: Principal, row: AxisLesson, reason: str) -> AxisLesson:
    if row.status == "dropped":
        raise conflict("closed_record")
    row.status, row.drop_reason = "dropped", reason
    row.updated_by_name, row.updated_at = audit.name_of(principal), now()
    await session.flush()
    await _audit(session, principal, row, "crisis.lesson_dropped")
    await session.refresh(row)
    return row


async def _audit(session: AsyncSession, principal: Principal, row: AxisLesson, action: str) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=action,
        target=f"axis:{row.axis_id}",
        details={"lesson_id": str(row.id), "kind": row.kind, "status": row.status},
    )


_STATUS_AR = {"open": "مفتوح", "in_progress": "قيد الإنجاز", "done": "منجز", "dropped": "متروك"}
_KIND_AR = {"lesson": "درس مستفاد", "recommendation": "توصية"}


def _section(rows: list[AxisLesson]) -> str:
    lines = []
    for r in rows:
        meta = [_STATUS_AR[r.status]]
        if r.owner:
            meta.append(f"المسؤول: {r.owner}")
        if r.due_on:
            meta.append(f"الأجل: {r.due_on.isoformat()}")
        if r.proof:
            meta.append(f"الإثبات: {r.proof}")
        lines.append(f"- {r.text} ({'، '.join(meta)})")
    return "\n".join(lines)


async def deposit(session: AsyncSession, principal: Principal, axis: Axis) -> AxisLessonsDepositOut:
    """The lessons and recommendations (dropped ones left out) written into the memory draft of the closed axis; the
    memory's own review follows as usual."""
    from app.modules.knowledge import memory
    from app.modules.knowledge import schemas as ks
    from app.modules.knowledge.models import MemoryEntry

    if axis.status != "closed":
        raise conflict("axis_not_closed")
    if axis.memory_id is None:
        raise conflict("no_memory_draft")
    rows = [r for r in await listing(session, axis, None, dropped=False)]
    # 0162: the lessons written when its attached interventions were closed go with the axis's own (report 14, gap 4).
    from app.modules.knowledge import lessons as register

    attached = await register.incident_lessons(session, await _attached(session, axis))
    if not rows and not attached:
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "no_lessons")
    entry = await session.get(MemoryEntry, axis.memory_id)
    if entry is None:
        raise conflict("no_memory_draft")
    lessons = "\n".join(
        part
        for part in (
            _section([r for r in rows if r.kind == "lesson"]),
            "\n".join(f"- {r.text} ({r.parent_label})" for r in attached),
        )
        if part
    )
    recommendations = _section([r for r in rows if r.kind == "recommendation"])
    await memory.update(
        session,
        principal,
        entry.id,
        ks.EntryPatch(
            version=entry.version,
            lessons=ks.Section(ar=lessons, fr=entry.lessons.get("fr", "") if entry.lessons else ""),
            recommendations=ks.Section(
                ar=recommendations, fr=entry.recommendations.get("fr", "") if entry.recommendations else ""
            ),
        ),
    )
    at = now()
    for r in rows:
        r.deposited_at = at
    await register.mark_deposited(session, principal, "incident", [r.parent_id for r in attached], entry.id, at)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.lessons_deposited",
        target=f"axis:{axis.id}",
        details={"memory_id": str(entry.id), "count": len(rows), "incidents": len(attached)},
    )
    return AxisLessonsDepositOut(memory_id=str(entry.id), deposited=len(rows) + len(attached))


async def _attached(session: AsyncSession, axis: Axis) -> list[uuid.UUID]:
    """The interventions attached (and not detached) to the axis and, for a national root, to its sub-axes."""
    from app.modules.crisis.models import AxisIncident
    from app.modules.crisis.service import family

    ids = [a.id for a in await family(session, axis)]
    return list(
        await session.scalars(
            select(AxisIncident.incident_id).where(AxisIncident.axis_id.in_(ids), AxisIncident.detached_at.is_(None))
        )
    )


def book(rows: list[AxisLesson]) -> table_export.Book:
    head = ["النوع", "النص", "المسؤول", "الأجل", "الحالة", "الإثبات", "أُودع في الذاكرة"]
    return table_export.single(
        "الدروس المستفادة والتوصيات",
        head,
        [
            [
                _KIND_AR[r.kind],
                r.text,
                r.owner or "",
                r.due_on or "",
                _STATUS_AR[r.status],
                r.proof or r.drop_reason or "",
                r.deposited_at or "",
            ]
            for r in rows
        ],
    )
