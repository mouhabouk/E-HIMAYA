"""Bodies and answers of the continuous training (OS16)."""

import uuid
from datetime import date, datetime
from typing import Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.training import domain

Visibility = Literal["shown", "hidden", "withdrawn"]
Difficulty = Literal["easy", "medium", "hard"]
SkillKeys = list[str]


def _names(value: list[str]) -> list[str]:
    out: list[str] = []
    for v in value:
        v = v.strip()
        if v and v not in out:
            out.append(v)
    return out


# ---------------------------------------------------------------- meta


class KindOut(BaseModel):
    key: str
    label_ar: str
    label_fr: str
    label_en: str
    assign: Literal["cert", "campaign", "induction", "none"]
    active: bool
    sort: int


class KindWrite(BaseModel):
    label_ar: str = Field(min_length=1, max_length=80)
    label_fr: str = Field(min_length=1, max_length=80)
    label_en: str = Field(min_length=1, max_length=80)
    assign: Literal["cert", "campaign", "induction", "none"]
    active: bool = True
    sort: int = Field(default=0, ge=0, le=999)


class SettingOut(BaseModel):
    assign_days: int
    remind_days: int
    alert_days: int
    pass_pct: int
    max_attempts: int
    quiz_size: int
    validity_months: int
    campaign_repeat: int
    updated_by_name: str | None
    updated_at: datetime


class SettingWrite(BaseModel):
    assign_days: int = Field(ge=7, le=365)
    remind_days: int = Field(ge=1, le=365)
    alert_days: int = Field(ge=0, le=365)
    pass_pct: int = Field(ge=50, le=100)
    max_attempts: int = Field(ge=1, le=10)
    quiz_size: int = Field(ge=3, le=10)
    validity_months: int = Field(ge=1, le=120)
    campaign_repeat: int = Field(ge=2, le=50)

    @model_validator(mode="after")
    def _order(self) -> "SettingWrite":
        if not self.alert_days < self.remind_days <= self.assign_days:
            raise ValueError("alert_days < remind_days <= assign_days")
        return self


class Skill(BaseModel):
    key: str
    name: dict[str, str]
    levels: int


class UnitRef(BaseModel):
    id: uuid.UUID
    name_ar: str
    name_fr: str
    gouvernorat_code: int
    head_agent_id: uuid.UUID | None = None
    head_name: str | None = None


class Can(BaseModel):
    edit: bool
    bank: bool
    upload: bool
    visibility: bool
    campaign: bool
    ai_questions: bool
    settings: bool
    assign: bool
    slots: bool
    suggestions: bool
    topics: bool
    national: bool


class Meta(BaseModel):
    kinds: list[KindOut]
    setting: SettingOut
    skills: list[Skill]
    units: list[UnitRef]
    can: Can
    ai_available: bool
    tus_target: str = "training_media"


# ---------------------------------------------------------------- the axes of the library


class TopicWrite(BaseModel):
    name_ar: str = Field(min_length=2, max_length=120)
    name_fr: str | None = Field(default=None, max_length=120)
    name_en: str | None = Field(default=None, max_length=120)
    summary: str | None = Field(default=None, max_length=500)
    parent_id: uuid.UUID | None = None
    skill_keys: SkillKeys = Field(default_factory=list, max_length=8)
    sort: int = Field(default=0, ge=0, le=999)
    gouvernorat_code: int | None = None

    _n = field_validator("skill_keys")(_names)


class TopicOut(BaseModel):
    id: uuid.UUID
    key: str | None
    gouvernorat_code: int | None
    parent_id: uuid.UUID | None
    name_ar: str
    name_fr: str | None
    name_en: str | None
    summary: str | None
    skill_keys: list[str]
    sort: int
    depth: int
    visibility: Visibility
    visibility_reason: str | None
    # What sits directly in the axis (the dashboard adds up the branches).
    lessons: int = 0
    questions: int = 0
    videos: int = 0
    pdfs: int = 0
    updated_at: datetime


# ---------------------------------------------------------------- lessons


class Paragraph(BaseModel):
    title: str = Field(min_length=1, max_length=200)
    body: str = Field(min_length=1, max_length=4000)


class LessonWrite(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    summary: str | None = Field(default=None, max_length=1000)
    skill_keys: SkillKeys = Field(default_factory=list, max_length=8)
    min_level: int = Field(default=0, ge=0, le=9)
    kind_keys: list[str] = Field(default_factory=list, max_length=8)
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=8)
    minutes: int = Field(default=8, ge=1, le=30)
    paragraphs: list[Paragraph] = Field(default_factory=list, max_length=domain.PARAGRAPHS_MAX)
    media_ids: list[uuid.UUID] = Field(default_factory=list, max_length=12)
    pass_pct: int | None = Field(default=None, ge=50, le=100)
    quiz_size: int | None = Field(default=None, ge=3, le=10)
    max_attempts: int | None = Field(default=None, ge=1, le=10)
    validity_months: int | None = Field(default=None, ge=1, le=120)
    offline: bool = True
    # A national account writes national content (None) or a gouvernorat's; a regional one its own only.
    gouvernorat_code: int | None = None

    _n = field_validator("skill_keys", "kind_keys")(_names)


class LessonQuestionsWrite(BaseModel):
    question_ids: list[uuid.UUID] = Field(max_length=60)


class VisibilityWrite(BaseModel):
    visibility: Visibility
    reason: str = Field(min_length=3, max_length=500)


class LessonRow(BaseModel):
    id: uuid.UUID
    title: str
    skill_keys: list[str]
    kind_keys: list[str]
    topic_ids: list[uuid.UUID]
    minutes: int
    state: Literal["draft", "published", "archived"]
    visibility: Visibility
    gouvernorat_code: int | None
    questions: int
    pending_questions: int
    media: int
    done: int
    # A held update waits for «نشر التحيين» (the agents see the published version meanwhile).
    has_update: bool = False
    # The questions the apps draw from (approved, shown, not under update); a published lesson under the minimum
    # has its quiz paused in the apps and is flagged to the training team.
    usable_questions: int = 0
    quiz_short: bool = False
    updated_at: datetime


class QuestionOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int | None
    skill_keys: list[str]
    topic_ids: list[uuid.UUID]
    text: str
    options: list[str]
    correct: int
    explanation: str | None
    ref: dict[str, Any]
    tags: list[str]
    difficulty: Difficulty
    origin: Literal["school", "manual", "ai"]
    review: Literal["pending", "approved", "rejected"]
    review_reason: str | None
    reviewed_by_name: str | None
    active: bool
    visibility: Visibility
    version: int
    # The held update of a question a published lesson uses: the question is out of the apps until it is published.
    pending: dict[str, Any] | None = None
    pending_by_name: str | None = None
    pending_at: datetime | None = None
    lessons: int = 0
    # The share of right answers over every attempt that met the question (None before any).
    right_pct: int | None = None
    answered: int = 0
    updated_at: datetime


class MediaOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int | None
    kind: Literal["video", "pdf"]
    title: str
    skill_keys: list[str]
    kind_keys: list[str]
    topic_ids: list[uuid.UUID]
    source: str | None
    content_type: str
    bytes: int
    mobile_bytes: int | None
    duration_s: int | None
    pages: int | None
    chapters: list[dict[str, Any]]
    version: int
    # A new version of this medium: unseen by the agents until published, then it replaces it in the lessons.
    replaces_id: uuid.UUID | None = None
    state: Literal["uploading", "verifying", "processing", "ready", "rejected"]
    visibility: Visibility
    visibility_reason: str | None
    published: bool
    created_by_name: str | None
    created_at: datetime
    lessons: int = 0


class LessonOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int | None
    title: str
    summary: str | None
    skill_keys: list[str]
    min_level: int
    kind_keys: list[str]
    topic_ids: list[uuid.UUID]
    minutes: int
    paragraphs: list[Paragraph]
    media: list[MediaOut]
    pass_pct: int | None
    quiz_size: int | None
    max_attempts: int | None
    validity_months: int | None
    offline: bool
    state: Literal["draft", "published", "archived"]
    visibility: Visibility
    visibility_reason: str | None
    version: int
    questions: list[QuestionOut]
    # The held update of a published lesson (its fields, and ``question_ids`` when the quiz changed).
    pending: dict[str, Any] | None = None
    pending_by_name: str | None = None
    pending_at: datetime | None = None
    created_by_name: str | None
    published_at: datetime | None
    updated_at: datetime


# ---------------------------------------------------------------- the bank


class QuestionWrite(BaseModel):
    text: str = Field(min_length=5, max_length=500)
    options: list[str] = Field(min_length=domain.OPTIONS_MIN, max_length=domain.OPTIONS_MAX)
    correct: int = Field(ge=0, le=5)
    explanation: str | None = Field(default=None, max_length=1000)
    skill_keys: SkillKeys = Field(default_factory=list, max_length=8)
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=8)
    tags: list[str] = Field(default_factory=list, max_length=10)
    difficulty: Difficulty = "medium"
    ref: dict[str, Any] = Field(default_factory=dict)
    origin: Literal["school", "manual"] = "manual"
    gouvernorat_code: int | None = None
    # Add it to this lesson at the end of its list.
    lesson_id: uuid.UUID | None = None

    _n = field_validator("skill_keys", "tags")(_names)

    @model_validator(mode="after")
    def _check(self) -> "QuestionWrite":
        self.options = [o.strip() for o in self.options]
        if any(not o or len(o) > 300 for o in self.options) or len(set(self.options)) != len(self.options):
            raise ValueError("options must be distinct, 1 to 300 characters")
        if self.correct >= len(self.options):
            raise ValueError("correct must name one of the options")
        allowed = {"lesson_id", "paragraph", "media_id", "second", "page"}
        if set(self.ref) - allowed:
            raise ValueError("unknown reference")
        return self


class ReviewWrite(BaseModel):
    decision: Literal["approve", "reject"]
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _why(self) -> "ReviewWrite":
        if self.decision == "reject" and not (self.reason or "").strip():
            raise ValueError("a rejection needs a reason")
        return self


class ImportResult(BaseModel):
    created: int
    skipped: list[dict[str, Any]]


class DraftResult(BaseModel):
    created: list[QuestionOut]


# ---------------------------------------------------------------- media


class MediaWrite(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    skill_keys: SkillKeys = Field(default_factory=list, max_length=8)
    kind_keys: list[str] = Field(default_factory=list, max_length=8)
    topic_ids: list[uuid.UUID] = Field(default_factory=list, max_length=8)
    source: str | None = Field(default=None, max_length=200)
    chapters: list[dict[str, Any]] = Field(default_factory=list, max_length=30)
    published: bool = False
    gouvernorat_code: int | None = None

    _n = field_validator("skill_keys", "kind_keys")(_names)

    @field_validator("chapters")
    @classmethod
    def _chapters(cls, value: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out = []
        for c in value:
            at, title = c.get("at"), str(c.get("title", "")).strip()
            if not isinstance(at, int) or at < 0 or not title or len(title) > 120:
                raise ValueError("a chapter is {at: seconds, title}")
            out.append({"at": at, "title": title})
        return sorted(out, key=lambda c: c["at"])


class MediaUrl(BaseModel):
    url: str
    mobile_url: str | None


class SyncStatus(BaseModel):
    """What is published against what is updated, and the phones in step with the library."""

    revision: int
    held_lessons: int
    held_questions: int
    held_media: int
    # Published lessons whose quiz fell under the minimum (questions under update or withdrawn).
    short_lessons: int
    devices: int
    devices_current: int
    devices_behind: int
    devices_never: int
    last_sync: datetime | None


# ---------------------------------------------------------------- campaigns


class CampaignWrite(BaseModel):
    title: str = Field(min_length=3, max_length=200)
    source_kind: Literal["incident", "protocol", "season", "ai", "other"]
    source_ref: str | None = Field(default=None, max_length=200)
    incident_id: uuid.UUID | None = None
    lesson_ids: list[uuid.UUID] = Field(min_length=1, max_length=10)
    skill_keys: SkillKeys = Field(default_factory=list, max_length=8)
    unit_ids: list[uuid.UUID] = Field(default_factory=list, max_length=200)
    agent_ids: list[uuid.UUID] = Field(default_factory=list, max_length=2000)
    target_gouvernorats: list[int] = Field(default_factory=list, max_length=24)
    due: date
    suggestion_id: uuid.UUID | None = None


class CampaignOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int | None
    title: str
    source_kind: str
    source_ref: str | None
    incident_id: uuid.UUID | None
    lesson_ids: list[uuid.UUID]
    lesson_titles: list[str]
    skill_keys: list[str]
    unit_ids: list[uuid.UUID]
    target_gouvernorats: list[int]
    agents: int
    due: date
    state: Literal["active", "closed"]
    assigned: int
    done: int
    done_in_time: int
    pct: int
    created_by_name: str | None
    created_at: datetime
    closed_at: datetime | None


class UnitProgress(BaseModel):
    unit_id: uuid.UUID | None
    unit_name: str | None
    gouvernorat_code: int
    assigned: int
    done: int
    pct: int


class CampaignProgress(BaseModel):
    campaign: CampaignOut
    units: list[UnitProgress]


# ---------------------------------------------------------------- the board and the results sheet


class SheetRow(BaseModel):
    assignment_id: uuid.UUID
    agent_id: uuid.UUID
    agent_name: str
    matricule: str
    rank: str | None
    unit_id: uuid.UUID | None
    unit_name: str | None
    gouvernorat_code: int
    lesson_id: uuid.UUID
    lesson_title: str
    reason: str
    campaign_title: str | None
    skill_key: str | None
    assigned_at: datetime
    due: date | None
    done_at: datetime | None
    attempts: int
    best_pct: int | None
    status: Literal["done", "done_late", "late", "in_progress", "not_started", "cancelled"]


class Sheet(BaseModel):
    period_from: date
    period_to: date
    rows: list[SheetRow]
    counts: dict[str, int]
    in_time_pct: int | None
    mean_pct: int | None
    truncated: bool


class AgentAlert(BaseModel):
    agent_id: uuid.UUID
    agent_name: str
    unit_name: str | None
    kind: Literal["late", "failed", "cert_soon"]
    lesson_title: str | None
    due: date | None
    detail: str | None


class UnitRow(BaseModel):
    unit_id: uuid.UUID | None
    unit_name: str | None
    gouvernorat_code: int
    agents: int
    open: int
    late: int
    done: int
    in_time_pct: int | None


class WeakQuestion(BaseModel):
    question_id: uuid.UUID
    text: str
    answered: int
    right_pct: int


class Board(BaseModel):
    in_time_pct: int | None
    late: int
    open: int
    certs_soon: int
    first_try_pct: int | None
    alerts: list[AgentAlert]
    units: list[UnitRow]
    weak: list[WeakQuestion]
    campaigns: list[CampaignOut]


class AgentSkillLine(BaseModel):
    skill_key: str
    level: int
    cert_expires: date | None
    days_left: int | None
    open_lessons: list[str]


class AttemptOut(BaseModel):
    id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_title: str
    taken_at: datetime
    score_pct: int
    passed: bool
    practice: bool


class AssignmentOut(BaseModel):
    id: uuid.UUID
    lesson_id: uuid.UUID
    lesson_title: str
    reason: str
    campaign_title: str | None
    skill_key: str | None
    cert_expires: date | None
    due: date | None
    state: Literal["open", "done", "cancelled"]
    status: str
    attempts: int
    best_pct: int | None
    done_at: datetime | None


class AgentTraining(BaseModel):
    agent_id: uuid.UUID
    agent_name: str
    unit_name: str | None
    skills: list[AgentSkillLine]
    assignments: list[AssignmentOut]
    attempts: list[AttemptOut]


class ManualAssign(BaseModel):
    lesson_id: uuid.UUID
    due: date | None = None


class HeadWrite(BaseModel):
    agent_id: uuid.UUID | None


class SuggestionOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int
    kind: Literal["campaign", "lesson_needed", "agent_lesson"]
    title: str
    detail: str | None
    evidence: dict[str, Any]
    agent_id: uuid.UUID | None
    agent_name: str | None
    lesson_id: uuid.UUID | None
    state: Literal["open", "accepted", "dismissed"]
    reason: str | None
    decided_by_name: str | None
    created_at: datetime


class SuggestionDecide(BaseModel):
    decision: Literal["accept", "dismiss"]
    reason: str | None = Field(default=None, max_length=500)

    @model_validator(mode="after")
    def _why(self) -> "SuggestionDecide":
        if self.decision == "dismiss" and not (self.reason or "").strip():
            raise ValueError("a dismissal needs a reason")
        return self


class SlotWrite(BaseModel):
    unit_id: uuid.UUID
    starts_at: datetime
    minutes: int = Field(default=25, ge=10, le=240)
    lesson_ids: list[uuid.UUID] = Field(default_factory=list, max_length=6)
    note: str | None = Field(default=None, max_length=300)


class SlotOut(BaseModel):
    id: uuid.UUID
    unit_id: uuid.UUID
    unit_name: str | None
    gouvernorat_code: int
    starts_at: datetime
    minutes: int
    lesson_ids: list[uuid.UUID]
    lesson_titles: list[str]
    note: str | None
    state: Literal["planned", "cancelled", "done"]
    cancelled_reason: str | None
    created_by_name: str | None


class CancelWrite(BaseModel):
    reason: str = Field(min_length=3, max_length=300)


# ---------------------------------------------------------------- the staff app


class CrewQuestion(BaseModel):
    """A question as the phone keeps it offline: the answer is there so the phone shows the result without a network;
    the server scores again when the attempt arrives."""

    id: uuid.UUID
    version: int
    text: str
    options: list[str]
    correct: int
    explanation: str | None
    paragraph: int | None


class CrewMedia(BaseModel):
    id: uuid.UUID
    kind: Literal["video", "pdf"]
    title: str
    skill_keys: list[str]
    topic_ids: list[uuid.UUID]
    duration_s: int | None
    pages: int | None
    bytes: int
    chapters: list[dict[str, Any]]
    version: int


class CrewLesson(BaseModel):
    id: uuid.UUID
    title: str
    summary: str | None
    skill_keys: list[str]
    topic_ids: list[uuid.UUID]
    minutes: int
    paragraphs: list[Paragraph]
    media: list[CrewMedia]
    questions: list[CrewQuestion]
    pass_pct: int
    quiz_size: int
    max_attempts: int
    # False while too many of its questions are under update or withdrawn: the lesson reads, the quiz waits.
    quiz_open: bool = True
    version: int
    offline: bool


class CrewAssignment(BaseModel):
    id: uuid.UUID
    lesson_id: uuid.UUID
    reason: str
    campaign_title: str | None
    skill_key: str | None
    cert_expires: date | None
    due: date | None
    attempts: int
    best_pct: int | None
    state: Literal["open", "done", "cancelled"]


class CrewCert(BaseModel):
    skill_key: str
    skill_name: dict[str, str]
    level: int
    cert_expires: date | None


class CrewMine(BaseModel):
    agent: bool
    assignments: list[CrewAssignment]
    suggested: list[CrewAssignment]
    lessons: list[CrewLesson]
    certificates: list[CrewCert]
    done_this_year: int


class CrewTopic(BaseModel):
    id: uuid.UUID
    parent_id: uuid.UUID | None
    name_ar: str
    name_fr: str | None
    name_en: str | None
    sort: int


class CrewLibrary(BaseModel):
    # The revision of the library (also the ETag): the phone asks again with If-None-Match and gets 304 when unchanged.
    revision: int
    # The axes the agent may browse (shown, under shown axes); the lessons, questions and media carry theirs.
    topics: list[CrewTopic]
    lessons: list[CrewLesson]
    media: list[CrewMedia]


class CrewAnswer(BaseModel):
    question_id: uuid.UUID
    choice: int | None = Field(default=None, ge=0, le=5)


class CrewAttemptWrite(BaseModel):
    lesson_id: uuid.UUID
    local_id: str = Field(min_length=8, max_length=64, pattern=r"^[A-Za-z0-9_-]+$")
    taken_at: datetime
    practice: bool = False
    answers: list[CrewAnswer] = Field(min_length=1, max_length=10)


class CrewAttemptOut(BaseModel):
    id: uuid.UUID
    score_pct: int
    passed: bool
    review: list[int]
    attempts: int | None
    max_attempts: int
    created: bool


class CrewMediaUrl(BaseModel):
    url: str
    bytes: int
