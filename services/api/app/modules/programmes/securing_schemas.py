"""Inputs and answers of the securings, OS21 (docs/phase-os21/design-os21.md §3). Every text has a closed length and
every choice a closed list."""

import uuid
from datetime import date, datetime
from typing import Annotated, Any, Literal

from pydantic import AwareDatetime, BaseModel, Field, StringConstraints

from app.modules.ops.unit_log import SIGNATURE

Family = Literal["presence", "drill", "seminar", "special"]
Base = Literal["presence", "drill", "seminar"]
Level = Literal["normal", "major"]
Status = Literal["planned", "running", "closed", "cancelled"]
# Why a preventive presence becomes a large event (Yamen 2026-11-18).
LevelReason = Literal["attendance", "value", "vip", "broadcast", "risk"]
CaseKind = Literal["malaise", "injury", "fall", "burn", "crush", "lost_child", "other"]
Outcome = Literal["treated", "evacuated", "refused"]
CommanderKind = Literal["arrival", "away", "back", "attendance", "incident", "support", "par", "note"]
LogKind = Literal[CommanderKind, "alert", "level", "status"]
LessonKind = Literal["worked", "improve", "share", "recommendation"]
LessonStatus = Literal["open", "in_progress", "done", "dropped"]
ReportState = Literal["draft", "signed", "returned", "approved"]
Visibility = Literal["room", "commander"]
Code = Annotated[int, Field(ge=11, le=83)]

Text80 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)]
Text120 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)]
Title = Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
Reason = Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


# ---------------------------------------------------------------- types


class FieldSpec(BaseModel):
    """An extra field of a special type (the route of a convoy, the reference hospital ...)."""

    key: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,30}$")]
    label: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    kind: Literal["text", "number", "date", "line", "point"] = "text"


class TypeIn(BaseModel):
    key: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,40}$")]
    base: Base
    name_ar: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
    name_fr: Text80 = ""
    name_en: Text80 = ""
    color: Annotated[str, StringConstraints(pattern=r"^[a-z]{3,12}$")] = "slate"
    icon: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z]{2,30}$")] = "shield"
    fields: list[FieldSpec] = Field(default_factory=list, max_length=12)
    secret: bool = False


class TypePatch(BaseModel):
    name_ar: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)] | None = None
    name_fr: Text80 | None = None
    name_en: Text80 | None = None
    color: Annotated[str, StringConstraints(pattern=r"^[a-z]{3,12}$")] | None = None
    icon: Annotated[str, StringConstraints(pattern=r"^[a-zA-Z]{2,30}$")] | None = None
    fields: list[FieldSpec] | None = Field(default=None, max_length=12)
    secret: bool | None = None
    # A special type withdrawn for everyone: its securings stay, out of the lists, back when it is active again.
    active: bool | None = None


class TypeOut(BaseModel):
    id: uuid.UUID
    key: str
    base: Base
    family: Family
    builtin: bool
    names: tuple[str, str, str]
    color: str
    icon: str
    fields: list[FieldSpec]
    secret: bool
    active: bool
    gouvernorat_code: int | None


# ---------------------------------------------------------------- the securing


class SecuringIn(BaseModel):
    type_key: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,40}$")]
    title: Title
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)] = ""
    # A regional room programs in its own gouvernorat; left out it is the caller's.
    gouvernorat_code: Code | None = None
    # A securing across a border (the route of a race) shows to both rooms.
    extra_gouvernorats: list[Code] = Field(default_factory=list, max_length=6)
    place_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] = ""
    lat: float | None = Field(default=None, ge=30.0, le=37.6)
    lon: float | None = Field(default=None, ge=7.4, le=11.7)
    org_id: uuid.UUID | None = None
    starts_at: AwareDatetime
    ends_at: AwareDatetime
    attendance: int | None = Field(default=None, ge=0, le=500_000)
    commander_subject: Annotated[str, StringConstraints(max_length=80)] | None = None
    commander_name: Text120 | None = None
    fields: dict[str, Any] = Field(default_factory=dict)
    case_threshold: int = Field(default=5, ge=1, le=500)
    # Self-audit item 10: the programme's activity this securing is (left out: found or made by the server).
    sched_item_id: uuid.UUID | None = None


class SecuringPatch(BaseModel):
    title: Title | None = None
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)] | None = None
    extra_gouvernorats: list[Code] | None = Field(default=None, max_length=6)
    place_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    lat: float | None = Field(default=None, ge=30.0, le=37.6)
    lon: float | None = Field(default=None, ge=7.4, le=11.7)
    org_id: uuid.UUID | None = None
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    attendance: int | None = Field(default=None, ge=0, le=500_000)
    commander_subject: Annotated[str, StringConstraints(max_length=80)] | None = None
    commander_name: Text120 | None = None
    fields: dict[str, Any] | None = None
    case_threshold: int | None = Field(default=None, ge=1, le=500)


class LevelIn(BaseModel):
    level: Level
    reasons: list[LevelReason] = Field(default_factory=list, max_length=5)
    note: Reason


class CancelIn(BaseModel):
    reason: Reason


class ResourceIn(BaseModel):
    kind: Literal["agent", "vehicle"]
    id: uuid.UUID
    post: Text120 = ""
    starts_at: AwareDatetime | None = None
    ends_at: AwareDatetime | None = None
    # Linked although another securing holds it at the same time, with the reason (the agent is told of both).
    override_reason: Reason | None = None


class Conflict(BaseModel):
    reason: Literal["securing", "intervention", "maintenance", "unavailable"]
    detail: str


class Candidate(BaseModel):
    kind: Literal["agent", "vehicle"]
    id: uuid.UUID
    label: str
    detail: str
    linked: bool
    conflicts: list[Conflict]


class Commander(BaseModel):
    subject: str
    name: str | None
    vehicle: str | None


class ResourceOut(BaseModel):
    id: uuid.UUID
    kind: Literal["agent", "vehicle"]
    ref_id: uuid.UUID
    label: str
    post: str
    starts_at: datetime
    ends_at: datetime
    arrived_at: datetime | None
    away: bool
    away_count: int
    lat: float | None = None
    lon: float | None = None
    position_at: datetime | None = None


class DocumentOut(BaseModel):
    id: uuid.UUID
    name: str
    content_type: str
    size: int
    digest: str
    visibility: Visibility
    created_by_name: str | None
    created_at: datetime


class CaseIn(BaseModel):
    client_id: uuid.UUID
    at: AwareDatetime
    kind: CaseKind
    severity: int = Field(default=1, ge=1, le=4)
    count: int = Field(default=1, ge=1, le=200)
    post: Text120 = ""
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None
    outcome: Outcome = "treated"


class CaseOut(BaseModel):
    id: uuid.UUID
    at: datetime
    kind: CaseKind
    severity: int
    count: int
    post: str
    note: str | None
    outcome: Outcome
    incident_id: uuid.UUID | None
    author_name: str | None


class LogIn(BaseModel):
    client_id: uuid.UUID
    at: AwareDatetime
    kind: CommanderKind
    text: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None
    resource_id: uuid.UUID | None = None
    figure: int | None = Field(default=None, ge=0, le=500_000)


class LogOut(BaseModel):
    id: uuid.UUID
    at: datetime
    kind: LogKind
    text: str | None
    resource_id: uuid.UUID | None
    figure: int | None
    source: Literal["commander", "room", "system"]
    author_name: str | None


class ReportIn(BaseModel):
    narrative: Annotated[str, StringConstraints(strip_whitespace=True, max_length=8000)] = ""
    difficulties: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    recommendations: Annotated[str, StringConstraints(strip_whitespace=True, max_length=4000)] = ""
    attendance: int | None = Field(default=None, ge=0, le=500_000)


class SignIn(BaseModel):
    client_id: uuid.UUID
    #: «I certify this report is true and complete to my knowledge».
    statement: Literal[True]
    signature: Annotated[str, StringConstraints(pattern=SIGNATURE)]


class ReturnIn(BaseModel):
    note: Reason


class ReportOut(BaseModel):
    state: ReportState
    narrative: str
    difficulties: str
    recommendations: str
    attendance: int | None
    photos: int
    signed_at: datetime | None
    signed_by_name: str | None
    digest: str | None
    returned_note: str | None
    reviewed_at: datetime | None
    reviewed_by_name: str | None


class CloseIn(BaseModel):
    summary: Annotated[str, StringConstraints(strip_whitespace=True, min_length=10, max_length=4000)]
    #: Yamen 2026-11-19: a securing closed while recommendations are neither done nor dropped takes the room's
    #: written reason; the room agent who closes answers for them. Without it the closure is refused.
    pending_reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] = ""


class LessonIn(BaseModel):
    kind: LessonKind
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)]
    owner: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    due_on: date | None = None


class LessonPatch(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=1000)] | None = None
    owner: Annotated[str, StringConstraints(strip_whitespace=True, max_length=160)] | None = None
    due_on: date | None = None
    status: LessonStatus | None = None
    proof: Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)] | None = None


class LessonOut(BaseModel):
    id: uuid.UUID
    securing_id: uuid.UUID
    kind: LessonKind
    text: str
    owner: str | None
    due_on: date | None
    status: LessonStatus
    proof: str | None
    overdue: bool
    created_by_name: str | None
    updated_at: datetime


class OrgRef(BaseModel):
    id: uuid.UUID
    name: str


class Can(BaseModel):
    edit: bool
    upgrade: bool
    close: bool
    review: bool
    #: Lessons and recommendations are followed after the closure (owner, deadline, status, proof).
    lessons: bool


class SecuringSummary(BaseModel):
    id: uuid.UUID
    ref: str
    type_key: str
    family: Family
    base: Base
    label: str
    color: str
    icon: str
    level: Level
    title: str
    gouvernorat_code: int
    extra_gouvernorats: list[int]
    place_name: str
    lat: float | None
    lon: float | None
    org: OrgRef | None
    source: Literal["room", "declaration", "request"]
    starts_at: datetime
    ends_at: datetime
    attendance: int | None
    commander_name: str | None
    status: Status
    resources: int
    cases: int
    report_state: ReportState | None
    closed_at: datetime | None
    closure_digest: str | None
    #: The room agent who closed it, by name and professional number (Yamen 2026-11-19).
    closed_by_name: str | None
    closed_by_number: str | None


class SecuringDetail(SecuringSummary):
    description: str
    fields: dict[str, Any]
    level_reasons: list[LevelReason]
    level_note: str | None
    level_by_name: str | None
    level_at: datetime | None
    case_threshold: int
    commander_subject: str | None
    resource_list: list[ResourceOut]
    documents: list[DocumentOut]
    case_list: list[CaseOut]
    log: list[LogOut]
    report: ReportOut | None
    lessons: list[LessonOut]
    cancel_reason: str | None
    #: The closing agent's reason for the recommendations left open at the closure, and how many there were.
    pending_reason: str | None
    pending_count: int
    can: Can
    #: Self-audit item 10: the programme's activity this securing is (null: no programme covers its day yet).
    activity: "ActivityRef | None" = None


class ActivityRef(BaseModel):
    item_id: uuid.UUID
    period_id: uuid.UUID
    on_date: date
    status: str


class ScopeOut(BaseModel):
    """What the caller sees: its gouvernorat, or the central room's choice (null: every gouvernorat)."""

    national: bool
    gouvernorats: list[int] | None
    granted: list[int]


class SecuringsOut(BaseModel):
    items: list[SecuringSummary]
    types: list[TypeOut]
    can_create: bool
    can_types: bool
    scope: ScopeOut


class ScopeIn(BaseModel):
    """The central room's choice: null for every gouvernorat, or some of them."""

    gouvernorats: list[Code] | None = Field(default=None, min_length=1, max_length=24)


class GrantIn(BaseModel):
    """The system administrator discloses a gouvernorat to another room (``g:<code>``) or to one account."""

    viewer: Annotated[str, StringConstraints(pattern=r"^(g:[1-8][0-9]|[A-Za-z0-9._@:-]{3,80})$")]
    gouvernorat_code: Code


class DisclosureOut(BaseModel):
    id: uuid.UUID
    viewer: str
    gouvernorat_code: int | None
    kind: Literal["selection", "grant"]
    opened_by_name: str | None
    opened_at: datetime
    closed_at: datetime | None
    closed_by_name: str | None
    close_reason: str | None


class Compliance(BaseModel):
    """The compliance of one gouvernorat's personnel with the instructions, over the running securings."""

    gouvernorat_code: int
    securings: int
    major: int
    resources: int
    on_post: int
    on_time_pct: int | None
    staying_pct: int | None
    reports_on_time_pct: int | None
    par_checks: int
    late: int
    away_now: int


class NationalOut(BaseModel):
    scope: ScopeOut
    major_running: list[SecuringSummary]
    running: int
    planned: int
    compliance: list[Compliance]


class Suggestion(BaseModel):
    """The resources a securing of this size usually takes: a rule of ratios [SIM], for guidance only."""

    agents: int
    ambulances: int
    fire_vehicles: int
    first_aid_posts: int
    basis: str
    simulated: bool = True
    similar_lessons: list[LessonOut]


class ConvertOut(BaseModel):
    case: CaseOut
    incident_id: uuid.UUID
    report_id: uuid.UUID
    hospitals: list[dict[str, Any]]


class OrgSecurings(BaseModel):
    items: list[SecuringSummary]
    open_recommendations: list[LessonOut]
