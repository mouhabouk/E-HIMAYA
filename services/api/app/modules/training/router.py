"""Continuous training of the agents, OS16 (Yamen 2026-11-18, additions/40-staff-training).

``/api/v1/staff/training/*`` is the «التكوين المستمر» tab of the personnel management: the library (lessons, the bank
of questions with their answers, short videos and PDF files), the campaigns, the follow-up of the centres, the results
sheet of a period and the proposals of the local tools. The personnel department holds it by default; the system
administrator grants the whole tab to the training team (a group of the permissions page), which then acts as the
personnel department on these routes only, and hides any tab or button from whomever he chooses.

``/api/v1/crew/training/*`` is «تكويني» in the staff app: what the agent must take and why, the library to browse,
the quizzes taken offline and sent when the network is back (kept once by the phone's own id).

Scope: national content (no gouvernorat) is read by every room and written by a national account only; regional
content, assignments and results stay in their gouvernorat; the server refuses the rest.
"""

import io
import json
import re
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Annotated, Any

import structlog
from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.core.storage import get_store
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.inventory.models import Agent, AgentSkill, Category
from app.modules.ops import crew
from app.modules.ops.crew_router import FieldDevice, FieldStaff
from app.modules.ops.models import Incident, StaffDevice, Unit
from app.modules.training import domain, service
from app.modules.training import schemas as s
from app.modules.training.media import TRAINER_ROLES
from app.modules.training.models import (
    Assignment,
    Attempt,
    Campaign,
    DeviceSync,
    Kind,
    Lesson,
    LessonQuestion,
    Media,
    Question,
    Setting,
    Slot,
    Suggestion,
    Topic,
    UnitHead,
)

log = structlog.get_logger(__name__)
router = APIRouter(prefix="/api/v1/staff/training", tags=["staff", "training"])
crew_router = APIRouter(prefix="/api/v1/crew/training", tags=["crew", "training"])
Session = Annotated[AsyncSession, Depends(get_session)]
TRAINER = Role.PERSONNEL_OFFICER
Reader = Annotated[Principal, Depends(require_roles(TRAINER, Role.OPS_MANAGER))]
Trainer = Annotated[Principal, Depends(require_roles(TRAINER))]
SHEET_MAX = 5000


# ---------------------------------------------------------------- helpers


def _who(principal: Principal) -> dict[str, Any]:
    return {"created_by": audit.actor_of(principal), "created_by_name": audit.name_of(principal)}


def _write_scope(principal: Principal, wanted: int | None) -> int | None:
    """The gouvernorat a new piece of content belongs to: a regional account writes its own only."""
    if principal.is_national:
        return wanted
    if wanted is not None and wanted != principal.gouvernorat_code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    return principal.gouvernorat_code


def _may_write(principal: Principal, gouvernorat: int | None) -> None:
    if not principal.is_national and gouvernorat != principal.gouvernorat_code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")


def _may_read(principal: Principal, gouvernorat: int | None) -> None:
    if gouvernorat is not None and not principal.can_access_gouvernorat(gouvernorat):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


async def _audit(
    session: AsyncSession, principal: Principal, action: str, target: str, g: int | None, **details: Any
) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"training.{action}",
        target=target,
        details=details,
        gouvernorats=[g] if g is not None else [],
    )


async def _skill_keys(session: AsyncSession, keys: list[str]) -> list[str]:
    if not keys:
        return []
    known = set(await session.scalars(select(Category.key).where(Category.kind == "skill", Category.key.in_(keys))))
    if set(keys) - known:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_skill")
    return keys


async def _kind_keys(session: AsyncSession, keys: list[str]) -> list[str]:
    if not keys:
        return []
    known = set(await session.scalars(select(Kind.key).where(Kind.key.in_(keys))))
    if set(keys) - known:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_kind")
    return keys


async def _parents(session: AsyncSession, principal: Principal | None = None) -> dict[uuid.UUID, uuid.UUID | None]:
    """id -> parent id of the axes the principal reads (every axis without a principal)."""
    q = select(Topic.id, Topic.parent_id)
    if principal is not None:
        q = q.where(service.content_scope(principal, Topic.gouvernorat_code))
    return {i: p for i, p in await session.execute(q)}


async def _topic_ids(session: AsyncSession, principal: Principal, ids: list[uuid.UUID]) -> list[uuid.UUID]:
    ids = list(dict.fromkeys(ids))
    if not ids:
        return []
    known = set(
        await session.scalars(
            select(Topic.id).where(Topic.id.in_(ids), service.content_scope(principal, Topic.gouvernorat_code))
        )
    )
    if set(ids) - known:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_topic")
    return ids


async def _under(session: AsyncSession, principal: Principal, topic: uuid.UUID) -> list[uuid.UUID]:
    """An axis and its branches, for the filters of the library."""
    return list(domain.subtree(await _parents(session, principal), topic))


async def _lesson(session: AsyncSession, principal: Principal, lesson_id: uuid.UUID, *, lock: bool = False) -> Lesson:
    q = select(Lesson).where(Lesson.id == lesson_id)
    lesson = await session.scalar(q.with_for_update() if lock else q)
    if lesson is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lesson_not_found")
    _may_read(principal, lesson.gouvernorat_code)
    return lesson


async def _question(session: AsyncSession, principal: Principal, question_id: uuid.UUID) -> Question:
    q = await session.scalar(select(Question).where(Question.id == question_id).with_for_update())
    if q is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "question_not_found")
    _may_read(principal, q.gouvernorat_code)
    return q


async def _media(session: AsyncSession, principal: Principal, media_id: uuid.UUID) -> Media:
    m = await session.scalar(select(Media).where(Media.id == media_id).with_for_update())
    if m is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    _may_read(principal, m.gouvernorat_code)
    return m


async def _can(principal: Principal, key: str, roles: frozenset[Role] = TRAINER_ROLES) -> bool:
    acting = await features.as_for(principal, key)
    return acting is not None and bool(acting.roles & roles)


def _pct(part: int, whole: int) -> int | None:
    return round(100 * part / whole) if whole else None


def _question_out(q: Question, lessons: int = 0, stats: tuple[int, int] | None = None) -> s.QuestionOut:
    answered, right = stats or (0, 0)
    return s.QuestionOut(
        id=q.id,
        gouvernorat_code=q.gouvernorat_code,
        skill_keys=q.skill_keys,
        topic_ids=q.topic_ids,
        text=q.text,
        options=q.options,
        correct=q.correct,
        explanation=q.explanation,
        ref=q.ref,
        tags=q.tags,
        difficulty=q.difficulty,
        origin=q.origin,
        review=q.review,
        review_reason=q.review_reason,
        reviewed_by_name=q.reviewed_by_name,
        active=q.active,
        visibility=q.visibility,
        version=q.version,
        pending=q.pending,
        pending_by_name=q.pending_by_name,
        pending_at=q.pending_at,
        lessons=lessons,
        right_pct=_pct(right, answered),
        answered=answered,
        updated_at=q.updated_at,
    )


def _media_out(m: Media, lessons: int = 0) -> s.MediaOut:
    return s.MediaOut(
        id=m.id,
        gouvernorat_code=m.gouvernorat_code,
        kind=m.kind,
        title=m.title,
        skill_keys=m.skill_keys,
        kind_keys=m.kind_keys,
        topic_ids=m.topic_ids,
        source=m.source,
        content_type=m.content_type,
        bytes=m.bytes,
        mobile_bytes=m.mobile_bytes,
        duration_s=m.duration_s,
        pages=m.pages,
        chapters=m.chapters,
        version=m.version,
        replaces_id=m.replaces_id,
        state=m.state,
        visibility=m.visibility,
        visibility_reason=m.visibility_reason,
        published=m.published,
        created_by_name=m.created_by_name,
        created_at=m.created_at,
        lessons=lessons,
    )


async def _question_stats(session: AsyncSession, ids: list[uuid.UUID]) -> dict[str, tuple[int, int]]:
    """(answered, right) per question over every non-practice attempt (read from the snapshots)."""
    if not ids:
        return {}
    wanted = {str(i) for i in ids}
    rows = await session.execute(
        select(
            func.jsonb_array_elements(Attempt.answers).op("->>")("question_id").label("qid"),
            func.jsonb_array_elements(Attempt.answers).label("a"),
        ).where(Attempt.practice.is_(False))
    )
    out: dict[str, list[int]] = defaultdict(lambda: [0, 0])
    for qid, a in rows:
        if qid in wanted and isinstance(a, dict):
            out[qid][0] += 1
            out[qid][1] += int(a.get("choice") is not None and a.get("choice") == a.get("correct"))
    return {k: (v[0], v[1]) for k, v in out.items()}


# ---------------------------------------------------------------- meta


@router.get("/meta", response_model=s.Meta)
async def meta(principal: Reader, session: Session) -> s.Meta:
    from app.modules.decision.llm import get_llm

    st = await service.setting(session)
    kinds = list(await session.scalars(select(Kind).order_by(Kind.sort, Kind.key)))
    skills = list(
        await session.scalars(
            select(Category).where(Category.kind == "skill", Category.active.is_(True)).order_by(Category.position)
        )
    )
    units = list(
        await session.scalars(
            select(Unit)
            .where(service.owned_scope(principal, Unit.gouvernorat_code))
            .order_by(Unit.gouvernorat_code, Unit.name_ar)
        )
    )
    heads = {
        h.unit_id: h for h in await session.scalars(select(UnitHead).where(UnitHead.unit_id.in_([u.id for u in units])))
    }
    names = (
        {
            a.id: a.full_name
            for a in await session.scalars(select(Agent).where(Agent.id.in_([h.agent_id for h in heads.values()])))
        }
        if heads
        else {}
    )
    return s.Meta(
        kinds=[s.KindOut.model_validate(k, from_attributes=True) for k in kinds],
        setting=s.SettingOut.model_validate(st, from_attributes=True),
        skills=[s.Skill(key=c.key, name=c.name, levels=c.levels) for c in skills],
        units=[
            s.UnitRef(
                id=u.id,
                name_ar=u.name_ar,
                name_fr=u.name_fr,
                gouvernorat_code=u.gouvernorat_code,
                head_agent_id=heads[u.id].agent_id if u.id in heads else None,
                head_name=names.get(heads[u.id].agent_id) if u.id in heads else None,
            )
            for u in units
        ],
        can=s.Can(
            edit=await _can(principal, "training.edit"),
            bank=await _can(principal, "training.bank_edit"),
            upload=await _can(principal, "training.upload"),
            visibility=await _can(principal, "training.visibility"),
            campaign=await _can(principal, "training.campaign_launch"),
            ai_questions=await _can(principal, "training.ai_questions"),
            settings=await _can(principal, "training.settings"),
            assign=await _can(principal, "training.assign"),
            slots=await _can(principal, "training.slot_edit", frozenset({TRAINER, Role.OPS_MANAGER})),
            suggestions=await _can(principal, "training.suggest_decide"),
            topics=await _can(principal, "training.topics"),
            national=principal.is_national,
        ),
        ai_available=get_llm() is not None,
    )


@router.put("/settings", response_model=s.SettingOut)
async def put_settings(body: s.SettingWrite, principal: Trainer, session: Session) -> s.SettingOut:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    st = await session.get(Setting, 1, with_for_update=True)
    assert st is not None
    for k, v in body.model_dump().items():
        setattr(st, k, v)
    st.updated_by_name, st.updated_at = audit.name_of(principal), service.now()
    await _audit(session, principal, "settings", "training:setting", None, **body.model_dump())
    await session.commit()
    return s.SettingOut.model_validate(st, from_attributes=True)


@router.put("/kinds/{key}", response_model=s.KindOut)
async def put_kind(key: str, body: s.KindWrite, principal: Trainer, session: Session) -> s.KindOut:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", key):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_key")
    kind = await session.get(Kind, key, with_for_update=True)
    if kind is None:
        kind = Kind(key=key)
        session.add(kind)
    for k, v in body.model_dump().items():
        setattr(kind, k, v)
    kind.updated_by_name, kind.updated_at = audit.name_of(principal), service.now()
    await _audit(session, principal, "kind", f"training_kind:{key}", None, **body.model_dump())
    await session.commit()
    return s.KindOut.model_validate(kind, from_attributes=True)


@router.put("/units/{unit_id}/head", response_model=s.UnitRef)
async def put_head(unit_id: uuid.UUID, body: s.HeadWrite, principal: Trainer, session: Session) -> s.UnitRef:
    unit = await session.get(Unit, unit_id)
    if unit is None or not principal.can_access_gouvernorat(unit.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unit_not_found")
    head = await session.get(UnitHead, unit_id, with_for_update=True)
    name = None
    if body.agent_id is None:
        if head is not None:
            await session.delete(head)
    else:
        agent = await session.get(Agent, body.agent_id)
        if agent is None or agent.unit_id != unit_id:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "agent_not_in_unit")
        name = agent.full_name
        if head is None:
            head = UnitHead(unit_id=unit_id, gouvernorat_code=unit.gouvernorat_code, agent_id=agent.id)
            session.add(head)
        head.agent_id, head.set_by_name, head.set_at = agent.id, audit.name_of(principal), service.now()
    await _audit(session, principal, "unit_head", f"unit:{unit_id}", unit.gouvernorat_code, agent_id=str(body.agent_id))
    await session.commit()
    return s.UnitRef(
        id=unit.id,
        name_ar=unit.name_ar,
        name_fr=unit.name_fr,
        gouvernorat_code=unit.gouvernorat_code,
        head_agent_id=body.agent_id,
        head_name=name,
    )


# ---------------------------------------------------------------- the axes of the library


def _topic_out(
    t: Topic, parents: dict[uuid.UUID, uuid.UUID | None], counts: dict[str, dict[uuid.UUID, int]]
) -> s.TopicOut:
    return s.TopicOut(
        id=t.id,
        key=t.key,
        gouvernorat_code=t.gouvernorat_code,
        parent_id=t.parent_id,
        name_ar=t.name_ar,
        name_fr=t.name_fr,
        name_en=t.name_en,
        summary=t.summary,
        skill_keys=t.skill_keys,
        sort=t.sort,
        depth=domain.depth(parents, t.id),
        visibility=t.visibility,
        visibility_reason=t.visibility_reason,
        lessons=counts["lessons"].get(t.id, 0),
        questions=counts["questions"].get(t.id, 0),
        videos=counts["video"].get(t.id, 0),
        pdfs=counts["pdf"].get(t.id, 0),
        updated_at=t.updated_at,
    )


async def _topic_counts(session: AsyncSession, principal: Principal) -> dict[str, dict[uuid.UUID, int]]:
    """How many lessons, questions, videos and PDFs sit directly in each axis (archived and rejected left out)."""
    out: dict[str, dict[uuid.UUID, int]] = {k: defaultdict(int) for k in ("lessons", "questions", "video", "pdf")}
    tid = func.unnest(Lesson.topic_ids).label("tid")
    for t_id, n in await session.execute(
        select(tid, func.count())
        .where(service.content_scope(principal, Lesson.gouvernorat_code), Lesson.state != "archived")
        .group_by(tid)
    ):
        out["lessons"][t_id] = n
    tid = func.unnest(Question.topic_ids).label("tid")
    for t_id, n in await session.execute(
        select(tid, func.count())
        .where(service.content_scope(principal, Question.gouvernorat_code), Question.review != "rejected")
        .group_by(tid)
    ):
        out["questions"][t_id] = n
    tid = func.unnest(Media.topic_ids).label("tid")
    for kind, t_id, n in await session.execute(
        select(Media.kind, tid, func.count())
        .where(service.content_scope(principal, Media.gouvernorat_code), Media.state != "rejected")
        .group_by(Media.kind, tid)
    ):
        out[kind][t_id] = n
    return out


async def _topic(session: AsyncSession, principal: Principal, topic_id: uuid.UUID) -> Topic:
    t = await session.scalar(select(Topic).where(Topic.id == topic_id).with_for_update())
    if t is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "topic_not_found")
    _may_read(principal, t.gouvernorat_code)
    return t


async def _topics_out(session: AsyncSession, principal: Principal, only: list[Topic] | None = None) -> list[s.TopicOut]:
    parents = await _parents(session, principal)
    counts = await _topic_counts(session, principal)
    rows = (
        only
        if only is not None
        else list(
            await session.scalars(
                select(Topic)
                .where(service.content_scope(principal, Topic.gouvernorat_code))
                .order_by(Topic.sort, Topic.name_ar)
            )
        )
    )
    return [_topic_out(t, parents, counts) for t in rows]


async def _place_topic(session: AsyncSession, principal: Principal, t: Topic, body: s.TopicWrite) -> None:
    """Name, branch and specialities of an axis; the tree stays at most three levels deep and without a loop."""
    if body.parent_id is not None:
        parent = await session.get(Topic, body.parent_id)
        if parent is None or (
            parent.gouvernorat_code is not None and not principal.can_access_gouvernorat(parent.gouvernorat_code)
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_topic")
        # A national axis cannot sit under a regional one.
        if parent.gouvernorat_code is not None and t.gouvernorat_code != parent.gouvernorat_code:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "topic_out_of_scope")
    parents = await _parents(session)
    parents[t.id] = body.parent_id
    below = domain.subtree(parents, t.id)
    if body.parent_id in below or any(domain.depth(parents, n) > domain.TOPIC_DEPTH_MAX for n in below):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "topic_too_deep")
    t.parent_id = body.parent_id
    t.name_ar, t.name_fr, t.name_en = body.name_ar.strip(), body.name_fr, body.name_en
    t.summary, t.sort = body.summary, body.sort
    t.skill_keys = await _skill_keys(session, body.skill_keys)
    t.updated_at = service.now()


@router.get("/topics", response_model=list[s.TopicOut])
async def list_topics(principal: Reader, session: Session) -> list[s.TopicOut]:
    """The tree of axes (flat, with the parent of each) and what sits in each: lessons, questions, videos, PDFs."""
    return await _topics_out(session, principal)


@router.post("/topics", response_model=s.TopicOut, status_code=status.HTTP_201_CREATED)
async def create_topic(body: s.TopicWrite, principal: Trainer, session: Session) -> s.TopicOut:
    t = Topic(
        id=uuid.uuid4(),
        gouvernorat_code=_write_scope(principal, body.gouvernorat_code),
        name_ar=body.name_ar,
        **_who(principal),
    )
    await _place_topic(session, principal, t, body)
    session.add(t)
    await session.flush()
    await _audit(session, principal, "topic_created", f"training_topic:{t.id}", t.gouvernorat_code, name=t.name_ar)
    await service.library_changed(session, [t.gouvernorat_code], push=False)
    await session.commit()
    return (await _topics_out(session, principal, [t]))[0]


@router.patch("/topics/{topic_id}", response_model=s.TopicOut)
async def patch_topic(topic_id: uuid.UUID, body: s.TopicWrite, principal: Trainer, session: Session) -> s.TopicOut:
    t = await _topic(session, principal, topic_id)
    _may_write(principal, t.gouvernorat_code)
    await _place_topic(session, principal, t, body)
    await _audit(session, principal, "topic_updated", f"training_topic:{t.id}", t.gouvernorat_code, name=t.name_ar)
    await service.library_changed(session, [t.gouvernorat_code])
    await session.commit()
    return (await _topics_out(session, principal, [t]))[0]


@router.post("/topics/{topic_id}/visibility", response_model=s.TopicOut)
async def topic_visibility(
    topic_id: uuid.UUID, body: s.VisibilityWrite, principal: Trainer, session: Session
) -> s.TopicOut:
    """Hide or withdraw an axis and its branches from the agents' library (assigned lessons still reach them)."""
    t = await _topic(session, principal, topic_id)
    _may_write(principal, t.gouvernorat_code)
    t.visibility, t.visibility_reason = body.visibility, body.reason
    t.visibility_by_name, t.visibility_at, t.updated_at = audit.name_of(principal), service.now(), service.now()
    await _audit(
        session, principal, f"topic_{body.visibility}", f"training_topic:{t.id}", t.gouvernorat_code, reason=body.reason
    )
    await service.library_changed(session, [t.gouvernorat_code])
    await session.commit()
    return (await _topics_out(session, principal, [t]))[0]


@router.delete("/topics/{topic_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_topic(topic_id: uuid.UUID, principal: Trainer, session: Session) -> Response:
    """Only an empty axis is deleted (no branch, nothing in it); otherwise withdraw it."""
    t = await _topic(session, principal, topic_id)
    _may_write(principal, t.gouvernorat_code)
    used = await session.scalar(select(func.count()).select_from(Topic).where(Topic.parent_id == t.id))
    for model in (Lesson, Question, Media):
        used = (used or 0) + (
            await session.scalar(select(func.count()).select_from(model).where(model.topic_ids.contains([t.id]))) or 0
        )
    if used:
        raise HTTPException(status.HTTP_409_CONFLICT, "topic_not_empty")
    await _audit(session, principal, "topic_deleted", f"training_topic:{t.id}", t.gouvernorat_code, name=t.name_ar)
    await session.delete(t)
    await service.library_changed(session, [t.gouvernorat_code], push=False)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


# ---------------------------------------------------------------- lessons


@router.get("/lessons", response_model=list[s.LessonRow])
async def list_lessons(
    principal: Reader,
    session: Session,
    skill: str | None = None,
    state: str | None = None,
    topic: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[s.LessonRow]:
    query = select(Lesson).where(service.content_scope(principal, Lesson.gouvernorat_code))
    if topic:
        query = query.where(Lesson.topic_ids.overlap(await _under(session, principal, topic)))
    if skill:
        query = query.where(Lesson.skill_keys.contains([skill]))
    if state:
        query = query.where(Lesson.state == state)
    if q:
        query = query.where(Lesson.title.ilike(f"%{q.strip()}%"))
    lessons = list(await session.scalars(query.order_by(Lesson.updated_at.desc()).limit(500)))
    ids = [le.id for le in lessons]
    counts: dict[uuid.UUID, tuple[int, int]] = {}
    done: dict[uuid.UUID, int] = {}
    if ids:
        for lid, review, n in await session.execute(
            select(LessonQuestion.lesson_id, Question.review, func.count())
            .join(Question, Question.id == LessonQuestion.question_id)
            .where(LessonQuestion.lesson_id.in_(ids), Question.active.is_(True))
            .group_by(LessonQuestion.lesson_id, Question.review)
        ):
            a, p = counts.get(lid, (0, 0))
            counts[lid] = (a + n, p) if review == "approved" else (a, p + n) if review == "pending" else (a, p)
        for lid, n in await session.execute(
            select(Attempt.lesson_id, func.count(func.distinct(Attempt.agent_id)))
            .where(
                Attempt.lesson_id.in_(ids),
                Attempt.passed.is_(True),
                Attempt.practice.is_(False),
                service.owned_scope(principal, Attempt.gouvernorat_code),
            )
            .group_by(Attempt.lesson_id)
        ):
            done[lid] = n
    usable = await service.question_ids(session, ids)
    return [
        s.LessonRow(
            id=le.id,
            title=le.title,
            skill_keys=le.skill_keys,
            kind_keys=le.kind_keys,
            topic_ids=le.topic_ids,
            minutes=le.minutes,
            state=le.state,
            visibility=le.visibility,
            gouvernorat_code=le.gouvernorat_code,
            questions=counts.get(le.id, (0, 0))[0],
            pending_questions=counts.get(le.id, (0, 0))[1],
            media=len(le.media_ids),
            done=done.get(le.id, 0),
            has_update=le.pending is not None,
            usable_questions=len(usable.get(le.id, [])),
            quiz_short=le.state == "published" and len(usable.get(le.id, [])) < domain.LESSON_QUESTIONS_MIN,
            updated_at=le.updated_at,
        )
        for le in lessons
    ]


async def _lesson_out(session: AsyncSession, lesson: Lesson) -> s.LessonOut:
    qs = list(
        await session.scalars(
            select(Question)
            .join(LessonQuestion, LessonQuestion.question_id == Question.id)
            .where(LessonQuestion.lesson_id == lesson.id)
            .order_by(LessonQuestion.position)
        )
    )
    stats = await _question_stats(session, [q.id for q in qs])
    media = (
        {m.id: m for m in await session.scalars(select(Media).where(Media.id.in_(lesson.media_ids)))}
        if lesson.media_ids
        else {}
    )
    return s.LessonOut(
        id=lesson.id,
        gouvernorat_code=lesson.gouvernorat_code,
        title=lesson.title,
        summary=lesson.summary,
        skill_keys=lesson.skill_keys,
        min_level=lesson.min_level,
        kind_keys=lesson.kind_keys,
        topic_ids=lesson.topic_ids,
        minutes=lesson.minutes,
        paragraphs=[s.Paragraph(**p) for p in lesson.paragraphs],
        media=[_media_out(media[m]) for m in lesson.media_ids if m in media],
        pass_pct=lesson.pass_pct,
        quiz_size=lesson.quiz_size,
        max_attempts=lesson.max_attempts,
        validity_months=lesson.validity_months,
        offline=lesson.offline,
        state=lesson.state,
        visibility=lesson.visibility,
        visibility_reason=lesson.visibility_reason,
        version=lesson.version,
        questions=[_question_out(q, stats=stats.get(str(q.id))) for q in qs],
        pending=lesson.pending,
        pending_by_name=lesson.pending_by_name,
        pending_at=lesson.pending_at,
        created_by_name=lesson.created_by_name,
        published_at=lesson.published_at,
        updated_at=lesson.updated_at,
    )


async def _lesson_fields(session: AsyncSession, principal: Principal, body: s.LessonWrite) -> dict[str, Any]:
    """The checked columns of a lesson, as JSON (kept as they are in ``pending`` until published)."""
    media_ids = list(dict.fromkeys(body.media_ids))
    if media_ids:
        found = {m.id: m for m in await session.scalars(select(Media).where(Media.id.in_(media_ids)))}
        for mid in media_ids:
            m = found.get(mid)
            if m is None or (
                m.gouvernorat_code is not None and not principal.can_access_gouvernorat(m.gouvernorat_code)
            ):
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "media_not_found")
    return {
        "title": body.title.strip(),
        "summary": body.summary,
        "skill_keys": await _skill_keys(session, body.skill_keys),
        "kind_keys": await _kind_keys(session, body.kind_keys),
        "topic_ids": [str(i) for i in await _topic_ids(session, principal, body.topic_ids)],
        "min_level": body.min_level,
        "minutes": body.minutes,
        "paragraphs": [p.model_dump() for p in body.paragraphs],
        "media_ids": [str(i) for i in media_ids],
        "pass_pct": body.pass_pct,
        "quiz_size": body.quiz_size,
        "max_attempts": body.max_attempts,
        "validity_months": body.validity_months,
        "offline": body.offline,
    }


_UUID_LISTS = ("topic_ids", "media_ids")


def _set_lesson(lesson: Lesson, fields: dict[str, Any]) -> None:
    for k, v in fields.items():
        if k == "question_ids":
            continue
        setattr(lesson, k, [uuid.UUID(x) for x in v] if k in _UUID_LISTS else v)
    lesson.updated_at = service.now()


async def _check_questions(
    session: AsyncSession, principal: Principal, ids: list[uuid.UUID]
) -> dict[uuid.UUID, Question]:
    found = {q.id: q for q in await session.scalars(select(Question).where(Question.id.in_(ids)))} if ids else {}
    for qid in ids:
        q = found.get(qid)
        if q is None or (q.gouvernorat_code is not None and not principal.can_access_gouvernorat(q.gouvernorat_code)):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "question_not_found")
    return found


async def _set_questions(session: AsyncSession, lesson: Lesson, ids: list[uuid.UUID]) -> None:
    for row in await session.scalars(select(LessonQuestion).where(LessonQuestion.lesson_id == lesson.id)):
        await session.delete(row)
    await session.flush()
    for i, qid in enumerate(ids):
        session.add(LessonQuestion(lesson_id=lesson.id, question_id=qid, position=i))


def _hold(lesson: Lesson, principal: Principal, **changes: Any) -> None:
    """A published lesson keeps what the agents see; the update waits in ``pending`` until published."""
    lesson.pending = {**(lesson.pending or {}), **changes}
    lesson.pending_by_name, lesson.pending_at = audit.name_of(principal), service.now()


@router.post("/lessons", response_model=s.LessonOut, status_code=status.HTTP_201_CREATED)
async def create_lesson(body: s.LessonWrite, principal: Trainer, session: Session) -> s.LessonOut:
    lesson = Lesson(
        gouvernorat_code=_write_scope(principal, body.gouvernorat_code), title=body.title, **_who(principal)
    )
    _set_lesson(lesson, await _lesson_fields(session, principal, body))
    session.add(lesson)
    await session.flush()
    await _audit(
        session,
        principal,
        "lesson_created",
        f"training_lesson:{lesson.id}",
        lesson.gouvernorat_code,
        title=lesson.title,
    )
    await session.commit()
    return await _lesson_out(session, lesson)


@router.get("/lessons/{lesson_id}", response_model=s.LessonOut)
async def get_lesson(lesson_id: uuid.UUID, principal: Reader, session: Session) -> s.LessonOut:
    return await _lesson_out(session, await _lesson(session, principal, lesson_id))


@router.patch("/lessons/{lesson_id}", response_model=s.LessonOut)
async def patch_lesson(lesson_id: uuid.UUID, body: s.LessonWrite, principal: Trainer, session: Session) -> s.LessonOut:
    """A draft changes at once; a published lesson keeps its published version for the agents and holds the update
    («تحيين غير منشور») until «نشر التحيين»."""
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    fields = await _lesson_fields(session, principal, body)
    if lesson.state == "published":
        _hold(lesson, principal, **fields)
        await _audit(session, principal, "lesson_update_held", f"training_lesson:{lesson.id}", lesson.gouvernorat_code)
        await service.tell(session, [lesson.gouvernorat_code], "library")
    else:
        _set_lesson(lesson, fields)
        lesson.version += 1
        await _audit(
            session,
            principal,
            "lesson_updated",
            f"training_lesson:{lesson.id}",
            lesson.gouvernorat_code,
            version=lesson.version,
        )
    await session.commit()
    return await _lesson_out(session, lesson)


@router.put("/lessons/{lesson_id}/questions", response_model=s.LessonOut)
async def put_lesson_questions(
    lesson_id: uuid.UUID, body: s.LessonQuestionsWrite, principal: Trainer, session: Session
) -> s.LessonOut:
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    ids = list(dict.fromkeys(body.question_ids))
    await _check_questions(session, principal, ids)
    if lesson.state == "published":
        _hold(lesson, principal, question_ids=[str(i) for i in ids])
        await service.tell(session, [lesson.gouvernorat_code], "library")
    else:
        await _set_questions(session, lesson, ids)
        lesson.updated_at = service.now()
    await session.commit()
    return await _lesson_out(session, lesson)


@router.post("/lessons/{lesson_id}/publish", response_model=s.LessonOut)
async def publish_lesson(lesson_id: uuid.UUID, principal: Trainer, session: Session) -> s.LessonOut:
    """Publish a draft, or the held update of a published lesson: the agents' phones then download the new version."""
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    update = lesson.state == "published"
    if update and not lesson.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, "nothing_to_publish")
    if lesson.pending:
        pending = dict(lesson.pending)
        _set_lesson(lesson, pending)
        if "question_ids" in pending:
            await _set_questions(session, lesson, [uuid.UUID(x) for x in pending["question_ids"]])
            await session.flush()
        lesson.pending = lesson.pending_by_name = lesson.pending_at = None
        lesson.version += 1
    if not lesson.paragraphs and not lesson.media_ids:
        raise HTTPException(status.HTTP_409_CONFLICT, "lesson_empty")
    usable = (await service.question_ids(session, [lesson.id])).get(lesson.id, [])
    if len(usable) < domain.LESSON_QUESTIONS_MIN:
        raise HTTPException(status.HTTP_409_CONFLICT, "too_few_questions")
    lesson.state, lesson.updated_at = "published", service.now()
    if not update:
        lesson.published_at = service.now()
    action = "lesson_update_published" if update else "lesson_published"
    await _audit(
        session, principal, action, f"training_lesson:{lesson.id}", lesson.gouvernorat_code, version=lesson.version
    )
    await service.library_changed(session, [lesson.gouvernorat_code])
    await session.commit()
    return await _lesson_out(session, lesson)


@router.post("/lessons/{lesson_id}/discard-update", response_model=s.LessonOut)
async def discard_lesson_update(lesson_id: uuid.UUID, principal: Trainer, session: Session) -> s.LessonOut:
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    lesson.pending = lesson.pending_by_name = lesson.pending_at = None
    await _audit(session, principal, "lesson_update_discarded", f"training_lesson:{lesson.id}", lesson.gouvernorat_code)
    await service.tell(session, [lesson.gouvernorat_code], "library")
    await session.commit()
    return await _lesson_out(session, lesson)


@router.post("/lessons/{lesson_id}/archive", response_model=s.LessonOut)
async def archive_lesson(lesson_id: uuid.UUID, principal: Trainer, session: Session) -> s.LessonOut:
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    was_published = lesson.state == "published"
    lesson.state, lesson.updated_at = "archived", service.now()
    await _audit(session, principal, "lesson_archived", f"training_lesson:{lesson.id}", lesson.gouvernorat_code)
    await service.library_changed(session, [lesson.gouvernorat_code], push=was_published)
    await session.commit()
    return await _lesson_out(session, lesson)


@router.post("/lessons/{lesson_id}/visibility", response_model=s.LessonOut)
async def lesson_visibility(
    lesson_id: uuid.UUID, body: s.VisibilityWrite, principal: Trainer, session: Session
) -> s.LessonOut:
    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    lesson.visibility, lesson.visibility_reason = body.visibility, body.reason
    lesson.visibility_by_name, lesson.visibility_at = audit.name_of(principal), service.now()
    await _audit(
        session,
        principal,
        f"lesson_{body.visibility}",
        f"training_lesson:{lesson.id}",
        lesson.gouvernorat_code,
        reason=body.reason,
    )
    await service.library_changed(session, [lesson.gouvernorat_code], push=lesson.state == "published")
    await session.commit()
    return await _lesson_out(session, lesson)


# ---------------------------------------------------------------- the bank


@router.get("/questions", response_model=list[s.QuestionOut])
async def list_questions(
    principal: Reader,
    session: Session,
    skill: str | None = None,
    review: str | None = None,
    origin: str | None = None,
    lesson_id: uuid.UUID | None = None,
    topic: uuid.UUID | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[s.QuestionOut]:
    query = select(Question).where(service.content_scope(principal, Question.gouvernorat_code))
    if topic:
        query = query.where(Question.topic_ids.overlap(await _under(session, principal, topic)))
    if skill:
        query = query.where(Question.skill_keys.contains([skill]))
    if review:
        query = query.where(Question.review == review)
    if origin:
        query = query.where(Question.origin == origin)
    if lesson_id:
        query = query.where(
            Question.id.in_(select(LessonQuestion.question_id).where(LessonQuestion.lesson_id == lesson_id))
        )
    if q:
        like = f"%{q.strip()}%"
        query = query.where(or_(Question.text.ilike(like), Question.explanation.ilike(like)))
    rows = list(await session.scalars(query.order_by(Question.updated_at.desc()).limit(1000)))
    ids = [r.id for r in rows]
    used: dict[uuid.UUID, int] = {}
    if ids:
        for qid, n in await session.execute(
            select(LessonQuestion.question_id, func.count())
            .where(LessonQuestion.question_id.in_(ids))
            .group_by(LessonQuestion.question_id)
        ):
            used[qid] = n
    stats = await _question_stats(session, ids)
    return [_question_out(r, used.get(r.id, 0), stats.get(str(r.id))) for r in rows]


async def _question_changed(session: AsyncSession, q: Question) -> None:
    """A question the phones keep offline changed: push when one of its lessons is published."""
    live = await session.scalar(
        select(func.count())
        .select_from(LessonQuestion)
        .join(Lesson, Lesson.id == LessonQuestion.lesson_id)
        .where(LessonQuestion.question_id == q.id, Lesson.state == "published")
    )
    await service.library_changed(session, [q.gouvernorat_code], push=bool(live))


async def _add_to_lesson(
    session: AsyncSession, principal: Principal, lesson_id: uuid.UUID, question_id: uuid.UUID
) -> None:
    lesson = await _lesson(session, principal, lesson_id)
    _may_write(principal, lesson.gouvernorat_code)
    last = await session.scalar(select(func.max(LessonQuestion.position)).where(LessonQuestion.lesson_id == lesson_id))
    session.add(LessonQuestion(lesson_id=lesson_id, question_id=question_id, position=(last or 0) + 1))


@router.post("/questions", response_model=s.QuestionOut, status_code=status.HTTP_201_CREATED)
async def create_question(body: s.QuestionWrite, principal: Trainer, session: Session) -> s.QuestionOut:
    q = Question(
        gouvernorat_code=_write_scope(principal, body.gouvernorat_code),
        skill_keys=await _skill_keys(session, body.skill_keys),
        topic_ids=await _topic_ids(session, principal, body.topic_ids),
        text=body.text.strip(),
        options=body.options,
        correct=body.correct,
        explanation=body.explanation,
        ref=body.ref,
        tags=body.tags,
        difficulty=body.difficulty,
        origin=body.origin,
        review="approved",
        reviewed_by_name=audit.name_of(principal),
        reviewed_at=service.now(),
        **_who(principal),
    )
    session.add(q)
    await session.flush()
    if body.lesson_id:
        await _add_to_lesson(session, principal, body.lesson_id, q.id)
    await _audit(session, principal, "question_created", f"training_question:{q.id}", q.gouvernorat_code)
    await session.commit()
    return _question_out(q)


async def _in_published(session: AsyncSession, question_id: uuid.UUID) -> bool:
    return bool(
        await session.scalar(
            select(func.count())
            .select_from(LessonQuestion)
            .join(Lesson, Lesson.id == LessonQuestion.lesson_id)
            .where(LessonQuestion.question_id == question_id, Lesson.state == "published")
        )
    )


def _set_question(q: Question, fields: dict[str, Any]) -> None:
    for k, v in fields.items():
        setattr(q, k, [uuid.UUID(x) for x in v] if k == "topic_ids" else v)
    q.version += 1
    q.updated_at = service.now()


@router.patch("/questions/{question_id}", response_model=s.QuestionOut)
async def patch_question(
    question_id: uuid.UUID, body: s.QuestionWrite, principal: Trainer, session: Session
) -> s.QuestionOut:
    """A question of a published lesson leaves the apps at once while its update waits for «نشر التحيين» (the phones
    drop it at the silent push); a question no published lesson uses changes at once."""
    q = await _question(session, principal, question_id)
    _may_write(principal, q.gouvernorat_code)
    fields = {
        "skill_keys": await _skill_keys(session, body.skill_keys),
        "topic_ids": [str(i) for i in await _topic_ids(session, principal, body.topic_ids)],
        "text": body.text.strip(),
        "options": body.options,
        "correct": body.correct,
        "explanation": body.explanation,
        "ref": body.ref,
        "tags": body.tags,
        "difficulty": body.difficulty,
    }
    if await _in_published(session, q.id):
        q.pending, q.pending_by_name, q.pending_at = fields, audit.name_of(principal), service.now()
        await _audit(session, principal, "question_update_held", f"training_question:{q.id}", q.gouvernorat_code)
        await _question_changed(session, q)
    else:
        _set_question(q, fields)
        await _audit(
            session, principal, "question_updated", f"training_question:{q.id}", q.gouvernorat_code, version=q.version
        )
        await service.library_changed(session, [q.gouvernorat_code], push=False)
    await session.commit()
    return _question_out(q)


@router.post("/questions/{question_id}/publish", response_model=s.QuestionOut)
async def publish_question_update(question_id: uuid.UUID, principal: Trainer, session: Session) -> s.QuestionOut:
    q = await _question(session, principal, question_id)
    _may_write(principal, q.gouvernorat_code)
    if not q.pending:
        raise HTTPException(status.HTTP_409_CONFLICT, "nothing_to_publish")
    _set_question(q, dict(q.pending))
    q.pending = q.pending_by_name = q.pending_at = None
    await _audit(
        session,
        principal,
        "question_update_published",
        f"training_question:{q.id}",
        q.gouvernorat_code,
        version=q.version,
    )
    await _question_changed(session, q)
    await session.commit()
    return _question_out(q)


@router.post("/questions/{question_id}/discard-update", response_model=s.QuestionOut)
async def discard_question_update(question_id: uuid.UUID, principal: Trainer, session: Session) -> s.QuestionOut:
    q = await _question(session, principal, question_id)
    _may_write(principal, q.gouvernorat_code)
    q.pending = q.pending_by_name = q.pending_at = None
    await _audit(session, principal, "question_update_discarded", f"training_question:{q.id}", q.gouvernorat_code)
    await _question_changed(session, q)
    await session.commit()
    return _question_out(q)


@router.post("/questions/{question_id}/review", response_model=s.QuestionOut)
async def review_question(
    question_id: uuid.UUID, body: s.ReviewWrite, principal: Trainer, session: Session
) -> s.QuestionOut:
    q = await _question(session, principal, question_id)
    _may_write(principal, q.gouvernorat_code)
    q.review = "approved" if body.decision == "approve" else "rejected"
    q.review_reason = body.reason
    q.reviewed_by_name, q.reviewed_at = audit.name_of(principal), service.now()
    await _audit(
        session,
        principal,
        f"question_{q.review}",
        f"training_question:{q.id}",
        q.gouvernorat_code,
        reason=body.reason,
        origin=q.origin,
    )
    await _question_changed(session, q)
    await session.commit()
    return _question_out(q)


@router.post("/questions/{question_id}/visibility", response_model=s.QuestionOut)
async def question_visibility(
    question_id: uuid.UUID, body: s.VisibilityWrite, principal: Trainer, session: Session
) -> s.QuestionOut:
    q = await _question(session, principal, question_id)
    _may_write(principal, q.gouvernorat_code)
    q.visibility, q.visibility_reason = body.visibility, body.reason
    q.active = body.visibility == "shown"
    q.updated_at = service.now()
    await _audit(
        session,
        principal,
        f"question_{body.visibility}",
        f"training_question:{q.id}",
        q.gouvernorat_code,
        reason=body.reason,
    )
    await _question_changed(session, q)
    await session.commit()
    return _question_out(q)


IMPORT_MAX_BYTES = 5 * 1024 * 1024
IMPORT_MAX_ROWS = 2000
XLSX = "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet"


@router.post("/questions/import", response_model=s.ImportResult)
async def import_questions(
    request: Request, principal: Trainer, session: Session, lesson_id: uuid.UUID | None = None
) -> s.ImportResult:
    """The school's spreadsheet (xlsx): speciality key, question, 2 to 6 options, the number of the right one (1 = the
    first), explanation, tags (comma separated), difficulty. The first row is the header; bad rows are reported."""
    from openpyxl import load_workbook

    data = await request.body()
    if len(data) > IMPORT_MAX_BYTES:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "file_too_large")
    try:
        sheet = load_workbook(io.BytesIO(data), read_only=True, data_only=True).active
    except Exception:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_workbook") from None
    assert sheet is not None
    skills = set(await session.scalars(select(Category.key).where(Category.kind == "skill")))
    g = None if principal.is_national else principal.gouvernorat_code
    created, skipped = 0, []
    rows = list(sheet.iter_rows(min_row=2, values_only=True))[:IMPORT_MAX_ROWS]
    for n, row in enumerate(rows, start=2):
        cells = ["" if c is None else str(c).strip() for c in row]
        cells += [""] * (11 - len(cells))
        skill, text, options = cells[0], cells[1], [c for c in cells[2:8] if c]
        try:
            right = int(float(cells[8])) - 1
            body = s.QuestionWrite(
                text=text,
                options=options,
                correct=right,
                explanation=cells[9] or None,
                skill_keys=[k.strip() for k in skill.split(",") if k.strip()],
                tags=[t.strip() for t in cells[10].split(",") if t.strip()] if len(cells) > 10 else [],
                origin="school",
            )
        except (ValueError, TypeError) as exc:
            skipped.append({"row": n, "reason": str(exc).splitlines()[0][:200]})
            continue
        if set(body.skill_keys) - skills:
            skipped.append({"row": n, "reason": "invalid_skill"})
            continue
        q = Question(
            gouvernorat_code=g,
            skill_keys=body.skill_keys,
            text=body.text,
            options=body.options,
            correct=body.correct,
            explanation=body.explanation,
            tags=body.tags,
            origin="school",
            review="approved",
            reviewed_by_name=audit.name_of(principal),
            reviewed_at=service.now(),
            **_who(principal),
        )
        session.add(q)
        await session.flush()
        if lesson_id:
            await _add_to_lesson(session, principal, lesson_id, q.id)
        created += 1
    await _audit(
        session, principal, "questions_imported", "training_question:import", g, created=created, skipped=len(skipped)
    )
    await session.commit()
    return s.ImportResult(created=created, skipped=skipped)


DRAFT_SCHEMA: dict[str, Any] = {
    "type": "object",
    "properties": {
        "questions": {
            "type": "array",
            "items": {
                "type": "object",
                "properties": {
                    "text": {"type": "string"},
                    "options": {"type": "array", "items": {"type": "string"}},
                    "correct": {"type": "integer"},
                    "explanation": {"type": "string"},
                    "paragraph": {"type": "integer"},
                },
                "required": ["text", "options", "correct", "paragraph"],
            },
        }
    },
    "required": ["questions"],
}
DRAFT_SYSTEM = (
    "أنت تساعد مكلّفا بتكوين أعوان الحماية المدنية. اكتب أسئلة اختيار من متعدّد بالعربية الفصحى من نصّ الدرس وحده، "
    "لا شيء خارجه. لكل سؤال أربعة خيارات قصيرة متمايزة، واحد منها صحيح بحسب النص، ورقم الفقرة (من 1) التي يُؤخذ منها، "
    "وشرح قصير للإجابة. لا تكرّر الأسئلة الموجودة. أجب بـ JSON فقط."
)


@router.post("/lessons/{lesson_id}/draft-questions", response_model=s.DraftResult)
async def draft_questions(
    lesson_id: uuid.UUID, principal: Trainer, session: Session, count: Annotated[int, Query(ge=1, le=8)] = 4
) -> s.DraftResult:
    """The local model drafts questions from the lesson's text; they wait for a person's review («pending»)."""
    from app.modules.decision.llm import LlmRejected, LlmUnavailable, get_llm

    lesson = await _lesson(session, principal, lesson_id, lock=True)
    _may_write(principal, lesson.gouvernorat_code)
    if not lesson.paragraphs:
        raise HTTPException(status.HTTP_409_CONFLICT, "lesson_empty")
    llm = get_llm()
    if llm is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "assistant_unavailable")
    have = [
        q.text
        for q in await session.scalars(
            select(Question)
            .join(LessonQuestion, LessonQuestion.question_id == Question.id)
            .where(LessonQuestion.lesson_id == lesson.id)
        )
    ]
    # The approved questions of the same specialities, given as examples of the house style (no training of a model).
    examples = list(
        await session.scalars(
            select(Question)
            .where(
                Question.review == "approved",
                Question.origin != "ai",
                Question.skill_keys.overlap(lesson.skill_keys or [""]),
            )
            .order_by(Question.updated_at.desc())
            .limit(3)
        )
    )
    text = "\n\n".join(f"الفقرة {i}: {p['title']}\n{p['body']}" for i, p in enumerate(lesson.paragraphs, start=1))
    user = (
        f"عنوان الدرس: {lesson.title}\n\n{text}\n\n"
        + ("أسئلة موجودة (لا تكرّرها):\n" + "\n".join(f"- {t}" for t in have) + "\n\n" if have else "")
        + (
            "أمثلة من أسلوب المدرسة:\n"
            + "\n".join(
                json.dumps({"text": e.text, "options": e.options, "correct": e.correct}, ensure_ascii=False)
                for e in examples
            )
            + "\n\n"
            if examples
            else ""
        )
        + f"اكتب {count} أسئلة."
    )
    try:
        raw = await llm.chat_json(DRAFT_SYSTEM, user, DRAFT_SCHEMA)
        drafts = json.loads(raw).get("questions", [])
    except LlmUnavailable:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "assistant_unavailable") from None
    except (LlmRejected, ValueError, AttributeError):
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "assistant_invalid_answer") from None
    created: list[Question] = []
    last = (
        await session.scalar(select(func.max(LessonQuestion.position)).where(LessonQuestion.lesson_id == lesson.id))
        or 0
    )
    for d in drafts[:count]:
        try:
            paragraph = int(d.get("paragraph", 0)) - 1
            body = s.QuestionWrite(
                text=str(d.get("text", "")),
                options=[str(o) for o in d.get("options", [])],
                correct=int(d.get("correct", -1)),
                explanation=str(d.get("explanation", "") or "")[:1000] or None,
            )
        except (ValueError, TypeError):
            continue
        if body.text in have:
            continue
        q = Question(
            gouvernorat_code=lesson.gouvernorat_code,
            skill_keys=lesson.skill_keys,
            topic_ids=lesson.topic_ids,
            text=body.text,
            options=body.options,
            correct=body.correct,
            explanation=body.explanation,
            ref={"lesson_id": str(lesson.id), "paragraph": paragraph}
            if 0 <= paragraph < len(lesson.paragraphs)
            else {"lesson_id": str(lesson.id)},
            origin="ai",
            review="pending",
            **_who(principal),
        )
        session.add(q)
        await session.flush()
        last += 1
        session.add(LessonQuestion(lesson_id=lesson.id, question_id=q.id, position=last))
        created.append(q)
        have.append(body.text)
    await _audit(
        session,
        principal,
        "questions_drafted",
        f"training_lesson:{lesson.id}",
        lesson.gouvernorat_code,
        created=len(created),
    )
    await session.commit()
    return s.DraftResult(created=[_question_out(q) for q in created])


# ---------------------------------------------------------------- media


@router.get("/media", response_model=list[s.MediaOut])
async def list_media(
    principal: Reader,
    session: Session,
    kind: str | None = None,
    skill: str | None = None,
    topic: uuid.UUID | None = None,
) -> list[s.MediaOut]:
    query = select(Media).where(service.content_scope(principal, Media.gouvernorat_code), Media.state != "rejected")
    if topic:
        query = query.where(Media.topic_ids.overlap(await _under(session, principal, topic)))
    if kind:
        query = query.where(Media.kind == kind)
    if skill:
        query = query.where(Media.skill_keys.contains([skill]))
    rows = list(await session.scalars(query.order_by(Media.created_at.desc()).limit(500)))
    used: dict[uuid.UUID, int] = defaultdict(int)
    if rows:
        for (mids,) in await session.execute(
            select(Lesson.media_ids).where(Lesson.media_ids.overlap([m.id for m in rows]))
        ):
            for m in mids:
                used[m] += 1
    return [_media_out(m, used.get(m.id, 0)) for m in rows]


@router.patch("/media/{media_id}", response_model=s.MediaOut)
async def patch_media(media_id: uuid.UUID, body: s.MediaWrite, principal: Trainer, session: Session) -> s.MediaOut:
    m = await _media(session, principal, media_id)
    _may_write(principal, m.gouvernorat_code)
    was_published, was_g = m.published, m.gouvernorat_code
    if principal.is_national:
        m.gouvernorat_code = body.gouvernorat_code
    m.title = body.title.strip()
    m.skill_keys = await _skill_keys(session, body.skill_keys)
    m.kind_keys = await _kind_keys(session, body.kind_keys)
    m.topic_ids = await _topic_ids(session, principal, body.topic_ids)
    m.source, m.chapters = body.source, body.chapters
    if body.published and m.state != "ready":
        raise HTTPException(status.HTTP_409_CONFLICT, "media_not_ready")
    if body.published and m.kind == "video" and m.duration_s is not None and m.duration_s > domain.VIDEO_MAX_S:
        raise HTTPException(status.HTTP_409_CONFLICT, "video_too_long")
    if body.published and not was_published and m.replaces_id is not None:
        # «نشر التحيين» of a medium: the new version takes the old one's place in the lessons, the old one is archived.
        old = await session.get(Media, m.replaces_id, with_for_update=True)
        for lesson in await session.scalars(
            select(Lesson).where(Lesson.media_ids.contains([m.replaces_id])).with_for_update()
        ):
            lesson.media_ids = [m.id if x == m.replaces_id else x for x in lesson.media_ids]
            if lesson.pending and "media_ids" in lesson.pending:
                lesson.pending = {
                    **lesson.pending,
                    "media_ids": [str(m.id) if x == str(m.replaces_id) else x for x in lesson.pending["media_ids"]],
                }
        if old is not None:
            old.published = False
    m.published = body.published
    m.updated_at = service.now()
    await _audit(
        session, principal, "media_updated", f"training_media:{m.id}", m.gouvernorat_code, published=m.published
    )
    await service.library_changed(session, [m.gouvernorat_code, was_g], push=m.published or was_published)
    await session.commit()
    return _media_out(m)


@router.post("/media/{media_id}/visibility", response_model=s.MediaOut)
async def media_visibility(
    media_id: uuid.UUID, body: s.VisibilityWrite, principal: Trainer, session: Session
) -> s.MediaOut:
    m = await _media(session, principal, media_id)
    _may_write(principal, m.gouvernorat_code)
    m.visibility, m.visibility_reason = body.visibility, body.reason
    m.visibility_by_name, m.visibility_at = audit.name_of(principal), service.now()
    await _audit(
        session, principal, f"media_{body.visibility}", f"training_media:{m.id}", m.gouvernorat_code, reason=body.reason
    )
    await service.library_changed(session, [m.gouvernorat_code], push=m.published)
    await session.commit()
    return _media_out(m)


@router.get("/media/{media_id}/url", response_model=s.MediaUrl)
async def media_url(media_id: uuid.UUID, principal: Reader, session: Session) -> s.MediaUrl:
    m = await session.get(Media, media_id)
    if m is None or m.state != "ready" or m.object_key is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    _may_read(principal, m.gouvernorat_code)
    store = get_store()
    return s.MediaUrl(
        url=store.presign_get(m.object_key, content_type=m.content_type, disposition="inline"),
        mobile_url=store.presign_get(m.mobile_key, disposition="inline") if m.mobile_key else None,
    )


@router.get("/sync", response_model=s.SyncStatus)
async def sync_status(principal: Reader, session: Session) -> s.SyncStatus:
    """What is published against what is updated, and which phones carry the library's last revision."""
    st = await service.setting(session)
    held_lessons = await session.scalar(
        select(func.count())
        .select_from(Lesson)
        .where(service.content_scope(principal, Lesson.gouvernorat_code), Lesson.pending.is_not(None))
    )
    held_questions = await session.scalar(
        select(func.count())
        .select_from(Question)
        .where(service.content_scope(principal, Question.gouvernorat_code), Question.pending.is_not(None))
    )
    held_media = await session.scalar(
        select(func.count())
        .select_from(Media)
        .where(
            service.content_scope(principal, Media.gouvernorat_code),
            Media.replaces_id.is_not(None),
            Media.state == "ready",
            Media.published.is_(False),
            Media.visibility == "shown",
        )
    )
    published = list(
        await session.scalars(
            select(Lesson.id).where(
                service.content_scope(principal, Lesson.gouvernorat_code), Lesson.state == "published"
            )
        )
    )
    usable = await service.question_ids(session, published)
    short = sum(1 for lid in published if len(usable.get(lid, [])) < domain.LESSON_QUESTIONS_MIN)
    devices = select(StaffDevice.id).where(
        StaffDevice.revoked_at.is_(None), service.owned_scope(principal, StaffDevice.gouvernorat_code)
    )
    total = await session.scalar(select(func.count()).select_from(devices.subquery()))
    rows = (
        await session.execute(
            select(DeviceSync.rev, func.count(), func.max(DeviceSync.synced_at))
            .where(DeviceSync.device_id.in_(devices))
            .group_by(DeviceSync.rev)
        )
    ).all()
    current = sum(n for rev, n, _ in rows if rev >= st.library_rev)
    return s.SyncStatus(
        revision=st.library_rev,
        held_lessons=held_lessons or 0,
        held_questions=held_questions or 0,
        held_media=held_media or 0,
        short_lessons=short,
        devices=total or 0,
        devices_current=current,
        devices_behind=sum(n for _, n, _ in rows) - current,
        devices_never=(total or 0) - sum(n for _, n, _ in rows),
        last_sync=max((at for _, _, at in rows), default=None),
    )


# ---------------------------------------------------------------- campaigns


async def _campaign_out(session: AsyncSession, cs: list[Campaign], today: date) -> list[s.CampaignOut]:
    ids = [c.id for c in cs]
    stats: dict[uuid.UUID, list[int]] = defaultdict(lambda: [0, 0, 0, 0])
    if ids:
        rows = await session.execute(
            select(
                Assignment.campaign_id, Assignment.agent_id, Assignment.state, Assignment.due, Assignment.done_at
            ).where(Assignment.campaign_id.in_(ids), Assignment.state != "cancelled")
        )
        agents: dict[uuid.UUID, set[uuid.UUID]] = defaultdict(set)
        for cid, agent_id, state, due, done_at in rows:
            if cid is None:
                continue
            st = stats[cid]
            st[0] += 1
            agents[cid].add(agent_id)
            if state == "done":
                st[1] += 1
                if due is None or done_at is None or done_at.date() <= due:
                    st[2] += 1
        for cid, a in agents.items():
            stats[cid][3] = len(a)
    titles = (
        {
            le.id: le.title
            for le in await session.scalars(select(Lesson).where(Lesson.id.in_({x for c in cs for x in c.lesson_ids})))
        }
        if cs
        else {}
    )
    return [
        s.CampaignOut(
            id=c.id,
            gouvernorat_code=c.gouvernorat_code,
            title=c.title,
            source_kind=c.source_kind,
            source_ref=c.source_ref,
            incident_id=c.incident_id,
            lesson_ids=c.lesson_ids,
            lesson_titles=[titles.get(x, "") for x in c.lesson_ids],
            skill_keys=c.skill_keys,
            unit_ids=c.unit_ids,
            target_gouvernorats=c.target_gouvernorats,
            agents=stats[c.id][3],
            due=c.due,
            state=c.state,
            assigned=stats[c.id][0],
            done=stats[c.id][1],
            done_in_time=stats[c.id][2],
            pct=_pct(stats[c.id][1], stats[c.id][0]) or 0,
            created_by_name=c.created_by_name,
            created_at=c.created_at,
            closed_at=c.closed_at,
        )
        for c in cs
    ]


@router.get("/campaigns", response_model=list[s.CampaignOut])
async def list_campaigns(principal: Reader, session: Session, state: str | None = None) -> list[s.CampaignOut]:
    query = select(Campaign).where(
        or_(
            service.content_scope(principal, Campaign.gouvernorat_code),
            Campaign.target_gouvernorats.contains([principal.gouvernorat_code or 0]),
        )
    )
    if state:
        query = query.where(Campaign.state == state)
    cs = list(await session.scalars(query.order_by(Campaign.created_at.desc()).limit(200)))
    return await _campaign_out(session, cs, service.today())


@router.post("/campaigns", response_model=s.CampaignOut, status_code=status.HTTP_201_CREATED)
async def create_campaign(body: s.CampaignWrite, principal: Trainer, session: Session) -> s.CampaignOut:
    if body.due < service.today():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "due_in_past")
    g = None if principal.is_national else principal.gouvernorat_code
    if not principal.is_national and any(t != principal.gouvernorat_code for t in body.target_gouvernorats):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    lessons = list(await session.scalars(select(Lesson).where(Lesson.id.in_(body.lesson_ids))))
    if len(lessons) != len(set(body.lesson_ids)) or not all(service.lesson_live(le) for le in lessons):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "lesson_not_published")
    for le in lessons:
        _may_read(principal, le.gouvernorat_code)
    if body.incident_id is not None:
        inc = await session.get(Incident, body.incident_id)
        if inc is None or (
            inc.gouvernorat_code is not None and not principal.can_access_gouvernorat(inc.gouvernorat_code)
        ):
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "incident_not_found")
    c = Campaign(
        gouvernorat_code=g,
        title=body.title.strip(),
        source_kind=body.source_kind,
        source_ref=body.source_ref,
        incident_id=body.incident_id,
        lesson_ids=list(dict.fromkeys(body.lesson_ids)),
        skill_keys=await _skill_keys(session, body.skill_keys),
        unit_ids=body.unit_ids,
        agent_ids=body.agent_ids,
        target_gouvernorats=body.target_gouvernorats,
        due=body.due,
        **_who(principal),
    )
    session.add(c)
    await session.flush()
    n = await service.launch(session, c)
    if body.suggestion_id is not None:
        sug = await session.get(Suggestion, body.suggestion_id, with_for_update=True)
        if sug is not None and sug.state == "open" and principal.can_access_gouvernorat(sug.gouvernorat_code):
            sug.state, sug.decided_by_name, sug.decided_at = "accepted", audit.name_of(principal), service.now()
    await _audit(session, principal, "campaign_launched", f"training_campaign:{c.id}", g, assigned=n, title=c.title)
    await session.commit()
    return (await _campaign_out(session, [c], service.today()))[0]


@router.get("/campaigns/{campaign_id}", response_model=s.CampaignProgress)
async def campaign_progress(campaign_id: uuid.UUID, principal: Reader, session: Session) -> s.CampaignProgress:
    c = await session.get(Campaign, campaign_id)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "campaign_not_found")
    _may_read(principal, c.gouvernorat_code)
    rows = await session.execute(
        select(Assignment.unit_id, Assignment.gouvernorat_code, Assignment.state, func.count())
        .where(
            Assignment.campaign_id == c.id,
            Assignment.state != "cancelled",
            service.owned_scope(principal, Assignment.gouvernorat_code),
        )
        .group_by(Assignment.unit_id, Assignment.gouvernorat_code, Assignment.state)
    )
    per: dict[tuple[uuid.UUID | None, int], list[int]] = defaultdict(lambda: [0, 0])
    for unit_id, g, state, n in rows:
        per[(unit_id, g)][0] += n
        if state == "done":
            per[(unit_id, g)][1] += n
    names = (
        {u.id: u.name_ar for u in await session.scalars(select(Unit).where(Unit.id.in_([k[0] for k in per if k[0]])))}
        if per
        else {}
    )
    units = sorted(
        (
            s.UnitProgress(
                unit_id=u,
                unit_name=names.get(u) if u else None,
                gouvernorat_code=g,
                assigned=a,
                done=d,
                pct=_pct(d, a) or 0,
            )
            for (u, g), (a, d) in per.items()
        ),
        key=lambda x: x.pct,
    )
    return s.CampaignProgress(campaign=(await _campaign_out(session, [c], service.today()))[0], units=units)


@router.post("/campaigns/{campaign_id}/close", response_model=s.CampaignOut)
async def close_campaign(campaign_id: uuid.UUID, principal: Trainer, session: Session) -> s.CampaignOut:
    c = await session.get(Campaign, campaign_id, with_for_update=True)
    if c is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "campaign_not_found")
    _may_write(principal, c.gouvernorat_code)
    c.state, c.closed_at = "closed", service.now()
    await _audit(session, principal, "campaign_closed", f"training_campaign:{c.id}", c.gouvernorat_code)
    await session.commit()
    return (await _campaign_out(session, [c], service.today()))[0]


# ---------------------------------------------------------------- the results sheet and the board


def _period(date_from: date | None, date_to: date | None) -> tuple[date, date]:
    to = date_to or service.today()
    frm = date_from or (to - timedelta(days=90))
    if frm > to or (to - frm).days > 731:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_period")
    return frm, to


async def _sheet(
    session: AsyncSession,
    principal: Principal,
    frm: date,
    to: date,
    gouvernorat: int | None,
    unit_id: uuid.UUID | None,
    skill: str | None,
    lesson_id: uuid.UUID | None,
    campaign_id: uuid.UUID | None,
    status_: str | None,
) -> s.Sheet:
    """Every assignment whose due date (or, without one, its assignment) falls in the period."""
    if gouvernorat is not None and not principal.can_access_gouvernorat(gouvernorat):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    day = func.coalesce(Assignment.due, func.date(Assignment.assigned_at))
    q = (
        select(Assignment, Agent, Lesson.title, Unit.name_ar, Campaign.title)
        .join(Agent, Agent.id == Assignment.agent_id)
        .join(Lesson, Lesson.id == Assignment.lesson_id)
        .outerjoin(Unit, Unit.id == Assignment.unit_id)
        .outerjoin(Campaign, Campaign.id == Assignment.campaign_id)
        .where(day >= frm, day <= to, service.owned_scope(principal, Assignment.gouvernorat_code))
    )
    if gouvernorat is not None:
        q = q.where(Assignment.gouvernorat_code == gouvernorat)
    if unit_id is not None:
        q = q.where(Assignment.unit_id == unit_id)
    if skill:
        q = q.where(Lesson.skill_keys.contains([skill]))
    if lesson_id is not None:
        q = q.where(Assignment.lesson_id == lesson_id)
    if campaign_id is not None:
        q = q.where(Assignment.campaign_id == campaign_id)
    rows = (await session.execute(q.order_by(Unit.name_ar, Agent.full_name, day).limit(SHEET_MAX + 1))).all()
    today = service.today()
    out: list[s.SheetRow] = []
    counts = dict.fromkeys(domain.SHEET_STATES, 0)
    scores: list[int] = []
    for a, agent, title, unit_name, ctitle in rows[:SHEET_MAX]:
        st = domain.sheet_state(a.state, a.due, a.done_at.date() if a.done_at else None, a.attempts, today)
        if status_ and st != status_:
            continue
        counts[st] += 1
        if a.best_pct is not None:
            scores.append(a.best_pct)
        out.append(
            s.SheetRow(
                assignment_id=a.id,
                agent_id=agent.id,
                agent_name=agent.full_name,
                matricule=agent.matricule,
                rank=agent.rank,
                unit_id=a.unit_id,
                unit_name=unit_name,
                gouvernorat_code=a.gouvernorat_code,
                lesson_id=a.lesson_id,
                lesson_title=title,
                reason=a.reason,
                campaign_title=ctitle,
                skill_key=a.skill_key,
                assigned_at=a.assigned_at,
                due=a.due,
                done_at=a.done_at,
                attempts=a.attempts,
                best_pct=a.best_pct,
                status=st,
            )
        )
    finished = counts["done"] + counts["done_late"] + counts["late"]
    return s.Sheet(
        period_from=frm,
        period_to=to,
        rows=out,
        counts=counts,
        in_time_pct=_pct(counts["done"], finished),
        mean_pct=round(sum(scores) / len(scores)) if scores else None,
        truncated=len(rows) > SHEET_MAX,
    )


@router.get("/results", response_model=s.Sheet)
async def results(
    principal: Reader,
    session: Session,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    gouvernorat: int | None = None,
    unit_id: uuid.UUID | None = None,
    skill: str | None = None,
    lesson_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    status_: Annotated[str | None, Query(alias="status")] = None,
) -> s.Sheet:
    frm, to = _period(date_from, date_to)
    return await _sheet(session, principal, frm, to, gouvernorat, unit_id, skill, lesson_id, campaign_id, status_)


STATUS_AR = {
    "done": "أنجز في الأجل",
    "done_late": "أنجز بعد الأجل",
    "late": "متأخّر",
    "in_progress": "بدأ ولم ينجح بعد",
    "not_started": "لم يبدأ",
    "cancelled": "ملغى",
}
REASON_AR = {
    "cert": "قبل انتهاء الشهادة",
    "campaign": "حملة",
    "induction": "تكوين أساسي",
    "suggested": "مقترح",
    "manual": "إسناد يدوي",
}


@router.get("/results/export")
@router.get("/results.xlsx")
async def results_export(
    principal: Reader,
    session: Session,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
    gouvernorat: int | None = None,
    unit_id: uuid.UUID | None = None,
    skill: str | None = None,
    lesson_id: uuid.UUID | None = None,
    campaign_id: uuid.UUID | None = None,
    status_: Annotated[str | None, Query(alias="status")] = None,
    format: table_export.Format = "xlsx",
) -> Response:
    """The results sheet as CSV, Excel or PDF (``/results.xlsx`` is the former address of the workbook)."""
    frm, to = _period(date_from, date_to)
    sheet = await _sheet(session, principal, frm, to, gouvernorat, unit_id, skill, lesson_id, campaign_id, status_)
    head = [
        "الولاية",
        "المركز",
        "العون",
        "الرقم",
        "الرتبة",
        "الدرس",
        "السبب",
        "الحملة",
        "الأجل",
        "تاريخ الإنجاز",
        "المحاولات",
        "أفضل علامة %",
        "الحالة",
    ]
    rows = [
        [
            r.gouvernorat_code,
            r.unit_name or "",
            r.agent_name,
            r.matricule,
            r.rank or "",
            r.lesson_title,
            REASON_AR.get(r.reason, r.reason),
            r.campaign_title or "",
            r.due.isoformat() if r.due else "",
            r.done_at.date().isoformat() if r.done_at else "",
            r.attempts,
            r.best_pct if r.best_pct is not None else "",
            STATUS_AR[r.status],
        ]
        for r in sheet.rows
    ]
    title = f"كشف نتائج التكوين المستمر من {frm.isoformat()} إلى {to.isoformat()}"
    book = table_export.Book(
        title,
        [
            table_export.Sheet("كشف النتائج", head, rows),
            table_export.Sheet("الحصيلة", ["الحالة", "العدد"], [[STATUS_AR[k], n] for k, n in sheet.counts.items()]),
        ],
    )
    content = table_export.render(book, format)
    await _audit(
        session, principal, "results_exported", "training:results", gouvernorat, rows=len(sheet.rows), format=format
    )
    await session.commit()
    return table_export.response(content, format, f"training-results-{frm}-{to}")


@router.get("/board", response_model=s.Board)
async def board(
    principal: Reader, session: Session, gouvernorat: int | None = None, unit_id: uuid.UUID | None = None
) -> s.Board:
    if gouvernorat is not None and not principal.can_access_gouvernorat(gouvernorat):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    today = service.today()
    st = await service.setting(session)

    def scoped(q: Any, g_col: Any, u_col: Any) -> Any:
        q = q.where(service.owned_scope(principal, g_col))
        if gouvernorat is not None:
            q = q.where(g_col == gouvernorat)
        if unit_id is not None:
            q = q.where(u_col == unit_id)
        return q

    since = today - timedelta(days=90)
    rows = (
        await session.execute(
            scoped(
                select(Assignment, Agent.full_name, Lesson.title, Unit.name_ar)
                .join(Agent, Agent.id == Assignment.agent_id)
                .join(Lesson, Lesson.id == Assignment.lesson_id)
                .outerjoin(Unit, Unit.id == Assignment.unit_id)
                .where(
                    or_(
                        Assignment.state == "open",
                        Assignment.assigned_at >= datetime.combine(since, datetime.min.time(), tzinfo=UTC),
                    )
                ),
                Assignment.gouvernorat_code,
                Assignment.unit_id,
            )
        )
    ).all()
    s_max = await service.setting(session)
    alerts: list[s.AgentAlert] = []
    per_unit: dict[tuple[uuid.UUID | None, int], dict[str, Any]] = {}
    late = open_ = done = done_in_time = 0
    for a, name, title, unit_name in rows:
        key = (a.unit_id, a.gouvernorat_code)
        u = per_unit.setdefault(
            key, {"name": unit_name, "agents": set(), "open": 0, "late": 0, "done": 0, "in_time": 0}
        )
        u["agents"].add(a.agent_id)
        if a.state == "open":
            open_ += 1
            u["open"] += 1
            if a.due is not None and today > a.due:
                late += 1
                u["late"] += 1
                alerts.append(
                    s.AgentAlert(
                        agent_id=a.agent_id,
                        agent_name=name,
                        unit_name=unit_name,
                        kind="late",
                        lesson_title=title,
                        due=a.due,
                        detail=None,
                    )
                )
            elif a.attempts >= s_max.max_attempts:
                alerts.append(
                    s.AgentAlert(
                        agent_id=a.agent_id,
                        agent_name=name,
                        unit_name=unit_name,
                        kind="failed",
                        lesson_title=title,
                        due=a.due,
                        detail=str(a.attempts),
                    )
                )
        elif a.state == "done":
            done += 1
            u["done"] += 1
            if a.due is None or (a.done_at is not None and a.done_at.date() <= a.due):
                done_in_time += 1
                u["in_time"] += 1
    soon = (
        await session.execute(
            scoped(
                select(AgentSkill, Agent.full_name, Unit.name_ar, Agent.id)
                .join(Agent, Agent.id == AgentSkill.agent_id)
                .outerjoin(Unit, Unit.id == Agent.unit_id)
                .where(
                    AgentSkill.cert_expires >= today, AgentSkill.cert_expires <= today + timedelta(days=st.assign_days)
                ),
                Agent.gouvernorat_code,
                Agent.unit_id,
            )
        )
    ).all()
    for sk, name, unit_name, agent_id in soon:
        assert sk.cert_expires is not None
        if (sk.cert_expires - today).days <= st.alert_days:
            alerts.append(
                s.AgentAlert(
                    agent_id=agent_id,
                    agent_name=name,
                    unit_name=unit_name,
                    kind="cert_soon",
                    lesson_title=None,
                    due=sk.cert_expires,
                    detail=sk.skill_key,
                )
            )
    first = (
        await session.execute(
            scoped(
                select(Attempt.agent_id, Attempt.lesson_id, func.min(Attempt.taken_at), func.bool_or(Attempt.passed))
                .where(
                    Attempt.practice.is_(False),
                    Attempt.taken_at >= datetime.combine(since, datetime.min.time(), tzinfo=UTC),
                )
                .group_by(Attempt.agent_id, Attempt.lesson_id),
                Attempt.gouvernorat_code,
                Attempt.gouvernorat_code
                if unit_id is None
                else Attempt.agent_id.in_(select(Agent.id).where(Agent.unit_id == unit_id)),
            )
            if unit_id is None
            else select(Attempt.agent_id, Attempt.lesson_id, func.min(Attempt.taken_at), func.bool_or(Attempt.passed))
            .where(
                Attempt.practice.is_(False),
                Attempt.agent_id.in_(select(Agent.id).where(Agent.unit_id == unit_id)),
                service.owned_scope(principal, Attempt.gouvernorat_code),
            )
            .group_by(Attempt.agent_id, Attempt.lesson_id)
        )
    ).all()
    first_ok = 0
    if first:
        firsts = {(ag, le): at for ag, le, at, _ in first}
        passed_first = await session.execute(
            select(Attempt.agent_id, Attempt.lesson_id, Attempt.taken_at, Attempt.passed).where(
                Attempt.practice.is_(False), Attempt.agent_id.in_({k[0] for k in firsts})
            )
        )
        for ag, le, at, ok in passed_first:
            if firsts.get((ag, le)) == at and ok:
                first_ok += 1
    # The weakest questions of the scope (at least 5 answers).
    weak_rows = await session.execute(
        scoped(
            select(Attempt.answers).where(
                Attempt.practice.is_(False),
                Attempt.taken_at >= datetime.combine(since, datetime.min.time(), tzinfo=UTC),
            ),
            Attempt.gouvernorat_code,
            Attempt.agent_id.in_(select(Agent.id).where(Agent.unit_id == unit_id))
            if unit_id is not None
            else Attempt.gouvernorat_code,
        )
        if unit_id is not None
        else scoped(
            select(Attempt.answers).where(
                Attempt.practice.is_(False),
                Attempt.taken_at >= datetime.combine(since, datetime.min.time(), tzinfo=UTC),
            ),
            Attempt.gouvernorat_code,
            Attempt.gouvernorat_code,
        )
    )
    tally: dict[str, list[Any]] = {}
    for (answers,) in weak_rows:
        for x in answers:
            t = tally.setdefault(x["question_id"], [x.get("text", ""), 0, 0])
            t[1] += 1
            t[2] += int(x.get("choice") is not None and x.get("choice") == x.get("correct"))
    weak = sorted(
        (
            s.WeakQuestion(question_id=uuid.UUID(k), text=v[0], answered=v[1], right_pct=_pct(v[2], v[1]) or 0)
            for k, v in tally.items()
            if v[1] >= 5
        ),
        key=lambda w: w.right_pct,
    )[:5]
    cs = list(
        await session.scalars(
            select(Campaign)
            .where(Campaign.state == "active", service.content_scope(principal, Campaign.gouvernorat_code))
            .order_by(Campaign.due)
        )
    )
    order = {"late": 0, "failed": 1, "cert_soon": 2}
    return s.Board(
        in_time_pct=_pct(done_in_time, done + late),
        late=late,
        open=open_,
        certs_soon=len(soon),
        first_try_pct=_pct(first_ok, len(first)),
        alerts=sorted(alerts, key=lambda x: (order[x.kind], x.due or today))[:200],
        units=sorted(
            (
                s.UnitRow(
                    unit_id=k[0],
                    unit_name=v["name"],
                    gouvernorat_code=k[1],
                    agents=len(v["agents"]),
                    open=v["open"],
                    late=v["late"],
                    done=v["done"],
                    in_time_pct=_pct(v["in_time"], v["done"] + v["late"]),
                )
                for k, v in per_unit.items()
            ),
            key=lambda r: (-(r.late), r.unit_name or ""),
        ),
        weak=weak,
        campaigns=await _campaign_out(session, cs, today),
    )


# ---------------------------------------------------------------- one agent (the personnel file)


def _assignment_out(a: Assignment, title: str, ctitle: str | None, today: date) -> s.AssignmentOut:
    return s.AssignmentOut(
        id=a.id,
        lesson_id=a.lesson_id,
        lesson_title=title,
        reason=a.reason,
        campaign_title=ctitle,
        skill_key=a.skill_key,
        cert_expires=a.cert_expires,
        due=a.due,
        state=a.state,
        status=domain.sheet_state(a.state, a.due, a.done_at.date() if a.done_at else None, a.attempts, today),
        attempts=a.attempts,
        best_pct=a.best_pct,
        done_at=a.done_at,
    )


@router.get("/agents/{agent_id}", response_model=s.AgentTraining)
async def agent_training(agent_id: uuid.UUID, principal: Reader, session: Session) -> s.AgentTraining:
    agent = await session.get(Agent, agent_id)
    if agent is None or not principal.can_access_gouvernorat(agent.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "agent_not_found")
    today = service.today()
    unit = await session.get(Unit, agent.unit_id)
    rows = (
        await session.execute(
            select(Assignment, Lesson.title, Campaign.title)
            .join(Lesson, Lesson.id == Assignment.lesson_id)
            .outerjoin(Campaign, Campaign.id == Assignment.campaign_id)
            .where(Assignment.agent_id == agent.id)
            .order_by(Assignment.assigned_at.desc())
            .limit(200)
        )
    ).all()
    assignments = [_assignment_out(a, t, c, today) for a, t, c in rows]
    skills = (await service.skills_of(session, [agent.id])).get(agent.id, {})
    lines = []
    for key, sk in sorted(skills.items()):
        lines.append(
            s.AgentSkillLine(
                skill_key=key,
                level=sk.level,
                cert_expires=sk.cert_expires,
                days_left=(sk.cert_expires - today).days if sk.cert_expires else None,
                open_lessons=[a.lesson_title for a in assignments if a.state == "open" and a.skill_key == key],
            )
        )
    attempts = (
        await session.execute(
            select(Attempt, Lesson.title)
            .join(Lesson, Lesson.id == Attempt.lesson_id)
            .where(Attempt.agent_id == agent.id)
            .order_by(Attempt.taken_at.desc())
            .limit(100)
        )
    ).all()
    return s.AgentTraining(
        agent_id=agent.id,
        agent_name=agent.full_name,
        unit_name=unit.name_ar if unit else None,
        skills=lines,
        assignments=assignments,
        attempts=[
            s.AttemptOut(
                id=x.id,
                lesson_id=x.lesson_id,
                lesson_title=t,
                taken_at=x.taken_at,
                score_pct=x.score_pct,
                passed=x.passed,
                practice=x.practice,
            )
            for x, t in attempts
        ],
    )


@router.post("/agents/{agent_id}/assign", response_model=s.AssignmentOut, status_code=status.HTTP_201_CREATED)
async def assign_agent(
    agent_id: uuid.UUID, body: s.ManualAssign, principal: Trainer, session: Session
) -> s.AssignmentOut:
    agent = await session.get(Agent, agent_id)
    if agent is None or not principal.can_access_gouvernorat(agent.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "agent_not_found")
    lesson = await _lesson(session, principal, body.lesson_id)
    if not service.lesson_live(lesson) or (lesson.gouvernorat_code not in (None, agent.gouvernorat_code)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "lesson_not_published")
    a = await service.assign(session, agent, lesson, "manual", body.due)
    if a is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_assigned")
    await service.push_agents(session, [agent.id], "assigned")
    await _audit(
        session, principal, "assigned", f"training_assignment:{a.id}", agent.gouvernorat_code, agent_id=str(agent.id)
    )
    await session.commit()
    return _assignment_out(a, lesson.title, None, service.today())


@router.post("/assignments/{assignment_id}/cancel", response_model=s.AssignmentOut)
async def cancel_assignment(
    assignment_id: uuid.UUID, body: s.CancelWrite, principal: Trainer, session: Session
) -> s.AssignmentOut:
    a = await session.get(Assignment, assignment_id, with_for_update=True)
    if a is None or not principal.can_access_gouvernorat(a.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "assignment_not_found")
    if a.state != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "assignment_closed")
    a.state, a.cancelled_reason = "cancelled", body.reason
    lesson = await session.get(Lesson, a.lesson_id)
    await _audit(
        session,
        principal,
        "assignment_cancelled",
        f"training_assignment:{a.id}",
        a.gouvernorat_code,
        reason=body.reason,
    )
    await session.commit()
    return _assignment_out(a, lesson.title if lesson else "", None, service.today())


# ---------------------------------------------------------------- suggestions


@router.get("/suggestions", response_model=list[s.SuggestionOut])
async def list_suggestions(principal: Reader, session: Session, state: str = "open") -> list[s.SuggestionOut]:
    rows = list(
        await session.scalars(
            select(Suggestion)
            .where(service.owned_scope(principal, Suggestion.gouvernorat_code), Suggestion.state == state)
            .order_by(Suggestion.created_at.desc())
            .limit(300)
        )
    )
    names = (
        {
            a.id: a.full_name
            for a in await session.scalars(select(Agent).where(Agent.id.in_([r.agent_id for r in rows if r.agent_id])))
        }
        if rows
        else {}
    )
    return [
        s.SuggestionOut(
            id=r.id,
            gouvernorat_code=r.gouvernorat_code,
            kind=r.kind,
            title=r.title,
            detail=r.detail,
            evidence=r.evidence,
            agent_id=r.agent_id,
            agent_name=names.get(r.agent_id) if r.agent_id else None,
            lesson_id=r.lesson_id,
            state=r.state,
            reason=r.reason,
            decided_by_name=r.decided_by_name,
            created_at=r.created_at,
        )
        for r in rows
    ]


@router.post("/suggestions/{suggestion_id}/decide", response_model=s.SuggestionOut)
async def decide_suggestion(
    suggestion_id: uuid.UUID, body: s.SuggestionDecide, principal: Trainer, session: Session
) -> s.SuggestionOut:
    sug = await session.get(Suggestion, suggestion_id, with_for_update=True)
    if sug is None or not principal.can_access_gouvernorat(sug.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "suggestion_not_found")
    if sug.state != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "suggestion_closed")
    if body.decision == "accept" and sug.kind == "agent_lesson" and sug.agent_id and sug.lesson_id:
        agent = await session.get(Agent, sug.agent_id)
        lesson = await session.get(Lesson, sug.lesson_id)
        if agent is not None and lesson is not None and service.lesson_live(lesson):
            await service.assign(session, agent, lesson, "suggested", None)
            await service.push_agents(session, [agent.id], "assigned")
    sug.state = "accepted" if body.decision == "accept" else "dismissed"
    sug.reason, sug.decided_by_name, sug.decided_at = body.reason, audit.name_of(principal), service.now()
    await _audit(
        session,
        principal,
        f"suggestion_{sug.state}",
        f"training_suggestion:{sug.id}",
        sug.gouvernorat_code,
        kind=sug.kind,
        reason=body.reason,
    )
    await session.commit()
    return s.SuggestionOut(
        id=sug.id,
        gouvernorat_code=sug.gouvernorat_code,
        kind=sug.kind,
        title=sug.title,
        detail=sug.detail,
        evidence=sug.evidence,
        agent_id=sug.agent_id,
        agent_name=None,
        lesson_id=sug.lesson_id,
        state=sug.state,
        reason=sug.reason,
        decided_by_name=sug.decided_by_name,
        created_at=sug.created_at,
    )


# ---------------------------------------------------------------- training times in the duties (optional)


async def _slot_out(session: AsyncSession, slots: list[Slot]) -> list[s.SlotOut]:
    units = (
        {u.id: u.name_ar for u in await session.scalars(select(Unit).where(Unit.id.in_({x.unit_id for x in slots})))}
        if slots
        else {}
    )
    titles = (
        {
            le.id: le.title
            for le in await session.scalars(
                select(Lesson).where(Lesson.id.in_({i for x in slots for i in x.lesson_ids}))
            )
        }
        if slots
        else {}
    )
    return [
        s.SlotOut(
            id=x.id,
            unit_id=x.unit_id,
            unit_name=units.get(x.unit_id),
            gouvernorat_code=x.gouvernorat_code,
            starts_at=x.starts_at,
            minutes=x.minutes,
            lesson_ids=x.lesson_ids,
            lesson_titles=[titles.get(i, "") for i in x.lesson_ids],
            note=x.note,
            state=x.state,
            cancelled_reason=x.cancelled_reason,
            created_by_name=x.created_by_name,
        )
        for x in slots
    ]


SlotReader = Annotated[Principal, Depends(require_roles(TRAINER, Role.OPS_MANAGER))]


@router.get("/slots", response_model=list[s.SlotOut])
async def list_slots(
    principal: SlotReader,
    session: Session,
    unit_id: uuid.UUID | None = None,
    date_from: Annotated[date | None, Query(alias="from")] = None,
    date_to: Annotated[date | None, Query(alias="to")] = None,
) -> list[s.SlotOut]:
    frm = date_from or service.today()
    to = date_to or frm + timedelta(days=31)
    q = select(Slot).where(
        service.owned_scope(principal, Slot.gouvernorat_code),
        Slot.starts_at >= datetime.combine(frm, datetime.min.time(), tzinfo=UTC),
        Slot.starts_at < datetime.combine(to + timedelta(days=1), datetime.min.time(), tzinfo=UTC),
    )
    if unit_id:
        q = q.where(Slot.unit_id == unit_id)
    return await _slot_out(session, list(await session.scalars(q.order_by(Slot.starts_at).limit(500))))


@router.post("/slots", response_model=s.SlotOut, status_code=status.HTTP_201_CREATED)
async def create_slot(body: s.SlotWrite, principal: SlotReader, session: Session) -> s.SlotOut:
    unit = await session.get(Unit, body.unit_id)
    if unit is None or not principal.can_access_gouvernorat(unit.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unit_not_found")
    if body.starts_at < service.now() - timedelta(hours=1):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "starts_in_past")
    x = Slot(
        gouvernorat_code=unit.gouvernorat_code,
        unit_id=unit.id,
        starts_at=body.starts_at,
        minutes=body.minutes,
        lesson_ids=list(dict.fromkeys(body.lesson_ids)),
        note=body.note,
        created_by_name=audit.name_of(principal),
    )
    session.add(x)
    await session.flush()
    await _audit(session, principal, "slot_created", f"training_slot:{x.id}", unit.gouvernorat_code)
    await session.commit()
    return (await _slot_out(session, [x]))[0]


@router.post("/slots/{slot_id}/cancel", response_model=s.SlotOut)
async def cancel_slot(slot_id: uuid.UUID, body: s.CancelWrite, principal: SlotReader, session: Session) -> s.SlotOut:
    x = await session.get(Slot, slot_id, with_for_update=True)
    if x is None or not principal.can_access_gouvernorat(x.gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "slot_not_found")
    x.state, x.cancelled_reason = "cancelled", body.reason
    await _audit(session, principal, "slot_cancelled", f"training_slot:{x.id}", x.gouvernorat_code, reason=body.reason)
    await session.commit()
    return (await _slot_out(session, [x]))[0]


# ---------------------------------------------------------------- the staff app («تكويني»)


def _crew_media(m: Media) -> s.CrewMedia:
    return s.CrewMedia(
        id=m.id,
        kind=m.kind,
        title=m.title,
        skill_keys=m.skill_keys,
        topic_ids=m.topic_ids,
        duration_s=m.duration_s,
        pages=m.pages,
        bytes=m.mobile_bytes or m.bytes,
        chapters=m.chapters,
        version=m.version,
    )


def _media_live(m: Media) -> bool:
    return m.state == "ready" and m.visibility == "shown"


async def _crew_lessons(session: AsyncSession, lessons: list[Lesson], st: Setting) -> list[s.CrewLesson]:
    qids = await service.question_ids(session, [le.id for le in lessons])
    questions = (
        {
            q.id: q
            for q in await session.scalars(
                select(Question).where(Question.id.in_({i for v in qids.values() for i in v}))
            )
        }
        if qids
        else {}
    )
    media = (
        {
            m.id: m
            for m in await session.scalars(
                select(Media).where(Media.id.in_({i for le in lessons for i in le.media_ids}))
            )
        }
        if lessons
        else {}
    )
    out = []
    for le in lessons:
        rules = domain.rules_of(st, le)
        out.append(
            s.CrewLesson(
                id=le.id,
                title=le.title,
                summary=le.summary,
                skill_keys=le.skill_keys,
                topic_ids=le.topic_ids,
                minutes=le.minutes,
                paragraphs=[s.Paragraph(**p) for p in le.paragraphs],
                media=[_crew_media(media[m]) for m in le.media_ids if m in media and _media_live(media[m])],
                questions=[
                    s.CrewQuestion(
                        id=q.id,
                        version=q.version,
                        text=q.text,
                        options=q.options,
                        correct=q.correct,
                        explanation=q.explanation,
                        paragraph=q.ref.get("paragraph") if isinstance(q.ref.get("paragraph"), int) else None,
                    )
                    for q in (questions[i] for i in qids.get(le.id, []) if i in questions)
                ],
                pass_pct=rules.pass_pct,
                quiz_size=rules.quiz_size,
                max_attempts=rules.max_attempts,
                quiz_open=len(qids.get(le.id, [])) >= domain.LESSON_QUESTIONS_MIN,
                version=le.version,
                offline=le.offline,
            )
        )
    return out


def _crew_assignment(a: Assignment, ctitle: str | None) -> s.CrewAssignment:
    return s.CrewAssignment(
        id=a.id,
        lesson_id=a.lesson_id,
        reason=a.reason,
        campaign_title=ctitle,
        skill_key=a.skill_key,
        cert_expires=a.cert_expires,
        due=a.due,
        attempts=a.attempts,
        best_pct=a.best_pct,
        state=a.state,
    )


@crew_router.get("/mine", response_model=s.CrewMine)
async def crew_mine(principal: FieldStaff, session: Session, _device: FieldDevice) -> s.CrewMine:
    crew.gouvernorat_of(principal)
    agent = await service.agent_of(session, principal)
    if agent is None:
        return s.CrewMine(agent=False, assignments=[], suggested=[], lessons=[], certificates=[], done_this_year=0)
    st = await service.setting(session)
    rows = (
        await session.execute(
            select(Assignment, Campaign.title)
            .outerjoin(Campaign, Campaign.id == Assignment.campaign_id)
            .where(Assignment.agent_id == agent.id, Assignment.state == "open")
            .order_by(Assignment.due.nulls_last())
        )
    ).all()
    lessons = (
        {le.id: le for le in await session.scalars(select(Lesson).where(Lesson.id.in_([a.lesson_id for a, _ in rows])))}
        if rows
        else {}
    )
    live = {k: v for k, v in lessons.items() if service.lesson_live(v)}
    required = [_crew_assignment(a, c) for a, c in rows if a.lesson_id in live and a.reason != "suggested"]
    suggested = [_crew_assignment(a, c) for a, c in rows if a.lesson_id in live and a.reason == "suggested"]
    year = datetime(service.today().year, 1, 1, tzinfo=UTC)
    done = await session.scalar(
        select(func.count()).where(
            Assignment.agent_id == agent.id, Assignment.state == "done", Assignment.done_at >= year
        )
    )
    skills = list(
        await session.execute(
            select(AgentSkill, Category.name)
            .join(Category, Category.key == AgentSkill.skill_key)
            .where(AgentSkill.agent_id == agent.id)
        )
    )
    return s.CrewMine(
        agent=True,
        assignments=required,
        suggested=suggested,
        lessons=await _crew_lessons(session, list(live.values()), st),
        certificates=[
            s.CrewCert(skill_key=sk.skill_key, skill_name=name, level=sk.level, cert_expires=sk.cert_expires)
            for sk, name in skills
        ],
        done_this_year=done or 0,
    )


@crew_router.get("/library", response_model=s.CrewLibrary)
async def crew_library(
    principal: FieldStaff,
    session: Session,
    _device: FieldDevice,
    response: Response,
    if_none_match: Annotated[str | None, Header()] = None,
) -> s.CrewLibrary | Response:
    """The axes of the library with the published lessons and media of the agent's specialities (and those for every
    agent), kept offline by the phone to browse and practise; a practice attempt leaves nothing in the file. A change
    bumps the revision and wakes the phones with a silent push; an unchanged library answers 304."""
    g = crew.gouvernorat_of(principal)
    agent = await service.agent_of(session, principal)
    st = await service.setting(session)
    keys = sorted((await service.skills_of(session, [agent.id])).get(agent.id, {})) if agent else []
    # The agent's specialities are part of the tag: a new certificate changes what the library holds.
    etag = f'"training-{st.library_rev}-{g}-{"+".join(keys)}"'
    if if_none_match == etag:
        return Response(status_code=status.HTTP_304_NOT_MODIFIED, headers={"ETag": etag})

    def for_me(col: Any) -> Any:
        return or_(func.cardinality(col) == 0, col.overlap(keys or [""]))

    topics = list(
        await session.scalars(
            select(Topic)
            .where(or_(Topic.gouvernorat_code.is_(None), Topic.gouvernorat_code == g))
            .order_by(Topic.sort, Topic.name_ar)
        )
    )
    live = domain.live_topics({t.id: t.parent_id for t in topics}, {t.id for t in topics if t.visibility == "shown"})
    lessons = [
        le
        for le in await session.scalars(
            select(Lesson)
            .where(
                Lesson.state == "published",
                Lesson.visibility == "shown",
                or_(Lesson.gouvernorat_code.is_(None), Lesson.gouvernorat_code == g),
                for_me(Lesson.skill_keys),
            )
            .order_by(Lesson.title)
            .limit(300)
        )
        if domain.in_live_topic(le.topic_ids, live)
    ]
    media = [
        m
        for m in await session.scalars(
            select(Media)
            .where(
                Media.state == "ready",
                Media.visibility == "shown",
                Media.published.is_(True),
                or_(Media.gouvernorat_code.is_(None), Media.gouvernorat_code == g),
                for_me(Media.skill_keys),
            )
            .order_by(Media.title)
            .limit(400)
        )
        if domain.in_live_topic(m.topic_ids, live)
    ]
    response.headers["ETag"] = etag
    synced = await session.get(DeviceSync, _device.id, with_for_update=True)
    if synced is None:
        synced = DeviceSync(device_id=_device.id, gouvernorat_code=_device.gouvernorat_code, rev=st.library_rev)
        session.add(synced)
    synced.rev, synced.lessons, synced.media, synced.synced_at = st.library_rev, len(lessons), len(media), service.now()
    await session.commit()
    return s.CrewLibrary(
        revision=st.library_rev,
        topics=[
            s.CrewTopic(
                id=t.id, parent_id=t.parent_id, name_ar=t.name_ar, name_fr=t.name_fr, name_en=t.name_en, sort=t.sort
            )
            for t in topics
            if t.id in live
        ],
        lessons=await _crew_lessons(session, lessons, st),
        media=[_crew_media(m) for m in media],
    )


@crew_router.get("/media/{media_id}", response_model=s.CrewMediaUrl)
async def crew_media_url(
    media_id: uuid.UUID, principal: FieldStaff, session: Session, _device: FieldDevice
) -> s.CrewMediaUrl:
    g = crew.gouvernorat_of(principal)
    m = await session.get(Media, media_id)
    if m is None or not _media_live(m) or m.gouvernorat_code not in (None, g) or m.mobile_key is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    store = get_store()
    ctype = "video/mp4" if m.kind == "video" else "application/pdf"
    return s.CrewMediaUrl(
        url=store.presign_get(m.mobile_key, expires_s=3600, content_type=ctype), bytes=m.mobile_bytes or m.bytes
    )


@crew_router.post("/attempts", response_model=s.CrewAttemptOut)
async def crew_attempt(
    body: s.CrewAttemptWrite, principal: FieldStaff, session: Session, _device: FieldDevice
) -> s.CrewAttemptOut:
    g = crew.gouvernorat_of(principal)
    agent = await service.agent_of(session, principal)
    if agent is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_an_agent")
    lesson = await session.get(Lesson, body.lesson_id)
    if lesson is None or lesson.gouvernorat_code not in (None, g) or lesson.state != "published":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lesson_not_found")
    # A lesson hidden or withdrawn after the phone downloaded it still records the attempt already taken offline.
    usable = set((await service.question_ids(session, [lesson.id])).get(lesson.id, []))
    linked = set(await session.scalars(select(LessonQuestion.question_id).where(LessonQuestion.lesson_id == lesson.id)))
    choices = {a.question_id: a.choice for a in body.answers if a.question_id in (usable | linked)}
    if not choices:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "no_known_question")
    rec = await service.record_attempt(session, agent, lesson, body.local_id, body.taken_at, choices, body.practice)
    st = await service.setting(session)
    assignment = await session.get(Assignment, rec.attempt.assignment_id) if rec.attempt.assignment_id else None
    await session.commit()
    return s.CrewAttemptOut(
        id=rec.attempt.id,
        score_pct=rec.attempt.score_pct,
        passed=rec.attempt.passed,
        review=list(rec.review),
        attempts=assignment.attempts if assignment else None,
        max_attempts=domain.rules_of(st, lesson).max_attempts,
        created=rec.created,
    )
