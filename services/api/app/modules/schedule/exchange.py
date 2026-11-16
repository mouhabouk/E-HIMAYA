"""Shift swaps, open shifts and attendance, OS4 (Yamen 2026-11-16; docs/phase-os4/design-os4.md): reading the named
crew, checking a candidate against the rules (``roster``), applying an approved change, telling the agents and the
room, and the worker loop (expiry of requests, widening of open shifts, alerts on late check-ins).

The named crew (``sched.duty_slot``) belongs to a duty activity of a programme; swaps and open shifts work on the
duties of approved programmes only. The staff of a slot are members of the register (``inv.agent``); an agent of the
staff app is found in it by their professional number (``ops.field_agent.matricule``), a leader signed in with an
account by the ``matricule`` claim of their token.
"""

import asyncio
import uuid
from collections.abc import Iterable
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

import structlog
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core import events
from app.core.config import get_settings
from app.core.security import Principal
from app.modules.inventory.models import Agent, AgentSkill
from app.modules.notify import outbox
from app.modules.ops.models import FieldAgent, StaffDevice, Unit
from app.modules.personnel.models import Absence
from app.modules.schedule import roster
from app.modules.schedule.domain import TUNIS
from app.modules.schedule.models import Attendance, DutySlot, Exchange, Item, Period, Setting

log = structlog.get_logger()

EVENT = "shift_exchange.updated"
# Duties looked at around a candidate's own (for the rest between two duties).
AROUND = timedelta(days=4)


def now() -> datetime:
    return datetime.now(UTC)


# ---------------------------------------------------------------- the rules and the people


async def rules_of(session: AsyncSession, gouvernorat: int) -> roster.Rules:
    s = await session.get(Setting, gouvernorat)
    if s is None:
        return roster.Rules()
    return roster.Rules(
        approval=s.exchange_approval,
        min_rest_h=s.min_rest_h,
        max_swaps_month=s.max_swaps_month,
        notice_h=s.notice_h,
        volunteers_fill=s.volunteers_fill,
        widen_after_min=s.widen_after_min,
        checkin_method=s.checkin_method,
        checkin_radius_m=s.checkin_radius_m,
        late_after_min=s.late_after_min,
        absent_after_min=s.absent_after_min,
    )


async def agent_of(session: AsyncSession, principal: Principal) -> Agent | None:
    """The member of the register a staff-app caller is: by the professional number of their activated account, or
    the ``matricule`` claim of their token; in their own gouvernorat."""
    from app.modules.ops import field_agents

    matricule: str | None = None
    fa = await field_agents.agent_of(session, principal)
    if fa is not None:
        matricule = fa.matricule
    else:
        claim = principal.claims.get("matricule")
        matricule = claim if isinstance(claim, str) and claim else None
    if not matricule:
        return None
    agent = await session.scalar(select(Agent).where(Agent.matricule == matricule))
    if agent is None or agent.gouvernorat_code != principal.gouvernorat_code:
        return None
    return agent


@dataclass
class SlotDuty:
    slot: DutySlot
    item: Item
    period: Period
    start: datetime
    end: datetime

    @property
    def duty(self) -> roster.Duty:
        return roster.Duty(self.item.id, self.start, self.end)


def _duty(slot: DutySlot, item: Item, period: Period) -> SlotDuty:
    start, end = roster.window(item.on_date, item.starts_at, item.ends_at)
    return SlotDuty(slot, item, period, start, end)


async def slot_duty(session: AsyncSession, slot_id: uuid.UUID) -> SlotDuty | None:
    row = (
        await session.execute(
            select(DutySlot, Item, Period)
            .join(Item, Item.id == DutySlot.item_id)
            .join(Period, Period.id == Item.period_id)
            .where(DutySlot.id == slot_id)
        )
    ).first()
    return _duty(*row) if row else None


def _live_item() -> Any:
    # A cancelled or refused activity holds nobody.
    return Item.status.not_in(("cancelled", "refused"))


async def duties_of(
    session: AsyncSession, agent_ids: Iterable[uuid.UUID], start: date, end: date, *, approved_only: bool = True
) -> dict[uuid.UUID, list[SlotDuty]]:
    ids = list(set(agent_ids))
    out: dict[uuid.UUID, list[SlotDuty]] = {a: [] for a in ids}
    if not ids:
        return out
    q = (
        select(DutySlot, Item, Period)
        .join(Item, Item.id == DutySlot.item_id)
        .join(Period, Period.id == Item.period_id)
        .where(DutySlot.agent_id.in_(ids), Item.on_date.between(start, end), _live_item())
        .order_by(Item.on_date, Item.starts_at)
    )
    if approved_only:
        q = q.where(Period.status == "approved")
    for slot, item, period in (await session.execute(q)).all():
        assert slot.agent_id is not None
        out[slot.agent_id].append(_duty(slot, item, period))
    return out


async def candidates(
    session: AsyncSession, agent_ids: Iterable[uuid.UUID], around: SlotDuty
) -> dict[uuid.UUID, roster.Candidate]:
    ids = list(set(agent_ids))
    on = around.item.on_date
    out = {a: roster.Candidate(a) for a in ids}
    if not ids:
        return out
    for s in await session.scalars(select(AgentSkill).where(AgentSkill.agent_id.in_(ids))):
        out[s.agent_id].skills[s.skill_key] = s.cert_expires
    absences = await session.scalars(
        select(Absence).where(
            Absence.agent_id.in_(ids), Absence.starts_on <= on, Absence.ends_on >= on, Absence.cancelled_at.is_(None)
        )
    )
    for a in absences:
        out[a.agent_id].absences.append((a.starts_on, a.ends_on))
    held = await duties_of(session, ids, on - AROUND, on + AROUND, approved_only=False)
    for agent_id, duties in held.items():
        out[agent_id].duties = [d.duty for d in duties]
    return out


async def given_this_month(session: AsyncSession, agent_id: uuid.UUID, at: datetime) -> int:
    local = at.astimezone(TUNIS)
    first = datetime(local.year, local.month, 1, tzinfo=TUNIS)
    nxt = datetime(local.year + (local.month == 12), local.month % 12 + 1, 1, tzinfo=TUNIS)
    n = await session.scalar(
        select(func.count(Exchange.id)).where(
            Exchange.kind == "swap",
            Exchange.from_agent_id == agent_id,
            Exchange.status.in_(("asked", "accepted", "approved")),
            Exchange.starts_at >= first,
            Exchange.starts_at < nxt,
        )
    )
    return int(n or 0)


async def colleagues(session: AsyncSession, sd: SlotDuty) -> list[Agent]:
    """The staff a post may go to: the agents of the duty's unit, the whole gouvernorat without a unit."""
    q = select(Agent).where(Agent.gouvernorat_code == sd.slot.gouvernorat_code).order_by(Agent.full_name).limit(400)
    if sd.item.unit_id is not None:
        q = q.where(Agent.unit_id == sd.item.unit_id)
    return list(await session.scalars(q))


async def names(session: AsyncSession, ids: Iterable[uuid.UUID | None]) -> dict[uuid.UUID, Agent]:
    wanted = {i for i in ids if i is not None}
    if not wanted:
        return {}
    return {a.id: a for a in await session.scalars(select(Agent).where(Agent.id.in_(wanted)))}


# ---------------------------------------------------------------- changing the roster


def apply(slot: DutySlot, to_agent: uuid.UUID | None, kind: str, by_name: str | None, at: datetime) -> uuid.UUID | None:
    """The post changes hands; the first change keeps whom the approved programme named. Returns who leaves."""
    left = slot.agent_id
    if slot.planned_agent_id is None and slot.changed_kind is None:
        slot.planned_agent_id = left
    slot.agent_id = to_agent
    slot.changed_kind = kind
    slot.changed_by_name = by_name
    slot.changed_at = at
    return left


async def reset_attendance(session: AsyncSession, slot: DutySlot) -> None:
    row = await session.scalar(select(Attendance).where(Attendance.slot_id == slot.id))
    if row is not None and row.agent_id != slot.agent_id:
        await session.delete(row)


# ---------------------------------------------------------------- telling people


TITLES = {
    "swap_asked": ("طلب تبادل مناوبة", "Demande d'échange de garde", "Shift swap request"),
    "swap_accepted": ("قُبل طلب التبادل", "Échange accepté", "Swap accepted"),
    "swap_declined": ("اعتذر العون عن التبادل", "Échange décliné", "Swap declined"),
    "approved": ("تحدّث الجدول", "Planning mis à jour", "Roster updated"),
    "refused": ("رُفض الطلب", "Demande refusée", "Request refused"),
    "expired": ("انتهى أجل الطلب", "Demande expirée", "Request expired"),
    "open_posted": ("مناوبة شاغرة في مركزك", "Garde vacante", "Open shift"),
    "late": ("عون لم يؤكد حضوره", "Agent non pointé", "Agent not checked in"),
}
BODY = outbox.localized(
    "افتح «مناوباتي» في التطبيق.", "Ouvrez « Mes gardes » dans l'application.", "Open «My shifts» in the app."
)


async def push_agents(
    session: AsyncSession, agent_ids: Iterable[uuid.UUID | None], kind: str, exchange_id: uuid.UUID
) -> int:
    """A content-free push to the phones of the staff-app accounts of these members of the register."""
    ids = [i for i in agent_ids if i is not None]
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
            session,
            d.push_token,
            d.platform,
            "roster",
            {"exchange_id": str(exchange_id), "event": kind},
            title=outbox.localized(ar, fr, en),
            body=BODY,
        )
        n += 1
    return n


async def tell(session: AsyncSession, g: int, what: str, **ids: str) -> None:
    """The room of the gouvernorat refreshes its tab (no names in the event)."""
    await events.emit(session, EVENT, {"what": what, "gouvernorat_code": g, "gouvernorat_codes": [g], **ids})


async def tell_room(session: AsyncSession, ex: Exchange, what: str) -> None:
    await tell(session, ex.gouvernorat_code, what, exchange_id=str(ex.id), status=ex.status, kind=ex.kind)


# ---------------------------------------------------------------- attendance


def station_code(unit_id: uuid.UUID, on: date) -> str:
    secret = get_settings().anon_pseudonym_secret.get_secret_value().encode()
    return roster.station_code(secret, unit_id, on)


async def unit_place(session: AsyncSession, unit_id: uuid.UUID) -> tuple[float, float] | None:
    point = cast(Unit.location, Geometry)
    row = (await session.execute(select(func.ST_Y(point), func.ST_X(point)).where(Unit.id == unit_id))).first()
    return (float(row[0]), float(row[1])) if row and row[0] is not None else None


# ---------------------------------------------------------------- the worker loop


async def tick(session: AsyncSession, at: datetime | None = None) -> dict[str, int]:
    """Expire requests past their duty's start (or the notice), widen open shifts to the gouvernorat, alert the
    leader of a post not confirmed after the grace and mark it absent after the limit."""
    at = at or now()
    done = {"expired": 0, "widened": 0, "late": 0, "absent": 0}
    live = await session.scalars(select(Exchange).where(Exchange.status.in_(tuple(roster.LIVE))))
    rules_cache: dict[int, roster.Rules] = {}

    async def rules(g: int) -> roster.Rules:
        if g not in rules_cache:
            rules_cache[g] = await rules_of(session, g)
        return rules_cache[g]

    for ex in list(live):
        r = await rules(ex.gouvernorat_code)
        if ex.starts_at <= at or (
            ex.kind == "swap" and ex.starts_at - at < timedelta(hours=r.notice_h) and ex.status == "asked"
        ):
            ex.status = "expired"
            ex.updated_at = at
            done["expired"] += 1
            await push_agents(session, [ex.from_agent_id], "expired", ex.id)
            await tell_room(session, ex, "expired")
        elif ex.kind == "open" and ex.widened_at is None and at - ex.asked_at >= timedelta(minutes=r.widen_after_min):
            ex.widened_at = at
            done["widened"] += 1
            await tell_room(session, ex, "widened")

    # Attendance: the posts of approved duties that started within the last day.
    rows = (
        await session.execute(
            select(DutySlot, Item, Period)
            .join(Item, Item.id == DutySlot.item_id)
            .join(Period, Period.id == Item.period_id)
            .where(
                Period.status == "approved",
                Item.activity == "duty",
                _live_item(),
                Item.on_date.between((at - timedelta(days=1)).astimezone(TUNIS).date(), at.astimezone(TUNIS).date()),
                DutySlot.agent_id.is_not(None),
            )
        )
    ).all()
    for slot, item, period in rows:
        sd = _duty(slot, item, period)
        if not sd.start <= at < sd.end:
            continue
        r = await rules(slot.gouvernorat_code)
        att = await session.scalar(select(Attendance).where(Attendance.slot_id == slot.id))
        if att is not None and att.state != "pending":
            continue
        state = roster.checkin_state(sd.start, None, at, r)
        if state not in ("late", "absent"):
            continue
        if att is None:
            att = Attendance(slot_id=slot.id, item_id=item.id, gouvernorat_code=slot.gouvernorat_code,
                             agent_id=slot.agent_id, state="pending")  # fmt: skip
            session.add(att)
        if att.late_alerted_at is None:
            att.late_alerted_at = at
            done["late"] += 1
            leader = await session.scalar(
                select(DutySlot.agent_id).where(DutySlot.item_id == item.id, DutySlot.post == "leader")
            )
            await push_agents(session, [leader], "late", slot.id)
            await events.emit(session, EVENT, {"what": "late", "slot_id": str(slot.id), "item_id": str(item.id),
                                               "gouvernorat_code": slot.gouvernorat_code,
                                               "gouvernorat_codes": [slot.gouvernorat_code]})  # fmt: skip
        if state == "absent" and att.absent_at is None:
            att.absent_at = at
            att.state = "absent"
            done["absent"] += 1
    return done


async def exchange_forever(sessionmaker: async_sessionmaker[AsyncSession], interval_s: float = 60) -> None:
    """Worker loop of OS4 (``shift-exchange``): stops with its axis (features/ideas.py)."""
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                done = await tick(session)
            if any(done.values()):
                log.info("shift_exchange.tick", **done)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("shift_exchange.tick_failed")
        await asyncio.sleep(interval_s)


def month_bounds(month: date) -> tuple[date, date]:
    first = month.replace(day=1)
    nxt = date(first.year + (first.month == 12), first.month % 12 + 1, 1)
    return first, nxt - timedelta(days=1)
