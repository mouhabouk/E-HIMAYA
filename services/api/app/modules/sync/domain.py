"""Data sync across the platform (Yamen 2026-11-17; additions/37-data-sync/plan.md), without the database.

A point or a card updated anywhere reaches every map, layer, screen and app that shows it: at once over the live
channel (dashboard, centre screen), and on a timer set by the system administrator for the apps and the portal (20 s
by default). The source is the traceability the platform already keeps, never a second log:

* ``audit.change``, the change journal written by a database trigger on every table it follows (survey points,
  dangerous addresses, institutions and their parts, incident locations, layers, shelters, liaison bodies, programme
  points, hospitals and their capacity, beaches, settings, the administrator's grants, resource requests, shift
  exchanges, inspections, vehicle kits);
* ``audit.log``, the hash-chained action log, for the places of the map layers (``geo.layer_feature`` is left out of
  the journal: an import writes thousands of rows at once, and the action log names each correction).

Only the system administrator and the mapping team change a card; the field proposes (a survey capture), they decide.
"""

from datetime import datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

AXIS = "idea.data_sync"
SETTING = "sync.data"
EVENT = "data.changed"

Surface = Literal["dashboard", "centre_screen", "staff_app", "survey_app", "portal", "citizen_app"]
SURFACES: tuple[Surface, ...] = ("dashboard", "centre_screen", "staff_app", "survey_app", "portal", "citizen_app")
Mode = Literal["live", "poll"]

# The kinds of what changed, from the tables of the change journal: (schema, table) → kind. The audit (Yamen
# 2026-11-18, «one piece of information across the whole platform») added every card that more than one surface shows.
_ORG_PARTS = (
    "map_feature",
    "hazmat",
    "equipment",
    "team_member",
    "document",
    "prevention_visit",
    "maintenance",
    "prealert",
)
_SECURING_PARTS = (
    "securing_resource",
    "securing_document",
    "securing_case",
    "securing_log",
    "securing_report",
    "securing_lesson",
)
JOURNAL_KINDS: dict[tuple[str, str], str] = {
    ("geo", "layer"): "layer",
    ("survey", "point"): "survey_point",
    ("survey", "layer"): "survey_layer",
    ("aw", "marker"): "aw_marker",
    ("org", "organization"): "org",
    **{("org", t): "org" for t in _ORG_PARTS},
    ("ops", "incident_site"): "incident_site",
    ("crisis", "shelter"): "shelter",
    ("liaison", "body"): "liaison_body",
    ("liaison", "official"): "liaison_body",
    ("programme", "point"): "programme_point",
    ("cap", "hospital"): "hospital",
    ("cap", "status"): "hospital",
    ("coastal", "beach"): "beach",
    ("platform", "setting"): "setting",
    ("access", "feature_rule"): "features",
    ("access", "feature_profile"): "features",
    ("access", "audience"): "features",
    ("ops", "resource_request"): "resource_request",
    ("sched", "exchange"): "shift_exchange",
    ("insp", "inspection"): "inspection",
    ("insp", "recommendation"): "inspection",
    ("inv", "kit_lot"): "kit",
    # OS21 (Yamen 2026-11-18: a new idea joins the sync): a securing and what its room and commander add to it.
    ("programme", "securing_type"): "securing",
    ("programme", "securing"): "securing",
    **{("programme", t): "securing" for t in _SECURING_PARTS},
    # OS16 continuous training: the library (axes, lessons, questions, videos and PDFs), its revision, the campaigns and
    # their results. The «تكويني» tab and the training page reload through their own endpoints on these kinds.
    ("training", "setting"): "training_library",
    ("training", "topic"): "training_topic",
    ("training", "lesson"): "training_lesson",
    ("training", "question"): "training_question",
    ("training", "media"): "training_media",
    ("training", "campaign"): "training_campaign",
    ("training", "assignment"): "training_result",
    ("training", "slot"): "training_slot",
}
# A row that is a part of another card names that card: (schema, table) → the column that holds its id.
PARENT: dict[tuple[str, str], str] = {
    **{("org", t): "org_id" for t in _ORG_PARTS},
    ("liaison", "official"): "body_id",
    ("cap", "status"): "hospital_id",
    ("insp", "recommendation"): "inspection_id",
    ("inv", "kit_lot"): "vehicle_id",
    **{("programme", t): "securing_id" for t in _SECURING_PARTS},
    # A result belongs to the agent's file (the board and the results sheet reload the agent's row).
    ("training", "assignment"): "agent_id",
}
# What the public apps may follow (the citizen app, the portal): the public map and the cards of the institutions the
# reader belongs to. They get the kind, the row and the time, never who changed it or which fields.
PUBLIC_KINDS: frozenset[str] = frozenset({"layer", "layer_feature", "beach", "hospital"})
MEMBER_KINDS: frozenset[str] = frozenset({"org"})
# The actions of the action log on the places of a layer: action → (kind, op).
LOG_ACTIONS: dict[str, tuple[str, str]] = {
    "layer.feature_create": ("layer_feature", "I"),
    "layer.feature_update": ("layer_feature", "U"),
    "layer.feature_delete": ("layer_feature", "D"),
    "layer.feature_restore": ("layer_feature", "U"),
    "layer.import_apply": ("layer", "U"),
    "layer.import_undo": ("layer", "U"),
    "layer.revision_restore": ("layer", "U"),
    "layer.review": ("layer", "U"),
    "layer.update": ("layer", "U"),
}
KINDS: tuple[str, ...] = tuple(sorted({*JOURNAL_KINDS.values(), *(k for k, _ in LOG_ACTIONS.values())}))
# Rows still being committed get an identity number before rows committed earlier: a poll keeps its cursor this many
# seconds behind the newest row, so a late commit is read on the next pass (an item read twice changes nothing).
SETTLE_S = 10
MAX_ITEMS = 500


class SurfaceRule(BaseModel):
    model_config = ConfigDict(extra="forbid")

    mode: Mode = "poll"
    # Seconds between two polls; none: the default. A live surface polls only while its live channel is down.
    every_s: int | None = Field(default=None, ge=5, le=300)
    on: bool = True


def _rule(mode: Mode, every_s: int | None = None) -> SurfaceRule:
    return SurfaceRule(mode=mode, every_s=every_s)


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")

    default_s: int = Field(default=20, ge=5, le=300)
    surfaces: dict[Surface, SurfaceRule] = Field(
        default_factory=lambda: {  # type: ignore[arg-type,unused-ignore]
            "dashboard": _rule("live"),
            "centre_screen": _rule("live"),
            "staff_app": _rule("poll"),
            "survey_app": _rule("poll"),
            "portal": _rule("poll", 60),
            "citizen_app": _rule("poll", 120),
        }
    )
    # The updated point pulses on the map with the name of who updated it.
    pulse: bool = True
    # A point approved or updated within these days shows «approved» to the survey teams, who do not capture it again.
    resurvey_days: int = Field(default=30, ge=0, le=365)


DEFAULT_SETTINGS: dict[str, Any] = Settings().model_dump(mode="json")


def validate_settings(value: object) -> dict[str, Any]:
    settings = Settings.model_validate(value)
    # Every surface is always present, so a client never falls back to a rule of its own.
    full = Settings().surfaces | settings.surfaces
    return settings.model_copy(update={"surfaces": full}).model_dump(mode="json")


def settings_of(value: Any) -> Settings:
    try:
        return Settings.model_validate(value)
    except ValueError:
        return Settings()


def every_s(settings: Settings, surface: Surface) -> int:
    rule = settings.surfaces.get(surface) or SurfaceRule()
    return rule.every_s or settings.default_s


class Item(BaseModel):
    """One change: what, which row, in which layer, by whom, when, and the fields it touched."""

    source: Literal["journal", "log"]
    seq: int
    kind: str
    id: str
    op: Literal["I", "U", "D"]
    layer: str | None = None
    gouvernorat_code: int | None = None
    at: datetime
    by: str | None = None
    fields: list[str] = Field(default_factory=list)


def journal_item(
    seq: int,
    schema: str,
    table: str,
    op: str,
    row_key: dict[str, Any] | None,
    columns: list[str] | None,
    new_values: dict[str, Any] | None,
    old_values: dict[str, Any] | None,
    gouvernorat_code: int | None,
    at: datetime,
    actor_name: str | None,
) -> Item | None:
    kind = JOURNAL_KINDS.get((schema, table))
    if kind is None or op not in ("I", "U", "D"):
        return None
    keys = row_key or {}
    values = new_values or old_values or {}
    parent = PARENT.get((schema, table))
    if parent is not None and values.get(parent):
        ident = str(values[parent])
    else:
        ident = str(keys.get("id") or keys.get("key") or next(iter(keys.values()), "")) if keys else ""
    layer = values.get("layer_id") or values.get("key") if kind in ("survey_point", "layer", "survey_layer") else None
    return Item(
        source="journal",
        seq=seq,
        kind=kind,
        id=ident,
        op=op,  # type: ignore[arg-type,unused-ignore]
        layer=str(layer) if layer else None,
        gouvernorat_code=gouvernorat_code,
        at=at,
        by=actor_name,
        fields=sorted(c for c in (columns or []) if c not in ("updated_at", "version")),
    )


def log_item(seq: int, action: str, target: str | None, details: dict[str, Any] | None, at: datetime) -> Item | None:
    found = LOG_ACTIONS.get(action)
    if found is None:
        return None
    kind, op = found
    details = details or {}
    layer = target.removeprefix("layer:") if target and target.startswith("layer:") else None
    ident = str(details.get("feature") or layer or "") if kind == "layer_feature" else (layer or "")
    codes = details.get("gouvernorats") or []
    return Item(
        source="log",
        seq=seq,
        kind=kind,
        id=ident,
        op=op,  # type: ignore[arg-type,unused-ignore]
        layer=layer,
        gouvernorat_code=int(codes[0]) if len(codes) == 1 else None,
        at=at,
        by=details.get("actor_name"),
        fields=sorted(str(f) for f in details.get("fields") or []),
    )


def cursor_text(journal: int, log: int) -> str:
    return f"{journal}.{log}"


def parse_cursor(text: str | None) -> tuple[int, int] | None:
    """``<journal id>.<log seq>``; none or unreadable: start from now."""
    if not text:
        return None
    parts = text.split(".")
    if len(parts) != 2 or not all(p.isdigit() for p in parts):
        return None
    return int(parts[0]), int(parts[1])


def visible(item: Item, national: bool, gouvernorat: int | None) -> bool:
    """A regional reader gets the changes of its gouvernorat and those of no gouvernorat (a national layer)."""
    return national or item.gouvernorat_code is None or item.gouvernorat_code == gouvernorat


def gouvernorat_codes(items: list[Item]) -> list[int]:
    """Who the live event goes to: the gouvernorats of its items; an item of no gouvernorat goes to every room."""
    if any(i.gouvernorat_code is None for i in items):
        return []
    return sorted({i.gouvernorat_code for i in items if i.gouvernorat_code is not None})


def public_item(item: Item) -> Item:
    """What a public app sees of a change: what and when, not who nor which fields."""
    return item.model_copy(update={"by": None, "fields": []})
