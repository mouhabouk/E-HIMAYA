"""Rules of the sensors (L5b, docs/phase-l/design-l5.md §3.1), free of the database.

A reading is signed by its sensor with HMAC-SHA256 over ``"<sensor>|<at>|<value>"``, the three strings exactly as
sent (``at`` in ISO 8601 with its offset, ``value`` a decimal such as ``"12.5"``), in lower-case hex. Signing the
strings, not a parsed number, keeps the check identical whatever language the sensor's firmware is written in.
"""

import hashlib
import hmac
import math
import re
import secrets
from datetime import datetime, timedelta
from enum import StrEnum
from typing import Literal

KEY_CONTEXT = "sensor.device.key"
KEY_BYTES = 32
# A reading dated this far ahead of the server's clock is refused (a clock gone astray).
CLOCK_SKEW = timedelta(minutes=10)
# A reading kept by the gateway while the system was unreachable still counts when it arrives, up to this age. It
# fills the history but never raises a suggestion (only a reading within CLOCK_SKEW of now does); an old reading sent
# twice is a replay of the same (sensor, at).
MAX_AGE = timedelta(hours=48)
MAX_BATCH = 500
_VALUE = re.compile(r"^-?\d{1,7}(\.\d{1,4})?$")
_SIG = re.compile(r"^[0-9a-f]{64}$")


class Kind(StrEnum):
    RAIN_1H = "rain_1h"
    WATER_LEVEL = "water_level"
    TEMPERATURE = "temperature"
    # Report 19 (ب5): the forest sensors: air humidity, wind gust, smoke (carbon monoxide) and fuel moisture.
    HUMIDITY = "humidity"
    WIND = "wind"
    SMOKE = "smoke"
    FUEL_MOISTURE = "fuel_moisture"


Level = Literal["normal", "watch", "alarm"]
State = Literal["normal", "watch", "alarm", "silent", "disabled"]

UNITS: dict[Kind, str] = {
    Kind.RAIN_1H: "mm",
    Kind.WATER_LEVEL: "m",
    Kind.TEMPERATURE: "°C",
    Kind.HUMIDITY: "%",
    Kind.WIND: "km/h",
    Kind.SMOKE: "ppm",
    Kind.FUEL_MOISTURE: "%",
}
# The plausible range of a reading; anything outside is a fault, not an alarm.
RANGES: dict[Kind, tuple[float, float]] = {
    Kind.RAIN_1H: (0.0, 300.0),
    Kind.WATER_LEVEL: (-10.0, 100.0),
    Kind.TEMPERATURE: (-30.0, 60.0),
    Kind.HUMIDITY: (0.0, 100.0),
    Kind.WIND: (0.0, 250.0),
    Kind.SMOKE: (0.0, 1000.0),
    Kind.FUEL_MOISTURE: (0.0, 100.0),
}
#: The kinds whose danger grows as the value falls (dry air, dry fuel): their alarm threshold is below the watch one.
FALLING: frozenset[Kind] = frozenset({Kind.HUMIDITY, Kind.FUEL_MOISTURE})
METRICS: dict[Kind, str] = {
    Kind.RAIN_1H: "sensor_rain_1h",
    Kind.WATER_LEVEL: "sensor_water_level",
    Kind.TEMPERATURE: "sensor_temperature",
    Kind.HUMIDITY: "sensor_humidity",
    Kind.WIND: "sensor_wind",
    Kind.SMOKE: "sensor_smoke",
    Kind.FUEL_MOISTURE: "sensor_fuel_moisture",
}
HAZARDS: dict[Kind, str] = {
    Kind.RAIN_1H: "heavy_rain",
    Kind.WATER_LEVEL: "flood",
    Kind.TEMPERATURE: "heat_wave",
    Kind.HUMIDITY: "forest_fire",
    Kind.WIND: "wind",
    Kind.SMOKE: "forest_fire",
    Kind.FUEL_MOISTURE: "forest_fire",
}
#: Report 19 (ب5): in a forest zone, heat and wind are a fire danger first.
FOREST_HAZARDS: dict[Kind, str] = {Kind.TEMPERATURE: "forest_fire", Kind.WIND: "forest_fire"}


def hazard_of(kind: Kind, in_forest: bool) -> str:
    """The hazard a sensor's alarm suggests, by its kind and its place (a forest zone or not)."""
    return FOREST_HAZARDS.get(kind, HAZARDS[kind]) if in_forest else HAZARDS[kind]


def thresholds_ordered(kind: Kind, watch: float, alarm: float) -> bool:
    """The alarm is beyond the watch: above it, or below it for a falling kind (humidity, fuel moisture)."""
    return alarm <= watch if kind in FALLING else alarm >= watch


SEVERITY: dict[str, str] = {"watch": "medium", "alarm": "high"}
_RANK: dict[str, int] = {"normal": 0, "watch": 1, "alarm": 2}


def new_key() -> str:
    return secrets.token_hex(KEY_BYTES)


def message(sensor: str, at: str, value: str) -> bytes:
    return f"{sensor}|{at}|{value}".encode()


def sign(key: str, sensor: str, at: str, value: str) -> str:
    return hmac.new(bytes.fromhex(key), message(sensor, at, value), hashlib.sha256).hexdigest()


def signature_valid(key: str, sensor: str, at: str, value: str, signature: str) -> bool:
    if not _SIG.match(signature):
        return False
    return hmac.compare_digest(sign(key, sensor, at, value), signature)


def parse_value(raw: str, kind: Kind) -> float | None:
    """The reading as a number, or None when it is not a plain decimal in the sensor's plausible range."""
    if not _VALUE.match(raw):
        return None
    value = float(raw)
    low, high = RANGES[kind]
    return value if math.isfinite(value) and low <= value <= high else None


def parse_at(raw: str, now: datetime, max_age: timedelta = MAX_AGE) -> datetime | None:
    """The reading's time, or None when it has no offset, is ahead of the server's clock or older than max_age."""
    if len(raw) > 40:
        return None
    try:
        at = datetime.fromisoformat(raw)
    except ValueError:
        return None
    if at.tzinfo is None or at - now > CLOCK_SKEW or now - at > max_age:
        return None
    return at


def is_fresh(at: datetime, now: datetime) -> bool:
    """A reading recent enough to raise a suggestion (a late one, delivered after an outage, only fills the history)."""
    return abs(at - now) <= CLOCK_SKEW


def level_of(value: float, watch: float, alarm: float, kind: Kind | None = None) -> Level:
    if kind in FALLING:
        # Dry air or dry fuel: the lower, the worse.
        return "alarm" if value <= alarm else "watch" if value <= watch else "normal"
    if value >= alarm:
        return "alarm"
    if value >= watch:
        return "watch"
    return "normal"


def rises(before: str, after: str) -> bool:
    return _RANK[after] > _RANK[before]


def state_of(*, enabled: bool, level: str, last_at: datetime | None, silent_after_min: int, now: datetime) -> State:
    """What the room sees: a sensor that sent nothing for its silence delay is "silent", whatever its last level."""
    if not enabled:
        return "disabled"
    if last_at is None or now - last_at > timedelta(minutes=silent_after_min):
        return "silent"
    return level  # type: ignore[return-value]
