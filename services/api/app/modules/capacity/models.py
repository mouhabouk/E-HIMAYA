"""Hospital capacity tables (migration 0124, OS5, docs/phase-os5/design-os5.md)."""

import uuid
from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, Date, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_S = {"schema": "cap"}


def _pk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())


def _org_fk() -> Mapped[uuid.UUID]:
    return mapped_column(UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="CASCADE"))


class KindSetting(Base):
    """An institution kind of the portal's drop-down, in the system administrator's hands."""

    __tablename__ = "kind_setting"
    __table_args__ = _S

    kind: Mapped[str] = mapped_column(Text, primary_key=True)
    shown: Mapped[bool] = mapped_column(Boolean, server_default="true")
    # Singled out in the dashboard's main menu: the institutions page, filtered on this kind (Yamen 2026-11-17).
    in_menu: Mapped[bool] = mapped_column(Boolean, server_default="false")
    sort: Mapped[int] = mapped_column(SmallInteger)
    label_ar: Mapped[str | None] = mapped_column(Text)
    label_fr: Mapped[str | None] = mapped_column(Text)
    label_en: Mapped[str | None] = mapped_column(Text)
    icon: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class KindMenu(Base):
    """The drop-down «صبغة المؤسسة» itself (one row)."""

    __tablename__ = "kind_menu"
    __table_args__ = _S

    id: Mapped[int] = mapped_column(SmallInteger, primary_key=True, server_default="1")
    shown: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class NominalList(Base):
    """The nominative list sent by the institution's general manager: only the people on it are activated."""

    __tablename__ = "nominal_list"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    org_id: Mapped[uuid.UUID] = _org_fk()
    director_name: Mapped[str] = mapped_column(Text)
    sent_on: Mapped[date] = mapped_column(Date)
    # [{"name", "title", "phone"}]
    entries: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    source: Mapped[str] = mapped_column(Text)
    recorded_by: Mapped[str] = mapped_column(Text)
    recorded_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AccountRequest(Base):
    """«أمثّل مؤسسة استشفائية»: from the app or the portal (one account), decided by the system administrator. Once
    active, it is the grant of the member: the institution, the role and what they may do."""

    __tablename__ = "account_request"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    user_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text, server_default="health")
    full_name: Mapped[str] = mapped_column(Text)
    phone: Mapped[str] = mapped_column(Text)
    title: Mapped[str] = mapped_column(Text)
    org_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("org.organization.id", ondelete="SET NULL")
    )
    org_name: Mapped[str | None] = mapped_column(Text)
    source: Mapped[str] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    role: Mapped[str | None] = mapped_column(Text)
    can_card: Mapped[bool] = mapped_column(Boolean, server_default="false")
    can_capacity: Mapped[bool] = mapped_column(Boolean, server_default="false")
    can_delete: Mapped[bool] = mapped_column(Boolean, server_default="false")
    reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class BedType(Base):
    __tablename__ = "bed_type"
    __table_args__ = _S

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name_ar: Mapped[str] = mapped_column(Text)
    name_fr: Mapped[str | None] = mapped_column(Text)
    name_en: Mapped[str | None] = mapped_column(Text)
    family: Mapped[str] = mapped_column(Text)
    sort: Mapped[int] = mapped_column(SmallInteger, server_default="100")
    created_by: Mapped[str] = mapped_column(Text, server_default="system")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Specialty(Base):
    __tablename__ = "specialty"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    name: Mapped[str] = mapped_column(Text)
    merged_into: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("cap.specialty.id"))
    created_by: Mapped[str] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Hospital(Base):
    """The card of a hospital: one per place of the survey's hospital layer, whose location it reads (never copies)."""

    __tablename__ = "hospital"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    feature_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("geo.layer_feature.id"), unique=True)
    org_id: Mapped[uuid.UUID] = _org_fk()
    category: Mapped[str] = mapped_column(Text, server_default="regional")
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    reception_phone: Mapped[str | None] = mapped_column(Text)
    er_phone: Mapped[str | None] = mapped_column(Text)
    beds_total: Mapped[dict[str, int]] = mapped_column(JSONB, server_default="{}")
    specialties: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)), server_default="{}")
    er_entrance: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    # The last reminder of the live capacity (the loop reminds once per missing entry).
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archive_reason: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Proposal(Base):
    """What the portal sends to the field survey: a new hospital, a wrong location, a deletion of the point."""

    __tablename__ = "proposal"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    kind: Mapped[str] = mapped_column(Text)
    org_id: Mapped[uuid.UUID] = _org_fk()
    hospital_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.hospital.id", ondelete="CASCADE")
    )
    name: Mapped[str | None] = mapped_column(Text)
    location: Mapped[object | None] = mapped_column(Geography("POINT", srid=4326))
    note: Mapped[str | None] = mapped_column(Text)
    payload: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    status: Mapped[str] = mapped_column(Text, server_default="open")
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("identity.account.user_id"))
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class Activation(Base):
    """«طاقة المستشفيات» activated in a crisis axis for its gouvernorats; it ends with the axis or when stopped."""

    __tablename__ = "activation"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    axis_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("crisis.axis.id", ondelete="CASCADE"), unique=True
    )
    gouvernorats: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    # A health crisis (axis of kind «health»): twice a day, the epidemic beds, oxygen and daily movements.
    health: Mapped[bool] = mapped_column(Boolean, server_default="false")
    activated_by: Mapped[str] = mapped_column(Text)
    activated_by_name: Mapped[str | None] = mapped_column(Text)
    activated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    stopped_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    stopped_by_name: Mapped[str | None] = mapped_column(Text)


class Status(Base):
    """One entry of a hospital's live capacity in an activation (the history stays, archived with the axis)."""

    __tablename__ = "status"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.hospital.id", ondelete="CASCADE")
    )
    activation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.activation.id", ondelete="CASCADE")
    )
    er_status: Mapped[str] = mapped_column(Text)
    beds_free: Mapped[dict[str, int]] = mapped_column(JSONB, server_default="{}")
    note: Mapped[str | None] = mapped_column(Text)
    oxygen_stock_l: Mapped[int | None] = mapped_column(Integer)
    oxygen_daily_l: Mapped[int | None] = mapped_column(Integer)
    admissions: Mapped[int | None] = mapped_column(Integer)
    discharges: Mapped[int | None] = mapped_column(Integer)
    transfers: Mapped[int | None] = mapped_column(Integer)
    staff_absent: Mapped[int | None] = mapped_column(Integer)
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    by_user: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="SET NULL")
    )
    by_name: Mapped[str | None] = mapped_column(Text)


class Transport(Base):
    """A hospital asks the Civil Protection (health crisis): a patient transfer, an oxygen escort, a disinfection."""

    __tablename__ = "transport"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    activation_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.activation.id", ondelete="CASCADE")
    )
    hospital_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.hospital.id", ondelete="CASCADE")
    )
    kind: Mapped[str] = mapped_column(Text)
    to_hospital_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("cap.hospital.id", ondelete="SET NULL")
    )
    patients: Mapped[int | None] = mapped_column(SmallInteger)
    detail: Mapped[str | None] = mapped_column(Text)
    status: Mapped[str] = mapped_column(Text, server_default="open")
    created_by: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("identity.account.user_id", ondelete="SET NULL")
    )
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))


class Choice(Base):
    """The hospital a crew chose for a casualty, with the ranking it saw (the crew decides, the system suggests)."""

    __tablename__ = "choice"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = _pk()
    assignment_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.assignment.id", ondelete="CASCADE")
    )
    feature_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("geo.layer_feature.id"))
    bed: Mapped[str | None] = mapped_column(Text)
    rank: Mapped[int] = mapped_column(SmallInteger)
    ranking: Mapped[list[uuid.UUID]] = mapped_column(ARRAY(UUID(as_uuid=True)))
    in_axis: Mapped[bool] = mapped_column(Boolean)
    chosen_by: Mapped[str] = mapped_column(Text)
    chosen_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
