"""Shift swaps, open shifts and attendance endpoints, OS4 (Yamen 2026-11-16; docs/phase-os4/design-os4.md).

``/api/v1/staff/schedule/exchange/*`` is the tab «swaps and open shifts» of the programmes (the room approves, posts
open shifts, names the crew of the duties, sets the rules of its gouvernorat, sees the attendance and «who was on the
vehicle»). ``/api/v1/crew/roster/*`` and ``/api/v1/crew/attendance/*`` are the staff app («my shifts», the swap asked
and accepted, the open shift signed up for, the check-in at the start of a duty).

The whole idea is an axis of the system administrator (``idea.shift_exchange``, features/ideas.py): hidden for some,
their screens close; stopped for everyone, every route below answers 403 and the worker loop stops. The named crew
stays readable in the programme itself.
"""

import uuid
from collections import defaultdict
from datetime import date, datetime, timedelta
from typing import Annotated, Any

import segno
from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import ApiError
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.inventory.models import Agent, AgentSkill, Category
from app.modules.ops import crew
from app.modules.ops.crew_router import FieldDevice, FieldStaff
from app.modules.ops.models import Assignment, FieldAgent, Incident, Resource, Shift, Unit
from app.modules.reports.staff_router import READ_ROLES
from app.modules.schedule import exchange as svc
from app.modules.schedule import exchange_schemas as s
from app.modules.schedule import roster
from app.modules.schedule.domain import EDITABLE, TUNIS
from app.modules.schedule.models import (
    Attendance,
    CrewLookup,
    DutySlot,
    Exchange,
    ExchangeSignup,
    Item,
    Period,
    Setting,
)
from app.modules.schedule.router import _gouvernorat, heads, writes

router = APIRouter(prefix="/api/v1/staff/schedule/exchange", tags=["staff", "schedule"])
crew_router = APIRouter(prefix="/api/v1/crew", tags=["crew"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]

PRIVACY_NOTE = (
    "يُقرأ موقعك مرة واحدة عند الضغط على «حاضر» فقط، للتحقق أنك في المركز، ثم تُحفظ المسافة وحدها. لا تتبع ولا حفظ "
    "للإحداثيات."
)


def _err(code: int, detail: str, **extra: Any) -> HTTPException:
    return ApiError(code, detail, **extra) if extra else HTTPException(code, detail)


def _not_found(what: str) -> HTTPException:
    return HTTPException(status.HTTP_404_NOT_FOUND, f"{what}_not_found")


# ---------------------------------------------------------------- building the answers


async def _skills(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    out: dict[uuid.UUID, list[str]] = defaultdict(list)
    if ids:
        for sk in await session.scalars(select(AgentSkill).where(AgentSkill.agent_id.in_(ids))):
            out[sk.agent_id].append(sk.skill_key)
    return out


def _brief(a: Agent | None, skills: dict[uuid.UUID, list[str]] | None = None) -> s.AgentBrief | None:
    if a is None:
        return None
    return s.AgentBrief(
        id=a.id, name=a.full_name, matricule=a.matricule, unit_id=a.unit_id, skills=(skills or {}).get(a.id, [])
    )


async def duties_out(
    session: AsyncSession, rows: list[tuple[Item, Period]], at: datetime, rules: dict[int, roster.Rules] | None = None
) -> list[s.DutyOut]:
    if not rows:
        return []
    item_ids = [i.id for i, _ in rows]
    slots: dict[uuid.UUID, list[DutySlot]] = defaultdict(list)
    for slot in await session.scalars(
        select(DutySlot).where(DutySlot.item_id.in_(item_ids)).order_by(DutySlot.position)
    ):
        slots[slot.item_id].append(slot)
    all_slots = [x for v in slots.values() for x in v]
    agents = await svc.names(session, [x.agent_id for x in all_slots] + [x.planned_agent_id for x in all_slots])
    skills = await _skills(session, set(agents))
    att = {a.slot_id: a for a in await session.scalars(select(Attendance).where(Attendance.item_id.in_(item_ids)))}
    live = {
        e.slot_id: e.id
        for e in await session.scalars(
            select(Exchange).where(Exchange.item_id.in_(item_ids), Exchange.status.in_(tuple(roster.LIVE)))
        )
    }
    res_ids = {x.resource_id for x in all_slots if x.resource_id}
    labels = (
        {r.id: r.label for r in await session.scalars(select(Resource).where(Resource.id.in_(res_ids)))}
        if res_ids
        else {}
    )
    skill_keys = {x.skill_key for x in all_slots if x.skill_key}
    skill_names = (
        {
            c.key: dict(c.name).get("ar")
            for c in await session.scalars(select(Category).where(Category.key.in_(skill_keys)))
        }
        if skill_keys
        else {}
    )
    unit_ids = {i.unit_id for i, _ in rows if i.unit_id}
    units = (
        {u.id: u.name_ar for u in await session.scalars(select(Unit).where(Unit.id.in_(unit_ids)))} if unit_ids else {}
    )
    out = []
    for item, period in rows:
        start, end = roster.window(item.on_date, item.starts_at, item.ends_at)
        r = (rules or {}).get(item.gouvernorat_code) or roster.Rules()
        slot_out = []
        for x in slots[item.id]:
            a = att.get(x.id)
            state = roster.checkin_state(start, a.checked_at if a else None, at, r) if x.agent_id else None
            if a is not None and a.state == "absent":
                state = "absent"
            slot_out.append(
                s.SlotOut(
                    id=x.id,
                    position=x.position,
                    post=x.post,
                    skill_key=x.skill_key,
                    skill_name=skill_names.get(x.skill_key) if x.skill_key else None,
                    resource_id=x.resource_id,
                    resource_label=labels.get(x.resource_id) if x.resource_id else None,
                    agent=_brief(agents.get(x.agent_id) if x.agent_id else None, skills),
                    planned_agent=_brief(agents.get(x.planned_agent_id) if x.planned_agent_id else None, skills),
                    changed_kind=x.changed_kind,
                    changed_by_name=x.changed_by_name,
                    changed_at=x.changed_at,
                    attendance=(
                        s.AttendanceOut(
                            state=state,
                            method=a.method if a else None,
                            checked_at=a.checked_at if a else None,
                            by_name=a.by_name if a else None,
                            late_alerted_at=a.late_alerted_at if a else None,
                        )
                        if state
                        else None
                    ),
                    live_request=live.get(x.id),
                )
            )
        out.append(
            s.DutyOut(
                item_id=item.id,
                period_id=period.id,
                period_status=period.status,
                title=item.title,
                on_date=item.on_date,
                starts_at=start,
                ends_at=end,
                unit_id=item.unit_id,
                unit_name=units.get(item.unit_id) if item.unit_id else None,
                slots=slot_out,
            )
        )
    return out


async def _check(session: AsyncSession, sd: svc.SlotDuty, agent_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[str]]:
    rules = await svc.rules_of(session, sd.slot.gouvernorat_code)
    cands = await svc.candidates(session, agent_ids, sd)
    return {a: roster.can_take(cands[a], sd.duty, sd.slot.skill_key, rules, open_shift=False) for a in agent_ids}


async def requests_out(session: AsyncSession, rows: list[Exchange], *, checks: bool = True) -> list[s.RequestOut]:
    if not rows:
        return []
    slot_ids = {e.slot_id for e in rows}
    slots = {x.id: x for x in await session.scalars(select(DutySlot).where(DutySlot.id.in_(slot_ids)))}
    signups: dict[uuid.UUID, list[ExchangeSignup]] = defaultdict(list)
    for su in await session.scalars(
        select(ExchangeSignup)
        .where(ExchangeSignup.exchange_id.in_([e.id for e in rows]), ExchangeSignup.withdrawn_at.is_(None))
        .order_by(ExchangeSignup.signed_at)
    ):
        signups[su.exchange_id].append(su)
    agent_ids = [e.from_agent_id for e in rows] + [e.to_agent_id for e in rows]
    agent_ids += [su.agent_id for v in signups.values() for su in v]
    agents = await svc.names(session, agent_ids)
    skills = await _skills(session, set(agents))
    res_ids = {x.resource_id for x in slots.values() if x.resource_id}
    labels = (
        {r.id: r.label for r in await session.scalars(select(Resource).where(Resource.id.in_(res_ids)))}
        if res_ids
        else {}
    )
    unit_ids = {e.unit_id for e in rows if e.unit_id}
    units = (
        {u.id: u.name_ar for u in await session.scalars(select(Unit).where(Unit.id.in_(unit_ids)))} if unit_ids else {}
    )
    out = []
    for e in rows:
        slot = slots.get(e.slot_id)
        reasons: list[str] = []
        sus: list[s.SignupOut] = []
        proposed = None
        if checks and e.status in roster.LIVE and slot is not None:
            sd = await svc.slot_duty(session, e.slot_id)
            if sd is not None:
                rules = await svc.rules_of(session, e.gouvernorat_code)
                if e.kind == "swap" and e.to_agent_id is not None:
                    reasons = (await _check(session, sd, [e.to_agent_id]))[e.to_agent_id]
                if e.kind == "open" and signups[e.id]:
                    ids = [su.agent_id for su in signups[e.id]]
                    cands = await svc.candidates(session, ids, sd)
                    proposed_id, ranked = roster.ranked(
                        [(su.agent_id, su.signed_at, cands[su.agent_id]) for su in signups[e.id]],
                        sd.duty,
                        slot.skill_key,
                        rules,
                    )
                    proposed = proposed_id
                    at = {su.agent_id: su.signed_at for su in signups[e.id]}
                    for agent_id, _, why in ranked:
                        assert isinstance(agent_id, uuid.UUID)
                        brief = _brief(agents.get(agent_id), skills)
                        if brief is not None:
                            sus.append(
                                s.SignupOut(
                                    agent=brief, signed_at=at[agent_id], reasons=why, proposed=agent_id == proposed_id
                                )
                            )
        out.append(
            s.RequestOut(
                id=e.id,
                kind=e.kind,
                status=e.status,
                gouvernorat_code=e.gouvernorat_code,
                slot_id=e.slot_id,
                item_id=e.item_id,
                post=slot.post if slot else "other",
                skill_key=slot.skill_key if slot else None,
                resource_label=labels.get(slot.resource_id) if slot and slot.resource_id else None,
                unit_name=units.get(e.unit_id) if e.unit_id else None,
                starts_at=e.starts_at,
                ends_at=e.ends_at,
                from_agent=_brief(agents.get(e.from_agent_id) if e.from_agent_id else None, skills),
                to_agent=_brief(agents.get(e.to_agent_id) if e.to_agent_id else None, skills),
                any_agent=e.any_agent,
                reason=e.reason,
                asked_by_name=e.asked_by_name,
                asked_at=e.asked_at,
                accepted_at=e.accepted_at,
                decided_by_name=e.decided_by_name,
                decided_at=e.decided_at,
                decision_reason=e.decision_reason,
                widened_at=e.widened_at,
                reasons=reasons,
                signups=sus,
                proposed=proposed if isinstance(proposed, uuid.UUID) else None,
            )
        )
    return out


async def _rules_out(session: AsyncSession, p: Principal, g: int) -> s.RulesOut:
    r = await svc.rules_of(session, g)
    row = await session.get(Setting, g)
    lent = await features.as_for(p, "schedule_exchange.rules")
    return s.RulesOut(
        gouvernorat_code=g,
        updated_by_name=row.rules_updated_by_name if row else None,
        updated_at=row.rules_updated_at if row else None,
        can_edit=bool(lent and heads(lent, g)),
        **r.as_dict(),
    )


async def _record(session: AsyncSession, p: Principal, action: str, g: int, target: str, **details: Any) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(p),
        action=f"schedule.exchange.{action}",
        target=target,
        details=details,
        gouvernorats=[g],
    )


async def _exchange(session: AsyncSession, exchange_id: uuid.UUID) -> Exchange:
    ex = await session.get(Exchange, exchange_id, with_for_update=True)
    if ex is None:
        raise _not_found("exchange")
    return ex


async def _approve(session: AsyncSession, ex: Exchange, to_agent: uuid.UUID, by_name: str | None) -> None:
    slot = await session.get(DutySlot, ex.slot_id, with_for_update=True)
    if slot is None:
        raise _not_found("slot")
    at = svc.now()
    svc.apply(slot, to_agent, ex.kind, by_name, at)
    await svc.reset_attendance(session, slot)
    ex.to_agent_id = to_agent
    ex.status = "approved" if ex.kind == "swap" else "filled"
    ex.decided_by_name = by_name
    ex.decided_at = at
    ex.updated_at = at
    await svc.push_agents(session, [ex.from_agent_id, to_agent], "approved", ex.id)
    await svc.tell_room(session, ex, "approved")


# ---------------------------------------------------------------- the room: overview, approval, open shifts


@router.get("", response_model=s.Overview)
async def overview(
    principal: Reader,
    session: Session,
    gouvernorat_code: Annotated[int | None, Query(ge=11, le=83)] = None,
    on: date | None = None,
    days: Annotated[int, Query(ge=1, le=31)] = 7,
) -> s.Overview:
    g = _gouvernorat(principal, gouvernorat_code)
    at = svc.now()
    first = on or at.astimezone(TUNIS).date()
    last = first + timedelta(days=days - 1)
    rows: list[tuple[Item, Period]] = [
        (i, p)
        for i, p in (
            await session.execute(
                select(Item, Period)
                .join(Period, Period.id == Item.period_id)
                .where(
                    Item.gouvernorat_code == g,
                    Item.activity == "duty",
                    Item.on_date.between(first, last),
                    Period.status.in_(("approved", *EDITABLE)),
                )
                .order_by(Item.on_date, Item.starts_at, Item.title)
            )
        ).all()
    ]
    rules = {g: await svc.rules_of(session, g)}
    exchanges = list(
        await session.scalars(
            select(Exchange)
            .where(
                Exchange.gouvernorat_code == g,
                (Exchange.status.in_(tuple(roster.LIVE))) | (Exchange.updated_at >= at - timedelta(days=7)),
            )
            .order_by(Exchange.starts_at)
            .limit(300)
        )
    )
    requests = await requests_out(session, exchanges)
    counts = {
        "to_approve": sum(
            1
            for r in requests
            if (r.kind == "swap" and r.status == "accepted") or (r.kind == "open" and r.status == "open" and r.proposed)
        ),
        "open": sum(1 for r in requests if r.kind == "open" and r.status == "open"),
        "waiting": sum(1 for r in requests if r.kind == "swap" and r.status == "asked"),
        "approved_month": int(
            await session.scalar(
                select(func.count(Exchange.id)).where(
                    Exchange.gouvernorat_code == g,
                    Exchange.status.in_(("approved", "filled")),
                    Exchange.decided_at >= at - timedelta(days=30),
                )
            )
            or 0
        ),
    }
    pa, pp, pc, pm = [
        await features.as_for(principal, k)
        for k in (
            "schedule_exchange.approve",
            "schedule_exchange.post",
            "schedule_exchange.crew",
            "schedule_exchange.attendance",
        )
    ]
    return s.Overview(
        gouvernorat_code=g,
        rules=await _rules_out(session, principal, g),
        requests=requests,
        duties=await duties_out(session, rows, at, rules),
        counts=counts,
        can_approve=bool(pa and heads(pa, g)),
        can_post=bool(pp and heads(pp, g)),
        can_crew=bool(pc and writes(pc, g)),
        can_mark=bool(pm and writes(pm, g)),
    )


@router.post("/requests/{exchange_id}/approve", response_model=s.RequestOut)
async def approve(principal: Reader, session: Session, exchange_id: uuid.UUID, body: s.ApproveIn) -> s.RequestOut:
    ex = await _exchange(session, exchange_id)
    if not heads(principal, ex.gouvernorat_code):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    sd = await svc.slot_duty(session, ex.slot_id)
    if sd is None:
        raise _not_found("slot")
    if ex.kind == "swap":
        if ex.status != "accepted" or ex.to_agent_id is None:
            raise _err(status.HTTP_409_CONFLICT, "not_accepted")
        to_agent = ex.to_agent_id
    else:
        if ex.status != "open":
            raise _err(status.HTTP_409_CONFLICT, "not_open")
        signed = set(
            await session.scalars(
                select(ExchangeSignup.agent_id).where(
                    ExchangeSignup.exchange_id == ex.id, ExchangeSignup.withdrawn_at.is_(None)
                )
            )
        )
        proposed = (await requests_out(session, [ex]))[0].proposed
        to = body.agent_id or proposed
        if to is None or to not in signed:
            raise _err(status.HTTP_409_CONFLICT, "no_eligible_signup")
        if body.agent_id and body.agent_id != proposed and not body.reason:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
        to_agent = to
    reasons = (await _check(session, sd, [to_agent]))[to_agent]
    if reasons:
        raise _err(status.HTTP_409_CONFLICT, "not_eligible", reasons=reasons)
    if body.reason:
        ex.decision_reason = body.reason
    await _approve(session, ex, to_agent, audit.name_of(principal))
    await _record(session, principal, "approve", ex.gouvernorat_code, str(ex.id), kind=ex.kind)
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@router.post("/requests/{exchange_id}/refuse", response_model=s.RequestOut)
async def refuse(principal: Reader, session: Session, exchange_id: uuid.UUID, body: s.RefuseIn) -> s.RequestOut:
    ex = await _exchange(session, exchange_id)
    if not heads(principal, ex.gouvernorat_code):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    if ex.kind != "swap" or ex.status not in ("asked", "accepted"):
        raise _err(status.HTTP_409_CONFLICT, "not_refusable")
    at = svc.now()
    ex.status = "refused"
    ex.decided_by_name = audit.name_of(principal)
    ex.decided_at = at
    ex.decision_reason = body.reason
    ex.updated_at = at
    await svc.push_agents(session, [ex.from_agent_id, ex.to_agent_id], "refused", ex.id)
    await svc.tell_room(session, ex, "refused")
    await _record(session, principal, "refuse", ex.gouvernorat_code, str(ex.id))
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@router.post("/open", response_model=s.RequestOut, status_code=status.HTTP_201_CREATED)
async def post_open(principal: Reader, session: Session, body: s.OpenIn) -> s.RequestOut:
    sd = await svc.slot_duty(session, body.slot_id)
    if sd is None:
        raise _not_found("slot")
    g = sd.slot.gouvernorat_code
    if not heads(principal, g):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    if sd.period.status != "approved" or sd.item.activity != "duty":
        raise _err(status.HTTP_409_CONFLICT, "duty_not_approved")
    at = svc.now()
    if sd.start <= at:
        raise _err(status.HTTP_409_CONFLICT, "duty_started")
    if await session.scalar(
        select(Exchange.id).where(Exchange.slot_id == sd.slot.id, Exchange.status.in_(tuple(roster.LIVE)))
    ):
        raise _err(status.HTTP_409_CONFLICT, "request_live")
    rules = await svc.rules_of(session, g)
    ex = Exchange(
        gouvernorat_code=g,
        kind="open",
        slot_id=sd.slot.id,
        item_id=sd.item.id,
        unit_id=sd.item.unit_id,
        starts_at=sd.start,
        ends_at=sd.end,
        from_agent_id=sd.slot.agent_id,
        status="open",
        reason=body.reason,
        rules=rules.as_dict(),
        asked_by=principal.subject,
        asked_by_name=audit.name_of(principal),
        asked_at=at,
        updated_at=at,
    )
    session.add(ex)
    await session.flush()
    # The eligible agents of the station are told (never those on leave or on a duty next to it).
    pool = await svc.colleagues(session, sd)
    checks = await _check(session, sd, [a.id for a in pool if a.id != sd.slot.agent_id])
    await svc.push_agents(session, [a for a, why in checks.items() if not why], "open_posted", ex.id)
    await svc.tell_room(session, ex, "posted")
    await _record(session, principal, "open", g, str(ex.id))
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@router.post("/requests/{exchange_id}/withdraw", response_model=s.RequestOut)
async def withdraw_open(principal: Reader, session: Session, exchange_id: uuid.UUID) -> s.RequestOut:
    ex = await _exchange(session, exchange_id)
    if not heads(principal, ex.gouvernorat_code):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    if ex.kind != "open" or ex.status != "open":
        raise _err(status.HTTP_409_CONFLICT, "not_open")
    ex.status = "withdrawn"
    ex.decided_by_name = audit.name_of(principal)
    ex.decided_at = ex.updated_at = svc.now()
    await svc.tell_room(session, ex, "withdrawn")
    await _record(session, principal, "withdraw", ex.gouvernorat_code, str(ex.id))
    await session.commit()
    return (await requests_out(session, [ex]))[0]


# ---------------------------------------------------------------- the named crew


async def _item(session: AsyncSession, item_id: uuid.UUID) -> tuple[Item, Period]:
    row = (
        await session.execute(select(Item, Period).join(Period, Period.id == Item.period_id).where(Item.id == item_id))
    ).first()
    if row is None:
        raise _not_found("item")
    return row[0], row[1]


@router.get("/items/{item_id}/slots", response_model=s.DutyOut)
async def get_slots(principal: Reader, session: Session, item_id: uuid.UUID) -> s.DutyOut:
    item, period = await _item(session, item_id)
    return (await duties_out(session, [(item, period)], svc.now()))[0]


def _may_name_crew(p: Principal, period: Period) -> bool:
    g = period.gouvernorat_code
    if period.status in EDITABLE:
        return writes(p, g)
    return period.status == "approved" and heads(p, g)


@router.put("/items/{item_id}/slots", response_model=s.DutyOut)
async def put_slots(principal: Reader, session: Session, item_id: uuid.UUID, body: s.SlotsIn) -> s.DutyOut:
    item, period = await _item(session, item_id)
    if item.activity != "duty":
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "not_a_duty")
    if not _may_name_crew(principal, period):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    g = period.gouvernorat_code
    agent_ids = {x.agent_id for x in body.slots if x.agent_id}
    if agent_ids:
        found = {
            a.id
            for a in await session.scalars(select(Agent).where(Agent.id.in_(agent_ids), Agent.gouvernorat_code == g))
        }
        if found != agent_ids:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "agent_not_found")
    if len(agent_ids) != len([x for x in body.slots if x.agent_id]):
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "agent_twice")
    res_ids = {x.resource_id for x in body.slots if x.resource_id}
    if res_ids:
        found_r = set(
            await session.scalars(
                select(Resource.id)
                .join(Unit, Unit.id == Resource.unit_id)
                .where(Resource.id.in_(res_ids), Unit.gouvernorat_code == g)
            )
        )
        if found_r != res_ids:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "resource_not_found")
    keys = {x.skill_key for x in body.slots if x.skill_key}
    if keys:
        found_k = set(
            await session.scalars(select(Category.key).where(Category.key.in_(keys), Category.kind == "skill"))
        )
        if found_k != keys:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "skill_unknown")
    if await session.scalar(
        select(Exchange.id).where(Exchange.item_id == item.id, Exchange.status.in_(tuple(roster.LIVE)))
    ):
        raise _err(status.HTTP_409_CONFLICT, "request_live")
    existing = {x.position: x for x in await session.scalars(select(DutySlot).where(DutySlot.item_id == item.id))}
    at = svc.now()
    by = audit.name_of(principal)
    for pos, x in enumerate(body.slots):
        slot = existing.pop(pos, None)
        if slot is None:
            slot = DutySlot(item_id=item.id, gouvernorat_code=g, position=pos)
            session.add(slot)
        elif period.status == "approved" and slot.agent_id != x.agent_id:
            # A change of an approved roster by the head of the room is a change of record.
            svc.apply(slot, x.agent_id, "edit", by, at)
            await svc.reset_attendance(session, slot)
        slot.post = x.post
        slot.skill_key = x.skill_key
        slot.resource_id = x.resource_id
        slot.agent_id = x.agent_id
    for slot in existing.values():
        await session.delete(slot)
    if period.status == "approved":
        await _record(session, principal, "crew", g, str(item.id), slots=len(body.slots))
    await session.commit()
    return (await duties_out(session, [(item, period)], at))[0]


@router.post("/periods/{period_id}/rotate", response_model=s.RotateOut)
async def rotate(principal: Reader, session: Session, period_id: uuid.UUID, body: s.RotateIn) -> s.RotateOut:
    """Fill the crew of the duties without one from the duty of the same unit and hours ``cycle_days`` earlier (the
    rotation of the teams: 3 days for 24/48, 4 for 24/72)."""
    period = await session.get(Period, period_id)
    if period is None:
        raise _not_found("period")
    if not _may_name_crew(principal, period):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    duties = list(
        await session.scalars(
            select(Item).where(Item.period_id == period.id, Item.activity == "duty").order_by(Item.on_date)
        )
    )
    named = set(await session.scalars(select(DutySlot.item_id).where(DutySlot.item_id.in_([d.id for d in duties]))))
    filled = skipped = 0
    for d in duties:
        if d.id in named:
            continue
        source = await session.scalar(
            select(Item)
            .join(DutySlot, DutySlot.item_id == Item.id)
            .where(
                Item.gouvernorat_code == d.gouvernorat_code,
                Item.activity == "duty",
                Item.on_date == d.on_date - timedelta(days=body.cycle_days),
                Item.unit_id.is_(None) if d.unit_id is None else Item.unit_id == d.unit_id,
                Item.starts_at.is_(None) if d.starts_at is None else Item.starts_at == d.starts_at,
            )
            .limit(1)
        )
        if source is None:
            skipped += 1
            continue
        for x in await session.scalars(
            select(DutySlot).where(DutySlot.item_id == source.id).order_by(DutySlot.position)
        ):
            # The planned agent: the one the source duty planned, not whoever swapped into it.
            session.add(
                DutySlot(
                    item_id=d.id,
                    gouvernorat_code=d.gouvernorat_code,
                    position=x.position,
                    post=x.post,
                    skill_key=x.skill_key,
                    resource_id=x.resource_id,
                    agent_id=x.planned_agent_id if x.changed_kind else x.agent_id,
                )
            )
        named.add(d.id)
        filled += 1
    await session.commit()
    return s.RotateOut(filled=filled, skipped=skipped)


@router.get("/agents", response_model=list[s.AgentBrief])
async def list_agents(
    principal: Reader,
    session: Session,
    gouvernorat_code: Annotated[int | None, Query(ge=11, le=83)] = None,
    unit_id: uuid.UUID | None = None,
) -> list[s.AgentBrief]:
    """The staff of the register to name in a crew."""
    g = _gouvernorat(principal, gouvernorat_code)
    q = select(Agent).where(Agent.gouvernorat_code == g).order_by(Agent.full_name).limit(500)
    if unit_id is not None:
        q = q.where(Agent.unit_id == unit_id)
    agents = list(await session.scalars(q))
    skills = await _skills(session, {a.id for a in agents})
    return [b for a in agents if (b := _brief(a, skills)) is not None]


# ---------------------------------------------------------------- rules of the gouvernorat


@router.get("/rules", response_model=s.RulesOut)
async def get_rules(
    principal: Reader, session: Session, gouvernorat_code: Annotated[int | None, Query(ge=11, le=83)] = None
) -> s.RulesOut:
    return await _rules_out(session, principal, _gouvernorat(principal, gouvernorat_code))


@router.put("/rules/{gouvernorat_code}", response_model=s.RulesOut)
async def put_rules(principal: Reader, session: Session, gouvernorat_code: int, body: s.Rules) -> s.RulesOut:
    if not heads(principal, gouvernorat_code):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    row = await session.get(Setting, gouvernorat_code)
    if row is None:
        row = Setting(gouvernorat_code=gouvernorat_code, approval="head")
        session.add(row)
    for k, v in body.model_dump().items():
        setattr(row, "exchange_approval" if k == "approval" else k, v)
    row.rules_updated_by_name = audit.name_of(principal)
    row.rules_updated_at = svc.now()
    await _record(session, principal, "rules", gouvernorat_code, str(gouvernorat_code), **body.model_dump())
    await session.commit()
    return await _rules_out(session, principal, gouvernorat_code)


# ---------------------------------------------------------------- attendance in the room


@router.post("/attendance/{slot_id}", response_model=s.DutyOut)
async def mark(principal: Reader, session: Session, slot_id: uuid.UUID, body: s.MarkIn) -> s.DutyOut:
    sd = await svc.slot_duty(session, slot_id)
    if sd is None:
        raise _not_found("slot")
    if not writes(principal, sd.slot.gouvernorat_code):
        raise _err(status.HTTP_403_FORBIDDEN, "insufficient_role")
    await _set_attendance(session, sd, body.state, "room", audit.name_of(principal), None)
    await session.commit()
    return (await duties_out(session, [(sd.item, sd.period)], svc.now()))[0]


async def _set_attendance(
    session: AsyncSession, sd: svc.SlotDuty, state: str, method: str, by_name: str | None, distance: int | None
) -> Attendance:
    if sd.slot.agent_id is None:
        raise _err(status.HTTP_409_CONFLICT, "slot_empty")
    at = svc.now()
    if not roster.checkin_open(sd.start, sd.end, at):
        raise _err(status.HTTP_409_CONFLICT, "checkin_closed")
    row = await session.scalar(select(Attendance).where(Attendance.slot_id == sd.slot.id))
    if row is None:
        row = Attendance(slot_id=sd.slot.id, item_id=sd.item.id, gouvernorat_code=sd.slot.gouvernorat_code)
        session.add(row)
    rules = await svc.rules_of(session, sd.slot.gouvernorat_code)
    row.agent_id = sd.slot.agent_id
    row.state = state
    row.method = method
    row.by_name = by_name
    if state == "present":
        row.checked_at = at
        row.late = roster.checkin_state(sd.start, at, at, rules) == "late_in"
        row.distance_m = distance
        row.absent_at = None
    else:
        row.checked_at = None
        row.absent_at = at
    await session.flush()
    return row


@router.get("/stats", response_model=s.StatsOut)
async def stats(
    principal: Reader,
    session: Session,
    month: date,
    gouvernorat_code: Annotated[int | None, Query(ge=11, le=83)] = None,
) -> s.StatsOut:
    """Counts by station for a month: never a ranking of agents (OS4, «statistics without excessive monitoring»)."""
    g = _gouvernorat(principal, gouvernorat_code)
    first, last = svc.month_bounds(month)
    at = svc.now()
    rows: dict[uuid.UUID | None, dict[str, Any]] = defaultdict(
        lambda: {"posts_due": 0, "confirmed": 0, "late": 0, "swaps": 0, "open_shifts": 0, "fill": []}
    )
    q = (
        select(DutySlot, Item, Attendance)
        .join(Item, Item.id == DutySlot.item_id)
        .join(Period, Period.id == Item.period_id)
        .outerjoin(Attendance, Attendance.slot_id == DutySlot.id)
        .where(
            Item.gouvernorat_code == g,
            Item.activity == "duty",
            Item.on_date.between(first, last),
            Period.status == "approved",
            DutySlot.agent_id.is_not(None),
        )
    )
    for _slot, item, a in (await session.execute(q)).all():
        start, _ = roster.window(item.on_date, item.starts_at, item.ends_at)
        if start > at:
            continue
        r = rows[item.unit_id]
        r["posts_due"] += 1
        if a is not None and a.state == "present":
            r["confirmed"] += 1
            r["late"] += int(a.late)
    for e in await session.scalars(
        select(Exchange).where(
            Exchange.gouvernorat_code == g,
            Exchange.status.in_(("approved", "filled")),
            func.date(func.timezone("Africa/Tunis", Exchange.starts_at)).between(first, last),
        )
    ):
        r = rows[e.unit_id]
        if e.kind == "swap":
            r["swaps"] += 1
        else:
            r["open_shifts"] += 1
            if e.decided_at:
                r["fill"].append((e.decided_at - e.asked_at).total_seconds() / 60)
    unit_ids = {u for u in rows if u}
    units = (
        {u.id: u.name_ar for u in await session.scalars(select(Unit).where(Unit.id.in_(unit_ids)))} if unit_ids else {}
    )
    return s.StatsOut(
        gouvernorat_code=g,
        month=first,
        rows=[
            s.StatsRow(
                unit_id=u,
                unit_name=units.get(u) if u else None,
                posts_due=r["posts_due"],
                confirmed=r["confirmed"],
                late=r["late"],
                swaps=r["swaps"],
                open_shifts=r["open_shifts"],
                filled_minutes_avg=round(sum(r["fill"]) / len(r["fill"]), 1) if r["fill"] else None,
            )
            for u, r in sorted(rows.items(), key=lambda kv: units.get(kv[0], "") if kv[0] else "~")
        ],
    )


@router.get("/station-code/{unit_id}", response_model=s.StationCodeOut)
async def station_code(
    principal: Reader, session: Session, unit_id: uuid.UUID, on: date | None = None
) -> s.StationCodeOut:
    """The station's code of the day and its QR, for the poster at the door of the room."""
    unit = await session.get(Unit, unit_id)
    if unit is None or not principal.can_access_gouvernorat(unit.gouvernorat_code):
        raise _not_found("unit")
    day = on or svc.now().astimezone(TUNIS).date()
    code = svc.station_code(unit.id, day)
    return s.StationCodeOut(
        unit_id=unit.id,
        unit_name=unit.name_ar,
        on_date=day,
        code=code,
        qr_svg=segno.make(f"EHIMAYA-OS4:{code}", error="m").svg_data_uri(scale=6, border=2),
    )


# ---------------------------------------------------------------- who was on the vehicle


@router.get("/crew-log", response_model=s.CrewLogOut)
async def crew_log(
    principal: Reader,
    session: Session,
    on: date,
    resource_id: uuid.UUID | None = None,
    agent_id: uuid.UUID | None = None,
) -> s.CrewLogOut:
    """The planned crew, the actual one after the swaps, the attendance, the shifts opened in the staff app and the
    missions of a vehicle (or the duties of an agent) on a day. Every look is logged (personal data)."""
    if (resource_id is None) == (agent_id is None):
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "resource_or_agent")
    at = svc.now()
    resource = await session.get(Resource, resource_id) if resource_id else None
    agent = await session.get(Agent, agent_id) if agent_id else None
    if resource is not None:
        unit = await session.get(Unit, resource.unit_id)
        g = unit.gouvernorat_code if unit else None
    elif agent is not None:
        g = agent.gouvernorat_code
    else:
        raise _not_found("resource" if resource_id else "agent")
    if g is None or not principal.can_access_gouvernorat(g):
        raise _not_found("resource" if resource_id else "agent")
    day_start = datetime.combine(on, datetime.min.time(), TUNIS)
    day_end = day_start + timedelta(days=1)
    q = (
        select(Item, Period)
        .join(Period, Period.id == Item.period_id)
        .join(DutySlot, DutySlot.item_id == Item.id)
        .where(Item.activity == "duty", Item.on_date.between(on - timedelta(days=1), on))
        .distinct()
    )
    q = (
        q.where(DutySlot.resource_id == resource_id)
        if resource_id
        else q.where((DutySlot.agent_id == agent_id) | (DutySlot.planned_agent_id == agent_id))
    )
    rows = []
    for item, period in (await session.execute(q)).all():
        start, end = roster.window(item.on_date, item.starts_at, item.ends_at)
        if start < day_end and day_start < end:
            rows.append((item, period))
    duties = await duties_out(session, rows, at)
    if resource_id:
        for d in duties:
            d.slots = [x for x in d.slots if x.resource_id == resource_id]
    shifts: list[s.CrewLogShift] = []
    missions: list[s.CrewLogMission] = []
    if resource is not None:
        for sh in await session.scalars(
            select(Shift)
            .where(Shift.resource_id == resource.id, Shift.started_at < day_end)
            .where((Shift.ended_at.is_(None)) | (Shift.ended_at >= day_start))
            .order_by(Shift.started_at)
        ):
            crew_names = [
                n
                for n in await session.scalars(
                    select(FieldAgent.name).where(FieldAgent.id.in_(sh.crew_agent_ids or []))
                )
            ]
            if sh.crew_names:
                crew_names += [x.strip() for x in sh.crew_names.replace("،", ",").split(",") if x.strip()]
            shifts.append(
                s.CrewLogShift(
                    leader_name=sh.leader_name, crew=crew_names, started_at=sh.started_at, ended_at=sh.ended_at
                )
            )
        for a_id, inc_id, ref, cat, created in (
            await session.execute(
                select(Assignment.id, Incident.id, Incident.title, Incident.category, Assignment.created_at)
                .join(Incident, Incident.id == Assignment.incident_id)
                .where(
                    Assignment.resource_id == resource.id,
                    Assignment.created_at >= day_start,
                    Assignment.created_at < day_end,
                )
                .order_by(Assignment.created_at)
            )
        ).all():
            missions.append(
                s.CrewLogMission(
                    assignment_id=a_id, incident_id=inc_id, reference=ref, category=cat, created_at=created
                )
            )
    exchanges = (
        list(
            await session.scalars(
                select(Exchange).where(
                    Exchange.item_id.in_([i.id for i, _ in rows]), Exchange.status.in_(("approved", "filled"))
                )
            )
        )
        if rows
        else []
    )
    session.add(
        CrewLookup(
            gouvernorat_code=g,
            resource_id=resource.id if resource else None,
            agent_id=agent.id if agent else None,
            on_date=on,
            looked_by=principal.subject,
            looked_by_name=audit.name_of(principal),
        )
    )
    await _record(
        session, principal, "crew_log", g, str(resource_id or agent_id), on=on.isoformat(),
        what="resource" if resource_id else "agent",
    )  # fmt: skip
    await session.commit()
    skills = await _skills(session, {agent.id} if agent else set())
    return s.CrewLogOut(
        on_date=on,
        resource_id=resource.id if resource else None,
        resource_label=resource.label if resource else None,
        agent=_brief(agent, skills),
        duties=duties,
        shifts=shifts,
        missions=missions,
        requests=await requests_out(session, exchanges, checks=False),
    )


# ---------------------------------------------------------------- the staff app: my shifts


async def _me(session: AsyncSession, principal: Principal) -> Agent:
    agent = await svc.agent_of(session, principal)
    if agent is None:
        raise _err(status.HTTP_409_CONFLICT, "not_in_register")
    return agent


@crew_router.get("/roster", response_model=s.RosterOut)
async def my_roster(principal: FieldStaff, session: Session, _device: FieldDevice) -> s.RosterOut:
    g = crew.gouvernorat_of(principal)
    rules = await svc.rules_of(session, g)
    agent = await svc.agent_of(session, principal)
    if agent is None:
        return s.RosterOut(
            agent=None, rules=s.Rules(**rules.as_dict()), duties=[], mine=[], incoming=[], open_shifts=[],
            privacy_note=PRIVACY_NOTE,
        )  # fmt: skip
    at = svc.now()
    today = at.astimezone(TUNIS).date()
    held = (await svc.duties_of(session, [agent.id], today - timedelta(days=1), today + timedelta(days=31)))[agent.id]
    held = [d for d in held if d.end > at]
    duties_by_item = {
        d.item_id: d for d in await duties_out(session, [(h.item, h.period) for h in held], at, {g: rules})
    }
    given = await svc.given_this_month(session, agent.id, at)
    mine_duties = []
    for h in held:
        d = duties_by_item[h.item.id]
        slot = next(x for x in d.slots if x.id == h.slot.id)
        why = roster.can_ask(h.duty, at, given, rules)
        if slot.live_request:
            why.append("request_live")
        mine_duties.append(
            s.MyDuty(
                slot=slot,
                duty=d,
                can_ask=not why,
                ask_reasons=why,
                checkin_open=roster.checkin_open(h.start, h.end, at),
            )
        )
    mine = list(
        await session.scalars(
            select(Exchange)
            .where(
                Exchange.kind == "swap", Exchange.from_agent_id == agent.id, Exchange.ends_at > at - timedelta(days=7)
            )
            .order_by(Exchange.starts_at)
        )
    )
    incoming_rows = list(
        await session.scalars(
            select(Exchange)
            .where(
                Exchange.kind == "swap",
                Exchange.gouvernorat_code == g,
                Exchange.status == "asked",
                Exchange.from_agent_id != agent.id,
                (Exchange.to_agent_id == agent.id)
                | (Exchange.any_agent.is_(True) & (Exchange.unit_id == agent.unit_id)),
            )
            .order_by(Exchange.starts_at)
        )
    )
    incoming = []
    for ex in incoming_rows:
        sd = await svc.slot_duty(session, ex.slot_id)
        if sd is None:
            continue
        if ex.any_agent and (await _check(session, sd, [agent.id]))[agent.id]:
            continue
        incoming.append(ex)
    open_rows = list(
        await session.scalars(
            select(Exchange)
            .where(
                Exchange.kind == "open",
                Exchange.gouvernorat_code == g,
                Exchange.status == "open",
                (Exchange.unit_id == agent.unit_id) | Exchange.widened_at.is_not(None) | Exchange.unit_id.is_(None),
            )
            .order_by(Exchange.starts_at)
        )
    )
    signed = set(
        await session.scalars(
            select(ExchangeSignup.exchange_id).where(
                ExchangeSignup.agent_id == agent.id, ExchangeSignup.withdrawn_at.is_(None)
            )
        )
    )
    open_out = []
    for ex, ro in zip(open_rows, await requests_out(session, open_rows, checks=False), strict=True):
        sd = await svc.slot_duty(session, ex.slot_id)
        if sd is None:
            continue
        cands = await svc.candidates(session, [agent.id], sd)
        why = roster.can_take(cands[agent.id], sd.duty, sd.slot.skill_key, rules, open_shift=True)
        open_out.append(s.OpenShiftOut(request=ro, eligible=not why, reasons=why, signed=ex.id in signed))
    skills = await _skills(session, {agent.id})
    return s.RosterOut(
        agent=_brief(agent, skills),
        rules=s.Rules(**rules.as_dict()),
        duties=mine_duties,
        mine=await requests_out(session, mine),
        incoming=await requests_out(session, incoming),
        open_shifts=open_out,
        privacy_note=PRIVACY_NOTE,
    )


@crew_router.get("/roster/slots/{slot_id}/candidates", response_model=list[s.CheckOut])
async def candidates(
    principal: FieldStaff, session: Session, _device: FieldDevice, slot_id: uuid.UUID
) -> list[s.CheckOut]:
    me = await _me(session, principal)
    sd = await svc.slot_duty(session, slot_id)
    if sd is None or sd.slot.agent_id != me.id:
        raise _not_found("slot")
    pool = [a for a in await svc.colleagues(session, sd) if a.id != me.id]
    checks = await _check(session, sd, [a.id for a in pool])
    skills = await _skills(session, {a.id for a in pool})
    out = [
        s.CheckOut(agent=b, eligible=not checks[a.id], reasons=checks[a.id]) for a in pool if (b := _brief(a, skills))
    ]
    if sd.slot.skill_key:
        out = [c for c in out if "speciality_missing" not in c.reasons]
    return sorted(out, key=lambda c: (not c.eligible, c.agent.name))


@crew_router.post("/roster/swaps", response_model=s.RequestOut, status_code=status.HTTP_201_CREATED)
async def ask_swap(principal: FieldStaff, session: Session, _device: FieldDevice, body: s.SwapIn) -> s.RequestOut:
    me = await _me(session, principal)
    sd = await svc.slot_duty(session, body.slot_id)
    if sd is None or sd.slot.agent_id != me.id:
        raise _not_found("slot")
    if sd.period.status != "approved":
        raise _err(status.HTTP_409_CONFLICT, "duty_not_approved")
    at = svc.now()
    rules = await svc.rules_of(session, me.gouvernorat_code)
    why = roster.can_ask(sd.duty, at, await svc.given_this_month(session, me.id, at), rules)
    if why:
        raise _err(status.HTTP_409_CONFLICT, "cannot_ask", reasons=why)
    if await session.scalar(
        select(Exchange.id).where(Exchange.slot_id == sd.slot.id, Exchange.status.in_(tuple(roster.LIVE)))
    ):
        raise _err(status.HTTP_409_CONFLICT, "request_live")
    if body.to_agent_id is not None:
        if body.to_agent_id == me.id:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "same_agent")
        target = await session.get(Agent, body.to_agent_id)
        if target is None or target.gouvernorat_code != me.gouvernorat_code:
            raise _not_found("agent")
        reasons = (await _check(session, sd, [target.id]))[target.id]
        if reasons:
            raise _err(status.HTTP_409_CONFLICT, "not_eligible", reasons=reasons)
    ex = Exchange(
        gouvernorat_code=me.gouvernorat_code,
        kind="swap",
        slot_id=sd.slot.id,
        item_id=sd.item.id,
        unit_id=sd.item.unit_id or me.unit_id,
        starts_at=sd.start,
        ends_at=sd.end,
        from_agent_id=me.id,
        to_agent_id=body.to_agent_id,
        any_agent=body.to_agent_id is None,
        status="asked",
        reason=body.reason,
        rules=rules.as_dict(),
        asked_by=principal.subject,
        asked_by_name=me.full_name,
        asked_at=at,
        updated_at=at,
    )
    session.add(ex)
    await session.flush()
    if body.to_agent_id is not None:
        await svc.push_agents(session, [body.to_agent_id], "swap_asked", ex.id)
    else:
        pool = [a.id for a in await svc.colleagues(session, sd) if a.id != me.id]
        checks = await _check(session, sd, pool)
        await svc.push_agents(session, [a for a, w in checks.items() if not w], "swap_asked", ex.id)
    await svc.tell_room(session, ex, "asked")
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@crew_router.post("/roster/swaps/{exchange_id}/accept", response_model=s.RequestOut)
async def accept_swap(
    principal: FieldStaff, session: Session, _device: FieldDevice, exchange_id: uuid.UUID
) -> s.RequestOut:
    me = await _me(session, principal)
    ex = await _exchange(session, exchange_id)
    if ex.kind != "swap" or ex.gouvernorat_code != me.gouvernorat_code or ex.from_agent_id == me.id:
        raise _not_found("exchange")
    if ex.status != "asked" or (ex.to_agent_id is not None and ex.to_agent_id != me.id):
        raise _err(status.HTTP_409_CONFLICT, "not_open_to_you")
    sd = await svc.slot_duty(session, ex.slot_id)
    if sd is None:
        raise _not_found("slot")
    reasons = (await _check(session, sd, [me.id]))[me.id]
    if reasons:
        raise _err(status.HTTP_409_CONFLICT, "not_eligible", reasons=reasons)
    at = svc.now()
    ex.to_agent_id = me.id
    ex.status = "accepted"
    ex.accepted_at = ex.updated_at = at
    await svc.push_agents(session, [ex.from_agent_id], "swap_accepted", ex.id)
    rules = await svc.rules_of(session, ex.gouvernorat_code)
    if rules.approval == "auto":
        # The gouvernorat chose: a swap that meets every rule is approved as soon as it is accepted.
        await _approve(session, ex, me.id, "آليا: استوفى الشروط")
    else:
        await svc.tell_room(session, ex, "accepted")
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@crew_router.post("/roster/swaps/{exchange_id}/decline", response_model=s.RequestOut)
async def decline_swap(
    principal: FieldStaff, session: Session, _device: FieldDevice, exchange_id: uuid.UUID
) -> s.RequestOut:
    me = await _me(session, principal)
    ex = await _exchange(session, exchange_id)
    if ex.kind != "swap" or ex.to_agent_id != me.id or ex.status != "asked":
        raise _err(status.HTTP_409_CONFLICT, "not_open_to_you")
    ex.status = "declined"
    ex.updated_at = svc.now()
    await svc.push_agents(session, [ex.from_agent_id], "swap_declined", ex.id)
    await svc.tell_room(session, ex, "declined")
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@crew_router.post("/roster/swaps/{exchange_id}/cancel", response_model=s.RequestOut)
async def cancel_swap(
    principal: FieldStaff, session: Session, _device: FieldDevice, exchange_id: uuid.UUID
) -> s.RequestOut:
    me = await _me(session, principal)
    ex = await _exchange(session, exchange_id)
    if ex.kind != "swap" or ex.from_agent_id != me.id or ex.status not in ("asked", "accepted"):
        raise _err(status.HTTP_409_CONFLICT, "not_cancellable")
    ex.status = "cancelled"
    ex.updated_at = svc.now()
    await svc.push_agents(session, [ex.to_agent_id], "refused", ex.id)
    await svc.tell_room(session, ex, "cancelled")
    await session.commit()
    return (await requests_out(session, [ex]))[0]


@crew_router.post("/roster/open/{exchange_id}/signup", response_model=s.OpenShiftOut)
async def signup(
    principal: FieldStaff, session: Session, _device: FieldDevice, exchange_id: uuid.UUID
) -> s.OpenShiftOut:
    me = await _me(session, principal)
    ex = await _exchange(session, exchange_id)
    if ex.kind != "open" or ex.gouvernorat_code != me.gouvernorat_code:
        raise _not_found("exchange")
    if ex.status != "open":
        raise _err(status.HTTP_409_CONFLICT, "not_open")
    sd = await svc.slot_duty(session, ex.slot_id)
    if sd is None:
        raise _not_found("slot")
    rules = await svc.rules_of(session, ex.gouvernorat_code)
    cands = await svc.candidates(session, [me.id], sd)
    why = roster.can_take(cands[me.id], sd.duty, sd.slot.skill_key, rules, open_shift=True)
    if why:
        raise _err(status.HTTP_409_CONFLICT, "not_eligible", reasons=why)
    row = await session.get(ExchangeSignup, (ex.id, me.id))
    if row is None:
        session.add(ExchangeSignup(exchange_id=ex.id, agent_id=me.id, gouvernorat_code=ex.gouvernorat_code))
    else:
        row.withdrawn_at = None
        row.signed_at = svc.now()
    await session.flush()
    await svc.tell_room(session, ex, "signup")
    await session.commit()
    ro = (await requests_out(session, [ex], checks=False))[0]
    return s.OpenShiftOut(request=ro, eligible=True, reasons=[], signed=True)


@crew_router.post("/roster/open/{exchange_id}/withdraw", response_model=s.OpenShiftOut)
async def withdraw_signup(
    principal: FieldStaff, session: Session, _device: FieldDevice, exchange_id: uuid.UUID
) -> s.OpenShiftOut:
    me = await _me(session, principal)
    ex = await _exchange(session, exchange_id)
    row = await session.get(ExchangeSignup, (exchange_id, me.id))
    if row is None or ex.status != "open":
        raise _err(status.HTTP_409_CONFLICT, "not_signed")
    row.withdrawn_at = svc.now()
    await svc.tell_room(session, ex, "signup")
    await session.commit()
    ro = (await requests_out(session, [ex], checks=False))[0]
    return s.OpenShiftOut(request=ro, eligible=True, reasons=[], signed=False)


# ---------------------------------------------------------------- the staff app: attendance


@crew_router.post("/attendance/checkin", response_model=s.SlotOut)
async def checkin(principal: FieldStaff, session: Session, _device: FieldDevice, body: s.CheckinIn) -> s.SlotOut:
    """«Present»: the station's code of the day, or the place read once at the tap (only the distance is kept)."""
    me = await _me(session, principal)
    sd = await svc.slot_duty(session, body.slot_id)
    if sd is None or sd.slot.agent_id != me.id:
        raise _not_found("slot")
    if not roster.checkin_open(sd.start, sd.end, svc.now()):
        raise _err(status.HTTP_409_CONFLICT, "checkin_closed")
    rules = await svc.rules_of(session, me.gouvernorat_code)
    unit_id = sd.item.unit_id or me.unit_id
    if unit_id is None:
        raise _err(status.HTTP_409_CONFLICT, "station_unknown")
    method: str | None = None
    distance: int | None = None
    if body.code and rules.checkin_method in ("code", "code_or_place"):
        if body.code.strip().upper() != svc.station_code(unit_id, svc.now().astimezone(TUNIS).date()):
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "code_wrong")
        method = "code"
    elif body.lat is not None and body.lon is not None and rules.checkin_method in ("place", "code_or_place"):
        place = await svc.unit_place(session, unit_id)
        if place is None:
            raise _err(status.HTTP_409_CONFLICT, "station_without_place")
        distance = roster.distance_m(body.lat, body.lon, place[0], place[1])
        if distance > rules.checkin_radius_m:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "too_far", distance_m=distance)
        method = "place"
    else:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "method_required", method=rules.checkin_method)
    await _set_attendance(session, sd, "present", method, me.full_name, distance)
    await svc.tell(session, me.gouvernorat_code, "checkin", slot_id=str(sd.slot.id))
    await session.commit()
    duty = (await duties_out(session, [(sd.item, sd.period)], svc.now(), {me.gouvernorat_code: rules}))[0]
    return next(x for x in duty.slots if x.id == sd.slot.id)


async def _my_current_duty(session: AsyncSession, me: Agent) -> svc.SlotDuty | None:
    at = svc.now()
    today = at.astimezone(TUNIS).date()
    held = (await svc.duties_of(session, [me.id], today - timedelta(days=1), today))[me.id]
    return next((h for h in held if roster.checkin_open(h.start, h.end, at)), None)


@crew_router.get("/attendance/crew", response_model=s.CrewOut)
async def my_crew(principal: FieldStaff, session: Session, _device: FieldDevice) -> s.CrewOut:
    """The crew of the caller's duty under way, with who confirmed (the leader's view)."""
    me = await _me(session, principal)
    sd = await _my_current_duty(session, me)
    if sd is None:
        return s.CrewOut(duty=None)
    rules = await svc.rules_of(session, me.gouvernorat_code)
    return s.CrewOut(
        duty=(await duties_out(session, [(sd.item, sd.period)], svc.now(), {me.gouvernorat_code: rules}))[0]
    )


@crew_router.post("/attendance/{slot_id}", response_model=s.CrewOut)
async def leader_mark(
    principal: FieldStaff, session: Session, _device: FieldDevice, slot_id: uuid.UUID, body: s.MarkIn
) -> s.CrewOut:
    """The leader confirms for an agent without a phone, or marks them absent; the record says who confirmed."""
    me = await _me(session, principal)
    sd = await svc.slot_duty(session, slot_id)
    if sd is None:
        raise _not_found("slot")
    lead = await session.scalar(
        select(DutySlot.id).where(DutySlot.item_id == sd.item.id, DutySlot.post == "leader", DutySlot.agent_id == me.id)
    )
    if lead is None and Role.TEAM_LEADER not in principal.roles:
        raise _err(status.HTTP_403_FORBIDDEN, "leader_only")
    if lead is None:
        raise _err(status.HTTP_403_FORBIDDEN, "not_your_crew")
    await _set_attendance(session, sd, body.state, "leader", me.full_name, None)
    await session.commit()
    rules = await svc.rules_of(session, me.gouvernorat_code)
    return s.CrewOut(
        duty=(await duties_out(session, [(sd.item, sd.period)], svc.now(), {me.gouvernorat_code: rules}))[0]
    )
