"""The link with the Office's Traccar server, its devices, the last fix of each vehicle, the odometer, the oil, the fuel
vouchers and the settings of the fleet, OS11 (migrations 0136 and 0138), and the stops outside the stations (0142)."""

import uuid
from datetime import date, datetime
from decimal import Decimal

from geoalchemy2 import Geography
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, Numeric, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import JSONB, UUID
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


# ---------------------------------------------------------------- package B (migration 0137): odometer, oil, fuel


class Settings(Base):
    """One row: the oil reminders and the delays, set by the maintenance department (the price of each fuel is in
    ``fuel_type``, migration 0144)."""

    __tablename__ = "settings"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, server_default="1")
    oil_default_km: Mapped[int] = mapped_column(Integer, server_default="10000")
    oil_first_km: Mapped[int] = mapped_column(Integer, server_default="500")
    oil_step_km: Mapped[int] = mapped_column(Integer, server_default="100")
    oil_car_l: Mapped[Decimal] = mapped_column(Numeric(5, 1), server_default="7")
    oil_truck_l: Mapped[Decimal] = mapped_column(Numeric(5, 1), server_default="22")
    voucher_late_days: Mapped[int] = mapped_column(SmallInteger, server_default="7")
    reading_days: Mapped[int] = mapped_column(SmallInteger, server_default="30")
    central_over_days: Mapped[int] = mapped_column(SmallInteger, server_default="7")
    # The fuel month (0143): above this gap between the km written and the GPS, a decision; under this coverage of the
    # month by the tracker, the GPS does not count.
    gap_pct: Mapped[int] = mapped_column(SmallInteger, server_default="20")
    coverage_pct: Mapped[int] = mapped_column(SmallInteger, server_default="90")
    # The day the loop last kept every vehicle's odometer (tracking.odo_day).
    odo_kept_on: Mapped[date | None] = mapped_column(Date)
    # Stops outside the stations (migration 0142): the thresholds and the last day read from Traccar.
    stop_min_minutes: Mapped[int] = mapped_column(SmallInteger, server_default="5")
    stop_radius_m: Mapped[int] = mapped_column(SmallInteger, server_default="150")
    stop_site_m: Mapped[int] = mapped_column(SmallInteger, server_default="500")
    stop_long_hours: Mapped[int] = mapped_column(SmallInteger, server_default="4")
    stop_alert_minutes: Mapped[int] = mapped_column(SmallInteger, server_default="15")
    stops_scanned_on: Mapped[date | None] = mapped_column(Date)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KindRule(Base):
    """Per vehicle type: its oil plan (km), its fuel norm (L/100 km) and its tank (L)."""

    __tablename__ = "kind_rule"
    __table_args__ = {"schema": "tracking"}

    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    oil_km: Mapped[int | None] = mapped_column(Integer)
    fuel_l100: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    # Litres per hour of its engine or pump (0143).
    fuel_lh: Mapped[Decimal | None] = mapped_column(Numeric(5, 1))
    tank_l: Mapped[int | None] = mapped_column(Integer)
    # The fuel of this type of vehicle (0144); none: gasoil.
    fuel_type: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FuelType(Base):
    """A kind of fuel and the price of its litre, set by the maintenance department (migration 0144)."""

    __tablename__ = "fuel_type"
    __table_args__ = {"schema": "tracking"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    price: Mapped[Decimal] = mapped_column(Numeric(8, 3))
    sort: Mapped[int] = mapped_column(SmallInteger, server_default="100")
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    builtin: Mapped[bool] = mapped_column(Boolean, server_default="false")
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OdoDay(Base):
    """The odometer of a vehicle on a day (the one its card holds), for distances between two dates."""

    __tablename__ = "odo_day"
    __table_args__ = {"schema": "tracking"}

    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE"), primary_key=True
    )
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    km: Mapped[int] = mapped_column(Integer)
    # "tracker" (its device, corrected) or "card" (a reading the unit typed, or a mission's odometer).
    source: Mapped[str] = mapped_column(Text)
    corrected: Mapped[bool] = mapped_column(Boolean, server_default="false")


class OdoFix(Base):
    """A correction of a tracker's odometer: the right reading at a time, and the gap added to every later reading."""

    __tablename__ = "odo_fix"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    read_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    tracker_km: Mapped[Decimal] = mapped_column(Numeric(10, 1))
    correct_km: Mapped[int] = mapped_column(Integer)
    offset_km: Mapped[int] = mapped_column(Integer)
    reason: Mapped[str] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class OilChange(Base):
    """An oil change the room recorded; the first one of a vehicle starts the count."""

    __tablename__ = "oil_change"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    done_on: Mapped[date] = mapped_column(Date)
    odometer_km: Mapped[int] = mapped_column(Integer)
    plan_km: Mapped[int] = mapped_column(Integer)
    grade: Mapped[str | None] = mapped_column(Text)
    litres: Mapped[Decimal | None] = mapped_column(Numeric(6, 1))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    note: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Voucher(Base):
    """A fuel voucher: its number, the litres authorised and the vehicle; used once at the refuel that closes it."""

    __tablename__ = "voucher"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    year: Mapped[int] = mapped_column(SmallInteger)
    seq: Mapped[int] = mapped_column(Integer)
    number: Mapped[str] = mapped_column(Text)
    resource_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    litres: Mapped[int] = mapped_column(Integer)
    # The fuel it gives, the vehicle's when it was issued (0144).
    fuel_type: Mapped[str | None] = mapped_column(Text)
    issued_on: Mapped[date] = mapped_column(Date)
    issued_by: Mapped[str] = mapped_column(Text)
    issued_by_name: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="issued")
    used_on: Mapped[date | None] = mapped_column(Date)
    litres_given: Mapped[Decimal | None] = mapped_column(Numeric(7, 1))
    odometer_km: Mapped[int | None] = mapped_column(Integer)
    price: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    station: Mapped[str | None] = mapped_column(Text)
    used_by_name: Mapped[str | None] = mapped_column(Text)
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- stops outside the stations (migration 0142)


class StopSite(Base):
    """A place the administrator excludes besides the units (workshop, lodging, advanced post...)."""

    __tablename__ = "stop_site"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    name: Mapped[str] = mapped_column(Text)
    kind: Mapped[str] = mapped_column(Text)
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    radius_m: Mapped[int | None] = mapped_column(SmallInteger)
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Stop(Base):
    """A stop of a tracked vehicle far from any unit or excluded site, and what the room made of it."""

    __tablename__ = "stop"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    device_id: Mapped[int] = mapped_column(Integer)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    ended_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    minutes: Mapped[int] = mapped_column(Integer)
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    site_m: Mapped[int | None] = mapped_column(Integer)
    klass: Mapped[str] = mapped_column("class", Text)
    state: Mapped[str] = mapped_column(Text, server_default="open")
    assignment_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="SET NULL")
    )
    incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    nearby_incident_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.incident.id", ondelete="SET NULL")
    )
    reason: Mapped[str | None] = mapped_column(Text)
    note: Mapped[str | None] = mapped_column(Text)
    reviewed_by: Mapped[str | None] = mapped_column(Text)
    reviewed_by_name: Mapped[str | None] = mapped_column(Text)
    reviewed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    found_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


# ---------------------------------------------------------------- the fuel month (migration 0143)


class FuelMonth(Base):
    """One month of a gouvernorat's fuel budget, open then closed (closing freezes it and its lines)."""

    __tablename__ = "fuel_month"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    month: Mapped[date] = mapped_column(Date)
    carry_in: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    allocation: Mapped[Decimal] = mapped_column(Numeric(12, 3), server_default="0")
    extra: Mapped[Decimal] = mapped_column(Numeric(12, 3), server_default="0")
    agilis_balance: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    gap_reason: Mapped[str | None] = mapped_column(Text)
    # The official report (0145): its number, its notes and its signatures [{title, name}].
    report_no: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)
    signatories: Mapped[list[dict[str, str]] | None] = mapped_column(JSONB)
    price: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    consumed: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    litres: Mapped[Decimal | None] = mapped_column(Numeric(10, 1))
    state: Mapped[str] = mapped_column(Text, server_default="open")
    closed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    closed_by: Mapped[str | None] = mapped_column(Text)
    closed_by_name: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FuelLine(Base):
    """One vehicle in a fuel month: what is typed while it is open, the figures kept once it is closed."""

    __tablename__ = "fuel_line"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    month_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("tracking.fuel_month.id", ondelete="CASCADE")
    )
    resource_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.resource.id"))
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    tank_start_l: Mapped[Decimal | None] = mapped_column(Numeric(7, 1))
    tank_end_l: Mapped[Decimal | None] = mapped_column(Numeric(7, 1))
    out_reason: Mapped[str | None] = mapped_column(Text)
    decided_km: Mapped[int | None] = mapped_column(Integer)
    decided_reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    km_declared: Mapped[int | None] = mapped_column(Integer)
    km_gps: Mapped[int | None] = mapped_column(Integer)
    coverage: Mapped[int | None] = mapped_column(SmallInteger)
    km_kept: Mapped[int | None] = mapped_column(Integer)
    hours_kept: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    refuel_l: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    litres_kept: Mapped[Decimal | None] = mapped_column(Numeric(8, 1))
    cost: Mapped[Decimal | None] = mapped_column(Numeric(12, 3))
    status: Mapped[str | None] = mapped_column(Text)
    # Its fuel and the price of a litre, frozen at closing (0144).
    fuel_type: Mapped[str | None] = mapped_column(Text)
    price: Mapped[Decimal | None] = mapped_column(Numeric(8, 3))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CardLoad(Base):
    """What is loaded on a directorate's main Agilis card (0146)."""

    __tablename__ = "card_load"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    on_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CardTopup(Base):
    """A vehicle's Agilis card fed from the main card, money sent back, or its balance when followed first (0146)."""

    __tablename__ = "card_topup"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    resource_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text, server_default="topup")
    on_date: Mapped[date] = mapped_column(Date)
    amount: Mapped[Decimal] = mapped_column(Numeric(12, 3))
    note: Mapped[str | None] = mapped_column(Text)
    state: Mapped[str] = mapped_column(Text, server_default="active")
    cancel_reason: Mapped[str | None] = mapped_column(Text)
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class CardNumber(Base):
    """The number printed on a directorate's main card (no vehicle) or on a vehicle's card (0146), to find it."""

    __tablename__ = "card_number"
    __table_args__ = {"schema": "tracking"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    resource_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.resource.id", ondelete="CASCADE")
    )
    card_no: Mapped[str] = mapped_column(Text)
    updated_by: Mapped[str] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
