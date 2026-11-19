"""The link with the Office's Traccar server, its devices and the last fix of each vehicle, OS11 (migration 0135)."""

import uuid
from datetime import datetime

from geoalchemy2 import Geography
from sqlalchemy import Boolean, DateTime, Float, ForeignKey, Integer, Numeric, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.db import Base


class Link(Base):
    """The one link with Traccar: its address, its read-only token (encrypted), the transfer mode the system
    administrator chose (pull by default, or push from Traccar's forwarding with a shared secret kept as a hash) and
    its health."""

    __tablename__ = "link"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, server_default="1")
    base_url: Mapped[str | None] = mapped_column(Text)
    token: Mapped[str | None] = mapped_column("token_enc", EncryptedText("tracking.link.token"))
    enabled: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # "pull": e-Himaya reads /api/positions every poll_s; "push": Traccar posts each position (forward.url).
    mode: Mapped[str] = mapped_column(Text, server_default="pull")
    # SHA-256 of the push secret (shown once to the administrator, written in traccar.xml forward.header).
    push_secret_hash: Mapped[str | None] = mapped_column(Text)
    last_push_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    poll_s: Mapped[int] = mapped_column(SmallInteger, server_default="30")
    silence_s: Mapped[int] = mapped_column(SmallInteger, server_default="120")
    divergence_m: Mapped[int] = mapped_column(SmallInteger, server_default="500")
    down_after_s: Mapped[int] = mapped_column(SmallInteger, server_default="300")
    stale_days: Mapped[int] = mapped_column(SmallInteger, server_default="7")
    server_version: Mapped[str | None] = mapped_column(Text)
    last_ok_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_error: Mapped[str | None] = mapped_column(Text)
    last_error_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_fix_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    down_since: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    devices_synced_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Group(Base):
    """A Traccar group (a gouvernorat or a central department) and the gouvernorat it stands for."""

    __tablename__ = "grp"
    __table_args__ = {"schema": "tracking"}

    traccar_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    name: Mapped[str] = mapped_column(Text)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    # "auto" when found by name, "admin" once the system administrator chose it.
    set_by: Mapped[str] = mapped_column(Text, server_default="auto")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Device(Base):
    """A Traccar device and the vehicle it is on (matched by the Office's internal number, confirmed by the
    administrator). The device's phone number, SIM and network are never stored."""

    __tablename__ = "device"
    __table_args__ = {"schema": "tracking"}

    traccar_id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=False)
    unique_id: Mapped[str] = mapped_column(Text)
    name: Mapped[str] = mapped_column(Text)
    model: Mapped[str | None] = mapped_column(Text)
    category: Mapped[str | None] = mapped_column(Text)
    group_id: Mapped[int | None] = mapped_column(Integer)
    traccar_state: Mapped[str | None] = mapped_column(Text)
    last_update: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    disabled: Mapped[bool] = mapped_column(Boolean, server_default="false")
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="SET NULL"), unique=True
    )
    # "auto" (the internal number), "admin", or None while not matched.
    matched_by: Mapped[str | None] = mapped_column(Text)
    ignored: Mapped[bool] = mapped_column(Boolean, server_default="false")
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    seen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Fix(Base):
    """The last fix of a vehicle from its tracker (only the agreed fields: place, speed, time, motion, engine,
    odometer, voltage, accuracy)."""

    __tablename__ = "fix"
    __table_args__ = {"schema": "tracking"}

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE"), primary_key=True
    )
    device_id: Mapped[int] = mapped_column(Integer)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    kmh: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    course: Mapped[int | None] = mapped_column(SmallInteger)
    motion: Mapped[bool | None] = mapped_column(Boolean)
    ignition: Mapped[bool | None] = mapped_column(Boolean)
    odometer_km: Mapped[float | None] = mapped_column(Numeric(10, 1))
    odometer_source: Mapped[str | None] = mapped_column(Text)
    power_v: Mapped[float | None] = mapped_column(Float)
    sat: Mapped[int | None] = mapped_column(SmallInteger)
    hdop: Mapped[float | None] = mapped_column(Float)
    received_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
