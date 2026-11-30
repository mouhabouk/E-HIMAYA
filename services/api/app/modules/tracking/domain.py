"""OS11 rules (Yamen 2026-11-17/18, additions/31-traccar): what is read from Traccar, how a device finds its vehicle,
and which position the map shows.

* Two transfer modes, chosen by the system administrator (Yamen 2026-11-18: «أترك عملية الدفع والسحب وانا أختار»):
  pull (the default), e-Himaya reads ``/api/positions`` every ``poll_s`` seconds with a read-only token; push, Traccar
  posts each position to ``/api/v1/tracking/traccar/positions`` (``forward.url`` with ``forward.json``) with the
  shared secret in ``forward.header``. In both modes the devices and groups are read with the token, and e-Himaya
  never writes to Traccar.
* A device's ``name`` is the Office's internal number of the vehicle (``ops.resource.code``): an exact and unique match
  links them by itself, the administrator corrects or ignores a device.
* A Traccar group is a gouvernorat or a central department: it is matched to a gouvernorat by name, the administrator
  corrects it.
* Only the agreed fields are kept (place, speed, time, motion, engine, odometer, voltage, accuracy); the SIM, the
  device's phone, its IP, operator and cells are dropped.
* Times are UTC, speeds in knots (Traccar's own unit).
"""

import hashlib
import hmac
import math
import re
import unicodedata
from dataclasses import dataclass
from datetime import datetime, timedelta
from typing import Any

from app.core.security import Role

KNOT_KMH = 1.852
# Teltonika: the vehicle's own odometer from the CAN bus (AVL 87, metres), then the device's virtual odometer
# (``odometer``, metres), then what Traccar sums (``totalDistance``, metres).
ODOMETER_KEYS = (("io87", "can"), ("odometer", "device"), ("totalDistance", "traccar"))

#: Who reads the devices tab and the link's health; who changes the link (national) and the device matching.
READ_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER, Role.OPS_MANAGER, Role.INSPECTOR_GENERAL)
LINK_ROLES = (Role.SYSADMIN,)
MATCH_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER)
#: Who opens the vehicle card on the map (the same roles as the vehicles layer, map.vehicles).
CARD_ROLES = (Role.INSPECTOR_GENERAL, Role.OPS_MANAGER, Role.FIELD_COMMANDER, Role.OPERATOR, Role.MAINTENANCE_OFFICER)

#: Package B: who reads the odometer board, the oil changes, the fuel and the costs (the room, the maintenance
#: department, the inspector general); who records an oil change; who issues and uses fuel vouchers; who sets the oil
#: plans, the fuel norms and the price (national); who corrects a tracker's odometer (national).
FLEET_READ_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER, Role.OPS_MANAGER, Role.OPERATOR, Role.INSPECTOR_GENERAL)
OIL_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER, Role.OPS_MANAGER, Role.OPERATOR)
VOUCHER_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER, Role.OPS_MANAGER)
SETTINGS_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER)
# The maintenance department's role is lent by the button's grant only (migration 0138 hides it from the role).
ODO_FIX_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER)

MODES = ("pull", "push")
#: The header Traccar sends in push mode (``forward.header`` = ``Authorization: Bearer <secret>``).
PUSH_SECRET_BYTES = 32
PUSH_MAX_BODY = 64 * 1024

PATH_MAX_HOURS = 48
PATH_MAX_POINTS = 3000
RETENTION_DAYS = 90


@dataclass(frozen=True)
class Reading:
    device_id: int
    at: datetime
    lat: float
    lon: float
    kmh: int
    course: int | None
    motion: bool | None
    ignition: bool | None
    odometer_km: float | None
    odometer_source: str | None
    power_v: float | None
    sat: int | None
    hdop: float | None
    valid: bool


def _num(value: Any) -> float | None:
    if isinstance(value, bool) or value is None:
        return None
    try:
        return float(value)
    except (TypeError, ValueError):
        return None


def parse_time(value: str) -> datetime:
    return datetime.fromisoformat(value.replace("Z", "+00:00"))


def odometer(attributes: dict[str, Any]) -> tuple[float | None, str | None]:
    for key, source in ODOMETER_KEYS:
        metres = _num(attributes.get(key))
        if metres is not None and metres > 0:
            return round(metres / 1000, 1), source
    return None, None


def reading(position: dict[str, Any]) -> Reading:
    """A Traccar position reduced to the agreed fields."""
    attrs = position.get("attributes") or {}
    km, source = odometer(attrs)
    ignition = attrs.get("ignition")
    motion = attrs.get("motion")
    sat = _num(attrs.get("sat"))
    course = _num(position.get("course"))
    return Reading(
        device_id=int(position["deviceId"]),
        at=parse_time(position["fixTime"]),
        lat=float(position["latitude"]),
        lon=float(position["longitude"]),
        kmh=round((_num(position.get("speed")) or 0.0) * KNOT_KMH),
        course=round(course) if course is not None else None,
        motion=motion if isinstance(motion, bool) else None,
        ignition=ignition if isinstance(ignition, bool) else None,
        odometer_km=km,
        odometer_source=source,
        power_v=_num(attrs.get("power")),
        sat=round(sat) if sat is not None else None,
        hdop=_num(attrs.get("hdop")),
        valid=bool(position.get("valid", True)),
    )


def secret_hash(secret: str) -> str:
    return hashlib.sha256(secret.encode()).hexdigest()


def push_secret_ok(stored_hash: str | None, authorization: str | None) -> bool:
    """The bearer secret Traccar presents, compared in constant time with the stored hash."""
    if not stored_hash or not authorization:
        return False
    scheme, _, value = authorization.strip().partition(" ")
    if scheme.lower() != "bearer" or not value.strip():
        return False
    return hmac.compare_digest(secret_hash(value.strip()), stored_hash)


def moving(r: Reading) -> bool:
    """The vehicle is moving or its engine runs: only then is a silent tracker a concern (a parked Teltonika reports
    every ten minutes or so)."""
    return bool(r.motion or r.ignition or r.kmh >= 5)


# ---------------------------------------------------------------- matching by name


def norm(text: str) -> str:
    s = unicodedata.normalize("NFKD", text.strip().lower())
    s = "".join(c for c in s if not unicodedata.combining(c))
    s = s.replace("أ", "ا").replace("إ", "ا").replace("آ", "ا").replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[\s\-_.]+", "", s)


def code_key(text: str | None) -> str | None:
    """The internal number as both sides write it: «51 260», «51-260» and «51260» are the same vehicle."""
    if not text:
        return None
    key = norm(text)
    return key or None


def match_gouvernorat(group_name: str, names: dict[int, tuple[str, ...]]) -> int | None:
    """The gouvernorat a Traccar group stands for, when its name holds exactly one gouvernorat's name."""
    g = norm(group_name)
    found = {code for code, ns in names.items() if any(n and norm(n) in g for n in ns)}
    return found.pop() if len(found) == 1 else None


# ---------------------------------------------------------------- stops outside the stations (Yamen 2026-11-30)

#: Who reads the stops, their summary, the map layer and the excluded sites (never the field agents: GPS data stays
#: with the room, the maintenance department and the inspector general).
STOP_READ_ROLES = FLEET_READ_ROLES
#: Who reviews a stop (an intervention recorded afterwards, or not an intervention and why).
STOP_REVIEW_ROLES = (Role.SYSADMIN, Role.OPS_MANAGER, Role.OPERATOR, Role.MAINTENANCE_OFFICER)
#: Who adds, corrects and archives an excluded site of the gouvernorat.
STOP_SITE_ROLES = (Role.SYSADMIN, Role.OPS_MANAGER, Role.MAINTENANCE_OFFICER)
#: Who sets the thresholds and reads a period again from Traccar (national).
STOP_SETTINGS_ROLES = (Role.SYSADMIN, Role.MAINTENANCE_OFFICER)

STOP_CLASSES = ("probable", "long")
STOP_STATES = ("open", "recorded", "intervention", "not_intervention")
#: A reviewed stop is closed for every surface (قاعدة الغلق).
STOP_REVIEWED = ("intervention", "not_intervention")
STOP_REASONS = ("refuel", "workshop", "meal", "admin", "training", "traffic", "other")
SITE_KINDS = ("workshop", "lodging", "advanced_post", "fuel_station", "admin", "other")
#: A gap longer than this between two fixes ends a stop at the last fix inside it (the tracker was off or silent).
STOP_GAP_MINUTES = 30
#: The decision window looks this far back for stops still to verify.
STOP_WINDOW_DAYS = 7
#: How far back a scan may go (Traccar keeps 90 days) and how long a period one scan reads.
STOP_SCAN_MAX_DAYS = 31


@dataclass(frozen=True)
class StopFound:
    started_at: datetime
    ended_at: datetime
    lat: float
    lon: float
    site_m: int | None
    klass: str

    @property
    def minutes(self) -> int:
        return round((self.ended_at - self.started_at).total_seconds() / 60)


def dist_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    r = 6_371_000.0
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dp, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dp / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * r * math.asin(math.sqrt(a))


def find_stops(
    points: list[tuple[datetime, float, float]],
    sites: list[tuple[float, float, int]],
    *,
    min_minutes: int,
    radius_m: int,
    long_hours: int,
) -> list[StopFound]:
    """The stops of a path (the method of the Sfax fuel workbook, additions/gasoil-app): from each fix, the fixes that
    follow within ``radius_m`` of it make one stay; it ends at the next fix when that one comes soon after (the vehicle
    left in between), else at the last fix inside. A stay of ``min_minutes`` or more is a stop when it is farther than
    its radius from every site (``sites``: lat, lon, radius in metres: the units and the excluded sites). Up to
    ``long_hours`` it is a probable intervention, beyond a long stop to check."""
    pts = sorted(points)
    out: list[StopFound] = []
    gap = timedelta(minutes=STOP_GAP_MINUTES)
    i = 0
    while i < len(pts):
        t0, la0, lo0 = pts[i]
        j = i
        while j + 1 < len(pts) and dist_m(la0, lo0, pts[j + 1][1], pts[j + 1][2]) <= radius_m:
            j += 1
        t1 = pts[j][0]
        if j + 1 < len(pts) and pts[j + 1][0] - pts[j][0] < gap:
            t1 = pts[j + 1][0]
        if t1 - t0 >= timedelta(minutes=min_minutes):
            near = min((dist_m(la0, lo0, s[0], s[1]) - s[2] for s in sites), default=None)
            if near is None or near > 0:
                nearest = min((dist_m(la0, lo0, s[0], s[1]) for s in sites), default=None)
                klass = "probable" if t1 - t0 <= timedelta(hours=long_hours) else "long"
                site_m = round(nearest) if nearest is not None else None
                out.append(StopFound(t0, t1, round(la0, 6), round(lo0, 6), site_m, klass))
        i = j + 1
    return out
