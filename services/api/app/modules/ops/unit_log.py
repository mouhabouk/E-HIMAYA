"""The activity log of a unit (OS12, ICS-214 style; Yamen 2026-11-17, additions/31-unit-log).

One sheet per unit and intervention: who was there (the leader and the crew of each vehicle, with their rank), which
vehicles and what they used, and what happened hour by hour. Integration first (Yamen's standing rule): nothing of the
mission is entered or copied a second time. The sheet is read where each fact already is:

* the vehicles' steps from the mission record (``ops.assignment`` times, corrected by the room in ``record``);
* the mission's timeline (``ops.timeline_event`` of the unit's assignments): the situation reports, the toll, the
  alerts, the transports, the room's notes and corrections;
* the team's written notes and media (``ops.field_attachment``);
* the crew check of the danger zone (``par.event``, OS7) when the incident had one;
* the crew of each shift (``ops.shift``, ``ops.field_agent``) and the rank of the register (``inv.agent``);
* what the vehicles used (the record's consumables and kit).

What is new is kept in ``ops.unit_log``/``ops.unit_log_line``: the lines the leader adds from the staff app (what the
system could not know: a hose replaced, a break, a relief), a correction under an automatic line (the automatic line
is never removed), the room's reminder, and the leader's confirmation. The confirmation freezes the sheet (its JSON
and SHA-256 digest); anything the leader adds after it is a dated addendum.
"""

import hashlib
import json
import re
import uuid
from dataclasses import dataclass
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

import structlog
from fastapi import HTTPException, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.inventory.kit_accounting import RECORD_AR
from app.modules.inventory.models import Agent as RegisterAgent
from app.modules.inventory.models import KitItem
from app.modules.notify import outbox
from app.modules.ops import mission_sheet
from app.modules.ops.models import (
    Assignment,
    FieldAgent,
    FieldAttachment,
    Incident,
    Resource,
    Shift,
    StaffDevice,
    TimelineEvent,
    Unit,
    UnitLog,
    UnitLogLine,
)
from app.modules.ops.record import EDIT_WINDOW, FUTURE_SKEW

log = structlog.get_logger()

TUNIS = mission_sheet.TUNIS
#: The kinds of line the leader picks (no typing for the common ones, design-system R4).
LineKind = Literal["water_fuel", "crew_change", "injury", "equipment", "coordination", "rest", "other", "correction"]
LINE_KINDS: dict[str, str] = {
    "water_fuel": "تزوّد بالماء أو الوقود",
    "crew_change": "تبديل أو تعويض عون",
    "injury": "إصابة عون",
    "equipment": "عطب أو تجهيز تالف",
    "coordination": "تنسيق مع جهة أخرى",
    "rest": "استراحة الفريق",
    "other": "أخرى",
    "correction": "تصحيح",
}
#: A kind whose line must say what happened in words.
TEXT_REQUIRED = frozenset({"other", "correction"})
Source = Literal["vehicle", "mission", "sitrep", "par", "leader"]
SOURCES: dict[str, str] = {
    "vehicle": "حالة الآلية",
    "mission": "سجل المهمة",
    "sitrep": "تقرير الوضع",
    "par": "نداء الحضور",
    "leader": "أضافه القائد",
}
#: The steps of a vehicle, in order, with their line.
STEPS: tuple[tuple[str, str], ...] = (
    ("created_at", "أمر المهمة"),
    ("acknowledged_at", "اطّلع القائد على المهمة"),
    ("en_route_at", "في الطريق"),
    ("on_scene_at", "في المكان"),
    ("left_scene_at", "غادرت المكان"),
    ("at_hospital_at", "في المستشفى"),
    ("released_at", "أُخلي سبيلها"),
    ("available_at", "متاحة في طريق العودة"),
    ("back_at_unit_at", "عادت إلى الوحدة"),
    ("cancelled_at", "أُلغي التكليف"),
)
#: Timeline kinds the sheet does not read again: the vehicle's steps come from its times, the written notes from the
#: attachments.
SKIP_TIMELINE = frozenset(
    {"assignment_status", "mission_step", "assignment_created", "crew_ack", "field_attachment", "assignment_target"}
)
FUNCTION = {"leader": "رئيس الفريق", "agent": "عون", "driver": "سائق"}
SEVERITY = {1: "خفيفة", 2: "متوسطة", 3: "خطيرة", 4: "خطيرة جدا"}
BACKUP = {
    "fire_engine": "شاحنة إطفاء",
    "ambulance": "سيارة إسعاف",
    "extrication": "عدة إخراج",
    "ladder": "سلم",
    "water_tanker": "صهريج ماء",
    "hazmat": "مواد خطرة",
    "police": "أمن",
    "heavy_equipment": "آلية ثقيلة",
    "boat": "زورق إنقاذ",
    "divers": "غطاسون",
    "water_bomber": "طائرة إطفاء",
    "helicopter": "مروحية",
}
DANGER = {
    "fire_spread": "امتداد النار",
    "collapse": "خطر انهيار",
    "gas": "غاز",
    "electricity": "كهرباء",
    "violence": "اعتداء",
    "traffic": "حركة المرور",
}
TRIAGE = {"red": "أحمر", "yellow": "أصفر", "green": "أخضر", "black": "أسود"}
COUNTER = {
    "injured_light": "مصاب خفيف",
    "injured_serious": "مصاب بليغ",
    "deceased": "وفاة",
    "rescued": "إنقاذ",
    "trapped": "محاصر",
}
NATURE = {"confirmed": "الطبيعة كما بُلّغ عنها", "different": "طبيعة مختلفة"}
REMIND_EVERY = timedelta(minutes=10)
#: The loop reminds the leader once, this long after the unit's last vehicle ended its mission.
REMIND_AFTER = timedelta(hours=2)
#: A drawn signature: the path of the strokes, nothing else.
SIGNATURE = r"^[MLQCZmlqcz0-9 .,\-]{8,20000}$"
REMIND_TITLE = {"ar": "سجل نشاط الوحدة", "fr": "Journal d'activité de l'unité", "en": "Unit activity log"}
REMIND_BODY = {
    "ar": "راجِع سجل نشاط وحدتك وأكّده",
    "fr": "Vérifiez et confirmez le journal de votre unité",
    "en": "Review and confirm your unit's log",
}

Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
About = Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=80)]


# ---------------------------------------------------------------- schemas


class Person(BaseModel):
    name: str
    rank: str | None = None
    function: str | None = None
    vehicle: str | None = None
    since: datetime | None = None
    until: datetime | None = None


class Vehicle(BaseModel):
    assignment_id: uuid.UUID
    label: str
    kind: str
    kind_label: str
    status: str
    since: datetime
    until: datetime | None = None
    distance_km: int | None = None
    used: list[str] = Field(default_factory=list)


class Line(BaseModel):
    key: str
    at: datetime
    source: Source
    text: str
    kind: str | None = None
    corrects: str | None = None
    about: list[str] = Field(default_factory=list)
    author: str | None = None
    after_confirm: bool = False


class Confirmation(BaseModel):
    at: datetime
    by_name: str | None
    digest: str
    signature: str | None


class Summary(BaseModel):
    incident_id: uuid.UUID
    incident_title: str
    unit_id: uuid.UUID
    unit: str
    leader: str | None
    vehicles: list[str]
    people: int
    lines: int
    state: Literal["draft", "review", "confirmed"]
    since: datetime
    until: datetime | None
    confirmed_at: datetime | None
    reminded_at: datetime | None
    #: The first assignment of the unit (the staff app opens the sheet from a mission), and all of them (the room's
    #: mission page shows the sheet beside each of the unit's vehicles).
    assignment_id: uuid.UUID
    assignment_ids: list[uuid.UUID]


class Sheet(BaseModel):
    incident_id: uuid.UUID
    incident_title: str
    incident_number: str
    place: str | None
    axis_id: uuid.UUID | None
    axis_name: str | None
    unit_id: uuid.UUID
    unit: str
    leader: str | None
    since: datetime
    until: datetime | None
    people: list[Person]
    vehicles: list[Vehicle]
    lines: list[Line]
    state: Literal["draft", "review", "confirmed"]
    confirmation: Confirmation | None = None
    reminded_at: datetime | None = None
    #: Addenda: what the leader added after the confirmation (the frozen sheet does not change).
    addenda: list[Line] = Field(default_factory=list)
    #: For the staff app: may this leader add a line, and confirm.
    can_add: bool = False
    can_confirm: bool = False


class LineIn(BaseModel):
    client_id: uuid.UUID
    device_at: datetime | None = None
    at: datetime
    kind: LineKind
    text: Text500 | None = None
    about: list[About] = Field(default_factory=list, max_length=8)
    corrects: Annotated[str, StringConstraints(max_length=80)] | None = None


class ConfirmIn(BaseModel):
    client_id: uuid.UUID
    device_at: datetime | None = None
    #: «I certify this log is true and complete to my knowledge».
    statement: Literal[True]
    signature: Annotated[str, StringConstraints(pattern=SIGNATURE)]


# ---------------------------------------------------------------- reading the mission


@dataclass
class Gathered:
    incident: Incident
    unit: Unit
    assignments: list[Assignment]
    resources: dict[uuid.UUID, Resource]
    shifts: dict[uuid.UUID, Shift]
    row: UnitLog | None
    leader_subject: str | None
    subjects: set[str]


def _end(a: Assignment) -> datetime | None:
    """When the vehicle's part ended: back at the unit, else free on the way, else released or cancelled."""
    return a.back_at_unit_at or a.available_at or a.released_at or a.cancelled_at


def _ended(a: Assignment) -> bool:
    return a.status in ("released", "cancelled")


def _fmt(n: float) -> str:
    return str(int(n)) if float(n).is_integer() else f"{n:g}"


async def gather(session: AsyncSession, incident_id: uuid.UUID, unit_id: uuid.UUID) -> Gathered:
    incident = await session.get(Incident, incident_id)
    unit = await session.get(Unit, unit_id)
    if incident is None or unit is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    found = (
        await session.execute(
            select(Assignment, Resource)
            .join(Resource, Resource.id == Assignment.resource_id)
            .where(Assignment.incident_id == incident_id, Resource.unit_id == unit_id)
            .order_by(Assignment.created_at, Assignment.id)
        )
    ).all()
    # A cancelled order before departure is not activity of the unit.
    rows = [(a, r) for a, r in found if not (a.status == "cancelled" and a.en_route_at is None)]
    if not rows:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "unit_log_not_found")
    assignments = [a for a, _ in rows]
    resources = {r.id: r for _, r in rows}
    shift_ids = {a.shift_id for a in assignments if a.shift_id is not None}
    shifts = {s.id: s for s in await session.scalars(select(Shift).where(Shift.id.in_(shift_ids)))} if shift_ids else {}
    leader = next((shifts[a.shift_id].subject for a in assignments if a.shift_id in shifts), None)
    row = await session.scalar(select(UnitLog).where(UnitLog.incident_id == incident_id, UnitLog.unit_id == unit_id))
    return Gathered(incident, unit, assignments, resources, shifts, row, leader, {s.subject for s in shifts.values()})


async def units_of(session: AsyncSession, incident_id: uuid.UUID) -> list[uuid.UUID]:
    """The units that sent a vehicle to the intervention, in the order of their first order."""
    rows = await session.execute(
        select(Resource.unit_id, Assignment.created_at, Assignment.status, Assignment.en_route_at)
        .join(Resource, Resource.id == Assignment.resource_id)
        .where(Assignment.incident_id == incident_id)
        .order_by(Assignment.created_at)
    )
    return list(dict.fromkeys(u for u, _, st, er in rows if not (st == "cancelled" and er is None)))


async def _people(session: AsyncSession, g: Gathered) -> list[Person]:
    agent_ids = {i for s in g.shifts.values() for i in (s.crew_agent_ids or [])}
    agents = (
        {a.id: a for a in await session.scalars(select(FieldAgent).where(FieldAgent.id.in_(agent_ids)))}
        if agent_ids
        else {}
    )
    matricules = {a.matricule for a in agents.values()}
    ranks = (
        dict((await session.execute(select(RegisterAgent.matricule, RegisterAgent.rank).where(
            RegisterAgent.matricule.in_(matricules)))).all())
        if matricules
        else {}
    )  # fmt: skip
    out: list[Person] = []
    seen: set[str] = set()

    def add(p: Person) -> None:
        key = re.sub(r"\s+", " ", p.name).strip()
        if key and key not in seen:
            seen.add(key)
            out.append(p)

    for a in g.assignments:
        shift = g.shifts.get(a.shift_id) if a.shift_id else None
        if shift is None:
            continue
        label = g.resources[a.resource_id].label if a.resource_id else None
        since, until = a.created_at, _end(a)
        if shift.leader_name:
            add(Person(name=shift.leader_name, function=FUNCTION["leader"], vehicle=label, since=since, until=until))
        named = [agents[i] for i in (shift.crew_agent_ids or []) if i in agents]
        for agent in named:
            add(Person(name=agent.name, rank=ranks.get(agent.matricule), function=FUNCTION.get(agent.function),
                       vehicle=label, since=since, until=until))  # fmt: skip
        if not named and shift.crew_names:
            for name in re.split(r"[،,;\n]+", shift.crew_names):
                if name.strip():
                    add(Person(name=name.strip(), function=FUNCTION["agent"], vehicle=label, since=since, until=until))
    return out


async def _vehicles(session: AsyncSession, g: Gathered) -> list[Vehicle]:
    keys = {k for a in g.assignments for k in (a.kit_used or {})}
    items = {i.key: i for i in await session.scalars(select(KitItem).where(KitItem.key.in_(keys)))} if keys else {}
    out = []
    for a in g.assignments:
        r = g.resources[a.resource_id] if a.resource_id else None
        if r is None:
            continue
        used = [f"{RECORD_AR.get(k, k)}: {_fmt(v)}" for k, v in (a.consumables or {}).items()]
        for k, q in (a.kit_used or {}).items():
            item = items.get(k)
            used.append(f"{(item.name or {}).get('ar', k) if item else k}: {q}")
        out.append(
            Vehicle(
                assignment_id=a.id,
                label=r.label,
                kind=r.kind,
                kind_label=mission_sheet.RESOURCE.get(r.kind, r.kind),
                status=a.status,
                since=a.created_at,
                until=_end(a),
                distance_km=(a.odo_end_km - a.odo_start_km)
                if a.odo_start_km is not None and a.odo_end_km is not None
                else None,
                used=used,
            )
        )
    return out


def _timeline_text(kind: str, p: dict[str, Any]) -> tuple[Source, str] | None:
    """The line of a timeline event of the mission, in Arabic (the dashboard reads the same events with its own
    labels)."""
    if kind == "field_report":
        first = "تقرير الوضع الأول" if p.get("report") == "first" else "تحيين تقرير الوضع"
        parts = [first]
        if p.get("severity"):
            parts.append(f"الخطورة {p['severity']} ({SEVERITY.get(p['severity'], '')})")
        if p.get("backup_needed"):
            kinds = "، ".join(BACKUP.get(k, k) for k in p.get("backup_kinds") or [])
            parts.append(f"طلب تعزيز{': ' + kinds if kinds else ''}")
        if p.get("crew_danger"):
            parts.append("خطر على الأعوان")
        return "sitrep", "، ".join(parts)
    if kind == "detailed_report":
        return "sitrep", "التقرير المفصّل حسب القالب"
    if kind == "crew_report":
        return "sitrep", "تقرير التدخّل المكتوب"
    if kind == "crew_toll":
        return "sitrep", "الحصيلة والأضرار"
    if kind == "casualties":
        counts = "، ".join(f"{COUNTER[k]} {v:+d}" for k, v in p.items() if k in COUNTER and v)
        return "sitrep", f"تحيين الحصيلة{': ' + counts if counts else ''}"
    if kind == "transport":
        triage = TRIAGE.get(p.get("triage", ""), p.get("triage", ""))
        return "mission", f"نقل مصاب ({triage}) إلى {p.get('hospital') or '—'}"
    if kind == "crew_alert":
        items = "، ".join(DANGER.get(i, BACKUP.get(i, i)) for i in p.get("items") or [])
        what = "إنذار خطر" if p.get("alert") == "danger" else "طلب عاجل"
        return "mission", f"{what}{': ' + items if items else ''}"
    if kind == "crew_alert_seen":
        return "mission", "اطّلعت القاعة على الإنذار"
    if kind == "crew_nature":
        return "mission", NATURE.get(p.get("nature", ""), "تأكيد طبيعة الحادث")
    if kind == "crew_skip":
        return "mission", "تجاوز مرحلة من مراحل المهمة"
    if kind == "crew_no_intervention":
        return "mission", "انتهت المهمة دون تدخّل"
    if kind == "crew_call_card":
        return "mission", "بطاقة الاستقبال من الميدان"
    if kind == "team_record":
        return "mission", "سجّل الفريق الطاقم والموارد المستعملة"
    if kind == "record_saved":
        reason = p.get("reason")
        return "mission", f"أتمّت القاعة سجل المهمة أو صحّحته{': ' + reason if reason else ''}"
    if kind == "note":
        return "mission", f"ملاحظة القاعة: {p.get('text') or ''}".strip()
    if kind == "hospital_chosen":
        return "mission", f"المستشفى المختار: {p.get('name') or ''}".strip()
    return None


async def _lines(session: AsyncSession, g: Gathered) -> list[Line]:
    by_id = {a.id: a for a in g.assignments}
    ids = [str(a.id) for a in g.assignments]
    out: list[Line] = []
    for a in g.assignments:
        label = g.resources[a.resource_id].label if a.resource_id else "—"
        for field, name in STEPS:
            at = getattr(a, field)
            if at is None:
                continue
            if field == "created_at":
                text_ = f"{name}: {label}" + (f" ({a.order})" if a.order else "")
                out.append(Line(key=f"v:{a.id}:{field}", at=at, source="mission", text=text_))
            else:
                out.append(Line(key=f"v:{a.id}:{field}", at=at, source="vehicle", text=f"{label} «{name}»"))
    events = await session.scalars(
        select(TimelineEvent).where(
            TimelineEvent.incident_id == g.incident.id,
            TimelineEvent.payload["assignment_id"].astext.in_(ids),
            TimelineEvent.kind.not_in(SKIP_TIMELINE),
        )
    )
    for e in events:
        found = _timeline_text(e.kind, e.payload or {})
        if found is None:
            continue
        source, text_ = found
        of = by_id.get(uuid.UUID(e.payload["assignment_id"]))
        named = g.resources[of.resource_id].label if of and of.resource_id else None
        shown = f"{named}: {text_}" if named and len(g.assignments) > 1 else text_
        out.append(Line(key=f"t:{e.id}", at=e.at, source=source, text=shown, author=e.actor))
    attachments = await session.scalars(select(FieldAttachment).where(FieldAttachment.assignment_id.in_(list(by_id))))
    for f in attachments:
        if f.kind == "text" and f.body:
            line = f"ملاحظة الفريق: {f.body.strip()[:400]}"
        elif f.kind == "photo":
            line = "صورة من المكان"
        elif f.kind == "voice":
            line = f"رسالة صوتية ({int(f.duration_s or 0)} ث)"
        else:
            continue
        out.append(Line(key=f"a:{f.id}", at=f.device_at or f.created_at, source="mission", text=line,
                        author=f.created_by_name))  # fmt: skip
    # OS7: the crew check of the danger zone, for the unit's teams (the module may be off: its table may be empty).
    par = await session.execute(
        text(
            "SELECT e.id, e.at, e.text, e.by_name FROM par.event e JOIN par.team t ON t.id = e.team_id "
            "WHERE t.assignment_id = ANY(:ids) ORDER BY e.at"
        ),
        {"ids": list(by_id)},
    )
    for pid, at, line, by in par:
        out.append(Line(key=f"p:{pid}", at=at, source="par", text=line, author=by))
    if g.row is not None:
        added = await session.scalars(select(UnitLogLine).where(UnitLogLine.log_id == g.row.id))
        for x in added:
            out.append(_leader_line(x))
    out.sort(key=lambda x: (x.at, x.key))
    return out


def _leader_line(x: UnitLogLine) -> Line:
    head = LINE_KINDS.get(x.kind, x.kind)
    body = (x.text or "").strip()
    return Line(
        key=f"l:{x.id}",
        at=x.at,
        source="leader",
        text=f"{head}: {body}" if body else head,
        kind=x.kind,
        corrects=x.corrects,
        about=list(x.about or []),
        author=x.author_name,
        after_confirm=x.after_confirm,
    )


async def _axis(session: AsyncSession, incident_id: uuid.UUID) -> tuple[uuid.UUID | None, str | None]:
    found = (
        await session.execute(
            text(
                "SELECT a.id, a.name FROM crisis.axis_incident ai JOIN crisis.axis a ON a.id = ai.axis_id "
                "WHERE ai.incident_id = :i AND ai.detached_at IS NULL ORDER BY ai.attached_at DESC LIMIT 1"
            ),
            {"i": incident_id},
        )
    ).first()
    return (found[0], found[1]) if found else (None, None)


def _title(incident: Incident) -> str:
    kind = mission_sheet.CLASSIFICATION.get(incident.classification or "") or mission_sheet.CATEGORY.get(
        incident.category, incident.category
    )
    return incident.title or kind


def state_of(g: Gathered) -> Literal["draft", "review", "confirmed"]:
    if g.row is not None and g.row.confirmed_at is not None:
        return "confirmed"
    return "review" if all(_ended(a) for a in g.assignments) else "draft"


def _period(g: Gathered) -> tuple[datetime, datetime | None]:
    since = min(a.created_at for a in g.assignments)
    ends = [_end(a) for a in g.assignments]
    return since, (max(e for e in ends if e is not None) if all(e is not None for e in ends) else None)


async def sheet(session: AsyncSession, g: Gathered, subject: str | None = None) -> Sheet:
    """The sheet as the room or the leader reads it: live until the confirmation, the frozen copy after it."""
    state = state_of(g)
    if state == "confirmed" and g.row is not None and g.row.snapshot is not None:
        frozen = Sheet.model_validate({**g.row.snapshot, "state": "confirmed"})
        addenda = []
        if g.row is not None:
            rows = await session.scalars(
                select(UnitLogLine)
                .where(UnitLogLine.log_id == g.row.id, UnitLogLine.after_confirm.is_(True))
                .order_by(UnitLogLine.at)
            )
            addenda = [_leader_line(x) for x in rows]
        frozen.state = "confirmed"
        frozen.confirmation = Confirmation(
            at=g.row.confirmed_at,
            by_name=g.row.confirmed_by_name,
            digest=g.row.digest or "",
            signature=g.row.signature,
        )
        frozen.reminded_at = g.row.reminded_at
        frozen.addenda = addenda
        frozen.can_add = subject is not None and subject in g.subjects and _in_window(g)
        frozen.can_confirm = False
        return frozen
    since, until = _period(g)
    axis_id, axis_name = await _axis(session, g.incident.id)
    lines = [x for x in await _lines(session, g) if not x.after_confirm]
    return Sheet(
        incident_id=g.incident.id,
        incident_title=_title(g.incident),
        incident_number=str(g.incident.id)[:8].upper(),
        place=await _place(session, g.incident),
        axis_id=axis_id,
        axis_name=axis_name,
        unit_id=g.unit.id,
        unit=g.unit.name_ar,
        leader=next((g.shifts[a.shift_id].leader_name for a in g.assignments if a.shift_id in g.shifts), None),
        since=since,
        until=until,
        people=await _people(session, g),
        vehicles=await _vehicles(session, g),
        lines=lines,
        state=state,
        reminded_at=g.row.reminded_at if g.row else None,
        can_add=subject is not None and subject in g.subjects and _in_window(g),
        can_confirm=subject is not None and subject == g.leader_subject and state == "review" and _in_window(g),
    )


async def _place(session: AsyncSession, incident: Incident) -> str | None:
    found = (
        await session.execute(
            text(
                "SELECT d.name_ar, g.name_ar FROM ops.incident i "
                "LEFT JOIN geo.delegation d ON d.id = i.delegation_id "
                "LEFT JOIN geo.gouvernorat g ON g.code = i.gouvernorat_code WHERE i.id = :i"
            ),
            {"i": incident.id},
        )
    ).first()
    if found is None:
        return None
    parts = [p for p in found if p]
    return "، ".join(parts) or None


def _in_window(g: Gathered) -> bool:
    _, until = _period(g)
    return until is None or datetime.now(UTC) - until <= EDIT_WINDOW


async def summary(session: AsyncSession, g: Gathered) -> Summary:
    since, until = _period(g)
    people = await _people(session, g) if g.row is None or g.row.snapshot is None else g.row.snapshot["people"]
    lines = len(await _lines(session, g)) if g.row is None or g.row.snapshot is None else len(g.row.snapshot["lines"])
    return Summary(
        incident_id=g.incident.id,
        incident_title=_title(g.incident),
        unit_id=g.unit.id,
        unit=g.unit.name_ar,
        leader=next((g.shifts[a.shift_id].leader_name for a in g.assignments if a.shift_id in g.shifts), None),
        vehicles=[g.resources[a.resource_id].label for a in g.assignments if a.resource_id],
        people=len(people),
        lines=lines,
        state=state_of(g),
        since=since,
        until=until,
        confirmed_at=g.row.confirmed_at if g.row else None,
        reminded_at=g.row.reminded_at if g.row else None,
        assignment_id=g.assignments[0].id,
        assignment_ids=[a.id for a in g.assignments],
    )


# ---------------------------------------------------------------- the leader's writes


async def _row(session: AsyncSession, g: Gathered) -> UnitLog:
    if g.row is None:
        await session.execute(
            text(
                "INSERT INTO ops.unit_log (incident_id, unit_id) VALUES (:i, :u) "
                "ON CONFLICT (incident_id, unit_id) DO NOTHING"
            ),
            {"i": g.incident.id, "u": g.unit.id},
        )
        g.row = await session.scalar(
            select(UnitLog).where(UnitLog.incident_id == g.incident.id, UnitLog.unit_id == g.unit.id).with_for_update()
        )
    assert g.row is not None
    return g.row


async def of_assignment(session: AsyncSession, principal: Principal, assignment_id: uuid.UUID) -> Gathered:
    """The sheet of the unit of a mission, for one of the leaders whose shift held one of the unit's vehicles on it."""
    assignment = await session.get(Assignment, assignment_id)
    if assignment is None or assignment.resource_id is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    resource = await session.get(Resource, assignment.resource_id)
    if resource is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    g = await gather(session, assignment.incident_id, resource.unit_id)
    if principal.subject not in g.subjects:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return g


async def add_line(session: AsyncSession, principal: Principal, g: Gathered, body: LineIn) -> bool:
    """A line of the leader; ``False`` when the phone sent it already."""
    if await session.scalar(select(UnitLogLine.id).where(UnitLogLine.client_id == body.client_id)) is not None:
        return False
    if not _in_window(g):
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_closed")
    since, until = _period(g)
    now = datetime.now(UTC)
    if body.at.tzinfo is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "time_without_zone")
    if body.at < since or body.at > (until or now) + FUTURE_SKEW:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "line_out_of_period")
    if body.kind in TEXT_REQUIRED and not (body.text or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "line_text_required")
    if body.kind == "correction":
        if body.corrects is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "correction_target_required")
        keys = {x.key for x in await _lines(session, g) if x.source != "leader"}
        if body.corrects not in keys:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "correction_target_unknown")
    elif body.corrects is not None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "correction_target_unexpected")
    row = await _row(session, g)
    session.add(
        UnitLogLine(
            log_id=row.id,
            client_id=body.client_id,
            at=body.at,
            kind=body.kind,
            text=(body.text or "").strip() or None,
            about=list(dict.fromkeys(body.about)),
            corrects=body.corrects,
            after_confirm=row.confirmed_at is not None,
            author=principal.subject,
            author_name=audit.name_of(principal),
        )
    )
    await session.flush()
    return True


def digest_of(snapshot: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(snapshot, ensure_ascii=False, sort_keys=True).encode()).hexdigest()


async def confirm(
    session: AsyncSession, principal: Principal, g: Gathered, body: ConfirmIn, device: StaffDevice
) -> bool:
    """The leader confirms: the sheet is frozen with its digest. ``False`` when it was confirmed already by this
    same write."""
    if g.row is not None and g.row.confirmed_at is not None:
        if g.row.confirmed_by == principal.subject:
            return False
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_confirmed")
    if principal.subject != g.leader_subject:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "unit_log_leader_only")
    if state_of(g) != "review":
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_mission_open")
    if not _in_window(g):
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_closed")
    current = await sheet(session, g)
    snapshot = current.model_dump(
        mode="json", exclude={"state", "confirmation", "reminded_at", "addenda", "can_add", "can_confirm"}
    )
    row = await _row(session, g)
    row.confirmed_at = datetime.now(UTC)
    row.confirmed_by = principal.subject
    row.confirmed_by_name = audit.name_of(principal)
    row.device_id = device.id
    row.signature = body.signature
    row.snapshot = snapshot
    row.digest = digest_of(snapshot)
    await session.flush()
    return True


async def remind(session: AsyncSession, g: Gathered, by_name: str | None) -> bool:
    """Ring the leader's phone: «review and confirm your unit's log». ``False`` when there is no phone to ring."""
    if state_of(g) == "confirmed":
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_confirmed")
    row = await _row(session, g)
    now = datetime.now(UTC)
    if row.reminded_at is not None and now - row.reminded_at < REMIND_EVERY:
        raise HTTPException(status.HTTP_429_TOO_MANY_REQUESTS, "unit_log_reminded_recently")
    first = next((a for a in g.assignments if a.shift_id in g.shifts), None)
    if first is None or first.shift_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "unit_log_no_leader")
    device = await session.get(StaffDevice, g.shifts[first.shift_id].device_id)
    row.reminded_at, row.reminded_by_name = now, by_name
    if device is None or device.revoked_at is not None or not device.push_token:
        await session.flush()
        return False
    outbox.staff_push(
        session,
        device.push_token,
        device.platform,
        "unit_log",
        {"assignment_id": str(first.id)},
        title=REMIND_TITLE,
        body=REMIND_BODY,
    )
    await session.flush()
    return True


async def send_reminders(session: AsyncSession, now: datetime | None = None) -> int:
    """The loop's pass: the units of interventions attached to an axis whose last vehicle ended its mission more than
    two hours ago, unconfirmed and never reminded, within the week the leader may still confirm."""
    now = now or datetime.now(UTC)
    rows = await session.execute(
        text(
            """
            SELECT a.incident_id, r.unit_id
              FROM ops.assignment a
              JOIN ops.resource r ON r.id = a.resource_id
              JOIN crisis.axis_incident ai ON ai.incident_id = a.incident_id AND ai.detached_at IS NULL
              LEFT JOIN ops.unit_log l ON l.incident_id = a.incident_id AND l.unit_id = r.unit_id
             WHERE a.shift_id IS NOT NULL AND l.reminded_at IS NULL AND l.confirmed_at IS NULL
             GROUP BY a.incident_id, r.unit_id
            HAVING bool_and(a.status IN ('released', 'cancelled'))
               AND max(coalesce(a.back_at_unit_at, a.available_at, a.released_at, a.cancelled_at))
                   BETWEEN :oldest AND :latest
            """
        ),
        {"oldest": now - EDIT_WINDOW, "latest": now - REMIND_AFTER},
    )
    sent = 0
    for incident_id, unit_id in rows.all():
        try:
            g = await gather(session, incident_id, unit_id)
            if state_of(g) == "review" and await remind(session, g, None):
                sent += 1
        except HTTPException:
            continue
    return sent


async def reminders_forever(sessionmaker: Any, interval_s: float = 600) -> None:
    """Worker loop ``unit-log-reminders``: once per unit and intervention of an axis, two hours after the end."""
    import asyncio

    while True:
        try:
            async with sessionmaker() as session, session.begin():
                sent = await send_reminders(session)
            if sent:
                log.info("unit_log.reminders_sent", count=sent)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("unit_log.reminders_failed")
        await asyncio.sleep(interval_s)
