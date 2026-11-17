"""Field survey, FS1 (migration 0121, docs/phase-fs/design-fs.md)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import ARRAY, Boolean, DateTime, Float, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


class SurveyLayer(Base):
    __tablename__ = "layer"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    key: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[str] = mapped_column(Text)
    one: Mapped[str] = mapped_column(Text)
    colour: Mapped[str] = mapped_column(Text, server_default="#1565C0")
    icon: Mapped[str] = mapped_column(Text, server_default="pin")
    radius_m: Mapped[int] = mapped_column(SmallInteger, server_default="50")
    accuracy_m: Mapped[int] = mapped_column(SmallInteger, server_default="30")
    area: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default="{}")
    campaign: Mapped[str] = mapped_column(Text, server_default="")
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    source_layer_key: Mapped[str | None] = mapped_column(Text)
    target_layer_key: Mapped[str | None] = mapped_column(Text)
    team: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    team_names: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    team_can_delete: Mapped[bool] = mapped_column(Boolean, server_default="false")
    status: Mapped[str] = mapped_column(Text, server_default="open")
    published_version: Mapped[int] = mapped_column(Integer, server_default="0")
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published_by_name: Mapped[str | None] = mapped_column(Text)
    shown: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Preset(Base):
    """A kind of layer in the settings: its name, merge distance and card fields."""

    __tablename__ = "preset"
    __table_args__ = {"schema": "survey"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str] = mapped_column(Text)
    radius_m: Mapped[int] = mapped_column(SmallInteger)
    fields: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TeamGroup(Base):
    __tablename__ = "team_group"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    name: Mapped[str] = mapped_column(Text, unique=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class TeamMember(Base):
    __tablename__ = "team_member"
    __table_args__ = {"schema": "survey"}

    group_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("survey.team_group.id", ondelete="CASCADE"), primary_key=True
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("inv.agent.id", ondelete="CASCADE"), primary_key=True
    )


class Assignee(Base):
    __tablename__ = "assignee"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    layer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("survey.layer.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text)
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    group_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("survey.team_group.id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Point(Base):
    __tablename__ = "point"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    layer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("survey.layer.id", ondelete="CASCADE"))
    number: Mapped[int] = mapped_column(Integer)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float | None] = mapped_column(Float)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    delegation_id: Mapped[int | None] = mapped_column(Integer, ForeignKey("geo.delegation.id"))
    values: Mapped[dict[str, Any]] = mapped_column("values", JSONB, server_default="{}")
    origin: Mapped[str] = mapped_column(Text)
    feature_ref: Mapped[str | None] = mapped_column(Text)
    seed_capture_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    locked: Mapped[bool] = mapped_column(Boolean, server_default="false")
    place_fixed: Mapped[bool] = mapped_column(Boolean, server_default="false")
    state: Mapped[str] = mapped_column(Text, server_default="proposed")
    moved_from: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Data sync (0127): the place of the source layer was corrected on the map, its card and position came over.
    source_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    source_synced_by: Mapped[str | None] = mapped_column(Text)


class Capture(Base):
    __tablename__ = "capture"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    client_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), unique=True)
    layer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("survey.layer.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    agent_name: Mapped[str | None] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    accuracy_m: Mapped[float] = mapped_column(Float)
    captured_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    values: Mapped[dict[str, Any]] = mapped_column("values", JSONB, server_default="{}")
    status: Mapped[str] = mapped_column(Text, server_default="ok")
    weak_decision: Mapped[str | None] = mapped_column(Text)
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    point_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("survey.point.id", ondelete="SET NULL")
    )
    pinned: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Conflict(Base):
    __tablename__ = "conflict"
    __table_args__ = {"schema": "survey"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    key: Mapped[str] = mapped_column(Text, unique=True)
    kind: Mapped[str] = mapped_column(Text)
    layer_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("survey.layer.id", ondelete="CASCADE"))
    point_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("survey.point.id", ondelete="CASCADE")
    )
    other_point_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("survey.point.id", ondelete="CASCADE")
    )
    capture_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("survey.capture.id", ondelete="CASCADE")
    )
    distance_m: Mapped[float | None] = mapped_column(Float)
    detail: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    status: Mapped[str] = mapped_column(Text, server_default="open")
    resolution: Mapped[str | None] = mapped_column(Text)
    resolved_by_name: Mapped[str | None] = mapped_column(Text)
    resolved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
