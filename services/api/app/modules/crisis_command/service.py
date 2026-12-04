"""Crisis management, first step (Yamen 2026-12-02).

* Activation: the head of the central room (the national operations manager, holding the key the system administrator
  grants) makes an intervention a national crisis, with the reference and date of the leadership's instructions. It
  ends by his hand or with the intervention: an activation counts only while its intervention is open.
* The committees' gate: when the system administrator turns on ``crisis.committee_gate``, a committee account writes
  nothing (levels, directives) until a national crisis is active; its permissions stay on the account and take effect
  by themselves at the activation. Off (the default), everything works as before.
* Incoming instructions: until then, the room agent writes down what a committee or a body ordered, with its source,
  who gave it, the channel, the time, the text and whether it was read back. Archived, never deleted.
"""

import uuid
from datetime import UTC, datetime

from fastapi import HTTPException, status
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import as_system
from app.core.security import Principal, Role
from app.modules.audit import service as audit
from app.modules.crisis import schemas as crisis_schemas
from app.modules.crisis import service as crisis_service
from app.modules.crisis.models import Axis, AxisIncident
from app.modules.crisis.models import Directive as AxisDirective
from app.modules.crisis_command import schemas
from app.modules.crisis_command.models import Activation, IncomingInstruction
from app.modules.ops.models import Directive, Incident
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service

COMMITTEE_ROLES = frozenset({Role.LOCAL_COMMITTEE, Role.CENTRAL_COMMITTEE})
ROOM_ROLES = frozenset({Role.OPERATOR, Role.OPS_MANAGER})


def _now() -> datetime:
    return datetime.now(UTC)


def is_head_of_central_room(principal: Principal) -> bool:
    return Role.OPS_MANAGER in principal.roles and principal.is_national


def activation_out(row: Activation, axis_number: str | None = None) -> schemas.CrisisActivationOut:
    return schemas.CrisisActivationOut(
        id=row.id,
        incident_id=row.incident_id,
        reference=row.reference,
        reference_date=row.reference_date,
        note=row.note,
        state=row.state,
        activated_by=row.activated_by_name or row.activated_by,
        activated_at=row.activated_at,
        ended_by=row.ended_by_name or row.ended_by,
        ended_at=row.ended_at,
        end_reason=row.end_reason,
        axis_id=row.axis_id,
        axis_number=axis_number,
    )


async def gate_on(session: AsyncSession) -> bool:
    return bool(await settings_service.get(session, settings_domain.CRISIS_COMMITTEE_GATE))


async def any_active(session: AsyncSession) -> bool:
    """Is a national crisis active anywhere? Self-audit item 2: the crisis axes answer. A national axis open is a
    national crisis; an activation recorded before its axis link (no axis) still counts while it is active on an open
    intervention. Read as the system: the gate is the same for every account, whatever axes its scope reads."""
    async with as_system(session):
        national = await session.scalar(select(Axis.id).where(Axis.scope == "national", Axis.status == "open").limit(1))
        if national is not None:
            return True
        found = await session.scalar(
            select(Activation.id)
            .join(Incident, Incident.id == Activation.incident_id)
            .where(Activation.state == "active", Activation.axis_id.is_(None), Incident.status == "open")
            .limit(1)
        )
    return found is not None


#: The kind of the national axis an activation opens, from the category of its intervention.
_KIND_OF = {"flood": "flood", "drowning": "flood", "chemical_leak": "technological", "landslide": "earthquake"}
NATIONAL_LEVEL = 3


async def _national_axis(
    session: AsyncSession, principal: Principal, incident: Incident, body: schemas.CrisisActivateIn
) -> Axis:
    """The national axis of the activation: the one named, or the axis of the intervention (a regional axis is
    escalated to national, nothing copied), or a new national axis with the intervention attached."""
    axis: Axis | None = None
    if body.axis_id is not None:
        axis = await session.get(Axis, body.axis_id, with_for_update=True)
        if axis is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "axis_not_found")
    else:
        axis = await session.scalar(
            select(Axis)
            .join(AxisIncident, AxisIncident.axis_id == Axis.id)
            .where(AxisIncident.incident_id == incident.id, AxisIncident.detached_at.is_(None), Axis.status == "open")
            .with_for_update(of=Axis)
        )
    if axis is not None:
        if axis.status != "open":
            raise HTTPException(status.HTTP_409_CONFLICT, "axis_closed")
        if axis.parent_id is not None:
            axis = await crisis_service.get_axis(session, axis.parent_id, lock=True)
        if axis.scope != "national":
            axis = await crisis_service.escalate(session, principal, axis, [], body.reference.strip())
        return axis
    codes = [incident.gouvernorat_code] if incident.gouvernorat_code else []
    return await crisis_service.open_axis(
        session,
        principal,
        crisis_schemas.AxisIn(
            name=f"أزمة وطنية: {body.reference.strip()}"[:200],
            kind=_KIND_OF.get(incident.category, "other"),
            level=NATIONAL_LEVEL,
            national=True,
            gouvernorats=codes,
            incident_ids=[incident.id],
        ),
    )


async def check_committee(session: AsyncSession, principal: Principal) -> None:
    """Refuse a committee's write while the gate is on and no national crisis is active (409 crisis_inactive).

    A room account (operator, operations manager) is never stopped here: it writes down what it was ordered."""
    if not principal.roles & COMMITTEE_ROLES or principal.roles & ROOM_ROLES:
        return
    if await gate_on(session) and not await any_active(session):
        raise HTTPException(status.HTTP_409_CONFLICT, "crisis_inactive")


async def _active_row(session: AsyncSession, incident_id: uuid.UUID, lock: bool = False) -> Activation | None:
    query = select(Activation).where(Activation.incident_id == incident_id, Activation.state == "active")
    if lock:
        query = query.with_for_update()
    return (await session.scalars(query)).first()


async def command_of(session: AsyncSession, principal: Principal, incident: Incident) -> schemas.CrisisCommandOut:
    rows = list(
        await session.scalars(
            select(Activation).where(Activation.incident_id == incident.id).order_by(Activation.activated_at.desc())
        )
    )
    active = next((r for r in rows if r.state == "active"), None) if incident.status == "open" else None
    wanted = {r.axis_id for r in rows if r.axis_id}
    numbers = {a.id: a.number for a in await session.scalars(select(Axis).where(Axis.id.in_(wanted)))} if wanted else {}
    return schemas.CrisisCommandOut(
        active=activation_out(active, numbers.get(active.axis_id) if active.axis_id else None) if active else None,
        history=[activation_out(r, numbers.get(r.axis_id) if r.axis_id else None) for r in rows],
        committee_gate=await gate_on(session),
        can_activate=is_head_of_central_room(principal),
    )


async def activate(
    session: AsyncSession, principal: Principal, incident: Incident, body: schemas.CrisisActivateIn
) -> Activation:
    if not is_head_of_central_room(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "head_of_central_room_only")
    if incident.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "incident_not_open")
    if await _active_row(session, incident.id, lock=True) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "crisis_already_active")
    axis = await _national_axis(session, principal, incident, body)
    row = Activation(
        axis_id=axis.id,
        incident_id=incident.id,
        reference=body.reference.strip(),
        reference_date=body.reference_date,
        note=(body.note or "").strip() or None,
        activated_by=audit.actor_of(principal),
        activated_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.command_activated",
        target=f"incident:{incident.id}",
        reason=row.reference,
        details={
            "activation_id": str(row.id),
            "reference_date": body.reference_date.isoformat(),
            "axis": axis.number,
        },
    )
    await session.refresh(row)
    return row


async def end(session: AsyncSession, principal: Principal, incident: Incident, reason: str) -> Activation:
    if not is_head_of_central_room(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "head_of_central_room_only")
    row = await _active_row(session, incident.id, lock=True)
    if row is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "crisis_not_active")
    now = _now()
    row.state, row.ended_at, row.end_reason, row.updated_at = "ended", now, reason.strip(), now
    row.ended_by, row.ended_by_name = audit.actor_of(principal), audit.name_of(principal)
    await session.flush()
    # Self-audit item 2: the national crisis is its axis. With no other national crisis on it, the axis closes with
    # the reason as its closing summary (its closing record and memory draft as for any axis).
    if row.axis_id is not None:
        others = await session.scalar(
            select(Activation.id).where(
                Activation.axis_id == row.axis_id, Activation.state == "active", Activation.id != row.id
            )
        )
        axis = await session.get(Axis, row.axis_id, with_for_update=True)
        if others is None and axis is not None and axis.status == "open":
            await crisis_service.close_axis(session, principal, axis, row.end_reason or reason.strip())
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.command_ended",
        target=f"incident:{incident.id}",
        reason=row.end_reason,
        details={"activation_id": str(row.id)},
    )
    return row


async def end_with_incident(session: AsyncSession, incident_id: uuid.UUID, who: str) -> None:
    """The intervention closes: its national crisis ends with it (in the closing transaction)."""
    row = await _active_row(session, incident_id, lock=True)
    if row is None:
        return
    now = _now()
    row.state, row.ended_at, row.ended_by, row.updated_at = "ended", now, who, now
    row.end_reason = "incident_closed"
    await session.flush()


# ---------------------------------------------------------------- incoming instructions


def instruction_out(row: IncomingInstruction) -> schemas.CrisisInstructionOut:
    return schemas.CrisisInstructionOut(
        id=row.id,
        incident_id=row.incident_id,
        gouvernorat_code=row.gouvernorat_code,
        source_kind=row.source_kind,
        source_name=row.source_name,
        given_by=row.given_by,
        channel=row.channel,
        received_at=row.received_at,
        body=row.body,
        read_back=row.read_back,
        state=row.state,
        archive_reason=row.archive_reason,
        recorded_by=row.recorded_by_name or row.recorded_by,
        created_at=row.created_at,
        updated_by=row.updated_by_name or row.updated_by,
        updated_at=row.updated_at,
        axis_id=row.axis_id,
        directive_id=row.directive_id,
        committee_directive_id=row.committee_directive_id,
    )


async def list_instructions(
    session: AsyncSession, incident: Incident, q: str | None, archived: bool
) -> list[IncomingInstruction]:
    query = select(IncomingInstruction).where(IncomingInstruction.incident_id == incident.id)
    if not archived:
        query = query.where(IncomingInstruction.state == "active")
    term = (q or "").strip()
    if term:
        like = f"%{term}%"
        query = query.where(
            or_(
                IncomingInstruction.body.ilike(like),
                IncomingInstruction.given_by.ilike(like),
                IncomingInstruction.source_name.ilike(like),
            )
        )
    return list(await session.scalars(query.order_by(IncomingInstruction.received_at.desc()).limit(500)))


async def _axis_of(session: AsyncSession, incident_id: uuid.UUID) -> uuid.UUID | None:
    """The crisis axis the intervention is attached to, if any (self-audit item 3)."""
    return await session.scalar(
        select(AxisIncident.axis_id).where(AxisIncident.incident_id == incident_id, AxisIncident.detached_at.is_(None))
    )


async def _check_links(session: AsyncSession, body: schemas.CrisisInstructionIn) -> None:
    """The directive written down exists in the register, and only one of them is named (self-audit item 3)."""
    if body.directive_id is not None and body.committee_directive_id is not None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "one_directive_only")
    if body.directive_id is not None and await session.get(AxisDirective, body.directive_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_directive")
    if body.committee_directive_id is not None and await session.get(Directive, body.committee_directive_id) is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_directive")


def _check_time(received_at: datetime) -> datetime:
    if received_at.tzinfo is None:
        received_at = received_at.replace(tzinfo=UTC)
    if received_at > _now():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "received_in_future")
    return received_at


async def add_instruction(
    session: AsyncSession, principal: Principal, incident: Incident, body: schemas.CrisisInstructionIn
) -> IncomingInstruction:
    if incident.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "incident_not_open")
    await _check_links(session, body)
    row = IncomingInstruction(
        axis_id=await _axis_of(session, incident.id),
        directive_id=body.directive_id,
        committee_directive_id=body.committee_directive_id,
        incident_id=incident.id,
        gouvernorat_code=incident.gouvernorat_code,
        source_kind=body.source_kind,
        source_name=(body.source_name or "").strip() or None,
        given_by=body.given_by.strip(),
        channel=body.channel,
        received_at=_check_time(body.received_at),
        body=body.body.strip(),
        read_back=body.read_back,
        recorded_by=audit.actor_of(principal),
        recorded_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.instruction_recorded",
        target=f"incident:{incident.id}",
        details={"instruction_id": str(row.id), "source_kind": row.source_kind, "channel": row.channel},
    )
    await session.refresh(row)
    return row


async def instruction_in_scope(
    session: AsyncSession, instruction_id: uuid.UUID, lock: bool = False
) -> IncomingInstruction:
    row = await session.get(IncomingInstruction, instruction_id, with_for_update=lock)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row


async def update_instruction(
    session: AsyncSession, principal: Principal, row: IncomingInstruction, body: schemas.CrisisInstructionIn
) -> IncomingInstruction:
    row.source_kind, row.source_name = body.source_kind, (body.source_name or "").strip() or None
    row.given_by, row.channel, row.received_at = body.given_by.strip(), body.channel, _check_time(body.received_at)
    row.body, row.read_back = body.body.strip(), body.read_back
    if {"directive_id", "committee_directive_id"} & body.model_fields_set:
        await _check_links(session, body)
        row.directive_id, row.committee_directive_id = body.directive_id, body.committee_directive_id
    row.updated_by, row.updated_by_name, row.updated_at = audit.actor_of(principal), audit.name_of(principal), _now()
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.instruction_updated",
        target=f"incident:{row.incident_id}",
        details={"instruction_id": str(row.id)},
    )
    await session.refresh(row)
    return row


async def archive_instruction(
    session: AsyncSession, principal: Principal, row: IncomingInstruction, reason: str
) -> IncomingInstruction:
    if row.state == "archived":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    row.state, row.archive_reason = "archived", reason.strip()
    row.updated_by, row.updated_by_name, row.updated_at = audit.actor_of(principal), audit.name_of(principal), _now()
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.instruction_archived",
        target=f"incident:{row.incident_id}",
        reason=row.archive_reason,
        details={"instruction_id": str(row.id)},
    )
    await session.refresh(row)
    return row


_SOURCES = {
    "local_committee": "اللجنة المحلية",
    "regional_committee": "اللجنة الجهوية",
    "central_committee": "اللجنة الوطنية",
    "governor": "الوالي",
    "minister": "الوزير",
    "body": "جهة شريكة",
    "other": "أخرى",
}
_CHANNELS = {"phone": "الهاتف", "radio": "اللاسلكي", "fax": "الفاكس", "message": "مراسلة", "in_person": "مباشرة"}


def instructions_book(rows: list[IncomingInstruction]) -> table_export.Book:
    head = ["الساعة", "المصدر", "الجهة", "من أعطاها", "الوسيلة", "النص", "أُعيدت قراءتها", "دوّنها", "الحالة"]
    return table_export.single(
        "التعليمات الواردة",
        head,
        [
            [
                r.received_at,
                _SOURCES.get(r.source_kind, r.source_kind),
                r.source_name or "",
                r.given_by,
                _CHANNELS.get(r.channel, r.channel),
                r.body,
                "نعم" if r.read_back else "لا",
                r.recorded_by_name or r.recorded_by,
                "مؤرشفة" if r.state == "archived" else "سارية",
            ]
            for r in rows
        ],
    )
