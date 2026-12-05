"""Daily, weekly and monthly programmes of every gouvernorat (phase PL2, docs/phase-pl/design-plans.md §3)."""

import uuid
from datetime import date, datetime, time
from typing import Any

from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger, Text, Time, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


def _uuid_pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


class Setting(Base):
    """How a gouvernorat approves its programmes."""

    __tablename__ = "setting"
    __table_args__ = {"schema": "sched"}

    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    approval: Mapped[str] = mapped_column(Text, server_default="head")
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # OS4: the rules of shift swaps, open shifts and attendance of the gouvernorat ([SIM] until the Office's own).
    exchange_approval: Mapped[str] = mapped_column(Text, server_default="room_chief")
    min_rest_h: Mapped[int] = mapped_column(SmallInteger, server_default="24")
    max_swaps_month: Mapped[int] = mapped_column(SmallInteger, server_default="2")
    notice_h: Mapped[int] = mapped_column(SmallInteger, server_default="12")
    volunteers_fill: Mapped[bool] = mapped_column(Boolean, server_default="false")
    widen_after_min: Mapped[int] = mapped_column(SmallInteger, server_default="30")
    checkin_method: Mapped[str] = mapped_column(Text, server_default="code_or_place")
    checkin_radius_m: Mapped[int] = mapped_column(SmallInteger, server_default="200")
    late_after_min: Mapped[int] = mapped_column(SmallInteger, server_default="15")
    absent_after_min: Mapped[int] = mapped_column(SmallInteger, server_default="60")
    rules_updated_by_name: Mapped[str | None] = mapped_column(Text)
    rules_updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Period(Base):
    """The programme of a gouvernorat for a day, a week or a month."""

    __tablename__ = "period"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    span: Mapped[str] = mapped_column(Text)
    starts_on: Mapped[date] = mapped_column(Date)
    ends_on: Mapped[date] = mapped_column(Date)
    status: Mapped[str] = mapped_column(Text, server_default="draft")
    approval: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str] = mapped_column(Text, server_default="")
    return_reason: Mapped[str | None] = mapped_column(Text)
    submitted_by_name: Mapped[str | None] = mapped_column(Text)
    submitted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    approved_by_name: Mapped[str | None] = mapped_column(Text)
    approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    centre_approved_by_name: Mapped[str | None] = mapped_column(Text)
    centre_approved_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    created_by: Mapped[str | None] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Item(Base):
    """An activity of a programme and its follow-up."""

    __tablename__ = "item"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    period_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.period.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    series_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    activity: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    on_date: Mapped[date] = mapped_column(Date)
    starts_at: Mapped[time | None] = mapped_column(Time)
    ends_at: Mapped[time | None] = mapped_column(Time)
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    place: Mapped[str] = mapped_column(Text, server_default="")
    responsible: Mapped[str] = mapped_column(Text, server_default="")
    staff_count: Mapped[int | None] = mapped_column(Integer)
    resources: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    plan_document_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("register.document.id"))
    notes: Mapped[str] = mapped_column(Text, server_default="")
    # The suggestion (AI3) the activity was accepted from: it keeps the AI label.
    suggestion_key: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="planned")
    status_reason: Mapped[str | None] = mapped_column(Text)
    status_manual: Mapped[bool] = mapped_column(Boolean, server_default="false")
    status_by_name: Mapped[str | None] = mapped_column(Text)
    status_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Self-audit item 10 (0160): the securing this activity is; the activity follows it.
    securing_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("programme.securing.id", ondelete="SET NULL")
    )


class SuggestionDismissal(Base):
    """A suggested activity (AI3) the room set aside for one programme, with its reason."""

    __tablename__ = "suggestion_dismissal"
    __table_args__ = {"schema": "sched"}

    period_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sched.period.id", ondelete="CASCADE"), primary_key=True
    )
    key: Mapped[str] = mapped_column(Text, primary_key=True)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    reason: Mapped[str] = mapped_column(Text, server_default="")
    dismissed_by_name: Mapped[str | None] = mapped_column(Text)
    dismissed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Template(Base):
    """A programme kept under a name, its activities placed by their day in the period (0 is the first day)."""

    __tablename__ = "template"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    span: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    items: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- OS4: the named crew, swaps, open shifts, attendance


class DutySlot(Base):
    """A post of the crew of a duty activity (leader, driver, medic ...) and the staff member who holds it."""

    __tablename__ = "duty_slot"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.item.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    position: Mapped[int] = mapped_column(SmallInteger)
    post: Mapped[str] = mapped_column(Text)
    skill_key: Mapped[str | None] = mapped_column(Text, ForeignKey("inv.category.key"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    # Whom the approved programme named before the first swap or open shift changed the post.
    planned_agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    changed_kind: Mapped[str | None] = mapped_column(Text)
    changed_by_name: Mapped[str | None] = mapped_column(Text)
    changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Exchange(Base):
    """A swap asked by an agent, or an open shift posted by the head of the room."""

    __tablename__ = "exchange"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    kind: Mapped[str] = mapped_column(Text)
    slot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.duty_slot.id", ondelete="CASCADE"))
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.item.id", ondelete="CASCADE"))
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id"))
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ends_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    from_agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    to_agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    any_agent: Mapped[bool] = mapped_column(Boolean, server_default="false")
    status: Mapped[str] = mapped_column(Text)
    reason: Mapped[str] = mapped_column(Text, server_default="")
    rules: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    asked_by: Mapped[str] = mapped_column(Text)
    asked_by_name: Mapped[str | None] = mapped_column(Text)
    asked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decision_reason: Mapped[str | None] = mapped_column(Text)
    widened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ExchangeSignup(Base):
    __tablename__ = "exchange_signup"
    __table_args__ = {"schema": "sched"}

    exchange_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("sched.exchange.id", ondelete="CASCADE"), primary_key=True
    )
    agent_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("inv.agent.id", ondelete="CASCADE"), primary_key=True
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    signed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Attendance(Base):
    """The confirmation of a post at the start of its duty; the position of the tap is never kept."""

    __tablename__ = "attendance"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    slot_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.duty_slot.id", ondelete="CASCADE"))
    item_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("sched.item.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    state: Mapped[str] = mapped_column(Text, server_default="pending")
    method: Mapped[str | None] = mapped_column(Text)
    checked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    late: Mapped[bool] = mapped_column(Boolean, server_default="false")
    distance_m: Mapped[int | None] = mapped_column(Integer)
    by_name: Mapped[str | None] = mapped_column(Text)
    late_alerted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    absent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CrewLookup(Base):
    """A look at «who was on the vehicle» or «where was this agent» on a day: personal data read on purpose."""

    __tablename__ = "crew_lookup"
    __table_args__ = {"schema": "sched"}

    id: Mapped[uuid.UUID] = _uuid_pk()
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    agent_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("inv.agent.id"))
    on_date: Mapped[date] = mapped_column(Date)
    looked_by: Mapped[str] = mapped_column(Text)
    looked_by_name: Mapped[str | None] = mapped_column(Text)
    looked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
