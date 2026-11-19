import uuid
from datetime import datetime

from pydantic import BaseModel

from app.modules.life.domain import State


class Step(BaseModel):
    key: str
    state: State
    at: datetime | None = None
    #: For the current stage: since when it is awaited (the time of the stage before).
    since: datetime | None = None
    #: Minutes after which the awaited stage is late (``domain.LATE_AFTER_MIN``).
    late_after_min: int | None = None
    #: A reason code (a skipped step, a cancelled order, a call's result) or a short value (the promised arrival).
    note: str | None = None
    #: Who gave the time: app, sms, room (mission record).
    source: str | None = None


class UnitLine(BaseModel):
    assignment_id: uuid.UUID
    kind: str
    label: str | None
    resource_kind: str | None
    unit_name: str | None
    status: str
    steps: list[Step]


class PartnerLine(BaseModel):
    party_id: uuid.UUID
    body_name: str
    official_role: str | None
    steps: list[Step]


class LifeLine(BaseModel):
    """The report's own line, enough for a list or a screen."""

    incident_id: uuid.UUID
    status: str
    stage: str | None
    closed: bool
    steps: list[Step]


class IncidentLife(LifeLine):
    units: list[UnitLine]
    #: Absent (null) when the partner bodies are hidden from the caller.
    partners: list[PartnerLine] | None
