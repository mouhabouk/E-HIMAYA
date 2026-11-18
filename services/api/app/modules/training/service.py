"""The continuous training's work on the database (OS16, additions/40-staff-training).

The worker loop (``training-watch``) assigns the lessons of a speciality before an agent's certificate ends, reminds
the agent, tells the head of the centre when the due date passed or the attempts ran out, and proposes campaign
topics from the difficulties that recur in intervention reports. It stops with its axis (features/ideas.py).
"""

import asyncio
import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog
from sqlalchemy import func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import events
from app.core.security import Principal
from app.modules.inventory.models import Agent, AgentSkill
from app.modules.notify import outbox
from app.modules.ops.models import FieldAgent, FieldReport, Incident, StaffDevice
from app.modules.training import domain
from app.modules.training.models import (
    Assignment,
    Attempt,
    Campaign,
    Kind,
    Lesson,
    LessonQuestion,
    Question,
    Setting,
    Suggestion,
    UnitHead,
)

log = structlog.get_logger(__name__)
EVENT = "training.updated"

TITLES = {
    "assigned": ("درس جديد في «تكويني»", "Nouvelle leçon dans « Ma formation »", "New lesson in «My training»"),
    "reminder": ("تذكير: درس في «تكويني»", "Rappel : une leçon vous attend", "Reminder: a lesson is waiting"),
    "campaign": ("حملة تكوين جديدة", "Nouvelle campagne de formation", "New training campaign"),
    "head_alert": ("تنبيه التكوين في مركزك", "Alerte formation de votre centre", "Training alert in your centre"),
    # A silent push (the app refreshes its offline copy and shows nothing).
    "library": ("تحيين مكتبة التكوين", "Bibliothèque de formation mise à jour", "Training library updated"),
}
BODY = outbox.localized(
    "افتح «تكويني» في التطبيق.", "Ouvrez « Ma formation » dans l'application.", "Open «My training» in the app."
)


def now() -> datetime:
    return datetime.now(UTC)


def today() -> date:
    return now().date()


async def setting(session: AsyncSession) -> Setting:
    row = await session.get(Setting, 1)
    assert row is not None  # seeded by migration 0132
    return row


async def kinds_by_assign(session: AsyncSession) -> dict[str, set[str]]:
    """The active kinds of training, by what they do (``cert``, ``campaign``, ``induction``, ``none``)."""
    out: dict[str, set[str]] = defaultdict(set)
    for k in await session.scalars(select(Kind).where(Kind.active.is_(True))):
        out[k.assign].add(k.key)
    return out


def content_scope(principal: Principal, column: Any) -> Any:
    """The library a principal reads: the national content and their gouvernorat's (everything for a national one)."""
    return True if principal.is_national else or_(column.is_(None), column == principal.gouvernorat_code)


def owned_scope(principal: Principal, column: Any) -> Any:
    return True if principal.is_national else column == principal.gouvernorat_code


# ---------------------------------------------------------------- agents and their specialities


async def agent_of(session: AsyncSession, principal: Principal) -> Agent | None:
    from app.modules.schedule import exchange

    return await exchange.agent_of(session, principal)


async def skills_of(session: AsyncSession, agent_ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, dict[str, AgentSkill]]:
    out: dict[uuid.UUID, dict[str, AgentSkill]] = defaultdict(dict)
    if agent_ids:
        for sk in await session.scalars(select(AgentSkill).where(AgentSkill.agent_id.in_(agent_ids))):
            out[sk.agent_id][sk.skill_key] = sk
    return out


async def passed_on(session: AsyncSession, agent_ids: Sequence[uuid.UUID]) -> dict[tuple[uuid.UUID, uuid.UUID], date]:
    """The last day each agent passed each lesson (practice attempts do not count)."""
    out: dict[tuple[uuid.UUID, uuid.UUID], date] = {}
    if not agent_ids:
        return out
    rows = await session.execute(
        select(Attempt.agent_id, Attempt.lesson_id, func.max(Attempt.taken_at))
        .where(Attempt.agent_id.in_(agent_ids), Attempt.passed.is_(True), Attempt.practice.is_(False))
        .group_by(Attempt.agent_id, Attempt.lesson_id)
    )
    for agent_id, lesson_id, at in rows:
        out[(agent_id, lesson_id)] = at.date()
    return out


def lesson_live(lesson: Lesson) -> bool:
    return lesson.state == "published" and lesson.visibility == "shown"


async def live_lessons(session: AsyncSession) -> list[Lesson]:
    return list(await session.scalars(select(Lesson).where(Lesson.state == "published", Lesson.visibility == "shown")))


async def question_ids(session: AsyncSession, lesson_ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, list[uuid.UUID]]:
    """The usable questions of each lesson: approved, active, shown and not under update (Yamen: a question being
    updated or withdrawn leaves the apps at once, and comes back when its update is published)."""
    out: dict[uuid.UUID, list[uuid.UUID]] = defaultdict(list)
    ids = list(lesson_ids)
    if not ids:
        return out
    rows = await session.execute(
        select(LessonQuestion.lesson_id, LessonQuestion.question_id)
        .join(Question, Question.id == LessonQuestion.question_id)
        .where(
            LessonQuestion.lesson_id.in_(ids),
            Question.review == "approved",
            Question.active.is_(True),
            Question.visibility == "shown",
            Question.pending.is_(None),
        )
        .order_by(LessonQuestion.position)
    )
    for lesson_id, qid in rows:
        out[lesson_id].append(qid)
    return out


# ---------------------------------------------------------------- pushes and events


async def push_agents(session: AsyncSession, agent_ids: Iterable[uuid.UUID], kind: str) -> int:
    """A content-free push to the phones of these agents' staff-app accounts."""
    ids = list(set(agent_ids))
    if not ids:
        return 0
    matricules = list(await session.scalars(select(Agent.matricule).where(Agent.id.in_(ids))))
    if not matricules:
        return 0
    devices = await session.scalars(
        select(StaffDevice)
        .join(FieldAgent, FieldAgent.id == StaffDevice.agent_id)
        .where(
            FieldAgent.matricule.in_(matricules),
            StaffDevice.revoked_at.is_(None),
            StaffDevice.push_token.is_not(None),
        )
    )
    ar, fr, en = TITLES[kind]
    n = 0
    for d in devices:
        assert d.push_token is not None
        outbox.staff_push(
            session, d.push_token, d.platform, "training", {"what": kind}, title=outbox.localized(ar, fr, en), body=BODY
        )
        n += 1
    return n


async def tell(session: AsyncSession, gouvernorats: Iterable[int | None], what: str) -> None:
    """The rooms and the training team of these gouvernorats refresh their tab (no names in the event)."""
    codes = sorted({g for g in gouvernorats if g is not None})
    await events.emit(
        session, EVENT, {"what": what, "gouvernorat_code": codes[0] if codes else None, "gouvernorat_codes": codes}
    )


async def library_changed(session: AsyncSession, gouvernorats: Iterable[int | None], *, push: bool = True) -> int:
    """Something the agents may read changed: bump the library's revision, refresh the open dashboards and, when
    ``push``, wake the phones of the gouvernorats concerned (every phone for national content) so that «تكويني»
    downloads the new copy for offline use. Returns the new revision."""
    codes = set(gouvernorats)
    rev = await session.scalar(
        update(Setting)
        .where(Setting.id == 1)
        .values(library_rev=Setting.library_rev + 1)
        .returning(Setting.library_rev)
    )
    await tell(session, codes, "library")
    if push:
        q = select(StaffDevice).where(StaffDevice.revoked_at.is_(None), StaffDevice.push_token.is_not(None))
        if None not in codes:
            q = q.where(StaffDevice.gouvernorat_code.in_([c for c in codes if c is not None]))
        ar, fr, en = TITLES["library"]
        for d in await session.scalars(q):
            assert d.push_token is not None
            outbox.staff_push(
                session,
                d.push_token,
                d.platform,
                "training",
                {"what": "library", "rev": str(rev)},
                title=outbox.localized(ar, fr, en),
                body=BODY,
            )
    return int(rev or 0)


async def head_of(session: AsyncSession, unit_ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, uuid.UUID]:
    ids = [u for u in unit_ids if u is not None]
    if not ids:
        return {}
    return {h.unit_id: h.agent_id for h in await session.scalars(select(UnitHead).where(UnitHead.unit_id.in_(ids)))}


# ---------------------------------------------------------------- assignments


async def assign(
    session: AsyncSession,
    agent: Agent,
    lesson: Lesson,
    reason: str,
    due: date | None,
    *,
    campaign_id: uuid.UUID | None = None,
    skill_key: str | None = None,
    cert_expires: date | None = None,
) -> Assignment | None:
    """A new open assignment, unless the agent already has this lesson open."""
    open_one = await session.scalar(
        select(Assignment.id).where(
            Assignment.agent_id == agent.id, Assignment.lesson_id == lesson.id, Assignment.state == "open"
        )
    )
    if open_one is not None:
        return None
    a = Assignment(
        gouvernorat_code=agent.gouvernorat_code,
        agent_id=agent.id,
        unit_id=agent.unit_id,
        lesson_id=lesson.id,
        reason=reason,
        due=due,
        campaign_id=campaign_id,
        skill_key=skill_key,
        cert_expires=cert_expires,
    )
    session.add(a)
    await session.flush()
    return a


def _fits_scope(lesson: Lesson, agent: Agent) -> bool:
    return lesson.gouvernorat_code is None or lesson.gouvernorat_code == agent.gouvernorat_code


async def assign_for_certificates(session: AsyncSession, day: date) -> dict[str, int]:
    """Assign, remind and alert for the certificates that end soon (the ``cert`` kinds of training)."""
    s = await setting(session)
    kinds = (await kinds_by_assign(session)).get("cert", set())
    done = {"assigned": 0, "reminded": 0, "alerted": 0}
    if not kinds:
        return done
    lessons = [le for le in await live_lessons(session) if set(le.kind_keys) & kinds and le.skill_keys]
    horizon = day + timedelta(days=s.assign_days)
    skills = list(
        await session.scalars(
            select(AgentSkill).where(
                AgentSkill.cert_expires.is_not(None), AgentSkill.cert_expires >= day, AgentSkill.cert_expires <= horizon
            )
        )
    )
    if lessons and skills:
        agent_ids = list({sk.agent_id for sk in skills})
        agents = {a.id: a for a in await session.scalars(select(Agent).where(Agent.id.in_(agent_ids)))}
        passed = await passed_on(session, agent_ids)
        fresh: dict[uuid.UUID, int] = defaultdict(int)
        for sk in skills:
            agent = agents.get(sk.agent_id)
            if agent is None or sk.cert_expires is None:
                continue
            step = domain.cert_step(day, sk.cert_expires, s.assign_days, s.remind_days, s.alert_days)
            for lesson in lessons:
                if (
                    sk.skill_key not in lesson.skill_keys
                    or sk.level < lesson.min_level
                    or not _fits_scope(lesson, agent)
                ):
                    continue
                rules = domain.rules_of(s, lesson)
                if domain.done_recently(passed.get((agent.id, lesson.id)), day, rules.validity_months):
                    continue
                a = await assign(
                    session, agent, lesson, "cert", step.due, skill_key=sk.skill_key, cert_expires=sk.cert_expires
                )
                if a is not None:
                    fresh[agent.id] += 1
                    done["assigned"] += 1
        for agent_id in fresh:
            await push_agents(session, [agent_id], "assigned")
    done.update(await remind_and_alert(session, day, s))
    return done


async def remind_and_alert(session: AsyncSession, day: date, s: Setting) -> dict[str, int]:
    """Remind the agent ``remind_days`` before the end of a certificate (or a week before a due date), and tell the head
    of the centre once a due date passed or the attempts ran out; each once."""
    done = {"reminded": 0, "alerted": 0}
    rows = list(
        await session.scalars(select(Assignment).where(Assignment.state == "open", Assignment.due.is_not(None)))
    )
    heads = await head_of(session, [a.unit_id for a in rows])
    to_remind: set[uuid.UUID] = set()
    to_head: dict[uuid.UUID, int] = defaultdict(int)
    stamp = now()
    for a in rows:
        assert a.due is not None
        if a.cert_expires is not None:
            remind = (a.cert_expires - day).days <= s.remind_days
        else:
            remind = (a.due - day).days <= 7
        if remind and a.reminded_at is None and day <= a.due:
            a.reminded_at = stamp
            to_remind.add(a.agent_id)
            done["reminded"] += 1
        if day > a.due and a.alerted_at is None:
            a.alerted_at = stamp
            done["alerted"] += 1
            if a.unit_id in heads:
                to_head[heads[a.unit_id]] += 1
    for agent_id in to_remind:
        await push_agents(session, [agent_id], "reminder")
    for head in to_head:
        await push_agents(session, [head], "head_alert")
    if done["alerted"]:
        await tell(session, {a.gouvernorat_code for a in rows if a.alerted_at == stamp}, "alerts")
    return done


async def campaign_targets(session: AsyncSession, c: Campaign) -> list[Agent]:
    """The agents a campaign reaches: named ones, or those of its centres, gouvernorats and specialities."""
    if c.agent_ids:
        q = select(Agent).where(Agent.id.in_(c.agent_ids))
    else:
        q = select(Agent)
        if c.unit_ids:
            q = q.where(Agent.unit_id.in_(c.unit_ids))
        if c.target_gouvernorats:
            q = q.where(Agent.gouvernorat_code.in_(c.target_gouvernorats))
        elif c.gouvernorat_code is not None:
            q = q.where(Agent.gouvernorat_code == c.gouvernorat_code)
        if c.skill_keys:
            q = q.where(Agent.id.in_(select(AgentSkill.agent_id).where(AgentSkill.skill_key.in_(c.skill_keys))))
    if c.gouvernorat_code is not None:
        q = q.where(Agent.gouvernorat_code == c.gouvernorat_code)
    return list(await session.scalars(q))


async def launch(session: AsyncSession, c: Campaign) -> int:
    """Assign the campaign's lessons to its agents and tell their phones; returns the number of assignments."""
    lessons = [le for le in await session.scalars(select(Lesson).where(Lesson.id.in_(c.lesson_ids))) if lesson_live(le)]
    agents = await campaign_targets(session, c)
    n = 0
    reached: set[uuid.UUID] = set()
    for agent in agents:
        for lesson in lessons:
            if not _fits_scope(lesson, agent):
                continue
            a = await assign(session, agent, lesson, "campaign", c.due, campaign_id=c.id)
            if a is not None:
                n += 1
                reached.add(agent.id)
    c.assigned += n
    await push_agents(session, reached, "campaign")
    await tell(session, {a.gouvernorat_code for a in agents} | {c.gouvernorat_code}, "campaign")
    return n


# ---------------------------------------------------------------- attempts


@dataclass(frozen=True)
class Recorded:
    attempt: Attempt
    created: bool
    review: tuple[int, ...]


async def record_attempt(
    session: AsyncSession,
    agent: Agent,
    lesson: Lesson,
    local_id: str,
    taken_at: datetime,
    choices: dict[uuid.UUID, int | None],
    practice: bool,
) -> Recorded:
    """Score an attempt against the questions as they are (their version kept in the snapshot), once per local id."""
    existing = await session.scalar(select(Attempt).where(Attempt.agent_id == agent.id, Attempt.local_id == local_id))
    if existing is not None:
        review = tuple(
            sorted(
                {
                    a["paragraph"]
                    for a in existing.answers
                    if a.get("choice") != a.get("correct") and isinstance(a.get("paragraph"), int)
                }
            )
        )
        return Recorded(existing, False, review)
    s = await setting(session)
    rules = domain.rules_of(s, lesson)
    questions = {q.id: q for q in await session.scalars(select(Question).where(Question.id.in_(list(choices))))}
    answers: list[dict[str, Any]] = []
    for qid, choice in choices.items():
        q = questions.get(qid)
        if q is None:
            continue
        paragraph = q.ref.get("paragraph") if q.ref.get("lesson_id") in (None, str(lesson.id)) else None
        answers.append(
            {
                "question_id": str(q.id),
                "version": q.version,
                "text": q.text,
                "options": q.options,
                "correct": q.correct,
                "choice": choice,
                "paragraph": paragraph if isinstance(paragraph, int) else None,
            }
        )
    result = domain.score(answers, rules.pass_pct)
    assignment = None
    if not practice:
        assignment = await session.scalar(
            select(Assignment)
            .where(Assignment.agent_id == agent.id, Assignment.lesson_id == lesson.id, Assignment.state == "open")
            .with_for_update()
        )
    attempt = Attempt(
        gouvernorat_code=agent.gouvernorat_code,
        agent_id=agent.id,
        lesson_id=lesson.id,
        assignment_id=assignment.id if assignment else None,
        local_id=local_id,
        practice=practice,
        taken_at=min(taken_at, now()),
        answers=answers,
        score_pct=result.pct,
        passed=result.passed,
    )
    session.add(attempt)
    if assignment is not None:
        assignment.attempts += 1
        assignment.best_pct = max(assignment.best_pct or 0, result.pct)
        if result.passed:
            assignment.state = "done"
            assignment.done_at = attempt.taken_at
        elif assignment.attempts >= rules.max_attempts and assignment.failed_alerted_at is None:
            assignment.failed_alerted_at = now()
            heads = await head_of(session, [assignment.unit_id])
            if assignment.unit_id in heads:
                await push_agents(session, [heads[assignment.unit_id]], "head_alert")
    await session.flush()
    if not practice:
        await suggest_for_agent(session, agent, lesson, answers)
        await tell(session, [agent.gouvernorat_code], "attempt")
    return Recorded(attempt, True, result.review)


async def suggest_for_agent(session: AsyncSession, agent: Agent, lesson: Lesson, answers: list[dict[str, Any]]) -> int:
    """A rule, not a model: a wrong answer whose question shares a tag with a question of another live lesson of the
    agent's specialities proposes that lesson (optional, in «My training»)."""
    wrong_tags: set[str] = set()
    wrong_ids = [uuid.UUID(a["question_id"]) for a in answers if a.get("choice") != a.get("correct")]
    if not wrong_ids:
        return 0
    for q in await session.scalars(select(Question).where(Question.id.in_(wrong_ids))):
        wrong_tags |= set(q.tags)
    if not wrong_tags:
        return 0
    rows = await session.execute(
        select(LessonQuestion.lesson_id)
        .join(Question, Question.id == LessonQuestion.question_id)
        .where(Question.tags.overlap(sorted(wrong_tags)), LessonQuestion.lesson_id != lesson.id)
        .distinct()
    )
    candidates = [r[0] for r in rows]
    if not candidates:
        return 0
    skills = (await skills_of(session, [agent.id])).get(agent.id, {})
    passed = await passed_on(session, [agent.id])
    n = 0
    for other in await session.scalars(select(Lesson).where(Lesson.id.in_(candidates))):
        if not lesson_live(other) or not _fits_scope(other, agent) or (agent.id, other.id) in passed:
            continue
        if (
            other.skill_keys
            and domain.lesson_fits(other.skill_keys, other.min_level, {k: v.level for k, v in skills.items()}) is None
        ):
            continue
        subject = f"{agent.id}:{other.id}"
        exists = await session.scalar(
            select(Suggestion.id).where(
                Suggestion.gouvernorat_code == agent.gouvernorat_code,
                Suggestion.kind == "agent_lesson",
                Suggestion.subject == subject,
            )
        )
        if exists is not None:
            continue
        session.add(
            Suggestion(
                gouvernorat_code=agent.gouvernorat_code,
                kind="agent_lesson",
                subject=subject,
                title=other.title,
                detail=lesson.title,
                evidence={"tags": sorted(wrong_tags), "from_lesson": str(lesson.id)},
                agent_id=agent.id,
                lesson_id=other.id,
            )
        )
        n += 1
    return n


# ---------------------------------------------------------------- campaign topics from intervention reports


async def suggest_campaigns(session: AsyncSession, day: date) -> int:
    """Topics named by at least ``campaign_repeat`` field reports of a gouvernorat in 60 days ([SIM] word list)."""
    s = await setting(session)
    since = datetime.combine(day - timedelta(days=60), datetime.min.time(), tzinfo=UTC)
    rows = await session.execute(
        select(Incident.gouvernorat_code, FieldReport.note, FieldReport.backup_note, FieldReport.answers)
        .join(Incident, Incident.id == FieldReport.incident_id)
        .where(FieldReport.created_at >= since)
    )
    texts: dict[int, list[str]] = defaultdict(list)
    for g, note, backup, answers in rows:
        if g is None:
            continue
        parts = [note or "", backup or ""]
        if isinstance(answers, dict):
            parts += [v for v in answers.values() if isinstance(v, str)]
        texts[g].append(" ".join(parts))
    topics = {key: (title, skill) for key, title, skill, _ in domain.TOPICS}
    n = 0
    for g, items in texts.items():
        for key, count in domain.recurring(items, s.campaign_repeat).items():
            exists = await session.scalar(
                select(Suggestion.id).where(
                    Suggestion.gouvernorat_code == g,
                    Suggestion.kind == "campaign",
                    Suggestion.subject == key,
                    Suggestion.created_at >= since,
                )
            )
            if exists is not None:
                continue
            title, skill = topics[key]
            session.add(
                Suggestion(
                    gouvernorat_code=g,
                    kind="campaign",
                    subject=key,
                    title=title,
                    detail=None,
                    evidence={"reports": count, "days": 60, "skill_key": skill or None, "topic_key": key},
                )
            )
            n += 1
    return n


# ---------------------------------------------------------------- the worker loop


async def tick(session: AsyncSession, day: date | None = None) -> dict[str, int]:
    day = day or today()
    done = await assign_for_certificates(session, day)
    done["suggested"] = await suggest_campaigns(session, day)
    return done


async def training_forever(sessionmaker: async_sessionmaker[AsyncSession], interval_s: float = 3600) -> None:
    """Worker loop of OS16 (``training-watch``): stops with its axis (features/ideas.py)."""
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                done = await tick(session)
            if any(done.values()):
                log.info("training.tick", **done)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("training.tick_failed")
        await asyncio.sleep(interval_s)
