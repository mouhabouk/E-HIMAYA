"""The paired screens and the pairings waiting for a code, OS17 (migration 0131_display_screens)."""

import uuid
from datetime import datetime
from typing import Any

from sqlalchemy import Boolean, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base


class DisplayScreen(Base):
    """A television bound to one device: a centre's screen or a gouvernorat's, read only."""

    __tablename__ = "display_screen"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    name: Mapped[str] = mapped_column(Text)
    content: Mapped[str] = mapped_column(Text)
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id", ondelete="CASCADE"))
    # None for the central room's own screen («national»).
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    settings: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    # Fingerprint of the device's token, set when the device collects it; null before and after a revocation.
    token_hash: Mapped[str | None] = mapped_column(Text, unique=True)
    paired_by: Mapped[str] = mapped_column(Text)
    paired_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    last_seen_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    # The browser of the device, as it said (Android TV, Chrome ...), for the list only.
    device_label: Mapped[str | None] = mapped_column(Text)
    revoked_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    revoked_by_name: Mapped[str | None] = mapped_column(Text)
    version: Mapped[int] = mapped_column(Integer, server_default="1")
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DisplayPairing(Base):
    """A code a television shows for ten minutes, and the secret only that television holds to collect its token."""

    __tablename__ = "display_pairing"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    code_hash: Mapped[str] = mapped_column(Text, unique=True)
    secret_hash: Mapped[str] = mapped_column(Text)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    screen_id: Mapped[uuid.UUID | None] = mapped_column(
        UUID(as_uuid=True), ForeignKey("ops.display_screen.id", ondelete="CASCADE")
    )
    delivered_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    device_label: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DisplayItemKind(Base):
    """A kind of what the room writes (alert, handover, a team leader's or the regional director's instruction ...),
    a list the managers extend: pinned on the board or a line of the news bar, with its tone and icon."""

    __tablename__ = "display_item_kind"
    __table_args__ = {"schema": "ops"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    place: Mapped[str] = mapped_column(Text)
    tone: Mapped[str] = mapped_column(Text)
    icon: Mapped[str] = mapped_column(Text)
    sort: Mapped[int] = mapped_column(SmallInteger)
    active: Mapped[bool] = mapped_column(Boolean, server_default="true")
    builtin: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # Written by the central room only, and shown so it draws the eye (a band on the board, first in the bar).
    urgent: Mapped[bool] = mapped_column(Boolean, server_default="false")
    # None: a national axis (the built-in ones, the central room's); else the gouvernorat of the manager who added it.
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # «حذف محور»: an added axis taken away (Yamen 2026-11-18); the lines once written under it keep their history.
    removed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")


class DisplayKindHidden(Base):
    """«إخفاء عندنا» (Yamen 2026-11-18): a room hides a built-in axis for itself (None: the central room)."""

    __tablename__ = "display_kind_hidden"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    kind: Mapped[str] = mapped_column(Text, ForeignKey("ops.display_item_kind.key"))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    hidden_by_name: Mapped[str | None] = mapped_column(Text)
    hidden_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class DisplayItem(Base):
    """What a room agent writes for the screens (Yamen 2026-11-17): an important fact shown as a card on the board,
    or a line of the moving news bar (news, an instruction, an information, what one duty hands over to the next).

    For one centre or for every screen of the gouvernorat; from ``starts_at`` until ``ends_at`` or its withdrawal."""

    __tablename__ = "display_item"
    __table_args__ = {"schema": "ops"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    # None: written by the central room, for the gouvernorats in ``targets`` (all of them when None).
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    targets: Mapped[list[int] | None] = mapped_column(ARRAY(SmallInteger))
    unit_id: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("ops.unit.id", ondelete="CASCADE"))
    kind: Mapped[str] = mapped_column(Text, ForeignKey("ops.display_item_kind.key"))
    # ar (required), fr, en: the screen shows the text of its own language, else the Arabic one.
    text: Mapped[dict[str, str]] = mapped_column(JSONB)
    starts_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    ends_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    withdrawn_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    withdrawn_by_name: Mapped[str | None] = mapped_column(Text)
    updated_by_name: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    version: Mapped[int] = mapped_column(Integer, server_default="1")
