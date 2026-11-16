"""Rapid building damage assessment, the rules (OS15, docs/phase-os15/design-os15.md).

Pure functions, from the prototype approved on 2026-11-16 (``additions/28-building-damage/prototype/rules.py``):

* the grid: the criteria a team answers for the kind of the axis, and what a «yes» means (red, yellow or recorded);
* the colour the grid suggests, and the checks of a card (a lighter colour needs a reason, a photo for yellow and red,
  a poor position fix is pinned by hand, a yellow card carries its restriction);
* the four helpers of the room, chosen by Yamen among the AI proposals: reading a dictated note into criteria (the
  lexicon here, the local model in ``buildings_service``), the order of the neighbourhoods to visit next, the estimate
  of what is not visited yet, and the quality flags; plus the brief of the situation report.

Everything numeric or normative is [SIM] until the Office (with the Ministry of Equipment) sends its own grid. The
public references: ATC-20 and ATC-45 (three placards after earthquakes, floods and storms), the Italian AeDES sheet,
the fire services' guidance on buildings after a fire. No code is taken from them.
"""

import math
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, field
from typing import Literal

from app.modules.decision.orders import normalise

Colour = Literal["green", "yellow", "red"]
Tone = Literal["red", "yellow", "info"]
COLOURS: tuple[Colour, ...] = ("green", "yellow", "red")
RANK = {"green": 0, "yellow": 1, "red": 2}

# The kinds of a crisis axis (crisis.domain.KINDS) that open the cards: every disaster that damages buildings.
KINDS: tuple[str, ...] = ("flood", "forest_fire", "storm", "earthquake", "technological", "other")
USES: tuple[str, ...] = ("home", "school", "health", "public", "shop", "worship", "industry", "farm", "other")
# Schools, health and public buildings are shown framed, and a non-green one is raised to the room.
SENSITIVE = frozenset({"school", "health", "public"})

ALL = KINDS
SAME_BUILDING_M = 12.0  # [SIM] two cards closer than this, with the same address, are one building
GPS_MAX_ACCURACY_M = 30.0  # [SIM] worse than this the leader pins the building on the map
PEOPLE_PER_DWELLING = 4.1  # [SIM] INS 2024 census, households
MAX_PHOTOS = 4


@dataclass(frozen=True)
class Criterion:
    key: str
    ar: str
    fr: str
    en: str
    kinds: tuple[str, ...]
    tone: Tone


GRID: tuple[Criterion, ...] = (
    # common to every disaster
    Criterion(
        "collapse", "انهيار كلي أو جزئي", "Effondrement total ou partiel", "Total or partial collapse", ALL, "red"
    ),
    Criterion(
        "lean",
        "ميلان المبنى أو انزياحه عن أساسه",
        "Bâtiment penché ou déplacé de ses fondations",
        "Building leaning or off its foundation",
        ("earthquake", "flood", "storm", "technological", "other"),
        "red",
    ),
    Criterion(
        "cracks_major",
        "شقوق عريضة في الجدران الحاملة أو الأعمدة",
        "Fissures larges dans les murs porteurs ou les poteaux",
        "Wide cracks in load-bearing walls or columns",
        ALL,
        "red",
    ),
    Criterion(
        "hazmat",
        "مواد خطرة، تسرّب غاز أو قارورة غاز متضررة",
        "Matières dangereuses, fuite de gaz ou bouteille endommagée",
        "Hazardous materials, gas leak or damaged gas cylinder",
        ALL,
        "red",
    ),
    Criterion(
        "cracks_minor",
        "شقوق دقيقة أو سقوط طلاء",
        "Fissures fines ou chute d'enduit",
        "Hairline cracks or fallen plaster",
        ALL,
        "yellow",
    ),
    Criterion(
        "falling",
        "عناصر مهددة بالسقوط (شرفة، حاجز، خزان سطح)",
        "Éléments menaçant de tomber (balcon, garde-corps, réservoir)",
        "Elements that may fall (balcony, parapet, roof tank)",
        ALL,
        "yellow",
    ),
    Criterion(
        "stairs", "الدرج أو المخرج غير آمن", "Escalier ou sortie non sûrs", "Unsafe stairs or exit", ALL, "yellow"
    ),
    Criterion(
        "inside_unseen",
        "الداخل لم يُفحص (لا دخول)",
        "Intérieur non inspecté (pas d'accès)",
        "Inside not inspected (no entry)",
        ALL,
        "info",
    ),
    # earthquake, flood, landslide
    Criterion(
        "slope",
        "انزلاق أرضي أو هبوط يهدد المبنى",
        "Glissement ou affaissement menaçant le bâtiment",
        "Landslide or subsidence threatening the building",
        ("earthquake", "flood", "storm", "other"),
        "red",
    ),
    Criterion(
        "scour",
        "تجويف تحت الأساس أو انجراف التربة حوله",
        "Affouillement sous les fondations",
        "Scour under the foundation",
        ("flood", "storm"),
        "red",
    ),
    Criterion(
        "water_line",
        "ماء دخل الطابق الأرضي (أكثر من 50 سم)",
        "Eau au rez-de-chaussée (plus de 50 cm)",
        "Water on the ground floor (over 50 cm)",
        ("flood", "storm"),
        "yellow",
    ),
    Criterion(
        "utilities",
        "الكهرباء أو الغاز في طابق مغمور أو محترق",
        "Électricité ou gaz dans un étage inondé ou brûlé",
        "Power or gas in a flooded or burnt floor",
        ("flood", "forest_fire", "earthquake", "technological"),
        "yellow",
    ),
    # large fires (forest reaching houses, urban, industrial)
    Criterion(
        "burnt_frame",
        "الهيكل الحامل احترق أو تشوّه",
        "Structure porteuse brûlée ou déformée",
        "Load-bearing frame burnt or deformed",
        ("forest_fire", "technological", "other"),
        "red",
    ),
    Criterion(
        "roof_down",
        "السقف سقط أو احترق كليا",
        "Toiture effondrée ou entièrement brûlée",
        "Roof fallen or fully burnt",
        ("forest_fire", "storm", "technological", "other"),
        "red",
    ),
    Criterion(
        "spalling",
        "تقشّر الخرسانة وظهور الحديد من الحرارة",
        "Éclatement du béton, armatures visibles",
        "Concrete spalling, steel exposed by the heat",
        ("forest_fire", "technological", "other"),
        "red",
    ),
    Criterion(
        "roof_part",
        "السقف محترق أو مقتلع جزئيا",
        "Toiture partiellement brûlée ou arrachée",
        "Roof partly burnt or torn off",
        ("forest_fire", "storm", "technological"),
        "yellow",
    ),
    Criterion(
        "soot",
        "دخان وسخام بالداخل: تهوية وتنظيف قبل السكن",
        "Fumée et suie à l'intérieur : aérer et nettoyer",
        "Smoke and soot inside: air and clean first",
        ("forest_fire", "technological"),
        "yellow",
    ),
    Criterion(
        "embers",
        "بؤر قابلة للاشتعال ملاصقة للمبنى (حطب، أعشاب)",
        "Combustibles collés au bâtiment (bois, herbes)",
        "Fuel against the building (wood, grass)",
        ("forest_fire",),
        "yellow",
    ),
    # explosion
    Criterion(
        "blast_walls",
        "جدران أو سقوف مدفوعة بالانفجار",
        "Murs ou plafonds soufflés par l'explosion",
        "Walls or ceilings pushed by the blast",
        ("technological",),
        "red",
    ),
    Criterion(
        "glass",
        "زجاج ونوافذ وأبواب مكسورة",
        "Vitres, fenêtres et portes brisées",
        "Broken glass, windows and doors",
        ("technological", "storm"),
        "yellow",
    ),
)
BY_KEY = {c.key: c for c in GRID}


def opens(kind: str) -> bool:
    """Whether an axis of this kind opens the cards (a health crisis does not)."""
    return kind in KINDS


def criteria_for(kind: str) -> list[Criterion]:
    return [c for c in GRID if kind in c.kinds]


def suggest(kind: str, seen: Iterable[str]) -> tuple[Colour, list[str]]:
    """The colour the grid suggests and the criteria behind it: a red criterion makes red, a yellow one yellow; the
    inside not seen caps the card at yellow (a look from outside cannot clear a building)."""
    asked = {c.key for c in criteria_for(kind)}
    yes = [k for k in dict.fromkeys(seen) if k in asked]
    reds = [k for k in yes if BY_KEY[k].tone == "red"]
    if reds:
        return "red", reds
    yellows = [k for k in yes if BY_KEY[k].tone == "yellow"]
    if yellows:
        return "yellow", yellows
    if "inside_unseen" in yes:
        return "yellow", ["inside_unseen"]
    return "green", []


def unknown_criteria(kind: str, seen: Iterable[str]) -> list[str]:
    asked = {c.key for c in criteria_for(kind)}
    return [k for k in seen if k not in asked]


def card_errors(
    *,
    colour: str,
    suggested: str,
    reason: str | None,
    photos: int,
    accuracy_m: float | None,
    pinned: bool,
    restriction: str | None,
) -> list[str]:
    """What keeps a card from being kept (codes, read by the phone before it sends and by the server)."""
    errors: list[str] = []
    if RANK[colour] < RANK[suggested] and not (reason or "").strip():
        errors.append("lighter_needs_reason")
    if colour in ("yellow", "red") and photos < 1:
        errors.append("photo_required")
    if not pinned and (accuracy_m is None or accuracy_m > GPS_MAX_ACCURACY_M):
        errors.append("pin_on_map")
    if colour == "yellow" and not (restriction or "").strip():
        errors.append("restriction_required")
    return errors


def metres(a: tuple[float, float], b: tuple[float, float]) -> float:
    dy = (a[0] - b[0]) * 111_320
    dx = (a[1] - b[1]) * 111_320 * math.cos(math.radians(a[0]))
    return math.hypot(dx, dy)


def same_address(a: str, b: str) -> bool:
    return normalise(a) == normalise(b)


def people(dwellings: int) -> int:
    return round(dwellings * PEOPLE_PER_DWELLING)


def out_of_home(use: str, colour: str, habitable: bool) -> bool:
    """A dwelling no one may sleep in tonight: red, or yellow «no night»."""
    return use == "home" and (colour == "red" or (colour == "yellow" and not habitable))


# ---------------------------------------------------------------- AI 1: a dictated note read into criteria (rules)

# Words of the leader (Modern Standard Arabic, Tunisian Derja in Arabic and Latin script, French), normalised by
# ``decision.orders.normalise``. Exact when a word is known, silent otherwise; the local model reads the rest.
LEXICON: dict[str, tuple[str, ...]] = {
    "collapse": (
        "انهار",
        "منهار",
        "انهيار",
        "طاحت الدار",
        "الدار طاحت",
        "effondrement",
        "maison effondree",
        "batiment effondre",
        "ecroule",
        "dar tahet",
    ),
    "lean": ("مايل", "مائل", "ميلان", "ميلت", "انزاح", "penche", "incline", "mayel"),
    "cracks_major": (
        "شقة كبيرة",
        "شقوق كبيرة",
        "شق كبير",
        "شقوق عريضة",
        "مشقوق برشا",
        "fissure large",
        "lezarde",
        "grosse fissure",
        "chakka kbira",
    ),
    "hazmat": ("غاز", "قارورة", "بونبة", "تسرب", "مواد خطرة", "gaz", "bouteille", "fuite", "bonba"),
    "cracks_minor": (
        "شقوق صغيرة",
        "شقوق دقيقة",
        "شقة صغيرة",
        "الدهن طاح",
        "الطلاء",
        "fissure fine",
        "microfissure",
        "enduit",
    ),
    "falling": ("شرفة", "بالكون", "خزان", "الحاجز", "يطيح", "balcon", "garde corps", "reservoir", "citerne"),
    "stairs": ("الدروج", "الدرج", "المدرج", "escalier", "sortie bloquee"),
    "inside_unseen": ("ما دخلناش", "لم ندخل", "ما نجموش ندخلو", "pas entre", "pas d'acces", "sans acces"),
    "slope": ("انزلاق", "هبوط", "الأرض هبطت", "glissement", "affaissement"),
    "scour": ("تجويف", "الساس", "الأساس", "جرف", "الماء هز التراب", "affouill", "fondation", "sas"),
    "water_line": (
        "الماء دخل",
        "الماء طلع",
        "الماء وصل",
        "مية دخلت",
        "متر ماء",
        "eau au rez",
        "inonde",
        "inondee",
        "lma dkhal",
    ),
    "utilities": ("الكهرباء", "الضو", "الكونتور", "electricite", "compteur", "dhaw"),
    "burnt_frame": (
        "الهيكل احترق",
        "الأعمدة احترقت",
        "الخشب الحامل",
        "charpente",
        "structure brulee",
        "poteaux brules",
    ),
    "roof_down": ("السقف طاح", "السقف سقط", "السقف احترق كامل", "toiture effondree", "toit effondre", "sa9f tah"),
    "spalling": ("الحديد بان", "الحديد ظاهر", "الخرسانة تقشرت", "eclatement", "fers apparents", "armature"),
    "roof_part": ("جزء من السقف", "القرمود", "السقف تقلع", "tuiles", "toiture arrachee", "toit partiellement"),
    "soot": ("سخام", "الدخان", "الدخان داخل", "suie", "fumee"),
    "embers": ("حطب", "حشيش", "الأعشاب لاصقة", "bois colle", "herbes seches", "broussailles"),
    "blast_walls": ("الانفجار دفع", "الحيط اندفع", "الجدار اندفع", "souffle", "mur pousse", "explosion"),
    "glass": ("البلار", "بلور", "الزجاج", "الشبابك تكسرت", "vitres", "fenetres cassees", "blar"),
}


def _norm(text: str) -> str:
    """``normalise`` with the Latin accents removed (a dictated «effondrée» reads as «effondree»)."""
    decomposed = unicodedata.normalize("NFKD", normalise(text))
    return "".join(
        ch for ch in decomposed if not (unicodedata.combining(ch) and ch.isascii() is False and ord(ch) < 0x0600)
    )


_NORMAL_LEXICON = {k: tuple(_norm(w) for w in words) for k, words in LEXICON.items()}
_NEGATION = re.compile(r"(?:^|\s)(?:لا|ما|مافماش|ما فماش|pas de|aucun|sans|non)\s+\S*\s*$")


def read_rules(kind: str, text: str) -> list[str]:
    """The criteria of the grid for ``kind`` that the words of the note name; a word just after a negation is skipped
    («ما فماش غاز»)."""
    t = _norm(text)
    asked = [c.key for c in criteria_for(kind)]
    found: list[str] = []
    for key in asked:
        for word in _NORMAL_LEXICON.get(key, ()):
            at = t.find(word)
            if at < 0:
                continue
            if _NEGATION.search(t[max(0, at - 14) : at]):
                continue
            found.append(key)
            break
    # a fallen roof is not also «a part of the roof»
    if "roof_down" in found and "roof_part" in found:
        found.remove("roof_part")
    if "cracks_major" in found and "cracks_minor" in found:
        found.remove("cracks_minor")
    return found


# ---------------------------------------------------------------- the room's figures


@dataclass(slots=True)
class Row:
    """The latest state of one building, as the summaries read it."""

    number: int
    use: str
    colour: str
    habitable: bool
    dwellings: int
    sector: str | None
    lat: float
    lon: float
    address: str


@dataclass(slots=True)
class SectorFigures:
    name: str
    estimated: int | None
    done: int = 0
    red: int = 0
    yellow: int = 0
    green: int = 0
    out_dwellings: int = 0


def by_sector(rows: Sequence[Row], estimated: dict[str, int]) -> list[SectorFigures]:
    sectors: dict[str, SectorFigures] = {n: SectorFigures(n, e) for n, e in estimated.items()}
    for r in rows:
        name = r.sector or "—"
        s = sectors.setdefault(name, SectorFigures(name, estimated.get(name)))
        s.done += 1
        setattr(s, r.colour, getattr(s, r.colour) + 1)
        if out_of_home(r.use, r.colour, r.habitable):
            s.out_dwellings += r.dwellings
    return list(sectors.values())


# ---------------------------------------------------------------- AI 4: what is not visited yet (an estimate)


@dataclass(slots=True)
class Range:
    low: int
    high: int


@dataclass(slots=True)
class Estimate:
    """The whole axis once every expected building is seen: the counted part plus the unvisited part, extrapolated per
    neighbourhood from what its teams saw (a Wilson interval at 90 %), never written as a count."""

    covered: bool
    expected_buildings: int
    seen_buildings: int
    red: Range
    yellow: Range
    people_out: Range
    sectors_without_estimate: list[str] = field(default_factory=list)


Z90 = 1.645


def _wilson(k: int, n: int) -> tuple[float, float]:
    if n == 0:
        return 0.0, 1.0
    p = k / n
    d = 1 + Z90**2 / n
    c = p + Z90**2 / (2 * n)
    m = Z90 * math.sqrt(p * (1 - p) / n + Z90**2 / (4 * n * n))
    return max(0.0, (c - m) / d), min(1.0, (c + m) / d)


def estimate(sectors: Sequence[SectorFigures], min_seen: int = 5) -> Estimate:
    totals = SectorFigures("*", None)
    for s in sectors:
        totals.done += s.done
        totals.red += s.red
        totals.yellow += s.yellow
        totals.out_dwellings += s.out_dwellings
    red_lo = red_hi = totals.red
    yel_lo = yel_hi = totals.yellow
    out_lo = out_hi = totals.out_dwellings
    expected = 0
    missing: list[str] = []
    for s in sectors:
        if s.estimated is None:
            missing.append(s.name)
            expected += s.done
            continue
        expected += max(s.estimated, s.done)
        left = max(0, s.estimated - s.done)
        if not left:
            continue
        # a neighbourhood barely seen borrows the rate of the whole axis
        src = s if s.done >= min_seen else totals
        if src.done == 0:
            continue
        r = _wilson(src.red, src.done)
        y = _wilson(src.yellow, src.done)
        per_building_out = src.out_dwellings / src.done
        red_lo += math.floor(left * r[0])
        red_hi += math.ceil(left * r[1])
        yel_lo += math.floor(left * y[0])
        yel_hi += math.ceil(left * y[1])
        out_lo += math.floor(left * per_building_out * 0.75)
        out_hi += math.ceil(left * per_building_out * 1.25)
    return Estimate(
        covered=totals.done >= min_seen and expected > 0,
        expected_buildings=expected,
        seen_buildings=totals.done,
        red=Range(red_lo, red_hi),
        yellow=Range(yel_lo, yel_hi),
        people_out=Range(people(out_lo), people(out_hi)),
        sectors_without_estimate=missing,
    )


# ---------------------------------------------------------------- AI 3: where to go next


@dataclass(slots=True)
class Priority:
    sector: str
    rank: int
    left: int
    damage_rate: float
    expected_red: float
    sensitive: int
    reason: str


def priorities(sectors: Sequence[SectorFigures], sensitive_left: dict[str, int] | None = None) -> list[Priority]:
    """The neighbourhoods still to visit, the most likely damage first: the buildings left times the share of red and
    yellow its teams saw (a neighbourhood not seen yet takes the rate of the whole axis), plus a weight for the schools
    and health places of the exposure layer not yet seen there. A proposal for the head of the axis, not an order."""
    sensitive_left = sensitive_left or {}
    seen = sum(s.done for s in sectors)
    bad = sum(s.red + s.yellow for s in sectors)
    red = sum(s.red for s in sectors)
    axis_rate = (bad + 1) / (seen + 2)
    axis_red = (red + 1) / (seen + 2)
    out: list[Priority] = []
    for s in sectors:
        if s.estimated is None:
            continue
        left = max(0, s.estimated - s.done)
        if left == 0:
            continue
        rate = (s.red + s.yellow + 1) / (s.done + 2) if s.done >= 3 else axis_rate
        red_rate = (s.red + 1) / (s.done + 2) if s.done >= 3 else axis_red
        sens = sensitive_left.get(s.name, 0)
        score = left * (rate + red_rate) + 25 * sens
        if s.done == 0:
            reason = f"not_visited:{left}"
        else:
            reason = f"left:{left}:of:{s.estimated}:red:{s.red}"
        out.append(Priority(s.name, 0, left, round(rate, 3), round(left * red_rate, 1), sens, reason))
        out[-1].rank = round(score * 10)
    out.sort(key=lambda p: -p.rank)
    for i, p in enumerate(out, 1):
        p.rank = i
    return out


# ---------------------------------------------------------------- AI 5: quality


@dataclass(slots=True)
class CardFacts:
    building: int
    leader: str
    leader_name: str | None
    address: str
    lat: float
    lon: float
    colour: str
    suggested: str
    pinned: bool


@dataclass(slots=True)
class Flag:
    kind: Literal["near_other", "lighter_often", "sensitive_open", "pinned"]
    buildings: list[int]
    detail: str


def quality(
    cards: Sequence[CardFacts], latest: Sequence[Row], lighter_share: float = 0.3, min_cards: int = 5
) -> list[Flag]:
    """Questions for the room, never corrections: two buildings under different addresses closer than one building
    (one building twice?), a leader who often chooses lighter than the grid, a building pinned by hand."""
    flags: list[Flag] = []
    rows = list(latest)
    for i, a in enumerate(rows):
        for b in rows[i + 1 :]:
            if metres((a.lat, a.lon), (b.lat, b.lon)) <= SAME_BUILDING_M and not same_address(a.address, b.address):
                flags.append(Flag("near_other", [a.number, b.number], f"{a.address} / {b.address}"))
    per_leader: dict[str, list[CardFacts]] = {}
    for c in cards:
        per_leader.setdefault(c.leader, []).append(c)
    for _, mine in per_leader.items():
        lighter = [c for c in mine if RANK[c.colour] < RANK[c.suggested]]
        if len(mine) >= min_cards and len(lighter) / len(mine) >= lighter_share:
            name = mine[0].leader_name or "—"
            flags.append(
                Flag("lighter_often", sorted({c.building for c in lighter}), f"{name}:{len(lighter)}:{len(mine)}")
            )
    pinned = sorted({c.building for c in cards if c.pinned})
    if pinned:
        flags.append(Flag("pinned", pinned, str(len(pinned))))
    return flags


# ---------------------------------------------------------------- AI 6: the brief of the situation report


def brief(
    axis_number: str,
    counts: dict[str, int],
    sectors: Sequence[SectorFigures],
    people_out: int,
    shelter_free: int | None,
    sensitive: Sequence[tuple[str, str, str]],
    last_hour: dict[str, int],
) -> str:
    """The paragraph the room may paste in its situation report (Arabic, the language of the reports): figures only,
    each one from the cards; the writer edits it."""
    total = sum(counts.values())
    if total == 0:
        return f"المباني ({axis_number}): لم تصل بطاقة تقييم بعد."
    named = [s for s in sectors if s.done]
    parts = [
        f"المباني ({axis_number}): قيّمت الفرق {total} مبنى في {len(named)} "
        f"{'حي' if len(named) == 1 else 'أحياء'} ({counts['red']} أحمر، {counts['yellow']} أصفر، "
        f"{counts['green']} أخضر)."
    ]
    if any(last_hour.values()):
        parts.append(
            f"في الساعة الأخيرة: +{last_hour.get('red', 0)} أحمر، +{last_hour.get('yellow', 0)} أصفر، "
            f"+{last_hour.get('green', 0)} أخضر."
        )
    if people_out:
        line = f"حوالي {people_out} شخصا دون مبيت"
        if shelter_free is not None:
            gap = people_out - shelter_free
            line += f"، والأماكن الشاغرة في الإيواء {shelter_free}" + (f"، أي عجز بحوالي {gap}" if gap > 0 else "")
        parts.append(line + ".")
    for use, address, colour in sensitive[:3]:
        parts.append(f"{use} {address}: {'أحمر' if colour == 'red' else 'أصفر'}.")
    left = [s for s in sectors if s.estimated and s.done < s.estimated]
    if left:
        worst = min(left, key=lambda s: s.done / s.estimated if s.estimated else 1)
        parts.append(f"التقدّم الأضعف: {worst.name} ({worst.done} من {worst.estimated}).")
    return " ".join(parts)
