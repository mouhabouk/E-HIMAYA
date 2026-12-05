"""One register of the lessons learned and recommendations (self-audit on duplication, item 6, Yamen 2026-12-05).

Five places keep a lesson or a recommendation, each with its own screen and rules:

* ``axis``: a crisis axis (``crisis.axis_lesson``: kind, text, owner, deadline, status, proof);
* ``securing``: a securing (``programme.securing_lesson``: the same columns);
* ``register``: a document of the register (``register.recommendation``: who acts, deadline, status);
* ``inspection``: an inspection report (``insp.recommendation``: detailed or general, with a priority);
* ``exercise``: the evaluation of a virtual exercise (the evaluator's notes on each inject, and the conclusion);
* ``incident``: the lesson written in the closing evaluation of an intervention (``ops.incident.evaluation``, 0162:
  the connected national flood exercise found it reached neither this register nor the memory).

This register reads them together, with their source, and answers one question: which lessons and recommendations
stand, who follows them, and have they reached the national memory? Every source keeps its own table, scope (row-level
security) and actions; the register only reads, and every source now deposits into the national memory: the axis into
the draft written at its closing (as before, ``crisis.lessons.deposit``), the others into a draft of their own
(``knowledge.lesson_deposit``, written again on a new deposit while it is still a draft).
"""

import uuid
from dataclasses import dataclass
from datetime import date, datetime
from typing import Literal

from fastapi import HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.crisis.models import Axis, AxisLesson
from app.modules.drill.models import Evaluation, Exercise, Inject
from app.modules.inspections.models import Inspection
from app.modules.inspections.models import Recommendation as InspectionRecommendation
from app.modules.knowledge.models import LessonDeposit, MemoryEntry
from app.modules.ops.models import Incident
from app.modules.programmes.securing_models import Securing, SecuringLesson
from app.modules.register.models import Document
from app.modules.register.models import Recommendation as DocumentRecommendation

Source = Literal["axis", "securing", "register", "inspection", "exercise", "incident"]
SOURCES: tuple[Source, ...] = ("axis", "securing", "register", "inspection", "exercise", "incident")
Kind = Literal["lesson", "recommendation"]
#: The one status every source is read in (null: a note with no follow-up, an inspection's or an exercise's).
Status = Literal["open", "in_progress", "done", "dropped"]
STANDING = frozenset({"open", "in_progress", None})
LIMIT = 1000


class LessonEntry(BaseModel):
    id: uuid.UUID
    source: Source
    #: The record it belongs to (the axis, the securing, the document, the inspection, the exercise).
    parent_id: uuid.UUID
    parent_label: str
    kind: Kind
    text: str
    owner: str | None
    due_on: date | None
    status: Status | None
    proof: str | None
    overdue: bool
    gouvernorat_code: int | None
    at: datetime
    #: When it reached the national memory, and the memory entry it is in.
    deposited_at: datetime | None
    memory_id: uuid.UUID | None


class DepositIn(BaseModel):
    source: Source
    parent_id: uuid.UUID


class DepositOut(BaseModel):
    memory_id: str
    deposited: int


@dataclass
class _Deposit:
    at: datetime
    memory_id: uuid.UUID | None


def _today() -> date:
    from app.modules.crisis.service import now

    return now().date()


def _overdue(due: date | None, state: str | None) -> bool:
    return bool(due and due < _today() and state in ("open", "in_progress"))


async def _deposits(session: AsyncSession, source: Source, ids: set[uuid.UUID]) -> dict[uuid.UUID, _Deposit]:
    if not ids:
        return {}
    rows = await session.scalars(
        select(LessonDeposit).where(LessonDeposit.source == source, LessonDeposit.parent_id.in_(ids))
    )
    return {r.parent_id: _Deposit(r.deposited_at, r.memory_id) for r in rows}


def _deposited(d: _Deposit | None, changed: datetime) -> tuple[datetime | None, uuid.UUID | None]:
    """A row counts as deposited when it has not changed since the deposit of its record."""
    if d is None or changed > d.at:
        return None, d.memory_id if d else None
    return d.at, d.memory_id


async def _axis(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    query = select(AxisLesson, Axis).join(Axis, Axis.id == AxisLesson.axis_id)
    if parent is not None:
        query = query.where(AxisLesson.axis_id == parent)
    out = []
    for r, x in (await session.execute(query.order_by(AxisLesson.created_at.desc()).limit(LIMIT))).all():
        out.append(
            LessonEntry(
                id=r.id,
                source="axis",
                parent_id=x.id,
                parent_label=f"{x.number} · {x.name}",
                kind=r.kind,
                text=r.text,
                owner=r.owner,
                due_on=r.due_on,
                status=r.status,
                proof=r.proof or r.drop_reason,
                overdue=_overdue(r.due_on, r.status),
                gouvernorat_code=x.gouvernorat_code,
                at=r.created_at,
                deposited_at=r.deposited_at,
                memory_id=x.memory_id if r.deposited_at else None,
            )
        )
    return out


async def _securing(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    query = select(SecuringLesson, Securing).join(Securing, Securing.id == SecuringLesson.securing_id)
    if parent is not None:
        query = query.where(SecuringLesson.securing_id == parent)
    rows = (await session.execute(query.order_by(SecuringLesson.created_at.desc()).limit(LIMIT))).all()
    deposits = await _deposits(session, "securing", {x.id for _, x in rows})
    out = []
    for r, x in rows:
        at, memory_id = _deposited(deposits.get(x.id), r.updated_at)
        out.append(
            LessonEntry(
                id=r.id,
                source="securing",
                parent_id=x.id,
                parent_label=f"{x.ref} · {x.title}",
                kind="recommendation" if r.kind == "recommendation" else "lesson",
                text=r.text,
                owner=r.owner,
                due_on=r.due_on,
                status=r.status if r.kind == "recommendation" else None,
                proof=r.proof,
                overdue=r.kind == "recommendation" and _overdue(r.due_on, r.status),
                gouvernorat_code=x.gouvernorat_code,
                at=r.created_at,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    return out


_REGISTER_STATUS: dict[str, Status] = {
    "proposed": "open",
    "in_progress": "in_progress",
    "done": "done",
    "dropped": "dropped",
}


async def _register(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    query = select(DocumentRecommendation, Document).join(Document, Document.id == DocumentRecommendation.document_id)
    if parent is not None:
        query = query.where(DocumentRecommendation.document_id == parent)
    rows = (await session.execute(query.order_by(DocumentRecommendation.updated_at.desc()).limit(LIMIT))).all()
    deposits = await _deposits(session, "register", {d.id for _, d in rows})
    out = []
    for r, d in rows:
        state = _REGISTER_STATUS.get(r.status, "open")
        at, memory_id = _deposited(deposits.get(d.id), r.updated_at)
        out.append(
            LessonEntry(
                id=r.id,
                source="register",
                parent_id=d.id,
                parent_label=f"{d.number} · {d.title}",
                kind="recommendation",
                text=r.body,
                owner=r.responsible or None,
                due_on=r.due_on,
                status=state,
                proof=r.status_reason,
                overdue=_overdue(r.due_on, state),
                gouvernorat_code=d.gouvernorat_code,
                at=r.updated_at,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    return out


async def _inspection(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    query = (
        select(InspectionRecommendation, Inspection)
        .join(Inspection, Inspection.id == InspectionRecommendation.inspection_id)
        .where(Inspection.deleted_at.is_(None), Inspection.status != "in_progress")
    )
    if parent is not None:
        query = query.where(InspectionRecommendation.inspection_id == parent)
    rows = (await session.execute(query.order_by(Inspection.started_at.desc()).limit(LIMIT))).all()
    deposits = await _deposits(session, "inspection", {i.id for _, i in rows})
    out = []
    for r, i in rows:
        at, memory_id = _deposited(deposits.get(i.id), i.updated_at)
        out.append(
            LessonEntry(
                id=r.id,
                source="inspection",
                parent_id=i.id,
                parent_label=f"{i.unit_name or i.target} · {i.started_at.date().isoformat()}",
                kind="recommendation",
                text=r.text,
                owner=None,
                due_on=None,
                status=None,
                proof=None,
                overdue=False,
                gouvernorat_code=r.gouvernorat_code or i.gouvernorat_code,
                at=i.submitted_at or i.started_at,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    return out


async def _exercise(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    notes = (
        select(Evaluation, Inject, Exercise)
        .join(Inject, Inject.id == Evaluation.inject_id)
        .join(Exercise, Exercise.id == Inject.exercise_id)
        .where(Evaluation.notes != "")
    )
    closed = select(Exercise).where(Exercise.conclusion.is_not(None), Exercise.conclusion != "")
    if parent is not None:
        notes, closed = notes.where(Exercise.id == parent), closed.where(Exercise.id == parent)
    note_rows = (await session.execute(notes.order_by(Evaluation.evaluated_at.desc()).limit(LIMIT))).all()
    closed_rows = list(await session.scalars(closed.order_by(Exercise.updated_at.desc()).limit(LIMIT)))
    deposits = await _deposits(session, "exercise", {x.id for *_, x in note_rows} | {x.id for x in closed_rows})
    out = []
    for e, inj, x in note_rows:
        at, memory_id = _deposited(deposits.get(x.id), e.evaluated_at)
        out.append(
            LessonEntry(
                id=e.inject_id,
                source="exercise",
                parent_id=x.id,
                parent_label=f"{x.title} · {inj.title}",
                kind="lesson",
                text=e.notes,
                owner=e.evaluated_by_name,
                due_on=None,
                status=None,
                proof=None,
                overdue=False,
                gouvernorat_code=inj.gouvernorat_code,
                at=e.evaluated_at,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    for x in closed_rows:
        at, memory_id = _deposited(deposits.get(x.id), x.updated_at)
        out.append(
            LessonEntry(
                id=x.id,
                source="exercise",
                parent_id=x.id,
                parent_label=x.title,
                kind="recommendation",
                text=x.conclusion or "",
                owner=x.evaluator_name,
                due_on=None,
                status=None,
                proof=None,
                overdue=False,
                gouvernorat_code=x.gouvernorats[0] if len(x.gouvernorats or []) == 1 else None,
                at=x.ended_at or x.updated_at,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    return out


def incident_label(x: Incident) -> str:
    return f"تدخل · {x.title or x.category}"


async def incident_lessons(session: AsyncSession, ids: list[uuid.UUID] | None) -> list[LessonEntry]:
    """The lessons of the closing evaluations, of every intervention (``ids`` None) or of the given ones."""
    query = select(Incident).where(Incident.evaluation["lessons"].astext != "")
    if ids is not None:
        if not ids:
            return []
        query = query.where(Incident.id.in_(ids))
    rows = list(await session.scalars(query.order_by(Incident.updated_at.desc()).limit(LIMIT)))
    deposits = await _deposits(session, "incident", {x.id for x in rows})
    out = []
    for x in rows:
        ev = x.evaluation or {}
        closed = datetime.fromisoformat(ev["closed_at"]) if ev.get("closed_at") else x.updated_at
        at, memory_id = _deposited(deposits.get(x.id), closed)
        out.append(
            LessonEntry(
                id=x.id,
                source="incident",
                parent_id=x.id,
                parent_label=incident_label(x),
                kind="lesson",
                text=str(ev.get("lessons") or ""),
                owner=ev.get("closed_by_name") or ev.get("closed_by"),
                due_on=None,
                status=None,
                proof=None,
                overdue=False,
                gouvernorat_code=x.gouvernorat_code,
                at=closed,
                deposited_at=at,
                memory_id=memory_id,
            )
        )
    return out


async def _incident(session: AsyncSession, parent: uuid.UUID | None) -> list[LessonEntry]:
    return await incident_lessons(session, None if parent is None else [parent])


_READERS = {
    "axis": _axis,
    "securing": _securing,
    "register": _register,
    "inspection": _inspection,
    "exercise": _exercise,
    "incident": _incident,
}


async def entries(
    session: AsyncSession,
    principal: Principal,
    *,
    source: Source | None = None,
    parent_id: uuid.UUID | None = None,
    state: Literal["standing", "all"] = "standing",
    q: str | None = None,
) -> list[LessonEntry]:
    """The lessons and recommendations the caller reads (each source under its own row-level security)."""
    out: list[LessonEntry] = []
    for key in (source,) if source else SOURCES:
        out.extend(await _READERS[key](session, parent_id))
    if state == "standing":
        out = [e for e in out if e.status in STANDING]
    term = (q or "").strip().lower()
    if term:
        out = [
            e
            for e in out
            if term in e.text.lower() or term in (e.owner or "").lower() or term in e.parent_label.lower()
        ]
    out.sort(key=lambda e: e.at, reverse=True)
    return out[:LIMIT]


# ---------------------------------------------------------------- the national memory

_SOURCE_AR = {
    "axis": "محور أزمة",
    "securing": "تأمين",
    "register": "وثيقة السجل",
    "inspection": "تفقد",
    "exercise": "تمرين افتراضي",
    "incident": "تدخل",
}
_STATUS_AR = {"open": "مفتوح", "in_progress": "قيد الإنجاز", "done": "منجز", "dropped": "متروك"}
_KIND_AR = {"lesson": "درس مستفاد", "recommendation": "توصية"}


def _section(rows: list[LessonEntry]) -> str:
    lines = []
    for r in rows:
        meta = [_STATUS_AR[r.status]] if r.status else []
        if r.owner:
            meta.append(f"المسؤول: {r.owner}")
        if r.due_on:
            meta.append(f"الأجل: {r.due_on.isoformat()}")
        if r.proof:
            meta.append(f"الإثبات: {r.proof}")
        lines.append(f"- {r.text}" + (f" ({'، '.join(meta)})" if meta else ""))
    return "\n".join(lines)


async def _parent(session: AsyncSession, source: Source, parent_id: uuid.UUID) -> tuple[str, datetime, list[int]]:
    """The title, the date and the gouvernorats of the record whose lessons are deposited."""
    if source == "securing":
        x = await session.get(Securing, parent_id)
        if x is not None:
            return f"{x.ref} · {x.title}", x.starts_at, sorted({x.gouvernorat_code, *x.extra_gouvernorats})
    elif source == "register":
        d = await session.get(Document, parent_id)
        if d is not None:
            when = datetime.combine(d.issued_on, datetime.min.time()).astimezone()
            return d.title, when, [d.gouvernorat_code] if d.gouvernorat_code else []
    elif source == "inspection":
        i = await session.get(Inspection, parent_id)
        if i is not None:
            return f"تفقد {i.unit_name or i.target}", i.started_at, [i.gouvernorat_code] if i.gouvernorat_code else []
    elif source == "exercise":
        e = await session.get(Exercise, parent_id)
        if e is not None:
            return f"تمرين: {e.title}", e.started_at or e.planned_start, sorted(e.gouvernorats or [])
    elif source == "incident":
        n = await session.get(Incident, parent_id)
        if n is not None:
            return incident_label(n), n.opened_at, [n.gouvernorat_code] if n.gouvernorat_code else []
    raise HTTPException(status.HTTP_404_NOT_FOUND, "record_not_found")


def _title(text: str) -> dict[str, str]:
    """The memory's bilingual title (3 to 200 characters each; the French one names the source until translated)."""
    ar = text[:200] if len(text) >= 3 else f"دروس {text}"
    return {"ar": ar, "fr": ar}


async def deposit(session: AsyncSession, principal: Principal, body: DepositIn) -> DepositOut:
    """The lessons and recommendations of one record written into the national memory (dropped ones left out); the
    memory's own review follows as usual."""
    from app.modules.crisis import lessons as axis_lessons
    from app.modules.knowledge import memory
    from app.modules.knowledge import schemas as ks

    if body.source == "axis":
        axis = await session.get(Axis, body.parent_id)
        if axis is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "axis_not_found")
        done = await axis_lessons.deposit(session, principal, axis)
        return DepositOut(memory_id=done.memory_id, deposited=done.deposited)

    rows = [r for r in await _READERS[body.source](session, body.parent_id) if r.status != "dropped"]
    if not rows:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "no_lessons")
    title, started, codes = await _parent(session, body.source, body.parent_id)
    lessons = _section([r for r in rows if r.kind == "lesson"])
    recommendations = _section([r for r in rows if r.kind == "recommendation"])
    record = await session.scalar(
        select(LessonDeposit)
        .where(LessonDeposit.source == body.source, LessonDeposit.parent_id == body.parent_id)
        .with_for_update()
    )
    entry = await session.get(MemoryEntry, record.memory_id) if record and record.memory_id else None
    if entry is not None and entry.status in ("draft", "published"):
        await memory.update(
            session,
            principal,
            entry.id,
            ks.EntryPatch(
                version=entry.version,
                lessons=ks.Section(ar=lessons, fr=(entry.lessons or {}).get("fr", "")),
                recommendations=ks.Section(ar=recommendations, fr=(entry.recommendations or {}).get("fr", "")),
            ),
        )
    else:
        entry = await memory.create(
            session,
            principal,
            ks.EntryIn(
                title=ks.Title(**_title(title)),
                event_type="other",
                started_at=started,
                gouvernorats=codes,
                summary=ks.Section(ar=f"{_SOURCE_AR[body.source]}: {title}"),
                lessons=ks.Section(ar=lessons),
                recommendations=ks.Section(ar=recommendations),
                access="national" if not codes or len(codes) > 1 else "gouvernorat",
            ),
        )
    now = datetime.now(started.tzinfo)
    if record is None:
        record = LessonDeposit(source=body.source, parent_id=body.parent_id, count=0, deposited_by="")
        session.add(record)
    record.memory_id, record.count = entry.id, len(rows)
    record.deposited_by, record.deposited_by_name = audit.actor_of(principal), audit.name_of(principal)
    record.deposited_at = record.updated_at = now
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="knowledge.lessons_deposited",
        target=f"{body.source}:{body.parent_id}",
        details={"memory_id": str(entry.id), "count": len(rows)},
    )
    return DepositOut(memory_id=str(entry.id), deposited=len(rows))


async def mark_deposited(
    session: AsyncSession,
    principal: Principal,
    source: Source,
    parent_ids: list[uuid.UUID],
    memory_id: uuid.UUID,
    at: datetime,
) -> None:
    """Records that the lessons of these records went into a memory entry (the attached interventions of an axis)."""
    for parent_id in dict.fromkeys(parent_ids):
        record = await session.scalar(
            select(LessonDeposit)
            .where(LessonDeposit.source == source, LessonDeposit.parent_id == parent_id)
            .with_for_update()
        )
        if record is None:
            record = LessonDeposit(source=source, parent_id=parent_id, count=0, deposited_by="")
            session.add(record)
        record.memory_id, record.count = memory_id, 1
        record.deposited_by, record.deposited_by_name = audit.actor_of(principal), audit.name_of(principal)
        record.deposited_at = record.updated_at = at


def book(rows: list[LessonEntry]) -> table_export.Book:
    head = ["المصدر", "السجل", "النوع", "النص", "المسؤول", "الأجل", "الحالة", "الإثبات", "أُودع في الذاكرة"]
    return table_export.single(
        "سجل الدروس المستفادة والتوصيات",
        head,
        [
            [
                _SOURCE_AR[r.source],
                r.parent_label,
                _KIND_AR[r.kind],
                r.text,
                r.owner or "",
                r.due_on or "",
                _STATUS_AR[r.status] if r.status else "",
                r.proof or "",
                r.deposited_at or "",
            ]
            for r in rows
        ],
    )
