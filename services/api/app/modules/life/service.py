"""The life of a report, built from the times already kept (``domain``): no write, no table of its own.

The lines are computed on read, so the dashboard, the large screen and the staff app show the same stage from the
same source at the same moment (the sync rule): a mission step pressed on a phone moves every line at once.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.liaison.models import Call, Party
from app.modules.life import domain
from app.modules.life.domain import State
from app.modules.life.schemas import IncidentLife, LifeLine, PartnerLine, Step, UnitLine
from app.modules.ops.models import Assignment, Incident, Resource, Unit
from app.modules.par.models import Sitrep
from app.modules.reports.models import Report

CLOSED = frozenset({"closed", "dissolved", "merged"})


def is_closed(incident: Incident) -> bool:
    return incident.status in CLOSED


def _chain(
    keys: Sequence[str],
    times: dict[str, datetime | None],
    *,
    finished: bool,
    notes: dict[str, str] | None = None,
    skipped: dict[str, str] | None = None,
    sources: dict[str, str] | None = None,
    failed: dict[str, str] | None = None,
) -> list[Step]:
    """Each stage done with its time; a stage missing before the last one done was skipped; the first missing after
    it is the current one (awaited since the stage before), unless the record is finished."""
    notes, skipped, sources, failed = notes or {}, skipped or {}, sources or {}, failed or {}
    last = max((i for i, k in enumerate(keys) if times.get(k) is not None), default=-1)
    out: list[Step] = []
    current_given = False
    for i, k in enumerate(keys):
        at = times.get(k)
        if at is not None:
            out.append(Step(key=k, state="done", at=at, note=notes.get(k), source=sources.get(k)))
            continue
        state: State
        note = None
        since = None
        if k in skipped:
            state, note = "skipped", skipped[k]
        elif k in failed:
            state, note = "failed", failed[k]
        elif i < last:
            state = "skipped"
        elif not finished and not current_given:
            state = "current"
            current_given = True
            since = times.get(keys[i - 1]) if i > 0 else None
        else:
            state = "todo"
        if state == "current":
            out.append(Step(key=k, state=state, since=since, late_after_min=domain.LATE_AFTER_MIN.get(k)))
        else:
            out.append(Step(key=k, state=state, note=note))
    return out


def stage_of(steps: Iterable[Step]) -> str | None:
    """The last stage reached."""
    done = [s.key for s in steps if s.state == "done"]
    return done[-1] if done else None


async def _received(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    rows = await session.execute(
        select(Report.incident_id, func.min(Report.received_at))
        .where(Report.incident_id.in_(ids))
        .group_by(Report.incident_id)
    )
    return {i: at for i, at in rows if i is not None and at is not None}


async def _first_times(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, tuple[Any, Any, Any]]:
    rows = await session.execute(
        select(
            Assignment.incident_id,
            func.min(Assignment.created_at),
            func.min(Assignment.en_route_at),
            func.min(Assignment.on_scene_at),
        )
        .where(Assignment.incident_id.in_(ids))
        .group_by(Assignment.incident_id)
    )
    return {i: (a, b, c) for i, a, b, c in rows}


async def _controlled(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, datetime]:
    rows = await session.execute(
        select(Sitrep.incident_id, func.min(Sitrep.at))
        .where(Sitrep.incident_id.in_(ids), Sitrep.situation == "controlled")
        .group_by(Sitrep.incident_id)
    )
    return {i: at for i, at in rows}


async def lines(session: AsyncSession, incidents: Sequence[Incident]) -> list[LifeLine]:
    """The report's line of each incident (a list or a screen), in three grouped reads."""
    ids = [i.id for i in incidents]
    if not ids:
        return []
    received = await _received(session, ids)
    first = await _first_times(session, ids)
    controlled = await _controlled(session, ids)
    out = []
    for inc in incidents:
        sent, route, scene = first.get(inc.id, (None, None, None))
        got = received.get(inc.id)
        times = {
            "received": min(got, inc.opened_at) if got else inc.opened_at,
            "dispatched": sent,
            "en_route": route,
            "on_scene": scene,
            "controlled": controlled.get(inc.id),
            "closed": inc.closed_at if is_closed(inc) else None,
        }
        closed = is_closed(inc)
        if closed and times["closed"] is None:
            times["closed"] = inc.updated_at
        steps = _chain(domain.LIFE, times, finished=closed)
        out.append(LifeLine(incident_id=inc.id, status=inc.status, stage=stage_of(steps), closed=closed, steps=steps))
    return out


def unit_line(a: Assignment, resource_kind: str | None, label: str | None, unit_name: str | None) -> UnitLine:
    keys = [k for k in domain.UNIT if k != "acknowledged" or a.shift_id is not None or a.acknowledged_at is not None]
    skipped = {f"{k}": v for k, v in (a.skipped or {}).items()}
    if "at_hospital" not in skipped and a.at_hospital_at is None and resource_kind not in domain.TRANSPORTING:
        keys.remove("at_hospital")
    times = {k: getattr(a, domain.UNIT_FIELDS[k]) for k in keys}
    sources = {k: v for k in keys if (v := (a.time_sources or {}).get(domain.UNIT_FIELDS[k]))}
    if a.cancelled_at is not None:
        done = [k for k in keys if times[k] is not None]
        steps = [Step(key=k, state="done", at=times[k], source=sources.get(k)) for k in done]
        steps.append(Step(key="cancelled", state="failed", at=a.cancelled_at))
    else:
        notes = {"on_scene": a.no_intervention_reason} if a.no_intervention_reason else None
        steps = _chain(keys, times, finished=a.status == "released", notes=notes, skipped=skipped, sources=sources)
    return UnitLine(
        assignment_id=a.id,
        kind=a.kind,
        label=label,
        resource_kind=resource_kind,
        unit_name=unit_name,
        status=a.status,
        steps=steps,
    )


async def units(session: AsyncSession, incident: Incident, only: uuid.UUID | None = None) -> list[UnitLine]:
    query = (
        select(Assignment, Resource.kind, Resource.label, Unit.name_ar)
        .outerjoin(Resource, Resource.id == Assignment.resource_id)
        .outerjoin(Unit, Unit.id == Resource.unit_id)
        .where(Assignment.incident_id == incident.id)
        .order_by(Assignment.created_at)
    )
    if only is not None:
        query = query.where(Assignment.id == only)
    rows = await session.execute(query)
    return [unit_line(a, kind, label, unit) for a, kind, label, unit in rows]


async def partners(session: AsyncSession, incident: Incident) -> list[PartnerLine]:
    parties = list(
        await session.scalars(
            select(Party).where(Party.incident_id == incident.id, Party.removed_at.is_(None)).order_by(Party.added_at)
        )
    )
    if not parties:
        return []
    calls: dict[uuid.UUID, list[Call]] = defaultdict(list)
    for c in await session.scalars(select(Call).where(Call.incident_id == incident.id).order_by(Call.at)):
        calls[c.party_id].append(c)
    out = []
    finished = is_closed(incident)
    for p in parties:
        mine = calls.get(p.id, [])
        answered = next((c for c in mine if c.result == "answered"), None)
        promise = next((c for c in mine if c.promised or c.eta_min is not None), None)
        times = {
            "informed": p.added_at,
            "called": answered.at if answered else None,
            "committed": promise.at if promise else None,
        }
        failed = {"called": mine[-1].result} if mine and answered is None else None
        notes = {"called": answered.official_name} if answered and answered.official_name else {}
        if promise is not None:
            notes["committed"] = (
                f"{promise.promised or ''}{' · ' if promise.promised and promise.eta_min is not None else ''}"
                f"{f'{promise.eta_min} min' if promise.eta_min is not None else ''}"
            )
        out.append(
            PartnerLine(
                party_id=p.id,
                body_name=p.body_name,
                official_role=p.official_role,
                steps=_chain(domain.PARTNER, times, finished=finished, notes=notes, failed=failed),
            )
        )
    return out


async def life(
    session: AsyncSession, incident: Incident, *, with_partners: bool, only_unit: uuid.UUID | None = None
) -> IncidentLife:
    (line,) = await lines(session, [incident])
    return IncidentLife(
        **line.model_dump(),
        units=await units(session, incident, only_unit),
        partners=await partners(session, incident) if with_partners else None,
    )


# ---------------------------------------------------------------- the stages log, exported in three formats

AR: dict[str, str] = {
    "received": "ورد البلاغ",
    "dispatched": "أُرسلت الوسائل",
    "en_route": "في الطريق",
    "on_scene": "على المكان",
    "controlled": "تحت السيطرة",
    "closed": "أُغلق",
    "ordered": "أمر التكليف",
    "acknowledged": "اطّلع الفريق",
    "left_scene": "غادر المكان",
    "at_hospital": "في المستشفى",
    "available": "متاح",
    "back_at_unit": "في الوحدة",
    "cancelled": "أُلغي",
    "informed": "أُبلغت",
    "called": "اتصال",
    "committed": "التزام",
}
SOURCES_AR = {"app": "تطبيق التدخل الميداني", "sms": "رسالة قصيرة", "room": "القاعة"}


def log_rows(data: IncidentLife) -> list[list[Any]]:
    """Every stage reached, its time, who it concerns, the stage, the note and who gave the time, by time."""
    rows: list[tuple[datetime, list[Any]]] = []

    def add(who: str, steps: list[Step]) -> None:
        for s in steps:
            if s.at is not None:
                rows.append((s.at, [s.at, who, AR.get(s.key, s.key), s.note or "", SOURCES_AR.get(s.source or "", "")]))

    add("البلاغ", data.steps)
    for u in data.units:
        add(u.label or u.kind, u.steps)
    for p in data.partners or []:
        add(p.body_name, p.steps)
    rows.sort(key=lambda r: r[0])
    return [r for _, r in rows]


LOG_HEAD = ["الوقت", "المعني", "المرحلة", "ملاحظة", "مصدر الوقت"]
