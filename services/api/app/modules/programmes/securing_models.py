"""Tables of the securings, OS21 (migration 0132, docs/phase-os21/design-os21.md §2)."""

import uuid
from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_S = {"schema": "programme"}


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _securing_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("programme.securing.id", ondelete="CASCADE"))


class SecuringType(Base):
    __tablename__ = "securing_type"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    key: Mapped[str] = mapped_column(Text, unique=True)
    base: Mapped[str] = mapped_column(Text)
    builtin: Mapped[bool] = mapped_column(Boolean, server_default="false")
    name_ar: Mapped[str] = mapped_column(Text)
    name_fr: Mapped[str] = mapped_column(Text, server_default="")
    name_en: Mapped[str] = mapped_column(Text, server_default="")
    color: Mapped[str] = mapped_column(Text, server_default="teal")
    icon: Mapped[str] = mapped_column(Text, server_default="shield")
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    secret: Mapped[bool] = mapped_column(Boolean, server_default="false")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Securing(Base):
    __tablename__ = "securing"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    ref: Mapped[str] = mapped_column(Text, unique=True)
    type_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("programme.securing_type.id"))
    level: Mapped[str] = mapped_column(Text, server_default="normal")
    level_reasons: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    level_note: Mapped[str | None] = mapped_column(Text)
    level_by_name: Mapped[str | None] = mapped_column(Text)
    level_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str] = mapped_column(Text, server_default="")
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    extra_gouvernorats: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default="{}")
    place_name: Mapped[str] = mapped_column(Text, server_default="")
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="SET NULL")
    )
    activity_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.activity.id", ondelete="SET NULL"), unique=True
    )
    source: Mapped[str] = mapped_column(Text, server_default="room")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    attendance: Mapped[int | None] = mapped_column(Integer)
    commander_subject: Mapped[str | None] = mapped_column(Text)
    commander_name: Mapped[str | None] = mapped_column(Text)
    fields: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    case_threshold: Mapped[int] = mapped_column(SmallInteger, server_default="5")
    status: Mapped[str] = mapped_column(Text, server_default="planned")
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[str | None] = mapped_column(Text)
    closed_by_name: Mapped[str | None] = mapped_column(Text)
    closure: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    closure_digest: Mapped[str | None] = mapped_column(Text)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringDisclosure(Base):
    __tablename__ = "securing_disclosure"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    viewer: Mapped[str] = mapped_column(Text)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    kind: Mapped[str] = mapped_column(Text)
    opened_by: Mapped[str] = mapped_column(Text)
    opened_by_name: Mapped[str | None] = mapped_column(Text)
    opened_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[str | None] = mapped_column(Text)
    closed_by_name: Mapped[str | None] = mapped_column(Text)
    close_reason: Mapped[str | None] = mapped_column(Text)


class SecuringResource(Base):
    __tablename__ = "securing_resource"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    securing_id: Mapped[uuid.UUID] = _securing_fk()
    kind: Mapped[str] = mapped_column(Text)
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.field_agent.id"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    label: Mapped[str] = mapped_column(Text)
    post: Mapped[str] = mapped_column(Text, server_default="")
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    arrived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    away_count: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    away: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringDocument(Base):
    __tablename__ = "securing_document"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    securing_id: Mapped[uuid.UUID] = _securing_fk()
    name: Mapped[str] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    size: Mapped[int] = mapped_column(Integer)
    storage_key: Mapped[str] = mapped_column(Text, unique=True)
    digest: Mapped[str] = mapped_column(Text)
    visibility: Mapped[str] = mapped_column(Text, server_default="commander")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringCase(Base):
    __tablename__ = "securing_case"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    securing_id: Mapped[uuid.UUID] = _securing_fk()
    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(Text)
    severity: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    count: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    post: Mapped[str] = mapped_column(Text, server_default="")
    note: Mapped[str | None] = mapped_column(Text)
    outcome: Mapped[str] = mapped_column(Text, server_default="treated")
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    author: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringLog(Base):
    __tablename__ = "securing_log"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    securing_id: Mapped[uuid.UUID] = _securing_fk()
    client_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), unique=True)
    key: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    kind: Mapped[str] = mapped_column(Text)
    text: Mapped[str | None] = mapped_column(Text)
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("programme.securing_resource.id", ondelete="SET NULL")
    )
    figure: Mapped[int | None] = mapped_column(Integer)
    source: Mapped[str] = mapped_column(Text)
    author: Mapped[str] = mapped_column(Text)
    author_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringReport(Base):
    __tablename__ = "securing_report"
    __table_args__ = _S

    securing_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("programme.securing.id", ondelete="CASCADE"), primary_key=True
    )
    state: Mapped[str] = mapped_column(Text, server_default="draft")
    narrative: Mapped[str] = mapped_column(Text, server_default="")
    difficulties: Mapped[str] = mapped_column(Text, server_default="")
    recommendations: Mapped[str] = mapped_column(Text, server_default="")
    attendance: Mapped[int | None] = mapped_column(Integer)
    photos: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    signed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    signed_by: Mapped[str | None] = mapped_column(Text)
    signed_by_name: Mapped[str | None] = mapped_column(Text)
    device_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.staff_device.id"))
    signature: Mapped[str | None] = mapped_column(Text)
    snapshot: Mapped[dict[str, Any] | None] = mapped_column(JSONB)
    digest: Mapped[str | None] = mapped_column(Text)
    returned_note: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SecuringLesson(Base):
    __tablename__ = "securing_lesson"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    securing_id: Mapped[uuid.UUID] = _securing_fk()
    kind: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    owner: Mapped[str | None] = mapped_column(Text)
    due_on: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, server_default="open")
    proof: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
