"""National settings (phase 9, docs/api/phase-9-contract.md §2): keys, defaults, who may change them, validation.

Codes never change with the language; the dashboard translates the keys. Defaults here match the seeds of migration
0018 and apply when a row is missing.
"""

import re
from collections.abc import Callable
from datetime import UTC, date, datetime
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, ValidationError, model_validator

from app.core.security import Role
from app.modules.features.registry import menu_systems
from app.modules.forecast import sources_config
from app.modules.incident_sites import domain as sites
from app.modules.settings import thresholds
from app.modules.sync import domain as data_sync
from app.modules.weather import readiness

SLA_BANDS = "sla.bands"
SLA_CLAIM_DELAY = "sla.claim_delay_s"
SLA_ENFORCED_SINCE = "sla.enforced_since"
ANON_QUOTA = "anonymous.report_quota"
GEO_MAX_ACCURACY = "geo.max_trusted_accuracy_m"
NOTIFY_REAL_SEND = "notify.real_send_enabled"
# Phase 10 §5.1: an alert is published by someone other than its author (emergency override aside).
ALERTS_FOUR_EYES = "alerts.four_eyes"
# Crisis management (Yamen 2026-12-02): on, a committee account writes nothing until the head of the central room
# activates crisis management on an intervention (a national crisis); its permissions stay on the account. Off by
# default: the committees work as before until the system administrator turns it on.
CRISIS_COMMITTEE_GATE = "crisis.committee_gate"
# Phase A (docs/phase-a/design.md §3): the app release the phones compare themselves with, and the words the
# system administrator adds to the built-in list of the respectful-language filter.
APP_RELEASE = "app.release"
MODERATION_EXTRA_TERMS = "moderation.extra_terms"
# Phase B1: days to answer a request for access to information (law 2016-22, art. 14), to be confirmed by the
# Office's legal service.
CONTACT_ACCESS_INFO_DAYS = "contact.access_info_days"
# Phase B2: longest live location share (minutes) and longest safety check (hours).
SAFETY_LIVE_MAX_MINUTES = "safety.live_max_minutes"
SAFETY_CHECK_MAX_HOURS = "safety.check_max_hours"
# Phase B2: the 72-hour location history, off until the Office's legal review (design-b2 §6).
SAFETY_LOCATION_HISTORY = "safety.location_history"
# Phase L3 (design-l3 §2): hours between two situation reports of a disaster or crisis axis, per level 1 to 4.
CRISIS_SITREP_HOURS = "crisis.sitrep_hours"
# Self-learning (docs/learning.md §3): which trainings of the training centre run on their own, and every how many
# days. All off by default: the system administrator turns them on.
LEARNING_SCHEDULE = "learning.schedule"
# Phase N (review point 27): the operational thresholds, see ``thresholds``.
THRESHOLDS = "operations.thresholds"
# Phase D (review point 9): the order of the dashboard's menu, set by the system administrator by drag and drop.
# Empty lists keep the built-in order; groups and links not named keep theirs after the named ones.
MENU_ORDER = "menu.order"
# Phase 5 (Yamen 2026-11-01): a message the system administrator shows at once in the apps, the portal and the
# dashboard (no new release of the apps).
ANNOUNCEMENT = "app.announcement"
# Early-warning cameras (Yamen 2026-11-14): the administrative roles that approve an institution's written request
# and issue its activation codes, chosen by the system administrator (the prevention service by default).
LICENSE_ISSUERS = "orgs.license_issuers"
# Price list of the early-warning cameras (Yamen 2026-11-15): one year for 1 device, 2 devices..., then per device.
CAMERA_PRICES = "orgs.camera_prices"
# The roles that see the auditor's panel of the online payments (Yamen 2026-11-15): the payments, the prices and their
# changes, with Excel and PDF exports; chosen by the system administrator (the general inspectorate by default).
PAYMENT_AUDITORS = "orgs.payment_auditors"
# OS1 (Yamen 2026-11-15): the alerts also as OASIS CAP 1.2 XML. The system administrator shows or hides the whole
# feature (off by default), and opens the public feed only on the Office's written approval.
CAP_EXPORT = "alerts.cap"
# Daily fire readiness level (OS13, Yamen 2026-11-15): the season, the hours and the table of actions per level
# (a proposal [SIM] until the Office sends its own).
FIRE_READINESS = "fire.readiness"
# Extra forecasting sources (OS23, Yamen 2026-11-17): GloFAS river discharge and the SPI drought index.
FORECAST_SOURCES = sources_config.SETTING
# Actual incident locations (IL1, Yamen 2026-11-17): the merge radius, the weakest accepted fix, the repeat threshold
# and the kinds of the board (their colours and the interventions each gathers), set by the system administrator.
INCIDENT_SITES = sites.SETTING
# Data sync (Yamen 2026-11-17): the period of each screen and app, live or polled, and the rules against double updates.
DATA_SYNC = data_sync.SETTING
# Idle timeout of the staff sessions (Yamen 2026-12-07: «المصادقة الثنائية عند التسجيل الأول فقط وبعد ذلك time out
# يستطيع المدير تغييره»): minutes without activity before the dashboard signs the member out; the next sign-in asks for
# the password and the second factor again. Also written to the staff realm of Keycloak (``ssoSessionIdleTimeout``).
STAFF_IDLE_MINUTES = "security.staff_idle_minutes"
STAFF_IDLE_RANGE = (2, 480)
STAFF_IDLE_DEFAULT = 20
SURFACES = ("citizen_app", "field_app", "portal", "dashboard")
# The groups of the menu: the first screen («home») and the 20 systems of the menu's one source (Yamen 2026-11-13).
MENU_GROUPS: tuple[str, ...] = ("home", *(s.key for s in menu_systems()))
MENU_TONES = ("red", "navy", "purple", "green", "amber", "teal", "slate", "pink", "sky", "orange")
MENU_PATH = r"^/[a-z0-9/_-]{0,80}$"
LEARNING_TASKS = (
    "report_category",
    "report_lives",
    "report_rejected",
    "derja_words",
    "fire_smoke",
    "victims",
    "command_ranker",
)

BANDS = ("critical", "high", "normal", "low")


class Bands(BaseModel):
    """Lower bounds of ``reports.report.priority_score`` (0–100) per SLA band; below ``normal`` = ``low``."""

    model_config = ConfigDict(extra="forbid")

    critical: int = Field(ge=1, le=100)
    high: int = Field(ge=1, le=100)
    normal: int = Field(ge=1, le=100)

    @model_validator(mode="after")
    def _ordered(self) -> "Bands":
        if not self.critical > self.high > self.normal:
            raise ValueError("bands must decrease from critical to normal")
        return self


class ClaimDelays(BaseModel):
    """Seconds a report may wait for a claim before it is late, per band."""

    model_config = ConfigDict(extra="forbid")

    critical: int = Field(ge=15, le=3600)
    high: int = Field(ge=15, le=3600)
    normal: int = Field(ge=15, le=3600)
    low: int = Field(ge=15, le=3600)

    @model_validator(mode="after")
    def _ordered(self) -> "ClaimDelays":
        if not self.critical <= self.high <= self.normal <= self.low:
            raise ValueError("delays must not decrease from critical to low")
        return self


class ReleaseNotes(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: str = Field(default="", max_length=2000)
    fr: str = Field(default="", max_length=2000)
    en: str = Field(default="", max_length=2000)


class AppRelease(BaseModel):
    """Latest Android build offered to the phones, and the oldest build still allowed to run (addition 3)."""

    model_config = ConfigDict(extra="forbid")

    latest_version: str = Field(pattern=r"^\d+\.\d+\.\d+$")
    latest_build: int = Field(ge=1, le=1_000_000)
    min_build: int = Field(ge=1, le=1_000_000)
    notes: ReleaseNotes = Field(default_factory=ReleaseNotes)
    # server: stage 1, the APK is downloaded from our server; play: stage 2, the store listing.
    channel: Literal["server", "play"] = "server"
    download_url: str | None = Field(default=None, pattern=r"^https://", max_length=500)

    @model_validator(mode="after")
    def _consistent(self) -> "AppRelease":
        if self.min_build > self.latest_build:
            raise ValueError("min_build must not exceed latest_build")
        if self.channel == "server" and self.latest_build > 1 and not self.download_url:
            raise ValueError("a server release needs its download_url")
        return self


def _terms(value: Any) -> Any:
    if not isinstance(value, list) or len(value) > 500:
        raise ValueError("a list of at most 500 words")
    cleaned: list[str] = []
    for item in value:
        if not isinstance(item, str) or not 2 <= len(item.strip()) <= 64:
            raise ValueError("each word has 2 to 64 characters")
        if item.strip() not in cleaned:
            cleaned.append(item.strip())
    return cleaned


# Staff roles that may be named issuers of activation codes: administrative roles, never a technical one.
ISSUER_CHOICES: tuple[Role, ...] = (
    Role.ORG_AUDITOR,
    Role.OPS_MANAGER,
    Role.LOCAL_COMMITTEE,
    Role.CENTRAL_COMMITTEE,
    Role.PERSONNEL_OFFICER,
    Role.MAINTENANCE_OFFICER,
)


# Who may audit the online payments: the issuers' roles and the general inspectorate, never a technical role.
AUDITOR_CHOICES: tuple[Role, ...] = (*ISSUER_CHOICES, Role.INSPECTOR_GENERAL)


def _roles_among(choices: tuple[Role, ...]) -> Callable[[Any], Any]:
    def check(value: Any) -> Any:
        return _roles(value, {r.value for r in choices})

    return check


def _issuers(value: Any) -> Any:
    return _roles(value, {r.value for r in ISSUER_CHOICES})


def _roles(value: Any, allowed: set[str]) -> Any:
    if not isinstance(value, list) or not 1 <= len(value) <= len(allowed):
        raise ValueError("a list of at least one role")
    cleaned: list[str] = []
    for item in value:
        if item not in allowed:
            raise ValueError(f"one of {sorted(allowed)}")
        if item not in cleaned:
            cleaned.append(item)
    return cleaned


def _camera_prices(value: Any) -> Any:
    """``{"tiers": [{"devices": 1, "year_tnd": 50}, ...], "extra_device_year_tnd": 40, "bridge_tnd": 250}``: the price
    of one year for a number of devices, of each device beyond the largest tier, and of the bridge, paid once with the
    institution's first purchase (Yamen 2026-11-15). Dinars, at most three decimals (millimes)."""

    def dinars(raw: Any) -> float:
        if isinstance(raw, bool) or not isinstance(raw, int | float) or not 0 <= raw <= 1_000_000:
            raise ValueError("an amount in dinars between 0 and 1000000")
        return round(float(raw), 3)

    if not isinstance(value, dict) or not isinstance(value.get("tiers"), list) or not 1 <= len(value["tiers"]) <= 20:
        raise ValueError("tiers: a list of 1 to 20 prices")
    tiers: list[dict[str, Any]] = []
    for tier in value["tiers"]:
        devices = tier.get("devices") if isinstance(tier, dict) else None
        if isinstance(devices, bool) or not isinstance(devices, int) or not 1 <= devices <= 50:
            raise ValueError("devices: an integer between 1 and 50")
        if tiers and devices <= tiers[-1]["devices"]:
            raise ValueError("tiers in increasing number of devices")
        tiers.append({"devices": devices, "year_tnd": dinars(tier.get("year_tnd"))})
    return {
        "tiers": tiers,
        "extra_device_year_tnd": dinars(value.get("extra_device_year_tnd", 0)),
        "bridge_tnd": dinars(value.get("bridge_tnd", 0)),
    }


def _int_between(low: int, high: int) -> Callable[[Any], Any]:
    def check(value: Any) -> Any:
        if isinstance(value, bool) or not isinstance(value, int) or not low <= value <= high:
            raise ValueError(f"an integer between {low} and {high}")
        return value

    return check


def _sitrep_hours(value: Any) -> Any:
    if not isinstance(value, dict) or set(value) != {"1", "2", "3", "4"}:
        raise ValueError("hours for each level 1 to 4")
    for hours in value.values():
        if isinstance(hours, bool) or not isinstance(hours, int) or not 1 <= hours <= 72:
            raise ValueError("an integer between 1 and 72 hours per level")
    return {k: int(value[k]) for k in ("1", "2", "3", "4")}


def _learning_schedule(value: Any) -> Any:
    if not isinstance(value, dict) or not set(value) <= set(LEARNING_TASKS):
        raise ValueError("a schedule per known training")
    out: dict[str, dict[str, Any]] = {}
    for key, entry in value.items():
        if not isinstance(entry, dict) or not isinstance(entry.get("enabled"), bool):
            raise ValueError("enabled: true or false")
        every = entry.get("every_days")
        if isinstance(every, bool) or not isinstance(every, int) or not 1 <= every <= 90:
            raise ValueError("every_days: an integer between 1 and 90")
        out[key] = {"enabled": entry["enabled"], "every_days": every}
    return {k: out.get(k, {"enabled": False, "every_days": 7}) for k in LEARNING_TASKS}


class Announcement(BaseModel):
    """The administrator's message: its text in the three languages, its tone, where it shows and until when."""

    model_config = ConfigDict(extra="forbid")

    active: bool = False
    tone: Literal["info", "warn"] = "info"
    text: ReleaseNotes = Field(default_factory=ReleaseNotes)
    surfaces: list[Literal[SURFACES]] = Field(default_factory=list, max_length=len(SURFACES))  # type: ignore[valid-type]
    ends_at: datetime | None = None

    @model_validator(mode="after")
    def _shown(self) -> "Announcement":
        if self.active and not (self.text.ar.strip() and self.surfaces):
            raise ValueError("an active message needs its Arabic text and at least one surface")
        if len(set(self.surfaces)) != len(self.surfaces):
            raise ValueError("a surface is named twice")
        return self


def shown(value: Any, surface: str, now: datetime | None = None) -> dict[str, str] | None:
    """The message as a surface shows it now ({tone, ar, fr, en}), or None."""
    try:
        a = Announcement.model_validate(value)
    except ValueError:
        return None
    now = now or datetime.now(UTC)
    if not a.active or surface not in a.surfaces or (a.ends_at is not None and a.ends_at <= now):
        return None
    return {"tone": a.tone, **a.text.model_dump()}


class SystemNames(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: str | None = Field(default=None, max_length=80)
    fr: str | None = Field(default=None, max_length=80)
    en: str | None = Field(default=None, max_length=80)


class SystemOverride(BaseModel):
    """What the administrator changed on a system: its name, colour or icon (left out: the menu source's)."""

    model_config = ConfigDict(extra="forbid")

    names: SystemNames | None = None
    tone: Literal[MENU_TONES] | None = None  # type: ignore[valid-type]
    icon: str | None = Field(default=None, pattern=r"^[a-zA-Z0-9]{2,40}$")


class MenuOrder(BaseModel):
    """The groups of the dashboard's menu in order, the links of each group (their paths) in order, and what the
    administrator changed on each system (2026-11-13)."""

    model_config = ConfigDict(extra="forbid")

    groups: list[str] = Field(default_factory=list, max_length=len(MENU_GROUPS))
    items: dict[str, list[str]] = Field(default_factory=dict)
    systems: dict[str, SystemOverride] = Field(default_factory=dict)

    @model_validator(mode="after")
    def _unique(self) -> "MenuOrder":
        unknown = {*self.groups, *self.items, *self.systems} - set(MENU_GROUPS)
        if unknown:
            raise ValueError(f"unknown menu group: {sorted(unknown)[0]}")
        if len(set(self.groups)) != len(self.groups):
            raise ValueError("a group is named twice")
        for paths in self.items.values():
            if len(paths) > 60 or len(set(paths)) != len(paths):
                raise ValueError("a link is named twice, or too many links")
            if any(re.fullmatch(MENU_PATH, p) is None for p in paths):
                raise ValueError("a link is not a path of the dashboard")
        return self


class CapNames(BaseModel):
    model_config = ConfigDict(extra="forbid")

    ar: str = Field(min_length=2, max_length=120)
    fr: str = Field(min_length=2, max_length=120)
    en: str = Field(default="", max_length=120)


class CapExport(BaseModel):
    """OS1: the CAP 1.2 export (docs/phase-os1/design-os1.md §4)."""

    model_config = ConfigDict(extra="forbid")

    # Shown or stopped by the administrator on the permissions page, as the axis «idea.cap» (2026-11-16): stopped,
    # nothing is built and every CAP route answers 404. The former switch «enabled» is dropped when read.
    # The feed without a key; only on the Office's written approval (its reference and date).
    public: bool = False
    approval_ref: str | None = Field(default=None, min_length=1, max_length=60)
    approval_date: date | None = None
    # «Test» while the platform is in its trial (the receivers then disregard the message), «Actual» afterwards.
    status: Literal["Actual", "Test"] = "Test"
    sender: str = Field(pattern=r"^[^\s,<>&\"']{3,120}$")
    sender_name: CapNames
    contact: str = Field(default="198", min_length=1, max_length=60)
    web: str | None = Field(default=None, pattern=r"^https://[^\s<>\"]{3,300}$")
    # The first alert of the weather comes from the weather institute (Yamen 2026-11-15): named in the weather alerts.
    weather_authority: CapNames
    coastal: bool = True
    beach_radius_km: float = Field(default=1.5, ge=0.2, le=10)

    @model_validator(mode="before")
    @classmethod
    def _former_switch(cls, value: Any) -> Any:
        if isinstance(value, dict) and "enabled" in value:
            value = {k: v for k, v in value.items() if k != "enabled"}
        return value

    @model_validator(mode="after")
    def _approved(self) -> "CapExport":
        if self.public and not (self.approval_ref and self.approval_date):
            raise ValueError("the public feed needs the Office's approval reference and date")
        return self


def _boolean(value: Any) -> Any:
    if not isinstance(value, bool):
        raise ValueError("expected true or false")
    return value


def _model(model: type[BaseModel]) -> Callable[[Any], Any]:
    def check(value: Any) -> Any:
        return model.model_validate(value).model_dump()

    return check


DEFAULTS: dict[str, Any] = {
    SLA_BANDS: {"critical": 85, "high": 70, "normal": 40},
    SLA_CLAIM_DELAY: {"critical": 60, "high": 90, "normal": 120, "low": 180},
    SLA_ENFORCED_SINCE: None,
    ANON_QUOTA: 5,
    GEO_MAX_ACCURACY: 1000,
    NOTIFY_REAL_SEND: False,
    ALERTS_FOUR_EYES: True,
    CRISIS_COMMITTEE_GATE: False,
    APP_RELEASE: {
        "latest_version": "0.2.0",
        "latest_build": 1,
        "min_build": 1,
        "notes": {"ar": "", "fr": "", "en": ""},
        "channel": "server",
        "download_url": None,
    },
    MODERATION_EXTRA_TERMS: [],
    CONTACT_ACCESS_INFO_DAYS: 20,
    SAFETY_LIVE_MAX_MINUTES: 480,
    SAFETY_CHECK_MAX_HOURS: 24,
    SAFETY_LOCATION_HISTORY: False,
    CRISIS_SITREP_HOURS: {"1": 24, "2": 12, "3": 6, "4": 2},
    LEARNING_SCHEDULE: {key: {"enabled": False, "every_days": 7} for key in LEARNING_TASKS},
    THRESHOLDS: thresholds.DEFAULTS,
    MENU_ORDER: {"groups": [], "items": {}, "systems": {}},
    LICENSE_ISSUERS: [Role.ORG_AUDITOR.value],
    CAMERA_PRICES: {
        "tiers": [{"devices": 1, "year_tnd": 50}, {"devices": 2, "year_tnd": 90}],
        "extra_device_year_tnd": 40,
        "bridge_tnd": 250,
    },
    PAYMENT_AUDITORS: [Role.INSPECTOR_GENERAL.value],
    CAP_EXPORT: {
        "public": False,
        "approval_ref": None,
        "approval_date": None,
        "status": "Test",
        "sender": "cap@protectioncivile.tn",
        "sender_name": {
            "ar": "الديوان الوطني للحماية المدنية",
            "fr": "Office National de la Protection Civile",
            "en": "National Office of Civil Protection",
        },
        "contact": "198",
        "web": None,
        "weather_authority": {
            "ar": "المعهد الوطني للرصد الجوي",
            "fr": "Institut National de la Météorologie",
            "en": "National Institute of Meteorology",
        },
        "coastal": True,
        "beach_radius_km": 1.5,
    },
    FIRE_READINESS: readiness.DEFAULT_SETTINGS,
    FORECAST_SOURCES: sources_config.DEFAULT_SETTINGS,
    INCIDENT_SITES: sites.DEFAULT_SETTINGS,
    DATA_SYNC: data_sync.DEFAULT_SETTINGS,
    STAFF_IDLE_MINUTES: STAFF_IDLE_DEFAULT,
    ANNOUNCEMENT: {
        "active": False,
        "tone": "info",
        "text": {"ar": "", "fr": "", "en": ""},
        "surfaces": [],
        "ends_at": None,
    },
}

# Roles allowed to change each key (national scope required). Missing = read-only.
EDITORS: dict[str, frozenset[Role]] = {
    SLA_BANDS: frozenset({Role.CENTRAL_COMMITTEE}),
    SLA_CLAIM_DELAY: frozenset({Role.CENTRAL_COMMITTEE}),
    ANON_QUOTA: frozenset({Role.CENTRAL_COMMITTEE, Role.SECURITY_ADMIN}),
    GEO_MAX_ACCURACY: frozenset({Role.CENTRAL_COMMITTEE}),
    ALERTS_FOUR_EYES: frozenset({Role.SECURITY_ADMIN}),
    CRISIS_COMMITTEE_GATE: frozenset({Role.SYSADMIN}),
    APP_RELEASE: frozenset({Role.SYSADMIN}),
    MODERATION_EXTRA_TERMS: frozenset({Role.SYSADMIN, Role.CONTENT_EDITOR}),
    CONTACT_ACCESS_INFO_DAYS: frozenset({Role.CENTRAL_COMMITTEE}),
    SAFETY_LIVE_MAX_MINUTES: frozenset({Role.SYSADMIN}),
    SAFETY_CHECK_MAX_HOURS: frozenset({Role.SYSADMIN}),
    SAFETY_LOCATION_HISTORY: frozenset({Role.SYSADMIN}),
    CRISIS_SITREP_HOURS: frozenset({Role.SYSADMIN}),
    LEARNING_SCHEDULE: frozenset({Role.SYSADMIN, Role.AI_ADMIN}),
    THRESHOLDS: frozenset({Role.SYSADMIN, Role.CENTRAL_COMMITTEE}),
    MENU_ORDER: frozenset({Role.SYSADMIN}),
    ANNOUNCEMENT: frozenset({Role.SYSADMIN}),
    LICENSE_ISSUERS: frozenset({Role.SYSADMIN}),
    CAMERA_PRICES: frozenset({Role.SYSADMIN}),
    PAYMENT_AUDITORS: frozenset({Role.SYSADMIN}),
    CAP_EXPORT: frozenset({Role.SYSADMIN}),
    FIRE_READINESS: frozenset({Role.SYSADMIN, Role.CENTRAL_COMMITTEE}),
    FORECAST_SOURCES: frozenset({Role.SYSADMIN}),
    INCIDENT_SITES: frozenset({Role.SYSADMIN}),
    DATA_SYNC: frozenset({Role.SYSADMIN}),
    STAFF_IDLE_MINUTES: frozenset({Role.SYSADMIN, Role.SECURITY_ADMIN}),
}
# Keys no one may change in phase 9: enabling them needs a formal approval outside the platform (§7.4).
FORMAL_APPROVAL = frozenset({NOTIFY_REAL_SEND})

VALIDATORS: dict[str, Callable[[Any], Any]] = {
    SLA_BANDS: _model(Bands),
    SLA_CLAIM_DELAY: _model(ClaimDelays),
    ANON_QUOTA: _int_between(1, 100),
    GEO_MAX_ACCURACY: _int_between(50, 20_000),
    ALERTS_FOUR_EYES: _boolean,
    CRISIS_COMMITTEE_GATE: _boolean,
    APP_RELEASE: _model(AppRelease),
    MODERATION_EXTRA_TERMS: _terms,
    CONTACT_ACCESS_INFO_DAYS: _int_between(1, 60),
    SAFETY_LIVE_MAX_MINUTES: _int_between(15, 1440),
    SAFETY_CHECK_MAX_HOURS: _int_between(1, 72),
    SAFETY_LOCATION_HISTORY: _boolean,
    CRISIS_SITREP_HOURS: _sitrep_hours,
    LEARNING_SCHEDULE: _learning_schedule,
    THRESHOLDS: thresholds.validate,
    MENU_ORDER: _model(MenuOrder),
    LICENSE_ISSUERS: _issuers,
    CAMERA_PRICES: _camera_prices,
    PAYMENT_AUDITORS: _roles_among(AUDITOR_CHOICES),
    FIRE_READINESS: readiness.validate_settings,
    FORECAST_SOURCES: sources_config.validate_settings,
    INCIDENT_SITES: sites.validate_settings,
    DATA_SYNC: data_sync.validate_settings,
    STAFF_IDLE_MINUTES: _int_between(*STAFF_IDLE_RANGE),
    ANNOUNCEMENT: lambda v: Announcement.model_validate(v).model_dump(mode="json"),
    CAP_EXPORT: lambda v: CapExport.model_validate(v).model_dump(mode="json"),
}


def validate(key: str, value: Any) -> Any:
    """The normalised value, or ``ValueError`` when it is not acceptable for ``key``."""
    try:
        return VALIDATORS[key](value)
    except ValidationError as exc:
        raise ValueError(str(exc)) from exc
