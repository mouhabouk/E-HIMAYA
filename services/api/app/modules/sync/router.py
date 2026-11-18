"""Data sync (Yamen 2026-11-17; additions/37-data-sync/plan.md).

* ``GET /api/v1/staff/sync/changes``: what changed after a cursor, for the screens that poll (the dashboard and the
  centre screen while their live channel is down, the portal); the answer carries the period the administrator set.
* ``GET /api/v1/crew/sync/changes``: the same for the staff app and the survey teams' phones.
* ``GET /api/v1/sync/changes``: the same for the citizen app, the institution's app and the portal: the public map
  and the cards of the reader's institutions only, without who changed them nor which fields.
* ``GET /api/v1/staff/sync/history``: who updated a card and when, from the traceability.
* ``GET/PUT /api/v1/staff/sync/links``: step 3, the places kept twice (shelters, liaison bodies, programme points,
  institution cards) linked to their map feature, with the review list «ربط الأماكن».
* ``GET /api/v1/staff/sync/monitor``: the system administrator's monitor (the screens and phones, their last poll,
  the latest changes, the counts of the day).

The live path is the event ``data.changed`` (``worker.py``) on the live channel the dashboard already holds.
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from pydantic import BaseModel
from sqlalchemy import func, select
from sqlalchemy.dialects.postgresql import insert
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system, get_session
from app.core.security import CurrentPrincipal, OptionalPrincipal, Principal, Realm, Role
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLog, Change
from app.modules.geo.models import Layer
from app.modules.ops.crew_router import FieldDevice, FieldStaff
from app.modules.orgs.models import Member
from app.modules.orgs.service import get_portal_user
from app.modules.settings import service as platform_settings
from app.modules.sync import domain, feed, links
from app.modules.sync.models import Client

router = APIRouter(prefix="/api/v1/staff/sync", tags=["staff", "sync"])
crew_router = APIRouter(prefix="/api/v1/crew/sync", tags=["crew"])
public_router = APIRouter(prefix="/api/v1/sync", tags=["sync"])
Session = Annotated[AsyncSession, Depends(get_session)]

StaffSurface = Literal["dashboard", "centre_screen", "portal"]
AppSurface = Literal["staff_app", "survey_app"]
PublicSurface = Literal["citizen_app", "portal"]
# A screen or phone not heard from for this many of its periods is «late»; beyond LOST_S it is «offline».
LATE_PERIODS = 3
LOST_S = 15 * 60


def _staff(principal: CurrentPrincipal) -> Principal:
    if not principal.is_staff:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "staff_only")
    return principal


Staff = Annotated[Principal, Depends(_staff)]


class Rule(BaseModel):
    surface: str
    mode: domain.Mode
    every_s: int
    on: bool
    pulse: bool
    resurvey_days: int


class ChangesOut(BaseModel):
    cursor: str
    items: list[domain.Item]
    rule: Rule
    # True when the cursor was missing or unreadable: the client reloads what it shows, then follows from here.
    reset: bool = False


class HistoryEntry(BaseModel):
    at: datetime
    op: str
    action: str
    by: str | None
    fields: list[str]


class ClientOut(BaseModel):
    surface: str
    label: str
    name: str | None
    gouvernorat_code: int | None
    last_seen: datetime
    every_s: int
    state: Literal["ok", "late", "offline"]


class MonitorOut(BaseModel):
    settings: dict[str, Any]
    clients: list[ClientOut]
    latest: list[domain.Item]
    today: int


async def _settings(session: AsyncSession) -> domain.Settings:
    return domain.settings_of(await platform_settings.get(session, domain.SETTING))


def _rule(settings: domain.Settings, surface: domain.Surface) -> Rule:
    rule = settings.surfaces.get(surface) or domain.SurfaceRule()
    return Rule(
        surface=surface,
        mode=rule.mode,
        every_s=domain.every_s(settings, surface),
        on=rule.on,
        pulse=settings.pulse,
        resurvey_days=settings.resurvey_days,
    )


async def _changes(
    session: AsyncSession, principal: Principal, surface: domain.Surface, since: str | None, label: str
) -> ChangesOut:
    settings = await _settings(session)
    rule = _rule(settings, surface)
    cursor = domain.parse_cursor(since)
    if cursor is None:
        items: list[domain.Item] = []
        nxt = await feed.head(session)
        reset = True
    else:
        found, nxt = await feed.since(session, cursor)
        national = principal.is_national
        items = [i for i in found if domain.visible(i, national, principal.gouvernorat_code)]
        reset = False
    text = domain.cursor_text(*nxt)
    async with as_system(session):
        stmt = insert(Client).values(
            subject=principal.subject,
            surface=surface,
            label=label.strip()[:80],
            name=audit.name_of(principal),
            gouvernorat_code=principal.gouvernorat_code,
            cursor=text,
            last_seen=func.now(),
        )
        await session.execute(
            stmt.on_conflict_do_update(
                index_elements=[Client.subject, Client.surface, Client.label],
                set_={
                    "name": stmt.excluded.name,
                    "gouvernorat_code": stmt.excluded.gouvernorat_code,
                    "cursor": stmt.excluded.cursor,
                    "last_seen": stmt.excluded.last_seen,
                },
            )
        )
    await session.commit()
    return ChangesOut(cursor=text, items=items, rule=rule, reset=reset)


@router.get("/changes", response_model=ChangesOut)
async def changes(
    principal: Staff,
    session: Session,
    surface: StaffSurface = "dashboard",
    since: Annotated[str | None, Query(max_length=40)] = None,
    label: Annotated[str, Query(max_length=80)] = "",
) -> ChangesOut:
    """What changed after ``since`` (``<journal>.<log>``); without it, the cursor of now (``reset``)."""
    return await _changes(session, principal, surface, since, label)


@crew_router.get("/changes", response_model=ChangesOut)
async def crew_changes(
    principal: FieldStaff,
    session: Session,
    _device: FieldDevice,
    surface: AppSurface = "staff_app",
    since: Annotated[str | None, Query(max_length=40)] = None,
    label: Annotated[str, Query(max_length=80)] = "",
) -> ChangesOut:
    return await _changes(session, principal, surface, since, label)


async def _public_layers(session: AsyncSession) -> set[str]:
    """The ids and keys of the layers the public map shows (the same rule as ``/api/v1/layers``)."""
    rows = (
        await session.execute(
            select(Layer.id, Layer.key).where(
                Layer.audience == "public", Layer.enabled, Layer.sensitive.is_(False), Layer.deleted_at.is_(None)
            )
        )
    ).all()
    return {str(i) for i, _ in rows} | {k for _, k in rows}


async def _member_orgs(session: AsyncSession, principal: Principal | None) -> set[str]:
    if principal is None or principal.realm is not Realm.PUBLIC:
        return set()
    user = await get_portal_user(principal, session)
    return {str(o) for o in (await session.scalars(select(Member.org_id).where(Member.user_id == user.user_id))).all()}


@public_router.get("/changes", response_model=ChangesOut)
async def public_changes(
    session: Session,
    principal: OptionalPrincipal,
    surface: PublicSurface = "citizen_app",
    since: Annotated[str | None, Query(max_length=40)] = None,
) -> ChangesOut:
    """What changed on the public map and on the reader's institutions after ``since``; signed in or not. An item says
    what and when only: the app reloads the place or the card through its own endpoint."""
    rule = _rule(await _settings(session), surface)
    cursor = domain.parse_cursor(since)
    if cursor is None:
        return ChangesOut(cursor=domain.cursor_text(*await feed.head(session)), items=[], rule=rule, reset=True)
    found, nxt = await feed.since(session, cursor)
    layers = await _public_layers(session) if any(i.kind in ("layer", "layer_feature") for i in found) else set()
    orgs = await _member_orgs(session, principal) if any(i.kind in domain.MEMBER_KINDS for i in found) else set()
    items = [
        domain.public_item(i)
        for i in found
        if (i.kind in ("layer", "layer_feature") and i.layer in layers)
        or (i.kind in domain.PUBLIC_KINDS and i.kind not in ("layer", "layer_feature"))
        or (i.kind in domain.MEMBER_KINDS and i.id in orgs)
    ]
    return ChangesOut(cursor=domain.cursor_text(*nxt), items=items, rule=rule)


@router.get("/history", response_model=list[HistoryEntry])
async def history(
    principal: Staff,
    session: Session,
    kind: Annotated[str, Query(max_length=40)],
    id: Annotated[str, Query(min_length=1, max_length=80)],
) -> list[HistoryEntry]:
    """Who updated a card and when (the traceability), newest first."""
    if kind not in domain.KINDS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_kind")
    return [HistoryEntry(**row) for row in await feed.history(session, kind, id)]


@router.get("/monitor", response_model=MonitorOut)
async def monitor(principal: Staff, session: Session) -> MonitorOut:
    """The system administrator's monitor «مراقبة المزامنة» (national scope)."""
    if Role.SYSADMIN not in principal.roles or not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "sysadmin_only")
    settings = await _settings(session)
    now = datetime.now(UTC)
    async with as_system(session):
        rows = (
            await session.scalars(
                select(Client).where(Client.last_seen > now - timedelta(days=1)).order_by(Client.last_seen.desc())
            )
        ).all()
        midnight = now.replace(hour=0, minute=0, second=0, microsecond=0)
        journal_today = await session.scalar(
            select(func.count()).where(
                Change.at >= midnight,
                func.concat(Change.schema_name, ".", Change.table_name).in_(
                    [f"{s}.{t}" for s, t in domain.JOURNAL_KINDS]
                ),
            )
        )
        log_today = await session.scalar(
            select(func.count()).where(AuditLog.at >= midnight, AuditLog.action.in_(list(domain.LOG_ACTIONS)))
        )
    journal_head, log_head = await feed.head(session)
    latest, _ = await feed.since(session, (max(journal_head - 200, 0), max(log_head - 200, 0)))
    clients = []
    for c in rows:
        surface: domain.Surface = c.surface  # type: ignore[assignment]
        every = domain.every_s(settings, surface)
        age = (now - c.last_seen).total_seconds()
        state: Literal["ok", "late", "offline"] = (
            "ok" if age <= every * LATE_PERIODS else "late" if age <= LOST_S else "offline"
        )
        clients.append(
            ClientOut(
                surface=c.surface,
                label=c.label,
                name=c.name,
                gouvernorat_code=c.gouvernorat_code,
                last_seen=c.last_seen,
                every_s=every,
                state=state,
            )
        )
    return MonitorOut(
        settings=settings.model_dump(mode="json"),
        clients=clients,
        latest=list(reversed(latest))[:50],
        today=int(journal_today or 0) + int(log_today or 0),
    )


# ---------------------------------------------------------------------- step 3: places kept twice, linked to the map


class LinkedFeature(BaseModel):
    id: str
    name: str
    layer: str
    layer_name: dict[str, str]
    distance_m: float


class LinkRow(BaseModel):
    kind: links.Kind
    id: str
    name: str
    lat: float | None
    lon: float | None
    feature: LinkedFeature | None
    suggestion: LinkedFeature | None


class LinkIn(BaseModel):
    feature_id: uuid.UUID | None


class DismissIn(BaseModel):
    feature_id: uuid.UUID


def _sysadmin(principal: Principal) -> None:
    if Role.SYSADMIN not in principal.roles or not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "sysadmin_only")


@router.get("/links", response_model=list[LinkRow])
async def place_links(
    principal: Staff,
    session: Session,
    kind: links.Kind,
    state: links.State = "suggested",
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[LinkRow]:
    """«ربط الأماكن»: the cards of a kind with the map feature they are linked to, or the nearest one to link."""
    _sysadmin(principal)
    return [LinkRow(**row) for row in await links.review(session, kind, state, limit)]


@router.put("/links/{kind}/{row_id}", status_code=status.HTTP_204_NO_CONTENT)
async def set_place_link(principal: Staff, session: Session, kind: links.Kind, row_id: uuid.UUID, body: LinkIn) -> None:
    """Link a card to its map feature (it takes the feature's position and follows it), or unlink it (null)."""
    _sysadmin(principal)
    if not await links.link(session, kind, row_id, body.feature_id):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="sync.place_link" if body.feature_id else "sync.place_unlink",
        target=f"{kind}:{row_id}",
        details={"feature": str(body.feature_id) if body.feature_id else None},
    )
    await session.commit()


@router.post("/links/{kind}/{row_id}/dismiss", status_code=status.HTTP_204_NO_CONTENT)
async def dismiss_place_link(
    principal: Staff, session: Session, kind: links.Kind, row_id: uuid.UUID, body: DismissIn
) -> None:
    """Set a suggested feature aside: the list offers the next nearest one, or none."""
    _sysadmin(principal)
    await links.dismiss(session, kind, row_id, body.feature_id, audit.name_of(principal))
    await session.commit()
