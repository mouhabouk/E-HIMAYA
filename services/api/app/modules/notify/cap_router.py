"""OS1: the CAP 1.2 feed (public or by partner key) and its side in the dashboard (docs/phase-os1/design-os1.md §5).

Public: ``GET /api/v1/cap/feed.atom`` and ``GET /api/v1/cap/alerts/{identifier}.xml``. While the system administrator
hides the export, both answer 404. While the public feed is closed, a partner's key (``X-CAP-Key`` header or ``key``
query) is required; with it the partner also reads the «Test» messages of the trial.
"""

import uuid
from datetime import UTC, datetime
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import ACTION_NOT_ALLOWED, NATIONAL_SCOPE_REQUIRED
from app.core.db import get_session
from app.core.ratelimit import enforce, opaque
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.notify import cap, schemas, service
from app.modules.notify.models import CapAlert, CapPartner
from app.modules.notify.staff_router import AlertReader
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service

public_router = APIRouter(prefix="/api/v1/cap", tags=["cap"])
staff_router = APIRouter(prefix="/api/v1/staff", tags=["staff-notifications"])
Session = Annotated[AsyncSession, Depends(get_session)]
Admin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
FEED_LIMIT, FEED_WINDOW_S = 120, 60


async def _settings(session: AsyncSession) -> dict[str, Any]:
    value: dict[str, Any] = await settings_service.get(session, settings_domain.CAP_EXPORT)
    return value


async def _reader(
    request: Request, session: AsyncSession, header: str | None, query: str | None
) -> tuple[dict[str, Any], CapPartner | None]:
    """The settings and the partner reading, or 404 (export hidden) / 401 (closed feed, no valid key)."""
    client = request.client.host if request.client else "unknown"
    await enforce(f"cap:{opaque(client)}", FEED_LIMIT, FEED_WINDOW_S)
    if await features.off(cap.AXIS):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    settings = await _settings(session)
    key = (header or query or "").strip()
    partner = None
    if key:
        partner = await session.scalar(
            select(CapPartner).where(CapPartner.key_hash == cap.hash_key(key), CapPartner.revoked_at.is_(None))
        )
        if partner is None:
            raise HTTPException(status.HTTP_401_UNAUTHORIZED, "invalid_cap_key")
        partner.last_read_at = datetime.now(UTC)
        await session.commit()
    elif not settings.get("public"):
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "cap_key_required")
    return settings, partner


def _xml(response_body: str, media: str, partner: CapPartner | None) -> Response:
    cache = "private, no-store" if partner is not None else "public, max-age=60"
    return Response(response_body, media_type=media, headers={"Cache-Control": cache})


@public_router.get("/feed.atom", response_class=Response)
async def feed(
    request: Request,
    session: Session,
    x_cap_key: Annotated[str | None, Header(max_length=100)] = None,
    key: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    settings, partner = await _reader(request, session, x_cap_key, key)
    rows = list(await session.scalars(cap.active_query(datetime.now(UTC), public=partner is None)))
    base = str(request.base_url).rstrip("/") + "/api/v1/cap"
    body = cap.feed(rows, settings, base, key if partner is not None and key else None)
    return _xml(body, "application/atom+xml; charset=utf-8", partner)


@public_router.get("/alerts/{identifier}.xml", response_class=Response)
async def alert_xml(
    request: Request,
    session: Session,
    identifier: str,
    x_cap_key: Annotated[str | None, Header(max_length=100)] = None,
    key: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    _, partner = await _reader(request, session, x_cap_key, key)
    row = await session.get(CapAlert, identifier) if len(identifier) <= 120 else None
    if row is None or (partner is None and row.status != "Actual"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return _xml(row.xml, "application/cap+xml; charset=utf-8", partner)


# ---------------------------------------------------------------- dashboard


def _versions(rows: list[CapAlert]) -> list[schemas.CapVersion]:
    return [
        schemas.CapVersion(
            identifier=r.identifier, msg_type=r.msg_type, status=r.status, sent=r.sent, expires=r.expires, xml=r.xml
        )
        for r in rows
    ]


@staff_router.get("/notifications/{message_id}/cap", response_model=schemas.CapOut)
async def message_cap(principal: AlertReader, session: Session, message_id: uuid.UUID) -> schemas.CapOut:
    message = await service.get_in_scope(session, principal, message_id)
    settings = await _settings(session)
    rows = list(
        await session.scalars(select(CapAlert).where(CapAlert.message_id == message.id).order_by(CapAlert.sent))
    )
    exportable = cap.exportable(message)
    urgency, certainty, response = cap.proposed(message)
    return schemas.CapOut(
        enabled=not await features.off(cap.AXIS),
        public=bool(settings.get("public")),
        exportable=exportable,
        proposed=schemas.CapProposed(urgency=urgency, certainty=certainty, response=response) if exportable else None,
        items=_versions(rows),
    )


def _partner_out(row: CapPartner) -> schemas.CapPartnerOut:
    return schemas.CapPartnerOut(
        id=row.id,
        name=row.name,
        key_last4=row.key_last4,
        created_by=row.created_by_name,
        created_at=row.created_at,
        revoked_at=row.revoked_at,
        last_read_at=row.last_read_at,
    )


def _national(principal: Principal) -> None:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, NATIONAL_SCOPE_REQUIRED)


@staff_router.get("/settings/cap/partners", response_model=schemas.CapPartners)
async def partners(principal: Admin, session: Session) -> schemas.CapPartners:
    _national(principal)
    rows = await session.scalars(select(CapPartner).order_by(CapPartner.revoked_at.is_not(None), CapPartner.created_at))
    return schemas.CapPartners(items=[_partner_out(r) for r in rows])


@staff_router.post(
    "/settings/cap/partners", response_model=schemas.CapPartnerCreated, status_code=status.HTTP_201_CREATED
)
async def add_partner(principal: Admin, session: Session, body: schemas.CapPartnerIn) -> schemas.CapPartnerCreated:
    _national(principal)
    key, digest, last4 = cap.new_key()
    row = CapPartner(
        name=body.name,
        key_hash=digest,
        key_last4=last4,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="cap.partner_add",
        target=f"cap_partner:{row.id}",
        details={"name": row.name},
    )
    out = schemas.CapPartnerCreated(**_partner_out(row).model_dump(), key=key)
    await session.commit()
    return out


@staff_router.post("/settings/cap/partners/{partner_id}/revoke", response_model=schemas.CapPartnerOut)
async def revoke_partner(principal: Admin, session: Session, partner_id: uuid.UUID) -> schemas.CapPartnerOut:
    _national(principal)
    row = await session.get(CapPartner, partner_id, with_for_update=True)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if row.revoked_at is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, ACTION_NOT_ALLOWED)
    row.revoked_at, row.revoked_by_name = datetime.now(UTC), audit.name_of(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="cap.partner_revoke",
        target=f"cap_partner:{row.id}",
        details={"name": row.name},
    )
    out = _partner_out(row)
    await session.commit()
    return out
