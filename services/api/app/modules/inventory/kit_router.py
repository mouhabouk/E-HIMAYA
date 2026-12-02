"""Endpoints of the consumables on the vehicles (OS6, docs/phase-os6/design-os6.md §4).

Staff (``/api/v1/staff/consumables``): the items and the standard kit of each vehicle type, the kit state of the
vehicles in the caller's scope (the column of the fleet, the live coverage, the room), one vehicle's contents and
movements, the lots the maintenance department (or whoever the administrator grants it) adds, corrects or removes,
and the regional view (expiring lots, open restock requests, consumption by incident type).

Field app (``/api/v1/crew/kit``): the kit of a vehicle at the start of a shift, the leader's check, and the lots the
leader adds or removes as found on board (Yamen 2026-11-16: «تسجيل مستهلكات وحذفها حسب ما هو متوفر من قبل القائد
الميداني أو من تسند له صلاحية التصرف في التجهيز»).

The system administrator reveals or withdraws every part from the permissions page: the page ``consumables`` (the
whole idea), its buttons ``consumables.add``, ``.edit``, ``.delete`` and ``consumables.standard``, and the field app's
``field_kit`` with its buttons ``field_kit.add``, ``.edit``, ``.delete``.
Hidden, a route answers 403 ``feature_hidden``.
"""

import uuid
from collections import defaultdict
from datetime import UTC, date, datetime, timedelta
from decimal import Decimal
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import delete, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import as_system, get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.decision.coverage import FAMILY_KINDS
from app.modules.features import service as features
from app.modules.inventory import domain, kit, kit_accounting
from app.modules.inventory import kit_service as svc
from app.modules.inventory.models import KitEvent, KitItem, KitLot, KitStandard, RecordPrice, RestockRequest
from app.modules.inventory.router import can_edit_fleet
from app.modules.ops import crew
from app.modules.ops.models import Resource, Shift, Unit
from app.modules.register import service as register_service
from app.modules.reports.staff_router import READ_ROLES
from app.modules.tracking import fleet

router = APIRouter(prefix="/api/v1/staff/consumables", tags=["staff", "inventory"])
crew_router = APIRouter(prefix="/api/v1/crew/kit", tags=["crew"])
Session = Annotated[AsyncSession, Depends(get_session)]
Viewer = Annotated[
    Principal,
    Depends(
        require_roles(
            *READ_ROLES, Role.SYSADMIN, Role.GOVERNOR, Role.MINISTER, Role.MAINTENANCE_OFFICER, Role.PERSONNEL_OFFICER
        )
    ),
]
Manager = Annotated[Principal, Depends(require_roles(Role.MAINTENANCE_OFFICER, Role.SYSADMIN))]
Editor = Annotated[Principal, Depends(require_roles(Role.OPS_MANAGER, Role.SYSADMIN))]
Leader = Annotated[Principal, Depends(require_roles(Role.TEAM_LEADER))]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]
Check = Literal["as_shown", "different"]
EVENTS_SHOWN = 40
READY = frozenset({"ready", "reinforcement"})


# ---------------------------------------------------------------- schemas


class ItemOut(BaseModel):
    key: str
    name: dict[str, str]
    unit: dict[str, str]
    expires: bool
    record_key: str | None
    per_unit: float
    simulated: bool


class StandardRow(BaseModel):
    item_key: str
    min_qty: int = Field(ge=0, le=10_000)
    full_qty: int = Field(ge=1, le=10_000)
    essential: bool = False


class StandardOut(BaseModel):
    category_key: str
    rows: list[StandardRow]
    simulated: bool


class ItemsOut(BaseModel):
    items: list[ItemOut]
    standards: list[StandardOut]
    warn_days: int
    can_edit_standard: bool


class StandardIn(BaseModel):
    rows: list[StandardRow] = Field(max_length=60)


class LotOut(BaseModel):
    id: uuid.UUID
    qty: int
    batch: str | None
    expires_on: date | None
    expired: bool
    days: int | None


class KitItemOut(BaseModel):
    item_key: str
    min_qty: int
    full_qty: int
    essential: bool
    qty: int
    expired: int
    state: kit.ItemState
    next_expiry: date | None
    lots: list[LotOut]


class KitStateOut(BaseModel):
    vehicle_id: uuid.UUID
    state: kit.KitState | None
    short: int
    expiring: int
    # For the live coverage and the room: the SNACR families the vehicle answers, and whether it is ready (OS3).
    families: list[str] = Field(default_factory=list)
    ready: bool = False


class StatesOut(BaseModel):
    items: list[KitStateOut]


class EventOut(BaseModel):
    id: uuid.UUID
    kind: str
    item_key: str | None
    qty: int
    gap: int
    batch: str | None
    expires_on: date | None
    assignment_id: uuid.UUID | None
    incident_category: str | None
    reason: str | None
    details: dict[str, Any]
    created_by_name: str | None
    created_at: datetime


class RequestOut(BaseModel):
    id: uuid.UUID
    vehicle_id: uuid.UUID
    vehicle_label: str
    unit_name: str
    gouvernorat_code: int
    items: dict[str, int]
    essential: bool
    sources: list[dict[str, Any]]
    opened_at: datetime


class VehicleKitOut(BaseModel):
    vehicle_id: uuid.UUID
    label: str
    category_key: str | None
    state: kit.KitState | None
    items: list[KitItemOut]
    events: list[EventOut]
    request: RequestOut | None
    can_manage: bool
    warn_days: int


class LotIn(BaseModel):
    item_key: str = Field(pattern=r"^[a-z][a-z0-9_]{1,39}$")
    qty: int = Field(ge=1, le=10_000)
    batch: Annotated[Text, StringConstraints(min_length=1, max_length=40)] | None = None
    expires_on: date | None = None
    note: Annotated[Text, StringConstraints(max_length=300)] | None = None


class LotPatch(BaseModel):
    qty: int = Field(ge=0, le=10_000)
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=300)]


class ReasonIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=300)]


class ExpiringOut(BaseModel):
    lot_id: uuid.UUID
    vehicle_id: uuid.UUID
    vehicle_label: str
    unit_name: str
    item_key: str
    qty: int
    batch: str | None
    expires_on: date
    days: int


class UsageOut(BaseModel):
    incident_category: str
    item_key: str
    qty: int


class OverviewOut(BaseModel):
    vehicles: int
    complete: int
    short: int
    essential_short: int
    expiring_lots: int
    expiring: list[ExpiringOut]
    requests: list[RequestOut]
    usage: list[UsageOut]
    month: str
    warn_days: int
    can_manage: bool


class CrewKitOut(BaseModel):
    vehicle_id: uuid.UUID
    label: str
    state: kit.KitState | None
    items: list[KitItemOut]
    names: dict[str, dict[str, str]]
    units: dict[str, dict[str, str]]
    expires: dict[str, bool]
    # The items the mission record already counts (foam, powder ...): the phone asks only for the others.
    from_record: list[str] = Field(default_factory=list)
    check: Check | None
    can_manage: bool


class CheckIn(BaseModel):
    check: Check
    note: Annotated[Text, StringConstraints(max_length=500)] | None = None


# ---------------------------------------------------------------- helpers


async def _open(principal: Principal, key: str = svc.FEATURE) -> None:
    if await features.as_for(principal, key) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)


def _actor(principal: Principal) -> svc.Actor:
    return svc.Actor(audit.actor_of(principal), audit.name_of(principal))


async def _can_manage(principal: Principal, gouvernorat: int | None, key: str = "consumables.edit") -> bool:
    # قاعدة الأزرار (2026-11-19): consumables.add, .edit and .delete, each in the administrator's hands.
    lent = await features.as_for(principal, key)
    return lent is not None and can_edit_fleet(lent, gouvernorat)


async def _can_edit_standard(principal: Principal) -> bool:
    lent = await features.as_for(principal, "consumables.standard")
    if lent is None:
        return False
    if principal.is_national and {Role.SYSADMIN, Role.OPS_MANAGER} & set(principal.roles):
        return True
    # A grant from the system administrator reaches whoever it names (Yamen 2026-11-16: absolute reveal and withdraw).
    return await features.granted(principal, "consumables.standard")


def _scope(principal: Principal, gouvernorat: int | None) -> int | None:
    if principal.is_national:
        return gouvernorat
    if gouvernorat is not None and gouvernorat != principal.gouvernorat_code:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    return principal.gouvernorat_code


async def _vehicle(session: AsyncSession, principal: Principal, vehicle_id: uuid.UUID) -> tuple[Resource, Unit]:
    row = (
        await session.execute(
            select(Resource, Unit).join(Unit, Unit.id == Resource.unit_id).where(Resource.id == vehicle_id)
        )
    ).first()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vehicle_not_found")
    r, u = row
    if not principal.can_access_gouvernorat(u.gouvernorat_code):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
    return r, u


def _item_out(i: kit.ItemView, on: date) -> KitItemOut:
    return KitItemOut(
        item_key=i.item, min_qty=i.min_qty, full_qty=i.full_qty, essential=i.essential, qty=i.qty, expired=i.expired,
        state=i.state, next_expiry=i.next_expiry,
        lots=[
            LotOut(id=x.id, qty=x.qty, batch=x.batch, expires_on=x.expires_on, expired=not kit.usable(x, on),
                   days=(x.expires_on - on).days if x.expires_on else None)
            for x in i.lots
        ],
    )  # fmt: skip


def _event_out(e: KitEvent) -> EventOut:
    return EventOut(
        id=e.id, kind=e.kind, item_key=e.item_key, qty=e.qty, gap=e.gap, batch=e.batch, expires_on=e.expires_on,
        assignment_id=e.assignment_id, incident_category=e.incident_category, reason=e.reason,
        details=e.details or {}, created_by_name=e.created_by_name, created_at=e.created_at,
    )  # fmt: skip


def _request_out(q: RestockRequest, r: Resource, u: Unit) -> RequestOut:
    return RequestOut(
        id=q.id, vehicle_id=r.id, vehicle_label=r.label, unit_name=u.name_ar, gouvernorat_code=q.gouvernorat_code,
        items={k: int(v) for k, v in (q.items or {}).items()}, essential=q.essential, sources=list(q.sources or []),
        opened_at=q.opened_at,
    )  # fmt: skip


async def _check_item(session: AsyncSession, r: Resource, body: LotIn) -> KitItem:
    item = await session.get(KitItem, body.item_key)
    if item is None or not item.active:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "kit_item_unknown")
    if item.expires and body.expires_on is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "expiry_required")
    std = await svc.standards(session, [r.category_key] if r.category_key else [])
    if body.item_key not in {s.item for s in std.get(r.category_key or "", [])}:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "kit_item_not_in_standard")
    return item


# ---------------------------------------------------------------- items and standard kits


@router.get("/items", response_model=ItemsOut)
async def list_items(principal: Viewer, session: Session) -> ItemsOut:
    await _open(principal)
    rows = (
        await session.execute(select(KitStandard).order_by(KitStandard.category_key, KitStandard.position))
    ).scalars()
    grouped: dict[str, list[KitStandard]] = defaultdict(list)
    for s in rows:
        grouped[s.category_key].append(s)
    return ItemsOut(
        items=[
            ItemOut(key=i.key, name=i.name, unit=i.unit, expires=i.expires, record_key=i.record_key,
                    per_unit=i.per_unit, simulated=i.simulated)
            for i in (await svc.items(session)).values() if i.active
        ],
        standards=[
            StandardOut(
                category_key=c,
                rows=[StandardRow(item_key=s.item_key, min_qty=s.min_qty, full_qty=s.full_qty, essential=s.essential)
                      for s in rs],
                simulated=any(s.simulated for s in rs),
            )
            for c, rs in grouped.items()
        ],
        warn_days=await svc.warn_days(session),
        can_edit_standard=await _can_edit_standard(principal),
    )  # fmt: skip


@router.put("/standard/{category_key}", response_model=StandardOut)
async def put_standard(principal: Editor, session: Session, category_key: str, body: StandardIn) -> StandardOut:
    """The standard kit of a vehicle type, replaced as a whole (the change journal keeps every earlier version)."""
    await _open(principal)
    if not await _can_edit_standard(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    keys = [r.item_key for r in body.rows]
    if len(set(keys)) != len(keys):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "kit_item_twice")
    if any(r.full_qty < r.min_qty for r in body.rows):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "full_below_min")
    known = await svc.items(session)
    if any(k not in known for k in keys):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "kit_item_unknown")
    actor = audit.actor_of(principal)
    async with as_system(session):
        from app.modules.inventory.models import Category

        category = await session.get(Category, category_key)
        if category is None or category.kind != "vehicle":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "category_not_found")
        await session.execute(delete(KitStandard).where(KitStandard.category_key == category_key))
        for pos, r in enumerate(body.rows):
            session.add(
                KitStandard(
                    category_key=category_key, item_key=r.item_key, min_qty=r.min_qty, full_qty=r.full_qty,
                    essential=r.essential, position=pos + 1, simulated=False, updated_by=actor,
                )
            )  # fmt: skip
        await session.flush()
    await audit.record(
        session, actor=actor, action="consumables.standard", target=f"category:{category_key}",
        details={"rows": [r.model_dump() for r in body.rows]},
    )  # fmt: skip
    await session.commit()
    return StandardOut(category_key=category_key, rows=body.rows, simulated=False)


# ---------------------------------------------------------------- the vehicles


@router.get("/vehicles", response_model=StatesOut)
async def kit_states(
    principal: Viewer, session: Session, gouvernorat: Annotated[int | None, Query()] = None
) -> StatesOut:
    """The kit state of every vehicle in scope: the fleet's column, the live coverage and the room."""
    await _open(principal)
    code = _scope(principal, gouvernorat)
    q = select(Resource).join(Unit, Unit.id == Resource.unit_id).where(Resource.category_key.is_not(None))
    if code is not None:
        q = q.where(Unit.gouvernorat_code == code)
    vehicles = list((await session.execute(q)).scalars())
    kits = await svc.vehicle_kits(session, vehicles)
    by_id = {v.id: v for v in vehicles}
    out: list[KitStateOut] = []
    for k in kits:
        if k.state is None:
            continue
        r = by_id[k.vehicle_id]
        ready = domain.vehicle_state(r.status, r.out_reason, r.stationed_unit_id is not None) in READY
        families = sorted(f for f, kinds in FAMILY_KINDS.items() if r.category_key in kinds)
        out.append(
            KitStateOut(
                vehicle_id=k.vehicle_id, state=k.state, short=k.short, expiring=k.expiring, families=families,
                ready=ready,
            )
        )  # fmt: skip
    return StatesOut(items=out)


async def _vehicle_out(session: AsyncSession, principal: Principal, r: Resource, u: Unit) -> VehicleKitOut:
    [vk] = await svc.vehicle_kits(session, [r])
    on = svc.today()
    events = (
        await session.execute(
            select(KitEvent).where(KitEvent.vehicle_id == r.id).order_by(KitEvent.created_at.desc()).limit(EVENTS_SHOWN)
        )
    ).scalars()
    request = (
        await session.execute(
            select(RestockRequest).where(RestockRequest.vehicle_id == r.id, RestockRequest.status == "open")
        )
    ).scalar_one_or_none()
    return VehicleKitOut(
        vehicle_id=r.id, label=r.label, category_key=r.category_key, state=vk.state,
        items=[_item_out(i, on) for i in vk.items], events=[_event_out(e) for e in events],
        request=_request_out(request, r, u) if request is not None else None,
        can_manage=await _can_manage(principal, u.gouvernorat_code), warn_days=await svc.warn_days(session),
    )  # fmt: skip


@router.get("/vehicles/{vehicle_id}", response_model=VehicleKitOut)
async def vehicle_kit(principal: Viewer, session: Session, vehicle_id: uuid.UUID) -> VehicleKitOut:
    await _open(principal)
    r, u = await _vehicle(session, principal, vehicle_id)
    return await _vehicle_out(session, principal, r, u)


async def _require_manage(principal: Principal, u: Unit, key: str) -> None:
    if not await _can_manage(principal, u.gouvernorat_code, key):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")


async def _finish(
    session: AsyncSession, principal: Principal, r: Resource, u: Unit, action: str, details: dict[str, Any]
) -> VehicleKitOut:
    await audit.record(
        session, actor=audit.actor_of(principal), action=action, target=f"resource:{r.id}", details=details,
        gouvernorats=[u.gouvernorat_code],
    )  # fmt: skip
    await session.flush()
    out = await _vehicle_out(session, principal, r, u)
    await session.commit()
    return out


@router.post("/vehicles/{vehicle_id}/lots", response_model=VehicleKitOut, status_code=status.HTTP_201_CREATED)
async def add_lot(principal: Manager, session: Session, vehicle_id: uuid.UUID, body: LotIn) -> VehicleKitOut:
    """The store delivers (a restock) or the department records what is on board."""
    await _open(principal)
    r, u = await _vehicle(session, principal, vehicle_id)
    await _require_manage(principal, u, "consumables.add")
    await _check_item(session, r, body)
    await svc.add_lot(session, r, _actor(principal), body.item_key, body.qty, body.batch, body.expires_on, body.note)
    return await _finish(session, principal, r, u, "consumables.restock", body.model_dump(mode="json"))


async def _lot(session: AsyncSession, principal: Principal, lot_id: uuid.UUID) -> tuple[KitLot, Resource, Unit]:
    lot = await session.get(KitLot, lot_id, with_for_update=True)
    if lot is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lot_not_found")
    r, u = await _vehicle(session, principal, lot.vehicle_id)
    return lot, r, u


@router.patch("/lots/{lot_id}", response_model=VehicleKitOut)
async def correct_lot(principal: Manager, session: Session, lot_id: uuid.UUID, body: LotPatch) -> VehicleKitOut:
    await _open(principal)
    lot, r, u = await _lot(session, principal, lot_id)
    await _require_manage(principal, u, "consumables.edit")
    await svc.correct_lot(session, r, lot, _actor(principal), body.qty, body.reason)
    return await _finish(session, principal, r, u, "consumables.correct", {"lot": str(lot_id), **body.model_dump()})


@router.delete("/lots/{lot_id}", response_model=VehicleKitOut)
async def remove_lot(principal: Manager, session: Session, lot_id: uuid.UUID, body: ReasonIn) -> VehicleKitOut:
    """An expired or damaged lot leaves the vehicle (its movement stays in the vehicle's log)."""
    await _open(principal)
    lot, r, u = await _lot(session, principal, lot_id)
    await _require_manage(principal, u, "consumables.delete")
    await svc.remove_lot(session, r, lot, _actor(principal), body.reason)
    return await _finish(session, principal, r, u, "consumables.withdraw", {"lot": str(lot_id), **body.model_dump()})


# ---------------------------------------------------------------- the regional view


@router.get("/overview", response_model=OverviewOut)
async def overview(
    principal: Viewer,
    session: Session,
    gouvernorat: Annotated[int | None, Query()] = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
) -> OverviewOut:
    await _open(principal)
    code = _scope(principal, gouvernorat)
    on, warn = svc.today(), await svc.warn_days(session)
    q = select(Resource, Unit).join(Unit, Unit.id == Resource.unit_id).where(Resource.category_key.is_not(None))
    if code is not None:
        q = q.where(Unit.gouvernorat_code == code)
    pairs = (await session.execute(q)).all()
    vehicles = {r.id: (r, u) for r, u in pairs}
    kits = [k for k in await svc.vehicle_kits(session, [r for r, _ in pairs]) if k.state is not None]
    expiring: list[ExpiringOut] = []
    for k in kits:
        r, u = vehicles[k.vehicle_id]
        for i in k.items:
            for lot in i.lots:
                if lot.expires_on is not None and (lot.expires_on - on).days <= warn:
                    expiring.append(
                        ExpiringOut(
                            lot_id=lot.id, vehicle_id=r.id, vehicle_label=r.label, unit_name=u.name_ar,
                            item_key=i.item, qty=lot.qty, batch=lot.batch, expires_on=lot.expires_on,
                            days=(lot.expires_on - on).days,
                        )
                    )  # fmt: skip
    expiring.sort(key=lambda e: (e.days, e.vehicle_label))
    rq = select(RestockRequest).where(RestockRequest.status == "open")
    if code is not None:
        rq = rq.where(RestockRequest.gouvernorat_code == code)
    requests = [
        _request_out(q_, *vehicles[q_.vehicle_id])
        for q_ in (
            await session.execute(rq.order_by(RestockRequest.essential.desc(), RestockRequest.opened_at))
        ).scalars()
        if q_.vehicle_id in vehicles
    ]
    first = date.fromisoformat(f"{month}-01") if month else on.replace(day=1)
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    start = datetime(first.year, first.month, first.day, tzinfo=UTC) - svc.TUNIS
    end = datetime(nxt.year, nxt.month, nxt.day, tzinfo=UTC) - svc.TUNIS
    uq = (
        select(KitEvent.incident_category, KitEvent.item_key, func.sum(KitEvent.gap - KitEvent.qty))
        .where(KitEvent.kind == "consumed", KitEvent.created_at >= start, KitEvent.created_at < end)
        .group_by(KitEvent.incident_category, KitEvent.item_key)
    )
    if code is not None:
        uq = uq.where(KitEvent.gouvernorat_code == code)
    usage = [
        UsageOut(incident_category=c or "other", item_key=k, qty=int(n))
        for c, k, n in (await session.execute(uq)).all() if k is not None and n
    ]  # fmt: skip
    gouvernorat_of = code if code is not None else principal.gouvernorat_code
    return OverviewOut(
        vehicles=len(kits), complete=sum(k.state == "complete" for k in kits),
        short=sum(k.state == "short" for k in kits), essential_short=sum(k.state == "essential_short" for k in kits),
        expiring_lots=len(expiring), expiring=expiring, requests=requests, usage=usage, month=first.strftime("%Y-%m"),
        warn_days=warn, can_manage=await _can_manage(principal, gouvernorat_of),
    )  # fmt: skip


# ---------------------------------------------------------------- the general inventory (analytical accounting)


class UnitAccountOut(BaseModel):
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    vehicles: int
    missions: int
    distance_km: int
    without_odometer: int
    record: dict[str, float]
    kit_used: dict[str, int]
    kit_restocked: dict[str, int]
    kit_gap: dict[str, int]
    # The fuel of its missions (None when the system administrator withholds «consumables.fuel»).
    fuel_l: float | None = None
    fuel_norm_l: float | None = None
    fuel_cost: float | None = None
    without_fuel: int | None = None
    # The consumables at their unit prices (None when the system administrator withholds «consumables.prices»).
    consumables_cost: float | None = None
    cost: float | None = None
    unpriced: int | None = None


class IncidentFuelOut(BaseModel):
    incident_id: uuid.UUID
    title: str | None
    category: str | None
    at: datetime
    vehicles: int
    distance_km: int
    fuel_l: float
    fuel_cost: float
    without_fuel: int
    consumables_cost: float | None = None
    cost: float | None = None


class AccountingOut(BaseModel):
    month: str
    units: list[UnitAccountOut]
    missions: int
    distance_km: int
    without_odometer: int
    # Yamen 2026-11-30: the fuel of the missions and its cost, by unit and by intervention (None when withheld).
    fuel_price: float | None = None
    fuel_l: float | None = None
    fuel_cost: float | None = None
    without_fuel: int | None = None
    incidents: list[IncidentFuelOut] | None = None
    # Yamen 2026-11-30: the estimated cost of the consumables and of everything (consumables and fuel), in dinars.
    consumables_cost: float | None = None
    cost: float | None = None
    unpriced: int | None = None


def _month(month: str | None) -> tuple[str, datetime, datetime]:
    first = date.fromisoformat(f"{month}-01") if month else svc.today().replace(day=1)
    nxt = (first.replace(day=28) + timedelta(days=4)).replace(day=1)
    start = datetime(first.year, first.month, first.day, tzinfo=UTC) - svc.TUNIS
    end = datetime(nxt.year, nxt.month, nxt.day, tzinfo=UTC) - svc.TUNIS
    return first.strftime("%Y-%m"), start, end


@router.get("/accounting", response_model=AccountingOut)
async def accounting(
    principal: Viewer,
    session: Session,
    gouvernorat: Annotated[int | None, Query()] = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
) -> AccountingOut:
    """By unit, for a month: missions, distance travelled, what the records used, the kit taken and put back."""
    await _open(principal)
    code = _scope(principal, gouvernorat)
    label, start, end = _month(month)
    inv = await kit_accounting.gather(session, code, start, end)
    fuel = await features.as_for(principal, "consumables.fuel") is not None
    costs = await features.as_for(principal, "consumables.prices") is not None

    def money(u: kit_accounting.UnitLine) -> dict[str, Any]:
        if not costs:
            return {}
        return {
            "consumables_cost": u.consumables_cost,
            "cost": round(u.consumables_cost + (u.fuel_cost if fuel else 0), 3),
            "unpriced": u.unpriced,
        }

    units = [
        UnitAccountOut(
            unit_id=u.unit_id, unit_name=u.unit_name, gouvernorat_code=u.gouvernorat_code, vehicles=len(u.vehicles),
            missions=u.missions, distance_km=u.distance_km, without_odometer=u.without_odometer, record=u.record,
            kit_used=u.kit_used, kit_restocked=u.kit_restocked, kit_gap=u.kit_gap,
            **({"fuel_l": u.fuel_l, "fuel_norm_l": u.fuel_norm_l, "fuel_cost": u.fuel_cost,
                "without_fuel": u.without_fuel} if fuel else {}),
            **money(u),
        )
        for u in inv.units
    ]  # fmt: skip
    out = AccountingOut(
        month=label, units=units, missions=sum(u.missions for u in units),
        distance_km=sum(u.distance_km for u in units), without_odometer=sum(u.without_odometer for u in units),
    )  # fmt: skip
    if fuel:
        out.fuel_price = inv.price
        out.fuel_l = round(sum(u.fuel_l for u in inv.units), 1)
        out.fuel_cost = round(sum(u.fuel_cost for u in inv.units), 3)
        out.without_fuel = sum(u.without_fuel for u in inv.units)
        out.incidents = [
            IncidentFuelOut(
                incident_id=i.incident_id, title=i.title, category=i.category, at=i.at, vehicles=i.vehicles,
                distance_km=i.distance_km, fuel_l=i.fuel_l, fuel_cost=i.fuel_cost, without_fuel=i.without_fuel,
                **({"consumables_cost": i.consumables_cost, "cost": i.cost} if costs else {}),
            )
            for i in inv.incidents()
        ]  # fmt: skip
    if costs:
        out.consumables_cost = round(sum(u.consumables_cost for u in inv.units), 3)
        out.cost = round(sum(u.cost or 0 for u in units), 3)
        out.unpriced = sum(u.unpriced for u in inv.units)
    return out


@router.get("/accounting/export")
@router.get("/accounting.xlsx")
async def accounting_export(
    principal: Viewer,
    session: Session,
    gouvernorat: Annotated[int | None, Query()] = None,
    month: Annotated[str | None, Query(pattern=r"^\d{4}-\d{2}$")] = None,
    format: table_export.Format = "xlsx",
) -> Response:
    """The same inventory for the accounting office (by unit, by mission, the kit items by unit) as CSV, Excel or
    PDF; ``/accounting.xlsx`` is the former address of the workbook."""
    await _open(principal)
    code = _scope(principal, gouvernorat)
    label, start, end = _month(month)
    inv = await kit_accounting.gather(session, code, start, end)
    names = {k: i.name.get("ar", k) for k, i in (await svc.items(session)).items()}
    # OS11 package B: the fuel and the costs of the vehicles join the workbook, unless the system administrator stopped
    # them; the mission consumables stay out of the vehicle costs.
    extra: list[tuple[str, list[str], list[list[object]]]] = []
    if not await features.off("tracking.costs"):
        first = date.fromisoformat(f"{label}-01")
        last = (first.replace(day=28) + timedelta(days=4)).replace(day=1) - timedelta(days=1)
        extra = await fleet.accounting_sheets(session, principal, first, last, code)
    gnames = await register_service.gouvernorat_names(session)
    fuel = await features.as_for(principal, "consumables.fuel") is not None
    costs = await features.as_for(principal, "consumables.prices") is not None
    content = kit_accounting.render_xlsx(inv, names, gnames, label, extra, fuel=fuel, costs=costs)
    scope_ = f"{code:02d}" if code is not None else "all"
    return table_export.convert(content, format, f"consumables-{scope_}-{label}", f"الجرد العام للاستهلاك · {label}")


# ---------------------------------------------------------------- the unit prices


class PriceRow(BaseModel):
    key: str
    kind: Literal["item", "record"]
    name: dict[str, str]
    unit: dict[str, str]
    unit_price: float | None
    updated_at: datetime | None = None


class FuelPrice(BaseModel):
    key: str
    name: dict[str, str]
    price: float
    active: bool


class PricesOut(BaseModel):
    """The price of one unit of each consumable: the kit items, and the record fields no kit item answers to."""

    rows: list[PriceRow]
    fuel_price: float
    # Each kind of fuel and its price, set in the fleet settings (0144); ``fuel_price`` is gasoil's.
    fuels: list[FuelPrice]
    can_edit: bool


class PricesIn(BaseModel):
    #: key → price of one unit in dinars (three decimals); null clears it.
    items: dict[str, Annotated[float, Field(ge=0, le=1_000_000)] | None] = Field(default_factory=dict, max_length=200)
    records: dict[str, Annotated[float, Field(ge=0, le=1_000_000)] | None] = Field(default_factory=dict, max_length=20)


#: The units of the record fields, for the rows no kit item answers to.
_RECORD_UNITS: dict[str, dict[str, str]] = {
    "water_m3": {"ar": "م³", "fr": "m³", "en": "m³"},
    "foam_l": {"ar": "ل", "fr": "L", "en": "L"},
    "powder_kg": {"ar": "كغ", "fr": "kg", "en": "kg"},
    "co2_kg": {"ar": "كغ", "fr": "kg", "en": "kg"},
    "extinguishers": {"ar": "وحدة", "fr": "unité", "en": "unit"},
    "oxygen_l": {"ar": "ل", "fr": "L", "en": "L"},
    "sandbags": {"ar": "كيس", "fr": "sac", "en": "bag"},
    "absorbent_kg": {"ar": "كغ", "fr": "kg", "en": "kg"},
}


async def _can_price(principal: Principal) -> bool:
    """Only the maintenance department (national) and the system administrator set the prices; everyone else, the
    agents included, reads them."""
    if await features.as_for(principal, "consumables.prices_edit") is None:
        return False
    roles = set(principal.roles)
    return Role.SYSADMIN in roles or (Role.MAINTENANCE_OFFICER in roles and principal.is_national)


async def _prices_out(session: AsyncSession, principal: Principal) -> PricesOut:
    items = [i for i in (await svc.items(session)).values() if i.active]
    mapped = {i.record_key for i in items if i.record_key}
    records = {r.key: r for r in await session.scalars(select(RecordPrice))}
    rows = [
        PriceRow(key=i.key, kind="item", name=i.name, unit=i.unit,
                 unit_price=float(i.unit_price) if i.unit_price is not None else None)
        for i in items
    ]  # fmt: skip
    for key, unit in _RECORD_UNITS.items():
        if key in mapped:
            continue
        r = records.get(key)
        rows.append(
            PriceRow(key=key, kind="record", name={}, unit=unit,
                     unit_price=float(r.unit_price) if r is not None else None,
                     updated_at=r.updated_at if r is not None else None)
        )  # fmt: skip
    fts = await fleet.fuel_types(session)
    return PricesOut(
        rows=rows,
        fuel_price=float(next((f.price for f in fts if f.key == fleet.DEFAULT_FUEL), 0)),
        fuels=[FuelPrice(key=f.key, name=f.name, price=float(f.price), active=f.active) for f in fts],
        can_edit=await _can_price(principal),
    )


@router.get("/prices", response_model=PricesOut)
async def get_prices(principal: Viewer, session: Session) -> PricesOut:
    """The unit prices, read by everyone who sees the consumables (Yamen 2026-11-30)."""
    await _open(principal, "consumables.prices")
    return await _prices_out(session, principal)


@router.put("/prices", response_model=PricesOut)
async def put_prices(principal: Viewer, session: Session, body: PricesIn) -> PricesOut:
    """Set the unit prices: the maintenance department (national) and the system administrator only."""
    await _open(principal, "consumables.prices")
    if not await _can_price(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "maintenance_only")
    known = {i.key: i for i in (await svc.items(session)).values() if i.active}
    mapped = {i.record_key for i in known.values() if i.record_key}
    if set(body.items) - set(known):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_item")
    if set(body.records) - (set(_RECORD_UNITS) - mapped):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_record_key")
    who = audit.actor_of(principal)
    now = datetime.now(UTC)
    for key, price in body.items.items():
        item = await session.get(KitItem, key)
        assert item is not None
        item.unit_price = Decimal(str(round(price, 3))) if price is not None else None
        item.updated_at, item.updated_by = now, who
    for key, price in body.records.items():
        row = await session.get(RecordPrice, key)
        if price is None:
            if row is not None:
                await session.delete(row)
            continue
        if row is None:
            row = RecordPrice(key=key, unit_price=Decimal("0"))
            session.add(row)
        row.unit_price, row.updated_by, row.updated_at = Decimal(str(round(price, 3))), who, now
    await audit.record(
        session, actor=who, action="consumables.prices",
        details={"items": sorted(body.items), "records": sorted(body.records)},
    )  # fmt: skip
    await session.commit()
    return await _prices_out(session, principal)


@router.get("/prices/export", response_class=Response)
async def export_prices(principal: Viewer, session: Session, format: table_export.Format = "xlsx") -> Response:
    await _open(principal, "consumables.prices")
    out = await _prices_out(session, principal)
    from app.modules.inventory.kit_accounting import RECORD_AR

    body = [
        [r.name.get("ar") or RECORD_AR.get(r.key, r.key), r.unit.get("ar", ""), r.unit_price,
         "بند محتوى" if r.kind == "item" else "خانة تقرير المهمة"]
        for r in out.rows
    ]  # fmt: skip
    for f in out.fuels:
        if f.active:
            body.append([f.name.get("ar", f.key), "ل", f.price, "إعدادات الأسطول"])
    book = table_export.single("أسعار الوحدات", ["المادة", "الوحدة", "سعر الوحدة (د)", "المصدر"], body, "أسعار الوحدات")
    return table_export.respond(book, format, "unit-prices")


# ---------------------------------------------------------------- the field app


async def _crew_vehicle(session: AsyncSession, principal: Principal, resource_id: uuid.UUID | None) -> tuple[
    Resource, Shift | None
]:  # fmt: skip
    shift = await crew.open_shift(session, principal)
    wanted = resource_id or (shift.resource_id if shift is not None else None)
    if wanted is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_shift")
    row = (
        await session.execute(
            select(Resource, Unit).join(Unit, Unit.id == Resource.unit_id).where(Resource.id == wanted)
        )
    ).first()
    if row is None or row[1].gouvernorat_code != crew.gouvernorat_of(principal):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "vehicle_not_found")
    return row[0], shift if shift is not None and shift.resource_id == wanted else None


async def _crew_out(session: AsyncSession, principal: Principal, r: Resource, shift: Shift | None) -> CrewKitOut:
    [vk] = await svc.vehicle_kits(session, [r])
    known = await svc.items(session)
    on = svc.today()
    keys = [i.item for i in vk.items]
    lent = await features.as_for(principal, "field_kit.edit")
    return CrewKitOut(
        vehicle_id=r.id, label=r.label, state=vk.state, items=[_item_out(i, on) for i in vk.items],
        names={k: known[k].name for k in keys if k in known}, units={k: known[k].unit for k in keys if k in known},
        expires={k: known[k].expires for k in keys if k in known},
        from_record=[k for k in keys if k in known and known[k].record_key is not None],
        check=shift.kit_check if shift is not None else None,
        can_manage=lent is not None and shift is not None and shift.resource_id == r.id,
    )  # fmt: skip


async def _crew_open(principal: Principal) -> None:
    await _open(principal)
    await _open(principal, "field_kit")


@crew_router.get("", response_model=CrewKitOut)
async def crew_kit(
    principal: Leader, session: Session, resource_id: Annotated[uuid.UUID | None, Query()] = None
) -> CrewKitOut:
    """The kit of the vehicle the leader is about to take (``resource_id``) or holds on the open shift."""
    await _crew_open(principal)
    async with as_system(session):
        r, shift = await _crew_vehicle(session, principal, resource_id)
        return await _crew_out(session, principal, r, shift)


@crew_router.post("/check", response_model=CrewKitOut)
async def crew_check(principal: Leader, session: Session, body: CheckIn) -> CrewKitOut:
    """The leader's check at the start of the shift: as shown, or different with what was found."""
    await _crew_open(principal)
    if body.check == "different" and not (body.note or "").strip():
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "note_required")
    async with as_system(session):
        r, shift = await _crew_vehicle(session, principal, None)
        assert shift is not None
        shift.kit_check, shift.kit_note, shift.kit_checked_at = body.check, body.note, datetime.now(UTC)
        await svc.check(session, r, _actor(principal), shift.id, body.check, body.note)
        await session.flush()
        out = await _crew_out(session, principal, r, shift)
    await session.commit()
    return out


async def _crew_manage(session: AsyncSession, principal: Principal, key: str) -> tuple[Resource, Shift]:
    await _crew_open(principal)
    if await features.as_for(principal, key) is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, features.FEATURE_HIDDEN)
    r, shift = await _crew_vehicle(session, principal, None)
    if shift is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_shift")
    return r, shift


async def _crew_lot(session: AsyncSession, r: Resource, lot_id: uuid.UUID) -> KitLot:
    lot = await session.get(KitLot, lot_id, with_for_update=True)
    if lot is None or lot.vehicle_id != r.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "lot_not_found")
    return lot


@crew_router.post("/lots", response_model=CrewKitOut, status_code=status.HTTP_201_CREATED)
async def crew_add_lot(principal: Leader, session: Session, body: LotIn) -> CrewKitOut:
    """The leader records what is on board (Yamen 2026-11-16)."""
    async with as_system(session):
        r, shift = await _crew_manage(session, principal, "field_kit.add")
        await _check_item(session, r, body)
        await svc.add_lot(session, r, _actor(principal), body.item_key, body.qty, body.batch, body.expires_on,
                          body.note, kind="corrected")  # fmt: skip
        await session.flush()
        out = await _crew_out(session, principal, r, shift)
    await session.commit()
    return out


@crew_router.patch("/lots/{lot_id}", response_model=CrewKitOut)
async def crew_correct_lot(principal: Leader, session: Session, lot_id: uuid.UUID, body: LotPatch) -> CrewKitOut:
    async with as_system(session):
        r, shift = await _crew_manage(session, principal, "field_kit.edit")
        lot = await _crew_lot(session, r, lot_id)
        await svc.correct_lot(session, r, lot, _actor(principal), body.qty, body.reason)
        await session.flush()
        out = await _crew_out(session, principal, r, shift)
    await session.commit()
    return out


@crew_router.delete("/lots/{lot_id}", response_model=CrewKitOut)
async def crew_remove_lot(principal: Leader, session: Session, lot_id: uuid.UUID, body: ReasonIn) -> CrewKitOut:
    async with as_system(session):
        r, shift = await _crew_manage(session, principal, "field_kit.delete")
        lot = await _crew_lot(session, r, lot_id)
        await svc.remove_lot(session, r, lot, _actor(principal), body.reason)
        await session.flush()
        out = await _crew_out(session, principal, r, shift)
    await session.commit()
    return out
