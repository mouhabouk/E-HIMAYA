"""The rules of shift swaps, open shifts and attendance, OS4 (Yamen 2026-11-16; docs/phase-os4/design-os4.md).

Pure functions, from the isolated prototype the owner approved (additions/27-shift-swaps/prototype/rules.py): who may
take a post, who may ask to give one away, who an open shift is proposed to, and the state of a post at the start of
its duty. Nothing here touches the database. The values of ``Rules`` are [SIM] until the Office sends its own.
"""

import hashlib
import hmac
import math
from dataclasses import dataclass, field
from datetime import date, datetime, time, timedelta

from app.modules.schedule.domain import TUNIS

POSTS = ("leader", "driver", "medic", "firefighter", "diver", "operator", "other")
APPROVALS = ("room_chief", "auto")
CHECKIN_METHODS = ("code", "place", "code_or_place")
# A duty without an end time lasts a day, from its start (08:00 without a start time).
DEFAULT_START = time(8)
DEFAULT_LENGTH = timedelta(hours=24)
# A swap or an open shift is decided before the duty starts; a live request past its start is expired.
LIVE = frozenset({"asked", "accepted", "open"})


@dataclass(frozen=True)
class Rules:
    approval: str = "room_chief"
    min_rest_h: int = 24
    max_swaps_month: int = 2
    notice_h: int = 12
    volunteers_fill: bool = False
    widen_after_min: int = 30
    checkin_method: str = "code_or_place"
    checkin_radius_m: int = 200
    late_after_min: int = 15
    absent_after_min: int = 60

    def as_dict(self) -> dict[str, object]:
        return {k: getattr(self, k) for k in self.__dataclass_fields__}


@dataclass(frozen=True)
class Duty:
    """A duty of the named crew, its hours in UTC."""

    id: object
    start: datetime
    end: datetime


@dataclass
class Candidate:
    id: object
    # speciality -> certificate expiry (None: no expiry)
    skills: dict[str, date | None] = field(default_factory=dict)
    absences: list[tuple[date, date]] = field(default_factory=list)
    duties: list[Duty] = field(default_factory=list)
    volunteer: bool = False
    available: bool = True


def window(on: date, starts: time | None, ends: time | None) -> tuple[datetime, datetime]:
    """The hours of a duty activity: from its start to its end, a day long without an end."""
    start = datetime.combine(on, starts or DEFAULT_START, TUNIS)
    end = datetime.combine(on, ends, TUNIS) if ends and starts and ends > starts else start + DEFAULT_LENGTH
    return start, end


def certified(c: Candidate, skill: str | None, on: date) -> str | None:
    if skill is None:
        return None
    if skill not in c.skills:
        return "speciality_missing"
    expires = c.skills[skill]
    if expires is not None and expires < on:
        return "certificate_expired"
    return None


def rest(c: Candidate, duty: Duty, rules: Rules) -> str | None:
    """Another duty overlaps this one, or leaves less than ``min_rest_h`` before or after it."""
    gap = timedelta(hours=rules.min_rest_h)
    for d in c.duties:
        if d.id == duty.id:
            continue
        if d.start < duty.end and duty.start < d.end:
            return "same_time"
        if d.start < duty.end + gap and duty.start < d.end + gap:
            return "rest_too_short"
    return None


def absent(c: Candidate, on: date) -> str | None:
    return "on_leave" if any(a <= on <= b for a, b in c.absences) else None


def can_take(c: Candidate, duty: Duty, skill: str | None, rules: Rules, *, open_shift: bool = False) -> list[str]:
    """Why ``c`` may not take the post (empty: eligible)."""
    why = []
    if c.volunteer and not (open_shift and rules.volunteers_fill):
        why.append("volunteers_closed")
    if not c.available:
        why.append("unavailable")
    on = duty.start.astimezone(TUNIS).date()
    for reason in (certified(c, skill, on), rest(c, duty, rules), absent(c, on)):
        if reason:
            why.append(reason)
    return why


def can_ask(duty: Duty, now: datetime, given_this_month: int, rules: Rules) -> list[str]:
    """Why an agent may not ask to give the duty away (empty: may)."""
    why = []
    if duty.start <= now:
        why.append("duty_started")
    elif duty.start - now < timedelta(hours=rules.notice_h):
        why.append("notice_too_short")
    if given_this_month >= rules.max_swaps_month:
        why.append("monthly_cap")
    return why


def ranked(
    signups: list[tuple[object, datetime, Candidate]], duty: Duty, skill: str | None, rules: Rules
) -> tuple[object | None, list[tuple[object, datetime, list[str]]]]:
    """Open shift: every signup with its reasons, staff before volunteers then in order of arrival; the first one
    without a reason is the one proposed to the approver."""
    rows: list[tuple[object, datetime, list[str]]] = []
    for agent_id, at, c in sorted(signups, key=lambda s: (s[2].volunteer, s[1])):
        rows.append((agent_id, at, can_take(c, duty, skill, rules, open_shift=True)))
    proposed = next((agent_id for agent_id, _, why in rows if not why), None)
    return proposed, rows


def checkin_state(start: datetime, checked_at: datetime | None, now: datetime, rules: Rules) -> str:
    """present / late_in (confirmed after the grace) / upcoming / pending / late (not confirmed after the grace) /
    absent (not confirmed after ``absent_after_min``)."""
    if checked_at is not None:
        return "late_in" if checked_at > start + timedelta(minutes=rules.late_after_min) else "present"
    if now < start:
        return "upcoming"
    if now > start + timedelta(minutes=rules.absent_after_min):
        return "absent"
    if now > start + timedelta(minutes=rules.late_after_min):
        return "late"
    return "pending"


# The check-in opens an hour before the duty and closes at its end.
CHECKIN_OPENS = timedelta(hours=1)


def checkin_open(start: datetime, end: datetime, now: datetime) -> bool:
    return start - CHECKIN_OPENS <= now < end


def station_code(secret: bytes, unit_id: object, on: date) -> str:
    """The station's code of the day, printed on its poster: six letters and digits without look-alikes."""
    digest = hmac.new(secret, f"os4:{unit_id}:{on.isoformat()}".encode(), hashlib.sha256).digest()
    alphabet = "ACDEFGHJKLMNPQRTUVWXY3479"
    n = int.from_bytes(digest[:8], "big")
    out = []
    for _ in range(6):
        n, r = divmod(n, len(alphabet))
        out.append(alphabet[r])
    return "".join(out)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> int:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return round(2 * r * math.asin(math.sqrt(a)))
