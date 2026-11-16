"""The rules of a vehicle's consumables (OS6, docs/phase-os6/design-os6.md §2). Pure functions, no database.

* an item of a vehicle type's standard kit has a minimum and a full quantity, and may be essential;
* the lots on a vehicle carry a quantity, a batch and an expiry date; an expired lot no longer counts;
* an item is ``ok``, ``expiring`` (a lot ends within the warning window, or an expired lot is still on board) or
  ``short`` (fewer usable than the minimum); the vehicle is ``complete``, ``short`` or ``essential_short``;
* a mission's record, in record units (litres of foam, kg of powder ...), becomes kit units rounded up (an opened
  jerrycan is used); it is taken from the usable lot that expires first, and what no lot covers is a gap, never a
  negative stock.

Nothing here stops a vehicle: the state is a signal for the room and the store.
"""

import math
from collections.abc import Iterable, Mapping, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from typing import Literal

ItemState = Literal["ok", "expiring", "short"]
KitState = Literal["complete", "short", "essential_short"]
DEFAULT_WARN_DAYS = 30


@dataclass(frozen=True, slots=True)
class Standard:
    item: str
    min_qty: int
    full_qty: int
    essential: bool = False


@dataclass(slots=True)
class LotView:
    id: object
    item: str
    qty: int
    batch: str | None = None
    expires_on: date | None = None


@dataclass(slots=True)
class ItemView:
    item: str
    min_qty: int
    full_qty: int
    essential: bool
    qty: int
    expired: int
    state: ItemState
    next_expiry: date | None
    lots: list[LotView] = field(default_factory=list)


def usable(lot: LotView, on: date) -> bool:
    return lot.expires_on is None or lot.expires_on >= on


def _order(lot: LotView) -> tuple[date, str]:
    return (lot.expires_on or date.max, str(lot.id))


def item_view(std: Standard, lots: Iterable[LotView], on: date, warn_days: int = DEFAULT_WARN_DAYS) -> ItemView:
    mine = sorted((x for x in lots if x.item == std.item and x.qty > 0), key=_order)
    qty = sum(x.qty for x in mine if usable(x, on))
    expired = sum(x.qty for x in mine if not usable(x, on))
    edge = on + timedelta(days=warn_days)
    soon = any(usable(x, on) and x.expires_on is not None and x.expires_on <= edge for x in mine)
    state: ItemState = "short" if qty < std.min_qty else "expiring" if soon or expired else "ok"
    nxt = next((x.expires_on for x in mine if usable(x, on) and x.expires_on is not None), None)
    return ItemView(std.item, std.min_qty, std.full_qty, std.essential, qty, expired, state, nxt, mine)


def kit_state(items: Sequence[ItemView]) -> KitState:
    short = [i for i in items if i.state == "short"]
    if any(i.essential for i in short):
        return "essential_short"
    return "short" if short else "complete"


def to_kit_units(record: Mapping[str, float], items: Mapping[str, tuple[str | None, float]]) -> dict[str, int]:
    """The record's amounts as kit units: ``items`` maps an item to its record field and its record units per item."""
    out: dict[str, int] = {}
    for key, (record_key, per_unit) in items.items():
        if record_key is not None and record.get(record_key):
            out[key] = math.ceil(round(float(record[record_key]) / per_unit, 6))
    return out


@dataclass(frozen=True, slots=True)
class Take:
    lot_id: object
    qty: int


def take(lots: Iterable[LotView], item: str, need: int, on: date) -> tuple[list[Take], int]:
    """What to take for ``need`` units of ``item``: from the usable lot expiring first; the rest is the gap."""
    out: list[Take] = []
    for lot in sorted((x for x in lots if x.item == item and x.qty > 0 and usable(x, on)), key=_order):
        if need <= 0:
            break
        n = min(need, lot.qty)
        out.append(Take(lot.id, n))
        need -= n
    return out, max(need, 0)


def restock_needs(items: Sequence[ItemView]) -> dict[str, int]:
    """What brings every item under its minimum back to its full quantity."""
    return {i.item: i.full_qty - i.qty for i in items if i.qty < i.min_qty}
