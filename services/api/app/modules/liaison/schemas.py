"""Informing the partner bodies by phone, OS20: request and response bodies."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.decision.schemas import Bilingual

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=160)]
Short = Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)]
Text500 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^[0-9+ ]{3,20}$")]
Agency = Annotated[str, StringConstraints(pattern=r"^[a-z_]{2,30}$")]
# Report 15 (ح4): "international", a foreign team with its country and its diplomatic contact.
Category = Literal["civil", "security", "ministry", "regional", "public", "international"]
Country = Annotated[str, StringConstraints(pattern=r"^[A-Z]{2}$")]
Diplomatic = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Kind = Literal["internal", "external"]
#: «ء-حماية شريك» (0173): a body's tone inside the royal frame; never the emergency red (198, SOS, alerts).
BodyColour = Literal["navy", "teal", "green", "amber", "purple", "sky", "orange", "pink", "slate"]
Result = Literal["answered", "no_answer", "busy", "wrong_number"]
Via = Literal["softphone", "manual"]


class Point(BaseModel):
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)


# ---------------------------------------------------------------- the contact system


class OfficialIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
    role: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    phones: list[Phone] = Field(min_length=1, max_length=4)
    email: Short | None = None
    duty: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    position: int = Field(default=1, ge=1, le=50)


class OfficialPatch(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)] | None = None
    role: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    phones: list[Phone] | None = Field(default=None, min_length=1, max_length=4)
    email: Short | None = None
    duty: Annotated[str, StringConstraints(strip_whitespace=True, max_length=120)] | None = None
    position: int | None = Field(default=None, ge=1, le=50)
    #: The last update the screen read: an official changed since then answers 409 ``version_conflict``.
    updated_at: datetime | None = None


class OfficialOut(BaseModel):
    id: uuid.UUID
    body_id: uuid.UUID
    name: str
    role: str | None
    phones: list[str]
    email: str | None
    duty: str | None
    position: int
    status: str
    updated_at: datetime
    updated_by_name: str | None


class BodyIn(BaseModel):
    #: Empty for a national body (central room only); a regional room adds bodies of its own gouvernorat.
    gouvernorat_code: int | None = Field(default=None, ge=1, le=99)
    category: Category
    kind: Kind = "external"
    agency: Agency | None = None
    name: Name
    domain: Short | None = None
    address: Short | None = None
    location: Point | None = None
    public_phone: Phone | None = None
    officials: list[OfficialIn] = Field(default_factory=list, max_length=10)
    #: The report from which a missing body was added.
    origin_incident_id: uuid.UUID | None = None
    #: Self-audit item 9: the institution this body is (its place follows the institution).
    org_id: uuid.UUID | None = None
    #: Report 15 (ح4): an international body's country (ISO 3166-1 alpha-2) and its diplomatic contact.
    country: Country | None = None
    diplomatic_contact: Diplomatic | None = None
    colour: BodyColour | None = None


class BodyPatch(BaseModel):
    category: Category | None = None
    name: Name | None = None
    domain: Short | None = None
    address: Short | None = None
    location: Point | None = None
    public_phone: Phone | None = None
    #: Self-audit item 9: link the body to its institution, or unlink it (null).
    org_id: uuid.UUID | None = None
    country: Country | None = None
    diplomatic_contact: Diplomatic | None = None
    #: The body's tone in its app, or none (null).
    colour: BodyColour | None = None
    version: int


class BodyOut(BaseModel):
    id: uuid.UUID
    gouvernorat_code: int | None
    category: str
    kind: str
    agency: str | None
    name: str
    domain: str | None
    address: str | None
    location: Point | None
    public_phone: str | None
    status: str
    created_by_name: str | None
    updated_at: datetime
    updated_by_name: str | None
    version: int
    #: OS20-1: the body's channel (``phone`` when the automatic link is hidden from the caller).
    channel: str = "phone"
    #: Crisis management (0148): "contacted" (by phone, the default) or "inside" the platform; set by the sysadmin.
    mode: Literal["contacted", "inside"] = "contacted"
    mode_changed_by_name: str | None = None
    mode_changed_at: datetime | None = None
    #: Phase 3c (0152): the most accounts the body may hold at once, set with its accounts manager.
    accounts_cap: int | None = None
    #: Self-audit item 9: the institution this body is, if linked (its address, position and phone come from it).
    org_id: uuid.UUID | None = None
    org_name: str | None = None
    country: str | None = None
    diplomatic_contact: str | None = None
    #: «ء-حماية شريك» (0173): the body's tone inside the royal frame, or none.
    colour: str | None = None
    #: The caller's room keeps this body (regional: its gouvernorat; central: the national bodies).
    editable: bool
    officials: list[OfficialOut]
    #: The officials archived from this body, kept with their history and restored from the contact system.
    archived_officials: list[OfficialOut] = Field(default_factory=list)


class BodyModeIn(BaseModel):
    mode: Literal["contacted", "inside"]
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=500)]


# ---------------------------------------------------------------- a report


class LevelIn(BaseModel):
    level: Literal[1, 2]
    note: Short | None = None


class LevelOut(BaseModel):
    level: int
    note: str | None
    set_by_name: str | None
    set_at: datetime


class PartyIn(BaseModel):
    body_id: uuid.UUID
    official_id: uuid.UUID | None = None
    suggested: bool = False
    reason: Short | None = None


class PartiesIn(BaseModel):
    parties: list[PartyIn] = Field(min_length=1, max_length=30)


class PartyPatch(BaseModel):
    official_id: uuid.UUID


class CallIn(BaseModel):
    official_id: uuid.UUID | None = None
    number: Phone
    via: Via
    #: The softphone call (telephony) when the call was placed from the room's softphone.
    telephony_call_id: uuid.UUID | None = None
    duration_s: int | None = Field(default=None, ge=0, le=86_400)
    result: Result
    asked: Text500 | None = None
    promised: Text500 | None = None
    eta_min: int | None = Field(default=None, ge=0, le=1440)
    note: Text500 | None = None
    #: Remind the room to call back in so many minutes (0: no reminder).
    follow_up_min: int = Field(default=0, ge=0, le=240)


class CallOut(BaseModel):
    id: uuid.UUID
    incident_id: uuid.UUID
    party_id: uuid.UUID
    body_name: str
    official_id: uuid.UUID | None
    official_name: str | None
    number: str
    via: str
    telephony_call_id: uuid.UUID | None
    duration_s: int | None
    result: str
    asked: str | None
    promised: str | None
    eta_min: int | None
    note: str | None
    follow_up_at: datetime | None
    follow_up_done_at: datetime | None
    follow_up_due: bool
    by_name: str | None
    at: datetime
    incident_title: str | None = None
    incident_category: str | None = None


class PartyOut(BaseModel):
    id: uuid.UUID
    body_id: uuid.UUID
    official_id: uuid.UUID | None
    body_name: str
    official_name: str | None
    official_role: str | None
    #: The official's phones (contact system now), then the body's public number.
    phones: list[str]
    public_phone: str | None
    agency: str | None
    category: str | None
    suggested: bool
    reason: str | None
    added_by_name: str | None
    added_at: datetime
    removed_at: datetime | None
    #: The result of the last call; empty: not called yet.
    last_result: str | None
    calls: list[CallOut]
    #: OS20-1: the body's channel (``phone`` when the automatic link is hidden from the caller) and its share.
    channel: str = "phone"
    share: "ShareOut | None" = None


class Suggestion(BaseModel):
    agency: str
    kind: Kind
    #: The body of the contact system (the gouvernorat's, else the national one); empty when it is missing.
    body_id: uuid.UUID | None
    name: str
    public_phone: str | None
    reason: Bilingual
    missing: bool
    in_report: bool


class IncidentLiaison(BaseModel):
    incident_id: uuid.UUID
    gouvernorat_code: int | None
    level: LevelOut | None
    parties: list[PartyOut]
    suggestions: list[Suggestion]


class UsedBefore(BaseModel):
    body_id: uuid.UUID
    official_id: uuid.UUID | None
    body_name: str
    official_name: str | None
    times: int
    last_incident_id: uuid.UUID
    last_at: datetime


class HistoryParty(BaseModel):
    body_id: uuid.UUID
    official_id: uuid.UUID | None
    body_name: str
    official_name: str | None
    official_role: str | None
    last_result: str | None
    calls: int


class HistoryRow(BaseModel):
    incident_id: uuid.UUID
    title: str | None
    category: str
    gouvernorat_code: int | None
    status: str
    opened_at: datetime
    level: int | None
    parties: list[HistoryParty]


class PickerOut(BaseModel):
    suggestions: list[Suggestion]
    #: Bodies informed in earlier reports of the same kind.
    used_before: list[UsedBefore]
    #: Earlier reports and the parties informed in them, newest first.
    history: list[HistoryRow]


# ---------------------------------------------------------------- OS20-1, the automatic link

Channel = Literal["two_way", "notify", "trial", "phone"]
#: What a body reads as (0172): ``app`` for a body inside the platform without an automatic link («ء-حماية شريك»).
ChannelOut = Literal["two_way", "notify", "trial", "phone", "app"]
#: What a share can carry, in the order of the share panel. The first three are always sent.
ShareField = Literal["kind", "location", "time", "casualties", "means", "description", "warnings", "photos", "reporter"]
Rule = Literal["send", "reason", "never"]
ShareState = Literal["pending", "received", "accepted", "en_route", "on_scene", "declined"]
InboundState = Literal["new", "created", "linked", "declined"]
AnswerState = Literal["received", "accepted", "en_route", "on_scene", "declined"]


class AgreementIn(BaseModel):
    channel: Channel
    reference: Short | None = None
    signed_on: date | None = None
    #: The body's endpoint (https only); empty for the trial channel (the simulated partner answers in the server).
    endpoint: Annotated[str, StringConstraints(strip_whitespace=True, pattern=r"^https://[^ ]{4,300}$")] | None = None
    key_expires_on: date | None = None
    #: Field → send, reason (only with a written reason) or never. Missing fields: never.
    profile: dict[ShareField, Rule] = Field(default_factory=dict)
    receipt_window_s: int = Field(default=60, ge=10, le=600)
    attempts: int = Field(default=3, ge=1, le=10)
    #: The version read (0: no agreement yet).
    version: int = 0


class AgreementOut(BaseModel):
    body_id: uuid.UUID
    channel: ChannelOut
    reference: str | None
    signed_on: date | None
    endpoint: str | None
    key_id: str | None
    key_expires_on: date | None
    key_expiring: bool
    profile: dict[str, str]
    receipt_window_s: int
    attempts: int
    tested_at: datetime | None
    test_ok: bool | None
    test_detail: str | None
    updated_at: datetime | None
    updated_by_name: str | None
    version: int
    #: The last 30 days: messages sent, received by the body, and the mean time to receipt in seconds.
    sent_30d: int
    received_30d: int
    receipt_s: float | None


class KeyOut(BaseModel):
    """The new key of a body, shown once to hand over to the body under the agreement."""

    key_id: str
    secret: str
    agreement: AgreementOut


#: Hand-over (0175): what a body or the room hands over to another on a report.
HandoverWhat = Literal["injured", "fire", "scene", "other"]


class HandoverIn(BaseModel):
    what: HandoverWhat


class ShareIn(BaseModel):
    fields: list[ShareField] = Field(min_length=3, max_length=9)
    #: Required when a field the profile sends only with a reason is chosen (photos, the reporter).
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=5, max_length=300)] | None = None
    #: The short description the agent writes.
    note: Text500 | None = None
    #: Hand-over (0175): ``handover`` hands the report over to the body (what is required then).
    purpose: Literal["inform", "handover"] = "inform"
    handover_what: HandoverWhat | None = None


class MessageIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=1, max_length=500)]


class MessageOut(BaseModel):
    id: uuid.UUID
    direction: Literal["out", "in"]
    text: str
    by_name: str | None
    at: datetime
    received_at: datetime | None


class ShareOut(BaseModel):
    id: uuid.UUID
    channel: str
    fields: list[str]
    reason: str | None
    note: str | None
    state: ShareState
    sent_at: datetime
    received_at: datetime | None
    accepted_at: datetime | None
    means: str | None
    eta_at: datetime | None
    en_route_at: datetime | None
    on_scene_at: datetime | None
    declined_at: datetime | None
    declined_reason: str | None
    attempts: int
    #: No receipt after the agreement's attempts or window: the room calls the body (the attempts go on).
    call_now: bool
    simulated: bool
    by_name: str | None
    messages: list[MessageOut]
    purpose: Literal["inform", "handover"] = "inform"
    handover_what: HandoverWhat | None = None
    handed_at: datetime | None = None


class ShareOffer(BaseModel):
    """What the share panel opens on: the profile of the body and the fields the room may send."""

    channel: ChannelOut
    profile: dict[str, str]
    #: The message as the body would receive it now (the fields of the profile that are sent).
    preview: dict[str, object]


class InboundOut(BaseModel):
    id: uuid.UUID
    body_id: uuid.UUID
    body_name: str
    channel: str
    kind: Literal["incident", "support", "handover"]
    category: str | None
    title: str
    description: str | None
    address: str | None
    location: Point | None
    their_ref: str | None
    received_at: datetime
    state: InboundState
    decided_at: datetime | None
    decided_by_name: str | None
    report_id: uuid.UUID | None
    incident_id: uuid.UUID | None
    decline_reason: str | None
    simulated: bool
    #: An open report of the same kind nearby (1 km, the last hour): linking avoids a duplicate.
    nearby_incident_id: uuid.UUID | None
    nearby_title: str | None
    nearby_distance_m: int | None
    #: «ء-حماية شريك» phase 2 (0172): a request of a body to another body, which the room follows; the member who
    #: asked; the asked body's answer (the steps of a share) and the short messages between the two bodies.
    to_body_id: uuid.UUID | None = None
    to_body_name: str | None = None
    from_name: str | None = None
    answer_state: AnswerState | None = None
    answered_at: datetime | None = None
    answer_means: str | None = None
    answer_eta_at: datetime | None = None
    answer_reason: str | None = None
    answered_by_name: str | None = None
    messages: list[MessageOut] = Field(default_factory=list)
    #: Hand-over (0175): what the body hands over, on a request of kind ``handover``.
    handover_what: HandoverWhat | None = None


class LinkIn(BaseModel):
    incident_id: uuid.UUID


class DeclineIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=300)]


class CreateIn(BaseModel):
    #: The category of the report (the body's own when empty).
    category: Annotated[str, StringConstraints(pattern=r"^[a-z_]{2,40}$")] | None = None


class ExchangeRow(BaseModel):
    id: uuid.UUID
    at: datetime
    direction: Literal["out", "in"]
    body_id: uuid.UUID | None
    body_name: str | None
    channel: str | None
    event: str
    incident_id: uuid.UUID | None
    incident_title: str | None
    delivery: str
    signature_ok: bool | None
    attempts: int
    simulated: bool
    error: str | None
    by_name: str | None


class ExchangeDetail(ExchangeRow):
    idempotency_key: str
    payload: dict[str, object]
    received_at: datetime | None


class SimOfferIn(BaseModel):
    """[SIM] An offer from a body on the trial channel, to try the inbox."""

    body_id: uuid.UUID
    kind: Literal["incident", "support"] = "incident"
    title: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    category: Annotated[str, StringConstraints(pattern=r"^[a-z_]{2,40}$")] | None = None
    location: Point | None = None
    address: Short | None = None


PartyOut.model_rebuild()
IncidentLiaison.model_rebuild()
