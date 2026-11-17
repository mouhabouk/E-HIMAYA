import uuid
from datetime import datetime

from sqlalchemy import Boolean, DateTime, ForeignKey, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class FeatureRule(Base):
    """A grant or a hiding of a catalogue feature for one account or one role (L4 §8), set by the administrator."""

    __tablename__ = "feature_rule"
    __table_args__ = {"schema": "access"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    feature_key: Mapped[str] = mapped_column(Text)
    # grant | hide | suspend (a whole system, 2026-11-13)
    effect: Mapped[str] = mapped_column(Text)
    # user (target = the account's subject) | role (target = the role)
    target_kind: Mapped[str] = mapped_column(Text)
    target: Mapped[str] = mapped_column(Text)
    target_name: Mapped[str | None] = mapped_column(Text)
    # A role rule limited to one gouvernorat; None = every gouvernorat.
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    reason: Mapped[str] = mapped_column(Text)
    starts_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_name: Mapped[str | None] = mapped_column(Text)
    revoke_reason: Mapped[str | None] = mapped_column(Text)
    # Written by the grant of a profile (OS3, migration 0102): revoked together with the other rules of the grant.
    profile_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("access.feature_profile.id", ondelete="SET NULL")
    )
    profile_assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    # A suspended system's message to its users, {"ar", "fr", "en"} (migration 0108).
    message: Mapped[dict[str, str] | None] = mapped_column(JSONB(none_as_null=True))


class FeatureProfile(Base):
    """A named set of pages, each read only or read and write, granted in one go (Yamen 2026-11-11)."""

    __tablename__ = "feature_profile"
    __table_args__ = {"schema": "access"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text, unique=True)
    description: Mapped[str | None] = mapped_column(Text)
    # [{"page": "<page key>", "mode": "read" | "write"}]
    items: Mapped[list[dict[str, str]]] = mapped_column(JSONB, server_default="[]")
    builtin: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Audience(Base):
    """A group of agents a rule reaches (Yamen 2026-11-17): a centre, a team or a named list, set by the administrator.

    A team named by ``team_label`` also takes in, as they come and go, the field agents of its gouvernorat whose shift
    carries that label (``ops.field_agent.shift_label``)."""

    __tablename__ = "audience"
    __table_args__ = {"schema": "access"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    # centre | team | list
    kind: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    team_label: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class AudienceMember(Base):
    """An account (its subject) in a group, chosen by the administrator."""

    __tablename__ = "audience_member"
    __table_args__ = {"schema": "access"}

    audience_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("access.audience.id", ondelete="CASCADE"), primary_key=True
    )
    subject: Mapped[str] = mapped_column(Text, primary_key=True)
    subject_name: Mapped[str | None] = mapped_column(Text)
    added_by_name: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
