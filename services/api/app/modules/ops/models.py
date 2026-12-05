import enum
import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import (
    BigInteger,
    Boolean,
    Date,
    DateTime,
    Enum,
    Float,
    ForeignKey,
    Integer,
    Numeric,
    SmallInteger,
    Text,
    func,
)
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.db import Base


class OpLevel(enum.StrEnum):
    NORMAL = "normal"
    CRISIS = "crisis"
    DISASTER = "disaster"


class Incident(Base):
    __tablename__ = "incident"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    category: Mapped[str] = mapped_column(Text)
    severity: Mapped[int | None] = mapped_column(SmallInteger)
    centroid: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    area: Mapped[object | None] = mapped_column(Geography("POLYGON", srid=4326))
    # Lead gouvernorat (phase 9 §5.1): fixed at creation, changed only by an audited transfer.
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    delegation_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("geo.delegation.id"))
    op_level: Mapped[OpLevel] = mapped_column(
        Enum(OpLevel, name="op_level", schema="ops", values_callable=lambda e: [m.value for m in e]),
        server_default=OpLevel.NORMAL.value,
    )
    status: Mapped[str] = mapped_column(Text, server_default="open")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    merged_into: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id"))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Incident card and closing evaluation (FR-C-09, phase 5).
    title: Mapped[str | None] = mapped_column(Text)
    classification: Mapped[str | None] = mapped_column(Text)
    evaluation: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    lead_set_by: Mapped[str | None] = mapped_column(Text)
    lead_set_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # regional | central (phase 9 §5.3).
    command_level: Mapped[str] = mapped_column(Text, server_default="regional")
    command_level_reason: Mapped[str | None] = mapped_column(Text)
    command_level_manual: Mapped[bool] = mapped_column(Boolean, server_default="false")


class IncidentGouvernorat(Base):
    """Lead and participating gouvernorats of an incident; the lead row follows ``incident.gouvernorat_code``
    (database trigger)."""

    __tablename__ = "incident_gouvernorat"
    __table_args__ = {"schema": "ops"}

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    role: Mapped[str] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    added_by: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)


class TimelineEvent(Base):
    __tablename__ = "timeline_event"
    __table_args__ = {"schema": "ops"}

    id: Mapped[int] = mapped_column(primary_key=True)
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")


_LEVEL_ENUM = Enum(OpLevel, name="op_level", schema="ops", values_callable=lambda e: [m.value for m in e])


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


class LevelState(Base):
    """Operational level of one gouvernorat (requirements §6.4)."""

    __tablename__ = "level_state"
    __table_args__ = {"schema": "ops"}

    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    level: Mapped[OpLevel] = mapped_column(_LEVEL_ENUM, server_default=OpLevel.NORMAL.value)
    since: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reason: Mapped[str | None] = mapped_column(Text)
    set_by: Mapped[str | None] = mapped_column(Text)
    set_by_name: Mapped[str | None] = mapped_column(Text)


class Directive(Base):
    __tablename__ = "directive"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    title: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    urgency: Mapped[str] = mapped_column(Text)
    from_level: Mapped[str] = mapped_column(Text)
    gouvernorat_codes: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default="{}")
    issuer_scope: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    issued_by: Mapped[str] = mapped_column(Text)
    issued_by_name: Mapped[str | None] = mapped_column(Text)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Self-audit item 3 (2026-12-04): the crisis axis it belongs to, if any (one register of directives).
    axis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="SET NULL")
    )


class DirectiveAck(Base):
    __tablename__ = "directive_ack"
    __table_args__ = {"schema": "ops"}

    directive_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.directive.id", ondelete="CASCADE"), primary_key=True
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    acked_by: Mapped[str] = mapped_column(Text)
    acked_by_name: Mapped[str | None] = mapped_column(Text)
    acked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    note: Mapped[str | None] = mapped_column(Text)


class Unit(Base):
    """A civil protection unit (directorate, unit, advanced post)."""

    __tablename__ = "unit"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    name_ar: Mapped[str] = mapped_column(Text)
    name_fr: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    phone: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Resource(Base):
    """A vehicle or piece of equipment that can be assigned to an intervention."""

    __tablename__ = "resource"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    kind: Mapped[str] = mapped_column(Text)
    label: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="available")
    notes: Mapped[str | None] = mapped_column(Text)
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    # Phase P4d: when the team's phone last gave the position.
    location_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # OS11 (migration 0135): who gave that position, "tracker" (its Traccar device) or "phone" (the staff app).
    location_source: Mapped[str | None] = mapped_column(Text)
    # OS11: how the vehicle is placed, chosen on its fleet card: "gps", "phone" (the staff app) or "none" (it stays a
    # resource of its unit without appearing on the map).
    positioning: Mapped[str] = mapped_column(Text, server_default="phone")
    # Phase R1: the catalogue type and its specifications (2000 L), internal number, year, why out of service.
    category_key: Mapped[str | None] = mapped_column(Text, ForeignKey("inv.category.key", onupdate="CASCADE"))
    specs: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    code: Mapped[str | None] = mapped_column(Text)
    year: Mapped[int | None] = mapped_column(SmallInteger)
    out_reason: Mapped[str | None] = mapped_column(Text)
    owner_body_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    updated_by: Mapped[str | None] = mapped_column(Text)
    # OS3 (migration 0102): the card of the maintenance department, the reinforcement host, the fault declared by the
    # room, the maintenance in progress and the decommissioning decision.
    plate: Mapped[str | None] = mapped_column(Text)
    odometer_km: Mapped[int | None] = mapped_column(Integer)
    # The fuel it takes when it differs from its type's (tracking.fuel_type, migration 0144).
    fuel_type: Mapped[str | None] = mapped_column(Text)
    acquired_on: Mapped[date | None] = mapped_column(Date)
    stationed_unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    stationed_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    fault: Mapped[str | None] = mapped_column(Text)
    workshop: Mapped[str | None] = mapped_column(Text)
    maint_reason: Mapped[str | None] = mapped_column(Text)
    maint_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    maint_until: Mapped[date | None] = mapped_column(Date)
    retired_on: Mapped[date | None] = mapped_column(Date)
    retire_decision: Mapped[str | None] = mapped_column(Text)
    retire_reason: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class VehicleEvent(Base):
    """OS3: the log of a vehicle (state set by a room, maintenance, decommissioning, repositioning)."""

    __tablename__ = "vehicle_event"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    host_gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    kind: Mapped[str] = mapped_column(Text)
    from_state: Mapped[str] = mapped_column(Text)
    to_state: Mapped[str] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # OS3-3: the cost of a stay in the workshop, on its ``maintenance_end`` event (dinars, three decimals).
    maint_kind: Mapped[str | None] = mapped_column(Text)
    cost_parts: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    cost_labour: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    cost_external: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    # The spare parts of the stay: [{name, ref, qty, unit, unit_price}], numbers as strings (Yamen 2026-11-30).
    parts: Mapped[list[dict[str, Any]] | None] = mapped_column(JSONB)
    invoice_ref: Mapped[str | None] = mapped_column(Text)
    cost_by_name: Mapped[str | None] = mapped_column(Text)
    cost_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class RepositionOrder(Base):
    """OS3-1: a repositioning sent to the crew holding the vehicle on the staff app, followed step by step."""

    __tablename__ = "reposition_order"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    vehicle_event_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.vehicle_event.id", ondelete="SET NULL")
    )
    # ``reinforce``: to a host unit; ``return``: back to its own unit.
    kind: Mapped[str] = mapped_column(Text)
    from_unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    to_unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    host_gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    note: Mapped[str | None] = mapped_column(Text)
    gain_population: Mapped[int | None] = mapped_column(Integer)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.shift.id", ondelete="SET NULL")
    )
    leader_name: Mapped[str | None] = mapped_column(Text)
    pushed: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    seen_by_name: Mapped[str | None] = mapped_column(Text)
    departed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    close_reason: Mapped[str | None] = mapped_column(Text)


class Callout(Base):
    """A call for volunteers with a given skill around an incident (UC-05)."""

    __tablename__ = "callout"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id"))
    skill: Mapped[str] = mapped_column(Text)
    requested: Mapped[int] = mapped_column(SmallInteger)
    radius_km: Mapped[int] = mapped_column(SmallInteger)
    message: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="open")
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Assignment(Base):
    """An order given to a resource or a volunteer on an incident (أمر التكليف)."""

    __tablename__ = "assignment"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id"))
    kind: Mapped[str] = mapped_column(Text)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    volunteer_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.volunteer.user_id", ondelete="SET NULL")
    )
    callout_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.callout.id"))
    request_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource_request.id", ondelete="SET NULL")
    )
    order: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    en_route_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    on_scene_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    released_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Phase P4a: the shift holding the vehicle, and when its leader saw the mission on the staff app.
    shift_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.shift.id"))
    acknowledged_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Phase P4b: a number the room gives the team for the scene ("المبلّغ" on the phone).
    contact_phone: Mapped[str | None] = mapped_column(Text)
    # Phase S2: the rest of the mission's times, its crew and what it used, and who gave each time.
    left_scene_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    at_hospital_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Free for another mission on the way back, before reaching the unit.
    available_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    back_at_unit_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    crew_count: Mapped[int | None] = mapped_column(SmallInteger)
    consumables: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    damages: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    time_sources: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    # Phase F: the point the room picked on the map for the team, the nature the team confirmed, the steps it skipped
    # (step -> reason), the end without intervention and its reason, and a mission the team opened from the field.
    target_location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    target_note: Mapped[str | None] = mapped_column(Text)
    crew_nature: Mapped[str | None] = mapped_column(Text)
    skipped: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    no_intervention_reason: Mapped[str | None] = mapped_column(Text)
    field_initiated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # OS6: the kit items the mission used beyond the record's fields (item -> quantity), taken from the vehicle.
    kit_used: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    # OS6 (Yamen 2026-11-16): the odometer before and after the mission, for the distance travelled.
    odo_start_km: Mapped[int | None] = mapped_column(Integer)
    odo_end_km: Mapped[int | None] = mapped_column(Integer)
    # The engine or pump hour meter before and after the mission (0142).
    hours_start: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    hours_end: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))


class CalloutTarget(Base):
    __tablename__ = "callout_target"
    __table_args__ = {"schema": "ops"}

    callout_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.callout.id", ondelete="CASCADE"), primary_key=True
    )
    volunteer_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.volunteer.user_id", ondelete="CASCADE"), primary_key=True
    )
    distance_m: Mapped[int | None] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text, server_default="sent")
    eta_minutes: Mapped[int | None] = mapped_column(SmallInteger)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    responded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.assignment.id"))


class ResourceRequest(Base):
    """A room asks the gouvernorat owning a resource to engage it on an incident (phase 9 §5.4)."""

    __tablename__ = "resource_request"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    # "central" or "g:<code>".
    from_room: Mapped[str] = mapped_column(Text)
    to_gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="SET NULL")
    )
    resource_kind: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    reason: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    requested_by: Mapped[str] = mapped_column(Text)
    requested_by_name: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_note: Mapped[str | None] = mapped_column(Text)


class StaffDevice(Base):
    """A team leader's phone bound to their staff account (phase P4a). Revoked = wiped remotely."""

    __tablename__ = "staff_device"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    subject: Mapped[str] = mapped_column(Text)
    holder_name: Mapped[str | None] = mapped_column(Text)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    label: Mapped[str | None] = mapped_column(Text)
    platform: Mapped[str] = mapped_column(Text)
    app_build: Mapped[int | None] = mapped_column(Integer)
    push_token: Mapped[str | None] = mapped_column(Text)
    # Phase P4d: signs the phone's EH2 text messages (design §9.3).
    sms_key: Mapped[str | None] = mapped_column("sms_key_enc", EncryptedText("ops.staff_device.sms_key"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by: Mapped[str | None] = mapped_column(Text)
    # Phase F: the agent who activated the phone, what the phone said about itself, the IMEI typed by the room chief,
    # and the fingerprint of its current refresh token (none for a Keycloak sign-in).
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.field_agent.id"))
    model: Mapped[str | None] = mapped_column(Text)
    device_ref: Mapped[str | None] = mapped_column(Text)
    sim_number: Mapped[str | None] = mapped_column("sim_number_enc", EncryptedText("ops.staff_device.sim_number"))
    imei: Mapped[str | None] = mapped_column("imei_enc", EncryptedText("ops.staff_device.imei"))
    refresh_hash: Mapped[str | None] = mapped_column(Text)
    refresh_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class FieldAgent(Base):
    """A crew member the room chief added (phase F, docs/phase-f/design-f.md §1), activated on a phone with their
    professional number and a one-time code."""

    __tablename__ = "field_agent"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    matricule: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    function: Mapped[str] = mapped_column(Text)
    shift_label: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column("phone_enc", EncryptedText("ops.field_agent.phone"))
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    code_hash: Mapped[str | None] = mapped_column(Text)
    code_expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    code_attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    charter_version: Mapped[str | None] = mapped_column(Text)
    charter_accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    consents: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    activated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled_by: Mapped[str | None] = mapped_column(Text)
    disabled_reason: Mapped[str | None] = mapped_column(Text)
    # Self-audit item 1 (2026-12-04): the person's card in the staff register (name, phone, availability, leave).
    agent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("inv.agent.id", ondelete="SET NULL")
    )


class Shift(Base):
    """A team leader on duty with one vehicle and a crew (phase P4a, F-STF-01)."""

    __tablename__ = "shift"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    subject: Mapped[str] = mapped_column(Text)
    leader_name: Mapped[str | None] = mapped_column(Text)
    device_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.staff_device.id"))
    resource_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    crew_size: Mapped[int] = mapped_column(SmallInteger)
    crew_names: Mapped[str | None] = mapped_column(Text)
    # Phase F: the agents on the shift with the leader; they read its missions on their own phones.
    crew_agent_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # OS6: the leader's check of the vehicle's kit at the start of the shift (as shown, or different with a note).
    kit_check: Mapped[str | None] = mapped_column(Text)
    kit_note: Mapped[str | None] = mapped_column(Text)
    kit_checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CrewEvent(Base):
    """A write from the staff app, keyed by the id the phone generated: sent twice, applied once."""

    __tablename__ = "crew_event"
    __table_args__ = {"schema": "ops"}

    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    shift_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.shift.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    subject: Mapped[str] = mapped_column(Text)
    device_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Phase P4d: "app", or "sms" for a write that came as a signed text message.
    via: Mapped[str] = mapped_column(Text, server_default="app")


class FieldReport(Base):
    """A field report of a team on scene: the first situation report and its updates (phase P4a, F-STF-03), or the
    detailed report built from a template (phase P4b, F-STF-05: ``answers``, no severity)."""

    __tablename__ = "field_report"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text, server_default="first")
    category: Mapped[str] = mapped_column(Text)
    classification: Mapped[str | None] = mapped_column(Text)
    severity: Mapped[int | None] = mapped_column(SmallInteger)
    backup_needed: Mapped[bool] = mapped_column(Boolean, server_default="false")
    backup_note: Mapped[str | None] = mapped_column(Text)
    backup_kinds: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    crew_danger: Mapped[bool] = mapped_column(Boolean, server_default="false")
    template_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.report_template.id"))
    template_version: Mapped[int | None] = mapped_column(Integer)
    answers: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    note: Mapped[str | None] = mapped_column(Text)
    author: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(Text)
    device_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CasualtyCount(Base):
    """Live casualty counters of an incident (phase P4a, F-STF-04)."""

    __tablename__ = "casualty_count"
    __table_args__ = {"schema": "ops"}

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    injured_light: Mapped[int] = mapped_column(Integer, server_default="0")
    injured_serious: Mapped[int] = mapped_column(Integer, server_default="0")
    deceased: Mapped[int] = mapped_column(Integer, server_default="0")
    rescued: Mapped[int] = mapped_column(Integer, server_default="0")
    trapped: Mapped[int] = mapped_column(Integer, server_default="0")
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CasualtyTransport(Base):
    """A person taken to hospital, without a name (phase P4a, F-STF-04)."""

    __tablename__ = "casualty_transport"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    triage: Mapped[str] = mapped_column(Text)
    age_band: Mapped[str] = mapped_column(Text)
    sex: Mapped[str] = mapped_column(Text)
    hospital: Mapped[str] = mapped_column(Text)
    # Phase P4b: the place of a map layer the leader picked (null when typed under "other").
    hospital_ref: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("geo.layer_feature.id", ondelete="SET NULL")
    )
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    device_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CrewAlert(Base):
    """ "Backup" or "danger to the crew" from a team, at any moment of its mission, until the room has seen it
    (phase P4b, design §5.4)."""

    __tablename__ = "crew_alert"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    items: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    device_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    seen_by: Mapped[str | None] = mapped_column(Text)
    seen_by_name: Mapped[str | None] = mapped_column(Text)
    seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    via: Mapped[str] = mapped_column(Text, server_default="app")
    # Self-audit item 4 (2026-12-04): the one request from the scene, whichever screen wrote it.
    source: Mapped[str] = mapped_column(Text, server_default="alert")
    field_report_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.field_report.id", ondelete="SET NULL")
    )
    sitrep_id: Mapped[int | None] = mapped_column(BigInteger, ForeignKey("par.sitrep.id", ondelete="SET NULL"))
    note: Mapped[str | None] = mapped_column(Text)


class FieldAttachment(Base):
    """A photo, a voice note or a short text from the scene (phase P4b, design §5.8)."""

    __tablename__ = "field_attachment"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    body: Mapped[str | None] = mapped_column(Text)
    object_key: Mapped[str | None] = mapped_column(Text, unique=True)
    content_type: Mapped[str | None] = mapped_column(Text)
    sha256: Mapped[str | None] = mapped_column(Text)
    bytes: Mapped[int | None] = mapped_column(Integer)
    duration_s: Mapped[float | None] = mapped_column(Float(precision=24))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    device_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # The text of a voice message, read once by the local transcription for the mission times (phase D, S2-1).
    transcript: Mapped[str | None] = mapped_column("transcript_enc", EncryptedText("ops.field_attachment.transcript"))
    transcribed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # A message of the scene: the step the mission had reached, and whether it was spoken then corrected (2026-11-01).
    stage: Mapped[str | None] = mapped_column(Text)
    spoken: Mapped[bool] = mapped_column(Boolean, server_default="false", default=False)


class ReportTemplate(Base):
    """The detailed report of a category (and optionally a classification), versioned; one approved version at a
    time (phase P4b, F-STF-05, design §5.7)."""

    __tablename__ = "report_template"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    category: Mapped[str] = mapped_column(Text)
    classification: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text)
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    approved_by: Mapped[str | None] = mapped_column(Text)
    approved_by_name: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    retired_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class CrewPosition(Base):
    """Where the vehicle was during a mission, from the team leader's phone (phase P4d, design §9.2)."""

    __tablename__ = "crew_position"
    __table_args__ = {"schema": "ops"}

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    accuracy_m: Mapped[float | None] = mapped_column(Float(precision=24))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UnitLog(Base):
    """OS12: the activity log of one unit on one intervention (ICS-214 style, additions/31-unit-log).

    Nothing of the mission is copied here: the sheet reads the vehicles' steps, the mission's timeline, the situation
    reports, the crew check and the record where they already are. This row keeps only what is new: the room's
    reminder to the leader, and the leader's confirmation with the frozen sheet and its digest."""

    __tablename__ = "unit_log"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminded_by_name: Mapped[str | None] = mapped_column(Text)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    confirmed_by: Mapped[str | None] = mapped_column(Text)
    confirmed_by_name: Mapped[str | None] = mapped_column(Text)
    device_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.staff_device.id"))
    signature: Mapped[str | None] = mapped_column(Text)
    digest: Mapped[str | None] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UnitLogLine(Base):
    """OS12: a line the unit's leader adds from the staff app (what the system could not know), or a correction under
    an automatic line; after the confirmation, a dated addendum."""

    __tablename__ = "unit_log_line"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    log_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit_log.id", ondelete="CASCADE"))
    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    about: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    corrects: Mapped[str | None] = mapped_column(Text)
    after_confirm: Mapped[bool] = mapped_column(Boolean, server_default="false")
    author: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class IncidentSite(Base):
    """IL1: where an intervention really happened (additions/33-incident-locations): the phone of the first vehicle
    that pressed «وصلت لمكان الحادث», or the report position marked approximate when its fix was too weak. The kind,
    the places and their repeat counters are read from the administrator's setting ``incident_sites``."""

    __tablename__ = "incident_site"
    __table_args__ = {"schema": "ops"}

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="SET NULL")
    )
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="SET NULL")
    )
    unit_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.unit.id", ondelete="SET NULL")
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    accuracy_m: Mapped[float | None] = mapped_column(Float(precision=24))
    source: Mapped[str] = mapped_column(Text)
    approximate: Mapped[bool] = mapped_column(Boolean, server_default="false")
    recorded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
