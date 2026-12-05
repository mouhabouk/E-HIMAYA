"""Shapes of the hospital capacity routes (OS5)."""

import uuid
from datetime import date, datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

from app.modules.orgs.schemas import Point

Name = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=120)]
Phone = Annotated[str, StringConstraints(strip_whitespace=True, min_length=6, max_length=20)]
ShortText = Annotated[str, StringConstraints(strip_whitespace=True, max_length=500)]
BedKey = Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_]{1,39}$")]
Beds = Annotated[dict[BedKey, Annotated[int, Field(ge=0, le=5000)]], Field(max_length=40)]
Role = Literal["admin", "editor", "member"]
ErStatus = Literal["normal", "saturated", "closed"]
Category = Literal["university", "regional", "district", "local", "private", "military", "other"]
TransportKind = Literal["patient_transfer", "oxygen_escort", "disinfection", "other"]


# ---------------------------------------------------------------- institution kinds (the portal's drop-down)


class KindItem(BaseModel):
    kind: str
    shown: bool
    in_menu: bool = False
    sort: int
    label_ar: str | None
    label_fr: str | None
    label_en: str | None
    icon: str | None
    orgs: int = 0


class KindMenuOut(BaseModel):
    """The drop-down «صبغة المؤسسة» of the portal's sign-in window: the kinds shown, in order."""

    shown: bool
    kinds: list[KindItem]


class KindPatch(BaseModel):
    shown: bool | None = None
    in_menu: bool | None = None
    sort: Annotated[int, Field(ge=0, le=99)] | None = None
    label_ar: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    label_fr: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    label_en: Annotated[str, StringConstraints(strip_whitespace=True, max_length=80)] | None = None
    icon: Annotated[str, StringConstraints(pattern=r"^[a-z][a-z0-9_-]{0,39}$")] | None = None


class MenuPatch(BaseModel):
    shown: bool


class KindCheckIn(BaseModel):
    kind: Annotated[str, StringConstraints(max_length=40)]


class KindCheckOut(BaseModel):
    """Whether the account may enter the space of the kind it chose (the server decides, never the page)."""

    allowed: bool
    kinds: list[str]
    reason: Literal["ok", "kind_crossing", "kind_hidden", "no_institution"]


# ---------------------------------------------------------------- accounts and the nominative list


class AccountRequestIn(BaseModel):
    full_name: Name
    phone: Phone
    title: Name
    org_id: uuid.UUID | None = None
    org_name: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    source: Literal["app", "portal"] = "portal"


class AccountRequestOut(BaseModel):
    id: uuid.UUID
    full_name: str
    phone: str | None
    title: str
    org_id: uuid.UUID | None
    org_name: str | None
    source: str
    status: str
    role: str | None
    can_card: bool
    can_capacity: bool
    can_delete: bool
    reason: str | None
    decided_by_name: str | None
    decided_at: datetime | None
    created_at: datetime
    on_list: bool | None = None


class ActivateIn(BaseModel):
    org_id: uuid.UUID
    role: Role = "editor"
    can_card: bool = True
    can_capacity: bool = True
    can_delete: bool = False


class DecisionIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class NominalEntry(BaseModel):
    name: Name
    title: Name
    phone: Phone


class NominalListIn(BaseModel):
    director_name: Name
    sent_on: date
    entries: Annotated[list[NominalEntry], Field(min_length=1, max_length=200)]


class NominalEntryOut(BaseModel):
    name: str
    title: str
    phone: str | None
    account: Literal["active", "pending", "none", "suspended"]


class NominalListOut(BaseModel):
    id: uuid.UUID
    org_id: uuid.UUID
    org_name: str
    director_name: str
    sent_on: date
    source: str
    recorded_by_name: str | None
    created_at: datetime
    entries: list[NominalEntryOut]


class HealthOrgOut(BaseModel):
    id: uuid.UUID
    name: str
    status: str
    gouvernorat_code: int | None
    hospitals: int
    members: int
    has_list: bool


# ---------------------------------------------------------------- shared lists


class BedTypeOut(BaseModel):
    key: str
    name_ar: str
    name_fr: str | None
    name_en: str | None
    family: str
    sort: int


class BedTypeIn(BaseModel):
    key: BedKey
    name_ar: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=60)]
    name_fr: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None
    name_en: Annotated[str, StringConstraints(strip_whitespace=True, max_length=60)] | None = None


class SpecialtyOut(BaseModel):
    id: uuid.UUID
    name: str
    hospitals: int = 0


class SpecialtyIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]


class MergeIn(BaseModel):
    into: uuid.UUID


# ---------------------------------------------------------------- hospitals


class BasePlace(BaseModel):
    """A hospital of the field survey's layer, to pick (no copy, no duplicate)."""

    feature_id: uuid.UUID
    name: str
    layer: str
    lat: float
    lon: float
    gouvernorat_code: int | None
    phone: str | None
    claimed: bool
    simulated: bool


class LiveOut(BaseModel):
    er_status: str
    beds_free: dict[str, int]
    note: str | None
    at: datetime
    by_name: str | None
    stale: bool
    oxygen_stock_l: int | None = None
    oxygen_daily_l: int | None = None
    oxygen_days: float | None = None
    admissions: int | None = None
    discharges: int | None = None
    transfers: int | None = None
    staff_absent: int | None = None
    occupancy: float | None = None


class HospitalOut(BaseModel):
    id: uuid.UUID
    feature_id: uuid.UUID
    org_id: uuid.UUID
    name: str
    category: str
    gouvernorat_code: int | None
    lat: float
    lon: float
    reception_phone: str | None
    er_phone: str | None
    beds_total: dict[str, int]
    specialties: list[SpecialtyOut]
    er_entrance: Point | None
    version: int
    archived: bool
    archive_reason: str | None
    updated_by_name: str | None
    updated_at: datetime
    complete: int
    simulated: bool
    # The live capacity, only while an activated crisis axis covers its gouvernorat.
    activation_id: uuid.UUID | None = None
    health: bool = False
    live: LiveOut | None = None
    open_proposals: int = 0


class ClaimIn(BaseModel):
    feature_id: uuid.UUID


class CardIn(BaseModel):
    version: int
    category: Category
    reception_phone: Phone | None = None
    er_phone: Phone | None = None
    beds_total: Beds = Field(default_factory=dict)
    specialties: Annotated[list[uuid.UUID], Field(max_length=80)] = Field(default_factory=list)
    er_entrance: Point | None = None


class ArchiveIn(BaseModel):
    reason: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ProposeNewIn(BaseModel):
    name: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=200)]
    location: Point
    note: ShortText | None = None


class LocationReportIn(BaseModel):
    location: Point | None = None
    note: Annotated[str, StringConstraints(strip_whitespace=True, min_length=3, max_length=500)]


class ProposalOut(BaseModel):
    id: uuid.UUID
    kind: str
    org_id: uuid.UUID
    org_name: str
    hospital_id: uuid.UUID | None
    hospital_name: str | None
    name: str | None
    lat: float | None
    lon: float | None
    note: str | None
    status: str
    decided_by_name: str | None
    decided_at: datetime | None
    created_at: datetime


class ProposalDecisionIn(BaseModel):
    accept: bool
    note: ShortText | None = None


# ---------------------------------------------------------------- the live capacity


class StatusIn(BaseModel):
    er_status: ErStatus
    beds_free: Beds = Field(default_factory=dict)
    note: Annotated[str, StringConstraints(strip_whitespace=True, max_length=280)] | None = None
    oxygen_stock_l: Annotated[int, Field(ge=0, le=10_000_000)] | None = None
    oxygen_daily_l: Annotated[int, Field(ge=0, le=1_000_000)] | None = None
    admissions: Annotated[int, Field(ge=0, le=10_000)] | None = None
    discharges: Annotated[int, Field(ge=0, le=10_000)] | None = None
    transfers: Annotated[int, Field(ge=0, le=10_000)] | None = None
    staff_absent: Annotated[int, Field(ge=0, le=10_000)] | None = None


class IncomingCasualty(BaseModel):
    """Report 16 (ز2): a casualty a crew recorded as taken to this hospital, without a name."""

    triage: str
    age_band: str
    sex: str
    at: datetime


class CapacityOut(BaseModel):
    hospital: HospitalOut
    open: bool
    health: bool
    axis_id: uuid.UUID | None
    axis_number: str | None
    axis_name: str | None
    history: list[LiveOut]
    next_entry_at: datetime | None
    #: Report 16 (ز2): the casualties on their way or brought here in the last hours, from the crews' records.
    incoming: list[IncomingCasualty] = Field(default_factory=list)


class TransportIn(BaseModel):
    kind: TransportKind
    to_hospital_id: uuid.UUID | None = None
    patients: Annotated[int, Field(ge=0, le=200)] | None = None
    detail: ShortText | None = None


class TransportOut(BaseModel):
    id: uuid.UUID
    kind: str
    hospital_id: uuid.UUID
    hospital_name: str
    to_hospital_name: str | None
    patients: int | None
    detail: str | None
    status: str
    created_by_name: str | None
    created_at: datetime
    decided_by_name: str | None


class TransportDecisionIn(BaseModel):
    status: Literal["accepted", "done", "refused"]


class AccountKindOut(BaseModel):
    """The account's institutions and grants in the hospital space (the app's «مؤسستي» and the portal)."""

    kinds: list[str]
    requests: list[AccountRequestOut]


# ---------------------------------------------------------------- the crisis axis


class ActivationIn(BaseModel):
    gouvernorats: Annotated[list[Annotated[int, Field(ge=1, le=99)]], Field(max_length=24)] = Field(
        default_factory=list
    )


class ActivationOut(BaseModel):
    id: uuid.UUID
    axis_id: uuid.UUID
    gouvernorats: list[int]
    health: bool
    activated_by_name: str | None
    activated_at: datetime
    stopped_at: datetime | None
    stopped_by_name: str | None


class GouvernoratLine(BaseModel):
    code: int
    name: str
    hospitals: int
    reported: int
    stale: int
    saturated: int
    closed: int
    beds_free: dict[str, int]
    beds_total: dict[str, int]
    occupancy: float | None
    level: str
    oxygen_low: int


class TransferSuggestion(BaseModel):
    source: int
    source_name: str
    target: int
    target_name: str
    source_occupancy: float
    target_occupancy: float


class DayPoint(BaseModel):
    day: date
    occupancy: float | None
    admissions: int
    discharges: int


class CasualtyLine(BaseModel):
    """Casualties taken to each hospital from the axis' interventions: those the crews recorded as transported, and a
    hospital a crew chose without recording the transport yet (report 16, ز2)."""

    hospital: str
    feature_id: uuid.UUID
    count: int
    #: Recorded as transported (the crews' transport records), by triage colour.
    transported: int = 0
    by_triage: dict[str, int] = Field(default_factory=dict)


class ShelterLine(BaseModel):
    id: uuid.UUID
    kind: str
    name: str
    capacity: int
    occupants: int
    lat: float | None
    lon: float | None
    updated_at: datetime


class AlertLine(BaseModel):
    hospital_id: uuid.UUID
    hospital: str
    gouvernorat_code: int | None
    kind: Literal["closed", "saturated", "stale", "oxygen", "occupancy"]
    at: datetime | None


class AxisCapacityOut(BaseModel):
    axis_id: uuid.UUID
    axis_kind: str
    health: bool
    can_manage: bool
    activation: ActivationOut | None
    gouvernorats: list[GouvernoratLine]
    hospitals: list[HospitalOut]
    alerts: list[AlertLine]
    suggestions: list[TransferSuggestion]
    oxygen_priority: list[HospitalOut]
    days: list[DayPoint]
    casualties: list[CasualtyLine]
    shelters: list[ShelterLine]
    transports: list[TransportOut]


class MapHospital(BaseModel):
    """A point of the layer «طاقة المستشفيات» (dashboard and portal maps)."""

    id: uuid.UUID
    feature_id: uuid.UUID
    name: str
    lat: float
    lon: float
    gouvernorat_code: int | None
    category: str
    er_phone: str | None
    beds_total: dict[str, int]
    complete: int
    er_status: str | None
    beds_free: dict[str, int]
    stale: bool
    at: datetime | None
    in_axis: bool
    simulated: bool


# ---------------------------------------------------------------- the crews


class CrewHospital(BaseModel):
    id: uuid.UUID
    name: str
    phone: str | None
    distance_m: int
    simulated: bool
    er_phone: str | None = None
    beds_total: dict[str, int] = Field(default_factory=dict)
    specialties: list[str] = Field(default_factory=list)
    in_axis: bool = False
    er_status: str | None = None
    beds_free: dict[str, int] = Field(default_factory=dict)
    stale: bool = False
    rank: int | None = None
    has_bed: bool | None = None


class ChoiceIn(BaseModel):
    feature_id: uuid.UUID
    bed: BedKey | None = None
    ranking: Annotated[list[uuid.UUID], Field(min_length=1, max_length=12)]


class ChoiceOut(BaseModel):
    feature_id: uuid.UUID
    rank: int
    in_axis: bool
    chosen_at: datetime
