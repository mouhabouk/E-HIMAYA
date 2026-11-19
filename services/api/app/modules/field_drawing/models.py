"""The shared intervention field map, OS26 (migration ``0139_field_drawing``)."""

import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_SCHEMA = {"schema": "ops"}


class Symbol(Base):
    """A civil-protection symbol of the list the system administrator sets."""

    __tablename__ = "field_symbol"
    __table_args__ = _SCHEMA

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name_ar: Mapped[str] = mapped_column(Text)
    name_fr: Mapped[str] = mapped_column(Text)
    name_en: Mapped[str] = mapped_column(Text)
    colour: Mapped[str] = mapped_column(Text)
    shape: Mapped[str] = mapped_column(Text)
    counted: Mapped[bool] = mapped_column(Boolean, server_default="false")
    hot: Mapped[bool] = mapped_column(Boolean, server_default="false")
    position: Mapped[int] = mapped_column(SmallInteger, server_default="100")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)


class Drawing(Base):
    """A symbol drawn on an intervention."""

    __tablename__ = "field_drawing"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    symbol: Mapped[str] = mapped_column(Text, ForeignKey("ops.field_symbol.key"))
    shape: Mapped[object] = mapped_column(Geography("GEOMETRY", srid=4326))
    text: Mapped[str | None] = mapped_column(Text)
    count: Mapped[int | None] = mapped_column(SmallInteger)
    by_kind: Mapped[str] = mapped_column(Text)
    by_subject: Mapped[str] = mapped_column(Text)
    by_name: Mapped[str | None] = mapped_column(Text)
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.assignment.id"))
    device_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    drawn_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    client_uid: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    late: Mapped[bool] = mapped_column(Boolean, server_default="false")
    aw_marker_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("aw.marker.id"))
    deleted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    deleted_by_name: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")


class Event(Base):
    """A line of the history of the map: a drawing added, edited or removed (the replay)."""

    __tablename__ = "field_drawing_event"
    __table_args__ = _SCHEMA

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True, autoincrement=True)
    drawing_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.field_drawing.id"))
    incident_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.incident.id"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    kind: Mapped[str] = mapped_column(Text)
    symbol: Mapped[str] = mapped_column(Text)
    shape: Mapped[object | None] = mapped_column(Geography("GEOMETRY", srid=4326))
    text: Mapped[str | None] = mapped_column(Text)
    count: Mapped[int | None] = mapped_column(SmallInteger)
    by_name: Mapped[str | None] = mapped_column(Text)
