"""Daily fire readiness level (OS13, docs/phase-os13/design-os13.md; Yamen 2026-11-15): pure functions, no I/O.

Each forest zone (a délégation holding at least 5 km² of forest) gets a level from 1 to 5 for today, tomorrow and the
day after, from the FWI of the grid points that cover it compared with their own history in the same month (idea of
bcgov/wps, Apache 2.0):

* below the 50th percentile 1 «عادي», then 2 «يقظة» (P50), 3 «تأهب» (P75), 4 «تأهب مرتفع» (P90), 5 «تأهب أقصى» (P97);
* a day whose danger is low or moderate in absolute terms (FWI < 11.2, EFFIS) never goes above 2, however unusual it
  is for its month (a mild dry day in November moves no team);
* a point without history falls back on the EFFIS class of the day (low 1 … extreme 5), and says so;
* a zone takes the highest level of its points (a fire starts in one place).

The level is a proposal, never an order: the head of the room or the regional director accepts, edits or refuses it.
The actions each level calls (towers, patrols, pre-positioned teams, burning ban, shift, citizens, neighbours) are a
national table of the settings; the table shipped here is a proposal [SIM] until the Office sends its own.
"""

import math
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, time
from itertools import pairwise
from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field

from app.modules.weather.fwi import DANGER_RANK, FireDanger

LEVELS = (1, 2, 3, 4, 5)
PERCENTILES = (50, 75, 90, 97)
# EFFIS: below it the danger is low or moderate.
LOW_FWI = 11.2
LOW_CAP = 2
DAYS_AHEAD = 3
# A délégation with this much forest (km², OSM forest layer) is a zone (38 délégations, migration 0115).
MIN_FOREST_KM2 = 5.0
# Grid points within this distance of a zone's boundary cover it (the grid step is 0.25°, about 28 km).
COVER_M = 12_000
# The levels that reach the decision engine (priority of a fire report) and may call a preventive crisis axis.
ENGINE_FROM = 4
AXIS_LEVEL = 5
AXIS_MIN_ZONES = 2

Why = Literal["percentile", "low_cap", "effis"]
Decision = Literal["accept", "edit", "refuse"]
STATUSES = ("pending", "accepted", "edited", "refused")
DECIDED = frozenset({"accepted", "edited"})


def percentiles(values: Sequence[float]) -> dict[int, float]:
    """The 50th, 75th, 90th and 97th percentiles (linear interpolation between the closest ranks)."""
    s = sorted(values)
    if not s:
        raise ValueError("no values")
    out: dict[int, float] = {}
    for p in PERCENTILES:
        k = (len(s) - 1) * p / 100
        lo, hi = math.floor(k), math.ceil(k)
        out[p] = round(s[lo] + (s[hi] - s[lo]) * (k - lo), 2)
    return out


@dataclass(frozen=True, slots=True)
class PointLevel:
    level: int
    why: Why
    # The share of the month's days of history at or below this FWI (None without history).
    rank: int | None


def level_of(fwi_value: float, pct: dict[int, float] | None, danger: str | None = None) -> PointLevel:
    """The level of one point on one day, and why."""
    if pct is None:
        cls = FireDanger(danger) if danger else None
        if cls is None:
            from app.modules.weather.fwi import danger_class

            cls = danger_class(fwi_value)
        return PointLevel(DANGER_RANK[cls] + 1, "effis", None)
    rank = 1 + sum(fwi_value >= pct[p] for p in PERCENTILES)
    if fwi_value < LOW_FWI and rank > LOW_CAP:
        return PointLevel(LOW_CAP, "low_cap", _share(fwi_value, pct))
    return PointLevel(rank, "percentile", _share(fwi_value, pct))


def _share(v: float, pct: dict[int, float]) -> int:
    """A rough «higher than N % of the days» from the four percentiles (shown to the person who decides)."""
    marks = [(0.0, 0), (pct[50], 50), (pct[75], 75), (pct[90], 90), (pct[97], 97)]
    if v >= pct[97]:
        return 97 if v == pct[97] else 98
    for (x0, s0), (x1, s1) in pairwise(marks):
        if v < x1:
            return round(s0 + (s1 - s0) * (v - x0) / (x1 - x0)) if x1 > x0 else s0
    return 97


def zone_level(points: Iterable[PointLevel]) -> PointLevel | None:
    """The highest of the points (ties: the one with history)."""
    best: PointLevel | None = None
    for p in points:
        if best is None or (p.level, p.why != "effis") > (best.level, best.why != "effis"):
            best = p
    return best


def in_season(day: date, start_month: int, end_month: int) -> bool:
    """June to October by default; a season may also run over the new year (November to February)."""
    if start_month <= end_month:
        return start_month <= day.month <= end_month
    return day.month >= start_month or day.month <= end_month


def changed(old: Sequence[dict[str, Any]], new: Sequence[dict[str, Any]]) -> bool:
    """A new forecast changes the level of a zone on one of the three days."""
    before = {z["delegation_id"]: z["levels"] for z in old}
    return any(before.get(z["delegation_id"]) != z["levels"] for z in new)


def axis_suggested(zones: Sequence[dict[str, Any]], levels: dict[int, int] | None = None) -> bool:
    """Two zones or more at the top level today and tomorrow: a preventive crisis axis is worth opening."""
    count = 0
    for z in zones:
        today = (levels or {}).get(z["delegation_id"], z["levels"][0])
        if today >= AXIS_LEVEL and z["levels"][1] >= AXIS_LEVEL:
            count += 1
    return count >= AXIS_MIN_ZONES


# ---------------------------------------------------------------- the table of actions (national setting)

ACTION_KEYS = ("towers", "patrols", "teams", "burning", "shift", "citizens", "neighbours")
# The schedule activity each line of the table becomes when a proposal is accepted (sched.item.activity).
ACTION_ACTIVITY = {
    "towers": "readiness_check",
    "patrols": "patrol",
    "teams": "duty",
    "burning": "other",
    "shift": "duty",
    "citizens": "awareness",
    "neighbours": "other",
}
ACTION_HOURS: dict[str, tuple[time, time] | None] = {
    "towers": None,
    "patrols": (time(12), time(20)),
    "teams": (time(11), time(20)),
    "burning": None,
    "shift": None,
    "citizens": None,
    "neighbours": None,
}
NONE = "-"


class Texts(BaseModel):
    model_config = ConfigDict(extra="forbid")
    ar: str = Field(min_length=1, max_length=200)
    fr: str = Field(min_length=1, max_length=200)
    en: str = Field(min_length=1, max_length=200)


class LevelActions(BaseModel):
    model_config = ConfigDict(extra="forbid")
    towers: Texts
    patrols: Texts
    teams: Texts
    burning: Texts
    shift: Texts
    citizens: Texts
    neighbours: Texts


class Settings(BaseModel):
    """The national setting ``fire.readiness``: the season, the hours and the table of actions per level."""

    model_config = ConfigDict(extra="forbid")
    season_start_month: int = Field(ge=1, le=12)
    season_end_month: int = Field(ge=1, le=12)
    compute_after: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    remind_at: str = Field(pattern=r"^([01]\d|2[0-3]):[0-5]\d$")
    # True while the table is the proposal of the e-Himaya team, not the Office's own ([SIM] on every screen).
    actions_simulated: bool
    actions: dict[str, LevelActions]

    def check(self) -> "Settings":
        if sorted(self.actions) != [str(n) for n in LEVELS]:
            raise ValueError("actions_for_levels_1_to_5")
        return self


def _t(ar: str, fr: str, en: str) -> dict[str, str]:
    return {"ar": ar, "fr": fr, "en": en}


_D = _t(NONE, NONE, NONE)
DEFAULT_ACTIONS: dict[str, dict[str, dict[str, str]]] = {
    "1": {
        "towers": _t("البرمجة العادية", "Programme habituel", "Usual programme"),
        "patrols": _D,
        "teams": _D,
        "burning": _D,
        "shift": _t("عادية", "Normale", "Normal"),
        "citizens": _D,
        "neighbours": _D,
    },
    "2": {
        "towers": _t("11:00-19:00", "11:00-19:00", "11:00-19:00"),
        "patrols": _t("دورية مسائية", "Une patrouille le soir", "One evening patrol"),
        "teams": _D,
        "burning": _t("تذكير بمنع الحرق", "Rappel de l'interdiction de brûlage", "Reminder of the burning ban"),
        "shift": _t("عادية", "Normale", "Normal"),
        "citizens": _D,
        "neighbours": _D,
    },
    "3": {
        "towers": _t("10:00-20:00", "10:00-20:00", "10:00-20:00"),
        "patrols": _t("دوريتان", "Deux patrouilles", "Two patrols"),
        "teams": _t("فريق لكل منطقة 12:00-20:00", "Une équipe par zone 12:00-20:00", "One team per zone 12:00-20:00"),
        "burning": _t("طلب منع الحرق إلى الغابات", "Demande d'interdiction aux forêts", "Ban request to the forests"),
        "shift": _t("عون إضافي في القاعة", "Un agent de plus en salle", "One more agent in the room"),
        "citizens": _t("نصائح عامة", "Conseils généraux", "General advice"),
        "neighbours": _D,
    },
    "4": {
        "towers": _t("08:00-22:00", "08:00-22:00", "08:00-22:00"),
        "patrols": _t("دوريات متواصلة على المسالك", "Patrouilles continues sur les pistes", "Continuous track patrols"),
        "teams": _t("فريقان + شاحنة كبيرة", "Deux équipes + un gros camion", "Two teams + a heavy truck"),
        "burning": _t("طلب منع إلى الوالي", "Demande d'interdiction au gouverneur", "Ban request to the governor"),
        "shift": _t("تأجيل الإجازات الاختيارية", "Report des congés facultatifs", "Optional leave postponed"),
        "citizens": _t("تنبيه جغرافي مقترح", "Alerte géographique proposée", "Geographic alert proposed"),
        "neighbours": _t("إعلام الولايات المجاورة", "Information des gouvernorats voisins", "Neighbours informed"),
    },
    "5": {
        "towers": _t("على مدار الساعة", "24 h sur 24", "Round the clock"),
        "patrols": _t("متواصلة + طائرة مسيّرة", "Continues + drone", "Continuous + drone"),
        "teams": _t("3 فرق + رتل + نقطة ماء", "3 équipes + colonne + point d'eau", "3 teams + column + water point"),
        "burning": _t("منع شامل (قرار ولائي)", "Interdiction totale (arrêté)", "Full ban (governor's order)"),
        "shift": _t("مناوبة معززة كاملة", "Permanence renforcée complète", "Fully reinforced shift"),
        "citizens": _t("تنبيه جغرافي عاجل", "Alerte géographique urgente", "Urgent geographic alert"),
        "neighbours": _t(
            "فريق على أهبة + الوسائل الجوية", "Équipe en alerte + moyens aériens", "Team on standby + air means"
        ),
    },
}
DEFAULT_SETTINGS: dict[str, Any] = {
    "season_start_month": 6,
    "season_end_month": 10,
    "compute_after": "06:30",
    "remind_at": "09:00",
    "actions_simulated": True,
    "actions": DEFAULT_ACTIONS,
}


def validate_settings(value: Any) -> dict[str, Any]:
    return Settings.model_validate(value).check().model_dump()


def clock(value: str) -> time:
    hours, minutes = value.split(":")
    return time(int(hours), int(minutes))


@dataclass(frozen=True, slots=True)
class Line:
    key: str
    activity: str
    title: str
    starts_at: time | None
    ends_at: time | None


def schedule_lines(level: int, actions: dict[str, Any], zones: Sequence[str], lang: str = "ar") -> list[Line]:
    """The activities an accepted level adds to the day's programme: one per line of the table that asks something."""
    row = actions[str(level)]
    places = "، ".join(zones) if lang == "ar" else ", ".join(zones)
    label = {"ar": "تأهب الحرائق {n}", "fr": "Préparation feux {n}", "en": "Fire readiness {n}"}[lang].format(n=level)
    names = {
        "ar": {
            "towers": "الأبراج",
            "patrols": "الدوريات",
            "teams": "فرق مسبقة التمركز",
            "burning": "منع الحرق والأشغال",
            "shift": "المناوبة",
            "citizens": "تنبيه المواطنين",
            "neighbours": "سند الولايات المجاورة",
        },
        "fr": {
            "towers": "Tours",
            "patrols": "Patrouilles",
            "teams": "Équipes prépositionnées",
            "burning": "Brûlage et travaux",
            "shift": "Permanence",
            "citizens": "Alerte des citoyens",
            "neighbours": "Renfort des voisins",
        },
        "en": {
            "towers": "Towers",
            "patrols": "Patrols",
            "teams": "Pre-positioned teams",
            "burning": "Burning and works",
            "shift": "Shift",
            "citizens": "Citizens' alert",
            "neighbours": "Neighbours' support",
        },
    }[lang]
    out: list[Line] = []
    for key in ACTION_KEYS:
        what = row[key][lang]
        if what.strip() in {NONE, ""} or (level == 1 and key in {"towers", "shift"}):
            continue
        hours = ACTION_HOURS[key]
        where = f" · {places}" if key in {"patrols", "teams", "citizens"} and places else ""
        out.append(
            Line(
                key=key,
                activity=ACTION_ACTIVITY[key],
                title=f"[{label}] {names[key]}: {what}{where}"[:300],
                starts_at=hours[0] if hours else None,
                ends_at=hours[1] if hours else None,
            )
        )
    return out
