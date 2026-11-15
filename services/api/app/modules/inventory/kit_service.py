"""A vehicle's consumables in the database (OS6, docs/phase-os6/design-os6.md §3).

The state of a vehicle's kit, the movements (consumed on a mission, restocked or added, withdrawn, corrected, checked
at the start of a shift) and the one open restock request per vehicle under its minimum. Every movement is a row of
``inv.kit_event``; the mission's consumption is applied by difference, so a correction of the record never takes twice.

The system administrator hides the whole idea from the permissions page (feature ``consumables``): hidden for
everyone, the mission records take nothing from the vehicles and nothing is computed.
"""

import uuid
from collections import defaultdict
from collections.abc import Iterable, Mapping
from dataclasses import dataclass
from datetime import UTC, date, datetime, timedelta
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.modules.features import registry
from app.modules.features import service as features
from app.modules.inventory import kit
from app.modules.inventory.models import KitEvent, KitItem, KitLot, KitStandard, RestockRequest
from app.modules.ops.models import Assignment, Incident, Resource, Unit
from app.modules.settings import service as settings_service

FEATURE = "consumables"
TUNIS = timedelta(hours=1)
SOURCES_KEPT = 12


def today(now: datetime | None = None) -> date:
    return ((now or datetime.now(UTC)).astimezone(UTC) + TUNIS).date()


async def hidden_for_everyone(now: datetime | None = None) -> bool:
    """The administrator hid the idea for everyone (a rule «hide» or «suspend» on the feature, its page or system)."""
    keys = {f.key for f in registry.get().chain(FEATURE)}
    at = now or datetime.now(UTC)
    return any(
        r.feature_key in keys
        and r.effect in ("hide", "suspend")
        and r.target_kind == "everyone"
        and r.gouvernorat_code is None
        and r.active(at)
        for r in await features.rules_in_force()
    )


async def warn_days(session: AsyncSession) -> int:
    return await settings_service.threshold(session, "fleet.kit_warn_days")


async def items(session: AsyncSession) -> dict[str, KitItem]:
    rows = (await session.execute(select(KitItem).order_by(KitItem.position, KitItem.key))).scalars()
    return {r.key: r for r in rows}


async def standards(session: AsyncSession, categories: Iterable[str] | None = None) -> dict[str, list[kit.Standard]]:
    q = select(KitStandard).order_by(KitStandard.category_key, KitStandard.position, KitStandard.item_key)
    if categories is not None:
        q = q.where(KitStandard.category_key.in_(list(categories)))
    out: dict[str, list[kit.Standard]] = defaultdict(list)
    for r in (await session.execute(q)).scalars():
        out[r.category_key].append(kit.Standard(r.item_key, r.min_qty, r.full_qty, r.essential))
    return dict(out)


def _lot_view(lot: KitLot) -> kit.LotView:
    return kit.LotView(lot.id, lot.item_key, lot.qty, lot.batch, lot.expires_on)


async def lots_of(session: AsyncSession, vehicle_ids: list[uuid.UUID]) -> dict[uuid.UUID, list[KitLot]]:
    out: dict[uuid.UUID, list[KitLot]] = defaultdict(list)
    if not vehicle_ids:
        return out
    q = select(KitLot).where(KitLot.vehicle_id.in_(vehicle_ids), KitLot.qty > 0)
    for lot in (await session.execute(q.order_by(KitLot.expires_on.nulls_last(), KitLot.created_at))).scalars():
        out[lot.vehicle_id].append(lot)
    return out


@dataclass(slots=True)
class VehicleKit:
    vehicle_id: uuid.UUID
    category_key: str | None
    state: kit.KitState | None
    items: list[kit.ItemView]

    @property
    def short(self) -> int:
        return sum(i.state == "short" for i in self.items)

    @property
    def expiring(self) -> int:
        return sum(i.state == "expiring" for i in self.items)


def view(
    vehicle_id: uuid.UUID, category_key: str | None, stds: Mapping[str, list[kit.Standard]], lots: list[KitLot],
    on: date, warn: int,
) -> VehicleKit:  # fmt: skip
    """A vehicle without a standard for its type has no kit state (no column, no error)."""
    std = stds.get(category_key or "")
    if not std:
        return VehicleKit(vehicle_id, category_key, None, [])
    views = [_lot_view(x) for x in lots]
    shown = [kit.item_view(s, views, on, warn) for s in std]
    return VehicleKit(vehicle_id, category_key, kit.kit_state(shown), shown)


async def vehicle_kits(
    session: AsyncSession, vehicles: list[Resource], now: datetime | None = None
) -> list[VehicleKit]:
    on, warn = today(now), await warn_days(session)
    stds = await standards(session, {v.category_key for v in vehicles if v.category_key})
    lots = await lots_of(session, [v.id for v in vehicles])
    return [view(v.id, v.category_key, stds, lots.get(v.id, []), on, warn) for v in vehicles]


# ---------------------------------------------------------------- movements


@dataclass(frozen=True, slots=True)
class Actor:
    id: str
    name: str | None


async def _gouvernorat(session: AsyncSession, r: Resource) -> int:
    unit = await session.get(Unit, r.unit_id)
    assert unit is not None
    return unit.gouvernorat_code


def _event(session: AsyncSession, r: Resource, gouvernorat: int, actor: Actor, kind: str, **values: Any) -> KitEvent:
    e = KitEvent(
        vehicle_id=r.id, gouvernorat_code=gouvernorat, kind=kind, created_by=actor.id, created_by_name=actor.name,
        **values,
    )  # fmt: skip
    session.add(e)
    return e


async def refresh_request(
    session: AsyncSession, r: Resource, gouvernorat: int, actor: Actor, source: dict[str, Any] | None = None
) -> RestockRequest | None:
    """Open, update or close the vehicle's restock request after a movement."""
    await session.flush()
    [vk] = await vehicle_kits(session, [r])
    needs = kit.restock_needs(vk.items)
    current = (
        await session.execute(
            select(RestockRequest).where(RestockRequest.vehicle_id == r.id, RestockRequest.status == "open")
        )
    ).scalar_one_or_none()
    essential = any(i.essential and i.state == "short" for i in vk.items)
    if not needs:
        if current is not None:
            current.status, current.closed_at, current.closed_by_name = "closed", datetime.now(UTC), actor.name
            current.items = {}
        return current
    if current is None:
        current = RestockRequest(vehicle_id=r.id, gouvernorat_code=gouvernorat, items={}, sources=[])
        session.add(current)
    current.items = needs
    current.essential = essential
    if source is not None:
        current.sources = [*list(current.sources or []), source][-SOURCES_KEPT:]
    return current


async def _usable_lots(session: AsyncSession, vehicle_id: uuid.UUID, item: str) -> list[KitLot]:
    q = select(KitLot).where(KitLot.vehicle_id == vehicle_id, KitLot.item_key == item, KitLot.qty > 0)
    return list((await session.execute(q.with_for_update())).scalars())


async def take(
    session: AsyncSession, r: Resource, gouvernorat: int, actor: Actor, item: str, need: int, **event: Any
) -> int:
    """Take ``need`` units from the usable lot expiring first; returns the gap no lot covered."""
    lots = await _usable_lots(session, r.id, item)
    by_id = {x.id: x for x in lots}
    taken, gap = kit.take([_lot_view(x) for x in lots], item, need, today())
    for t in taken:
        lot = by_id[t.lot_id]  # type: ignore[index]
        lot.qty -= t.qty
        lot.updated_at = datetime.now(UTC)
        _event(session, r, gouvernorat, actor, "consumed", item_key=item, qty=-t.qty, batch=lot.batch,
               expires_on=lot.expires_on, **event)  # fmt: skip
    if gap:
        _event(session, r, gouvernorat, actor, "consumed", item_key=item, qty=0, gap=gap, **event)
    return gap


async def give_back(
    session: AsyncSession, r: Resource, gouvernorat: int, actor: Actor, item: str, back: int, gap_open: int,
    **event: Any,
) -> None:  # fmt: skip
    """A corrected record took too much: cancel the gap first, then put the rest back on the latest lot."""
    cancel = min(back, gap_open)
    if cancel:
        _event(session, r, gouvernorat, actor, "consumed", item_key=item, qty=0, gap=-cancel, **event)
    rest = back - cancel
    if rest <= 0:
        return
    lots = await _usable_lots(session, r.id, item)
    lots += list(
        (
            await session.execute(
                select(KitLot).where(KitLot.vehicle_id == r.id, KitLot.item_key == item, KitLot.qty == 0)
            )
        ).scalars()
    )
    target = max(lots, key=lambda x: (x.expires_on or date.max, x.created_at), default=None)
    if target is None:
        target = KitLot(vehicle_id=r.id, gouvernorat_code=gouvernorat, item_key=item, qty=0, created_by=actor.id)
        session.add(target)
    target.qty += rest
    target.updated_at = datetime.now(UTC)
    _event(session, r, gouvernorat, actor, "consumed", item_key=item, qty=rest, batch=target.batch,
           expires_on=target.expires_on, **event)  # fmt: skip


async def sync_mission(session: AsyncSession, assignment: Assignment, actor: Actor) -> None:
    """Bring what the vehicle gave to this mission in line with its record (by difference, never twice)."""
    if assignment.resource_id is None or await hidden_for_everyone():
        return
    async with as_system(session):
        r = await session.get(Resource, assignment.resource_id)
        if r is None or not r.category_key:
            return
        std = (await standards(session, [r.category_key])).get(r.category_key, [])
        if not std:
            return
        known = await items(session)
        mine = {s.item for s in std}
        wanted = kit.to_kit_units(
            assignment.consumables or {},
            {k: (known[k].record_key, known[k].per_unit) for k in mine if k in known},
        )
        for key, qty in (assignment.kit_used or {}).items():
            if key in mine and int(qty) > 0:
                wanted[key] = wanted.get(key, 0) + int(qty)
        rows = (
            await session.execute(
                select(KitEvent.item_key, func.sum(KitEvent.qty), func.sum(KitEvent.gap))
                .where(KitEvent.assignment_id == assignment.id, KitEvent.kind == "consumed")
                .group_by(KitEvent.item_key)
            )
        ).all()
        done = {k: (-int(q or 0) + int(g or 0), int(g or 0)) for k, q, g in rows if k is not None}
        incident = await session.get(Incident, assignment.incident_id)
        event = {"assignment_id": assignment.id, "incident_category": incident.category if incident else None}
        gouvernorat = await _gouvernorat(session, r)
        changed = False
        for key in sorted(set(wanted) | set(done)):
            diff = wanted.get(key, 0) - done.get(key, (0, 0))[0]
            if diff > 0:
                await take(session, r, gouvernorat, actor, key, diff, **event)
            elif diff < 0:
                await give_back(session, r, gouvernorat, actor, key, -diff, done[key][1], **event)
            changed = changed or diff != 0
        if changed:
            await refresh_request(
                session, r, gouvernorat, actor,
                {"kind": "mission", "assignment_id": str(assignment.id), "at": datetime.now(UTC).isoformat()},
            )  # fmt: skip


async def add_lot(
    session: AsyncSession, r: Resource, actor: Actor, item: str, qty: int, batch: str | None, expires_on: date | None,
    note: str | None, kind: str = "restocked",
) -> KitLot:  # fmt: skip
    gouvernorat = await _gouvernorat(session, r)
    lot = KitLot(vehicle_id=r.id, gouvernorat_code=gouvernorat, item_key=item, qty=qty, batch=batch,
                 expires_on=expires_on, created_by=actor.id)  # fmt: skip
    session.add(lot)
    _event(session, r, gouvernorat, actor, kind, item_key=item, qty=qty, batch=batch, expires_on=expires_on,
           reason=note)  # fmt: skip
    await refresh_request(session, r, gouvernorat, actor, {"kind": kind, "at": datetime.now(UTC).isoformat()})
    return lot


async def correct_lot(session: AsyncSession, r: Resource, lot: KitLot, actor: Actor, qty: int, reason: str) -> None:
    gouvernorat = await _gouvernorat(session, r)
    delta = qty - lot.qty
    lot.qty, lot.updated_at = qty, datetime.now(UTC)
    _event(session, r, gouvernorat, actor, "corrected", item_key=lot.item_key, qty=delta, batch=lot.batch,
           expires_on=lot.expires_on, reason=reason)  # fmt: skip
    await refresh_request(session, r, gouvernorat, actor, {"kind": "corrected", "at": datetime.now(UTC).isoformat()})


async def remove_lot(session: AsyncSession, r: Resource, lot: KitLot, actor: Actor, reason: str) -> None:
    gouvernorat = await _gouvernorat(session, r)
    _event(session, r, gouvernorat, actor, "withdrawn", item_key=lot.item_key, qty=-lot.qty, batch=lot.batch,
           expires_on=lot.expires_on, reason=reason)  # fmt: skip
    await session.delete(lot)
    await refresh_request(session, r, gouvernorat, actor, {"kind": "withdrawn", "at": datetime.now(UTC).isoformat()})


async def check(
    session: AsyncSession, r: Resource, actor: Actor, shift_id: uuid.UUID | None, answer: str, note: str | None
) -> None:
    gouvernorat = await _gouvernorat(session, r)
    _event(session, r, gouvernorat, actor, "checked", shift_id=shift_id, reason=note, details={"check": answer})
