"""Rules of hospital capacity (OS5, docs/phase-os5/design-os5.md): pure functions, no database.

* The live capacity is entered only inside a crisis axis where «طاقة المستشفيات» is activated; an entry older than
  ``STALE_AFTER`` (13 hours in a health crisis, entered twice a day) is shown as stale and demoted, the hospital is
  reminded ``REMIND_AFTER`` after its last entry.
* The crews' ranking suggests, it never decides: a closed emergency department is left out, a saturated or stale one
  goes down, a hospital with a free bed of the type needed goes up, then the road distance.
* A health crisis watches the occupancy (warning at 70 %, saturation at 85 %) and the oxygen left (warning under three
  days), and suggests transfers between gouvernorats; the Civil Protection decides.
"""

import re
import unicodedata
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Literal

ErStatus = Literal["normal", "saturated", "closed"]
ER_STATUSES: tuple[str, ...] = ("normal", "saturated", "closed")
CATEGORIES: tuple[str, ...] = ("university", "regional", "district", "local", "private", "military", "other")
ORG_ROLES: tuple[str, ...] = ("admin", "editor", "member")
TRANSPORT_KINDS: tuple[str, ...] = ("patient_transfer", "oxygen_escort", "disinfection", "other")
HEALTH_KIND = "health"
# The axis kind whose activation is a health crisis (crisis/domain.py KINDS).
HEALTH_AXIS = "health"

STALE_AFTER = timedelta(hours=6)
REMIND_AFTER = timedelta(hours=4)
HEALTH_STALE_AFTER = timedelta(hours=13)
# The two entries of a health crisis, local time (Africa/Tunis).
HEALTH_ENTRY_HOURS = (8, 20)
OCCUPANCY_WARNING = 0.70
OCCUPANCY_SATURATION = 0.85
OXYGEN_WARNING_DAYS = 3.0
HISTORY_DAYS = 14
ALL_GOUVERNORATS = 24


@dataclass(frozen=True)
class Grant:
    """What a member of a health institution may do (from the activation, or from the role)."""

    card: bool
    capacity: bool
    delete: bool


def grant_of_role(role: str) -> Grant:
    if role == "admin":
        return Grant(True, True, True)
    if role == "editor":
        return Grant(True, True, False)
    return Grant(False, False, False)


def stale_after(health: bool) -> timedelta:
    return HEALTH_STALE_AFTER if health else STALE_AFTER


def is_stale(at: datetime | None, now: datetime, health: bool = False) -> bool:
    return at is None or now - at > stale_after(health)


def due_reminder(since: datetime, now: datetime, last_slot: datetime | None = None) -> bool:
    """A hospital is reminded once its last entry (or the activation) is ``REMIND_AFTER`` old; in a health crisis,
    once an entry hour (08:00, 20:00) passed without an entry. The caller reminds once per missing entry."""
    if last_slot is not None:
        return since < last_slot <= now
    return now - since > REMIND_AFTER


# ---------------------------------------------------------------- the nominative list


_ARABIC_FOLD = str.maketrans({"أ": "ا", "إ": "ا", "آ": "ا", "ة": "ه", "ى": "ي", "ـ": ""})


def fold_name(name: str) -> str:
    text = unicodedata.normalize("NFKC", name).translate(_ARABIC_FOLD).casefold()
    text = re.sub(r"[ً-ْ]", "", text)  # diacritics
    return " ".join(text.split())


def phone_key(phone: str) -> str:
    digits = re.sub(r"\D", "", phone)
    return digits[-8:]


def on_list(entries: Iterable[Mapping[str, object]], full_name: str, phone: str) -> Mapping[str, object] | None:
    """The entry of the list that names the applicant: the same phone (its last eight digits), or the same name."""
    key, name = phone_key(phone), fold_name(full_name)
    for entry in entries:
        entry_phone = phone_key(str(entry.get("phone") or ""))
        if (len(key) >= 8 and entry_phone == key) or (name and fold_name(str(entry.get("name") or "")) == name):
            return entry
    return None


def mask_phone(phone: str | None) -> str | None:
    if not phone:
        return None
    digits = re.sub(r"\D", "", phone)
    return f"•• ••• {digits[-3:]}" if len(digits) >= 3 else "•••"


# ---------------------------------------------------------------- occupancy and suggestions


def occupancy(total: Mapping[str, int], free: Mapping[str, int], keys: Iterable[str] | None = None) -> float | None:
    """Share of the beds taken, over the types that have a total (None when there is none)."""
    wanted = set(keys) if keys is not None else set(total)
    beds = sum(int(total[k]) for k in wanted if k in total and int(total[k]) > 0)
    if beds == 0:
        return None
    left = sum(min(int(free.get(k, 0)), int(total[k])) for k in wanted if k in total and int(total[k]) > 0)
    return round(1 - left / beds, 3)


def occupancy_level(value: float | None) -> Literal["ok", "warning", "saturated", "unknown"]:
    if value is None:
        return "unknown"
    if value >= OCCUPANCY_SATURATION:
        return "saturated"
    if value >= OCCUPANCY_WARNING:
        return "warning"
    return "ok"


def oxygen_days(stock_l: int | None, daily_l: int | None) -> float | None:
    if stock_l is None or not daily_l:
        return None
    return round(stock_l / daily_l, 1)


@dataclass(frozen=True)
class Transfer:
    source: int
    target: int
    source_occupancy: float
    target_occupancy: float


def transfer_suggestions(by_gouvernorat: Mapping[int, float | None]) -> list[Transfer]:
    """Each saturated gouvernorat paired with the least occupied one under the warning line (the room decides)."""
    known = {g: v for g, v in by_gouvernorat.items() if v is not None}
    receivers = sorted((v, g) for g, v in known.items() if v < OCCUPANCY_WARNING)
    out: list[Transfer] = []
    for g, v in sorted(known.items(), key=lambda kv: -kv[1]):
        if v < OCCUPANCY_SATURATION or not receivers:
            continue
        rv, rg = receivers.pop(0)
        out.append(Transfer(g, rg, v, rv))
    return out


# ---------------------------------------------------------------- the crews' ranking


@dataclass(frozen=True)
class Candidate:
    key: str
    road_m: int
    er_status: str | None
    stale: bool
    has_bed: bool | None


def rank(candidates: Sequence[Candidate], in_axis: bool) -> list[Candidate]:
    """«الأنسب»: outside an activated axis, the road distance only (the card stays shown); inside, a closed emergency
    department is left out, a saturated or stale one goes down, a free bed of the type needed goes up."""
    if not in_axis:
        return sorted(candidates, key=lambda c: c.road_m)
    kept = [c for c in candidates if c.er_status != "closed"]
    return sorted(
        kept,
        key=lambda c: (c.er_status == "saturated" or c.stale, c.has_bed is False, c.road_m),
    )
