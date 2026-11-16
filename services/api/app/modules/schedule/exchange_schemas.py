"""Shapes of the shift swaps, open shifts and attendance (OS4)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Text = Annotated[str, StringConstraints(strip_whitespace=True)]
Post = Literal["leader", "driver", "medic", "firefighter", "diver", "operator", "other"]
SkillKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,39}$")]
Note = Annotated[Text, StringConstraints(max_length=500)]
Reason = Annotated[Text, StringConstraints(min_length=3, max_length=500)]
ExchangeStatus = Literal[
    "asked", "accepted", "approved", "refused", "declined", "cancelled", "expired", "open", "filled", "withdrawn"
]
CheckinState = Literal["present", "late_in", "upcoming", "pending", "late", "absent"]


class Rules(BaseModel):
    approval: Literal["room_chief", "auto"] = "room_chief"
    min_rest_h: Annotated[int, Field(ge=0, le=72)] = 24
    max_swaps_month: Annotated[int, Field(ge=0, le=31)] = 2
    notice_h: Annotated[int, Field(ge=0, le=168)] = 12
    volunteers_fill: bool = False
    widen_after_min: Annotated[int, Field(ge=0, le=1440)] = 30
    checkin_method: Literal["code", "place", "code_or_place"] = "code_or_place"
    checkin_radius_m: Annotated[int, Field(ge=50, le=2000)] = 200
    late_after_min: Annotated[int, Field(ge=1, le=240)] = 15
    absent_after_min: Annotated[int, Field(ge=5, le=720)] = 60


class RulesOut(Rules):
    gouvernorat_code: int
    simulated: bool = True
    updated_by_name: str | None = None
    updated_at: datetime | None = None
    can_edit: bool = False


class AgentBrief(BaseModel):
    id: uuid.UUID
    name: str
    matricule: str
    unit_id: uuid.UUID | None = None
    skills: list[str] = Field(default_factory=list)


class AttendanceOut(BaseModel):
    state: CheckinState
    method: str | None = None
    checked_at: datetime | None = None
    by_name: str | None = None
    late_alerted_at: datetime | None = None


class SlotOut(BaseModel):
    id: uuid.UUID
    position: int
    post: Post
    skill_key: str | None
    skill_name: str | None = None
    resource_id: uuid.UUID | None
    resource_label: str | None = None
    agent: AgentBrief | None
    planned_agent: AgentBrief | None = None
    changed_kind: str | None = None
    changed_by_name: str | None = None
    changed_at: datetime | None = None
    attendance: AttendanceOut | None = None
    live_request: uuid.UUID | None = None


class DutyOut(BaseModel):
    item_id: uuid.UUID
    period_id: uuid.UUID
    period_status: str
    title: str
    on_date: date
    starts_at: datetime
    ends_at: datetime
    unit_id: uuid.UUID | None
    unit_name: str | None
    slots: list[SlotOut]


class SlotIn(BaseModel):
    post: Post
    skill_key: SkillKey | None = None
    resource_id: uuid.UUID | None = None
    agent_id: uuid.UUID | None = None


class SlotsIn(BaseModel):
    slots: Annotated[list[SlotIn], Field(max_length=40)]


class RotateIn(BaseModel):
    # The length of the rotation in days (3 for 24/48, 4 for 24/72).
    cycle_days: Annotated[int, Field(ge=2, le=14)] = 4


class RotateOut(BaseModel):
    filled: int
    skipped: int


class CheckOut(BaseModel):
    agent: AgentBrief
    eligible: bool
    reasons: list[str]


class SignupOut(BaseModel):
    agent: AgentBrief
    signed_at: datetime
    reasons: list[str]
    proposed: bool = False


class RequestOut(BaseModel):
    id: uuid.UUID
    kind: Literal["swap", "open"]
    status: ExchangeStatus
    gouvernorat_code: int
    slot_id: uuid.UUID
    item_id: uuid.UUID
    post: str
    skill_key: str | None
    resource_label: str | None = None
    unit_name: str | None = None
    starts_at: datetime
    ends_at: datetime
    from_agent: AgentBrief | None
    to_agent: AgentBrief | None
    any_agent: bool
    reason: str
    asked_by_name: str | None
    asked_at: datetime
    accepted_at: datetime | None
    decided_by_name: str | None
    decided_at: datetime | None
    decision_reason: str | None
    widened_at: datetime | None
    # The check of the agent who would take the post, as it stands now.
    reasons: list[str] = Field(default_factory=list)
    signups: list[SignupOut] = Field(default_factory=list)
    proposed: uuid.UUID | None = None


class Overview(BaseModel):
    gouvernorat_code: int
    rules: RulesOut
    requests: list[RequestOut]
    duties: list[DutyOut]
    counts: dict[str, int]
    can_approve: bool
    can_post: bool
    can_crew: bool
    can_mark: bool


class ApproveIn(BaseModel):
    # Open shift: another eligible signup than the one proposed, with a reason.
    agent_id: uuid.UUID | None = None
    reason: Note = ""


class RefuseIn(BaseModel):
    reason: Reason


class OpenIn(BaseModel):
    slot_id: uuid.UUID
    reason: Note = ""


class MarkIn(BaseModel):
    state: Literal["present", "absent"]


class StatsRow(BaseModel):
    unit_id: uuid.UUID | None
    unit_name: str | None
    posts_due: int
    confirmed: int
    late: int
    swaps: int
    open_shifts: int
    filled_minutes_avg: float | None


class StatsOut(BaseModel):
    gouvernorat_code: int
    month: date
    rows: list[StatsRow]


class CrewLogShift(BaseModel):
    leader_name: str | None
    crew: list[str]
    started_at: datetime
    ended_at: datetime | None


class CrewLogMission(BaseModel):
    assignment_id: uuid.UUID
    incident_id: uuid.UUID
    reference: str | None
    category: str | None
    created_at: datetime


class CrewLogOut(BaseModel):
    on_date: date
    resource_id: uuid.UUID | None
    resource_label: str | None
    agent: AgentBrief | None
    duties: list[DutyOut]
    shifts: list[CrewLogShift]
    missions: list[CrewLogMission]
    requests: list[RequestOut]


class StationCodeOut(BaseModel):
    unit_id: uuid.UUID
    unit_name: str
    on_date: date
    code: str
    qr_svg: str


# ---------------------------------------------------------------- the staff app


class MyDuty(BaseModel):
    slot: SlotOut
    duty: DutyOut
    can_ask: bool
    ask_reasons: list[str]
    checkin_open: bool


class OpenShiftOut(BaseModel):
    request: RequestOut
    eligible: bool
    reasons: list[str]
    signed: bool


class RosterOut(BaseModel):
    agent: AgentBrief | None
    rules: Rules
    duties: list[MyDuty]
    mine: list[RequestOut]
    incoming: list[RequestOut]
    open_shifts: list[OpenShiftOut]
    privacy_note: str


class SwapIn(BaseModel):
    slot_id: uuid.UUID
    # None: any eligible colleague.
    to_agent_id: uuid.UUID | None = None
    reason: Note = ""


class CheckinIn(BaseModel):
    slot_id: uuid.UUID
    code: Annotated[Text, StringConstraints(min_length=4, max_length=12)] | None = None
    # Read once at the tap; only the distance to the station is kept.
    lat: Annotated[float, Field(ge=-90, le=90)] | None = None
    lon: Annotated[float, Field(ge=-180, le=180)] | None = None


class CrewOut(BaseModel):
    duty: DutyOut | None
