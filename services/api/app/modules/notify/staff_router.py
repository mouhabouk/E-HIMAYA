"""Notifications and alerts management of the dashboard (FR-C-17, FR-C-18)."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.ratelimit import enforce, opaque
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.notify import neighbours, schemas, service
from app.modules.register.service import gouvernorat_names
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff", tags=["staff-notifications"])
Session = Annotated[AsyncSession, Depends(get_session)]
Editor = Annotated[
    Principal,
    Depends(require_roles(Role.CONTENT_EDITOR, Role.OPS_MANAGER, Role.LOCAL_COMMITTEE, Role.CENTRAL_COMMITTEE)),
]
# Only roles that can send an informational message to one user may resolve an e-mail to an account.
UserLookup = Annotated[Principal, Depends(require_roles(*service.INFO_ROLES))]
AlertReader = Annotated[Principal, Depends(require_roles(*READ_ROLES, Role.CONTENT_EDITOR))]
KINDS, STATUSES = ("info", "alert"), ("draft", "published", "cancelled", "expired")
LOOKUP_LIMIT, LOOKUP_WINDOW_S = 30, 600


def _csv(raw: str | None, allowed: tuple[str, ...], code: str) -> list[str]:
    values = [v.strip() for v in (raw or "").split(",") if v.strip()]
    if any(v not in allowed for v in values):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, code)
    return values


@router.get("/notifications", response_model=schemas.MessagePage)
async def list_messages(
    principal: Editor,
    session: Session,
    kind: str | None = None,
    status_: Annotated[str | None, Query(alias="status")] = None,
    limit: Annotated[int, Query(ge=1, le=100)] = 30,
    cursor: str | None = None,
) -> schemas.MessagePage:
    items, next_cursor = await service.staff_list(
        session, principal, _csv(kind, KINDS, "invalid_kind"), _csv(status_, STATUSES, "invalid_status"), limit, cursor
    )
    return schemas.MessagePage(items=items, next_cursor=next_cursor)


@router.post("/notifications", response_model=schemas.MessageOut, status_code=status.HTTP_201_CREATED)
async def create_message(principal: Editor, session: Session, body: schemas.MessageIn) -> schemas.MessageOut:
    message = await service.create(session, principal, body)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="notification.create",
        target=f"notification:{message.id}",
        details={"kind": message.kind},
    )
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.post("/users/lookup", response_model=schemas.UserLookupOut)
async def lookup_user(principal: UserLookup, session: Session, body: schemas.UserLookupIn) -> schemas.UserLookupOut:
    """Resolve an exact e-mail to the account a one-user notification targets (personal data: audited)."""
    await enforce(f"user-lookup:{opaque(principal.subject)}", LOOKUP_LIMIT, LOOKUP_WINDOW_S)
    try:
        found = await service.lookup_user(session, str(body.email), principal)
    except HTTPException as exc:
        # Misses are audited too, so a series of guesses stays visible (the address itself is not kept).
        await audit.record(
            session, actor=audit.actor_of(principal), action="user.lookup", details={"result": exc.detail}
        )
        await session.commit()
        raise
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="user.lookup",
        target=f"account:{found.user_id}",
        details={"result": "found"},
    )
    await session.commit()
    return found


@router.get("/notifications/neighbours/{org_id}", response_model=neighbours.NeighboursOut)
async def institution_neighbours(
    principal: Editor, session: Session, org_id: uuid.UUID, radius_m: int = 1000
) -> neighbours.NeighboursOut:
    """Report 18 (م5): the institutions around one on fire, and the alert form prefilled for them (nothing is sent)."""
    out = await neighbours.neighbours(session, org_id, radius_m)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="notification.neighbours",
        target=f"org:{org_id}",
        details={"radius_m": radius_m, "neighbours": len(out.neighbours)},
    )
    await session.commit()
    return out


@router.get("/notifications/{message_id}", response_model=schemas.MessageOut)
async def get_message(principal: Editor, session: Session, message_id: uuid.UUID) -> schemas.MessageOut:
    return await service.message_out(session, await service.get_in_scope(session, principal, message_id))


@router.put("/notifications/{message_id}", response_model=schemas.MessageOut)
async def update_message(
    principal: Editor, session: Session, message_id: uuid.UUID, body: schemas.MessageIn
) -> schemas.MessageOut:
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    await service.update(session, principal, message, body)
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.delete("/notifications/{message_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_message(principal: Editor, session: Session, message_id: uuid.UUID) -> Response:
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    await service.delete(session, principal, message)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/notifications/{message_id}/audience", response_model=schemas.AudienceOut)
async def message_audience(principal: Editor, session: Session, message_id: uuid.UUID) -> schemas.AudienceOut:
    return await service.audience(session, await service.get_in_scope(session, principal, message_id))


@router.get("/notifications/{message_id}/acks", response_model=schemas.OrgAcks)
async def message_acks(principal: Editor, session: Session, message_id: uuid.UUID) -> schemas.OrgAcks:
    """Institutions reached by an "organizations" message and their read acknowledgements (phase P2b)."""
    return await service.org_acks(session, await service.get_in_scope(session, principal, message_id))


@router.get("/notifications/{message_id}/acks/export")
async def export_acks(
    principal: Editor, session: Session, message_id: uuid.UUID, format: table_export.Format = "xlsx"
) -> Response:
    """Report 18 (م1): the acknowledgements of a message as CSV, Excel or PDF (the export rule)."""
    message = await service.get_in_scope(session, principal, message_id)
    acks = await service.org_acks(session, message)
    names = await gouvernorat_names(session)
    title = (message.title or {}).get("ar") or next(iter((message.title or {}).values()), "")
    head = ["المؤسسة", "الصنف", "الولاية", "الحالة", "تاريخ التأكيد", "أكّده", "عدد التذكيرات", "آخر تذكير"]
    rows = [
        [
            i.name,
            i.kind,
            names.get(i.gouvernorat_code or 0, "—"),
            "أكّدت الاطلاع" if i.acked_at else "في الانتظار",
            i.acked_at,
            i.acked_by or "",
            i.reminders,
            i.reminded_at,
        ]
        for i in acks.items
    ]
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="notification.acks_export",
        target=f"notification:{message_id}",
        details={"format": format, "count": len(rows)},
    )
    await session.commit()
    subtitle = f"{title} · أكّدت {acks.acked} من {acks.targeted}"
    book = table_export.single("تأكيدات الاطلاع على الرسالة", head, rows, subtitle)
    return table_export.respond(book, format, f"message-acks-{str(message_id)[:8]}")


@router.post("/notifications/{message_id}/acks/remind", response_model=schemas.OrgRemindOut)
async def remind_acks(
    principal: Editor, session: Session, message_id: uuid.UUID, body: schemas.OrgRemindIn | None = None
) -> schemas.OrgRemindOut:
    """Report 18 (م2): remind the institutions that have not confirmed reading the message yet."""
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    out = await service.remind_orgs(session, principal, message, body.org_ids if body else None)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="notification.acks_remind",
        target=f"notification:{message_id}",
        details={"reminded": out.reminded, "recent": out.recent},
    )
    await session.commit()
    return out


@router.post("/notifications/{message_id}/publish", response_model=schemas.MessageOut)
async def publish_message(
    principal: Editor, session: Session, message_id: uuid.UUID, body: schemas.PublishIn | None = None
) -> schemas.MessageOut:
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    await service.publish(session, principal, message, body.emergency_reason if body else None)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="notification.publish",
        target=f"notification:{message_id}",
        details={"kind": message.kind, "severity": message.severity, "channels": list(message.channels)},
    )
    if message.single_reviewer:
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="alert.publish_single",
            target=f"notification:{message_id}",
            reason=message.emergency_reason,
        )
    await service.announce(session, message)
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.post("/notifications/{message_id}/acknowledge", response_model=schemas.MessageOut)
async def acknowledge_message(principal: Editor, session: Session, message_id: uuid.UUID) -> schemas.MessageOut:
    """Second look at an alert its author published alone in an emergency (phase 10 §5.1)."""
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    await service.acknowledge(session, principal, message)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="alert.review_acknowledge",
        target=f"notification:{message_id}",
    )
    await service.announce(session, message)
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.post("/notifications/{message_id}/cancel", response_model=schemas.MessageOut)
async def cancel_message(principal: Editor, session: Session, message_id: uuid.UUID) -> schemas.MessageOut:
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    await service.cancel(session, principal, message)
    await audit.record(
        session, actor=audit.actor_of(principal), action="notification.cancel", target=f"notification:{message_id}"
    )
    await service.announce(session, message)
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.post("/notifications/{message_id}/revise", response_model=schemas.MessageOut)
async def revise_message(
    principal: Editor, session: Session, message_id: uuid.UUID, body: schemas.RevisionIn
) -> schemas.MessageOut:
    """Report 19 (إ4): update a published alert; the replaced version is kept and a CAP «Update» goes out."""
    message = await service.get_in_scope(session, principal, message_id, lock=True)
    kept = await service.revise(session, principal, message, body)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="alert.revise",
        target=f"notification:{message_id}",
        reason=body.reason,
        details={"from_version": kept.version, "severity": message.severity},
    )
    await service.announce(session, message)
    out = await service.message_out(session, message)
    await session.commit()
    return out


@router.get("/notifications/{message_id}/revisions", response_model=list[schemas.RevisionOut])
async def message_revisions(principal: Editor, session: Session, message_id: uuid.UUID) -> list[schemas.RevisionOut]:
    """Report 19 (إ4): the versions of a published alert that its updates replaced, oldest first."""
    return await service.revisions(session, await service.get_in_scope(session, principal, message_id))


_SEVERITY_AR = {"extreme": "قصوى", "high": "مرتفعة", "medium": "متوسطة", "low": "منخفضة"}


@router.get("/notifications/{message_id}/revisions/export")
async def export_revisions(
    principal: Editor, session: Session, message_id: uuid.UUID, format: table_export.Format = "xlsx"
) -> Response:
    """Report 19 (إ4): the versions of an alert as CSV, Excel or PDF (the export rule)."""
    message = await service.get_in_scope(session, principal, message_id)
    items = await service.revisions(session, message)
    head = ["النسخة", "العنوان", "النص", "التعليمات", "الخطورة", "ينتهي", "سبب التحيين", "حيّنه", "تاريخ التحيين"]
    rows = [
        [
            r.version,
            r.title.get("ar", ""),
            r.body.get("ar", ""),
            r.instruction.get("ar", ""),
            _SEVERITY_AR.get(r.severity, r.severity),
            r.expires_at,
            r.reason,
            r.revised_by_name or "",
            r.revised_at,
        ]
        for r in items
    ]
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="alert.revisions_export",
        target=f"notification:{message_id}",
        details={"format": format, "count": len(rows)},
    )
    await session.commit()
    title = (message.title or {}).get("ar") or ""
    book = table_export.single("نسخ الإنذار المحيّن", head, rows, f"{title} · النسخة الحالية {message.version}")
    return table_export.respond(book, format, f"alert-revisions-{str(message_id)[:8]}")


@router.get("/alerts/active", response_model=list[schemas.MessageOut])
async def staff_active_alerts(principal: AlertReader, session: Session) -> list[schemas.MessageOut]:
    items, _ = await service.staff_list(session, principal, ["alert"], ["published"], 100, None)
    return items
