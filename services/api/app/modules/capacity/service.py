"""Hospital capacity (OS5, docs/phase-os5/design-os5.md): institution kinds, accounts from the nominative list, the
hospital card read from the field survey's layer, the live capacity inside an activated crisis axis, and the crews'
ranking. ``domain`` holds the rules; this module the database."""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Sequence
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.capacity import domain, schemas
from app.modules.capacity.models import (
    AccountRequest,
    Activation,
    BedType,
    Choice,
    Hospital,
    KindMenu,
    KindSetting,
    NominalList,
    Proposal,
    Specialty,
    Status,
    Transport,
)
from app.modules.crisis.models import Axis, AxisIncident, Shelter
from app.modules.geo.models import Gouvernorat, Layer, LayerFeature
from app.modules.layers.service import point as wkt_point
from app.modules.notify import outbox
from app.modules.ops.crew import HOSPITAL_ICONS
from app.modules.ops.models import Assignment, CasualtyTransport
from app.modules.orgs.domain import OrgKind
from app.modules.orgs.models import Member, Organization
from app.modules.orgs.schemas import Point
from app.modules.orgs.service import PortalUser

TUNIS = ZoneInfo("Africa/Tunis")
BASE_LIMIT = 200
HISTORY_LIMIT = 60
# Report 16 (ز2): how far back the hospital sees the casualties brought to it.
INCOMING_HOURS = 12

PUSH_TITLE = outbox.localized(
    "ء-حماية: طاقة المستشفيات", "e-Himaya : capacité hospitalière", "e-Himaya: hospital capacity"
)
PUSH_OPENED = outbox.localized(
    "فُعّلت طاقة المستشفيات في محور أزمة يشمل مؤسستك. أدخل حالة الاستعجالي والأسرّة الشاغرة.",
    "La capacité hospitalière est activée dans un axe de crise. Saisissez l'état des urgences et les lits libres.",
    "Hospital capacity is activated in a crisis axis. Enter the emergency status and the free beds.",
)
PUSH_REMIND = outbox.localized(
    "حان تحيين الطاقة الاستيعابية لمستشفاك.",
    "Il est temps de mettre à jour la capacité de votre hôpital.",
    "Time to update your hospital's capacity.",
)
PUSH_ACTIVATED = outbox.localized(
    "فُعّل حسابك في فضاء المؤسسات الاستشفائية.",
    "Votre compte est activé dans l'espace des établissements de santé.",
    "Your account is activated in the hospitals' space.",
)


def now() -> datetime:
    return datetime.now(UTC)


def _err(code: int, detail: str) -> HTTPException:
    return HTTPException(code, detail)


# ---------------------------------------------------------------- institution kinds


# The kinds and the activations are read across scopes on purpose (the sign-in window is anonymous, a portal user
# never sees the crisis axes): only which kinds are shown and which gouvernorats are activated leave this module.


async def kind_rows(session: AsyncSession) -> list[KindSetting]:
    async with as_system(session):
        return list(await session.scalars(select(KindSetting).order_by(KindSetting.sort, KindSetting.kind)))


async def menu_row(session: AsyncSession) -> KindMenu:
    async with as_system(session):
        row = await session.get(KindMenu, 1)
    if row is None:
        raise _err(status.HTTP_503_SERVICE_UNAVAILABLE, "kind_menu_missing")
    return row


def _kind_item(row: KindSetting, orgs: int = 0) -> schemas.KindItem:
    return schemas.KindItem(
        kind=row.kind,
        shown=row.shown,
        in_menu=row.in_menu,
        sort=row.sort,
        label_ar=row.label_ar,
        label_fr=row.label_fr,
        label_en=row.label_en,
        icon=row.icon,
        orgs=orgs,
    )


async def public_menu(session: AsyncSession) -> schemas.KindMenuOut:
    menu = await menu_row(session)
    return schemas.KindMenuOut(shown=menu.shown, kinds=[_kind_item(r) for r in await kind_rows(session) if r.shown])


async def admin_kinds(session: AsyncSession) -> schemas.KindMenuOut:
    counts = dict((await session.execute(select(Organization.kind, func.count()).group_by(Organization.kind))).all())
    menu = await menu_row(session)
    return schemas.KindMenuOut(
        shown=menu.shown, kinds=[_kind_item(r, int(counts.get(r.kind, 0))) for r in await kind_rows(session)]
    )


async def menu_kinds(session: AsyncSession) -> list[schemas.KindItem]:
    """The kinds the administrator singled out in the dashboard's main menu (the institutions page, filtered)."""
    return [_kind_item(r) for r in await kind_rows(session) if r.in_menu]


async def kind_shown(session: AsyncSession, kind: str) -> bool:
    async with as_system(session):
        row = await session.get(KindSetting, kind)
    return row is None or row.shown


async def require_kind_shown(session: AsyncSession, kind: str) -> None:
    if not await kind_shown(session, kind):
        raise _err(status.HTTP_403_FORBIDDEN, "kind_hidden")


async def account_kinds(session: AsyncSession, user_id: uuid.UUID) -> list[str]:
    """The kinds of the institutions the account belongs to (read whole: a suspended or pending one counts too)."""
    async with as_system(session):
        rows = await session.scalars(
            select(Organization.kind)
            .join(Member, Member.org_id == Organization.id)
            .where(Member.user_id == user_id)
            .distinct()
        )
        return sorted(rows)


async def check_crossing(session: AsyncSession, user_id: uuid.UUID, kind: str) -> None:
    """One kind per account (Yamen 2026-11-17): a factory's manager never enters the hospitals' space."""
    kinds = await account_kinds(session, user_id)
    if kinds and kind not in kinds:
        raise _err(status.HTTP_409_CONFLICT, "kind_crossing")


async def kind_check(session: AsyncSession, user: PortalUser, kind: str) -> schemas.KindCheckOut:
    kinds = await account_kinds(session, user.user_id)
    if not await kind_shown(session, kind):
        reason = "kind_hidden"
    elif not kinds:
        reason = "no_institution"
    elif kind not in kinds:
        reason = "kind_crossing"
    else:
        reason = "ok"
    if reason in ("kind_crossing", "kind_hidden"):
        await audit.record(
            session, actor=user.actor, action="org.kind_refused", details={"chosen": kind, "kinds": kinds}
        )
    return schemas.KindCheckOut(allowed=reason == "ok", kinds=kinds, reason=reason)


# ---------------------------------------------------------------- grants of a health institution's members


async def grant(session: AsyncSession, org_id: uuid.UUID, member: Member) -> domain.Grant:
    row = await session.scalar(
        select(AccountRequest).where(
            AccountRequest.user_id == member.user_id, AccountRequest.org_id == org_id, AccountRequest.status == "active"
        )
    )
    if row is not None:
        return domain.Grant(row.can_card, row.can_capacity, row.can_delete)
    return domain.grant_of_role(member.role)


async def health_member(
    session: AsyncSession, user: PortalUser, org_id: uuid.UUID, need: str | None = None
) -> tuple[Organization, Member, domain.Grant]:
    """The member of a health institution, refused outside the hospitals' space (kind hidden, other kind)."""
    org = await session.get(Organization, org_id)
    member = await session.get(Member, (org_id, user.user_id)) if org is not None else None
    if org is None or member is None:
        raise _err(status.HTTP_404_NOT_FOUND, "org_not_found")
    if org.kind != OrgKind.HEALTH.value:
        await audit.record(
            session, actor=user.actor, action="org.kind_refused", target=f"org:{org.id}", details={"kind": org.kind}
        )
        await session.commit()
        raise _err(status.HTTP_403_FORBIDDEN, "kind_crossing")
    await require_kind_shown(session, OrgKind.HEALTH.value)
    rights = await grant(session, org_id, member)
    if need is not None and not getattr(rights, need):
        raise _err(status.HTTP_403_FORBIDDEN, f"grant_required:{need}")
    return org, member, rights


# ---------------------------------------------------------------- account requests and the nominative list


def request_out(
    row: AccountRequest, org_name: str | None = None, *, full: bool, matched: bool | None = None
) -> schemas.AccountRequestOut:
    return schemas.AccountRequestOut(
        id=row.id,
        full_name=row.full_name,
        phone=row.phone if full else domain.mask_phone(row.phone),
        title=row.title,
        org_id=row.org_id,
        org_name=org_name or row.org_name,
        source=row.source,
        status=row.status,
        role=row.role,
        can_card=row.can_card,
        can_capacity=row.can_capacity,
        can_delete=row.can_delete,
        reason=row.reason,
        decided_by_name=row.decided_by_name,
        decided_at=row.decided_at,
        created_at=row.created_at,
        on_list=matched,
    )


async def create_request(session: AsyncSession, user: PortalUser, body: schemas.AccountRequestIn) -> AccountRequest:
    await require_kind_shown(session, OrgKind.HEALTH.value)
    await check_crossing(session, user.user_id, OrgKind.HEALTH.value)
    if await session.scalar(
        select(AccountRequest.id).where(AccountRequest.user_id == user.user_id, AccountRequest.status == "pending")
    ):
        raise _err(status.HTTP_409_CONFLICT, "request_pending")
    if body.org_id is not None:
        org = await session.get(Organization, body.org_id)
        if org is None or org.kind != OrgKind.HEALTH.value:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "not_a_health_institution")
    elif not body.org_name:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "org_required")
    row = AccountRequest(
        user_id=user.user_id,
        full_name=body.full_name,
        phone=body.phone,
        title=body.title,
        org_id=body.org_id,
        org_name=body.org_name,
        source=body.source,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def latest_list(session: AsyncSession, org_id: uuid.UUID) -> NominalList | None:
    return await session.scalar(
        select(NominalList).where(NominalList.org_id == org_id).order_by(NominalList.created_at.desc()).limit(1)
    )


async def list_requests(session: AsyncSession, state: str) -> list[schemas.AccountRequestOut]:
    rows = list(
        await session.scalars(
            select(AccountRequest).where(AccountRequest.status == state).order_by(AccountRequest.created_at.desc())
        )
    )
    names = await _org_names(session, {r.org_id for r in rows if r.org_id})
    out = []
    for row in rows:
        matched = None
        if row.org_id is not None:
            nominal = await latest_list(session, row.org_id)
            matched = nominal is not None and domain.on_list(nominal.entries, row.full_name, row.phone) is not None
        out.append(request_out(row, names.get(row.org_id) if row.org_id else None, full=True, matched=matched))
    return out


async def _org_names(session: AsyncSession, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, str]:
    wanted = list(ids)
    if not wanted:
        return {}
    return dict(
        (await session.execute(select(Organization.id, Organization.name).where(Organization.id.in_(wanted)))).all()
    )


async def activate(
    session: AsyncSession, principal: Principal, request_id: uuid.UUID, body: schemas.ActivateIn
) -> AccountRequest:
    """Only the people the general manager named are activated (Yamen 2026-11-17)."""
    row = await session.get(AccountRequest, request_id, with_for_update=True)
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "request_not_found")
    if row.status not in ("pending", "suspended"):
        raise _err(status.HTTP_409_CONFLICT, "invalid_transition")
    org = await session.get(Organization, body.org_id)
    if org is None or org.kind != OrgKind.HEALTH.value:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "not_a_health_institution")
    nominal = await latest_list(session, org.id)
    if nominal is None or domain.on_list(nominal.entries, row.full_name, row.phone) is None:
        raise _err(status.HTTP_409_CONFLICT, "not_on_nominal_list")
    await check_crossing(session, row.user_id, OrgKind.HEALTH.value)
    if row.status == "pending" and await session.scalar(
        select(AccountRequest.id).where(
            AccountRequest.user_id == row.user_id,
            AccountRequest.org_id == org.id,
            AccountRequest.status.in_(("active", "suspended")),
        )
    ):
        raise _err(status.HTTP_409_CONFLICT, "already_assigned")
    member = await session.get(Member, (org.id, row.user_id))
    if member is None:
        session.add(Member(org_id=org.id, user_id=row.user_id, role=body.role, display_name=row.full_name))
    else:
        member.role = body.role
    row.org_id, row.role, row.status = org.id, body.role, "active"
    row.can_card, row.can_capacity, row.can_delete = body.can_card, body.can_capacity, body.can_delete
    row.decided_by, row.decided_by_name, row.decided_at = audit.actor_of(principal), audit.name_of(principal), now()
    row.reason = None
    outbox.push(
        session, row.user_id, "hospital_account", {"org_id": str(org.id)}, title=PUSH_TITLE, body=PUSH_ACTIVATED
    )
    await session.flush()
    return row


async def decide(
    session: AsyncSession, principal: Principal, request_id: uuid.UUID, to: str, reason: str
) -> AccountRequest:
    """Refuse a request, or suspend an active account (it leaves the institution; its history stays)."""
    row = await session.get(AccountRequest, request_id, with_for_update=True)
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "request_not_found")
    allowed = {"refused": ("pending",), "suspended": ("active",)}[to]
    if row.status not in allowed:
        raise _err(status.HTTP_409_CONFLICT, "invalid_transition")
    if to == "suspended" and row.org_id is not None:
        member = await session.get(Member, (row.org_id, row.user_id))
        if member is not None:
            await session.delete(member)
    row.status, row.reason = to, reason
    row.decided_by, row.decided_by_name, row.decided_at = audit.actor_of(principal), audit.name_of(principal), now()
    await session.flush()
    return row


async def record_list(
    session: AsyncSession, org: Organization, body: schemas.NominalListIn, *, source: str, actor: str, name: str | None
) -> NominalList:
    if org.kind != OrgKind.HEALTH.value:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "not_a_health_institution")
    row = NominalList(
        org_id=org.id,
        director_name=body.director_name,
        sent_on=body.sent_on,
        entries=[e.model_dump() for e in body.entries],
        source=source,
        recorded_by=actor,
        recorded_by_name=name,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def list_out(session: AsyncSession, row: NominalList, *, full: bool) -> schemas.NominalListOut:
    org = await session.get(Organization, row.org_id)
    requests = list(await session.scalars(select(AccountRequest).where(AccountRequest.org_id == row.org_id)))
    requests += list(
        await session.scalars(
            select(AccountRequest).where(AccountRequest.org_id.is_(None), AccountRequest.status == "pending")
        )
    )
    entries = []
    for e in row.entries:
        state = "none"
        for r in requests:
            if domain.on_list([e], r.full_name, r.phone) is not None and (r.org_id in (None, row.org_id)):
                state = r.status if r.status in ("active", "pending", "suspended") else state
                if state == "active":
                    break
        entries.append(
            schemas.NominalEntryOut(
                name=str(e.get("name")),
                title=str(e.get("title")),
                phone=str(e.get("phone")) if full else domain.mask_phone(str(e.get("phone") or "")),
                account=state,
            )
        )
    return schemas.NominalListOut(
        id=row.id,
        org_id=row.org_id,
        org_name=org.name if org else "",
        director_name=row.director_name,
        sent_on=row.sent_on,
        source=row.source,
        recorded_by_name=row.recorded_by_name,
        created_at=row.created_at,
        entries=entries,
    )


async def health_orgs(session: AsyncSession) -> list[schemas.HealthOrgOut]:
    orgs = list(
        await session.scalars(
            select(Organization).where(Organization.kind == OrgKind.HEALTH.value).order_by(Organization.name)
        )
    )
    ids = [o.id for o in orgs]
    hospitals = dict(
        (
            await session.execute(
                select(Hospital.org_id, func.count()).where(Hospital.org_id.in_(ids)).group_by(Hospital.org_id)
            )
        ).all()
    )
    members = dict(
        (
            await session.execute(
                select(Member.org_id, func.count()).where(Member.org_id.in_(ids)).group_by(Member.org_id)
            )
        ).all()
    )
    lists = set(await session.scalars(select(NominalList.org_id).where(NominalList.org_id.in_(ids))))
    return [
        schemas.HealthOrgOut(
            id=o.id,
            name=o.name,
            status=o.status,
            gouvernorat_code=o.gouvernorat_code,
            hospitals=int(hospitals.get(o.id, 0)),
            members=int(members.get(o.id, 0)),
            has_list=o.id in lists,
        )
        for o in orgs
    ]


# ---------------------------------------------------------------- shared lists


async def bed_types(session: AsyncSession) -> list[schemas.BedTypeOut]:
    rows = await session.scalars(select(BedType).order_by(BedType.sort, BedType.key))
    return [
        schemas.BedTypeOut(
            key=r.key, name_ar=r.name_ar, name_fr=r.name_fr, name_en=r.name_en, family=r.family, sort=r.sort
        )
        for r in rows
    ]


async def add_bed_type(session: AsyncSession, body: schemas.BedTypeIn, actor: str) -> BedType:
    if await session.get(BedType, body.key) is not None:
        raise _err(status.HTTP_409_CONFLICT, "bed_type_exists")
    row = BedType(
        key=body.key,
        name_ar=body.name_ar,
        name_fr=body.name_fr,
        name_en=body.name_en,
        family="added",
        sort=200,
        created_by=actor,
    )
    session.add(row)
    await session.flush()
    return row


async def specialties(session: AsyncSession) -> list[schemas.SpecialtyOut]:
    rows = list(
        await session.scalars(select(Specialty).where(Specialty.merged_into.is_(None)).order_by(Specialty.name))
    )
    used: dict[uuid.UUID, int] = defaultdict(int)
    for ids in await session.scalars(select(Hospital.specialties).where(Hospital.archived_at.is_(None))):
        for i in ids:
            used[i] += 1
    return [schemas.SpecialtyOut(id=r.id, name=r.name, hospitals=used.get(r.id, 0)) for r in rows]


async def add_specialty(session: AsyncSession, name: str, actor: str) -> Specialty:
    existing = await session.scalar(
        select(Specialty).where(func.lower(Specialty.name) == name.lower(), Specialty.merged_into.is_(None))
    )
    if existing is not None:
        return existing
    row = Specialty(name=name, created_by=actor)
    session.add(row)
    await session.flush()
    return row


async def merge_specialty(session: AsyncSession, source_id: uuid.UUID, into: uuid.UUID) -> None:
    source, target = await session.get(Specialty, source_id), await session.get(Specialty, into)
    if source is None or target is None or source.id == target.id or target.merged_into is not None:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_merge")
    source.merged_into = target.id
    for hospital in await session.scalars(select(Hospital).where(Hospital.specialties.contains([source.id]))):
        hospital.specialties = list(dict.fromkeys(target.id if s == source.id else s for s in hospital.specialties))
    await session.flush()


# ---------------------------------------------------------------- activations


async def active_activations(session: AsyncSession) -> list[Activation]:
    async with as_system(session):
        return list(
            await session.scalars(
                select(Activation)
                .join(Axis, Axis.id == Activation.axis_id)
                .where(Activation.stopped_at.is_(None), Axis.status == "open")
                .order_by(Activation.activated_at.desc())
            )
        )


def covering(activations: Sequence[Activation], gouvernorat: int | None) -> Activation | None:
    if gouvernorat is None:
        return None
    return next((a for a in activations if gouvernorat in a.gouvernorats), None)


async def latest_status(
    session: AsyncSession, hospital_ids: Sequence[uuid.UUID], activation_ids: Sequence[uuid.UUID]
) -> dict[uuid.UUID, Status]:
    if not hospital_ids or not activation_ids:
        return {}
    rows = await session.scalars(
        select(Status)
        .where(Status.hospital_id.in_(hospital_ids), Status.activation_id.in_(activation_ids))
        .order_by(Status.hospital_id, Status.at.desc())
        .ext(distinct_on(Status.hospital_id))
    )
    return {r.hospital_id: r for r in rows}


def live_out(row: Status, total: dict[str, int], health: bool, at_now: datetime | None = None) -> schemas.LiveOut:
    return schemas.LiveOut(
        er_status=row.er_status,
        beds_free=row.beds_free,
        note=row.note,
        at=row.at,
        by_name=row.by_name,
        stale=domain.is_stale(row.at, at_now or now(), health),
        oxygen_stock_l=row.oxygen_stock_l,
        oxygen_daily_l=row.oxygen_daily_l,
        oxygen_days=domain.oxygen_days(row.oxygen_stock_l, row.oxygen_daily_l),
        admissions=row.admissions,
        discharges=row.discharges,
        transfers=row.transfers,
        staff_absent=row.staff_absent,
        occupancy=domain.occupancy(total, row.beds_free),
    )


# ---------------------------------------------------------------- hospitals


def complete(h: Hospital) -> int:
    parts = (
        bool(h.category),
        bool(h.reception_phone),
        bool(h.er_phone),
        bool(h.beds_total),
        bool(h.specialties),
        h.er_entrance is not None,
    )
    return round(100 * sum(parts) / len(parts))


async def _places(
    session: AsyncSession, feature_ids: Iterable[uuid.UUID]
) -> dict[uuid.UUID, tuple[LayerFeature, Layer, float, float]]:
    wanted = list(feature_ids)
    if not wanted:
        return {}
    geometry = cast(LayerFeature.location, Geometry)
    async with as_system(session):
        rows = (
            await session.execute(
                select(LayerFeature, Layer, func.ST_Y(geometry), func.ST_X(geometry))
                .join(Layer, Layer.id == LayerFeature.layer_id)
                .where(LayerFeature.id.in_(wanted))
            )
        ).all()
    return {f.id: (f, layer, float(y), float(x)) for f, layer, y, x in rows}


async def _entrances(session: AsyncSession, ids: Sequence[uuid.UUID]) -> dict[uuid.UUID, Point]:
    if not ids:
        return {}
    geometry = cast(Hospital.er_entrance, Geometry)
    rows = await session.execute(
        select(Hospital.id, func.ST_Y(geometry), func.ST_X(geometry)).where(
            Hospital.id.in_(ids), Hospital.er_entrance.is_not(None)
        )
    )
    return {i: Point(lat=float(y), lon=float(x)) for i, y, x in rows.all()}


async def hospitals_out(
    session: AsyncSession, rows: Sequence[Hospital], *, with_live: bool = True
) -> list[schemas.HospitalOut]:
    places = await _places(session, [h.feature_id for h in rows])
    names = {
        s.id: s.name
        for s in await session.scalars(
            select(Specialty).where(Specialty.id.in_({i for h in rows for i in h.specialties}))
        )
    }
    entrances = await _entrances(session, [h.id for h in rows])
    activations = await active_activations(session) if with_live else []
    by_hospital = {h.id: covering(activations, h.gouvernorat_code) for h in rows}
    latest = await latest_status(session, [h.id for h in rows], [a.id for a in activations])
    proposals = dict(
        (
            await session.execute(
                select(Proposal.hospital_id, func.count())
                .where(Proposal.hospital_id.in_([h.id for h in rows]), Proposal.status == "open")
                .group_by(Proposal.hospital_id)
            )
        ).all()
    )
    out = []
    at_now = now()
    for h in rows:
        feature, layer, lat, lon = places[h.feature_id]
        activation = by_hospital[h.id]
        last = latest.get(h.id)
        live = (
            live_out(last, h.beds_total, activation.health, at_now)
            if activation is not None and last is not None and last.activation_id == activation.id
            else None
        )
        out.append(
            schemas.HospitalOut(
                id=h.id,
                feature_id=h.feature_id,
                org_id=h.org_id,
                name=feature.name,
                category=h.category,
                gouvernorat_code=h.gouvernorat_code,
                lat=lat,
                lon=lon,
                reception_phone=h.reception_phone,
                er_phone=h.er_phone,
                beds_total=h.beds_total,
                specialties=[schemas.SpecialtyOut(id=i, name=names[i]) for i in h.specialties if i in names],
                er_entrance=entrances.get(h.id),
                version=h.version,
                archived=h.archived_at is not None,
                archive_reason=h.archive_reason,
                updated_by_name=h.updated_by_name,
                updated_at=h.updated_at,
                complete=complete(h),
                simulated=layer.simulated,
                activation_id=activation.id if activation else None,
                health=bool(activation and activation.health),
                live=live,
                open_proposals=int(proposals.get(h.id, 0)),
            )
        )
    return out


async def base(session: AsyncSession, q: str | None, gouvernorat: int | None) -> list[schemas.BasePlace]:
    """The hospitals of the field survey's layer (published), to pick from; a picked one says so."""
    geometry = cast(LayerFeature.location, Geometry)
    query = (
        select(LayerFeature, Layer, func.ST_Y(geometry), func.ST_X(geometry))
        .join(Layer, Layer.id == LayerFeature.layer_id)
        .where(
            Layer.icon.in_(HOSPITAL_ICONS),
            Layer.deleted_at.is_(None),
            LayerFeature.deleted_at.is_(None),
            LayerFeature.hidden.is_(False),
        )
        .order_by(LayerFeature.name)
        .limit(BASE_LIMIT)
    )
    if q:
        query = query.where(LayerFeature.name.ilike(f"%{q.replace('%', '').replace('_', '')}%"))
    if gouvernorat is not None:
        query = query.where(LayerFeature.gouvernorat_code == gouvernorat)
    async with as_system(session):
        rows = (await session.execute(query)).all()
    claimed = set(
        await session.scalars(select(Hospital.feature_id).where(Hospital.feature_id.in_([f.id for f, *_ in rows])))
    )
    return [
        schemas.BasePlace(
            feature_id=f.id,
            name=f.name,
            layer=layer.key,
            lat=float(y),
            lon=float(x),
            gouvernorat_code=f.gouvernorat_code,
            phone=f.phone,
            claimed=f.id in claimed,
            simulated=layer.simulated,
        )
        for f, layer, y, x in rows
    ]


async def claim(session: AsyncSession, org: Organization, feature_id: uuid.UUID, user: PortalUser) -> Hospital:
    async with as_system(session):
        row = (
            await session.execute(
                select(LayerFeature, Layer)
                .join(Layer, Layer.id == LayerFeature.layer_id)
                .where(LayerFeature.id == feature_id, LayerFeature.deleted_at.is_(None), Layer.icon.in_(HOSPITAL_ICONS))
            )
        ).first()
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "hospital_not_in_base")
    if await session.scalar(select(Hospital.id).where(Hospital.feature_id == feature_id)):
        raise _err(status.HTTP_409_CONFLICT, "hospital_already_claimed")
    feature, _ = row
    hospital = Hospital(
        feature_id=feature.id,
        org_id=org.id,
        gouvernorat_code=feature.gouvernorat_code,
        reception_phone=feature.phone,
        beds_total={},
        updated_by=user.actor,
        updated_by_name=user.display_name,
    )
    session.add(hospital)
    await session.flush()
    await session.refresh(hospital)
    return hospital


async def org_hospital(
    session: AsyncSession, org_id: uuid.UUID, hospital_id: uuid.UUID, *, lock: bool = False
) -> Hospital:
    query = select(Hospital).where(Hospital.id == hospital_id, Hospital.org_id == org_id)
    row = await session.scalar(query.with_for_update() if lock else query)
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "hospital_not_found")
    return row


async def _check_beds(session: AsyncSession, beds: dict[str, int]) -> None:
    known = set(await session.scalars(select(BedType.key)))
    unknown = set(beds) - known
    if unknown:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_bed_type")


async def update_card(session: AsyncSession, hospital: Hospital, body: schemas.CardIn, user: PortalUser) -> list[str]:
    if hospital.archived_at is not None:
        raise _err(status.HTTP_409_CONFLICT, "hospital_archived")
    if body.version != hospital.version:
        raise _err(status.HTTP_409_CONFLICT, "version_conflict")
    await _check_beds(session, body.beds_total)
    known = set(
        await session.scalars(
            select(Specialty.id).where(Specialty.id.in_(body.specialties), Specialty.merged_into.is_(None))
        )
    )
    if set(body.specialties) - known:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_specialty")
    changed = [
        k
        for k, v in (
            ("category", body.category),
            ("reception_phone", body.reception_phone),
            ("er_phone", body.er_phone),
            ("beds_total", body.beds_total),
            ("specialties", list(body.specialties)),
        )
        if getattr(hospital, k) != v
    ]
    hospital.category, hospital.reception_phone, hospital.er_phone = body.category, body.reception_phone, body.er_phone
    hospital.beds_total, hospital.specialties = dict(body.beds_total), list(dict.fromkeys(body.specialties))
    hospital.er_entrance = wkt_point(body.er_entrance.lat, body.er_entrance.lon) if body.er_entrance else None
    hospital.version += 1
    hospital.updated_by, hospital.updated_by_name, hospital.updated_at = user.actor, user.display_name, now()
    # The card's figures go to the field survey as an update, accepted by the administrator into the layer.
    if {"reception_phone", "beds_total"} & set(changed):
        session.add(
            Proposal(
                kind="card",
                org_id=hospital.org_id,
                hospital_id=hospital.id,
                payload={"phone": body.reception_phone, "beds": sum(body.beds_total.values())},
                created_by=user.user_id,
            )
        )
    await session.flush()
    return changed


async def archive(session: AsyncSession, hospital: Hospital, reason: str, user: PortalUser) -> None:
    """Deleting in the portal archives the card with its reason; the map's point is a request the administrator
    decides (the survey keeps it until then)."""
    if hospital.archived_at is not None:
        raise _err(status.HTTP_409_CONFLICT, "hospital_archived")
    hospital.archived_at, hospital.archive_reason = now(), reason
    hospital.updated_by, hospital.updated_by_name, hospital.updated_at = user.actor, user.display_name, now()
    session.add(
        Proposal(kind="delete", org_id=hospital.org_id, hospital_id=hospital.id, note=reason, created_by=user.user_id)
    )
    await session.flush()


async def propose(
    session: AsyncSession,
    org: Organization,
    user: PortalUser,
    *,
    kind: str,
    hospital: Hospital | None = None,
    name: str | None = None,
    location: Point | None = None,
    note: str | None = None,
) -> Proposal:
    row = Proposal(
        kind=kind,
        org_id=org.id,
        hospital_id=hospital.id if hospital else None,
        name=name,
        location=wkt_point(location.lat, location.lon) if location else None,
        note=note,
        created_by=user.user_id,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def proposals(
    session: AsyncSession, state: str = "open", org_id: uuid.UUID | None = None
) -> list[schemas.ProposalOut]:
    geometry = cast(Proposal.location, Geometry)
    query = (
        select(Proposal, func.ST_Y(geometry), func.ST_X(geometry))
        .where(Proposal.status == state)
        .order_by(Proposal.created_at.desc())
        .limit(200)
    )
    if org_id is not None:
        query = query.where(Proposal.org_id == org_id)
    rows = (await session.execute(query)).all()
    orgs = await _org_names(session, {p.org_id for p, *_ in rows})
    hospitals = {
        h.id: h
        for h in await session.scalars(
            select(Hospital).where(Hospital.id.in_([p.hospital_id for p, *_ in rows if p.hospital_id]))
        )
    }
    places = await _places(session, [h.feature_id for h in hospitals.values()])
    return [
        schemas.ProposalOut(
            id=p.id,
            kind=p.kind,
            org_id=p.org_id,
            org_name=orgs.get(p.org_id, ""),
            hospital_id=p.hospital_id,
            hospital_name=places[hospitals[p.hospital_id].feature_id][0].name if p.hospital_id in hospitals else None,
            name=p.name,
            lat=float(y) if y is not None else None,
            lon=float(x) if x is not None else None,
            note=p.note,
            status=p.status,
            decided_by_name=p.decided_by_name,
            decided_at=p.decided_at,
            created_at=p.created_at,
        )
        for p, y, x in rows
    ]


async def decide_proposal(
    session: AsyncSession, principal: Principal, proposal_id: uuid.UUID, accept: bool
) -> Proposal:
    """The administrator decides what the portal sent to the survey; an accepted change reaches the layer (its next
    version): a card's phone, a moved point, a deleted point. A new hospital is captured by the survey teams."""
    row = await session.get(Proposal, proposal_id, with_for_update=True)
    if row is None:
        raise _err(status.HTTP_404_NOT_FOUND, "proposal_not_found")
    if row.status != "open":
        raise _err(status.HTTP_409_CONFLICT, "invalid_transition")
    row.status = "accepted" if accept else "refused"
    row.decided_by_name, row.decided_at = audit.name_of(principal), now()
    hospital = await session.get(Hospital, row.hospital_id) if row.hospital_id else None
    if accept and hospital is not None:
        feature = await session.get(LayerFeature, hospital.feature_id, with_for_update=True)
        if feature is not None:
            actor = audit.actor_of(principal)
            if row.kind == "card" and row.payload.get("phone"):
                feature.phone = str(row.payload["phone"])
            elif row.kind == "location" and row.location is not None:
                feature.location = row.location
            elif row.kind == "delete":
                feature.deleted_at = now()
            if row.kind == "card" and row.payload.get("beds") is not None:
                feature.props = {**(feature.props or {}), "beds": int(row.payload["beds"])}
            feature.version += 1
            feature.updated_by, feature.updated_at = actor, now()
    if not accept and row.kind == "delete" and hospital is not None:
        hospital.archived_at, hospital.archive_reason = None, None
    await session.flush()
    return row


# ---------------------------------------------------------------- the live capacity


def last_slot(at_now: datetime) -> datetime:
    """The last entry hour of a health crisis (08:00 or 20:00, Tunis) at or before ``at_now``."""
    local = at_now.astimezone(TUNIS)
    slots = [
        (local - timedelta(days=d)).replace(hour=h, minute=0, second=0, microsecond=0)
        for d in (0, 1)
        for h in domain.HEALTH_ENTRY_HOURS
    ]
    return max(s for s in slots if s <= local).astimezone(UTC)


def next_entry(activation: Activation | None, last: datetime | None, at_now: datetime) -> datetime | None:
    if activation is None:
        return None
    if activation.health:
        local = at_now.astimezone(TUNIS)
        for hour in domain.HEALTH_ENTRY_HOURS:
            slot = local.replace(hour=hour, minute=0, second=0, microsecond=0)
            if slot > local:
                return slot.astimezone(UTC)
        return (
            (local + timedelta(days=1))
            .replace(hour=domain.HEALTH_ENTRY_HOURS[0], minute=0, second=0, microsecond=0)
            .astimezone(UTC)
        )
    return (last or at_now) + domain.REMIND_AFTER


async def capacity(session: AsyncSession, hospital: Hospital) -> schemas.CapacityOut:
    [out] = await hospitals_out(session, [hospital])
    activation = await session.get(Activation, out.activation_id) if out.activation_id else None
    axis = None
    if activation is not None:
        async with as_system(session):
            axis = await session.get(Axis, activation.axis_id)
    history: list[schemas.LiveOut] = []
    if activation is not None:
        rows = await session.scalars(
            select(Status)
            .where(Status.hospital_id == hospital.id, Status.activation_id == activation.id)
            .order_by(Status.at.desc())
            .limit(HISTORY_LIMIT)
        )
        history = [live_out(r, hospital.beds_total, activation.health) for r in rows]
    return schemas.CapacityOut(
        hospital=out,
        open=activation is not None,
        health=bool(activation and activation.health),
        axis_id=axis.id if axis else None,
        axis_number=axis.number if axis else None,
        axis_name=axis.name if axis else None,
        history=history,
        next_entry_at=next_entry(activation, history[0].at if history else None, now()),
        incoming=await incoming(session, hospital),
    )


async def enter_status(session: AsyncSession, hospital: Hospital, body: schemas.StatusIn, user: PortalUser) -> Status:
    """Only inside an activated crisis axis covering the hospital (Yamen 2026-11-17)."""
    if hospital.archived_at is not None:
        raise _err(status.HTTP_409_CONFLICT, "hospital_archived")
    activation = covering(await active_activations(session), hospital.gouvernorat_code)
    if activation is None:
        raise _err(status.HTTP_409_CONFLICT, "capacity_closed")
    await _check_beds(session, body.beds_free)
    for key, free in body.beds_free.items():
        total = hospital.beds_total.get(key)
        if total is not None and free > total:
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "free_over_total")
    health_fields = (
        body.oxygen_stock_l,
        body.oxygen_daily_l,
        body.admissions,
        body.discharges,
        body.transfers,
        body.staff_absent,
    )
    row = Status(
        hospital_id=hospital.id,
        activation_id=activation.id,
        er_status=body.er_status,
        beds_free=dict(body.beds_free),
        note=body.note or None,
        by_user=user.user_id,
        by_name=user.display_name,
        at=now(),
    )
    if activation.health:
        (row.oxygen_stock_l, row.oxygen_daily_l, row.admissions, row.discharges, row.transfers, row.staff_absent) = (
            health_fields
        )
    session.add(row)
    await session.flush()
    return row


async def request_transport(
    session: AsyncSession, hospital: Hospital, body: schemas.TransportIn, user: PortalUser
) -> Transport:
    activation = covering(await active_activations(session), hospital.gouvernorat_code)
    if activation is None or not activation.health:
        raise _err(status.HTTP_409_CONFLICT, "health_crisis_only")
    if body.to_hospital_id is not None and await session.get(Hospital, body.to_hospital_id) is None:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "hospital_not_found")
    row = Transport(
        activation_id=activation.id,
        hospital_id=hospital.id,
        kind=body.kind,
        to_hospital_id=body.to_hospital_id,
        patients=body.patients,
        detail=body.detail,
        created_by=user.user_id,
        created_by_name=user.display_name,
    )
    session.add(row)
    await session.flush()
    await session.refresh(row)
    return row


async def transports_out(session: AsyncSession, rows: Sequence[Transport]) -> list[schemas.TransportOut]:
    hospitals = {
        h.id: h
        for h in await session.scalars(
            select(Hospital).where(Hospital.id.in_({i for t in rows for i in (t.hospital_id, t.to_hospital_id) if i}))
        )
    }
    places = await _places(session, [h.feature_id for h in hospitals.values()])

    def name(i: uuid.UUID | None) -> str | None:
        return places[hospitals[i].feature_id][0].name if i in hospitals else None

    return [
        schemas.TransportOut(
            id=t.id,
            kind=t.kind,
            hospital_id=t.hospital_id,
            hospital_name=name(t.hospital_id) or "",
            to_hospital_name=name(t.to_hospital_id),
            patients=t.patients,
            detail=t.detail,
            status=t.status,
            created_by_name=t.created_by_name,
            created_at=t.created_at,
            decided_by_name=t.decided_by_name,
        )
        for t in rows
    ]


# ---------------------------------------------------------------- the crisis axis


async def activation_of(session: AsyncSession, axis: Axis) -> Activation | None:
    """The activation of the axis, or of its national root for a sub-axis."""
    found = await session.scalar(select(Activation).where(Activation.axis_id == axis.id))
    if found is None and axis.parent_id is not None:
        found = await session.scalar(select(Activation).where(Activation.axis_id == axis.parent_id))
    return found


def activation_out(row: Activation) -> schemas.ActivationOut:
    return schemas.ActivationOut(
        id=row.id,
        axis_id=row.axis_id,
        gouvernorats=list(row.gouvernorats),
        health=row.health,
        activated_by_name=row.activated_by_name,
        activated_at=row.activated_at,
        stopped_at=row.stopped_at,
        stopped_by_name=row.stopped_by_name,
    )


async def activate_axis(
    session: AsyncSession, principal: Principal, axis: Axis, codes: list[int], wanted: list[int]
) -> Activation:
    health = axis.kind == domain.HEALTH_AXIS
    if health and axis.scope == "national" and axis.parent_id is None:
        known = list(await session.scalars(select(Gouvernorat.code).order_by(Gouvernorat.code)))
        chosen = wanted or known
    else:
        chosen = wanted or codes
        if set(chosen) - set(codes):
            raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "gouvernorat_outside_axis")
    if not chosen:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "no_gouvernorat")
    row = await session.scalar(select(Activation).where(Activation.axis_id == axis.id).with_for_update())
    if row is not None and row.stopped_at is None:
        raise _err(status.HTTP_409_CONFLICT, "already_active")
    if row is None:
        row = Activation(
            axis_id=axis.id, gouvernorats=sorted(set(chosen)), health=health, activated_by=audit.actor_of(principal)
        )
        session.add(row)
    row.gouvernorats, row.health = sorted(set(chosen)), health
    row.activated_by, row.activated_by_name, row.activated_at = (
        audit.actor_of(principal),
        audit.name_of(principal),
        now(),
    )
    row.stopped_at = row.stopped_by_name = None
    await session.flush()
    # Every member who may enter the capacity of a hospital of these gouvernorats is told.
    for user_id in await _capacity_users(session, row.gouvernorats):
        outbox.push(
            session, user_id, "hospital_capacity", {"axis_id": str(axis.id)}, title=PUSH_TITLE, body=PUSH_OPENED
        )
    return row


async def stop_axis(session: AsyncSession, principal: Principal, axis: Axis) -> Activation:
    row = await session.scalar(select(Activation).where(Activation.axis_id == axis.id).with_for_update())
    if row is None or row.stopped_at is not None:
        raise _err(status.HTTP_409_CONFLICT, "not_active")
    row.stopped_at, row.stopped_by_name = now(), audit.name_of(principal)
    await session.flush()
    return row


async def _capacity_users(session: AsyncSession, gouvernorats: Sequence[int]) -> list[uuid.UUID]:
    rows = (
        await session.execute(
            select(Member, Hospital.org_id)
            .join(Hospital, Hospital.org_id == Member.org_id)
            .where(Hospital.gouvernorat_code.in_(gouvernorats), Hospital.archived_at.is_(None))
        )
    ).all()
    users: list[uuid.UUID] = []
    for member, org_id in rows:
        if member.user_id not in users and (await grant(session, org_id, member)).capacity:
            users.append(member.user_id)
    return users


async def axis_capacity(
    session: AsyncSession, axis: Axis, codes: list[int], can_manage: bool
) -> schemas.AxisCapacityOut:
    activation = await activation_of(session, axis)
    gouvernorats = list(activation.gouvernorats) if activation else codes
    if axis.parent_id is not None and axis.gouvernorat_code is not None:
        gouvernorats = [axis.gouvernorat_code]
    names = dict((await session.execute(select(Gouvernorat.code, Gouvernorat.name_ar))).all())
    rows = list(
        await session.scalars(
            select(Hospital).where(Hospital.gouvernorat_code.in_(gouvernorats), Hospital.archived_at.is_(None))
        )
    )
    hospitals = await hospitals_out(session, rows)
    live_open = activation is not None and activation.stopped_at is None and axis.status == "open"
    if activation is not None and not live_open:
        # Stopped or archived with the axis: its last entries stay readable.
        latest = await latest_status(session, [h.id for h in rows], [activation.id])
        for h, row in zip(hospitals, rows, strict=True):
            last = latest.get(h.id)
            h.live = live_out(last, row.beds_total, activation.health) if last else None
    health = activation.health if activation else axis.kind == domain.HEALTH_AXIS
    lines: list[schemas.GouvernoratLine] = []
    alerts: list[schemas.AlertLine] = []
    oxygen: list[schemas.HospitalOut] = []
    by_code: dict[int, list[schemas.HospitalOut]] = defaultdict(list)
    for h in hospitals:
        if h.gouvernorat_code is not None:
            by_code[h.gouvernorat_code].append(h)
        live = h.live
        if live is None:
            if live_open:
                alerts.append(
                    schemas.AlertLine(
                        hospital_id=h.id, hospital=h.name, gouvernorat_code=h.gouvernorat_code, kind="stale", at=None
                    )
                )
            continue
        kind = "closed" if live.er_status == "closed" else "saturated" if live.er_status == "saturated" else None
        if kind:
            alerts.append(
                schemas.AlertLine(
                    hospital_id=h.id, hospital=h.name, gouvernorat_code=h.gouvernorat_code, kind=kind, at=live.at
                )
            )
        if live.stale and live_open:
            alerts.append(
                schemas.AlertLine(
                    hospital_id=h.id, hospital=h.name, gouvernorat_code=h.gouvernorat_code, kind="stale", at=live.at
                )
            )
        if health and live.oxygen_days is not None and live.oxygen_days < domain.OXYGEN_WARNING_DAYS:
            oxygen.append(h)
            alerts.append(
                schemas.AlertLine(
                    hospital_id=h.id, hospital=h.name, gouvernorat_code=h.gouvernorat_code, kind="oxygen", at=live.at
                )
            )
    occupancy_by: dict[int, float | None] = {}
    for code in gouvernorats:
        items = by_code.get(code, [])
        total: dict[str, int] = defaultdict(int)
        free: dict[str, int] = defaultdict(int)
        for h in items:
            for k, v in h.beds_total.items():
                total[k] += v
            if h.live:
                for k, v in h.live.beds_free.items():
                    free[k] += v
        reported = [h for h in items if h.live]
        occ = domain.occupancy(total, free) if reported else None
        occupancy_by[code] = occ
        level = domain.occupancy_level(occ)
        if health and level in ("warning", "saturated"):
            alerts.append(
                schemas.AlertLine(
                    hospital_id=items[0].id,
                    hospital=names.get(code, str(code)),
                    gouvernorat_code=code,
                    kind="occupancy",
                    at=None,
                )
            )
        lines.append(
            schemas.GouvernoratLine(
                code=code,
                name=names.get(code, str(code)),
                hospitals=len(items),
                reported=len(reported),
                stale=sum(1 for h in items if h.live is None or h.live.stale),
                saturated=sum(1 for h in reported if h.live and h.live.er_status == "saturated"),
                closed=sum(1 for h in reported if h.live and h.live.er_status == "closed"),
                beds_free=dict(free),
                beds_total=dict(total),
                occupancy=occ,
                level=level,
                oxygen_low=sum(1 for h in oxygen if h.gouvernorat_code == code),
            )
        )
    suggestions = [
        schemas.TransferSuggestion(
            source=t.source,
            source_name=names.get(t.source, str(t.source)),
            target=t.target,
            target_name=names.get(t.target, str(t.target)),
            source_occupancy=t.source_occupancy,
            target_occupancy=t.target_occupancy,
        )
        for t in (domain.transfer_suggestions(occupancy_by) if health else [])
    ]
    days = await _days(session, activation, rows) if activation is not None and health else []
    transports = (
        await transports_out(
            session,
            list(
                await session.scalars(
                    select(Transport)
                    .where(Transport.activation_id == activation.id)
                    .order_by(Transport.created_at.desc())
                    .limit(100)
                )
            ),
        )
        if activation is not None
        else []
    )
    return schemas.AxisCapacityOut(
        axis_id=axis.id,
        axis_kind=axis.kind,
        health=health,
        can_manage=can_manage,
        activation=activation_out(activation) if activation else None,
        gouvernorats=lines,
        hospitals=hospitals,
        alerts=alerts,
        suggestions=suggestions,
        oxygen_priority=sorted(
            oxygen, key=lambda h: h.live.oxygen_days if h.live and h.live.oxygen_days is not None else 0
        ),
        days=days,
        casualties=await _casualties(session, axis),
        shelters=await shelters(session, axis),
        transports=transports,
    )


async def _days(session: AsyncSession, activation: Activation, rows: Sequence[Hospital]) -> list[schemas.DayPoint]:
    """Fourteen days of the health crisis: the occupancy of the day's last entries, admissions and discharges."""
    since = now() - timedelta(days=domain.HISTORY_DAYS)
    entries = list(
        await session.scalars(
            select(Status).where(Status.activation_id == activation.id, Status.at >= since).order_by(Status.at)
        )
    )
    totals = {h.id: h.beds_total for h in rows}
    by_day: dict[Any, dict[uuid.UUID, Status]] = defaultdict(dict)
    moves: dict[Any, list[int]] = defaultdict(lambda: [0, 0])
    for e in entries:
        day = e.at.astimezone(TUNIS).date()
        by_day[day][e.hospital_id] = e
        moves[day][0] += e.admissions or 0
        moves[day][1] += e.discharges or 0
    out = []
    for day in sorted(by_day):
        total: dict[str, int] = defaultdict(int)
        free: dict[str, int] = defaultdict(int)
        for hid, e in by_day[day].items():
            for k, v in totals.get(hid, {}).items():
                total[k] += v
            for k, v in e.beds_free.items():
                free[k] += v
        out.append(
            schemas.DayPoint(
                day=day, occupancy=domain.occupancy(total, free), admissions=moves[day][0], discharges=moves[day][1]
            )
        )
    return out


async def _casualties(session: AsyncSession, axis: Axis) -> list[schemas.CasualtyLine]:
    """Report 16 (ز2): per hospital, the casualties the crews recorded as transported there (the one transport
    table), plus a crew's choice of that hospital whose transport is not recorded yet."""
    ids = [axis.id, *await session.scalars(select(Axis.id).where(Axis.parent_id == axis.id))]
    incidents = select(AxisIncident.incident_id).where(AxisIncident.axis_id.in_(ids))
    moved = (
        await session.execute(
            select(CasualtyTransport.hospital_ref, CasualtyTransport.triage, func.count())
            .where(CasualtyTransport.incident_id.in_(incidents), CasualtyTransport.hospital_ref.isnot(None))
            .group_by(CasualtyTransport.hospital_ref, CasualtyTransport.triage)
        )
    ).all()
    recorded = select(CasualtyTransport.id).where(
        CasualtyTransport.assignment_id == Choice.assignment_id, CasualtyTransport.hospital_ref == Choice.feature_id
    )
    chosen = (
        await session.execute(
            select(Choice.feature_id, func.count())
            .join(Assignment, Assignment.id == Choice.assignment_id)
            .where(Assignment.incident_id.in_(incidents), ~recorded.exists())
            .group_by(Choice.feature_id)
        )
    ).all()
    triage: dict[uuid.UUID, dict[str, int]] = defaultdict(dict)
    for f, colour, n in moved:
        if f is not None:
            triage[f][colour] = int(n)
    pending = {f: int(n) for f, n in chosen}
    features = set(triage) | set(pending)
    places = await _places(session, list(features))
    return sorted(
        (
            schemas.CasualtyLine(
                hospital=places[f][0].name,
                feature_id=f,
                count=sum(triage[f].values()) + pending.get(f, 0),
                transported=sum(triage[f].values()),
                by_triage=dict(triage[f]),
            )
            for f in features
            if f in places
        ),
        key=lambda c: -c.count,
    )


async def incoming(session: AsyncSession, hospital: Hospital) -> list[schemas.IncomingCasualty]:
    """Report 16 (ز2): what the crews recorded as taken to this hospital in the last hours, without a name. Read with
    the system scope for this hospital's place only: the portal never reads the interventions themselves."""
    since = now() - timedelta(hours=INCOMING_HOURS)
    async with as_system(session):
        rows = await session.scalars(
            select(CasualtyTransport)
            .where(CasualtyTransport.hospital_ref == hospital.feature_id, CasualtyTransport.created_at >= since)
            .order_by(CasualtyTransport.created_at.desc())
            .limit(BASE_LIMIT)
        )
        return [
            schemas.IncomingCasualty(triage=r.triage, age_band=r.age_band, sex=r.sex, at=r.device_at or r.created_at)
            for r in rows
        ]


async def shelters(session: AsyncSession, axis: Axis) -> list[schemas.ShelterLine]:
    ids = [axis.id, *await session.scalars(select(Axis.id).where(Axis.parent_id == axis.id))]
    lat = func.ST_Y(cast(Shelter.location, Geometry))
    lon = func.ST_X(cast(Shelter.location, Geometry))
    rows = (
        await session.execute(
            select(Shelter, lat, lon).where(Shelter.axis_id.in_(ids)).order_by(Shelter.kind, Shelter.name)
        )
    ).all()
    return [
        schemas.ShelterLine(
            id=s.id,
            kind=s.kind,
            name=s.name,
            capacity=s.capacity,
            occupants=s.occupants,
            lat=y,
            lon=x,
            updated_at=s.updated_at,
        )
        for s, y, x in rows
    ]


# ---------------------------------------------------------------- the map layer «طاقة المستشفيات»


async def map_layer(session: AsyncSession, gouvernorat: int | None = None) -> list[schemas.MapHospital]:
    query = select(Hospital).where(Hospital.archived_at.is_(None))
    if gouvernorat is not None:
        query = query.where(Hospital.gouvernorat_code == gouvernorat)
    rows = list(await session.scalars(query))
    return [
        schemas.MapHospital(
            id=h.id,
            feature_id=h.feature_id,
            name=h.name,
            lat=h.lat,
            lon=h.lon,
            gouvernorat_code=h.gouvernorat_code,
            category=h.category,
            er_phone=h.er_phone,
            beds_total=h.beds_total,
            complete=h.complete,
            er_status=h.live.er_status if h.live else None,
            beds_free=h.live.beds_free if h.live else {},
            stale=bool(h.live and h.live.stale),
            at=h.live.at if h.live else None,
            in_axis=h.activation_id is not None,
            simulated=h.simulated,
        )
        for h in await hospitals_out(session, rows)
    ]


# ---------------------------------------------------------------- the crews' ranking


async def crew_hospitals(
    session: AsyncSession, gouvernorat: int | None, near: Sequence[Any], bed: str | None
) -> list[schemas.CrewHospital]:
    """The nearest hospitals (``ops.crew.hospitals``) with their card always, and inside an activated axis the
    emergency status, the free beds and «الأنسب»."""
    activations = await active_activations(session)
    activation = covering(activations, gouvernorat)
    cards = {
        h.feature_id: h
        for h in await session.scalars(
            select(Hospital).where(Hospital.feature_id.in_([n.id for n in near]), Hospital.archived_at.is_(None))
        )
    }
    latest = await latest_status(session, [h.id for h in cards.values()], [activation.id] if activation else [])
    names = {
        s.id: s.name
        for s in await session.scalars(
            select(Specialty).where(Specialty.id.in_({i for h in cards.values() for i in h.specialties}))
        )
    }
    at_now = now()
    out: list[schemas.CrewHospital] = []
    for n in near:
        card = cards.get(n.id)
        last = latest.get(card.id) if card else None
        item = schemas.CrewHospital(
            id=n.id,
            name=n.name,
            phone=n.phone,
            distance_m=n.distance_m,
            simulated=n.simulated,
            er_phone=card.er_phone if card else None,
            beds_total=card.beds_total if card else {},
            specialties=[names[i] for i in card.specialties if i in names] if card else [],
            in_axis=activation is not None,
        )
        if activation is not None:
            item.er_status = last.er_status if last else None
            item.beds_free = last.beds_free if last else {}
            item.stale = domain.is_stale(last.at if last else None, at_now, activation.health)
            item.has_bed = (int(item.beds_free.get(bed, 0)) > 0) if bed and last else None
        out.append(item)
    ranked = domain.rank(
        [domain.Candidate(str(h.id), h.distance_m, h.er_status, h.stale, h.has_bed) for h in out],
        activation is not None,
    )
    order = {c.key: i + 1 for i, c in enumerate(ranked)}
    for h in out:
        h.rank = order.get(str(h.id))
    return sorted(out, key=lambda h: (h.rank is None, h.rank or 0, h.distance_m))


async def record_choice(
    session: AsyncSession, assignment_id: uuid.UUID, gouvernorat: int | None, body: schemas.ChoiceIn, actor: str
) -> Choice:
    if body.feature_id not in body.ranking:
        raise _err(status.HTTP_422_UNPROCESSABLE_CONTENT, "hospital_not_offered")
    activation = covering(await active_activations(session), gouvernorat)
    row = Choice(
        assignment_id=assignment_id,
        feature_id=body.feature_id,
        bed=body.bed,
        rank=body.ranking.index(body.feature_id) + 1,
        ranking=list(body.ranking),
        in_axis=activation is not None,
        chosen_by=actor,
        chosen_at=now(),
    )
    session.add(row)
    await session.flush()
    return row


# ---------------------------------------------------------------- reminders (the loop)


async def remind(session: AsyncSession) -> int:
    """Remind the hospitals of an activated axis whose entry is old (once per missing entry, kept in the audit)."""
    activations = await active_activations(session)
    if not activations:
        return 0
    sent = 0
    at_now = now()
    for activation in activations:
        rows = list(
            await session.scalars(
                select(Hospital).where(
                    Hospital.gouvernorat_code.in_(activation.gouvernorats), Hospital.archived_at.is_(None)
                )
            )
        )
        latest = await latest_status(session, [h.id for h in rows], [activation.id])
        for h in rows:
            last = latest.get(h.id)
            since = last.at if last else activation.activated_at
            if h.reminded_at is not None and h.reminded_at > since:
                continue
            if not domain.due_reminder(since, at_now, last_slot(at_now) if activation.health else None):
                continue
            for member in await session.scalars(select(Member).where(Member.org_id == h.org_id)):
                if (await grant(session, h.org_id, member)).capacity:
                    outbox.push(
                        session,
                        member.user_id,
                        "hospital_capacity",
                        {"org_id": str(h.org_id)},
                        title=PUSH_TITLE,
                        body=PUSH_REMIND,
                    )
            h.reminded_at = at_now
            await audit.record(session, actor="system", action="capacity.reminded", target=f"hospital:{h.id}")
            sent += 1
    return sent


async def reminders_forever(sessionmaker: Any, interval_s: float = 600) -> None:
    """Worker loop ``hospital-capacity-reminders``: a hospital of an activated axis whose entry is old is reminded."""
    import asyncio

    import structlog

    log = structlog.get_logger()
    while True:
        try:
            async with sessionmaker() as session, session.begin():
                sent = await remind(session)
            if sent:
                log.info("capacity.reminders_sent", count=sent)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("capacity.reminders_failed")
        await asyncio.sleep(interval_s)
