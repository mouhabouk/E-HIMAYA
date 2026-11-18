"""The rules of the continuous training as pure functions (OS16, additions/40-staff-training).

Nothing here reads the database: the quiz drawn for an attempt, its score and the paragraphs to review, when a lesson
is assigned before a certificate ends, reminded and reported to the head of the centre, and the state of an
assignment in the results sheet of a period.
"""

import random
import re
import unicodedata
from collections.abc import Iterable, Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Any

VISIBILITY = ("shown", "hidden", "withdrawn")
ASSIGN_REASONS = ("cert", "campaign", "induction", "suggested", "manual")
MEDIA_TYPES: dict[str, frozenset[str]] = {
    "video": frozenset({"video/mp4", "video/quicktime", "video/webm"}),
    "pdf": frozenset({"application/pdf"}),
}
# [SIM] until the Office fixes its own: a training video is short, its original may be large.
MEDIA_MAX_BYTES = {"video": 2 * 1024**3, "pdf": 100 * 1024**2}
VIDEO_MAX_S = 5 * 60
PARAGRAPHS_MAX = 12
TOPIC_DEPTH_MAX = 3
OPTIONS_MIN, OPTIONS_MAX = 2, 6
LESSON_QUESTIONS_MIN = 3


@dataclass(frozen=True)
class Rules:
    """The rules in force for one lesson: its own, or the national ones."""

    pass_pct: int
    quiz_size: int
    max_attempts: int
    validity_months: int


def rules_of(setting: Any, lesson: Any | None = None) -> Rules:
    def pick(name: str) -> int:
        own = getattr(lesson, name, None) if lesson is not None else None
        return int(own if own is not None else getattr(setting, name))

    return Rules(pick("pass_pct"), pick("quiz_size"), pick("max_attempts"), pick("validity_months"))


# ---------------------------------------------------------------- the quiz


def draw(question_ids: Sequence[str], size: int, seed: str) -> list[str]:
    """The questions of one attempt: ``size`` of the lesson's, in an order fixed by ``seed`` (the phone draws the same
    with the same seed; another attempt draws others)."""
    rng = random.Random(seed)  # noqa: S311 (not a secret: the order of a quiz)
    ids = sorted(question_ids)
    rng.shuffle(ids)
    return ids[: max(1, min(size, len(ids)))]


@dataclass(frozen=True)
class Score:
    pct: int
    passed: bool
    right: int
    total: int
    # The paragraphs of the lesson that explain the wrong answers, to review before the next attempt.
    review: tuple[int, ...]


def score(answers: Iterable[dict[str, Any]], pass_pct: int) -> Score:
    """Each answer carries ``correct`` (the right option of the version answered), ``choice`` and ``paragraph``."""
    right = total = 0
    review: list[int] = []
    for a in answers:
        total += 1
        if a.get("choice") is not None and a.get("choice") == a.get("correct"):
            right += 1
        elif isinstance(a.get("paragraph"), int) and a["paragraph"] not in review:
            review.append(a["paragraph"])
    pct = round(100 * right / total) if total else 0
    return Score(pct, total > 0 and pct >= pass_pct, right, total, tuple(sorted(review)))


# ---------------------------------------------------------------- certificates


@dataclass(frozen=True)
class CertStep:
    assign: bool
    due: date
    remind: bool
    alert: bool


def cert_step(today: date, expires: date, assign_days: int, remind_days: int, alert_days: int) -> CertStep:
    """Where a certificate stands today: a lesson is assigned ``assign_days`` before it ends with a due date
    ``alert_days`` before; the agent is reminded ``remind_days`` before; the head is told once the due date passed."""
    due = expires - timedelta(days=alert_days)
    left = (expires - today).days
    return CertStep(
        assign=0 <= left <= assign_days,
        due=due,
        remind=left <= remind_days,
        alert=today > due,
    )


def done_recently(passed_on: date | None, today: date, validity_months: int) -> bool:
    """A lesson passed within its validity is not assigned again."""
    return passed_on is not None and today < passed_on + timedelta(days=round(validity_months * 30.44))


def lesson_fits(lesson_skills: Sequence[str], min_level: int, agent_skills: dict[str, int]) -> str | None:
    """The speciality of the agent a lesson is for (the first one, at its level), or None."""
    for key in lesson_skills:
        if key in agent_skills and agent_skills[key] >= min_level:
            return key
    return None


# ---------------------------------------------------------------- the results sheet


def sheet_state(state: str, due: date | None, done_on: date | None, attempts: int, today: date) -> str:
    """One line of the results sheet: done in time, done late, late, not started, in progress, cancelled."""
    if state == "cancelled":
        return "cancelled"
    if state == "done":
        return "done_late" if due is not None and done_on is not None and done_on > due else "done"
    if due is not None and today > due:
        return "late"
    return "in_progress" if attempts else "not_started"


SHEET_STATES = ("done", "done_late", "late", "in_progress", "not_started", "cancelled")


# ---------------------------------------------------------------- recurring difficulties in intervention reports


def fold(text: str) -> str:
    """Arabic and Latin text folded for matching: no diacritics, unified alef, ya and ta marbuta, lower case."""
    t = unicodedata.normalize("NFKD", text)
    t = "".join(c for c in t if not unicodedata.combining(c) and c != "ـ")
    t = re.sub("[إأآا]", "ا", t).replace("ى", "ي").replace("ة", "ه")
    return t.lower()


# [SIM] (until the school gives its own list): the difficulties the room meets in intervention reports, the
# speciality concerned (none: every agent), and the words that name them. The key is the key of the library's axis
# (``training.topic``) the proposed campaign draws its lessons from.
TOPICS: tuple[tuple[str, str, str, tuple[str, ...]], ...] = (
    ("cpr_child", "الإنعاش عند الطفل والرضيع", "advanced_first_aid", ("انعاش طفل", "رضيع", "ضغطات", "rcp enfant")),
    ("ev_fire", "حرائق المركبات الكهربائية", "", ("كهربائيه", "بطاريه ليثيوم", "ليثيوم", "vehicule electrique")),
    ("highway", "التموقع على الطريق السيارة", "heavy_driver", ("الطريق السياره", "اشارات تحذير", "autoroute")),
    ("building_fire", "التهوية التكتيكية والدخان", "", ("تهويه", "دخان كثيف", "ventilation")),
    ("hazmat_id", "التعرّف على المواد الخطرة", "hazmat", ("ماده خطره", "لوحه الخطر", "tmd", "matiere dangereuse")),
    ("water", "الإنقاذ من الشاطئ", "swift_water", ("غرق", "انقاذ بحري", "noyade")),
)


def topics_in(text: str) -> list[str]:
    folded = fold(text)
    return [key for key, _, _, words in TOPICS if any(fold(w) in folded for w in words)]


def recurring(texts: Iterable[str], threshold: int) -> dict[str, int]:
    """The topics named by at least ``threshold`` reports (each report counts once per topic)."""
    counts: dict[str, int] = {}
    for text in texts:
        for key in set(topics_in(text)):
            counts[key] = counts.get(key, 0) + 1
    return {k: n for k, n in counts.items() if n >= threshold}


# ---------------------------------------------------------------- the axes of the library


def subtree(parents: dict[Any, Any], root: Any) -> set[Any]:
    """An axis and every axis under it (``parents``: id -> parent id)."""
    out = {root}
    grew = True
    while grew:
        grew = False
        for child, parent in parents.items():
            if parent in out and child not in out:
                out.add(child)
                grew = True
    return out


def depth(parents: dict[Any, Any], node: Any) -> int:
    """1 for a root axis; a cycle counts as too deep."""
    n, seen = 0, set()
    while node is not None and node not in seen:
        seen.add(node)
        n += 1
        node = parents.get(node)
    return n if node is None else TOPIC_DEPTH_MAX + 1


def live_topics(parents: dict[Any, Any], shown: set[Any]) -> set[Any]:
    """The axes the agents see: shown, with every axis above them shown."""
    out = set()
    for node in parents:
        cur, ok, seen = node, True, set()
        while cur is not None and cur not in seen:
            seen.add(cur)
            if cur not in shown:
                ok = False
                break
            cur = parents.get(cur)
        if ok:
            out.add(node)
    return out


def in_live_topic(topic_ids: Sequence[Any], live: set[Any]) -> bool:
    """Content without an axis stays visible («دون محور»); content in axes shows once one of them is live."""
    return not topic_ids or any(t in live for t in topic_ids)
