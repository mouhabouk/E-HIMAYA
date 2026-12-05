import uuid
from datetime import datetime
from typing import Any

from geoalchemy2 import Geography, Geometry
from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, LargeBinary, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_SCHEMA = {"schema": "notify"}


class Device(Base):
    """A phone that receives pushes: FCM token, owner account, coarse position for location alerts."""

    __tablename__ = "device"
    __table_args__ = _SCHEMA

    token: Mapped[str] = mapped_column(Text, primary_key=True)
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="CASCADE")
    )
    platform: Mapped[str] = mapped_column(Text)
    locale: Mapped[str] = mapped_column(Text, server_default="ar")
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    # F-APP-38 (phase P4d): "the team is on its way / has arrived" pushes, which the citizen may turn off.
    team_notices: Mapped[bool] = mapped_column(Boolean, server_default="true")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Message(Base):
    """An informational notification (FR-C-17) or an urgent geographic alert (FR-C-18)."""

    __tablename__ = "message"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    kind: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="draft")
    title: Mapped[dict[str, str]] = mapped_column(JSONB)
    body: Mapped[dict[str, str]] = mapped_column(JSONB)
    channels: Mapped[list[str]] = mapped_column(ARRAY(Text))
    topic: Mapped[str | None] = mapped_column(Text)
    audience: Mapped[str | None] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="SET NULL")
    )
    severity: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    hazard: Mapped[str | None] = mapped_column(Text)
    # A drawn polygon, or the union of the chosen délégations (phase M): a MultiPolygon from migration 0080.
    area_polygon: Mapped[object | None] = mapped_column(Geometry("MULTIPOLYGON", srid=4326))
    delegation_ids: Mapped[list[int]] = mapped_column(ARRAY(Integer), server_default="{}")
    expires_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    gouvernorat_codes: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger), server_default="{}")
    creator_scope: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    published_by: Mapped[str | None] = mapped_column(Text)
    published_by_name: Mapped[str | None] = mapped_column(Text)
    published_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    cancelled_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    # Four eyes (phase 10 §5.1): last editor, emergency override and the acknowledgement afterwards.
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    single_reviewer: Mapped[bool] = mapped_column(Boolean, server_default="false")
    emergency_reason: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_by_name: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # Phase P2b: an "organizations" message for some kinds only, and the read acknowledgement it asks for.
    org_kinds: Mapped[list[str]] = mapped_column(ARRAY(Text), server_default="{}")
    ack_required: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # OS1 (migration 0115): the CAP fields the editor may fill (left empty, ``cap.py`` proposes them from the hazard),
    # and what the people should do, per language.
    cap_urgency: Mapped[str | None] = mapped_column(Text)
    cap_certainty: Mapped[str | None] = mapped_column(Text)
    cap_response: Mapped[str | None] = mapped_column(Text)
    instruction: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")


class CapAlert(Base):
    """One CAP 1.2 message as it was built and served (OS1, migration 0115); never rewritten."""

    __tablename__ = "cap_alert"
    __table_args__ = _SCHEMA

    identifier: Mapped[str] = mapped_column(Text, primary_key=True)
    source: Mapped[str] = mapped_column(Text)
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notify.message.id", ondelete="CASCADE")
    )
    coastal_alert_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("coastal.alert.id", ondelete="CASCADE")
    )
    msg_type: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text)
    sent: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    expires: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    headline: Mapped[str] = mapped_column(Text)
    xml: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CapPartner(Base):
    """A partner reading the CAP feed with its own key while the public feed is closed (only the key's hash)."""

    __tablename__ = "cap_partner"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text)
    key_hash: Mapped[bytes] = mapped_column(LargeBinary, unique=True)
    key_last4: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_name: Mapped[str | None] = mapped_column(Text)
    last_read_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class OrgAck(Base):
    """An institution confirms it has read a message that asks for it (phase P2b)."""

    __tablename__ = "org_ack"
    __table_args__ = _SCHEMA

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notify.message.id", ondelete="CASCADE"), primary_key=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="CASCADE"), primary_key=True
    )
    acked_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="SET NULL")
    )
    acked_by_name: Mapped[str | None] = mapped_column(Text)
    acked_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OrgReminder(Base):
    """Report 18 (م2): an institution reminded to confirm reading a message, how many times and when last."""

    __tablename__ = "org_reminder"
    __table_args__ = _SCHEMA

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notify.message.id", ondelete="CASCADE"), primary_key=True
    )
    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="CASCADE"), primary_key=True
    )
    reminders: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    reminded_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    reminded_by_name: Mapped[str | None] = mapped_column(Text)


class Dispatch(Base):
    """Fan-out of one message on one channel, resumable from its cursor."""

    __tablename__ = "dispatch"
    __table_args__ = _SCHEMA

    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notify.message.id", ondelete="CASCADE"), primary_key=True
    )
    channel: Mapped[str] = mapped_column(Text, primary_key=True)
    purpose: Mapped[str] = mapped_column(Text, primary_key=True)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    cursor: Mapped[str | None] = mapped_column(Text)
    sent: Mapped[int] = mapped_column(Integer, server_default="0")
    failed: Mapped[int] = mapped_column(Integer, server_default="0")
    lease_until: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    started_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    finished_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)


class Outbox(Base):
    """One push to an account's devices or one e-mail, sent after commit with retries."""

    __tablename__ = "outbox"
    __table_args__ = _SCHEMA

    id: Mapped[int] = mapped_column(BigInteger, primary_key=True)
    channel: Mapped[str] = mapped_column(Text)
    user_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="CASCADE")
    )
    address: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    next_attempt_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    sent_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    last_error: Mapped[str | None] = mapped_column(Text)


class OrgDigest(Base):
    __tablename__ = "digest"
    __table_args__ = {"schema": "org"}

    org_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="CASCADE"), primary_key=True
    )
    fingerprint: Mapped[str] = mapped_column(Text)
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class MessageRevision(Base):
    """Report 19 (إ4): the version of a published alert that an update replaced, kept with who, when and why."""

    __tablename__ = "message_revision"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    message_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("notify.message.id", ondelete="CASCADE")
    )
    version: Mapped[int] = mapped_column(Integer)
    title: Mapped[dict[str, str]] = mapped_column(JSONB)
    body: Mapped[dict[str, str]] = mapped_column(JSONB)
    instruction: Mapped[dict[str, str]] = mapped_column(JSONB, server_default="{}")
    severity: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    reason: Mapped[str] = mapped_column(Text)
    revised_by: Mapped[str] = mapped_column(Text)
    revised_by_name: Mapped[str | None] = mapped_column(Text)
    revised_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
