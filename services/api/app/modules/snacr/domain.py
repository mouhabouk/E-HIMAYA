"""SNACR rules (docs/phase-s/design-s.md): reading the Office's archive, cleaning it, and grading délégations.

The archive comes as the Office exports it today (one sheet a year, columns ``DATE_D`` … ``DESC_FINALE``). Only the
times, the place, the nature and the counts of agents and vehicles are kept; the free texts (REMARQUE, DESC_FINALE) and
the packed VEHICULES column are never read, so no name, telephone or identity number can reach the database. The
address (ADRESSE) is read only to find the imada (عمادة) of the intervention and is never stored (Yamen, 2026-12-08:
the interventions register imported from Excel or CSV, one row per NUM_SEQUENTIEL).
"""

import csv
import io
import re
import zipfile
from collections.abc import Iterable, Iterator
from dataclasses import dataclass, field
from datetime import datetime, time, timedelta
from itertools import product
from typing import Any, Literal
from zoneinfo import ZoneInfo

TUNIS = ZoneInfo("Africa/Tunis")
MAX_BYTES = 120 * 1024 * 1024
MAX_ROWS = 400_000
# A recorded arrival later than this after the call is kept but not counted in the arrival indicators.
ARRIVAL_CEILING_MIN = 180.0

Family = Literal["medical", "road", "fire", "rescue"]
FAMILIES: tuple[Family, ...] = ("medical", "road", "fire", "rescue")
Zone = Literal["urban", "periurban", "rural"]
ZONES: tuple[Zone, ...] = ("urban", "periurban", "rural")
Hazard = Literal[
    "flood", "forest_fire", "industrial", "hazmat_transport", "coastal", "earthquake", "storm", "drought", "epidemic"
]
HAZARDS: tuple[Hazard, ...] = (
    "flood",
    "forest_fire",
    "industrial",
    "hazmat_transport",
    "coastal",
    "earthquake",
    "storm",
    "drought",
    "epidemic",
)
FLAGS = (
    "times_repaired",
    "arrival_estimated",
    "arrival_missing",
    "arrival_negative",
    "arrival_outlier",
    "delegation_unmatched",
    "delegation_reassigned",
)

# The columns read, under the names the Office's export gives them; every other column is ignored.
COLUMNS = {
    "called": "DATE_D",
    "departed": "DATE_S",
    "arrived": "DATE_AR_SP",
    "ended": "DATE_F",
    "gouvernorat": "NOM_DIREC_REG",
    "delegation": "DESIG_DELEG",
    "nature": "DESIGNATION",
    "subtype": "DESIGNATION_1",
    # Studies (2026-11-01): the intervention number (the key of the damage tables), the unit that went out, and
    # whether there was an intervention (لا: a white outing, SB).
    "seq": "NUM_SEQUENTIEL",
    "unit": "NOM_BRIGADE",
    "intervened": "INTERV_OUI_NON",
    # The interventions register (2026-12-08): the return to the unit, the counts of vehicles and agents, and the
    # address, read to place the intervention in its imada and then dropped.
    "returned": "DATE_R",
    "vehicles": "NBR_EQUIP",
    "crew": "NBR_AGENT",
    "address": "ADRESSE",
    # A CSV export may give the day alone in DATE_x and the time in HEURE_x.
    "called_h": "HEURE_D",
    "departed_h": "HEURE_S",
    "arrived_h": "HEURE_AR_SP",
    "ended_h": "HEURE_F",
    "returned_h": "HEURE_R",
    # Read only to repair a wrong time (Yamen, 2026-12-08), never stored: the minutes from the call to the end, from
    # the departure to the arrival, and the packed vehicles «vehicle,crew,departure,arrival,return | …».
    "duration": "DUREE_INTERVENTION",
    "travel": "TEMPS_MIS_EN_ROUTE",
    "vehicles_packed": "VEHICULES",
}
REQUIRED = ("called", "gouvernorat", "delegation", "nature")


class FileError(Exception):
    def __init__(self, code: str, detail: str | None = None) -> None:
        super().__init__(code)
        self.code = code
        self.detail = detail


# ---------------------------------------------------------------- names

_DIACRITICS = re.compile("[ً-ْـ]")
_SPACES = re.compile(r"[\s\-_.،,/]+")


def normalize(name: str) -> str:
    """The comparable form of an Arabic place name: no diacritics, one alif, ة→ه, ى→ي, ئ→ي, single spaces."""
    s = _DIACRITICS.sub("", str(name or ""))
    for a, b in (("أ", "ا"), ("إ", "ا"), ("آ", "ا"), ("ة", "ه"), ("ى", "ي"), ("ئ", "ي"), ("ؤ", "و")):
        s = s.replace(a, b)
    s = _SPACES.sub(" ", s).strip()
    return re.sub(r"^معتمديه ", "", s)


def compact(name: str) -> str:
    """A looser form for the second try: no spaces and no article, so "غارالدماء" meets "غار الدماء"."""
    return normalize(name).replace(" ", "").replace("ال", "")


# ---------------------------------------------------------------- natures and subtypes

# The natures (DESIGNATION) of the 2022 archive and their family.
NATURES: dict[str, Family] = {
    "الإسعاف في غير حوادث المرور": "medical",
    "مرض فجئي": "medical",
    "سقوط فجئي": "medical",
    "اعتداء": "medical",
    "تسمم": "medical",
    "النجدة والإسعاف على الطرقات": "road",
    "حوادث وسائل النقل": "road",
    "مجابهة الحرائق": "fire",
    "حريق": "fire",
    "الإنقاذ": "rescue",
    "مختلفة": "rescue",
}
_NATURES = {normalize(k): v for k, v in NATURES.items()}
_KEYWORDS: tuple[tuple[str, Family], ...] = (
    ("في غير حوادث", "medical"),
    ("طرقات", "road"),
    ("وسايل النقل", "road"),
    ("حري", "fire"),
    ("حرايق", "fire"),
    ("انقاذ", "rescue"),
    ("غرق", "rescue"),
    ("فيضان", "rescue"),
    ("اسعاف", "medical"),
    ("مرض", "medical"),
    ("سقوط", "medical"),
    ("تسمم", "medical"),
)
# Spelling variants of the subtypes (DESIGNATION_1) seen in the archive.
SUBTYPE_FIXES = {
    "محتلفة": "مختلفة",
    "غرقا": "غرق",
    "السقوط من علو": "سقوط من علو",
    "محروقات": "بمحروقات",
    "ببناية": "بالبنايات",
}


def family_of(nature: str) -> Family | None:
    n = normalize(nature)
    if n in _NATURES:
        return _NATURES[n]
    for key, fam in _KEYWORDS:
        if key in n:
            return fam
    return None


def clean_subtype(raw: Any) -> str | None:
    s = _SPACES.sub(" ", str(raw or "")).strip()
    if not s or s.lower() in ("none", "nan"):
        return None
    return SUBTYPE_FIXES.get(s, s)


# ---------------------------------------------------------------- reading the file

_DATE_FORMATS = (
    "%Y-%m-%d %H:%M:%S",
    "%Y-%m-%d %H:%M",
    "%d-%m-%Y %H:%M",
    "%d-%m-%Y %H:%M:%S",
    "%d/%m/%Y %H:%M",
    "%d/%m/%Y %H:%M:%S",
    "%Y-%m-%d",
    "%d-%m-%Y",
    "%d/%m/%Y",
)
_HOUR = re.compile(r"^\s*(\d{1,2}):(\d{2})(?::(\d{2}))?\s*$")


def moment_of(record: dict[str, Any], key: str) -> datetime | None:
    """The time ``key`` of a row: DATE_x, completed by HEURE_x when DATE_x holds the day alone (midnight)."""
    day = moment(record.get(key))
    if day is None or (day.hour, day.minute, day.second) != (0, 0, 0):
        return day
    hour = record.get(f"{key}_h")
    if isinstance(hour, time):
        return day.replace(hour=hour.hour, minute=hour.minute, second=hour.second)
    match = _HOUR.match(str(hour or ""))
    if match is None or int(match[1]) > 23 or int(match[2]) > 59:
        # The day alone, written without a time and with no HEURE_x: the time is unknown (the call keeps its day).
        raw = record.get(key)
        return None if key != "called" and isinstance(raw, str) and ":" not in raw else day
    return day.replace(hour=int(match[1]), minute=int(match[2]), second=int(match[3] or 0))


def moment(value: Any) -> datetime | None:
    """A time of the archive (local time in Tunis) as an aware datetime, or None when absent or unreadable."""
    if value is None or value == "":
        return None
    if isinstance(value, datetime):
        naive = value
    else:
        text = str(value).strip()
        if not text:
            return None
        for fmt in _DATE_FORMATS:
            try:
                naive = datetime.strptime(text, fmt)
                break
            except ValueError:
                continue
        else:
            return None
    return naive if naive.tzinfo is not None else naive.replace(tzinfo=TUNIS)


def detect_format(file_name: str, data: bytes) -> Literal["xlsx", "csv"]:
    if data[:2] == b"PK" or file_name.lower().endswith(".xlsx"):
        return "xlsx"
    return "csv"


def _heading_map(headings: list[str]) -> dict[str, int]:
    index = {str(h or "").strip().upper(): i for i, h in enumerate(headings)}
    out = {}
    for key, column in COLUMNS.items():
        if column in index:
            out[key] = index[column]
    missing = [COLUMNS[k] for k in REQUIRED if k not in out]
    if missing:
        raise FileError("file_columns_missing", ", ".join(missing))
    return out


def _records(rows: Iterator[tuple[Any, ...] | list[Any]]) -> Iterator[dict[str, Any]]:
    try:
        headings = [str(h or "") for h in next(rows)]
    except StopIteration:
        return
    where = _heading_map(headings)
    for values in rows:
        if values is None or all(v in (None, "") for v in values):
            continue
        yield {key: (values[i] if i < len(values) else None) for key, i in where.items()}


def rows_of(file_name: str, data: bytes) -> Iterator[tuple[Any, ...] | list[Any]]:
    """Every row of the file as it is, the headings first (the first sheet of an xlsx, or a CSV)."""
    if len(data) > MAX_BYTES:
        raise FileError("file_too_large")
    if detect_format(file_name, data) == "xlsx":
        from openpyxl import load_workbook

        try:
            workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
        except (zipfile.BadZipFile, KeyError, ValueError, OSError) as exc:
            raise FileError("file_unreadable") from exc
        try:
            yield from workbook[workbook.sheetnames[0]].iter_rows(values_only=True)
        finally:
            workbook.close()
    else:
        yield from csv.reader(io.StringIO(csv_text(data)), delimiter=csv_delimiter(data))


# The corrected copy written by «cli clean» (2026-12-08): its sheet of repaired lines names each line whose arrival
# became the departure + 10 minutes, a time the first sheet no longer tells apart from a recorded one.
REPAIRED_SHEET = "الأسطر المصلحة"
ESTIMATE_LABEL = "الوصول (الخروج + 10 دقائق)"


def estimated_numbers(file_name: str, data: bytes) -> set[int]:
    """The NUM_SEQUENTIEL of the lines a corrected copy lists with an estimated arrival (none for any other file)."""
    if len(data) > MAX_BYTES or detect_format(file_name, data) != "xlsx":
        return set()
    from openpyxl import load_workbook

    try:
        workbook = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    except (zipfile.BadZipFile, KeyError, ValueError, OSError):
        return set()
    try:
        if REPAIRED_SHEET not in workbook.sheetnames:
            return set()
        found: set[int] = set()
        for values in workbook[REPAIRED_SHEET].iter_rows(min_row=2, values_only=True):
            if len(values) > 1 and ESTIMATE_LABEL in str(values[1] or ""):
                number = _integer(values[0])
                if number is not None:
                    found.add(number)
        return found
    finally:
        workbook.close()


def read(file_name: str, data: bytes) -> Iterator[dict[str, Any]]:
    """The rows of the archive file (the first sheet of an xlsx, or a CSV with the same headings). A line of a corrected
    copy whose arrival was estimated keeps that mark (``estimated``), so loading the copy flags it as loading the
    original would."""
    estimated = estimated_numbers(file_name, data)
    for record in _records(rows_of(file_name, data)):
        if estimated and _integer(record.get("seq")) in estimated:
            record["estimated"] = True
        yield record


def csv_text(data: bytes) -> str:
    """The text of a CSV: UTF-8 (with or without BOM), else Windows Arabic (cp1256), as Excel saves «CSV» on an Arabic
    Windows."""
    for encoding in ("utf-8-sig", "cp1256"):
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise FileError("file_unreadable")


def csv_delimiter(data: bytes) -> str:
    """«;» when the heading line holds more of them than commas (Excel with French settings), else «,»; a tab for a
    tab-separated export."""
    head = data.split(b"\n", 1)[0]
    counts = {d: head.count(d.encode()) for d in (",", ";", "\t")}
    return max(counts, key=lambda d: counts[d]) if any(counts.values()) else ","


# ---------------------------------------------------------------- cleaning


@dataclass(slots=True)
class Places:
    """The reference délégations and the alternative names, by gouvernorat."""

    gouvernorats: dict[str, int]
    exact: dict[int, dict[str, int]]
    loose: dict[int, dict[str, int]]
    aliases: dict[int, dict[str, int]]
    national: dict[str, list[tuple[int, int]]] = field(default_factory=dict)
    # The imadas of each délégation and of each gouvernorat, longest name first: (comparable name, INS code).
    sectors: dict[int, list[tuple[str, str]]] = field(default_factory=dict)
    gouvernorat_sectors: dict[int, list[tuple[str, str]]] = field(default_factory=dict)

    def sector(self, gouvernorat: int, delegation: int | None, address: Any) -> str | None:
        """The imada the address names: one of its délégation first, else the only one of its gouvernorat."""
        text = f" {place_words(address)} "
        if text.strip() == "":
            return None
        if delegation is not None:
            for name, code in self.sectors.get(delegation, []):
                if f" {name} " in text:
                    return code
        found = {code for name, code in self.gouvernorat_sectors.get(gouvernorat, []) if f" {name} " in text}
        return found.pop() if len(found) == 1 else None

    def gouvernorat(self, raw: Any) -> int | None:
        return self.gouvernorats.get(normalize(raw))

    def delegation(self, gouvernorat: int, raw: Any) -> tuple[int | None, str | None]:
        """The délégation id and, when found elsewhere than in its gouvernorat, the flag saying so."""
        n = normalize(raw)
        for table in (self.aliases, self.exact):
            hit = table.get(gouvernorat, {}).get(n)
            if hit is not None:
                return hit, None
        hit = self.loose.get(gouvernorat, {}).get(compact(raw))
        if hit is not None:
            return hit, None
        elsewhere = self.national.get(n, [])
        if len(elsewhere) == 1:
            return elsewhere[0][1], "delegation_reassigned"
        return None, "delegation_unmatched"


_DIGITS = re.compile(r"(?<=[^\d\s])(?=\d)|(?<=\d)(?=[^\d\s])")
_LEADING_ZEROS = re.compile(r"(?<!\d)0+(?=\d)")


def place_words(name: Any) -> str:
    """The comparable form used to find an imada in an address: ``normalize`` with the numbers apart and without their
    leading zeros, so "حي النصر 01" names "النصر 1" and "النصر2" names "النصر 2"."""
    s = _DIGITS.sub(" ", normalize(str(name or "")))
    return _SPACES.sub(" ", _LEADING_ZEROS.sub("", s)).strip()


def places_from(
    gouvernorats: Iterable[tuple[int, str]],
    delegations: Iterable[tuple[int, int, str]],
    aliases: Iterable[tuple[int, str, int]],
    sectors: Iterable[tuple[int, int, str, str]] = (),
) -> Places:
    """``gouvernorats``: (code, name_ar); ``delegations``: (gouvernorat, id, name_ar); ``aliases``: (gouvernorat,
    raw, délégation); ``sectors``: (gouvernorat, délégation, INS code, name_ar) of the imadas."""
    out = Places({normalize(n): c for c, n in gouvernorats}, {}, {}, {})
    for g, d, code, name in sectors:
        words = place_words(name)
        if len(words) >= 3:
            out.sectors.setdefault(d, []).append((words, code))
            out.gouvernorat_sectors.setdefault(g, []).append((words, code))
    for table in (out.sectors, out.gouvernorat_sectors):
        for names in table.values():
            names.sort(key=lambda nc: -len(nc[0]))
    for g, d, name in delegations:
        out.exact.setdefault(g, {})[normalize(name)] = d
        out.loose.setdefault(g, {})[compact(name)] = d
        out.national.setdefault(normalize(name), []).append((g, d))
    for g, raw, d in aliases:
        out.aliases.setdefault(g, {})[normalize(raw)] = d
    return out


@dataclass(slots=True)
class Row:
    family: Family
    nature: str
    subtype: str | None
    gouvernorat_code: int
    delegation_id: int | None
    delegation_raw: str
    called_at: datetime
    departed_at: datetime | None
    arrived_at: datetime | None
    ended_at: datetime | None
    arrival_min: float | None
    flags: list[str]
    seq_num: int | None = None
    unit_raw: str | None = None
    intervened: bool | None = None
    returned_at: datetime | None = None
    vehicle_count: int | None = None
    crew_count: int | None = None
    sector_code: str | None = None


@dataclass(slots=True)
class Quality:
    """What the cleaning found, kept with the dataset and shown to the committee (data completeness report)."""

    read: int = 0
    kept: int = 0
    skipped: dict[str, int] = field(default_factory=dict)
    flags: dict[str, int] = field(default_factory=dict)
    by_gouvernorat: dict[int, dict[str, int]] = field(default_factory=dict)
    unmatched: dict[tuple[int, str], int] = field(default_factory=dict)
    years: dict[int, int] = field(default_factory=dict)
    # The interventions register (2026-12-08): rows placed in their imada, rows without an agent count.
    located: int = 0
    crew_missing: int = 0
    repaired: dict[str, int] = field(default_factory=dict)

    def skip(self, why: str) -> None:
        self.skipped[why] = self.skipped.get(why, 0) + 1

    def out(self) -> dict[str, Any]:
        return {
            "read": self.read,
            "kept": self.kept,
            "skipped": self.skipped,
            "flags": self.flags,
            "located": self.located,
            "crew_missing": self.crew_missing,
            "repaired": self.repaired,
            "years": {str(y): n for y, n in sorted(self.years.items())},
            "by_gouvernorat": {
                str(g): {**v, "arrival_complete_pct": round(100 * v["arrival_ok"] / v["rows"], 1) if v["rows"] else 0}
                for g, v in sorted(self.by_gouvernorat.items())
            },
            "unmatched": [
                {"gouvernorat_code": g, "raw": raw, "rows": n}
                for (g, raw), n in sorted(self.unmatched.items(), key=lambda kv: -kv[1])
            ],
        }


# ---------------------------------------------------------------- repairing the times (Yamen, 2026-12-08)

# «إذا وجدت سطرًا به معطيات خاطئة قم بإصلاحه بمعطيات من الملف بحيث يكون سطر التدخل صحيحًا والتواريخ صحيحة ... فإن
# لم تتمكن من الإصلاح احذفه ولا تنقله» — the rule of every file. The times of a line must follow each other (call ≤
# departure ≤ arrival ≤ end ≤ return) within these gaps; a wrong one is replaced by what the same line says elsewhere
# (the vehicles, the durations, the same time a day earlier or later), and a line that stays wrong is not loaded.
STAGES = ("called", "departed", "arrived", "ended", "returned")
GAP_MAX = {
    "departed": timedelta(hours=12),
    "arrived": timedelta(hours=6),
    "ended": timedelta(days=31),
    "returned": timedelta(days=2),
}
SPAN_MAX = timedelta(days=31)
ARRIVAL_ESTIMATE = timedelta(minutes=10)
_DAY = timedelta(days=1)


@dataclass(slots=True)
class Vehicle:
    crew: int | None
    departed: datetime | None
    arrived: datetime | None
    returned: datetime | None


def _vehicle_time(text: str) -> datetime | None:
    return moment(text) if ":" in text else None  # the day alone is no time


def vehicles_of(packed: Any) -> list[Vehicle]:
    """The vehicles of the packed VEHICULES column («vehicle,crew,departure,arrival,return | …»), numbers dropped."""
    out = []
    for part in str(packed or "").split("|"):
        fields = [f.strip() for f in part.split(",")]
        if len(fields) < 5:
            continue
        out.append(Vehicle(_count(fields[1]), *(_vehicle_time(f) for f in fields[2:5])))
    return out


def _chain_ok(times: tuple[datetime | None, ...]) -> bool:
    return times_problem(times) is None


def times_problem(times: tuple[datetime | None, ...]) -> tuple[str, str] | None:
    """The first stage out of place and why: («arrived», «before») when the arrival comes before the time before it,
    («arrived», «gap») when it comes too long after it."""
    called = times[0]
    if called is None:
        return ("called", "missing")
    previous = called
    for stage, at in zip(STAGES[1:], times[1:], strict=True):
        if at is None:
            continue
        if at < previous:
            return (stage, "before")
        if at - previous > GAP_MAX[stage] or at - called > SPAN_MAX:
            return (stage, "gap")
        previous = at
    return None


def _minutes(value: Any) -> timedelta | None:
    n = _integer(value)
    return timedelta(minutes=n) if n is not None and 0 <= n <= 60 * 24 * 31 else None


def repair_times(
    record: dict[str, Any], times: tuple[datetime | None, ...]
) -> tuple[tuple[datetime | None, ...], list[str]] | None:
    """The times of the line (``STAGES``) made consistent, with the stages changed; None when no reading of the line
    makes them consistent. A missing time stays missing, unless the vehicles or the durations give it."""
    if _chain_ok(times):
        return times, []
    called, departed, arrived, ended, returned = times
    assert called is not None
    cars = vehicles_of(record.get("vehicles_packed"))
    sound = [(c.departed, c.arrived) for c in cars if c.departed and c.arrived and c.departed <= c.arrived]
    travel, duration = _minutes(record.get("travel")), _minutes(record.get("duration"))
    estimate: datetime | None = None
    if departed is not None and arrived is not None and arrived < departed:
        later = [t for t in (ended, returned) if t is not None and t >= departed]
        estimate = min([departed + ARRIVAL_ESTIMATE, *later])
    options: list[list[datetime | None]] = []
    for stage, at in zip(STAGES[1:], (departed, arrived, ended, returned), strict=True):
        found: list[datetime | None] = [at]
        if at is not None:
            found += [at - _DAY, at + _DAY]
        if stage == "departed":
            found += [min(d for d, _ in sound)] if sound else []
            found += [c.departed for c in cars if c.departed]
        elif stage == "arrived":
            found += [min(a for _, a in sound)] if sound else []
            found += [departed + travel] if departed and travel is not None else []
            # Yamen, 2026-12-08: an arrival recorded before the departure, with nothing in the line to correct it,
            # becomes the departure + 10 minutes, never after the end (last resort, marked «arrival_estimated»).
            if estimate is not None:
                found.append(estimate)
        elif stage == "ended":
            found += [called + duration] if duration is not None else []
        else:
            found += [max(c.returned for c in cars if c.returned)] if any(c.returned for c in cars) else []
            found += [ended] if ended else []
        options.append(list(dict.fromkeys(found)))  # the recorded time first, each candidate once
    best: tuple[int, tuple[datetime | None, ...]] | None = None
    for picked in product(*options):
        cost = sum(i > 0 for i in (opt.index(v) for opt, v in zip(options, picked, strict=True)))
        if best is not None and cost >= best[0]:
            continue
        chain = (called, *picked)
        if _chain_ok(chain):
            best = (cost, chain)
    if best is None:
        return None
    fixed = best[1]
    changed = [st for st, a, b in zip(STAGES, times, fixed, strict=True) if a != b]
    estimated = estimate is not None and fixed[2] == estimate and fixed[2] not in options[1][:-1]
    return fixed, ["arrived_estimated" if estimated and st == "arrived" else st for st in changed]


def clean(record: dict[str, Any], places: Places, quality: Quality) -> Row | None:
    quality.read += 1
    called = moment_of(record, "called")
    if called is None:
        quality.skip("called_missing")
        return None
    nature = _SPACES.sub(" ", str(record.get("nature") or "")).strip()
    family = family_of(nature)
    if family is None:
        quality.skip("nature_unknown")
        return None
    gouvernorat = places.gouvernorat(record.get("gouvernorat"))
    if gouvernorat is None:
        quality.skip("gouvernorat_unknown")
        return None
    raw = _SPACES.sub(" ", str(record.get("delegation") or "")).strip()
    flags: list[str] = []
    delegation, flag = places.delegation(gouvernorat, raw)
    if flag:
        flags.append(flag)
        if flag == "delegation_unmatched":
            key = (gouvernorat, raw)
            quality.unmatched[key] = quality.unmatched.get(key, 0) + 1
    repaired = repair_times(record, tuple(moment_of(record, k) for k in STAGES))
    if repaired is None:
        quality.skip("times_invalid")
        return None
    (_, departed, arrived, ended, returned), changed = repaired
    if record.get("estimated") and arrived is not None and "arrived_estimated" not in changed:
        # A corrected copy: the arrival already reads departure + 10 minutes, the mark comes from its repaired sheet.
        changed = [*changed, "arrived_estimated"]
    if changed:
        flags.append("times_repaired")
        if "arrived_estimated" in changed:
            flags.append("arrival_estimated")
        for stage in changed:
            quality.repaired[stage] = quality.repaired.get(stage, 0) + 1
    arrival: float | None = None
    if arrived is None:
        flags.append("arrival_missing")
    else:
        arrival = (arrived - called).total_seconds() / 60
        if arrival < 0:
            flags.append("arrival_negative")
        elif arrival > ARRIVAL_CEILING_MIN:
            flags.append("arrival_outlier")
    for f in flags:
        quality.flags[f] = quality.flags.get(f, 0) + 1
    g = quality.by_gouvernorat.setdefault(gouvernorat, {"rows": 0, "arrival_ok": 0, "unmatched": 0})
    g["rows"] += 1
    g["arrival_ok"] += int(
        arrival is not None and 0 <= arrival <= ARRIVAL_CEILING_MIN and "arrival_estimated" not in flags
    )  # an estimated arrival counts the intervention, never its arrival time (Yamen, 2026-12-21)
    g["unmatched"] += int("delegation_unmatched" in flags)
    quality.years[called.year] = quality.years.get(called.year, 0) + 1
    quality.kept += 1
    sector = places.sector(gouvernorat, delegation, record.get("address"))
    crew = _count(record.get("crew"))
    vehicles = _count(record.get("vehicles"))
    cars = vehicles_of(record.get("vehicles_packed"))
    if crew is None and cars and all(c.crew for c in cars):
        crew = _count(sum(c.crew or 0 for c in cars))  # NBR_AGENT missing: the crews of the vehicles
        quality.repaired["crew"] = quality.repaired.get("crew", 0) + 1
    if vehicles is None and cars:
        vehicles = len(cars)
    quality.located += int(sector is not None)
    quality.crew_missing += int(crew is None)
    return Row(
        family=family,
        nature=nature,
        subtype=clean_subtype(record.get("subtype")),
        gouvernorat_code=gouvernorat,
        delegation_id=delegation,
        delegation_raw=raw,
        called_at=called,
        departed_at=departed,
        arrived_at=arrived,
        ended_at=ended,
        arrival_min=round(arrival, 2) if arrival is not None else None,
        flags=flags,
        seq_num=_integer(record.get("seq")),
        unit_raw=_SPACES.sub(" ", str(record.get("unit") or "")).strip() or None,
        intervened=intervened_of(record.get("intervened")),
        returned_at=returned,
        vehicle_count=vehicles,
        crew_count=crew,
        sector_code=sector,
    )


def _count(value: Any) -> int | None:
    """A count of vehicles or agents: absent, unreadable, zero or above 500 is unknown (None)."""
    n = _integer(value)
    return n if n is not None and 0 < n <= 500 else None


def _integer(value: Any) -> int | None:
    if value in (None, ""):
        return None
    try:
        return int(str(value).strip())
    except ValueError:
        try:
            number = float(str(value).strip().replace(",", "."))
        except ValueError:
            return None
        return int(number) if number.is_integer() else None


_NO = {"لا", "non", "no", "0", "false", "n"}
_YES = {"نعم", "oui", "yes", "1", "true", "o", "y"}


def intervened_of(value: Any) -> bool | None:
    """INTERV_OUI_NON: «لا» is a white outing (SB); empty or unknown counts as an intervention."""
    text = normalize(str(value or "")).lower()
    if text in _NO:
        return False
    if text in _YES:
        return True
    return None


# ---------------------------------------------------------------- studies (the Office's six tables)

# The unified classes of DESIGNATION_2: a white outing first (INTERV_OUI_NON = لا), else the family of the nature.
SnacrClass = Literal["SAP", "SR", "LCI", "DIV", "SB"]
CLASSES: tuple[SnacrClass, ...] = ("SAP", "SR", "LCI", "DIV", "SB")
CLASS_OF_FAMILY: dict[str, SnacrClass] = {"medical": "SAP", "road": "SR", "fire": "LCI", "rescue": "DIV"}
CLASS_AR = {
    "SAP": "إسعاف الأشخاص",
    "SR": "النجدة على الطرقات",
    "LCI": "مكافحة الحرائق",
    "DIV": "تدخلات مختلفة",
    "SB": "خرجات بيضاء",
}
# The tables of a study, in the order of the Office's file: SEC_GLOB holds every outing, white ones included.
TABLES: tuple[str, ...] = ("SEC_GLOB", "SAP", "SR", "LCI", "SB", "DIV")
# Day (J) from 06:00 to 18:00 included, night (S) from 18:01 to 05:59, by the hour of the call in Tunis.
DAY_START_MIN = 6 * 60
DAY_END_MIN = 18 * 60
TRAVEL_MAX_DEFAULT = 60


def snacr_class(family: str, intervened: bool | None) -> SnacrClass:
    if intervened is False:
        return "SB"
    return CLASS_OF_FAMILY.get(family, "DIV")


def period_of(called: datetime) -> Literal["J", "S"]:
    local = called.astimezone(TUNIS)
    minute = local.hour * 60 + local.minute
    return "J" if DAY_START_MIN <= minute <= DAY_END_MIN else "S"


def unit_key(raw: str | None) -> str:
    """Spellings of one unit meet ("أريانة المدينة" and "اريانة المدينة")."""
    return normalize(raw or "")


# ---------------------------------------------------------------- grading


def zone_of(population: int | None, area_km2: float | None, urban: int, periurban: int) -> Zone:
    """Urban, periurban or rural from the 2024 density; a délégation without census counts as rural."""
    if not population or not area_km2 or area_km2 <= 0:
        return "rural"
    density = population / area_km2
    if density >= urban:
        return "urban"
    return "periurban" if density >= periurban else "rural"


def quintile_breaks(values: list[float]) -> list[float]:
    """The four values that cut ``values`` into five groups of equal size."""
    if not values:
        return []
    ordered = sorted(values)
    return [ordered[min(len(ordered) - 1, int(len(ordered) * q / 5))] for q in (1, 2, 3, 4)]


def frequency_level(rate: float | None, breaks: list[float]) -> int | None:
    """1 (rarest fifth of the country) to 5 (most frequent fifth)."""
    if rate is None or not breaks:
        return None
    return 1 + sum(rate >= b for b in breaks)


def coverage_level(compliance: float | None, goal: float) -> int | None:
    """1 (the goal is met) to 5 (40 points or more below it); None without a recorded arrival."""
    if compliance is None:
        return None
    gap = goal - compliance
    if gap <= 0:
        return 1
    if gap <= 10:
        return 2
    if gap <= 25:
        return 3
    return 4 if gap <= 40 else 5


Priority = Literal["high", "medium", "low"]


def priority_of(frequency: int | None, coverage: int | None) -> Priority | None:
    """Everyday risk: how often (1-5) times how badly covered (1-5)."""
    if frequency is None or coverage is None:
        return None
    score = frequency * coverage
    if score >= 15:
        return "high"
    return "medium" if score >= 8 else "low"


def special_level(probability: int, gravity: int) -> Priority:
    score = probability * gravity
    if score >= 15:
        return "high"
    return "medium" if score >= 8 else "low"


# ---------------------------------------------------------------- method and references

# Where each concept and indicator comes from (docs/phase-s/design-s.md §2); the plan prints this list.
REFERENCES: tuple[dict[str, str], ...] = (
    {
        "code": "TN-91-39",
        "title": "Loi n° 91-39 du 8 juin 1991 relative à la lutte contre les calamités, à leur prévention et à "
        "l'organisation des secours",
        "use": "legal_basis",
    },
    {
        "code": "TN-93-942",
        "title": "Décret n° 93-942 du 26 avril 1993 (modifié par le décret n° 2004-2723): plan national et plans "
        "régionaux, commission nationale présidée par le ministre de l'Intérieur, commissions régionales présidées "
        "par le gouverneur, réunies au moins une fois par an",
        "use": "committees_and_review",
        "url": "https://onpc.nat.tn/pdfs/20251216145353_221_Dcret_n93-942-.pdf",
    },
    {
        "code": "TN-93-121",
        "title": "Loi n° 93-121 du 27 décembre 1993 portant création de l'Office national de la protection civile",
        "use": "legal_basis",
        "url": "https://legislation-securite.tn/wp-content/uploads/sites/5/2023/11/Loi-n°-93-121-du-27-Decembre-1993-Fr-1.pdf",
    },
    {
        "code": "TN-SNRRC-2030",
        "title": "Stratégie nationale de réduction des risques de catastrophe à l'horizon 2030 et plan d'action (2021)",
        "use": "special_risks",
        "url": "https://www.environnement.gov.tn/fileadmin/Bibliotheque/Environnement_en_Tunisie/strategie_nationale_de_reduction_Finalise.pdf",
    },
    {
        "code": "FR-SDACR",
        "title": "Schéma départemental d'analyse et de couverture des risques (CGCT art. L1424-7) et son guide "
        "méthodologique actualisé (2020): risques courants et risques complexes, objectifs de couverture, révision "
        "au moins tous les cinq ans",
        "use": "structure_everyday_special_coverage",
        "url": "https://www.banquedesterritoires.fr/services-dincendie-et-de-secours-des-sdacr-nouvelle-formule",
    },
    {
        "code": "UK-NFCC-CRMP",
        "title": "NFCC Community Risk Management Planning Strategic Framework: périmètre, identification des "
        "dangers, analyse des risques, décision, évaluation",
        "use": "plan_cycle",
        "url": "https://nfcc.org.uk/our-services/community-risk-programme/community-risk-management-planning-strategic-framework/",
    },
    {
        "code": "US-NFPA-1710",
        "title": "NFPA 1710: objectifs de délai mesurés au 90e centile (traitement de l'appel, départ, trajet)",
        "use": "percentile_indicators",
        "url": "https://emergent.tech/blog/nfpa-1710-response-times",
    },
    {
        "code": "UN-SENDAI",
        "title": "Cadre de Sendai pour la réduction des risques de catastrophe 2015-2030, cibles A à G et indicateurs",
        "use": "special_risks",
        "url": "https://www.preventionweb.net/sendai-framework/sendai-framework-indicators",
    },
    {
        "code": "ISO-31000",
        "title": "ISO 31000:2018, management du risque: le niveau d'un risque combine sa vraisemblance et ses "
        "conséquences",
        "use": "matrix",
    },
)
