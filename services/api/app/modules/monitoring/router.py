"""The monitoring dashboards (Grafana) inside the platform (Yamen, 2026-12-07: «تطوير Grafana وتعتمد فيه المعطيات
المجمعة من قبل Prometheus»; docs/monitoring/grafana.md).

Grafana runs in the profile "monitoring" of compose.prod.yml, on its own host name (GRAFANA_HOST), and reads the
Prometheus of the same profile (and Loki of the profile "logs"). Its dashboards are code (infra/grafana/dashboards,
built by infra/grafana/build.py). The dashboard shows them where they help, each place a key of the permissions
catalogue that the system administrator reveals or withholds:

* ``system_logs.grafana``: every dashboard, in the system logs page (system and security administrators);
* ``command.grafana``: the committees' summary and the rooms' board in the command screen (the governor, the
  minister, the committees, the rooms), the regional committee's summary kept to its gouvernorat;
* ``map.room_grafana``: the rooms' board on the operations room wall view (the large screen of the room).

Statistics follow the role and the account (Yamen, 2026-12-07: «الاحصائيات تظهر حسب دور المستعمل ... لا نجد لمستعمل
قاعة إظهار لحالة الخوادم»): the technical dashboards (services, server, API, identity, backups, streams) are in the
folder «tech» and reach the system and security administrators only, in the frames and in Grafana itself (the folder's
permissions, infra/grafana/grafana-folders.sh); the rooms and the committees see the folder «ops». Each dashboard and
each statistic is a key of the catalogue page «grafana» (monitoring/stats.py) the administrator hides for a role, a
group or an account; Grafana keeps every panel of the folder «ops» to what the catalogue allows the account looking
at it and to the gouvernorats of its scope (monitoring/statistics.py).

Nobody signs in to Grafana with a password of its own: Grafana signs in through Keycloak (staff realm, second factor)
and asks ``GET /api/v1/monitoring/grafana-user`` who the person is. The answer gives the Grafana role from the places
the catalogue leaves to that person (Admin for the system administrator, Editor for the security administrator, both
on the technical place; Viewer otherwise); a person with none of them is refused, so hiding the three keys closes
Grafana too. The answer also records the account (access.grafana_viewer) for the allowances of the loop.
"""

from datetime import UTC, datetime
from typing import Annotated, Literal
from urllib.parse import quote

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.core.db import get_session
from app.core.security import CurrentPrincipal, Principal, Role, require_roles
from app.modules.features import service as features
from app.modules.geo.models import Gouvernorat
from app.modules.monitoring.models import GrafanaViewer
from app.modules.monitoring.stats import Audience, Board, board_key, boards_for
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff/monitoring", tags=["staff", "monitoring"])
gate_router = APIRouter(prefix="/api/v1/monitoring", tags=["monitoring"])

Place = Literal["technical", "command", "room"]


Session = Annotated[AsyncSession, Depends(get_session)]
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


def _out(board: Board, query: str = "") -> MonitoringBoardOut:
    ar, fr, en = board.names
    return MonitoringBoardOut(
        uid=board.uid, name_ar=ar, name_fr=fr, name_en=en, path=f"/d/{board.uid}/{board.uid}{query}"
    )


def audiences(place: Place, principal: Principal) -> tuple[Audience, ...]:
    """The dashboards a place shows to ``principal``, in tab order: never a technical one outside the technical place,
    and the committees' summaries by scope (a regional account its gouvernorat's, a national one both)."""
    if place == "technical":
        return ("tech", "rooms", "national", "regional")
    if place == "room":
        return ("rooms",)
    return ("national", "regional", "rooms") if principal.is_national else ("regional", "rooms")


async def frames(place: Place, principal: Principal, session: AsyncSession) -> Frames:
    url = get_settings().grafana_public_url
    order = audiences(place, principal)
    query = ""
    if not principal.is_national and principal.gouvernorat_code is not None:
        name = await session.scalar(select(Gouvernorat.name_ar).where(Gouvernorat.code == principal.gouvernorat_code))
        query = f"?var-gov={quote(name or '')}"
    out: list[MonitoringBoardOut] = []
    for audience in order:
        for board in boards_for(principal):
            if board.audience != audience or not await features.visible(principal, board_key(board.uid)):
                continue
            out.append(_out(board, query if audience == "regional" else ""))
    return Frames(url=url.rstrip("/") if url else None, boards=out)


@router.get("/technical", response_model=Frames)
async def technical(
    principal: Annotated[Principal, Depends(require_roles(*TECHNICAL_ROLES))], session: Session
) -> Frames:
    """Every dashboard the catalogue leaves to the person, for the system logs page (tab «لوحات المراقبة»)."""
    return await frames("technical", principal, session)


@router.get("/command", response_model=Frames)
async def command(principal: Annotated[Principal, Depends(require_roles(*COMMAND_ROLES))], session: Session) -> Frames:
    """The committees' summary (by scope) and the rooms' board, for the command screen."""
    return await frames("command", principal, session)


@router.get("/room", response_model=Frames)
async def room(principal: Annotated[Principal, Depends(require_roles(*READ_ROLES))], session: Session) -> Frames:
    """The rooms' board, for the operations room wall view."""
    return await frames("room", principal, session)


class GrafanaUser(BaseModel):
    sub: str
    login: str
    name: str
    email: str | None
    # Admin (the system administrator on the technical place), Editor (another account on the technical place: the
    # security administrator; it opens the folder «tech»), Viewer (any other place left to the person).
    grafana_role: Literal["Admin", "Editor", "Viewer"]
    places: list[Place]


async def places_of(principal: Principal) -> list[Place]:
    """The places the catalogue leaves to ``principal``: not hidden, and a role that holds it (or one lent there)."""
    out: list[Place] = []
    for place, (key, roles) in PLACES.items():
        seen = await features.as_for(principal, key)
        if seen is not None and seen.roles & frozenset(roles):
            out.append(place)
    return out


def grafana_role(principal: Principal, places: list[Place]) -> Literal["Admin", "Editor", "Viewer"]:
    if "technical" not in places:
        return "Viewer"
    return "Admin" if Role.SYSADMIN in principal.roles else "Editor"


@gate_router.get("/grafana-user", response_model=GrafanaUser)
async def grafana_user(principal: CurrentPrincipal, session: Session) -> GrafanaUser:
    """Who signs in to Grafana (its ``api_url``, called with the person's Keycloak access token).

    403 when no place is left to the person: Grafana then refuses the sign-in (``role_attribute_strict``). The account
    is recorded (login, roles, scope) for the allowances the loop «statistics» publishes to Grafana."""
    if not principal.is_staff:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "staff_only")
    places = await places_of(principal)
    if not places:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)
    claims = principal.claims
    login = str(claims.get("preferred_username") or principal.subject)
    row = {
        "login": login,
        "subject": principal.subject,
        "roles": sorted(r.value for r in principal.roles),
        "gouvernorat_code": principal.gouvernorat_code,
        "signed_in_at": datetime.now(UTC),
    }
    await session.execute(insert(GrafanaViewer).values(**row).on_conflict_do_update(index_elements=["login"], set_=row))
    await session.commit()
    return GrafanaUser(
        sub=principal.subject,
        login=login,
        name=str(claims.get("name") or login),
        email=claims.get("email"),
        grafana_role=grafana_role(principal, places),
        places=places,
    )
