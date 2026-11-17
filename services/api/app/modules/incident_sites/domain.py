"""Actual incident locations, IL1 (Yamen 2026-11-17; additions/33-incident-locations, docs/phase-il/design-il.md).

The rules, without the database:

1. «وصلت لمكان الحادث» in the staff app: the phone's fix of the FIRST vehicle that arrives is where the intervention
   really happened. A fix weaker than ``accuracy_max_m`` keeps the report position, marked approximate.
2. The administrator's kinds (``SiteKind``) give each intervention its kind from its category and classification
   (an exact classification first, then the kind of the whole category, then the catch-all ``*``).
3. Interventions of the same kind inside the merge radius (50 m by default, a radius per kind if the administrator
   sets one) are one place with a repeat counter; the place stands at the accuracy-weighted mean of its exact points
   (the field survey's rule), an approximate point joins a place but never moves it.
4. A place with ``repeat`` interventions or more in the period read is a recurring place. One of a kind the
   administrator marked ``suggest_aw`` with ``repeat`` or more in the last ``repeat_months`` may be proposed to the
   dangerous addresses (OS8).
"""

import math
import uuid
from dataclasses import dataclass, field
from datetime import datetime
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, model_validator

from app.modules.ops.domain import CLASSIFICATIONS
from app.modules.reports.domain import Category

AXIS = "idea.incident_sites"
SETTING = "incident.sites"
ANY = "*"


class KindNames(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: str = Field(min_length=2, max_length=60)
    fr: str = Field(min_length=2, max_length=60)
    en: str = Field(min_length=2, max_length=60)


class SiteKind(BaseModel):
    """A kind of incident of the board: its colour on the map, the interventions it gathers, its own radius."""

    model_config = ConfigDict(extra="forbid")

    key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,23}$")
    names: KindNames
    colour: str = Field(pattern=r"^#[0-9A-Fa-f]{6}$")
    # A category of the report vocabulary, or «*» for every intervention no other kind takes.
    category: str
    # A classification of that category, or none for the whole category.
    classification: str | None = None
    radius_m: int | None = Field(default=None, ge=10, le=2000)
    # Recurring places of this kind are proposed to the dangerous addresses (OS8).
    suggest_aw: bool = False
    shown: bool = True

    @model_validator(mode="after")
    def _known(self) -> "SiteKind":
        if self.category == ANY:
            if self.classification is not None:
                raise ValueError("the catch-all kind takes no classification")
            return self
        try:
            category = Category(self.category)
        except ValueError as exc:
            raise ValueError(f"unknown category {self.category}") from exc
        if self.classification is not None and self.classification not in CLASSIFICATIONS[category]:
            raise ValueError(f"unknown classification {self.classification} of {self.category}")
        return self


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    radius_m: int = Field(default=50, ge=10, le=1000)
    accuracy_max_m: int = Field(default=30, ge=5, le=500)
    repeat: int = Field(default=3, ge=2, le=50)
    repeat_months: int = Field(default=12, ge=1, le=60)
    kinds: list[SiteKind] = Field(min_length=1, max_length=40)

    @model_validator(mode="after")
    def _unique(self) -> "Settings":
        keys = [k.key for k in self.kinds]
        if len(set(keys)) != len(keys):
            raise ValueError("two kinds share a key")
        rules = [(k.category, k.classification) for k in self.kinds]
        if len(set(rules)) != len(rules):
            raise ValueError("two kinds gather the same interventions")
        return self


def _k(
    key: str,
    ar: str,
    fr: str,
    en: str,
    colour: str,
    category: str,
    classification: str | None = None,
    radius_m: int | None = None,
    suggest_aw: bool = False,
) -> dict[str, object]:
    return {
        "key": key,
        "names": {"ar": ar, "fr": fr, "en": en},
        "colour": colour,
        "category": category,
        "classification": classification,
        "radius_m": radius_m,
        "suggest_aw": suggest_aw,
        "shown": True,
    }


# The kinds of the approved prototype (2026-11-17); a forest fire is an area, hence its wider circle.
DEFAULT_KINDS: list[dict[str, object]] = [
    _k("forest_fire", "حريق غابات", "Feu de forêt", "Forest fire", "#C25E00", "fire", "forest_fire", 200),
    _k("crop_fire", "حريق محاصيل", "Feu de récoltes", "Crop fire", "#A0522D", "fire", "crop_fire", 100),
    _k(
        "home_fire",
        "حريق مسكن أو مبنى",
        "Feu d'habitation",
        "Home or building fire",
        "#D7141A",
        "fire",
        "residential_fire",
        suggest_aw=True,
    ),
    _k("fire", "حرائق أخرى", "Autres feux", "Other fires", "#F08C00", "fire"),
    _k("road", "حادث مرور", "Accident de la route", "Road accident", "#7838A0", "traffic_accident", suggest_aw=True),
    _k("beach_rescue", "إنقاذ بالشواطئ", "Sauvetage en plage", "Beach rescue", "#1976D2", "drowning", "beach"),
    # Yamen 2026-11-17: rescue at sea, its own sub-type of the drowning reports (IL1).
    _k("sea_rescue", "إنقاذ في البحر", "Sauvetage en mer", "Sea rescue", "#0D47A1", "drowning", "open_sea", 300),
    _k("drowning", "غرق", "Noyade", "Drowning", "#00806A", "drowning"),
    _k("flood", "فيضان", "Inondation", "Flood", "#1F3FA0", "flood"),
    _k("landslide", "انزلاق تربة", "Glissement de terrain", "Landslide", "#5B6478", "landslide"),
    _k("gas", "تسرب غاز", "Fuite de gaz", "Gas leak", "#F5B400", "chemical_leak", "gas_leak", suggest_aw=True),
    _k("chemical", "تسرب مواد خطرة", "Fuite de matières dangereuses", "Hazardous leak", "#C2185B", "chemical_leak"),
    _k("medical", "حالة صحية", "Urgence médicale", "Medical emergency", "#188038", "medical"),
    _k("other", "تدخلات أخرى", "Autres interventions", "Other interventions", "#3E4657", ANY),
]
DEFAULTS: dict[str, object] = {"radius_m": 50, "accuracy_max_m": 30, "repeat": 3, "repeat_months": 12}
DEFAULT_SETTINGS: dict[str, object] = {**DEFAULTS, "kinds": DEFAULT_KINDS}


def validate_settings(value: object) -> dict[str, object]:
    return Settings.model_validate(value).model_dump(mode="json")


def kind_of(kinds: list[SiteKind], category: str, classification: str | None) -> SiteKind | None:
    """The kind that gathers an intervention: its exact classification, then its whole category, then «*»."""
    exact = whole = rest = None
    for k in kinds:
        if k.category == category and k.classification is not None and k.classification == classification:
            exact = exact or k
        elif k.category == category and k.classification is None:
            whole = whole or k
        elif k.category == ANY:
            rest = rest or k
    return exact or whole or rest


def located(
    lat: float | None,
    lon: float | None,
    accuracy_m: float | None,
    report: tuple[float, float] | None,
    accuracy_max_m: int,
) -> tuple[float, float, Literal["gps", "report"]] | None:
    """Rule 1: the phone's fix, or the report position (approximate) when the fix is missing or too weak. A fix of
    unknown accuracy (an older app) is kept. Without both, nothing is recorded."""
    if lat is not None and lon is not None and (accuracy_m is None or accuracy_m <= accuracy_max_m):
        return lat, lon, "gps"
    if report is not None:
        return report[0], report[1], "report"
    if lat is not None and lon is not None:
        return lat, lon, "report"
    return None


def distance_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * math.cos(math.radians((a[0] + b[0]) / 2))
    return math.hypot(dx, dy)


@dataclass
class Point:
    incident_id: uuid.UUID
    at: datetime
    lat: float
    lon: float
    accuracy_m: float | None
    approximate: bool
    category: str
    classification: str | None
    gouvernorat_code: int | None
    unit_id: uuid.UUID | None
    unit: str | None
    vehicle: str | None
    title: str | None


@dataclass
class Place:
    kind: SiteKind
    lat: float
    lon: float
    points: list[Point] = field(default_factory=list)

    @property
    def count(self) -> int:
        return len(self.points)

    @property
    def approximate(self) -> bool:
        return all(p.approximate for p in self.points)

    @property
    def first(self) -> datetime:
        return min(p.at for p in self.points)

    @property
    def last(self) -> datetime:
        return max(p.at for p in self.points)

    @property
    def key(self) -> str:
        """Stable while the place keeps its first point: the kind and that point's intervention."""
        first = min(self.points, key=lambda p: (p.at, str(p.incident_id)))
        return f"{self.kind.key}:{first.incident_id}"


def _weight(p: Point) -> float:
    return 1.0 / max(p.accuracy_m or 10.0, 3.0) ** 2


def merge(points: list[Point], settings: Settings) -> list[Place]:
    """Rule 3, in the order the interventions happened."""
    places: list[Place] = []
    for p in sorted(points, key=lambda p: (p.at, str(p.incident_id))):
        kind = kind_of(settings.kinds, p.category, p.classification)
        if kind is None or not kind.shown:
            continue
        radius = kind.radius_m or settings.radius_m
        near = [q for q in places if q.kind.key == kind.key and distance_m((q.lat, q.lon), (p.lat, p.lon)) <= radius]
        if not near:
            places.append(Place(kind, p.lat, p.lon, [p]))
            continue
        q = min(near, key=lambda q: distance_m((q.lat, q.lon), (p.lat, p.lon)))
        q.points.append(p)
        exact = [x for x in q.points if not x.approximate]
        if exact:
            total = sum(_weight(x) for x in exact)
            q.lat = sum(x.lat * _weight(x) for x in exact) / total
            q.lon = sum(x.lon * _weight(x) for x in exact) / total
    return places
