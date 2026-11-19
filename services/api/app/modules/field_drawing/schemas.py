"""The shared intervention field map, OS26 (additions/41-field-map/plan.md)."""

import uuid
from datetime import datetime
from typing import Annotated, Any, Literal

from pydantic import BaseModel, Field, field_validator, model_validator

from app.modules.ops.field_map import ParTeamOut, Point, VehicleOut

Shape = Literal["point", "line", "area"]
Lat = Annotated[float, Field(ge=-90, le=90)]
Lon = Annotated[float, Field(ge=-180, le=180)]
Text = Annotated[str, Field(max_length=300)]
Name = Annotated[str, Field(min_length=2, max_length=60)]


class SymbolOut(BaseModel):
    key: str
    name_ar: str
    name_fr: str
    name_en: str
    colour: str
    shape: Shape
    counted: bool
    hot: bool
    position: int
    active: bool


class SymbolIn(BaseModel):
    """A symbol of the list (the system administrator): its names, colour and shape. A symbol in use keeps its shape."""

    name_ar: Name
    name_fr: Name
    name_en: Name
    colour: Annotated[str, Field(pattern=r"^#[0-9a-fA-F]{6}$")]
    shape: Shape
    counted: bool = False
    hot: bool = False
    position: Annotated[int, Field(ge=0, le=999)] = 100
    active: bool = True

    @model_validator(mode="after")
    def _hot_is_an_area(self) -> "SymbolIn":
        if self.hot and self.shape != "area":
            raise ValueError("a hot zone is an area")
        return self


class SymbolNew(SymbolIn):
    key: Annotated[str, Field(pattern=r"^[a-z][a-z0-9_]{1,30}$")]


class FieldGeometry(BaseModel):
    """GeoJSON: a point, a line (2 to 200 positions) or an area (one ring of 3 to 200 positions, closed or not)."""

    type: Literal["Point", "LineString", "Polygon"]
    coordinates: Any

    @field_validator("coordinates")
    @classmethod
    def _numbers(cls, value: Any) -> Any:
        def position(p: Any) -> list[float]:
            if not isinstance(p, list | tuple) or len(p) != 2:
                raise ValueError("a position is [lon, lat]")
            lon, lat = float(p[0]), float(p[1])
            if not (-180 <= lon <= 180 and -90 <= lat <= 90):
                raise ValueError("position out of range")
            return [lon, lat]

        if isinstance(value, list | tuple) and value and isinstance(value[0], int | float):
            return position(value)
        if isinstance(value, list | tuple) and value and isinstance(value[0], list | tuple):
            if value[0] and isinstance(value[0][0], list | tuple):
                return [[position(p) for p in ring] for ring in value]
            return [position(p) for p in value]
        raise ValueError("coordinates")

    @model_validator(mode="after")
    def _counts(self) -> "FieldGeometry":
        c = self.coordinates
        if self.type == "Point":
            if not (isinstance(c, list) and len(c) == 2 and not isinstance(c[0], list)):
                raise ValueError("a point is [lon, lat]")
        elif self.type == "LineString":
            if not (isinstance(c, list) and 2 <= len(c) <= 200 and isinstance(c[0], list)):
                raise ValueError("a line has 2 to 200 positions")
        else:
            if not (isinstance(c, list) and len(c) == 1 and isinstance(c[0], list) and isinstance(c[0][0], list)):
                raise ValueError("an area is one ring")
            ring = c[0]
            if ring[0] != ring[-1]:
                ring = [*ring, ring[0]]
            if not 4 <= len(ring) <= 201:
                raise ValueError("an area has 3 to 200 positions")
            self.coordinates = [ring]
        return self

    @property
    def shape(self) -> Shape:
        return {"Point": "point", "LineString": "line", "Polygon": "area"}[self.type]  # type: ignore[return-value]


class DrawingIn(BaseModel):
    """A symbol drawn: ``client_uid`` is made by the surface, so a drawing sent twice (the phone's offline queue) is
    stored once; ``drawn_at`` is the device's time."""

    client_uid: uuid.UUID
    symbol: Annotated[str, Field(max_length=31)]
    geometry: FieldGeometry
    text: Text | None = None
    count: Annotated[int, Field(ge=1, le=999)] | None = None
    drawn_at: datetime | None = None


class DrawingPatch(BaseModel):
    geometry: FieldGeometry | None = None
    text: Text | None = None
    count: Annotated[int, Field(ge=1, le=999)] | None = None
    # The version the surface edited: a newer one on the server answers 409 ``stale``.
    version: int


class DrawingOut(BaseModel):
    id: uuid.UUID
    client_uid: uuid.UUID
    incident_id: uuid.UUID
    symbol: str
    geometry: dict[str, Any]
    text: str | None
    count: int | None
    by_kind: Literal["room", "crew"]
    by_name: str | None
    drawn_at: datetime
    created_at: datetime
    updated_at: datetime
    # Drawn before the closing and received after it (the phone's offline queue).
    late: bool
    aw_marker_id: uuid.UUID | None
    version: int
    mine: bool = False
    # The measures of the shape: the length of a line; the area and the perimeter of an area.
    length_m: float | None = None
    area_m2: float | None = None
    perimeter_m: float | None = None


class FieldAlertOut(BaseModel):
    """A team inside a hot zone drawn on the map whose team is not in the roll call («نداء الحضور», OS7)."""

    assignment_id: uuid.UUID
    resource_id: uuid.UUID | None
    label: str
    zone_id: uuid.UUID
    zone_text: str | None
    at: datetime
    location: Point
    mine: bool = False


class FieldWarningOut(BaseModel):
    """A mark of the dangerous addresses (OS8) near the intervention, and the drawn area it is inside, if any."""

    marker_id: uuid.UUID
    category: str
    category_name: str
    address: str
    description: str
    location: Point
    distance_m: int
    critical: bool
    personal: bool
    inside: uuid.UUID | None = None


class FieldIncidentOut(BaseModel):
    id: uuid.UUID
    title: str | None
    category: str
    status: str
    gouvernorat_code: int | None
    centroid: Point | None
    closed_at: datetime | None
    frozen: bool


class FieldMapOut(BaseModel):
    incident: FieldIncidentOut
    symbols: list[SymbolOut]
    drawings: list[DrawingOut]
    alerts: list[FieldAlertOut]
    warnings: list[FieldWarningOut]
    # The layers «آخر موقع للآليات» and «فرق نداء الحضور» of this intervention, for whoever sees them (same source,
    # same permissions as the interactive map).
    vehicles: list[VehicleOut] | None = None
    teams: list[ParTeamOut] | None = None
    can_draw: bool
    can_propose: bool
    at: datetime


class FieldEventOut(BaseModel):
    id: int
    drawing_id: uuid.UUID
    at: datetime
    kind: Literal["add", "edit", "delete"]
    symbol: str
    geometry: dict[str, Any] | None
    text: str | None
    count: int | None
    by_name: str | None


class ProposeIn(BaseModel):
    """A drawn danger zone proposed as a dangerous address (OS8): pending until the room reviews it."""

    category: Annotated[str, Field(max_length=20)]
    description: Annotated[str, Field(min_length=3, max_length=500)]
    address: Annotated[str, Field(max_length=200)] | None = None


class LayerItem(BaseModel):
    incident_id: uuid.UUID
    incident_title: str | None
    gouvernorat_code: int | None
    drawing: DrawingOut


class FieldLayerOut(BaseModel):
    items: list[LayerItem]
    symbols: list[SymbolOut]
