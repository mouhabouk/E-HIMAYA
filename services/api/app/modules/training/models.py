"""Continuous training of the agents, OS16 (migration 0132, additions/40-staff-training)."""

import uuid
from datetime import date, datetime
from typing import Any

from sqlalchemy import BigInteger, Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_S = {"schema": "training"}


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _now() -> Mapped[datetime]:
    return mapped_column(DateTime(timezone=True), server_default=func.now())


class Kind(Base):
    """A kind of training ([SIM] until the school gives its own) and what it does."""

    __tablename__ = "kind"
    __table_args__ = _S

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    label_ar: Mapped[str] = mapped_column(Text)
    label_fr: Mapped[str] = mapped_column(Text)
    label_en: Mapped[str] = mapped_column(Text)
    assign: Mapped[str] = mapped_column(Text)
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    sort: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = _now()


class Setting(Base):
    """The national rules of the training, [SIM]."""

    __tablename__ = "setting"
    __table_args__ = _S

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    assign_days: Mapped[int] = mapped_column(SmallInteger)
    remind_days: Mapped[int] = mapped_column(SmallInteger)
    alert_days: Mapped[int] = mapped_column(SmallInteger)
    pass_pct: Mapped[int] = mapped_column(SmallInteger)
    max_attempts: Mapped[int] = mapped_column(SmallInteger)
    quiz_size: Mapped[int] = mapped_column(SmallInteger)
    validity_months: Mapped[int] = mapped_column(SmallInteger)
    campaign_repeat: Mapped[int] = mapped_column(SmallInteger)
    library_rev: Mapped[int] = mapped_column(BigInteger, server_default="0")
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = _now()


class UnitHead(Base):
    """The agent who heads a centre and receives the alerts of its agents."""

    __tablename__ = "unit_head"
    __table_args__ = _S

    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"), primary_key=True)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    agent_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    set_by_name: Mapped[str | None] = mapped_column(Text)
    set_at: Mapped[datetime] = _now()


class Topic(Base):
    """An axis of the library (a tree of at most three levels): its lessons, questions and media point to it."""

    __tablename__ = "topic"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    key: Mapped[str | None] = mapped_column(Text)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    parent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("training.topic.id"))
    name_ar: Mapped[str] = mapped_column(Text)
    name_fr: Mapped[str | None] = mapped_column(Text)
    name_en: Mapped[str | None] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    skill_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    sort: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    visibility: Mapped[str] = mapped_column(Text, server_default="shown")
    visibility_reason: Mapped[str | None] = mapped_column(Text)
    visibility_by_name: Mapped[str | None] = mapped_column(Text)
    visibility_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now()


class Media(Base):
    """A short video or a PDF of the library."""

    __tablename__ = "media"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    skill_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    kind_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    topic_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    source: Mapped[str | None] = mapped_column(Text)
    upload_id: Mapped[str | None] = mapped_column(Text)
    object_key: Mapped[str | None] = mapped_column(Text)
    mobile_key: Mapped[str | None] = mapped_column(Text)
    thumb_key: Mapped[str | None] = mapped_column(Text)
    content_type: Mapped[str] = mapped_column(Text)
    sha256: Mapped[str] = mapped_column(Text)
    bytes: Mapped[int] = mapped_column(BigInteger)
    mobile_bytes: Mapped[int | None] = mapped_column(BigInteger)
    duration_s: Mapped[int | None] = mapped_column(Integer)
    pages: Mapped[int | None] = mapped_column(Integer)
    chapters: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    version: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    replaces_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    state: Mapped[str] = mapped_column(Text, server_default="uploading")
    visibility: Mapped[str] = mapped_column(Text, server_default="shown")
    visibility_reason: Mapped[str | None] = mapped_column(Text)
    visibility_by_name: Mapped[str | None] = mapped_column(Text)
    visibility_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    published: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now()


class Lesson(Base):
    """A short lesson: paragraphs, media and the rules of its quiz."""

    __tablename__ = "lesson"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(Text)
    summary: Mapped[str | None] = mapped_column(Text)
    skill_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    min_level: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    kind_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    topic_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    minutes: Mapped[int] = mapped_column(SmallInteger, server_default="8")
    paragraphs: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    media_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    pass_pct: Mapped[int | None] = mapped_column(SmallInteger)
    quiz_size: Mapped[int | None] = mapped_column(SmallInteger)
    max_attempts: Mapped[int | None] = mapped_column(SmallInteger)
    validity_months: Mapped[int | None] = mapped_column(SmallInteger)
    offline: Mapped[bool] = mapped_column(Boolean, server_default="true")
    pending: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    pending_by_name: Mapped[str | None] = mapped_column(Text)
    pending_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    state: Mapped[str] = mapped_column(Text, server_default="draft")
    visibility: Mapped[str] = mapped_column(Text, server_default="shown")
    visibility_reason: Mapped[str | None] = mapped_column(Text)
    visibility_by_name: Mapped[str | None] = mapped_column(Text)
    visibility_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = _now()


class Question(Base):
    """A question of the bank with its answer."""

    __tablename__ = "question"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    skill_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    topic_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    text: Mapped[str] = mapped_column(Text)
    options: Mapped[list[str]] = mapped_column(JSONB)
    correct: Mapped[int] = mapped_column(SmallInteger)
    explanation: Mapped[str | None] = mapped_column(Text)
    ref: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    tags: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    difficulty: Mapped[str] = mapped_column(Text, server_default="medium")
    origin: Mapped[str] = mapped_column(Text)
    review: Mapped[str] = mapped_column(Text, server_default="approved")
    review_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_by_name: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    pending: Mapped[dict[str, Any] | None] = mapped_column(JSONB(none_as_null=True))
    pending_by_name: Mapped[str | None] = mapped_column(Text)
    pending_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    visibility: Mapped[str] = mapped_column(Text, server_default="shown")
    visibility_reason: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    updated_at: Mapped[datetime] = _now()


class LessonQuestion(Base):
    __tablename__ = "lesson_question"
    __table_args__ = _S

    lesson_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("training.lesson.id"), primary_key=True)
    question_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("training.question.id"), primary_key=True
    )
    position: Mapped[int] = mapped_column(SmallInteger, server_default="0")


class Campaign(Base):
    """Lessons sent to a target with a due date (after an intervention, a protocol change, a season)."""

    __tablename__ = "campaign"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger)
    title: Mapped[str] = mapped_column(Text)
    source_kind: Mapped[str] = mapped_column(Text)
    source_ref: Mapped[str | None] = mapped_column(Text)
    incident_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    lesson_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    skill_keys: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    unit_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    agent_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    target_gouvernorats: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default="{}")
    due: Mapped[date] = mapped_column(Date)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    assigned: Mapped[int] = mapped_column(Integer, server_default="0")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Assignment(Base):
    """A lesson an agent must take, why, and by when."""

    __tablename__ = "assignment"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    agent_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    lesson_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("training.lesson.id"))
    reason: Mapped[str] = mapped_column(Text)
    campaign_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    skill_key: Mapped[str | None] = mapped_column(Text)
    cert_expires: Mapped[date | None] = mapped_column(Date)
    assigned_at: Mapped[datetime] = _now()
    due: Mapped[date | None] = mapped_column(Date)
    state: Mapped[str] = mapped_column(Text, server_default="open")
    done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    best_pct: Mapped[int | None] = mapped_column(SmallInteger)
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    failed_alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_reason: Mapped[str | None] = mapped_column(Text)


class Attempt(Base):
    """A quiz taken, with a snapshot of its questions (a question edited later keeps the version answered)."""

    __tablename__ = "attempt"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    agent_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    lesson_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("training.lesson.id"))
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    local_id: Mapped[str] = mapped_column(Text)
    practice: Mapped[bool] = mapped_column(Boolean, server_default="false")
    taken_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime] = _now()
    answers: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    score_pct: Mapped[int] = mapped_column(SmallInteger)
    passed: Mapped[bool] = mapped_column(Boolean)


class Slot(Base):
    """A training time booked inside a duty of a centre (optional)."""

    __tablename__ = "slot"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    unit_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minutes: Mapped[int] = mapped_column(SmallInteger, server_default="25")
    lesson_ids: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="planned")
    cancelled_reason: Mapped[str | None] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = _now()


class Suggestion(Base):
    """What the local tools propose, accepted or dismissed by a person."""

    __tablename__ = "suggestion"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    kind: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    detail: Mapped[str | None] = mapped_column(Text)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    lesson_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    state: Mapped[str] = mapped_column(Text, server_default="open")
    reason: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = _now()


class DeviceSync(Base):
    """The revision of the library a phone last downloaded."""

    __tablename__ = "device_sync"
    __table_args__ = _S

    device_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.staff_device.id"), primary_key=True
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger)
    rev: Mapped[int] = mapped_column(BigInteger)
    lessons: Mapped[int] = mapped_column(Integer, server_default="0")
    media: Mapped[int] = mapped_column(Integer, server_default="0")
    synced_at: Mapped[datetime] = _now()
