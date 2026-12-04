"""Tables of the first step of crisis management (migration 0147_crisis_command)."""

import uuid
from datetime import date, datetime

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _incident() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"))


class Activation(Base):
    """An intervention made a national crisis by the head of the central room."""

    __tablename__ = "command_activation"
    __table_args__ = {"schema": "crisis"}

    id: Mapped[uuid.UUID] = _pk()
    incident_id: Mapped[uuid.UUID] = _incident()
    reference: Mapped[str] = mapped_column(Text)
    reference_date: Mapped[date] = mapped_column(Date)
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    activated_by: Mapped[str] = mapped_column(Text)
    activated_by_name: Mapped[str | None] = mapped_column(Text)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ended_by: Mapped[str | None] = mapped_column(Text)
    ended_by_name: Mapped[str | None] = mapped_column(Text)
    ended_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    end_reason: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Self-audit item 2 (2026-12-04): the national crisis axis the activation opened or joined.
    axis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="SET NULL")
    )


class IncomingInstruction(Base):
    """An instruction of a committee or a body, written down by the room agent."""

    __tablename__ = "incoming_instruction"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = _pk()
    incident_id: Mapped[uuid.UUID] = _incident()
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    source_kind: Mapped[str] = mapped_column(Text)
    source_name: Mapped[str | None] = mapped_column(Text)
    given_by: Mapped[str] = mapped_column(Text)
    channel: Mapped[str] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    body: Mapped[str] = mapped_column(Text)
    read_back: Mapped[bool] = mapped_column(Boolean, server_default="false")
    state: Mapped[str] = mapped_column(Text, server_default="active")
    archive_reason: Mapped[str | None] = mapped_column(Text)
    recorded_by: Mapped[str] = mapped_column(Text)
    recorded_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Self-audit item 3 (2026-12-04): the axis of its intervention, and the directive of the register it records.
    axis_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="SET NULL")
    )
    directive_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.directive.id", ondelete="SET NULL")
    )
    committee_directive_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.directive.id", ondelete="SET NULL")
    )
