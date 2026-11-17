"""The auditor's notes and recommendations and their receipts (AU1, migration 0129_auditor).

A note goes to one or several staff accounts (the head of an operations room, a centre, a committee...); each
recipient has one row whose ``opened_at`` is set the first time they open it, so the auditor sees who opened it and
when, and who has not yet. The notes sit beside the dispatches of the register (``register`` schema), where the
recipients read them.
"""

import uuid
from datetime import datetime

from sqlalchemy import BigInteger, DateTime, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.db import Base

_S = {"schema": "register"}


class AuditorNote(Base):
    __tablename__ = "auditor_note"
    __table_args__ = _S

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, server_default=func.gen_random_uuid())
    # note | recommendation
    kind: Mapped[str] = mapped_column(Text)
    subject: Mapped[str] = mapped_column(Text)
    body: Mapped[str] = mapped_column(Text)
    # The change of the journal the note is about, if any (audit.change.id).
    change_id: Mapped[int | None] = mapped_column(BigInteger)
    # The auditor's scope when sending (None: national).
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    created_by: Mapped[str] = mapped_column(Text)
    created_by_name: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AuditorNoteRecipient(Base):
    __tablename__ = "auditor_note_recipient"
    __table_args__ = _S

    note_id: Mapped[uuid.UUID] = mapped_column(
        UUID(as_uuid=True), ForeignKey("register.auditor_note.id", ondelete="CASCADE"), primary_key=True
    )
    # The recipient's account (the subject of their staff token).
    account_id: Mapped[str] = mapped_column(Text, primary_key=True)
    name: Mapped[str | None] = mapped_column(Text)
    roles: Mapped[str | None] = mapped_column(Text)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    delivered_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # The first opening (the receipt), the last one and how many times.
    opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_opened_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    opens: Mapped[int] = mapped_column(Integer, server_default="0")
