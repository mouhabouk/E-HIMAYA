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

import re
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
# 2026-11-18, «one piece of information across the whole platform») added every card that more than one surface shows;
# the standing rule of the same day («every idea joins the data sync») made the registry complete: every table of the
# change journal is here or in NOT_SYNCED with its reason (tests/test_sync_registry.py fails otherwise).
_ORG_PARTS = (
    "map_feature",
    "hazmat",
    "equipment",
    "team_member",
    "document",
    "prevention_visit",
    "maintenance",
    "prealert",
    "member",
    "activity",
    "certificate",
    "invitation",
    "prevention_photo",
    "prevention_reservation",
    "camera_request",
    "camera_license",
    "camera_payment",
    "camera_trial",
)
_CRISIS_PARTS = (
    "axis_incident",
    # 0157: a closed axis opened to the partner bodies, a national memory read in their window.
    "axis_share",
    "axis_lesson",
    "directive",
    "directive_event",
    "directive_target",
    "dismissal",
    "evacuation",
    "event",
    "need",
    "seat",
    "seat_routing",
    "seat_update",
    "sitrep",
)
_DRILL_PARTS = ("inject", "participant", "booking", "stress_run")
_REGISTER_PARTS = ("reply", "attachment", "dispatch_target")
_ROSTER = ("period", "item", "duty_slot", "attendance", "template", "setting")
_PAR = ("team", "event", "missing", "sitrep", "closure")
_SNACR = ("special_risk", "alias", "dataset", "plan", "study")
_INSPECTION = ("mission", "order_note", "policy", "profile", "inspector")
_SECURING_PARTS = (
    "securing_resource",
    "securing_document",
    "securing_case",
    "securing_log",
    "securing_report",
    "securing_lesson",
)
JOURNAL_KINDS: dict[tuple[str, str], str] = {
    # Call transcription (Yamen 2026-12-06, 0176): the live pieces and the reviewed text of a call, the same on the
    # softphone, the calls page and the report it is linked to.
    ("telephony", "call_transcript"): "call_transcript",
    ("telephony", "call_transcript_segment"): "call_transcript",
    # Crisis management (Yamen 2026-12-02): the national crisis of an intervention and the room's incoming instructions.
    ("crisis", "command_activation"): "crisis_command",
    ("ops", "incoming_instruction"): "incoming_instruction",
    ("geo", "layer"): "layer",
    ("geo", "layer_group"): "layer",
    ("geo", "basemap"): "basemap",
    ("survey", "point"): "survey_point",
    ("survey", "capture"): "survey_point",
    ("survey", "conflict"): "survey_point",
    ("survey", "layer"): "survey_layer",
    ("survey", "assignee"): "survey_layer",
    ("survey", "preset"): "survey_layer",
    ("survey", "team_group"): "survey_layer",
    ("survey", "team_member"): "survey_layer",
    ("aw", "marker"): "aw_marker",
    ("aw", "category"): "aw_marker",
    ("org", "organization"): "org",
    **{("org", t): "org" for t in _ORG_PARTS},
    ("cap", "nominal_list"): "org",
    ("ops", "incident_site"): "incident_site",
    ("ops", "unit"): "unit",
    ("ops", "reposition_order"): "reposition",
    ("ops", "report_template"): "report_template",
    ("ops", "unit_log"): "unit_log",
    ("ops", "unit_log_line"): "unit_log",
    ("ops", "display_screen"): "display",
    ("ops", "display_item"): "display",
    ("ops", "display_item_kind"): "display",
    ("ops", "display_kind_hidden"): "display",
    ("crisis", "shelter"): "shelter",
    ("crisis", "building"): "building",
    ("crisis", "building_card"): "building",
    ("crisis", "building_sector"): "building",
    ("liaison", "body"): "liaison_body",
    ("liaison", "official"): "liaison_body",
    ("liaison", "body_account"): "liaison_body",
    ("liaison", "party"): "liaison_incident",
    ("liaison", "incident_level"): "liaison_incident",
    # OS20-1: the channel and agreement of a body; a report's shares and messages; the bodies' offers.
    ("liaison", "agreement"): "liaison_body",
    ("liaison", "share"): "liaison_incident",
    ("liaison", "message"): "liaison_incident",
    ("liaison", "inbound"): "liaison_inbound",
    ("programme", "programme"): "programme_point",
    ("programme", "point"): "programme_point",
    ("cap", "hospital"): "hospital",
    ("cap", "status"): "hospital",
    ("cap", "transport"): "hospital",
    ("cap", "activation"): "hospital",
    ("cap", "bed_type"): "hospital",
    ("cap", "specialty"): "hospital",
    ("coastal", "beach"): "beach",
    ("coastal", "settings"): "beach",
    ("coastal", "risk_model"): "beach",
    ("platform", "setting"): "setting",
    ("access", "feature_rule"): "features",
    ("access", "feature_profile"): "features",
    ("access", "audience"): "features",
    ("access", "audience_member"): "features",
    ("ops", "resource_request"): "resource_request",
    ("sched", "exchange"): "shift_exchange",
    ("sched", "exchange_signup"): "shift_exchange",
    **{("sched", t): "roster" for t in _ROSTER},
    ("insp", "inspection"): "inspection",
    ("insp", "recommendation"): "inspection",
    ("insp", "mission_site"): "inspection",
    **{("insp", t): "inspection" for t in _INSPECTION},
    ("inv", "kit_lot"): "kit",
    ("inv", "kit_item"): "kit",
    ("inv", "kit_standard"): "kit",
    ("inv", "restock_request"): "kit",
    ("inv", "stock"): "stock",
    ("inv", "unit_check"): "stock",
    ("inv", "category"): "stock",
    ("inv", "agent"): "agent",
    ("inv", "agent_skill"): "agent",
    ("inv", "transfer"): "agent",
    ("register", "auditor_note"): "auditor_note",
    ("register", "auditor_note_recipient"): "auditor_note",
    ("ref", "list"): "reference",
    ("ref", "item"): "reference",
    ("weather", "river_point"): "river_point",
    ("weather", "fire_zone"): "fire_readiness",
    ("weather", "fire_readiness"): "fire_readiness",
    ("weather", "rule"): "weather_rule",
    ("reports", "drone_zone"): "drone_zone",
    ("reports", "camera_tower"): "camera_tower",
    ("sensor", "device"): "sensor",
    ("content", "guide_topic"): "guide",
    ("content", "guide_item"): "guide",
    ("content", "safety_tip"): "tips",
    **{("par", t): "par" for t in _PAR},
    ("par", "setting"): "par",
    **{("snacr", t): "snacr" for t in _SNACR},
    ("crisis", "axis"): "crisis",
    ("crisis", "request"): "crisis",
    **{("crisis", t): "crisis" for t in _CRISIS_PARTS},
    ("crisis", "checklist"): "checklist",
    ("crisis", "checklist_task"): "checklist",
    ("drill", "exercise"): "drill",
    ("drill", "response"): "drill",
    ("drill", "evaluation"): "drill",
    **{("drill", t): "drill" for t in _DRILL_PARTS},
    ("register", "document"): "register",
    ("register", "recommendation"): "register",
    ("register", "revision"): "register",
    ("register", "hazard"): "register",
    ("register", "link"): "register",
    ("register", "dispatch"): "register",
    **{("register", t): "register" for t in _REGISTER_PARTS},
    ("programme", "revision"): "programme_point",
    ("knowledge", "memory_entry"): "memory",
    ("knowledge", "memory_entry_version"): "memory",
    # Self-audit item 6 (0161): a record's lessons deposited into the national memory.
    ("knowledge", "lesson_deposit"): "memory",
    ("strategy", "item"): "strategy",
    ("decision_window", "synonym"): "window",
    ("decision_window", "delegation"): "window",
    ("decision_window", "delegation_event"): "window",
    ("cap", "proposal"): "hospital",
    ("cap", "account_request"): "hospital",
    ("cap", "kind_menu"): "org_kinds",
    ("cap", "kind_setting"): "org_kinds",
    ("aw", "reminder_day"): "aw_marker",
    ("notify", "cap_partner"): "cap_partner",
    ("ops", "shift"): "roster",
    ("ops", "field_agent"): "roster",
    ("reports", "call_card"): "call_card",
    ("reports", "call_card_reviewer"): "call_card",
    ("rewards", "rule"): "rewards",
    ("ai", "settings"): "ai",
    ("ai", "anomaly"): "ai",
    ("ai", "learning_model"): "ai",
    ("ai", "model_decision"): "ai",
    ("sync", "link_dismissal"): "sync_link",
    # OS21 (Yamen 2026-11-18: a new idea joins the sync): a securing and what its room and commander add to it.
    ("programme", "securing_type"): "securing",
    ("programme", "securing_disclosure"): "securing",
    ("programme", "securing"): "securing",
    **{("programme", t): "securing" for t in _SECURING_PARTS},
    # OS11: the Traccar devices and groups (the tab «أجهزة التتبع» and the vehicle card reload on them); the positions
    # themselves reach every map as resource.updated.
    ("tracking", "device"): "tracker",
    ("tracking", "grp"): "tracker",
    # OS11 package B: the odometer corrections, the oil changes, the fuel vouchers and the fleet settings (the tabs of
    # the odometer, the oil, the fuel and the costs, the «oil» layer and the accounting workbook reload on them).
    ("tracking", "odo_fix"): "upkeep",
    ("tracking", "oil_change"): "upkeep",
    ("tracking", "voucher"): "upkeep",
    ("tracking", "settings"): "upkeep",
    ("tracking", "kind_rule"): "upkeep",
    ("tracking", "fuel_month"): "upkeep",
    ("tracking", "fuel_line"): "upkeep",
    ("inv", "record_price"): "kit",
    # The kinds of fuel and their prices (0144): the fleet settings, the vouchers, the fuel month and the consumables.
    ("tracking", "fuel_type"): "upkeep",
    ("tracking", "card_load"): "upkeep",
    ("tracking", "card_topup"): "upkeep",
    ("tracking", "card_number"): "upkeep",
    # Stops outside the stations: the stops and their review, the excluded sites (the tab, the «stops» layer of the
    # interactive map and the decision window reload on them).
    ("tracking", "stop"): "stops",
    ("tracking", "stop_site"): "stops",
    # OS26: the shared intervention field map (the incident file, the mission on the field app, the big screen and the
    # interactive map's layer reload on it), and the list of symbols.
    ("ops", "field_drawing"): "field_drawing",
    ("ops", "field_drawing_event"): "field_drawing",
    ("ops", "field_symbol"): "field_symbol",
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
    ("cap", "nominal_list"): "org_id",
    ("liaison", "official"): "body_id",
    ("liaison", "body_account"): "body_id",
    ("liaison", "party"): "incident_id",
    ("liaison", "incident_level"): "incident_id",
    ("liaison", "agreement"): "body_id",
    ("liaison", "share"): "incident_id",
    ("liaison", "message"): "incident_id",
    ("cap", "status"): "hospital_id",
    ("cap", "transport"): "hospital_id",
    ("insp", "recommendation"): "inspection_id",
    ("insp", "mission_site"): "mission_id",
    ("inv", "kit_lot"): "vehicle_id",
    ("inv", "restock_request"): "vehicle_id",
    ("inv", "agent_skill"): "agent_id",
    ("inv", "transfer"): "agent_id",
    ("sched", "exchange_signup"): "exchange_id",
    ("ops", "unit_log_line"): "log_id",
    ("register", "auditor_note_recipient"): "note_id",
    ("content", "guide_item"): "topic_id",
    ("crisis", "building"): "axis_id",
    ("crisis", "building_card"): "axis_id",
    ("crisis", "building_sector"): "axis_id",
    ("survey", "capture"): "point_id",
    ("survey", "conflict"): "point_id",
    ("survey", "assignee"): "layer_id",
    **{("par", t): "incident_id" for t in _PAR},
    **{("crisis", t): "axis_id" for t in (*_CRISIS_PARTS, "request")},
    ("crisis", "checklist_task"): "checklist_id",
    **{("drill", t): "exercise_id" for t in _DRILL_PARTS},
    ("register", "recommendation"): "document_id",
    ("register", "revision"): "document_id",
    **{("register", t): "dispatch_id" for t in _REGISTER_PARTS},
    ("programme", "revision"): "programme_id",
    ("knowledge", "memory_entry_version"): "entry_id",
    ("decision_window", "delegation_event"): "delegation_id",
    **{("programme", t): "securing_id" for t in _SECURING_PARTS},
    ("ops", "field_drawing"): "incident_id",
    ("ops", "field_drawing_event"): "incident_id",
    # A result belongs to the agent's file (the board and the results sheet reload the agent's row).
    ("training", "assignment"): "agent_id",
}

# Why a table of the change journal stays out of the feed (the standing rule of Yamen 2026-11-18: a table is synced,
# or it is here with its reason). The tables outside the change journal (streams, measurements, secrets, bulk imports:
# app/modules/audit/journal.py EXCLUDED) cannot be read from it and are left out by construction.
_LIVE = (
    "an operational record with its own live event (report.*, incident.updated, assignment.updated, callout.updated, "
    "resource.updated, directive.issued, oplevel.changed, alert.*, notification.updated, call.*, stream.*, drone.*, "
    "coastal.alert, weather.suggestion, certificate.updated); the field apps read it with the mission they follow"
)
_PERSONAL = (
    "personal data of one account (identity, medical, safety, contact, personnel, a citizen's rewards): read by its "
    "owner and the service that holds it, never announced on a shared feed"
)
_OWN = "an account's own work (its saved searches, reports, scenarios, places, dismissals), read by that account alone"
_HISTORY = "an append-only history read with its card when opened; the card itself is synced"
_ACCESS = "an account's grant or device: the server enforces it on the next request, and the change is audited"
_INTERNAL = "the state of a worker or of a pipeline, never shown as a card on another surface"
NOT_SYNCED: dict[str, str] = {
    "access.account_admin_log": _HISTORY,
    "access.grafana_viewer": _ACCESS,
    "access.break_glass_grant": _ACCESS,
    "ai.analysis": _LIVE,
    "ai.archive_batch": _INTERNAL,
    "ai.archive_item": _INTERNAL,
    "ai.dictation": _PERSONAL,
    "ai.training_job": _INTERNAL,
    "analytics.notification": _OWN,
    "analytics.report": _OWN,
    "analytics.scenario": _OWN,
    "analytics.schedule": _OWN,
    "cap.choice": _LIVE,
    "coastal.alert": _LIVE,
    "contact.request": _PERSONAL,
    "contact.request_event": _PERSONAL,
    "content.revision": _HISTORY,
    "decision.command_decision": _LIVE,
    "decision.command_voice": _LIVE,
    "decision_window.saved_search": _OWN,
    "evidence.anchor": _INTERNAL,
    "feedback.app_rating": _PERSONAL,
    "forecast.run": _INTERNAL,
    # The layers' imports and revisions reach the feed through the action log (LOG_ACTIONS: layer.import_apply ...).
    "geo.layer_import": _HISTORY,
    "geo.layer_revision": _HISTORY,
    "identity.account": _PERSONAL,
    "identity.availability_slot": _PERSONAL,
    "identity.consent": _PERSONAL,
    "identity.doctor": _PERSONAL,
    "identity.doctor_review": _PERSONAL,
    "identity.erasure_request": _PERSONAL,
    "identity.profile": _PERSONAL,
    "identity.volunteer": _PERSONAL,
    "identity.volunteer_review": _PERSONAL,
    "inv.import_profile": _OWN,
    "inv.revision": _HISTORY,
    # Phase 3b (0151): a partner body member's phone token, read by the server alone when a directive is issued.
    "liaison.body_device": _ACCESS,
    "liaison.call": _LIVE,
    # OS20-1: the log of every message to and from the bodies, written by the delivery loop every few seconds; the
    # exchange tab reads it live.
    "liaison.exchange": _LIVE,
    "medical.file_opening": _PERSONAL,
    "medical.locked_file": _PERSONAL,
    "medical.opinion": _PERSONAL,
    "medical.referral": _PERSONAL,
    "notify.cap_alert": _LIVE,
    "notify.device": _ACCESS,
    "notify.message": _LIVE,
    # Report 19 (إ4): the versions an update of a published alert replaced, read with the alert when opened.
    "notify.message_revision": _HISTORY,
    "notify.org_ack": _LIVE,
    "notify.org_reminder": _LIVE,
    "ops.assignment": _LIVE,
    "ops.callout": _LIVE,
    "ops.callout_target": _LIVE,
    "ops.casualty_count": _LIVE,
    "ops.casualty_transport": _LIVE,
    "ops.crew_alert": _LIVE,
    "ops.crew_event": _LIVE,
    "ops.directive": _LIVE,
    "ops.directive_ack": _LIVE,
    "ops.field_attachment": _LIVE,
    "ops.field_report": _LIVE,
    "ops.incident": _LIVE,
    "ops.incident_gouvernorat": _LIVE,
    "ops.level_state": _LIVE,
    "ops.resource": _LIVE,
    "ops.saved_place": _OWN,
    "ops.staff_device": _ACCESS,
    "ops.timeline_event": _LIVE,
    "ops.vehicle_event": _LIVE,
    "org.certificate_stamp": _LIVE,
    "org.digest": _INTERNAL,
    "org.document_version": _HISTORY,
    "personnel.absence": _PERSONAL,
    "personnel.event": _PERSONAL,
    "reports.call_card_answer": _LIVE,
    "reports.drone_alert": _LIVE,
    "reports.escalation": _LIVE,
    "reports.live_stream": _LIVE,
    "reports.media": _LIVE,
    "reports.medical_attachment": _PERSONAL,
    "reports.report": _LIVE,
    "reports.reporter_context": _PERSONAL,
    "reports.status_history": _HISTORY,
    "rewards.badge_award": _PERSONAL,
    "rewards.certificate": _PERSONAL,
    "rewards.nomination": _PERSONAL,
    "rewards.pending_award": _PERSONAL,
    "rewards.points_ledger": _PERSONAL,
    "safety.alert": _PERSONAL,
    "safety.alert_recipient": _PERSONAL,
    "safety.invitation": _PERSONAL,
    "safety.link": _PERSONAL,
    "safety.live_share": _PERSONAL,
    "safety.safety_check": _PERSONAL,
    "sched.suggestion_dismissal": _OWN,
    "telephony.call": _LIVE,
    "telephony.conference": _LIVE,
    "telephony.operator_endpoint": _ACCESS,
    "telephony.sms_inbound": _LIVE,
    "weather.alert_suggestion": _LIVE,
}
# What the public apps may follow (the citizen app, the portal): the public map and the cards of the institutions the
# reader belongs to. They get the kind, the row and the time, never who changed it or which fields.
PUBLIC_KINDS: frozenset[str] = frozenset({"layer", "layer_feature", "beach", "hospital", "guide", "tips", "org_kinds"})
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
# The kinds named above; a table no one named yet still reaches the feed, under the kind «schema.table» (kind_of).
KINDS: tuple[str, ...] = tuple(sorted({*JOURNAL_KINDS.values(), *(k for k, _ in LOG_ACTIONS.values())}))
_SKIPPED: frozenset[tuple[str, str]] = frozenset(tuple(t.split(".", 1)) for t in NOT_SYNCED)  # type: ignore[misc]
SKIPPED_TABLES: list[tuple[str, str]] = sorted(_SKIPPED)
_DERIVED = re.compile(r"^[a-z][a-z0-9_]*\.[a-z][a-z0-9_]*$")


# The schemas whose rows are personal as a whole (journal.PERSONAL_SCHEMAS): a table of theirs reaches the feed only
# when it is named in JOURNAL_KINDS (the grants of ``access``); a new one stays out until someone names it.
PERSONAL_SCHEMAS: frozenset[str] = frozenset(
    {"identity", "medical", "personnel", "safety", "telephony", "contact", "access"}
)
NAMED_PERSONAL: list[tuple[str, str]] = sorted(t for t in JOURNAL_KINDS if t[0] in PERSONAL_SCHEMAS)


def kind_of(schema: str, table: str) -> str | None:
    """The kind of a change of a table (Yamen 2026-11-18, «the sync principle applies automatically in the system»):
    its name in JOURNAL_KINDS, else «schema.table», so a table added tomorrow is synced the day it is created; none for
    the tables of NOT_SYNCED."""
    if (schema, table) in _SKIPPED or (schema in PERSONAL_SCHEMAS and (schema, table) not in JOURNAL_KINDS):
        return None
    return JOURNAL_KINDS.get((schema, table)) or f"{schema}.{table}"


def known_kind(kind: str) -> bool:
    """A kind the feed may carry: a named one, or «schema.table» of a table that is not left out."""
    if kind in KINDS:
        return True
    if not _DERIVED.match(kind):
        return False
    schema, table = kind.split(".", 1)
    return kind_of(schema, table) == kind


def tables_of(kind: str) -> list[tuple[str, str]]:
    """The tables whose changes carry a kind."""
    named = [t for t, k in JOURNAL_KINDS.items() if k == kind]
    if named or not known_kind(kind) or kind in KINDS:
        return named
    schema, table = kind.split(".", 1)
    return [] if (schema, table) in JOURNAL_KINDS else [(schema, table)]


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
    kind = kind_of(schema, table)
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
