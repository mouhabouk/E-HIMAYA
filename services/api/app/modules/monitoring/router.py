"""The monitoring dashboards (Grafana) inside the platform (Yamen, 2026-12-07: «تطوير Grafana وتعتمد فيه المعطيات
المجمعة من قبل Prometheus»; docs/monitoring/grafana.md).

Grafana runs in the profile "monitoring" of compose.prod.yml, on its own host name (GRAFANA_HOST), and reads the
Prometheus of the same profile (and Loki of the profile "logs"). Its dashboards are code (infra/grafana/dashboards,
built by infra/grafana/build.py). The dashboard shows them where they help, each place a key of the permissions
catalogue that the system administrator reveals or withholds:

* ``system_logs.grafana``: every dashboard, in the system logs page (system and security administrators);
* ``command.grafana``: the platform pulse in the command screen (the governor, the minister, the rooms);
* ``map.room_grafana``: the platform pulse on the operations room wall view (the large screen of the room).

Nobody signs in to Grafana with a password of its own: Grafana signs in through Keycloak (staff realm, second factor)
and asks ``GET /api/v1/monitoring/grafana-user`` who the person is. The answer gives the Grafana role from the places
the catalogue leaves to that person (Admin for the system administrator, Viewer otherwise); a person with none of
them is refused, so hiding the three keys closes Grafana too.
"""

from dataclasses import dataclass
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel

from app.core.config import get_settings
from app.core.security import CurrentPrincipal, Principal, Role, require_roles
from app.modules.features import service as features
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff/monitoring", tags=["staff", "monitoring"])
gate_router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])

Place = Literal["technical", "command", "room"]


@dataclass(frozen=True)
class Board:
    uid: str
    names: tuple[str, str, str]  # ar, fr, en
    # Shown in the command screen and on the room's wall (aggregates only, no personal data).
    pulse: bool = False


# The dashboards of infra/grafana/dashboards, in menu order (tests/test_grafana.py keeps both lists equal).
BOARDS: tuple[Board, ...] = (
    Board("ehimaya-pulse", ("نبض المنظومة", "Pouls de la plateforme", "Platform pulse"), pulse=True),
    Board(
        "ehimaya-intake", ("استقبال البلاغات ونداءات الاستغاثة", "Réception des signalements et SOS", "Reports and SOS")
    ),
    Board("ehimaya-api", ("الواجهة البرمجية والعامل", "API et worker", "API and worker")),
    Board("ehimaya-streams", ("البث المباشر", "Diffusion en direct", "Live streaming")),
    Board("ehimaya-identity", ("الهوية والدخول", "Identité et connexions", "Identity and sign-in")),
    Board("ehimaya-backup", ("النسخ الاحتياطي", "Sauvegardes", "Backups")),
    Board("ehimaya-host", ("الخادم والحاويات", "Serveur et conteneurs", "Server and containers")),
)

COMMAND_ROLES = (
    Role.OPERATOR,
    Role.OPS_MANAGER,
    Role.GOVERNOR,
    Role.MINISTER,
    Role.LOCAL_COMMITTEE,
    Role.CENTRAL_COMMITTEE,
)
TECHNICAL_ROLES = (Role.SYSADMIN, Role.SECURITY_ADMIN)
# Each place: its catalogue key and the roles that hold it by default.
PLACES: dict[Place, tuple[str, tuple[Role, ...]]] = {
    "technical": ("system_logs.grafana", TECHNICAL_ROLES),
    "command": ("command.grafana", COMMAND_ROLES),
    "room": ("map.room_grafana", READ_ROLES),
}


class MonitoringBoardOut(BaseModel):
    uid: str
    name_ar: str
    name_fr: str
    name_en: str
    # The dashboard's path on Grafana, without the theme (the screen adds it: dark or light, as the dashboard is).
    path: str


class Frames(BaseModel):
    # The public address of Grafana (GRAFANA_PUBLIC_URL); None while Grafana is not set up.
    url: str | None
    boards: list[MonitoringBoardOut]


def _out(board: Board) -> MonitoringBoardOut:
    ar, fr, en = board.names
    return MonitoringBoardOut(uid=board.uid, name_ar=ar, name_fr=fr, name_en=en, path=f"/d/{board.uid}/{board.uid}")


def frames(place: Place) -> Frames:
    url = get_settings().grafana_public_url
    boards = BOARDS if place == "technical" else tuple(b for b in BOARDS if b.pulse)
    return Frames(url=url.rstrip("/") if url else None, boards=[_out(b) for b in boards])


@router.get("/technical", response_model=Frames)
async def technical(principal: Annotated[Principal, Depends(require_roles(*TECHNICAL_ROLES))]) -> Frames:
    """Every dashboard, for the system logs page (tab «لوحات المراقبة»)."""
    return frames("technical")


@router.get("/command", response_model=Frames)
async def command(principal: Annotated[Principal, Depends(require_roles(*COMMAND_ROLES))]) -> Frames:
    """The platform pulse, for the command screen."""
    return frames("command")


@router.get("/room", response_model=Frames)
async def room(principal: Annotated[Principal, Depends(require_roles(*READ_ROLES))]) -> Frames:
    """The platform pulse, for the operations room wall view."""
    return frames("room")


class GrafanaUser(BaseModel):
    sub: str
    login: str
    name: str
    email: str | None
    # Admin (the system administrator on the technical place), Viewer (any other place left to the person).
    grafana_role: Literal["Admin", "Viewer"]
    places: list[Place]


async def places_of(principal: Principal) -> list[Place]:
    """The places the catalogue leaves to ``principal``: not hidden, and a role that holds it (or one lent there)."""
    out: list[Place] = []
    for place, (key, roles) in PLACES.items():
        seen = await features.as_for(principal, key)
        if seen is not None and seen.roles & frozenset(roles):
            out.append(place)
    return out


@gate_router.get("/grafana-user", response_model=GrafanaUser)
async def grafana_user(principal: CurrentPrincipal) -> GrafanaUser:
    """Who signs in to Grafana (its ``api_url``, called with the person's Keycloak access token).

    403 when no place is left to the person: Grafana then refuses the sign-in (``role_attribute_strict``)."""
    if not principal.is_staff:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "staff_only")
    places = await places_of(principal)
    if not places:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)
    claims = principal.claims
    login = str(claims.get("preferred_username") or principal.subject)
    admin = "technical" in places and Role.SYSADMIN in principal.roles
    return GrafanaUser(
        sub=principal.subject,
        login=login,
        name=str(claims.get("name") or login),
        email=claims.get("email"),
        grafana_role="Admin" if admin else "Viewer",
        places=places,
    )
