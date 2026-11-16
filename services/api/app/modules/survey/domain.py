"""The rules of the field survey, without the database (FS1, Yamen 2026-11-16; additions/29-field-survey/plan.md).

The phone checks nothing: it sends every confirmed capture as it is. The server:

* sets aside a capture whose accuracy is weaker than the layer's limit (it confirms nothing until accepted);
* merges, per layer, the captures within the merge radius of a point into that point (position = mean weighted by
  1/accuracy², confirmations = distinct agents); a point a decision locked keeps its own captures and its place;
* draws the table of conflicts: a point with a point of another layer within the radius, two points of one layer at a
  borderline distance (0.9 R to 1.1 R), a weak accuracy, a difference between the values of merged captures;
* offers the rest as a proposal: «confirmed» by two agents or more, «proposed» by one.

A conflict has a key; once settled, the same key is never raised again (the pair «both are right» stays settled).
"""

import math
import uuid
from collections import Counter
from dataclasses import dataclass, field
from typing import Any

R_EARTH = 6_371_000.0
BORDER_LOW, BORDER_HIGH = 0.9, 1.1
FIELD_TYPES = ("text", "number", "list", "stars", "yesno", "photo", "phone")
# Values that never make a «difference» conflict (two photos of one place differ by nature).
NO_DIFF_TYPES = ("photo",)


def distance_m(lat1: float, lon1: float, lat2: float, lon2: float) -> float:
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R_EARTH * math.asin(min(1.0, math.sqrt(h)))


def weight(accuracy_m: float) -> float:
    return 1.0 / max(accuracy_m, 1.0) ** 2


def pair_key(kind: str, a: uuid.UUID, b: uuid.UUID) -> str:
    x, y = sorted((str(a), str(b)))
    return f"{kind}:{x}:{y}"


# ---------------------------------------------------------------- card fields


def _f(key: str, label: str, type_: str = "text", **kw: Any) -> dict[str, Any]:
    return {
        "key": key,
        "label": label,
        "type": type_,
        "options": kw.get("options", []),
        "min": kw.get("min"),
        "max": kw.get("max"),
        "required": kw.get("required", False),
        "agent": kw.get("agent", True),
        "card": kw.get("card", True),
    }


BASE_FIELDS = [_f("name", "الاسم", required=True), _f("address", "العنوان")]
# Each template carries its merge radius (Yamen 2026-11-16: hotels 20 m, schools 30 m, blue points 50 m); the
# administrator changes it per layer.
DEFAULT_RADIUS_M = 50
TEMPLATES: dict[str, dict[str, Any]] = {
    "hotels": {
        "name": "الفنادق والنُّزل",
        "radius_m": 20,
        "fields": [
            _f("name", "اسم النزل", required=True),
            _f("stars", "عدد النجوم", "stars", min=1, max=5),
            _f("capacity", "طاقة الاستيعاب (سرير)", "number", min=0, max=10000),
            _f("floors", "عدد الطوابق", "number", min=0, max=80),
            _f("evacuation_plan", "مخطط إخلاء معلّق", "yesno"),
            _f("phone", "الهاتف", "phone"),
            _f("address", "العنوان"),
            _f("photo", "صورة الواجهة", "photo"),
        ],
    },
    "blue_points": {
        "name": "النقاط الزرقاء",
        "radius_m": 50,
        "fields": [
            _f("name", "التسمية", required=True),
            _f("state", "الحالة", "list", options=["صالحة", "معطّبة", "مغلقة"], required=True),
            _f("connection", "نوع الربط", "list", options=["فوهة حريق", "خزان", "حنفية عمومية", "بئر"]),
            _f("pressure", "الضغط (بار)", "number", min=0, max=20),
            _f("address", "العنوان"),
            _f("photo", "صورة", "photo"),
        ],
    },
    "hospitals": {
        "name": "المستشفيات",
        "radius_m": 40,
        "fields": [
            _f("name", "اسم المؤسسة", required=True),
            _f("beds", "عدد الأسرّة", "number", min=0, max=5000),
            _f("emergency", "قسم استعجالي", "yesno"),
            _f("helipad", "مهبط مروحية", "yesno"),
            _f("phone", "الهاتف", "phone"),
            _f("address", "العنوان"),
        ],
    },
    "schools": {
        "name": "المؤسسات التربوية",
        "radius_m": 30,
        "fields": [
            _f("name", "اسم المؤسسة", required=True),
            _f("level", "المستوى", "list", options=["ابتدائي", "إعدادي", "ثانوي", "جامعي"]),
            _f("pupils", "عدد التلاميذ", "number", min=0, max=20000),
            _f("shelter", "يصلح مأوى", "yesno"),
            _f("phone", "الهاتف", "phone"),
            _f("address", "العنوان"),
        ],
    },
}


def missing_required(fields: list[dict[str, Any]], values: dict[str, Any]) -> list[str]:
    return [f["key"] for f in fields if f.get("required") and values.get(f["key"]) in (None, "", [])]


def merged_values(rows: list[dict[str, Any]], fields: list[dict[str, Any]]) -> tuple[dict[str, Any], list[str]]:
    """The values of a point from its captures (the most frequent, the latest on a tie) and the keys that differ."""
    no_diff = {f["key"] for f in fields if f.get("type") in NO_DIFF_TYPES}
    keys: list[str] = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    out: dict[str, Any] = {}
    differ: list[str] = []
    for k in keys:
        seen = [r[k] for r in rows if r.get(k) not in (None, "", [])]
        if not seen:
            continue
        counts = Counter(_norm(v) for v in seen)
        best = max(counts.values())
        out[k] = next(v for v in reversed(seen) if counts[_norm(v)] == best)
        if len(counts) > 1 and k not in no_diff:
            differ.append(k)
    return out, differ


def _norm(v: Any) -> str:
    return " ".join(str(v).split()).casefold()


# ---------------------------------------------------------------- merging


@dataclass
class Cap:
    id: uuid.UUID
    lat: float
    lon: float
    accuracy_m: float
    agent: str
    pinned_to: uuid.UUID | None = None


@dataclass
class Pt:
    """A point of the layer before the merge: an existing row (``id``) or a new one (``seed``)."""

    key: str
    lat: float
    lon: float
    fixed: bool = False  # its place does not move (approved, called up, added by hand)
    target: bool = True  # new captures may join it (not a rejected point)
    caps: list[Cap] = field(default_factory=list)
    w: float = 0.0

    def add(self, c: Cap) -> None:
        w = weight(c.accuracy_m)
        if not self.fixed:
            if self.w == 0:
                self.lat, self.lon = c.lat, c.lon
            else:
                self.lat = (self.lat * self.w + c.lat * w) / (self.w + w)
                self.lon = (self.lon * self.w + c.lon * w) / (self.w + w)
        self.w += w
        self.caps.append(c)


def merge(points: list[Pt], free: list[Cap], radius_m: float) -> list[Pt]:
    """``points`` already hold their pinned captures; free captures, in order, join the nearest target point within the
    radius, or start a new point keyed by their own id."""
    out = list(points)
    for c in free:
        best: tuple[float, Pt] | None = None
        for p in out:
            if not p.target or (p.w == 0 and not p.fixed):
                continue
            d = distance_m(c.lat, c.lon, p.lat, p.lon)
            if d <= radius_m and (best is None or d < best[0]):
                best = (d, p)
        if best is None:
            p = Pt(f"seed:{c.id}", c.lat, c.lon)
            out.append(p)
            p.add(c)
        else:
            best[1].add(c)
    return out


def place(caps: list[Cap]) -> tuple[float, float, float]:
    """Weighted place and the best accuracy of a set of captures."""
    ws = [weight(c.accuracy_m) for c in caps]
    t = sum(ws)
    lat = sum(c.lat * w for c, w in zip(caps, ws, strict=True)) / t
    lon = sum(c.lon * w for c, w in zip(caps, ws, strict=True)) / t
    return lat, lon, min(c.accuracy_m for c in caps)


# ---------------------------------------------------------------- conflicts


@dataclass(frozen=True)
class P:
    id: uuid.UUID
    layer: uuid.UUID
    lat: float
    lon: float
    radius_m: float
    state: str  # proposed | approved | rejected
    locked: bool
    number: int
    created: float = 0.0  # when the point appeared (seconds), to settle the newer one first


@dataclass(frozen=True)
class Found:
    key: str
    kind: str
    layer: uuid.UUID
    point: uuid.UUID
    other: uuid.UUID
    distance_m: float


def _cells(points: list[P], size_deg: float) -> dict[tuple[int, int], list[P]]:
    grid: dict[tuple[int, int], list[P]] = {}
    for p in points:
        grid.setdefault((int(p.lat // size_deg), int(p.lon // size_deg)), []).append(p)
    return grid


def pair_conflicts(points: list[P]) -> list[Found]:
    """Two layers at one place, and the borderline distance within a layer. A rejected point raises nothing; two
    approved points do not either (they were both decided). The point listed first is the one to settle."""
    live = [p for p in points if p.state != "rejected"]
    if not live:
        return []
    reach = max(p.radius_m for p in live) * BORDER_HIGH
    size = reach / 111_000 + 1e-9
    grid = _cells(live, size)
    out: dict[str, Found] = {}
    for p in live:
        cx, cy = int(p.lat // size), int(p.lon // size)
        for dx in (-1, 0, 1):
            for dy in (-1, 0, 1):
                for q in grid.get((cx + dx, cy + dy), []):
                    if q.id == p.id or (p.state == "approved" and q.state == "approved"):
                        continue
                    d = distance_m(p.lat, p.lon, q.lat, q.lon)
                    if p.layer != q.layer:
                        kind = "cross" if d <= max(p.radius_m, q.radius_m) else ""
                    elif p.locked and q.locked:
                        kind = ""  # two points a decision kept apart (split, «two points»)
                    else:
                        kind = "border" if BORDER_LOW * p.radius_m <= d <= BORDER_HIGH * p.radius_m else ""
                    if not kind:
                        continue
                    key = pair_key(kind, p.id, q.id)
                    if key in out:
                        continue
                    first, second = _order(p, q)
                    out[key] = Found(key, kind, first.layer, first.id, second.id, round(d, 1))
    return list(out.values())


def _order(p: P, q: P) -> tuple[P, P]:
    """The point to settle first: the one not approved, else the newer."""
    if (p.state == "approved") != (q.state == "approved"):
        return (q, p) if p.state == "approved" else (p, q)
    return (p, q) if (p.created, p.number) >= (q.created, q.number) else (q, p)


def proposal(state: str, agents: int, in_conflict: bool) -> str:
    """The label of a point in the proposal table."""
    if state == "approved":
        return "approved"
    if state == "rejected":
        return "rejected"
    if in_conflict:
        return "conflict"
    return "confirmed" if agents >= 2 else "proposed"
