"""Bodies of the building damage cards (OS15): the team leader's phone and the axis."""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from pydantic import BaseModel, Field, StringConstraints

Colour = Literal["green", "yellow", "red"]
Use = Literal["home", "school", "health", "public", "shop", "worship", "industry", "farm", "other"]
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
Text300 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)]
Text1000 = Annotated[str, StringConstraints(strip_whitespace=True, max_length=1000)]
Sector = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=80)]
Key = Annotated[str, StringConstraints(pattern=r"^[a-z_]{2,20}$")]


class CriterionOut(BaseModel):
    key: str
    ar: str
    fr: str
    en: str
    tone: Literal["red", "yellow", "info"]


class GridOut(BaseModel):
    kind: str
    criteria: list[CriterionOut]
    gps_max_accuracy_m: float
    same_building_m: float
    people_per_dwelling: float
    max_photos: int
    sim: bool = True


# ---------------------------------------------------------------- the phone


class CardIn(BaseModel):
    """A card as the leader saves it; ``client_id`` and ``device_at`` are fixed when the leader presses save."""

    client_id: uuid.UUID
    device_at: datetime
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float | None = Field(default=None, ge=0, le=100_000)
    # The leader put the building on the map by hand (a poor position fix).
    pinned: bool = False
    address: Text200
    sector: Sector | None = None
    use: Use
    storeys: int = Field(default=1, ge=0, le=60)
    dwellings: int = Field(default=0, ge=0, le=500)
    seen: list[Key] = Field(default_factory=list, max_length=30)
    colour: Colour
    reason: Text300 | None = None
    habitable: bool = True
    restriction: Text300 | None = None
    note: Text1000 | None = None
    # The ids of the photos the phone sent as attachments of the mission (``kind=photo``).
    photos: list[uuid.UUID] = Field(default_factory=list, max_length=4)
    trapped: bool = False
    # The note was read into criteria (AI 1).
    spoken: bool = False
    # A re-assessment of a building of the axis (its number), chosen from the nearby list.
    building: int | None = Field(default=None, ge=1)


class MyCard(BaseModel):
    client_id: uuid.UUID
    building: int
    address: str
    use: str
    colour: Colour
    suggested: Colour
    device_at: datetime
    lat: float
    lon: float


class Nearby(BaseModel):
    building: int
    address: str
    use: str
    colour: Colour
    distance_m: int
    last_at: datetime


class AxisBrief(BaseModel):
    id: uuid.UUID
    number: str
    name: str
    kind: str


class CrewBuildings(BaseModel):
    """What the phone needs for the cards of a mission; ``axis`` is null when the intervention is not part of an open
    disaster or crisis axis (then the phone shows nothing: the cards are not daily work)."""

    axis: AxisBrief | None
    grid: GridOut | None = None
    mine: list[MyCard] = []
    nearby: list[Nearby] = []
    sectors: list[str] = []


class CardOut(BaseModel):
    client_id: uuid.UUID
    building: int
    suggested: Colour
    because: list[str]
    colour: Colour
    reassessed: bool


class ReadIn(BaseModel):
    text: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=1000)]


class ReadOut(BaseModel):
    seen: list[str]
    reader: Literal["rules", "model", "combined"]
    suggested: Colour


# ---------------------------------------------------------------- the axis


class BuildingRow(BaseModel):
    id: uuid.UUID
    number: int
    address: str
    use: str
    sector: str | None
    colour: Colour
    habitable: bool
    dwellings: int
    cards: int
    lat: float
    lon: float
    last_at: datetime
    warning_id: uuid.UUID | None


class SectorRow(BaseModel):
    name: str
    estimated: int | None
    done: int
    red: int
    yellow: int
    green: int


class RangeOut(BaseModel):
    low: int
    high: int


class EstimateOut(BaseModel):
    covered: bool
    expected_buildings: int
    seen_buildings: int
    red: RangeOut
    yellow: RangeOut
    people_out: RangeOut
    sectors_without_estimate: list[str]


class PriorityOut(BaseModel):
    sector: str
    rank: int
    left: int
    damage_rate: float
    expected_red: float
    sensitive: int
    reason: str


class FlagOut(BaseModel):
    kind: Literal["near_other", "lighter_often", "sensitive_open", "pinned"]
    buildings: list[int]
    detail: str


class SensitiveOut(BaseModel):
    number: int
    use: str
    address: str
    colour: Colour


class Counts(BaseModel):
    green: int = 0
    yellow: int = 0
    red: int = 0


class BuildingsState(BaseModel):
    axis: AxisBrief
    opens: bool
    counts: Counts
    cards: int
    out_dwellings: int
    people_out: int
    shelter_free: int | None
    shelter_gap: int
    buildings: list[BuildingRow]
    sectors: list[SectorRow]
    sensitive: list[SensitiveOut]
    # The room's helpers (AI 3 to 6, advisory).
    estimate: EstimateOut | None
    priorities: list[PriorityOut]
    flags: list[FlagOut]
    brief: str
    can_manage: bool


class PhotoOut(BaseModel):
    id: uuid.UUID
    url: str | None


class CardRow(BaseModel):
    client_id: uuid.UUID
    team: str | None
    leader_name: str | None
    device_at: datetime
    received_at: datetime
    colour: Colour
    suggested: Colour
    because: list[str]
    seen: list[str]
    reason: str | None
    habitable: bool
    restriction: str | None
    note: str | None
    storeys: int
    dwellings: int
    accuracy_m: float | None
    pinned: bool
    trapped: bool
    spoken: bool
    photos: list[PhotoOut]


class BuildingFile(BaseModel):
    building: BuildingRow
    axis: AxisBrief
    people: int
    history: list[CardRow]
    can_manage: bool


class SectorIn(BaseModel):
    name: Sector
    estimated: int = Field(ge=1, le=100_000)


class SectorsIn(BaseModel):
    sectors: list[SectorIn] = Field(max_length=60)


class WarningOut(BaseModel):
    building: int
    warning_id: uuid.UUID


class MapPoint(BaseModel):
    id: uuid.UUID
    number: int
    lat: float
    lon: float
    colour: Colour
    use: str
    address: str


class MapAxis(BaseModel):
    axis: AxisBrief
    counts: Counts
    people_out: int
    shelter_gap: int
    points: list[MapPoint]


class BuildingsMap(BaseModel):
    items: list[MapAxis]
