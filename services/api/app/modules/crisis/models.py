"""Disaster and crisis axis tables (migration 0056, phase L3, docs/phase-l/design-l3.md)."""

import uuid
from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import BigInteger, Boolean, Date, DateTime, Float, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_S = {"schema": "crisis"}


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _axis_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE"))


class Axis(Base):
    __tablename__ = "axis"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    number: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    # gouvernorat (a regional axis or the sub-axis of a national one) | national (a root without gouvernorat).
    scope: Mapped[str] = mapped_column(Text)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    area: Mapped[object | None] = mapped_column(Geography("MULTIPOLYGON", srid=4326))
    level: Mapped[int] = mapped_column(SmallInteger)
    plan: Mapped[str] = mapped_column(Text, server_default="")
    # The plan in force as a document of the register (phase L3b); ``plan`` keeps a plan that is not recorded.
    plan_document_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("register.document.id", ondelete="SET NULL", use_alter=True)
    )
    status: Mapped[str] = mapped_column(Text, server_default="open")
    request_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    opened_by: Mapped[str] = mapped_column(Text)
    opened_by_name: Mapped[str | None] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_by: Mapped[str | None] = mapped_column(Text)
    closed_by_name: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closing: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    # 0157: a closed axis is closed partially (the commander may reopen it) or finally.
    closure: Mapped[str | None] = mapped_column(Text)
    next_sitrep_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    memory_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Partner bodies' seats (0156): the automatic attachment, off by default, and how a routed intervention reaches
    # the seats (for information or as a request to intervene).
    auto_attach: Mapped[bool] = mapped_column(Boolean, server_default="false")
    auto_route: Mapped[str] = mapped_column(Text, server_default="info")


class Counter(Base):
    __tablename__ = "counter"
    __table_args__ = _S

    year: Mapped[int] = mapped_column(Integer, primary_key=True)
    last: Mapped[int] = mapped_column(Integer)


class DeclarationRequest(Base):
    __tablename__ = "request"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    level: Mapped[int] = mapped_column(SmallInteger)
    facts: Mapped[str] = mapped_column(Text)
    incident_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    area: Mapped[object | None] = mapped_column(Geography("MULTIPOLYGON", srid=4326))
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    axis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="SET NULL")
    )


class AxisIncident(Base):
    __tablename__ = "axis_incident"
    __table_args__ = _S

    axis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE"), primary_key=True
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    attached_by: Mapped[str] = mapped_column(Text)
    attached_by_name: Mapped[str | None] = mapped_column(Text)
    attached_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    detached_by: Mapped[str | None] = mapped_column(Text)
    detached_by_name: Mapped[str | None] = mapped_column(Text)
    detached_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    detach_reason: Mapped[str | None] = mapped_column(Text)


class Dismissal(Base):
    __tablename__ = "dismissal"
    __table_args__ = _S

    axis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE"), primary_key=True
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    dismissed_by: Mapped[str] = mapped_column(Text)
    dismissed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Shelter(Base):
    __tablename__ = "shelter"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    name: Mapped[str] = mapped_column(Text)
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    # Data sync step 3: the map feature this place is (the map is its one source; the position follows it).
    feature_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("geo.layer_feature.id", ondelete="SET NULL")
    )
    capacity: Mapped[int] = mapped_column(Integer)
    occupants: Mapped[int] = mapped_column(Integer, server_default="0")
    # OS5: a shelter, or an isolation centre of a health crisis; both kept by the Civil Protection.
    kind: Mapped[str] = mapped_column(Text, server_default="shelter")
    updated_by: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Evacuation(Base):
    __tablename__ = "evacuation"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    name: Mapped[str] = mapped_column(Text)
    area: Mapped[object | None] = mapped_column(Geography("MULTIPOLYGON", srid=4326))
    evacuated: Mapped[int] = mapped_column(Integer, server_default="0")
    updated_by: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Need(Base):
    __tablename__ = "need"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    label: Mapped[str] = mapped_column(Text)
    quantity: Mapped[int] = mapped_column(Integer)
    status: Mapped[str] = mapped_column(Text, server_default="raised")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    met_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Directive(Base):
    __tablename__ = "directive"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    number: Mapped[int] = mapped_column(Integer)
    kind: Mapped[str] = mapped_column(Text)
    category: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    area: Mapped[object | None] = mapped_column(Geography("MULTIPOLYGON", srid=4326))
    executor: Mapped[str] = mapped_column(Text)
    executor_name: Mapped[str | None] = mapped_column(Text)
    due_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, server_default="issued")
    status_reason: Mapped[str | None] = mapped_column(Text)
    issuer_role: Mapped[str] = mapped_column(Text)
    issued_by: Mapped[str] = mapped_column(Text)
    issued_by_name: Mapped[str | None] = mapped_column(Text)
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    signature: Mapped[str | None] = mapped_column(Text)
    key_id: Mapped[str | None] = mapped_column(Text)
    overridden_by: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("crisis.directive.id"))
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    overdue_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # 0148: the partner bodies that receive it: none (the rooms only), all, or the listed targets.
    bodies_audience: Mapped[str] = mapped_column(Text, server_default="none")


class DirectiveTarget(Base):
    """A body a directive is addressed to (0148), with that body's own receipt and execution status."""

    __tablename__ = "directive_target"
    __table_args__ = _S

    directive_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.directive.id", ondelete="CASCADE"), primary_key=True
    )
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"), primary_key=True)
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    sub_unit: Mapped[str | None] = mapped_column(Text)
    # False: a body of a directive "for all" that recorded its receipt (it was not listed by name).
    listed: Mapped[bool] = mapped_column(Boolean, server_default="true")
    status: Mapped[str] = mapped_column(Text, server_default="issued")
    status_reason: Mapped[str | None] = mapped_column(Text)
    channel: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AxisLesson(Base):
    """A lesson learned or a recommendation of an axis (0149), followed after the axis closes."""

    __tablename__ = "axis_lesson"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    kind: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    owner: Mapped[str | None] = mapped_column(Text)
    due_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, server_default="open")
    proof: Mapped[str | None] = mapped_column(Text)
    drop_reason: Mapped[str | None] = mapped_column(Text)
    deposited_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Seat(Base):
    """The seat of a partner body in the crisis committee (0156): its sub-unit and field of intervention."""

    __tablename__ = "seat"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    sub_unit: Mapped[str | None] = mapped_column(Text)
    zone: Mapped[str] = mapped_column(Text, server_default="crisis_area")
    zone_label: Mapped[str | None] = mapped_column(Text)
    delegation_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{}")
    categories: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    account_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.body_account.id", ondelete="SET NULL")
    )
    holder_name: Mapped[str | None] = mapped_column(Text)
    holder_phone: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="active")
    freeze_reason: Mapped[str | None] = mapped_column(Text)
    opened_by: Mapped[str] = mapped_column(Text)
    opened_by_name: Mapped[str | None] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SeatUpdate(Base):
    """A structured update of a seat on its own field (0156)."""

    __tablename__ = "seat_update"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    seat_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("crisis.seat.id", ondelete="CASCADE"))
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    done: Mapped[str | None] = mapped_column(Text)
    means: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    needs: Mapped[str | None] = mapped_column(Text)
    difficulties: Mapped[str | None] = mapped_column(Text)
    tally: Mapped[str | None] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(Text, server_default="shared")
    channel: Mapped[str] = mapped_column(Text, server_default="system")
    posted_by: Mapped[str] = mapped_column(Text)
    posted_by_name: Mapped[str | None] = mapped_column(Text)
    posted_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    status: Mapped[str] = mapped_column(Text, server_default="active")
    archive_reason: Mapped[str | None] = mapped_column(Text)


class SeatRouting(Base):
    """An intervention routed to a seat (0156), with the body's receipt."""

    __tablename__ = "seat_routing"
    __table_args__ = _S

    seat_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.seat.id", ondelete="CASCADE"), primary_key=True
    )
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    mode: Mapped[str] = mapped_column(Text)
    routed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_by_name: Mapped[str | None] = mapped_column(Text)


class DirectiveEvent(Base):
    __tablename__ = "directive_event"
    __table_args__ = _S

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    directive_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.directive.id", ondelete="CASCADE")
    )
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    by_actor: Mapped[str] = mapped_column(Text)
    by_name: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # 0148: the body whose receipt or execution this event records (None: the room's own status).
    body_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))


class Sitrep(Base):
    __tablename__ = "sitrep"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    number: Mapped[int] = mapped_column(Integer)
    figures: Mapped[dict[str, Any]] = mapped_column(JSONB)
    assessment: Mapped[str] = mapped_column(Text, server_default="")
    status: Mapped[str] = mapped_column(Text, server_default="draft")
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    sent_by: Mapped[str | None] = mapped_column(Text)
    sent_by_name: Mapped[str | None] = mapped_column(Text)
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AxisEvent(Base):
    __tablename__ = "event"
    __table_args__ = _S

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    actor: Mapped[str] = mapped_column(Text)
    actor_name: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")


# ---------------------------------------------------------------- OS15: rapid building damage assessment (0121)


class Building(Base):
    """A building of an axis, numbered in the axis, with the state of its latest card."""

    __tablename__ = "building"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    number: Mapped[int] = mapped_column(Integer)
    use: Mapped[str] = mapped_column(Text)
    address: Mapped[str] = mapped_column(Text)
    sector: Mapped[str | None] = mapped_column(Text)
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    colour: Mapped[str] = mapped_column(Text)
    dwellings: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    habitable: Mapped[bool] = mapped_column(Boolean, server_default="true")
    cards: Mapped[int] = mapped_column(Integer, server_default="1")
    first_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    last_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    warning_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("aw.marker.id", ondelete="SET NULL")
    )


class BuildingCard(Base):
    """A card as the team leader sent it, keyed by the id the phone generated."""

    __tablename__ = "building_card"
    __table_args__ = _S

    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True)
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    building_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.building.id", ondelete="CASCADE")
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="SET NULL")
    )
    team: Mapped[str | None] = mapped_column(Text)
    leader: Mapped[str] = mapped_column(Text)
    leader_name: Mapped[str | None] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    device_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    accuracy_m: Mapped[float | None] = mapped_column(Float(precision=24))
    pinned: Mapped[bool] = mapped_column(Boolean, server_default="false")
    address: Mapped[str] = mapped_column(Text)
    sector: Mapped[str | None] = mapped_column(Text)
    use: Mapped[str] = mapped_column(Text)
    storeys: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    dwellings: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    seen: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    suggested: Mapped[str] = mapped_column(Text)
    because: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    colour: Mapped[str] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    habitable: Mapped[bool] = mapped_column(Boolean, server_default="true")
    restriction: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    photos: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    trapped: Mapped[bool] = mapped_column(Boolean, server_default="false")
    spoken: Mapped[bool] = mapped_column(Boolean, server_default="false")


class BuildingSector(Base):
    """A neighbourhood of an axis and the buildings the room expects in it."""

    __tablename__ = "building_sector"
    __table_args__ = _S

    axis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE"), primary_key=True
    )
    name: Mapped[str] = mapped_column(Text, primary_key=True)
    estimated: Mapped[int] = mapped_column(Integer)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AxisShare(Base):
    """A closed axis opened to a partner body, or to all of them (body_id null), on its request (0157): a national
    memory the body reads in its window. Withdrawn, never deleted."""

    __tablename__ = "axis_share"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = _axis_fk()
    body_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    request: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="shared")
    shared_by: Mapped[str] = mapped_column(Text)
    shared_by_name: Mapped[str | None] = mapped_column(Text)
    shared_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_by_name: Mapped[str | None] = mapped_column(Text)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdraw_reason: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
