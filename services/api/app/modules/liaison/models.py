"""Informing the partner bodies by phone, OS20 (migration ``0106_liaison``, docs/phase-os20/design-os20.md)."""

import uuid
from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, LargeBinary, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.db import Base

_SCHEMA = {"schema": "liaison"}


class Body(Base):
    """A body of the contact system. No gouvernorat: a national body, kept by the central room."""

    __tablename__ = "body"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    category: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text, server_default="external")
    agency: Mapped[str | None] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    domain: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    # Data sync step 3: the map feature this place is (the map is its one source; the position follows it).
    feature_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("geo.layer_feature.id", ondelete="SET NULL")
    )
    public_phone: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="active")
    # OS20-1: two_way, notify, trial [SIM] or phone (the default, OS20 as it was).
    channel: Mapped[str] = mapped_column(Text, server_default="phone")
    origin_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    # Crisis management (0148): "contacted" (the default, by phone) or "inside" the platform; the sysadmin decides.
    mode: Mapped[str] = mapped_column(Text, server_default="contacted")
    # «ء-حماية شريك» (0173): the body's tone inside the royal frame (empty: the royal colour alone).
    colour: Mapped[str | None] = mapped_column(Text)
    country: Mapped[str | None] = mapped_column(Text)
    diplomatic_contact: Mapped[str | None] = mapped_column(Text)
    mode_changed_by_name: Mapped[str | None] = mapped_column(Text)
    mode_changed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    mode_reason: Mapped[str | None] = mapped_column(Text)
    # Phase 3c (0152): the most accounts the body may hold at once (waiting or active), set by the system administrator.
    accounts_cap: Mapped[int | None] = mapped_column(SmallInteger)
    # Self-audit item 9 (0158): the institution this body is; its address, position, feature and phone follow it.
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="SET NULL")
    )


class BodyAccount(Base):
    """A member of a partner body inside the platform (0150): asked for on the body's behalf, decided by the system
    administrator; accepted, a staff account of the role partner_body (``account_id``)."""

    __tablename__ = "body_account"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    full_name: Mapped[str] = mapped_column(Text)
    username: Mapped[str] = mapped_column(Text)
    email: Mapped[str | None] = mapped_column(Text)
    phone: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str | None] = mapped_column(Text)
    sub_unit: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    account_id: Mapped[str | None] = mapped_column(Text)
    reason: Mapped[str | None] = mapped_column(Text)
    requested_by: Mapped[str] = mapped_column(Text)
    requested_by_name: Mapped[str | None] = mapped_column(Text)
    requested_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    # Phase 3c (0152): the body's accounts manager (one per body), named by the system administrator.
    manager: Mapped[bool] = mapped_column(Boolean, server_default="false")
    manager_proposed_by: Mapped[str | None] = mapped_column(Text)
    manager_named_by_name: Mapped[str | None] = mapped_column(Text)
    manager_named_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # "room" (entered by the room) or "manager" (submitted by the body's accounts manager).
    requested_via: Mapped[str] = mapped_column(Text, server_default="room")
    # Partner app (0174): the member's key for its signed EH4 text messages, and the last one applied (replays).
    sms_key: Mapped[str | None] = mapped_column("sms_key_enc", EncryptedText("liaison.body_account.sms_key"))
    sms_last_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class BodyDevice(Base):
    """The push token of a partner body member's phone (0151), read by the server alone when a directive is issued."""

    __tablename__ = "body_device"
    __table_args__ = _SCHEMA

    push_token: Mapped[str] = mapped_column(Text, primary_key=True)
    account_id: Mapped[str] = mapped_column(Text)
    platform: Mapped[str] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Official(Base):
    """An official of a body, in calling order. The gouvernorat is copied from the body by a trigger."""

    __tablename__ = "official"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    name: Mapped[str] = mapped_column(Text)
    role: Mapped[str | None] = mapped_column(Text)
    phones: Mapped[list[str]] = mapped_column(ARRAY(Text))
    email: Mapped[str | None] = mapped_column(Text)
    duty: Mapped[str | None] = mapped_column(Text)
    position: Mapped[int] = mapped_column(SmallInteger, server_default="1")
    status: Mapped[str] = mapped_column(Text, server_default="active")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)


class IncidentLevel(Base):
    """Level 1 (handled in the room) or 2 (bodies informed) of a report."""

    __tablename__ = "incident_level"
    __table_args__ = _SCHEMA

    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE"), primary_key=True
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    level: Mapped[int] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(Text)
    set_by_name: Mapped[str | None] = mapped_column(Text)
    set_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Party(Base):
    """A body informed of a report. Names are copied: the history reads the same after the contact system changes."""

    __tablename__ = "party"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    official_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.official.id", ondelete="SET NULL")
    )
    body_name: Mapped[str] = mapped_column(Text)
    official_name: Mapped[str | None] = mapped_column(Text)
    official_role: Mapped[str | None] = mapped_column(Text)
    suggested: Mapped[bool] = mapped_column(Boolean, server_default="false")
    reason: Mapped[str | None] = mapped_column(Text)
    added_by_name: Mapped[str | None] = mapped_column(Text)
    added_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    removed_by_name: Mapped[str | None] = mapped_column(Text)


class Call(Base):
    """A call to a party: its result, what was asked and promised, the expected arrival, a follow-up."""

    __tablename__ = "call"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    party_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.party.id", ondelete="CASCADE"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    official_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.official.id", ondelete="SET NULL")
    )
    official_name: Mapped[str | None] = mapped_column(Text)
    number: Mapped[str] = mapped_column(Text)
    via: Mapped[str] = mapped_column(Text)
    telephony_call_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("telephony.call.id", ondelete="SET NULL")
    )
    duration_s: Mapped[int | None] = mapped_column(Integer)
    result: Mapped[str] = mapped_column(Text)
    asked: Mapped[str | None] = mapped_column(Text)
    promised: Mapped[str | None] = mapped_column(Text)
    eta_min: Mapped[int | None] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(Text)
    follow_up_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    follow_up_done_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    follow_up_done_by_name: Mapped[str | None] = mapped_column(Text)
    by_subject: Mapped[str] = mapped_column(Text)
    by_name: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- OS20-1, migration 0136_liaison_exchange


class Agreement(Base):
    """The agreement of a body: endpoint, HMAC key (encrypted), data profile, receipt window, last test."""

    __tablename__ = "agreement"
    __table_args__ = _SCHEMA

    body_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.body.id", ondelete="CASCADE"), primary_key=True
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    reference: Mapped[str | None] = mapped_column(Text)
    signed_on: Mapped[date | None] = mapped_column(Date)
    endpoint: Mapped[str | None] = mapped_column(Text)
    key_id: Mapped[str | None] = mapped_column(Text)
    key_enc: Mapped[bytes | None] = mapped_column(LargeBinary)
    key_expires_on: Mapped[date | None] = mapped_column(Date)
    profile: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    receipt_window_s: Mapped[int] = mapped_column(SmallInteger, server_default="60")
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="3")
    tested_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    test_ok: Mapped[bool | None] = mapped_column(Boolean)
    test_detail: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")


class Share(Base):
    """A report shared with a party (one per party), its state and the partner's answers."""

    __tablename__ = "share"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    party_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.party.id", ondelete="CASCADE"))
    incident_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    channel: Mapped[str] = mapped_column(Text)
    fields: Mapped[list[str]] = mapped_column(ARRAY(Text))
    reason: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="pending")
    sent_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    accepted_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    means: Mapped[str | None] = mapped_column(Text)
    eta_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    en_route_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    on_scene_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    declined_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    declined_reason: Mapped[str | None] = mapped_column(Text)
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    call_bar_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    by_name: Mapped[str | None] = mapped_column(Text)
    # Hand-over (0175): the room hands the report over to the body (``handover``), what, and when.
    purpose: Mapped[str] = mapped_column(Text, server_default="inform")
    handover_what: Mapped[str | None] = mapped_column(Text)
    handed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Message(Base):
    """A short message of a share, either way."""

    __tablename__ = "message"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    # A share's message, or (0172) a request's between two bodies: one of the two.
    share_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.share.id", ondelete="CASCADE")
    )
    inbound_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.inbound.id", ondelete="CASCADE")
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    # A share: out from the room, in from the body. A request: in from the body that asked, out from the asked side.
    direction: Mapped[str] = mapped_column(Text)
    text: Mapped[str] = mapped_column(Text)
    by_name: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Exchange(Base):
    """Every message sent to or received from a body, as it went."""

    __tablename__ = "exchange"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    body_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    share_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.share.id", ondelete="SET NULL")
    )
    message_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.message.id", ondelete="SET NULL")
    )
    direction: Mapped[str] = mapped_column(Text)
    event: Mapped[str] = mapped_column(Text)
    idempotency_key: Mapped[str] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB)
    signature_ok: Mapped[bool | None] = mapped_column(Boolean)
    delivery: Mapped[str] = mapped_column(Text, server_default="pending")
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    next_attempt_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    received_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    error: Mapped[str | None] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    by_name: Mapped[str | None] = mapped_column(Text)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Inbound(Base):
    """An incident or a support request a body offers the room; nothing enters without an agent's decision."""

    __tablename__ = "inbound"
    __table_args__ = _SCHEMA

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    body_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    exchange_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("liaison.exchange.id", ondelete="SET NULL")
    )
    kind: Mapped[str] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    address: Mapped[str | None] = mapped_column(Text)
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    their_ref: Mapped[str | None] = mapped_column(Text)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    state: Mapped[str] = mapped_column(Text, server_default="new")
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    report_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("reports.report.id", ondelete="SET NULL")
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    decline_reason: Mapped[str | None] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # «ء-حماية شريك» phase 2 (0172): the body asked (empty: the room) and the member who asked; the asked body's answer
    # with the steps of a share. The room follows a request between two bodies; its own decision stays ``state``.
    to_body_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("liaison.body.id"))
    from_name: Mapped[str | None] = mapped_column(Text)
    answer_state: Mapped[str | None] = mapped_column(Text)
    answered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answer_means: Mapped[str | None] = mapped_column(Text)
    answer_eta_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    answer_reason: Mapped[str | None] = mapped_column(Text)
    answered_by_name: Mapped[str | None] = mapped_column(Text)
    # Hand-over (0175): the request this one hands over (a share or an offer), and what it hands over.
    handover_of: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True))
    handover_what: Mapped[str | None] = mapped_column(Text)
