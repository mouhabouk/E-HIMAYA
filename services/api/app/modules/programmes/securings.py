"""The securings of the operations room, OS21 (Yamen 2026-11-18; additions/39-event-coverage,
docs/phase-os21/design-os21.md).

A tab «التأمينات» of the programmes, in two halves (running, closed). A regional room programs the securings of its
own gouvernorat: a preventive presence (stadium, fair, festival, market), a drill, an awareness seminar, or a special
type a manager built on one of them. A preventive presence is «normal» and the room may upgrade it to a large event
(with its reasons), and back. The room links agents and vehicles to the posts (conflicts refused), the field commander
keeps a log and the cases from the staff app and signs the mission report after it, the room approves or returns it,
and every closure freezes a report (SHA-256 digest, a PDF with a QR). A closed securing leaves the interactive map and
the staff app; the closed half keeps it on its own archive map.

Scope (Yamen 2026-11-18, 13:17 and 13:19): a regional room sees its gouvernorat only (and a border securing's, and
what the system administrator disclosed to it); the central room sees every gouvernorat or the ones it chose, can
take one back off, and every choice, grant and withdrawal is logged. A type hidden from someone (the catalogue items
``securings.type_*``) hides its securings from them everywhere and the server refuses them; the data stays.
"""

import hashlib
import json
import math
import re
import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import Select, and_, cast, func, or_, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import ApiError
from app.core.security import Principal, Role
from app.core.storage import get_store
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.layers.service import point as wkt_point
from app.modules.ops.models import FieldAgent, Resource, Shift, StaffDevice, Unit
from app.modules.orgs.models import Activity, Organization
from app.modules.programmes import securing_activity
from app.modules.programmes import securing_schemas as s
from app.modules.programmes.securing_models import (
    Securing,
    SecuringCase,
    SecuringDisclosure,
    SecuringDocument,
    SecuringLesson,
    SecuringLog,
    SecuringReport,
    SecuringResource,
    SecuringType,
)

ROOM_ROLES = frozenset({Role.OPERATOR, Role.OPS_MANAGER})
TYPE_ROLES = frozenset({Role.SYSADMIN, Role.OPS_MANAGER})
OPEN = ("planned", "running")
TYPE_LIST = "securing_type"
LAT = func.ST_Y(cast(Securing.location, Geometry))
LON = func.ST_X(cast(Securing.location, Geometry))
#: The grace after the start of a post before an agent counts late [SIM], and the time the commander has to sign.
GRACE = timedelta(minutes=10)
REPORT_WITHIN = timedelta(hours=24)
#: The watch loop: the cases of the last half hour against the threshold, the same kind thrice in ten minutes.
WINDOW = timedelta(minutes=30)
PATTERN_WINDOW = timedelta(minutes=10)
PATTERN_COUNT = 3
DOC_TYPES = frozenset({"application/pdf", "image/jpeg", "image/png", "image/webp"})
DOC_MAX_BYTES = 10 * 1024 * 1024
PHOTO_TYPES = frozenset({"image/jpeg", "image/png", "image/webp"})
PHOTO_MAX_BYTES = 8 * 1024 * 1024
PHOTOS_MAX = 12
CASE_CATEGORY = {"lost_child": "sos", "other": "other"}
CASE_NAMES = {
    "malaise": "توعّك",
    "injury": "إصابة",
    "fall": "سقوط",
    "burn": "حرق",
    "crush": "تدافع أو انضغاط",
    "lost_child": "طفل تائه",
    "other": "حالة أخرى",
}
REASON_NAMES = {
    "attendance": "عدد الحضور",
    "value": "قيمة العرض",
    "vip": "حضور شخصيات",
    "broadcast": "بث مباشر",
    "risk": "مخاطر خاصة",
}


def _now() -> datetime:
    return datetime.now(UTC)


def family_of(t: SecuringType) -> s.Family:
    return t.key if t.builtin else "special"  # type: ignore[return-value]


def label_of(t: SecuringType, level: str) -> str:
    """«حضور وقائي (تظاهرة كبرى)»: the name stays, the large event is added between brackets (Yamen 2026-11-18)."""
    return f"{t.name_ar} (تظاهرة كبرى)" if level == "major" else t.name_ar


def type_out(t: SecuringType) -> s.TypeOut:
    return s.TypeOut(
        id=t.id,
        key=t.key,
        base=t.base,
        family=family_of(t),
        builtin=t.builtin,
        names=(t.name_ar, t.name_fr or t.name_ar, t.name_en or t.name_fr or t.name_ar),
        color=t.color,
        icon=t.icon,
        fields=[s.FieldSpec(**f) for f in t.fields],
        secret=t.secret,
        active=t.active,
        gouvernorat_code=t.gouvernorat_code,
    )


def _is_admin(principal: Principal) -> bool:
    return Role.SYSADMIN in principal.roles


def in_room(principal: Principal) -> bool:
    return bool(ROOM_ROLES & principal.roles) and not principal.is_national


def can_types(principal: Principal) -> bool:
    return bool(TYPE_ROLES & principal.roles)


def can_write(principal: Principal, securing: Securing) -> bool:
    """The room of the securing's gouvernorat programs and follows it (and the system administrator)."""
    if _is_admin(principal):
        return True
    return in_room(principal) and principal.gouvernorat_code == securing.gouvernorat_code


def _require_write(principal: Principal, securing: Securing) -> None:
    if not can_write(principal, securing):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "securing_room_only")


def _require_open(securing: Securing) -> None:
    if securing.status not in OPEN:
        raise HTTPException(status.HTTP_409_CONFLICT, "securing_closed")


async def _audit(
    session: AsyncSession, principal: Principal | None, action: str, securing: Securing, **details: Any
) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=action,
        target=f"securing:{securing.ref}",
        details=details or None,
        gouvernorats=[securing.gouvernorat_code, *securing.extra_gouvernorats],
    )


# ---------------------------------------------------------------- scope: rooms, the central choice, the grants


async def _open_disclosures(session: AsyncSession, viewers: list[str]) -> list[SecuringDisclosure]:
    rows = await session.scalars(
        select(SecuringDisclosure).where(SecuringDisclosure.viewer.in_(viewers), SecuringDisclosure.closed_at.is_(None))
    )
    return list(rows.all())


async def scope_of(session: AsyncSession, principal: Principal) -> s.ScopeOut:
    if principal.is_national:
        rows = [r for r in await _open_disclosures(session, [principal.subject]) if r.kind == "selection"]
        if _is_admin(principal) or not rows or any(r.gouvernorat_code is None for r in rows):
            return s.ScopeOut(national=True, gouvernorats=None, granted=[])
        codes = sorted({r.gouvernorat_code for r in rows if r.gouvernorat_code is not None})
        return s.ScopeOut(national=True, gouvernorats=codes, granted=[])
    own = principal.gouvernorat_code
    rows = await _open_disclosures(session, [f"g:{own}", principal.subject])
    granted = sorted({r.gouvernorat_code for r in rows if r.kind == "grant" and r.gouvernorat_code is not None})
    return s.ScopeOut(national=False, gouvernorats=[own] if own else [], granted=[g for g in granted if g != own])


def _in_scope[*Ts](query: Select[*Ts], scope: s.ScopeOut) -> Select[*Ts]:
    if scope.gouvernorats is None:
        return query
    codes = [*scope.gouvernorats, *scope.granted]
    return query.where(or_(Securing.gouvernorat_code.in_(codes), Securing.extra_gouvernorats.overlap(codes)))


async def set_scope(session: AsyncSession, principal: Principal, body: s.ScopeIn) -> s.ScopeOut:
    """The central room's choice of gouvernorats, kept for this account; each one taken off or added is logged."""
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    now, actor, name = _now(), audit.actor_of(principal), audit.name_of(principal)
    current = [r for r in await _open_disclosures(session, [principal.subject]) if r.kind == "selection"]
    # «All» is the one row without a gouvernorat.
    wanted: set[int | None] = {None} if body.gouvernorats is None else set(body.gouvernorats)
    have = {r.gouvernorat_code for r in current}
    for r in current:
        if r.gouvernorat_code not in wanted:
            r.closed_at, r.closed_by, r.closed_by_name, r.close_reason = now, actor, name, "undo"
    for code in wanted - have:
        session.add(
            SecuringDisclosure(
                viewer=principal.subject,
                gouvernorat_code=code,
                kind="selection",
                opened_by=actor,
                opened_by_name=name,
            )
        )
    await session.flush()
    await audit.record(
        session,
        actor=actor,
        action="securing.scope",
        target=f"account:{principal.subject}",
        details={
            "added": sorted(c for c in wanted - have if c is not None),
            "removed": sorted(c for c in have - wanted if c is not None),
            "all": body.gouvernorats is None,
        },
    )
    return await scope_of(session, principal)


async def grant(session: AsyncSession, principal: Principal, body: s.GrantIn) -> SecuringDisclosure:
    row = SecuringDisclosure(
        viewer=body.viewer,
        gouvernorat_code=body.gouvernorat_code,
        kind="grant",
        opened_by=audit.actor_of(principal),
        opened_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="securing.disclose",
        target=f"viewer:{body.viewer}",
        details={"gouvernorat": body.gouvernorat_code},
        gouvernorats=[body.gouvernorat_code],
    )
    return row


async def revoke(
    session: AsyncSession, principal: Principal, disclosure_id: uuid.UUID, reason: str
) -> SecuringDisclosure:
    """The system administrator withdraws any disclosure (a grant or a central choice); the owner of a choice too."""
    row = await session.get(SecuringDisclosure, disclosure_id, with_for_update=True)
    if row is None:
        # Another viewer's disclosure is not even readable here (row security): refused like the rest.
        if not _is_admin(principal):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "sysadmin_only")
        raise HTTPException(status.HTTP_404_NOT_FOUND, "disclosure_not_found")
    if not _is_admin(principal) and not (row.kind == "selection" and row.viewer == principal.subject):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "sysadmin_only")
    if row.closed_at is None:
        row.closed_at, row.closed_by = _now(), audit.actor_of(principal)
        row.closed_by_name, row.close_reason = audit.name_of(principal), reason
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="securing.disclosure_revoke",
            target=f"viewer:{row.viewer}",
            reason=reason,
            details={"gouvernorat": row.gouvernorat_code, "kind": row.kind},
            gouvernorats=[row.gouvernorat_code] if row.gouvernorat_code else None,
        )
    await session.flush()
    return row


async def disclosures(session: AsyncSession, principal: Principal) -> list[s.DisclosureOut]:
    query = select(SecuringDisclosure).order_by(SecuringDisclosure.opened_at.desc()).limit(500)
    if not _is_admin(principal):
        query = query.where(SecuringDisclosure.viewer == principal.subject)
    return [
        s.DisclosureOut(
            id=r.id,
            viewer=r.viewer,
            gouvernorat_code=r.gouvernorat_code,
            kind=r.kind,
            opened_by_name=r.opened_by_name,
            opened_at=r.opened_at,
            closed_at=r.closed_at,
            closed_by_name=r.closed_by_name,
            close_reason=r.close_reason,
        )
        for r in (await session.scalars(query)).all()
    ]


# ---------------------------------------------------------------- types


async def type_rows(session: AsyncSession, principal: Principal, *, all_rows: bool = False) -> list[SecuringType]:
    """The types the caller may use: active, of its gouvernorat or national, not hidden from it."""
    rows = list(
        (await session.scalars(select(SecuringType).order_by(SecuringType.builtin.desc(), SecuringType.name_ar))).all()
    )
    if all_rows and can_types(principal):
        return rows
    hidden = await features.hidden_values(principal, TYPE_LIST)
    return [
        t
        for t in rows
        if t.active
        and family_of(t) not in hidden
        and (t.gouvernorat_code is None or principal.is_national or t.gouvernorat_code == principal.gouvernorat_code)
    ]


async def create_type(session: AsyncSession, principal: Principal, body: s.TypeIn) -> SecuringType:
    if not can_types(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    if body.key in ("presence", "drill", "seminar") or await session.scalar(
        select(SecuringType.id).where(SecuringType.key == body.key)
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "type_key_taken")
    row = SecuringType(
        **body.model_dump(exclude={"fields"}),
        fields=[f.model_dump() for f in body.fields],
        builtin=False,
        # A room head builds a type for its gouvernorat; the central room and the administrator for every one.
        gouvernorat_code=None if principal.is_national else principal.gouvernorat_code,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await audit.record(
        session, actor=audit.actor_of(principal), action="securing.type_create", target=f"type:{row.key}"
    )
    return row


async def patch_type(
    session: AsyncSession, principal: Principal, type_id: uuid.UUID, body: s.TypePatch
) -> SecuringType:
    if not can_types(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    # Read first (every staff account reads the types), lock only what this account may write: row security
    # hides a base type or another gouvernorat's type from a regional room's FOR UPDATE.
    row = await session.get(SecuringType, type_id)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "type_not_found")
    changes = body.model_dump(exclude_unset=True)
    if row.builtin and ({"active", "secret", "fields"} & set(changes)):
        # A base type is hidden from the permissions page, never withdrawn here.
        raise HTTPException(status.HTTP_409_CONFLICT, "builtin_type")
    if not (_is_admin(principal) or principal.is_national) and (
        row.gouvernorat_code is None or row.gouvernorat_code != principal.gouvernorat_code
    ):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "type_not_yours")
    row = await session.get(SecuringType, type_id, with_for_update=True, populate_existing=True)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "type_not_found")
    for key, value in changes.items():
        if value is None:
            continue
        setattr(row, key, [f.model_dump() for f in body.fields or []] if key == "fields" else value)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="securing.type_update",
        target=f"type:{row.key}",
        details={"fields": sorted(changes)},
    )
    return row


# ---------------------------------------------------------------- reading


async def _visible(
    session: AsyncSession, principal: Principal, securing: Securing, t: SecuringType, scope: s.ScopeOut | None = None
) -> bool:
    if not t.active and not _is_admin(principal):
        return False
    if family_of(t) in await features.hidden_values(principal, TYPE_LIST):
        return False
    if t.secret and not _is_admin(principal):
        # A secret type: who programmed it and its commander only (Yamen 2026-11-18, 13:04).
        if audit.actor_of(principal) != securing.created_by and principal.subject != securing.commander_subject:
            return False
    scope = scope or await scope_of(session, principal)
    if scope.gouvernorats is not None:
        codes = {*scope.gouvernorats, *scope.granted}
        if securing.gouvernorat_code not in codes and not codes & set(securing.extra_gouvernorats):
            return False
    return True


async def load(
    session: AsyncSession, principal: Principal, securing_id: uuid.UUID, *, lock: bool = False
) -> tuple[Securing, SecuringType]:
    query = select(Securing).where(Securing.id == securing_id)
    securing = await session.scalar(query.with_for_update() if lock else query)
    if securing is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "securing_not_found")
    t = await session.get(SecuringType, securing.type_id)
    assert t is not None
    if not await _visible(session, principal, securing, t):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "securing_not_found")
    return securing, t


async def _counts(
    session: AsyncSession, ids: list[uuid.UUID]
) -> tuple[dict[uuid.UUID, int], dict[uuid.UUID, int], dict[uuid.UUID, str]]:
    if not ids:
        return {}, {}, {}
    res = dict(
        (
            await session.execute(
                select(SecuringResource.securing_id, func.count())
                .where(SecuringResource.securing_id.in_(ids))
                .group_by(SecuringResource.securing_id)
            )
        ).all()
    )
    cases = dict(
        (
            await session.execute(
                select(SecuringCase.securing_id, func.sum(SecuringCase.count))
                .where(SecuringCase.securing_id.in_(ids))
                .group_by(SecuringCase.securing_id)
            )
        ).all()
    )
    reports = dict(
        (
            await session.execute(
                select(SecuringReport.securing_id, SecuringReport.state).where(SecuringReport.securing_id.in_(ids))
            )
        ).all()
    )
    return res, {k: int(v) for k, v in cases.items()}, reports


async def _orgs(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, s.OrgRef]:
    if not ids:
        return {}
    rows = (await session.execute(select(Organization.id, Organization.name).where(Organization.id.in_(ids)))).all()
    return {i: s.OrgRef(id=i, name=n) for i, n in rows}


async def summaries(
    session: AsyncSession,
    principal: Principal,
    statuses: tuple[str, ...],
    *,
    org_id: uuid.UUID | None = None,
    major_only: bool = False,
) -> list[s.SecuringSummary]:
    scope = await scope_of(session, principal)
    query = _in_scope(
        select(Securing, SecuringType, LAT, LON).join(SecuringType, SecuringType.id == Securing.type_id), scope
    ).where(Securing.status.in_(statuses))
    if org_id is not None:
        query = query.where(Securing.org_id == org_id)
    if major_only:
        query = query.where(Securing.level == "major")
    order = Securing.starts_at.desc() if "closed" in statuses else Securing.starts_at
    rows = [r for r in (await session.execute(query.order_by(order).limit(1000))).all()]
    kept = [(x, t, lat, lon) for x, t, lat, lon in rows if await _visible(session, principal, x, t, scope)]
    res, cases, reports = await _counts(session, [x.id for x, *_ in kept])
    orgs = await _orgs(session, {x.org_id for x, *_ in kept if x.org_id})
    return [
        _summary(
            x,
            t,
            lat,
            lon,
            orgs.get(x.org_id) if x.org_id else None,
            res.get(x.id, 0),
            cases.get(x.id, 0),
            reports.get(x.id),
        )
        for x, t, lat, lon in kept
    ]


def _summary(
    x: Securing,
    t: SecuringType,
    lat: float | None,
    lon: float | None,
    org: s.OrgRef | None,
    resources: int,
    cases: int,
    report: str | None,
) -> s.SecuringSummary:
    return s.SecuringSummary(
        id=x.id,
        ref=x.ref,
        type_key=t.key,
        family=family_of(t),
        base=t.base,
        label=label_of(t, x.level),
        color=t.color,
        icon=t.icon,
        level=x.level,
        title=x.title,
        gouvernorat_code=x.gouvernorat_code,
        extra_gouvernorats=list(x.extra_gouvernorats),
        place_name=x.place_name,
        lat=lat,
        lon=lon,
        org=org,
        source=x.source,
        starts_at=x.starts_at,
        ends_at=x.ends_at,
        attendance=x.attendance,
        commander_name=x.commander_name,
        status=x.status,
        resources=resources,
        cases=cases,
        report_state=report,
        closed_at=x.closed_at,
        closure_digest=x.closure_digest,
        closed_by_name=x.closed_by_name,
        closed_by_number=(x.closure or {}).get("closed_by_number"),
    )


def lesson_out(r: SecuringLesson, today: date | None = None) -> s.LessonOut:
    today = today or _now().date()
    return s.LessonOut(
        id=r.id,
        securing_id=r.securing_id,
        kind=r.kind,
        text=r.text,
        owner=r.owner,
        due_on=r.due_on,
        status=r.status,
        proof=r.proof,
        overdue=r.kind == "recommendation"
        and r.due_on is not None
        and r.due_on < today
        and r.status in ("open", "in_progress"),
        created_by_name=r.created_by_name,
        updated_at=r.updated_at,
    )


def report_out(r: SecuringReport | None) -> s.ReportOut | None:
    if r is None:
        return None
    return s.ReportOut(
        state=r.state,
        narrative=r.narrative,
        difficulties=r.difficulties,
        recommendations=r.recommendations,
        attendance=r.attendance,
        photos=len(r.photos),
        signed_at=r.signed_at,
        signed_by_name=r.signed_by_name,
        digest=r.digest,
        returned_note=r.returned_note,
        reviewed_at=r.reviewed_at,
        reviewed_by_name=r.reviewed_by_name,
    )


async def resource_list(session: AsyncSession, securing_id: uuid.UUID) -> list[s.ResourceOut]:
    rlat = func.ST_Y(cast(Resource.location, Geometry))
    rlon = func.ST_X(cast(Resource.location, Geometry))
    rows = (
        await session.execute(
            select(SecuringResource, rlat, rlon, Resource.location_at)
            .outerjoin(Resource, Resource.id == SecuringResource.resource_id)
            .where(SecuringResource.securing_id == securing_id)
            .order_by(SecuringResource.post, SecuringResource.kind, SecuringResource.label)
        )
    ).all()
    return [
        s.ResourceOut(
            id=r.id,
            kind=r.kind,
            ref_id=r.agent_id or r.resource_id,
            label=r.label,
            post=r.post,
            starts_at=r.starts_at,
            ends_at=r.ends_at,
            arrived_at=r.arrived_at,
            away=r.away,
            away_count=r.away_count,
            lat=lat,
            lon=lon,
            position_at=at,
        )
        for r, lat, lon, at in rows
    ]


def case_out(c: SecuringCase) -> s.CaseOut:
    return s.CaseOut(
        id=c.id,
        at=c.at,
        kind=c.kind,
        severity=c.severity,
        count=c.count,
        post=c.post,
        note=c.note,
        outcome=c.outcome,
        incident_id=c.incident_id,
        author_name=c.author_name,
    )


def doc_out(d: SecuringDocument) -> s.DocumentOut:
    return s.DocumentOut(
        id=d.id,
        name=d.name,
        content_type=d.content_type,
        size=d.size,
        digest=d.digest,
        visibility=d.visibility,
        created_by_name=d.created_by_name,
        created_at=d.created_at,
    )


async def detail(
    session: AsyncSession, principal: Principal, x: Securing, t: SecuringType, *, commander: bool = False
) -> s.SecuringDetail:
    lat, lon = (await session.execute(select(LAT, LON).where(Securing.id == x.id))).one()
    res, cases, reports = await _counts(session, [x.id])
    orgs = await _orgs(session, {x.org_id} if x.org_id else set())
    base = _summary(
        x,
        t,
        lat,
        lon,
        orgs.get(x.org_id) if x.org_id else None,
        res.get(x.id, 0),
        cases.get(x.id, 0),
        reports.get(x.id),
    )
    docs = select(SecuringDocument).where(SecuringDocument.securing_id == x.id)
    if commander:
        docs = docs.where(SecuringDocument.visibility == "commander")
    logs = (
        await session.scalars(select(SecuringLog).where(SecuringLog.securing_id == x.id).order_by(SecuringLog.at))
    ).all()
    lessons = (
        await session.scalars(
            select(SecuringLesson).where(SecuringLesson.securing_id == x.id).order_by(SecuringLesson.created_at)
        )
    ).all()
    writable = can_write(principal, x) and not commander
    item = await securing_activity.linked(session, x.id)
    return s.SecuringDetail(
        **base.model_dump(),
        description=x.description,
        fields=x.fields,
        level_reasons=list(x.level_reasons),
        level_note=x.level_note,
        level_by_name=x.level_by_name,
        level_at=x.level_at,
        case_threshold=x.case_threshold,
        commander_subject=x.commander_subject,
        resource_list=await resource_list(session, x.id),
        documents=[doc_out(d) for d in (await session.scalars(docs.order_by(SecuringDocument.created_at))).all()],
        case_list=[
            case_out(c)
            for c in (
                await session.scalars(
                    select(SecuringCase).where(SecuringCase.securing_id == x.id).order_by(SecuringCase.at)
                )
            ).all()
        ],
        log=[
            s.LogOut(
                id=g.id,
                at=g.at,
                kind=g.kind,
                text=g.text,
                resource_id=g.resource_id,
                figure=g.figure,
                source=g.source,
                author_name=g.author_name,
            )
            for g in logs
        ],
        report=report_out(await session.get(SecuringReport, x.id)),
        lessons=[lesson_out(r) for r in lessons],
        cancel_reason=x.cancel_reason,
        pending_reason=(x.closure or {}).get("pending_reason"),
        pending_count=len((x.closure or {}).get("pending_recommendations") or []),
        can=s.Can(
            edit=writable and x.status in OPEN,
            upgrade=writable and x.status in OPEN and t.base == "presence",
            close=writable and x.status in OPEN,
            review=writable and x.status in OPEN,
            lessons=writable,
        ),
        activity=s.ActivityRef(item_id=item.id, period_id=item.period_id, on_date=item.on_date, status=item.status)
        if item is not None
        else None,
    )


# ---------------------------------------------------------------- programming


async def _ref(session: AsyncSession, code: int, at: datetime) -> str:
    prefix = f"SEC-{code:02d}-{at.year}-"
    n = await session.scalar(select(func.count()).where(Securing.ref.like(prefix + "%"))) or 0
    return f"{prefix}{n + 1:04d}"


def _clean_fields(t: SecuringType, values: dict[str, Any]) -> dict[str, Any]:
    """The values of the type's extra fields (a key the type does not have is refused)."""
    known = {f["key"]: f["kind"] for f in t.fields}
    out: dict[str, Any] = {}
    for key, value in values.items():
        if key not in known:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_field")
        if len(json.dumps(value, ensure_ascii=False)) > 4000:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "field_too_long")
        out[key] = value
    return out


async def _type_by_key(session: AsyncSession, principal: Principal, key: str) -> SecuringType:
    for t in await type_rows(session, principal):
        if t.key == key:
            return t
    raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "type_unknown_or_hidden")


async def _org_in(session: AsyncSession, org_id: uuid.UUID, code: int) -> Organization:
    org = await session.get(Organization, org_id)
    if org is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "org_not_found")
    if org.gouvernorat_code is not None and org.gouvernorat_code != code:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "org_outside_gouvernorat")
    return org


async def create(session: AsyncSession, principal: Principal, body: s.SecuringIn, **extra: Any) -> Securing:
    if not (in_room(principal) or _is_admin(principal)):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "securing_room_only")
    code = principal.gouvernorat_code if not principal.is_national else body.gouvernorat_code
    if code is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_required")
    if body.gouvernorat_code is not None and body.gouvernorat_code != code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    if body.ends_at <= body.starts_at:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "dates_reversed")
    if (body.lat is None) != (body.lon is None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "bad_coordinates")
    t = await _type_by_key(session, principal, body.type_key)
    org = await _org_in(session, body.org_id, code) if body.org_id else None
    lat, lon = body.lat, body.lon
    if lat is None and org is not None:
        lat, lon = (
            await session.execute(
                select(
                    func.ST_Y(cast(Organization.location, Geometry)), func.ST_X(cast(Organization.location, Geometry))
                ).where(Organization.id == org.id)
            )
        ).one()
    actor = audit.actor_of(principal)
    x = Securing(
        ref=await _ref(session, code, body.starts_at),
        type_id=t.id,
        title=body.title,
        description=body.description,
        gouvernorat_code=code,
        extra_gouvernorats=sorted(set(body.extra_gouvernorats) - {code}),
        place_name=body.place_name or (org.name if org else ""),
        location=wkt_point(lat, lon) if lat is not None and lon is not None else None,
        org_id=body.org_id,
        starts_at=body.starts_at,
        ends_at=body.ends_at,
        attendance=body.attendance,
        commander_subject=body.commander_subject,
        commander_name=body.commander_name,
        fields=_clean_fields(t, body.fields),
        case_threshold=body.case_threshold,
        status="planned",
        created_by=actor,
        created_by_name=audit.name_of(principal),
        **extra,
    )
    session.add(x)
    await session.flush()
    # Self-audit item 10: the securing is its activity in the programme (linked or created, never a second one).
    await securing_activity.attach(session, x, t, body.sched_item_id, by=audit.name_of(principal))
    await _audit(session, principal, "securing.create", x, type=t.key)
    return x


async def from_activity(session: AsyncSession, principal: Principal, activity_id: uuid.UUID) -> Securing:
    """An event an institution declared (P2b) becomes a preventive presence in one click."""
    activity = await session.get(Activity, activity_id)
    if activity is None or activity.kind != "event":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "activity_not_found")
    if await session.scalar(select(Securing.id).where(Securing.activity_id == activity_id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "activity_already_secured")
    org = await session.get(Organization, activity.org_id)
    assert org is not None
    starts = datetime.combine(activity.starts_on, datetime.min.time(), UTC) + timedelta(hours=8)
    ends = datetime.combine(activity.ends_on or activity.starts_on, datetime.min.time(), UTC) + timedelta(hours=23)
    body = s.SecuringIn(
        type_key="presence",
        title=activity.title[:200] if len(activity.title) >= 3 else f"تظاهرة {org.name}"[:200],
        description=activity.notes or "",
        gouvernorat_code=org.gouvernorat_code if principal.is_national else None,
        org_id=org.id,
        starts_at=starts,
        ends_at=ends,
        attendance=activity.participants,
    )
    return await create(session, principal, body, activity_id=activity.id, source="declaration")


async def patch(
    session: AsyncSession, principal: Principal, x: Securing, t: SecuringType, body: s.SecuringPatch
) -> None:
    _require_write(principal, x)
    _require_open(x)
    changes = body.model_dump(exclude_unset=True)
    lat, lon = changes.pop("lat", None), changes.pop("lon", None)
    if (lat is None) != (lon is None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "bad_coordinates")
    if lat is not None:
        x.location = wkt_point(lat, lon)
    if "org_id" in changes and changes["org_id"] is not None:
        await _org_in(session, changes["org_id"], x.gouvernorat_code)
    if "fields" in changes and changes["fields"] is not None:
        changes["fields"] = _clean_fields(t, changes["fields"])
    if "extra_gouvernorats" in changes and changes["extra_gouvernorats"] is not None:
        changes["extra_gouvernorats"] = sorted(set(changes["extra_gouvernorats"]) - {x.gouvernorat_code})
    for key, value in changes.items():
        if value is not None or key in ("org_id", "attendance", "commander_subject", "commander_name"):
            setattr(x, key, value)
    if x.ends_at <= x.starts_at:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "dates_reversed")
    x.updated_at = _now()
    await session.flush()
    await securing_activity.follow(session, x, t, by=audit.name_of(principal))
    await _audit(session, principal, "securing.update", x, fields=sorted([*changes, *(["location"] if lat else [])]))


async def set_level(session: AsyncSession, principal: Principal, x: Securing, t: SecuringType, body: s.LevelIn) -> None:
    """A preventive presence upgraded to a large event (its reasons), or back to normal; both logged."""
    _require_write(principal, x)
    _require_open(x)
    if t.base != "presence":
        raise HTTPException(status.HTTP_409_CONFLICT, "level_presence_only")
    if body.level == x.level:
        raise HTTPException(status.HTTP_409_CONFLICT, "level_unchanged")
    if body.level == "major" and not body.reasons:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "level_reasons_required")
    x.level = body.level
    x.level_reasons = list(body.reasons) if body.level == "major" else []
    x.level_note, x.level_by_name, x.level_at = body.note, audit.name_of(principal), _now()
    session.add(
        SecuringLog(
            securing_id=x.id,
            at=_now(),
            kind="level",
            text=f"{label_of(t, x.level)}: {body.note}",
            source="room",
            author=audit.actor_of(principal),
            author_name=audit.name_of(principal),
        )
    )
    await session.flush()
    await _audit(session, principal, "securing.level", x, level=body.level, reasons=list(body.reasons))


async def _follow(session: AsyncSession, x: Securing, principal: Principal | None) -> None:
    """Self-audit item 10: the programme's activity follows the securing's status."""
    t = await session.get(SecuringType, x.type_id)
    if t is not None:
        await securing_activity.follow(session, x, t, by=audit.name_of(principal) if principal else None)


async def _status_line(session: AsyncSession, x: Securing, text: str, principal: Principal | None) -> None:
    session.add(
        SecuringLog(
            securing_id=x.id,
            at=_now(),
            kind="status",
            text=text,
            source="room" if principal else "system",
            author=audit.actor_of(principal),
            author_name=audit.name_of(principal),
        )
    )


async def start(session: AsyncSession, principal: Principal, x: Securing) -> None:
    _require_write(principal, x)
    if x.status != "planned":
        raise HTTPException(status.HTTP_409_CONFLICT, "securing_not_planned")
    x.status, x.started_at = "running", _now()
    await _status_line(session, x, "بدأ التأمين", principal)
    await session.flush()
    await _follow(session, x, principal)
    await _audit(session, principal, "securing.start", x)


async def cancel(session: AsyncSession, principal: Principal, x: Securing, reason: str) -> None:
    _require_write(principal, x)
    if x.status != "planned":
        raise HTTPException(status.HTTP_409_CONFLICT, "securing_not_planned")
    x.status, x.cancel_reason = "cancelled", reason
    await session.flush()
    await _follow(session, x, principal)
    await _audit(session, principal, "securing.cancel", x, reason=reason)


# ---------------------------------------------------------------- resources and conflicts


def _overlap(a0: datetime, a1: datetime, b0: Any, b1: Any) -> Any:
    return and_(b0 < a1, b1 > a0)


async def conflicts(
    session: AsyncSession, x: Securing, kind: str, ref_id: uuid.UUID, since: datetime, until: datetime
) -> list[s.Conflict]:
    out: list[s.Conflict] = []
    column = SecuringResource.agent_id if kind == "agent" else SecuringResource.resource_id
    other = (
        await session.execute(
            select(Securing.ref, Securing.title)
            .join(SecuringResource, SecuringResource.securing_id == Securing.id)
            .where(
                column == ref_id,
                Securing.id != x.id,
                Securing.status.in_(OPEN),
                _overlap(since, until, SecuringResource.starts_at, SecuringResource.ends_at),
            )
        )
    ).all()
    out += [s.Conflict(reason="securing", detail=f"{ref} · {title}") for ref, title in other]
    now = _now()
    if kind == "vehicle":
        vehicle = await session.get(Resource, ref_id)
        if vehicle is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "resource_not_found")
        if vehicle.retired_on is not None or vehicle.status == "out_of_service" or vehicle.maint_since is not None:
            out.append(s.Conflict(reason="maintenance", detail=vehicle.maint_reason or vehicle.out_reason or ""))
        elif vehicle.status == "assigned" and since <= now + timedelta(hours=2):
            out.append(s.Conflict(reason="intervention", detail=vehicle.label))
    else:
        agent = await session.get(FieldAgent, ref_id)
        if agent is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "agent_not_found")
        if agent.status in ("disabled", "deleted"):
            out.append(s.Conflict(reason="unavailable", detail=agent.status))
        elif since <= now + timedelta(hours=2):
            busy = await session.scalar(
                select(Resource.label)
                .join(Shift, Shift.resource_id == Resource.id)
                .where(Shift.ended_at.is_(None), Shift.crew_agent_ids.contains([ref_id]), Resource.status == "assigned")
                .limit(1)
            )
            if busy:
                out.append(s.Conflict(reason="intervention", detail=busy))
    return out


async def candidates(session: AsyncSession, principal: Principal, x: Securing) -> list[s.Candidate]:
    """The agents of the gouvernorat and its vehicles, each with what would stop it being linked."""
    linked = {
        (r.kind, r.agent_id or r.resource_id)
        for r in (await session.scalars(select(SecuringResource).where(SecuringResource.securing_id == x.id))).all()
    }
    out: list[s.Candidate] = []
    agents = (
        await session.scalars(
            select(FieldAgent)
            .where(FieldAgent.gouvernorat_code == x.gouvernorat_code, FieldAgent.status != "deleted")
            .order_by(FieldAgent.name)
            .limit(400)
        )
    ).all()
    for a in agents:
        out.append(
            s.Candidate(
                kind="agent",
                id=a.id,
                label=a.name,
                detail=" · ".join(p for p in (a.function, a.shift_label or "") if p),
                linked=("agent", a.id) in linked,
                conflicts=await conflicts(session, x, "agent", a.id, x.starts_at, x.ends_at),
            )
        )
    vehicles = (
        await session.execute(
            select(Resource, Unit.name_ar)
            .join(Unit, Unit.id == func.coalesce(Resource.stationed_unit_id, Resource.unit_id))
            .where(Unit.gouvernorat_code == x.gouvernorat_code, Resource.retired_on.is_(None))
            .order_by(Unit.name_ar, Resource.label)
            .limit(400)
        )
    ).all()
    for v, unit in vehicles:
        out.append(
            s.Candidate(
                kind="vehicle",
                id=v.id,
                label=v.label,
                detail=f"{unit} · {v.kind}",
                linked=("vehicle", v.id) in linked,
                conflicts=await conflicts(session, x, "vehicle", v.id, x.starts_at, x.ends_at),
            )
        )
    return out


async def commanders(session: AsyncSession, x: Securing) -> list[s.Commander]:
    """The team leaders on duty in the gouvernorat (their staff app receives the securing)."""
    rows = (
        await session.execute(
            select(Shift.subject, Shift.leader_name, Resource.label)
            .join(Resource, Resource.id == Shift.resource_id)
            .where(Shift.ended_at.is_(None), Shift.gouvernorat_code == x.gouvernorat_code)
            .order_by(Shift.started_at.desc())
        )
    ).all()
    seen: set[str] = set()
    out = []
    for subject, name, label in rows:
        if subject not in seen:
            seen.add(subject)
            out.append(s.Commander(subject=subject, name=name, vehicle=label))
    return out


async def link_resource(session: AsyncSession, principal: Principal, x: Securing, body: s.ResourceIn) -> None:
    _require_write(principal, x)
    _require_open(x)
    since, until = body.starts_at or x.starts_at, body.ends_at or x.ends_at
    if until <= since:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "dates_reversed")
    column = SecuringResource.agent_id if body.kind == "agent" else SecuringResource.resource_id
    if await session.scalar(select(SecuringResource.id).where(SecuringResource.securing_id == x.id, column == body.id)):
        raise HTTPException(status.HTTP_409_CONFLICT, "resource_already_linked")
    found = await conflicts(session, x, body.kind, body.id, since, until)
    blocking = [c for c in found if c.reason != "securing" or body.override_reason is None]
    if blocking:
        raise ApiError(status.HTTP_409_CONFLICT, "resource_conflict", conflicts=[c.model_dump() for c in blocking])
    if body.kind == "agent":
        agent = await session.get(FieldAgent, body.id)
        assert agent is not None
        if agent.gouvernorat_code != x.gouvernorat_code:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
        label = agent.name
    else:
        vehicle = await session.get(Resource, body.id)
        assert vehicle is not None
        label = vehicle.label
    row = SecuringResource(
        securing_id=x.id,
        kind=body.kind,
        agent_id=body.id if body.kind == "agent" else None,
        resource_id=body.id if body.kind == "vehicle" else None,
        label=label,
        post=body.post,
        starts_at=since,
        ends_at=until,
        created_by=audit.actor_of(principal),
    )
    session.add(row)
    await session.flush()
    await _audit(
        session, principal, "securing.resource_link", x, kind=body.kind, label=label, override=body.override_reason
    )


async def unlink_resource(session: AsyncSession, principal: Principal, x: Securing, link_id: uuid.UUID) -> None:
    _require_write(principal, x)
    _require_open(x)
    row = await session.get(SecuringResource, link_id)
    if row is None or row.securing_id != x.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "resource_not_found")
    await session.delete(row)
    await session.flush()
    await _audit(session, principal, "securing.resource_unlink", x, label=row.label)


# ---------------------------------------------------------------- documents


async def add_document(
    session: AsyncSession,
    principal: Principal,
    x: Securing,
    name: str,
    visibility: str,
    content_type: str,
    data: bytes,
) -> SecuringDocument:
    _require_write(principal, x)
    _require_open(x)
    if content_type not in DOC_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "document_type")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "document_empty")
    key = f"securings/{x.id}/{uuid.uuid4()}"
    await get_store().put(key, data, content_type)
    row = SecuringDocument(
        securing_id=x.id,
        name=name,
        content_type=content_type,
        size=len(data),
        storage_key=key,
        digest=hashlib.sha256(data).hexdigest(),
        visibility=visibility,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await _audit(session, principal, "securing.document", x, name=name, visibility=visibility)
    return row


async def document_url(session: AsyncSession, x: Securing, doc_id: uuid.UUID, *, commander: bool = False) -> str:
    row = await session.get(SecuringDocument, doc_id)
    if row is None or row.securing_id != x.id or (commander and row.visibility != "commander"):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document_not_found")
    safe = re.sub(r'["\\\r\n]', "_", row.name)
    return get_store().presign_get(
        row.storage_key, content_type=row.content_type, disposition=f'inline; filename="{safe}"'
    )


async def delete_document(session: AsyncSession, principal: Principal, x: Securing, doc_id: uuid.UUID) -> None:
    _require_write(principal, x)
    _require_open(x)
    row = await session.get(SecuringDocument, doc_id)
    if row is None or row.securing_id != x.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "document_not_found")
    await session.delete(row)
    await session.flush()
    await get_store().delete(row.storage_key)
    await _audit(session, principal, "securing.document_delete", x, name=row.name)


# ---------------------------------------------------------------- the field: the commander's log, the cases


async def mine(session: AsyncSession, principal: Principal) -> list[s.SecuringSummary]:
    """The securings this team leader commands: planned or running, and the closed ones whose report waits."""
    rows = (
        await session.execute(
            select(Securing, SecuringType, LAT, LON)
            .join(SecuringType, SecuringType.id == Securing.type_id)
            .where(
                Securing.commander_subject == principal.subject,
                Securing.status.in_(OPEN),
            )
            .order_by(Securing.starts_at)
        )
    ).all()
    kept = [(x, t, la, lo) for x, t, la, lo in rows if await _visible(session, principal, x, t)]
    res, cases, reports = await _counts(session, [x.id for x, *_ in kept])
    return [
        _summary(x, t, la, lo, None, res.get(x.id, 0), cases.get(x.id, 0), reports.get(x.id)) for x, t, la, lo in kept
    ]


async def as_commander(
    session: AsyncSession, principal: Principal, securing_id: uuid.UUID, *, lock: bool = False
) -> tuple[Securing, SecuringType]:
    """A securing of this commander still on the staff app: a closed or cancelled one leaves it (Yamen 13:24)."""
    x, t = await load(session, principal, securing_id, lock=lock)
    if x.commander_subject != principal.subject or x.status not in OPEN:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "securing_not_found")
    return x, t


async def add_case(session: AsyncSession, principal: Principal, x: Securing, body: s.CaseIn) -> bool:
    """A case on site, without a name; sent again from a phone that was offline, it is kept once."""
    if await session.scalar(select(SecuringCase.id).where(SecuringCase.client_id == body.client_id)):
        return False
    session.add(
        SecuringCase(
            securing_id=x.id,
            client_id=body.client_id,
            at=min(body.at, _now()),
            kind=body.kind,
            severity=body.severity,
            count=body.count,
            post=body.post,
            note=body.note,
            outcome=body.outcome,
            author=audit.actor_of(principal),
            author_name=audit.name_of(principal),
        )
    )
    await session.flush()
    return True


async def add_log(
    session: AsyncSession, principal: Principal, x: Securing, body: s.LogIn, *, source: str = "commander"
) -> bool:
    if await session.scalar(select(SecuringLog.id).where(SecuringLog.client_id == body.client_id)):
        return False
    link: SecuringResource | None = None
    if body.resource_id is not None:
        link = await session.get(SecuringResource, body.resource_id)
        if link is None or link.securing_id != x.id:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "resource_not_found")
    if body.kind in ("arrival", "away", "back") and link is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "resource_required")
    at = min(body.at, _now())
    if link is not None:
        if body.kind == "arrival" and link.arrived_at is None:
            link.arrived_at, link.away = at, False
        elif body.kind == "away" and not link.away:
            link.away, link.away_count = True, link.away_count + 1
        elif body.kind == "back":
            link.away = False
    if body.kind == "attendance" and body.figure is not None:
        x.attendance = body.figure
    session.add(
        SecuringLog(
            securing_id=x.id,
            client_id=body.client_id,
            at=at,
            kind=body.kind,
            text=body.text,
            resource_id=body.resource_id,
            figure=body.figure,
            source=source,
            author=audit.actor_of(principal),
            author_name=audit.name_of(principal),
        )
    )
    await session.flush()
    return True


async def convert(session: AsyncSession, principal: Principal, x: Securing, case_id: uuid.UUID) -> s.ConvertOut:
    """A case becomes an intervention: a report entered by the room at the securing's place, grouped into a new
    incident, with the nearest hospitals (OS5)."""
    from app.modules.ops import hospitals
    from app.modules.ops import service as incidents
    from app.modules.ops.models import Incident
    from app.modules.ops.schemas import IncidentLinkIn
    from app.modules.reports import intake
    from app.modules.reports.models import Report
    from app.modules.reports.schemas import LocationIn, RoomReportIn

    _require_write(principal, x)
    _require_open(x)
    case = await session.get(SecuringCase, case_id, with_for_update=True)
    if case is None or case.securing_id != x.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "case_not_found")
    if case.incident_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "case_already_converted")
    lat, lon = (await session.execute(select(LAT, LON).where(Securing.id == x.id))).one()
    if lat is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "securing_without_location")
    text = f"حالة من التأمين {x.ref} ({x.title}): {CASE_NAMES[case.kind]}، عدد {case.count}"
    if case.post:
        text += f"، المركز {case.post}"
    if case.note:
        text += f". {case.note}"
    body = RoomReportIn(
        category=CASE_CATEGORY.get(case.kind, "medical"),
        location=LocationIn(lat=lat, lon=lon, accuracy_m=50.0),
        channel="radio",
        text=text,
    )
    report_id = await intake.create(session, principal, body)
    report = await session.get(Report, report_id, with_for_update=True)
    assert report is not None
    link = IncidentLinkIn(action="new", override_reason=f"حالة من التأمين {x.ref}")
    await incidents.link(session, principal, report, link, audit.actor_of(principal))
    await session.refresh(report)
    assert report.incident_id is not None
    case.incident_id, case.outcome = report.incident_id, "evacuated"
    await session.flush()
    incident = await session.get(Incident, report.incident_id)
    assert incident is not None
    near = await hospitals.nearest(session, principal, incident)
    await _audit(session, principal, "securing.case_convert", x, case=str(case.id), incident=str(incident.id))
    return s.ConvertOut(
        case=case_out(case),
        incident_id=incident.id,
        report_id=report_id,
        hospitals=[h.model_dump(mode="json") for h in near],
    )


# ---------------------------------------------------------------- the mission report


async def _report(session: AsyncSession, x: Securing, *, lock: bool = True) -> SecuringReport:
    row = await session.get(SecuringReport, x.id, with_for_update=lock)
    if row is None:
        row = SecuringReport(securing_id=x.id, state="draft", photos=[])
        session.add(row)
        await session.flush()
    return row


async def save_report(session: AsyncSession, principal: Principal, x: Securing, body: s.ReportIn) -> SecuringReport:
    row = await _report(session, x)
    if row.state in ("signed", "approved"):
        raise HTTPException(status.HTTP_409_CONFLICT, "report_signed")
    row.narrative, row.difficulties, row.recommendations = body.narrative, body.difficulties, body.recommendations
    row.attendance = body.attendance
    row.updated_at = _now()
    await session.flush()
    return row


async def add_photo(
    session: AsyncSession, principal: Principal, x: Securing, content_type: str, data: bytes
) -> SecuringReport:
    if content_type not in PHOTO_TYPES:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "photo_type")
    row = await _report(session, x)
    if row.state in ("signed", "approved"):
        raise HTTPException(status.HTTP_409_CONFLICT, "report_signed")
    if len(row.photos) >= PHOTOS_MAX:
        raise HTTPException(status.HTTP_409_CONFLICT, "too_many_photos")
    key = f"securings/{x.id}/report/{uuid.uuid4()}"
    await get_store().put(key, data, content_type)
    row.photos = [*row.photos, {"key": key, "type": content_type, "digest": hashlib.sha256(data).hexdigest()}]
    await session.flush()
    return row


def digest_of(snapshot: dict[str, Any]) -> str:
    return hashlib.sha256(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


async def sign_report(
    session: AsyncSession, principal: Principal, x: Securing, t: SecuringType, body: s.SignIn, device: StaffDevice
) -> SecuringReport:
    """The commander signs (a drawn signature on the phone, the app unlocked by its PIN): the report is frozen with
    the automatic part (resources, cases, timeline) and its digest; the room approves or returns it."""
    row = await _report(session, x)
    if row.state in ("signed", "approved"):
        raise HTTPException(status.HTTP_409_CONFLICT, "report_signed")
    if len(row.narrative) < 10:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "report_narrative_required")
    current = await detail(session, principal, x, t, commander=True)
    snapshot = {
        "securing": current.model_dump(mode="json", exclude={"can", "report", "lessons", "documents", "status"}),
        "narrative": row.narrative,
        "difficulties": row.difficulties,
        "recommendations": row.recommendations,
        "attendance": row.attendance,
        "photos": [p["digest"] for p in row.photos],
    }
    row.state, row.signed_at, row.signed_by = "signed", _now(), principal.subject
    row.signed_by_name, row.device_id, row.signature = audit.name_of(principal), device.id, body.signature
    row.snapshot, row.digest, row.returned_note = snapshot, digest_of(snapshot), None
    await session.flush()
    await _audit(session, principal, "securing.report_sign", x, digest=row.digest)
    return row


async def review_report(
    session: AsyncSession, principal: Principal, x: Securing, *, approve: bool, note: str | None = None
) -> SecuringReport:
    _require_write(principal, x)
    _require_open(x)
    row = await session.get(SecuringReport, x.id, with_for_update=True)
    if row is None or row.state != "signed":
        raise HTTPException(status.HTTP_409_CONFLICT, "report_not_signed")
    row.reviewed_at, row.reviewed_by, row.reviewed_by_name = _now(), audit.actor_of(principal), audit.name_of(principal)
    if approve:
        row.state = "approved"
    else:
        # Returned with the room's note: the commander corrects and signs again.
        row.state, row.returned_note = "returned", note
        row.digest = row.snapshot = row.signature = row.signed_at = None
    await session.flush()
    await _audit(session, principal, "securing.report_" + ("approve" if approve else "return"), x, note=note)
    return row


# ---------------------------------------------------------------- closing


def number_of(principal: Principal) -> str | None:
    """The professional number of a room agent: the ``matricule`` claim of their account, else their user name."""
    for key in ("matricule", "preferred_username"):
        value = principal.claims.get(key)
        if isinstance(value, str) and value.strip():
            return value.strip()[:64]
    return None


#: A recommendation neither marked done nor dropped: closing over it takes the room's written reason.
PENDING_RECOMMENDATION = ("open", "in_progress")


async def close(session: AsyncSession, principal: Principal, x: Securing, t: SecuringType, body: s.CloseIn) -> None:
    """Every closure takes a report: the commander's approved one when there is a commander, and the room's summary.
    It is frozen with its digest (the PDF with a QR); the securing leaves the map and the staff app."""
    _require_write(principal, x)
    _require_open(x)
    report = await session.get(SecuringReport, x.id)
    if x.commander_subject and (report is None or report.state != "approved"):
        raise HTTPException(status.HTTP_409_CONFLICT, "report_not_approved")
    pending = (
        await session.scalars(
            select(SecuringLesson)
            .where(
                SecuringLesson.securing_id == x.id,
                SecuringLesson.kind == "recommendation",
                SecuringLesson.status.in_(PENDING_RECOMMENDATION),
            )
            .order_by(SecuringLesson.created_at)
        )
    ).all()
    if pending and len(body.pending_reason) < 10:
        raise HTTPException(status.HTTP_409_CONFLICT, "pending_recommendations")
    current = await detail(session, principal, x, t)
    docs = (await session.scalars(select(SecuringDocument).where(SecuringDocument.securing_id == x.id))).all()
    now = _now()
    snapshot: dict[str, Any] = {
        "securing": current.model_dump(
            mode="json", exclude={"can", "status", "closure_digest", "closed_at", "activity"}
        ),
        "summary": body.summary,
        "documents": [{"name": d.name, "digest": d.digest, "size": d.size} for d in docs],
        "report_digest": report.digest if report else None,
        "pending_recommendations": [lesson_out(r).model_dump(mode="json") for r in pending],
        "pending_reason": body.pending_reason if pending else None,
        "closed_at": now.isoformat(),
        "closed_by_name": audit.name_of(principal),
        "closed_by_number": number_of(principal),
    }
    x.status, x.closed_at, x.closed_by, x.closed_by_name = (
        "closed",
        now,
        audit.actor_of(principal),
        audit.name_of(principal),
    )
    x.closure, x.closure_digest = snapshot, digest_of(snapshot)
    await session.flush()
    await securing_activity.follow(session, x, t, by=audit.name_of(principal))
    await _audit(
        session,
        principal,
        "securing.close",
        x,
        digest=x.closure_digest,
        closed_by_number=number_of(principal),
        pending_recommendations=len(pending),
        pending_reason=body.pending_reason if pending else None,
    )


# ---------------------------------------------------------------- lessons and recommendations


async def add_lesson(session: AsyncSession, principal: Principal, x: Securing, body: s.LessonIn) -> SecuringLesson:
    _require_write(principal, x)
    if body.kind != "recommendation" and (body.due_on is not None):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "due_on_for_recommendations")
    row = SecuringLesson(
        securing_id=x.id,
        kind=body.kind,
        text=body.text,
        owner=body.owner,
        due_on=body.due_on,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(row)
    await session.flush()
    await _audit(session, principal, "securing.lesson", x, kind=body.kind)
    return row


async def patch_lesson(
    session: AsyncSession, principal: Principal, x: Securing, lesson_id: uuid.UUID, body: s.LessonPatch
) -> SecuringLesson:
    _require_write(principal, x)
    row = await session.get(SecuringLesson, lesson_id, with_for_update=True)
    if row is None or row.securing_id != x.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lesson_not_found")
    changes = body.model_dump(exclude_unset=True)
    if row.kind != "recommendation" and ({"status", "due_on"} & set(changes)):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "follow_up_for_recommendations")
    if changes.get("status") == "done" and not (changes.get("proof") or row.proof):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "proof_required")
    for key, value in changes.items():
        setattr(row, key, value)
    row.updated_at = _now()
    await session.flush()
    await _audit(session, principal, "securing.lesson_update", x, fields=sorted(changes))
    return row


# ---------------------------------------------------------------- the central room


async def national(session: AsyncSession, principal: Principal) -> s.NationalOut:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    scope = await scope_of(session, principal)
    running = await summaries(session, principal, ("running",))
    planned = await summaries(session, principal, ("planned",))
    now = _now()
    by_code: dict[int, list[s.SecuringSummary]] = defaultdict(list)
    for x in running:
        by_code[x.gouvernorat_code].append(x)
    ids = [x.id for x in running]
    links = (
        (await session.scalars(select(SecuringResource).where(SecuringResource.securing_id.in_(ids)))).all()
        if ids
        else []
    )
    pars = (
        dict(
            (
                await session.execute(
                    select(SecuringLog.securing_id, func.count())
                    .where(SecuringLog.securing_id.in_(ids), SecuringLog.kind == "par")
                    .group_by(SecuringLog.securing_id)
                )
            ).all()
        )
        if ids
        else {}
    )
    # Reports on time: the securings of the last 30 days that had a commander, signed within a day of their end.
    month = (
        await session.execute(
            _in_scope(
                select(Securing.gouvernorat_code, Securing.ends_at, SecuringReport.signed_at)
                .outerjoin(SecuringReport, SecuringReport.securing_id == Securing.id)
                .where(
                    Securing.commander_subject.is_not(None),
                    Securing.ends_at > now - timedelta(days=30),
                    Securing.ends_at < now - REPORT_WITHIN,
                ),
                scope,
            )
        )
    ).all()
    reports: dict[int, list[bool]] = defaultdict(list)
    for code, ends, signed in month:
        reports[code].append(signed is not None and signed <= ends + REPORT_WITHIN)
    out = []
    of_securing = {x.id: x for x in running}
    per: dict[int, list[SecuringResource]] = defaultdict(list)
    for r in links:
        per[of_securing[r.securing_id].gouvernorat_code].append(r)
    for code in sorted(set(by_code) | set(reports)):
        rs = per.get(code, [])
        due = [r for r in rs if r.starts_at + GRACE <= now]
        on_time = [r for r in due if r.arrived_at is not None and r.arrived_at <= r.starts_at + GRACE]
        arrived = [r for r in rs if r.arrived_at is not None]
        stayed = [r for r in arrived if r.away_count == 0]
        rep = reports.get(code, [])
        out.append(
            s.Compliance(
                gouvernorat_code=code,
                securings=len(by_code.get(code, [])),
                major=sum(1 for x in by_code.get(code, []) if x.level == "major"),
                resources=len(rs),
                on_post=sum(1 for r in arrived if not r.away),
                on_time_pct=round(100 * len(on_time) / len(due)) if due else None,
                staying_pct=round(100 * len(stayed) / len(arrived)) if arrived else None,
                reports_on_time_pct=round(100 * sum(rep) / len(rep)) if rep else None,
                par_checks=sum(pars.get(x.id, 0) for x in by_code.get(code, [])),
                late=len(due) - len(on_time),
                away_now=sum(1 for r in arrived if r.away),
            )
        )
    return s.NationalOut(
        scope=scope,
        major_running=[x for x in running if x.level == "major"],
        running=len(running),
        planned=len(planned),
        compliance=out,
    )


# ---------------------------------------------------------------- the suggestion (rules of ratios, [SIM])


async def suggest(session: AsyncSession, principal: Principal, x: Securing, t: SecuringType) -> s.Suggestion:
    """Ratios [SIM] until the office gives its own: they help the room, they never link a resource by themselves."""
    a = x.attendance or 0
    major = x.level == "major"
    if t.base == "seminar":
        agents, amb, fire, posts = 2, 0, 0, 0
        basis = "ندوة: عونان للتنشيط [SIM]"
    elif t.base == "drill":
        agents = max(4, math.ceil(a / 100))
        amb, fire, posts = 1, 1, 1
        basis = "عملية بيضاء: عون لكل 100 مشارك، إسعاف وشاحنة إطفاء [SIM]"
    else:
        agents = max(4, math.ceil(a / 250))
        amb = max(1, math.ceil(a / 5000)) + (1 if major else 0)
        fire = 1 + (1 if a >= 10_000 else 0) + (1 if major else 0)
        posts = max(1, math.ceil(a / 3000))
        basis = "حضور وقائي: عون لكل 250 حاضرا، إسعاف لكل 5000، نقطة إسعاف لكل 3000، وزيادة للتظاهرة الكبرى [SIM]"
    similar = (
        await session.scalars(
            select(SecuringLesson)
            .join(Securing, Securing.id == SecuringLesson.securing_id)
            .where(Securing.type_id == x.type_id, Securing.id != x.id, Securing.status == "closed")
            .order_by(SecuringLesson.created_at.desc())
            .limit(5)
        )
    ).all()
    return s.Suggestion(
        agents=agents,
        ambulances=amb,
        fire_vehicles=fire,
        first_aid_posts=posts,
        basis=basis,
        similar_lessons=[lesson_out(r) for r in similar],
    )


# ---------------------------------------------------------------- the map layer


async def map_layer(session: AsyncSession, principal: Principal) -> dict[str, Any]:
    """The running and planned securings as GeoJSON, with their vehicles' last positions; a closed one is gone."""
    feats: list[dict[str, Any]] = []
    for x in await summaries(session, principal, OPEN):
        if x.lat is None or x.lon is None:
            continue
        feats.append(
            {
                "type": "Feature",
                "geometry": {"type": "Point", "coordinates": [x.lon, x.lat]},
                "properties": {
                    "id": str(x.id),
                    "kind": "securing",
                    "ref": x.ref,
                    "title": x.title,
                    "label": x.label,
                    "family": x.family,
                    "level": x.level,
                    "color": x.color,
                    "status": x.status,
                    "starts_at": x.starts_at.isoformat(),
                    "ends_at": x.ends_at.isoformat(),
                    "resources": x.resources,
                    "cases": x.cases,
                },
            }
        )
        for r in await resource_list(session, x.id):
            if r.lat is not None and r.lon is not None:
                feats.append(
                    {
                        "type": "Feature",
                        "geometry": {"type": "Point", "coordinates": [r.lon, r.lat]},
                        "properties": {
                            "kind": "resource",
                            "securing_id": str(x.id),
                            "label": r.label,
                            "post": r.post,
                            "at": r.position_at.isoformat() if r.position_at else None,
                        },
                    }
                )
    return {"type": "FeatureCollection", "features": feats}


# ---------------------------------------------------------------- the watch loop (``securings-watch``)


async def watch(session: AsyncSession) -> dict[str, int]:
    """Start what is due, and alert the room once per window when the cases pass the threshold or the same kind of
    case comes back thrice in ten minutes (a mass-casualty pattern, plain counts [SIM])."""
    now = _now()
    started = (
        (
            await session.execute(
                update(Securing)
                .where(Securing.status == "planned", Securing.starts_at <= now, Securing.ends_at > now)
                .values(status="running", started_at=now)
                .returning(Securing.id)
            )
        )
        .scalars()
        .all()
    )
    for sid in started:
        session.add(
            SecuringLog(
                securing_id=sid, at=now, kind="status", text="بدأ التأمين في موعده", source="system", author="system"
            )
        )
    alerts = 0
    running = (await session.scalars(select(Securing).where(Securing.status == "running"))).all()
    for x in running:
        cases = (
            await session.scalars(
                select(SecuringCase).where(SecuringCase.securing_id == x.id, SecuringCase.at > now - WINDOW)
            )
        ).all()
        total = sum(c.count for c in cases)
        bucket = int(now.timestamp() // WINDOW.total_seconds())
        if total >= x.case_threshold:
            alerts += await _alert(
                session,
                x,
                f"threshold:{bucket}",
                now,
                f"تجاوز العتبة: {total} حالة في 30 دقيقة (العتبة {x.case_threshold}) [SIM]",
            )
        recent: dict[str, int] = defaultdict(int)
        for c in cases:
            if c.at > now - PATTERN_WINDOW:
                recent[c.kind] += c.count
        small = int(now.timestamp() // PATTERN_WINDOW.total_seconds())
        for kind, n in recent.items():
            if n >= PATTERN_COUNT and kind != "lost_child":
                alerts += await _alert(
                    session,
                    x,
                    f"pattern:{kind}:{small}",
                    now,
                    f"نمط إصابات جماعية محتمل: {n} حالة «{CASE_NAMES[kind]}» في 10 دقائق [SIM]",
                )
    await session.flush()
    return {"started": len(started), "alerts": alerts}


async def _alert(session: AsyncSession, x: Securing, key: str, now: datetime, text: str) -> int:
    if await session.scalar(select(SecuringLog.id).where(SecuringLog.securing_id == x.id, SecuringLog.key == key)):
        return 0
    session.add(
        SecuringLog(securing_id=x.id, key=key, at=now, kind="alert", text=text, source="system", author="system")
    )
    await session.flush()
    return 1
