"""The large centre screen, OS17 (Yamen 2026-11-17; additions/35-centre-screen, docs/phase-os17/design-os17.md).

A television in a centre (or in the regional operations room) shows, read only, the vehicles and their states, the
ongoing interventions, the duty and the weather, and a full-screen «خروج» when a new order reaches one of its vehicles.
It opens without an agent's sign-in: the television shows a short code, a room chief types it in the dashboard
(«الأسطول › شاشات العرض»), and the platform hands that one device a token of its own, stored as a fingerprint only and
revoked at once from the same tab.

Pure values here: codes, fingerprints, the settings of a screen and the way a name is shown on it.
"""

import hashlib
import hmac
import re
import secrets
from datetime import timedelta
from typing import Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.core.config import get_settings
from app.core.security import Role

# The administrator's axis (ideas.py) and the catalogue key whose chain decides whether a device may still read.
AXIS = "idea.centre_screen"
DISPLAY_KEY = "fleet.screens_display"

# Who sees the tab and who pairs or revokes a screen (the rooms, the centre chief; the administrator revokes too).
READ_ROLES = frozenset({Role.OPERATOR, Role.OPS_MANAGER, Role.FIELD_COMMANDER, Role.SYSADMIN})
MANAGE_ROLES = frozenset({Role.OPS_MANAGER, Role.FIELD_COMMANDER, Role.SYSADMIN})

# A code the room chief reads from across the room: no 0/O, 1/I/L. Six characters shown as «K7Q-4M2».
ALPHABET = "ABCDEFGHJKMNPQRSTUVWXYZ23456789"
CODE_LENGTH = 6
PAIRING_TTL = timedelta(minutes=10)
# The «خروج» banner: an order younger than this is announced (the screen keeps it 45 s, once per order).
DISPATCH_WINDOW = timedelta(minutes=3)
# A vehicle position older than this is not drawn on the screen's map.
POSITION_MAX_AGE = timedelta(minutes=30)
# The device's «last seen» is written at most this often.
SEEN_EVERY = timedelta(seconds=60)

# «national»: the central room's own screen (Yamen 2026-11-17), its news and a summary of every gouvernorat.
Content = Literal["centre", "gouvernorat", "national"]
CONTENTS: tuple[str, ...] = ("centre", "gouvernorat")


def _key(label: bytes) -> bytes:
    secret = get_settings().anon_pseudonym_secret.get_secret_value().encode()
    return hmac.new(secret, b"ehimaya.screen." + label, hashlib.sha256).digest()


def fingerprint(value: str) -> str:
    """What is stored of a code, a pairing secret or a device token (never the value itself)."""
    return hmac.new(_key(b"secret.v1"), value.encode(), hashlib.sha256).hexdigest()


def new_code() -> str:
    return "".join(secrets.choice(ALPHABET) for _ in range(CODE_LENGTH))


def normalise_code(raw: str) -> str | None:
    """«k7q 4m2», «K7Q-4M2» → «K7Q4M2»; None when it cannot be a code."""
    code = re.sub(r"[\s\-_.]", "", raw).upper()
    if len(code) != CODE_LENGTH or any(c not in ALPHABET for c in code):
        return None
    return code


def shown_code(code: str) -> str:
    return f"{code[:3]}-{code[3:]}"


def new_secret() -> str:
    return secrets.token_urlsafe(32)


Page = Literal["board", "map"]
# Text on background, from the tokens of docs/design-system.md §2.1 (contrast: navy 9.2, red 5.2, green 5.0, purple 7.3,
# ink on amber 8.6, white on ink 16.1, ink on white 16.1, white on teal 4.9).
TICKER_THEMES: dict[str, tuple[str, str]] = {
    "navy": ("#FFFFFF", "#1F3FA0"),
    "red": ("#FFFFFF", "#D7141A"),
    "green": ("#FFFFFF", "#188038"),
    "purple": ("#FFFFFF", "#7838A0"),
    "teal": ("#FFFFFF", "#00806A"),
    "amber": ("#182038", "#F5B400"),
    "night": ("#FFFFFF", "#182038"),
    "light": ("#182038", "#FFFFFF"),
}
TickerTheme = Literal["navy", "red", "green", "purple", "teal", "amber", "night", "light"]
Night = Literal["auto", "always", "never"]
Names = Literal["full", "initials", "hidden"]


class ScreenSettings(BaseModel):
    """What one screen shows and how (the «ربط شاشة» window and the «إعدادات» of a screen)."""

    model_config = ConfigDict(extra="forbid")

    # The pages it turns through; «dispatch only» is an empty list with ``dispatch`` on (a garage screen).
    pages: list[Page] = Field(default_factory=lambda: list[Page](["board", "map"]), max_length=2)
    seconds: int = Field(default=20, ge=10, le=120)
    dispatch: bool = True
    sound: bool = True
    night: Night = "auto"
    names: Names = "initials"
    # The language of the screen: its words, and the way the news bar moves (from the left in Arabic, from the right
    # in French and English: the start of a line always comes in first).
    lang: Literal["ar", "fr", "en"] = "ar"
    # The colours of the news bar (Yamen 2026-11-17: «بتناسق بين الألوان»): a pair of the design system, text and
    # background, each checked at 4.5:1 or more, chosen by the room; and its speed.
    ticker_theme: TickerTheme = "navy"
    ticker_speed: Literal["slow", "normal", "fast"] = "normal"
    # Its size (Yamen 2026-11-17: «اختيار عرض للشريط بتناسق بين المحتوى»): the bar's height and letters follow the
    # board's own text (small as the cards' text, large as their titles); the board gives it the room it takes.
    ticker_size: Literal["small", "medium", "large"] = "medium"
    # The day's programme of the centre (the activities of the duty schedule, «البرنامج اليومي»).
    programme: bool = True

    @field_validator("pages")
    @classmethod
    def _unique(cls, pages: list[str]) -> list[str]:
        return list(dict.fromkeys(pages))


def shown_name(name: str | None, mode: str) -> str | None:
    """A team leader's name as the screen shows it: full, «م. الطرابلسي», or nothing."""
    if not name or mode == "hidden":
        return None
    name = " ".join(name.split())
    if mode == "full":
        return name
    parts = name.split(" ")
    if len(parts) == 1:
        return parts[0]
    return f"{parts[0][0]}. {parts[-1]}"


def step_of(status: str, left_scene: bool, at_hospital: bool) -> str:
    """The step of an active order: ordered, en_route, on_scene, then leaving the scene or at the hospital."""
    if status == "on_scene" and at_hospital:
        return "at_hospital"
    if status == "on_scene" and left_scene:
        return "left_scene"
    return status


# What a room agent writes for the screens: a card on the board («معطيات مهمة»), or a line of the news bar.
# The kinds of what the room writes (Yamen 2026-11-17): a list the managers extend, each pinned on the board or a line
# of the news bar, with a design-system tone and icon. The built-in ones are seeded by the migration; «alert» also
# names the published alerts of the gouvernorat that run first in the bar.
Place = Literal["pinned", "ticker"]
TONES: tuple[str, ...] = ("red", "navy", "purple", "green", "amber", "teal", "sky", "orange", "slate")
ICONS: tuple[str, ...] = (
    "warning",
    "campaign",
    "policy",
    "description",
    "schedule",
    "keep",
    "groups",
    "calendarMonth",
    "localFireDepartment",
    "medicalServices",
    "healthAndSafety",
    "water",
    "map",
    "localShipping",
    "crisisAlert",
)
Tone = Literal["red", "navy", "purple", "green", "amber", "teal", "sky", "orange", "slate"]
IconName = Literal[
    "warning",
    "campaign",
    "policy",
    "description",
    "schedule",
    "keep",
    "groups",
    "calendarMonth",
    "localFireDepartment",
    "medicalServices",
    "healthAndSafety",
    "water",
    "map",
    "localShipping",
    "crisisAlert",
]
# key, (ar, fr, en), place, tone, icon
BUILTIN_KINDS: tuple[tuple[str, tuple[str, str, str], str, str, str], ...] = (
    (
        "central_directive",
        ("توجيهات قيادية من القاعة المركزية", "Directive de la salle centrale", "Directive from the central room"),
        "ticker",
        "red",
        "crisisAlert",
    ),
    ("alert", ("تنبيه", "Alerte", "Alert"), "ticker", "red", "warning"),
    ("handover", ("تسليم المناوبة", "Relève", "Handover"), "ticker", "teal", "schedule"),
    (
        "leader_instruction",
        ("تعليمات رئيس الفرقة", "Consigne du chef d'équipe", "Team leader's instruction"),
        "ticker",
        "purple",
        "groups",
    ),
    (
        "director_instruction",
        ("تعليمات المدير الجهوي", "Consigne du directeur régional", "Regional director's instruction"),
        "ticker",
        "navy",
        "policy",
    ),
    ("news", ("خبر", "Info", "News"), "ticker", "sky", "campaign"),
    ("info", ("معلومة", "Information", "Information"), "ticker", "slate", "description"),
    ("pinned", ("معطى مهم", "À retenir", "Key fact"), "pinned", "amber", "keep"),
)
KIND_NAME_MAX = 40
# The central room's urgent axis («توجيهات قيادية من القاعة المركزية»), and how many of its lines lead the board.
DIRECTIVE_KEY = "central_directive"
MAX_DIRECTIVES = 3
LANGS: tuple[str, ...] = ("ar", "fr", "en")
TEXT_MAX = 280
MAX_PINNED = 6
MAX_TICKER = 20


def text_in(text: dict[str, str], lang: str) -> str:
    """The text of the screen's language, else the Arabic one."""
    return (text.get(lang) or text.get("ar") or "").strip()
