"""Field survey payloads (FS1)."""

import uuid
from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.layers import domain as layers_domain

Audience = Literal["citizen", "room", "field", "command", "support"]
FieldType = Literal["text", "number", "list", "stars", "yesno", "photo", "phone"]


class FieldDef(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]{0,39}$")
    label: str = Field(min_length=1, max_length=80)
    type: FieldType = "text"
    options: list[str] = Field(default_factory=list, max_length=30)
    min: float | None = None
    max: float | None = None
    required: bool = False
    agent: bool = True  # filled in by the agent in the field
    card: bool = True  # shown on the card of the interactive map


def _look(icon: str | None, colour: str | None) -> None:
    """The icons and the palette of the map layers: a survey layer is registered as one."""
    if icon is not None and icon not in layers_domain.ICONS:
        raise ValueError("unknown_icon")
    if colour is not None and colour.upper() not in layers_domain.PALETTE:
        raise ValueError("colour_outside_the_palette")


def _unique(fields: list[FieldDef] | None) -> list[FieldDef] | None:
    if fields is not None and len({f.key for f in fields}) != len(fields):
        raise ValueError("duplicate_field_key")
    return fields


class LayerIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    name: str = Field(min_length=1, max_length=120)
    one: str = Field(min_length=1, max_length=60)
    colour: str = Field(default="#1565C0", pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str = Field(default="pin", max_length=40)

    @field_validator("icon", "colour")
    @classmethod
    def _palette(cls, v: str) -> str:
        _look(v if not v.startswith("#") else None, v if v.startswith("#") else None)
        return v.upper() if v.startswith("#") else v

    template: str | None = None
    radius_m: int | None = Field(default=None, ge=5, le=500)
    accuracy_m: int = Field(default=30, ge=5, le=200)
    area: list[int] = Field(default_factory=list, max_length=24)
    campaign: str = Field(default="", max_length=120)
    fields: list[FieldDef] | None = Field(default=None, max_length=40)

    _f = field_validator("fields")(classmethod(lambda cls, v: _unique(v)))


class LayerPatch(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str | None = Field(default=None, min_length=1, max_length=120)
    one: str | None = Field(default=None, min_length=1, max_length=60)
    colour: str | None = Field(default=None, pattern=r"^#[0-9A-Fa-f]{6}$")
    icon: str | None = Field(default=None, max_length=40)

    @field_validator("icon", "colour")
    @classmethod
    def _palette(cls, v: str | None) -> str | None:
        if v is None:
            return v
        _look(v if not v.startswith("#") else None, v if v.startswith("#") else None)
        return v.upper() if v.startswith("#") else v

    radius_m: int | None = Field(default=None, ge=5, le=500)
    accuracy_m: int | None = Field(default=None, ge=5, le=200)
    area: list[int] | None = Field(default=None, max_length=24)
    campaign: str | None = Field(default=None, max_length=120)
    status: Literal["open", "closed"] | None = None
    fields: list[FieldDef] | None = Field(default=None, max_length=40)

    _f = field_validator("fields")(classmethod(lambda cls, v: _unique(v)))


class PresetIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    radius_m: int = Field(ge=5, le=500)
    fields: list[FieldDef] | None = Field(default=None, max_length=40)

    _f = field_validator("fields")(classmethod(lambda cls, v: _unique(v)))


class PresetOut(BaseModel):
    key: str
    name: str
    radius_m: int
    fields: list[dict[str, Any]]
    builtin: bool
    updated_by_name: str | None = None


class TeamMemberIn(BaseModel):
    subject: str = Field(min_length=1, max_length=200)
    name: str = Field(default="", max_length=200)


class TeamIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    members: list[TeamMemberIn] = Field(default_factory=list, max_length=50)
    can_delete: bool = False


class CallUpIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    layer_key: str = Field(min_length=1, max_length=60)
    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    one: str = Field(min_length=1, max_length=60)
    radius_m: int = Field(default=50, ge=5, le=500)
    accuracy_m: int = Field(default=30, ge=5, le=200)
    campaign: str = Field(default="", max_length=120)


class AssigneeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    kind: Literal["agent", "unit", "gouvernorat", "group"]
    agent_id: uuid.UUID | None = None
    unit_id: uuid.UUID | None = None
    gouvernorat_code: int | None = Field(default=None, ge=11, le=83)
    group_id: uuid.UUID | None = None


class AssigneesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    assignees: list[AssigneeIn] = Field(max_length=500)


class AssigneeOut(AssigneeIn):
    id: uuid.UUID
    label: str


class GroupIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    name: str = Field(min_length=1, max_length=120)
    agent_ids: list[uuid.UUID] = Field(default_factory=list, max_length=500)


class GroupOut(BaseModel):
    id: uuid.UUID
    name: str
    agent_ids: list[uuid.UUID]


class LayerOut(BaseModel):
    id: uuid.UUID
    key: str
    name: str
    one: str
    colour: str
    icon: str
    radius_m: int
    accuracy_m: int
    area: list[int]
    campaign: str
    fields: list[dict[str, Any]]
    source_layer_key: str | None
    target_layer_key: str | None
    map_status: str | None  # the layer of the interactive map: published (shown), paused (hidden), or none yet
    team: list[TeamMemberIn]
    team_can_delete: bool
    can_delete: bool  # the caller may delete this survey layer
    status: str
    published_version: int
    published_at: datetime | None
    published_by_name: str | None
    counts: dict[str, int]
    can_manage: bool


class Overview(BaseModel):
    layers: list[LayerOut]
    groups: list[GroupOut]
    presets: list[PresetOut]
    can_manage: bool


class CaptureOut(BaseModel):
    id: uuid.UUID
    client_id: uuid.UUID
    layer_id: uuid.UUID
    agent_name: str | None
    lat: float
    lon: float
    accuracy_m: float
    captured_at: datetime
    received_at: datetime
    values: dict[str, Any]
    status: str
    weak_decision: str | None
    point_id: uuid.UUID | None
    point_number: int | None = None


class PointOut(BaseModel):
    id: uuid.UUID
    layer_id: uuid.UUID
    number: int
    code: str
    lat: float
    lon: float
    accuracy_m: float | None
    gouvernorat_code: int | None
    delegation_id: int | None
    values: dict[str, Any]
    origin: str
    feature_ref: str | None
    state: str
    locked: bool
    moved_from: str | None
    agents: int
    captures: int
    proposal: str
    decided_by_name: str | None
    decided_at: datetime | None


class ConflictOut(BaseModel):
    id: uuid.UUID
    key: str
    kind: str
    layer_id: uuid.UUID
    point: PointOut | None
    other: PointOut | None
    capture: CaptureOut | None
    distance_m: float | None
    detail: dict[str, Any]
    status: str
    resolution: str | None
    resolved_by_name: str | None
    resolved_at: datetime | None


class MapOut(BaseModel):
    layer: LayerOut
    points: list[PointOut]
    captures: list[CaptureOut]
    others: list[PointOut]  # points of the other survey layers in the same area (for the cross-layer view)


class ConflictsOut(BaseModel):
    conflicts: list[ConflictOut]
    duplicates: list[PointOut]
    counts: dict[str, int]


class ResolveIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    action: Literal["adjacent", "move", "drop", "separate", "merge", "accept", "reject", "keep", "remove", "update"]
    to_layer_id: uuid.UUID | None = None


class SplitIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    groups: list[list[uuid.UUID]] = Field(min_length=2, max_length=20)


class MergeIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    point_ids: list[uuid.UUID] = Field(min_length=2, max_length=50)
    at: uuid.UUID | None = None  # the place of this point; none: the weighted mean of the captures


class DecideIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    point_ids: list[uuid.UUID] = Field(min_length=1, max_length=2000)
    state: Literal["approved", "rejected", "proposed"]


class PointIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    lat: float = Field(ge=30.0, le=38.0)
    lon: float = Field(ge=7.0, le=12.0)
    values: dict[str, Any] = Field(default_factory=dict)
    accuracy_m: float = Field(default=5, ge=0, le=1000)


class BulkIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    source: str = Field(default="", max_length=120)  # the file name, shown as who recorded
    points: list[PointIn] = Field(min_length=1, max_length=5000)


class BulkOut(BaseModel):
    """The file read against the map: rows matching a point (with or without a change of its card), new, outside the
    campaign area, and the open conflicts of the layer after reading it."""

    added: int
    merged_into_existing: int
    changes: int
    unchanged: int
    new_points: int
    outside_area: int
    conflicts: int


class ValuesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    values: dict[str, Any]
    lat: float | None = Field(default=None, ge=30.0, le=38.0)
    lon: float | None = Field(default=None, ge=7.0, le=12.0)


class CheckOut(BaseModel):
    key: str
    ok: bool
    blocking: bool
    detail: dict[str, Any]


class IntegrityOut(BaseModel):
    ready: bool
    checks: list[CheckOut]


class PublishIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    show: bool = True  # «register and show» or «register and keep hidden»
    audiences: list[Audience] = Field(default_factory=lambda: list[Audience](["room", "command"]))
    reason: str = Field(default="", max_length=500)


class PublishOut(BaseModel):
    layer: LayerOut
    map_layer_key: str
    version: int
    features: int
    hidden_features: int


class ExistingLayer(BaseModel):
    key: str
    name: dict[str, str]
    colour: str
    status: str
    features: int
    points: bool  # a layer of places (a layer of shapes, the administrative division, cannot be surveyed)
    surveyed_by: str | None


# ---------------------------------------------------------------- the staff app


class AppLayer(BaseModel):
    id: uuid.UUID
    name: str
    one: str
    colour: str
    icon: str
    accuracy_m: int
    campaign: str
    fields: list[dict[str, Any]]
    via: list[str]
    # Data sync (Yamen 2026-11-17): the points already approved or updated within the administrator's days, with
    # their card, so the agent sees «approved» at the place instead of capturing it again.
    radius_m: int = 50
    approved: list["AppPoint"] = Field(default_factory=list)


class AppPoint(BaseModel):
    id: uuid.UUID
    number: int
    lat: float
    lon: float
    values: dict[str, Any]
    decided_at: datetime | None
    decided_by_name: str | None
    source_synced_at: datetime | None
    source_synced_by: str | None


class AppOut(BaseModel):
    layers: list[AppLayer]
    mine: list[CaptureOut]


class CaptureIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    client_id: uuid.UUID
    layer_id: uuid.UUID
    lat: float = Field(ge=-90, le=90)
    lon: float = Field(ge=-180, le=180)
    accuracy_m: float = Field(ge=0, le=10000)
    captured_at: datetime
    values: dict[str, Any] = Field(default_factory=dict)

    @field_validator("values")
    @classmethod
    def _small(cls, v: dict[str, Any]) -> dict[str, Any]:
        if len(v) > 40 or any(len(str(x)) > 2000 for x in v.values()):
            raise ValueError("values_too_large")
        return v


class CapturesIn(BaseModel):
    model_config = ConfigDict(extra="forbid")

    captures: list[CaptureIn] = Field(min_length=1, max_length=200)


class CaptureResult(BaseModel):
    client_id: uuid.UUID
    result: Literal["received", "weak", "duplicate", "refused", "closed"]
    lat: float
    lon: float


class CapturesOut(BaseModel):
    results: list[CaptureResult]
