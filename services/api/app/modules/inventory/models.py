"""Resources register of every gouvernorat (phase R1, docs/phase-r/design-resources.md §2).

The vehicles are the ``ops.resource`` rows of phase 4, with their catalogue type and specifications (migration 0059).
"""

import uuid
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


class Category(Base):
    """A vehicle or equipment type with its specifications, or a staff speciality with its levels."""

    __tablename__ = "category"
    __table_args__ = {"schema": "inv"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    kind: Mapped[str] = mapped_column(Text)
    family: Mapped[str | None] = mapped_column(Text)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    specs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    levels: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    position: Mapped[int] = mapped_column(Integer, server_default="0")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)


class Stock(Base):
    """Equipment counted by quantity in a unit."""

    __tablename__ = "stock"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    category_key: Mapped[str] = mapped_column(Text, ForeignKey("inv.category.key", onupdate="CASCADE"))
    specs: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    qty_ready: Mapped[int] = mapped_column(Integer, server_default="0")
    qty_broken: Mapped[int] = mapped_column(Integer, server_default="0")
    notes: Mapped[str | None] = mapped_column(Text)
    # Carried by this vehicle of the unit (R3); None: kept at the unit.
    vehicle_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="SET NULL")
    )
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)


class Agent(Base):
    """A member of the civil protection staff; the name and phone are personal data."""

    __tablename__ = "agent"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    matricule: Mapped[str] = mapped_column(Text, unique=True)
    full_name: Mapped[str] = mapped_column(Text)
    rank: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    availability: Mapped[str] = mapped_column(Text, server_default="on_duty")
    # Phase H1: intervention, room (logistics) or administrative staff, and the function held (kept by personnel).
    category: Mapped[str] = mapped_column(Text, server_default="intervention")
    post: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)


class AgentSkill(Base):
    __tablename__ = "agent_skill"
    __table_args__ = {"schema": "inv"}

    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("inv.agent.id", ondelete="CASCADE"), primary_key=True
    )
    skill_key: Mapped[str] = mapped_column(Text, ForeignKey("inv.category.key", onupdate="CASCADE"), primary_key=True)
    level: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    cert_expires: Mapped[date | None] = mapped_column(Date)


class InventoryRevision(Base):
    """A vehicle, stock line or staff member after one change, with its reason."""

    __tablename__ = "revision"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    entity: Mapped[str] = mapped_column(Text)
    entity_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    action: Mapped[str] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any]] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class UnitCheck(Base):
    """When the regional room last confirmed a unit's figures (a monthly reminder after 30 days)."""

    __tablename__ = "unit_check"
    __table_args__ = {"schema": "inv"}

    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"), primary_key=True)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    verified_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    verified_by: Mapped[str] = mapped_column(Text)
    verified_by_name: Mapped[str | None] = mapped_column(Text)


class Transfer(Base):
    """A member of staff moving to another gouvernorat (R3): sent by the room they leave, decided by the joining one."""

    __tablename__ = "transfer"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    agent_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id", ondelete="CASCADE"))
    from_gouvernorat: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    from_unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    to_gouvernorat: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    to_unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    effective_on: Mapped[date | None] = mapped_column(Date)
    # pending | accepted | refused | cancelled
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    reason: Mapped[str] = mapped_column(Text)
    decision_reason: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(Text)
    requested_by_name: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class ImportProfile(Base):
    """How the columns of a foreign file match the register's fields (R4b), kept by name for the next import."""

    __tablename__ = "import_profile"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text)
    # None: the central room's, offered to every room.
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    # {"vehicles" | "stock" | "agents": {"<file heading>": "<field>"}}
    mapping: Mapped[dict[str, dict[str, str]]] = mapped_column(JSONB)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- OS6: consumables and their expiry on the vehicles


class KitItem(Base):
    """A consumable item a vehicle carries (national list, [SIM] until the Office sends its own)."""

    __tablename__ = "kit_item"
    __table_args__ = {"schema": "inv"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    unit: Mapped[dict[str, str]] = mapped_column(JSONB)
    expires: Mapped[bool] = mapped_column(Boolean, server_default="true")
    # The field of the mission record it answers to, and how many record units one item holds.
    record_key: Mapped[str | None] = mapped_column(Text)
    per_unit: Mapped[float] = mapped_column(Float, server_default="1")
    # The price of one unit, set by the maintenance department (0142).
    unit_price: Mapped[Decimal | None] = mapped_column(Numeric(10, 3))
    position: Mapped[int] = mapped_column(Integer, server_default="0")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)


class RecordPrice(Base):
    """The price of one unit of a mission record field that no kit item answers to (water, for instance)."""

    __tablename__ = "record_price"
    __table_args__ = {"schema": "inv"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    unit_price: Mapped[Decimal] = mapped_column(Numeric(10, 3))
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KitStandard(Base):
    """What a vehicle type carries: the minimum, the full quantity, essential or not."""

    __tablename__ = "kit_standard"
    __table_args__ = {"schema": "inv"}

    category_key: Mapped[str] = mapped_column(Text, ForeignKey("inv.category.key"), primary_key=True)
    item_key: Mapped[str] = mapped_column(Text, ForeignKey("inv.kit_item.key"), primary_key=True)
    min_qty: Mapped[int] = mapped_column(Integer)
    full_qty: Mapped[int] = mapped_column(Integer)
    essential: Mapped[bool] = mapped_column(Boolean, server_default="false")
    position: Mapped[int] = mapped_column(Integer, server_default="0")
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)


class KitLot(Base):
    """A lot of one item on a vehicle: quantity, batch and expiry date."""

    __tablename__ = "kit_lot"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    item_key: Mapped[str] = mapped_column(Text, ForeignKey("inv.kit_item.key"))
    qty: Mapped[int] = mapped_column(Integer)
    batch: Mapped[str | None] = mapped_column(Text)
    expires_on: Mapped[date | None] = mapped_column(Date)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KitEvent(Base):
    """A movement of a vehicle's kit (consumed, restocked, withdrawn, corrected, checked, warned)."""

    __tablename__ = "kit_event"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    kind: Mapped[str] = mapped_column(Text)
    item_key: Mapped[str | None] = mapped_column(Text, ForeignKey("inv.kit_item.key"))
    qty: Mapped[int] = mapped_column(Integer, server_default="0")
    gap: Mapped[int] = mapped_column(Integer, server_default="0")
    batch: Mapped[str | None] = mapped_column(Text)
    expires_on: Mapped[date | None] = mapped_column(Date)
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.assignment.id"))
    incident_category: Mapped[str | None] = mapped_column(Text)
    shift_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.shift.id"))
    reason: Mapped[str | None] = mapped_column(Text)
    details: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RestockRequest(Base):
    """One open request per vehicle under its minimum, closed by the store's restock."""

    __tablename__ = "restock_request"
    __table_args__ = {"schema": "inv"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    vehicle_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    status: Mapped[str] = mapped_column(Text, server_default="open")
    items: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    sources: Mapped[list[Any]] = mapped_column(JSONB, server_default="[]")
    essential: Mapped[bool] = mapped_column(Boolean, server_default="false")
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by_name: Mapped[str | None] = mapped_column(Text)
