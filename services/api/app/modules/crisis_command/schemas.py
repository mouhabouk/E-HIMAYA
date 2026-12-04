"""Request and response shapes of the first step of crisis management."""

import uuid
from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field

SourceKind = Literal[
    "local_committee", "regional_committee", "central_committee", "governor", "minister", "body", "other"
]
Channel = Literal["phone", "radio", "fax", "message", "in_person"]


class CrisisActivateIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reference: str = Field(min_length=2, max_length=200)
    reference_date: date
    note: str | None = Field(default=None, max_length=1000)
    # Self-audit item 2: the open crisis axis the national crisis joins; left out, the axis of the intervention, or a
    # new national axis.
    axis_id: uuid.UUID | None = None


class CrisisEndIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=2, max_length=500)


class CrisisActivationOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    reference: str
    reference_date: date
    note: str | None
    state: Literal["active", "ended"]
    activated_by: str | None
    activated_at: datetime
    ended_by: str | None
    ended_at: datetime | None
    end_reason: str | None
    axis_id: uuid.UUID | None = None
    axis_number: str | None = None


class CrisisCommandOut(BaseModel):
    """The crisis state of an intervention: active when the head of the central room made it a national crisis."""

    active: CrisisActivationOut | None
    history: list[CrisisActivationOut]
    # The setting «committees act only after activation» (the system administrator's switch).
    committee_gate: bool
    # May the caller activate (the head of the central room with the key granted)?
    can_activate: bool


class CrisisInstructionIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source_kind: SourceKind
    source_name: str | None = Field(default=None, max_length=200)
    given_by: str = Field(min_length=2, max_length=200)
    channel: Channel
    received_at: datetime
    body: str = Field(min_length=2, max_length=4000)
    read_back: bool = False
    # Self-audit item 3: the directive of the register written down (a crisis axis' or the committee page's), so the
    # register holds it once. Left out: the instruction is a directive of the register of its own.
    directive_id: uuid.UUID | None = None
    committee_directive_id: uuid.UUID | None = None


class CrisisArchiveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    reason: str = Field(min_length=2, max_length=300)


class CrisisInstructionOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    gouvernorat_code: int | None
    source_kind: SourceKind
    source_name: str | None
    given_by: str
    channel: Channel
    received_at: datetime
    body: str
    read_back: bool
    state: Literal["active", "archived"]
    archive_reason: str | None
    recorded_by: str | None
    created_at: datetime
    updated_by: str | None
    updated_at: datetime
    axis_id: uuid.UUID | None = None
    directive_id: uuid.UUID | None = None
    committee_directive_id: uuid.UUID | None = None
