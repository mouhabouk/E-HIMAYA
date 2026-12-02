"""The general inventory of what the units consumed, for analytical accounting (OS6, Yamen 2026-11-16: «جرد عام
لاحتساب الاستهلاكات بكل وحدة وتصدير جدول لاعتماده في المحاسبة التحليلية»).

For a period and a scope, by unit: the missions of its vehicles, the distance they travelled (odometer before and
after each mission), what the mission records used (water, foam, fuel ...), the kit items taken from the vehicles and
those the store put back. The same figures by mission, and an xlsx workbook with three sheets that the accounting
office takes as it is. Nothing is computed twice: the distance comes from the missions' odometers, the kit from
the kit's movements.

The fuel of each mission (Yamen 2026-11-30: «احتساب استهلاك المحروقات» in the analytical accounting): the litres the
mission record holds when the crew typed them (measured), else the distance of its odometers at the norm of the
vehicle's type (``tracking.kind_rule.fuel_l100``, L/100 km, set by the maintenance department); its cost is those
litres at the price of its vehicle's fuel, set by the maintenance department (``tracking.fuel_type``). A mission
with neither stays without fuel and is counted, never guessed. The same litres and cost add up by intervention and by
unit.
"""

import io
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.models import KitEvent, KitItem, RecordPrice
from app.modules.ops.models import Assignment, Incident, Resource, Unit
from app.modules.ops.record import CONSUMABLES
from app.modules.tracking.models import KindRule

#: The record's fields, in the order of the mission record, with their Arabic heading for the workbook.
RECORD_AR: dict[str, str] = {
    "water_m3": "ماء (م³)",
    "foam_l": "رغوة (ل)",
    "powder_kg": "بودرة (كغ)",
    "co2_kg": "ثاني أكسيد الكربون (كغ)",
    "extinguishers": "مطافئ (عدد)",
    "oxygen_l": "أكسجين (ل)",
    "fuel_l": "وقود (ل)",
    "sandbags": "أكياس رمل (عدد)",
    "absorbent_kg": "مادة ماصة (كغ)",
}
assert set(RECORD_AR) == set(CONSUMABLES)

#: Where the litres of a mission come from: typed in its record, or its distance at the norm of the vehicle's type.
FUEL_SOURCE_AR: dict[str, str] = {
    "kept": "معتمد (شهر الوقود مغلق)",
    "record": "مسجّل في التقرير",
    "norm": "مقدَّر بالمعيار",
}


@dataclass(slots=True, frozen=True)
class FuelRates:
    """The norms by vehicle type (L/100 km) and the price of a litre (dinars), set by the maintenance department."""

    norms: dict[str, float]
    price: float

    def of(self, kind: str, distance_km: int | None, typed_l: float | None) -> tuple[float | None, str | None]:
        """The litres of one mission and where they come from."""
        if typed_l:
            return round(typed_l, 1), "record"
        norm = self.norms.get(kind)
        if distance_km and distance_km > 0 and norm:
            return round(distance_km * norm / 100, 1), "norm"
        return None, None


async def fuel_rates(session: AsyncSession) -> FuelRates:
    """The norms, and the price of a litre of gasoil (each mission is costed at its vehicle's fuel, 0144)."""
    from app.modules.tracking import fleet

    norms = {k: float(v) for k, v in await session.execute(select(KindRule.kind, KindRule.fuel_l100)) if v is not None}
    return FuelRates(norms, float(fleet.price_of(fleet.DEFAULT_FUEL, await fleet.fuel_prices(session))))


@dataclass(slots=True, frozen=True)
class Prices:
    """The price of one unit of each consumable, set by the maintenance department (Yamen 2026-11-30: «إدخال سعر الوحدة
    من قسم الصيانة وهو للقراءة فقط بالنسبة للعون»). A kit item has its price; a record field no kit item answers to
    (water, for instance) has its own; a record field a kit item answers to is counted once, through the kit."""

    items: dict[str, float]
    records: dict[str, float]
    mapped: frozenset[str]

    def of(self, record: dict[str, float], kit: dict[str, int]) -> tuple[float, list[str]]:
        """The cost of what a mission used (without its fuel) and the keys used without a price."""
        cost, unpriced = 0.0, []
        for k, n in kit.items():
            p = self.items.get(k)
            if p is None:
                unpriced.append(k)
            else:
                cost += n * p
        for k, v in record.items():
            if k == "fuel_l" or k in self.mapped or not v:
                continue
            p = self.records.get(k)
            if p is None:
                unpriced.append(k)
            else:
                cost += v * p
        return round(cost, 3), sorted(unpriced)


async def prices(session: AsyncSession) -> Prices:
    items = list(await session.scalars(select(KitItem).where(KitItem.active.is_(True))))
    return Prices(
        {i.key: float(i.unit_price) for i in items if i.unit_price is not None},
        {r.key: float(r.unit_price) for r in await session.scalars(select(RecordPrice))},
        frozenset(i.record_key for i in items if i.record_key),
    )


@dataclass(slots=True)
class MissionLine:
    assignment_id: uuid.UUID
    at: datetime
    incident_category: str | None
    vehicle_id: uuid.UUID
    vehicle_label: str
    vehicle_kind: str
    incident_id: uuid.UUID
    incident_title: str | None
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    odo_start_km: int | None
    odo_end_km: int | None
    crew_count: int | None
    record: dict[str, float]
    kit: dict[str, int] = field(default_factory=dict)
    fuel_l: float | None = None
    fuel_source: str | None = None
    fuel_cost: float | None = None
    # The consumables at their unit prices (dinars), and the keys used without a price.
    consumables_cost: float = 0.0
    unpriced: list[str] = field(default_factory=list)

    @property
    def cost(self) -> float:
        """The estimated cost of the mission: its consumables and its fuel (dinars)."""
        return round(self.consumables_cost + (self.fuel_cost or 0), 3)

    @property
    def distance_km(self) -> int | None:
        a, b = self.odo_start_km, self.odo_end_km
        return b - a if a is not None and b is not None else None


@dataclass(slots=True)
class UnitLine:
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    vehicles: set[uuid.UUID] = field(default_factory=set)
    missions: int = 0
    distance_km: int = 0
    without_odometer: int = 0
    record: dict[str, float] = field(default_factory=dict)
    kit_used: dict[str, int] = field(default_factory=dict)
    kit_restocked: dict[str, int] = field(default_factory=dict)
    kit_gap: dict[str, int] = field(default_factory=dict)
    fuel_l: float = 0.0
    fuel_norm_l: float = 0.0
    fuel_cost: float = 0.0
    without_fuel: int = 0
    consumables_cost: float = 0.0
    unpriced: int = 0


@dataclass(slots=True)
class IncidentFuel:
    """The fuel of one intervention: the sum of its vehicles' missions."""

    incident_id: uuid.UUID
    title: str | None
    category: str | None
    at: datetime
    vehicles: int = 0
    distance_km: int = 0
    fuel_l: float = 0.0
    fuel_cost: float = 0.0
    without_fuel: int = 0
    consumables_cost: float = 0.0
    unpriced: int = 0

    @property
    def cost(self) -> float:
        """The estimated cost of the intervention (Yamen 2026-11-30): its consumables and its fuel, in dinars."""
        return round(self.consumables_cost + self.fuel_cost, 3)


@dataclass(slots=True)
class Inventory:
    start: datetime
    end: datetime
    units: list[UnitLine]
    missions: list[MissionLine]
    price: float = 0.0

    def incidents(self) -> list[IncidentFuel]:
        out: dict[uuid.UUID, IncidentFuel] = {}
        for m in self.missions:
            i = out.setdefault(m.incident_id, IncidentFuel(m.incident_id, m.incident_title, m.incident_category, m.at))
            i.at = min(i.at, m.at)
            i.vehicles += 1
            i.distance_km += m.distance_km or 0
            i.consumables_cost = round(i.consumables_cost + m.consumables_cost, 3)
            i.unpriced += 1 if m.unpriced else 0
            if m.fuel_l is None:
                i.without_fuel += 1
            else:
                i.fuel_l = round(i.fuel_l + m.fuel_l, 1)
                i.fuel_cost = round(i.fuel_cost + (m.fuel_cost or 0), 3)
        return sorted(out.values(), key=lambda i: i.at)


def _add(into: dict[str, Any], key: str, n: float) -> None:
    into[key] = into.get(key, 0) + n


async def gather(session: AsyncSession, code: int | None, start: datetime, end: datetime) -> Inventory:
    """The missions created in ``[start, end)`` and the kit movements of the same period, in ``code`` (None: all)."""
    from app.modules.tracking import fuel_month

    rates = await fuel_rates(session)
    # One fuel number (Yamen 2026-11-30): a closed fuel month gives each mission its share of the litres kept for the
    # vehicle; an open one, the litres typed in the record, else the km and hours at the norms (an estimate).
    fuels = await fuel_month.mission_fuel(session, code, start, end)
    q = (
        select(Assignment, Resource, Unit, Incident.category, Incident.title)
        .join(Resource, Resource.id == Assignment.resource_id)
        .join(Unit, Unit.id == Resource.unit_id)
        .join(Incident, Incident.id == Assignment.incident_id)
        .where(Assignment.created_at >= start, Assignment.created_at < end, Assignment.status != "cancelled")
        .order_by(Assignment.created_at)
    )
    if code is not None:
        q = q.where(Unit.gouvernorat_code == code)
    missions: list[MissionLine] = []
    units: dict[uuid.UUID, UnitLine] = {}

    def unit_of(u: Unit) -> UnitLine:
        return units.setdefault(u.id, UnitLine(u.id, u.name_ar, u.gouvernorat_code))

    by_assignment: dict[uuid.UUID, MissionLine] = {}
    for a, r, u, category, title in (await session.execute(q)).all():
        m = MissionLine(
            a.id, a.created_at, category, r.id, r.label, r.kind, a.incident_id, title, u.id, u.name_ar,
            u.gouvernorat_code, a.odo_start_km, a.odo_end_km, a.crew_count,
            {k: float(v) for k, v in (a.consumables or {}).items() if v},
        )  # fmt: skip
        f = fuels.get(a.id)
        if f is not None:
            m.fuel_l, m.fuel_source = f.litres, f.source
            m.fuel_cost = round(f.litres * f.price, 3)
        missions.append(m)
        by_assignment[a.id] = m
        line = unit_of(u)
        line.vehicles.add(r.id)
        line.missions += 1
        if m.distance_km is None:
            line.without_odometer += 1
        else:
            line.distance_km += m.distance_km
        for k, v in m.record.items():
            _add(line.record, k, v)
        if m.fuel_l is None:
            line.without_fuel += 1
        else:
            line.fuel_l = round(line.fuel_l + m.fuel_l, 1)
            line.fuel_cost = round(line.fuel_cost + (m.fuel_cost or 0), 3)
            if m.fuel_source == "norm":
                line.fuel_norm_l = round(line.fuel_norm_l + m.fuel_l, 1)
    eq = (
        select(KitEvent, Resource, Unit)
        .join(Resource, Resource.id == KitEvent.vehicle_id)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(
            KitEvent.kind.in_(("consumed", "restocked")),
            KitEvent.created_at >= start,
            KitEvent.created_at < end,
            KitEvent.item_key.is_not(None),
        )
    )
    if code is not None:
        eq = eq.where(Unit.gouvernorat_code == code)
    for e, _r, u in (await session.execute(eq)).all():
        assert e.item_key is not None
        line = unit_of(u)
        if e.kind == "restocked":
            _add(line.kit_restocked, e.item_key, e.qty)
            continue
        # A consumption is a negative movement plus the part no lot covered (the gap): both left the vehicle's needs.
        used = e.gap - e.qty
        _add(line.kit_used, e.item_key, used)
        if e.gap:
            _add(line.kit_gap, e.item_key, e.gap)
        m_ = by_assignment.get(e.assignment_id) if e.assignment_id is not None else None
        if m_ is not None:
            _add(m_.kit, e.item_key, used)
    price_list = await prices(session)
    for m in missions:
        m.kit = {k: v for k, v in m.kit.items() if v}
        m.consumables_cost, m.unpriced = price_list.of(m.record, m.kit)
        line = units[m.unit_id]
        line.consumables_cost = round(line.consumables_cost + m.consumables_cost, 3)
        line.unpriced += 1 if m.unpriced else 0
    for line in units.values():
        line.kit_used = {k: v for k, v in line.kit_used.items() if v}
        line.kit_gap = {k: v for k, v in line.kit_gap.items() if v}
    ordered = sorted(units.values(), key=lambda x: (x.gouvernorat_code, x.unit_name))
    return Inventory(start, end, ordered, missions, rates.price)


def render_xlsx(
    inv: Inventory,
    item_names: dict[str, str],
    gouvernorat_names: dict[int, str],
    period: str,
    extra: Sequence[tuple[str, list[str], list[list[object]]]] = (),
    fuel: bool = True,
    costs: bool = True,
) -> bytes:
    """Three sheets, right to left, numbers as numbers: by unit, by mission, and the kit items by unit; the fuel by
    intervention (unless ``fuel`` is withheld); then the ``extra`` sheets (OS11 package B: the fuel by refuel and the
    costs by vehicle)."""
    from openpyxl import Workbook
    from openpyxl.styles import Font, PatternFill

    bold = Font(bold=True)
    grey = PatternFill("solid", fgColor="EEEEEE")
    kit_keys = sorted(
        {k for u in inv.units for k in (*u.kit_used, *u.kit_restocked)}, key=lambda k: item_names.get(k, k)
    )

    def sheet(title: str, head: list[str], rows: list[list[object]], first: bool = False) -> None:
        ws = wb.active if first else wb.create_sheet()
        assert ws is not None
        ws.title = title
        ws.sheet_view.rightToLeft = True
        ws.append([f"ء-حماية · الجرد العام للاستهلاك · {period}"])
        ws.append(head)
        for cell in ws[2]:
            cell.font, cell.fill = bold, grey
        for row in rows:
            ws.append(row)
        ws.freeze_panes = "A3"
        ws.auto_filter.ref = f"A2:{ws.cell(2, len(head)).column_letter}{ws.max_row}"
        for i in range(1, len(head) + 1):
            ws.column_dimensions[ws.cell(2, i).column_letter].width = 16

    wb = Workbook()
    gname = gouvernorat_names.get
    # The fuel columns, unless the system administrator withholds the fuel of the missions (``consumables.fuel``).
    price = "بسعر وقود كل وسيلة"
    u_head = ["وقود التدخلات (ل)", "منه مقدَّر بالمعيار (ل)", f"كلفة الوقود (د، {price})", "مهمات دون وقود"]
    m_head = ["وقود المهمة (ل)", "مصدر الوقود", "كلفة الوقود (د)"]

    def u_fuel(u: UnitLine) -> list[object]:
        return [u.fuel_l, u.fuel_norm_l, u.fuel_cost, u.without_fuel] if fuel else []

    def m_fuel(m: MissionLine) -> list[object]:
        return [m.fuel_l, FUEL_SOURCE_AR.get(m.fuel_source or "", ""), m.fuel_cost] if fuel else []

    # The consumables at their unit prices and the estimated cost (Yamen 2026-11-30), unless withheld
    # («consumables.prices»).
    c_head = ["كلفة المستهلكات (د)", "الكلفة التقديرية (د)", "دون سعر"] if costs else []

    def u_cost(u: UnitLine) -> list[object]:
        if not costs:
            return []
        return [u.consumables_cost, round(u.consumables_cost + (u.fuel_cost if fuel else 0), 3), u.unpriced]

    def m_cost(m: MissionLine) -> list[object]:
        total = round(m.consumables_cost + ((m.fuel_cost or 0) if fuel else 0), 3)
        return [m.consumables_cost, total, "، ".join(m.unpriced)] if costs else []

    sheet(
        "حسب الوحدة",
        ["الولاية", "الوحدة", "الوسائل", "المهمات", "المسافة المقطوعة (كم)", "مهمات دون عداد",
         *RECORD_AR.values(), *(u_head if fuel else []), *c_head,
         *(f"{item_names.get(k, k)} (مستهلك)" for k in kit_keys),
         *(f"{item_names.get(k, k)} (مزوّد)" for k in kit_keys)],
        [
            [gname(u.gouvernorat_code, str(u.gouvernorat_code)), u.unit_name, len(u.vehicles), u.missions,
             u.distance_km, u.without_odometer, *(u.record.get(k, 0) for k in RECORD_AR), *u_fuel(u), *u_cost(u),
             *(u.kit_used.get(k, 0) for k in kit_keys), *(u.kit_restocked.get(k, 0) for k in kit_keys)]
            for u in inv.units
        ],
        first=True,
    )  # fmt: skip
    sheet(
        "حسب المهمة",
        ["التاريخ (UTC)", "نوع التدخل", "الوسيلة", "الوحدة", "العداد قبل", "العداد بعد", "المسافة (كم)", "الطاقم",
         *RECORD_AR.values(), *(m_head if fuel else []), *c_head, "مستهلكات المحتوى", "معرّف المهمة"],
        [
            [m.at.strftime("%Y-%m-%d %H:%M"), m.incident_category or "", m.vehicle_label, m.unit_name, m.odo_start_km,
             m.odo_end_km, m.distance_km, m.crew_count, *(m.record.get(k, 0) for k in RECORD_AR), *m_fuel(m),
             *m_cost(m),
             "، ".join(f"{item_names.get(k, k)} {v}" for k, v in sorted(m.kit.items())), str(m.assignment_id)]
            for m in inv.missions
        ],
    )  # fmt: skip
    sheet(
        "المحتوى حسب الوحدة",
        ["الولاية", "الوحدة", "البند", "المستهلك", "منه غير مغطى", "المزوّد"],
        [
            [gname(u.gouvernorat_code, str(u.gouvernorat_code)), u.unit_name, item_names.get(k, k),
             u.kit_used.get(k, 0), u.kit_gap.get(k, 0), u.kit_restocked.get(k, 0)]
            for u in inv.units for k in sorted({*u.kit_used, *u.kit_restocked}, key=lambda k: item_names.get(k, k))
        ],
    )  # fmt: skip
    if fuel:
        sheet(
            "الوقود حسب التدخل",
            ["التاريخ (UTC)", "التدخل", "نوع التدخل", "الوسائل", "المسافة (كم)", "الوقود (ل)",
             f"كلفة الوقود (د، {price})", "وسائل دون وقود",
             *(["كلفة المستهلكات (د)", "الكلفة التقديرية للتدخل (د)"] if costs else []), "معرّف التدخل"],
            [
                [i.at.strftime("%Y-%m-%d %H:%M"), i.title or "", i.category or "", i.vehicles, i.distance_km,
                 i.fuel_l, i.fuel_cost, i.without_fuel, *([i.consumables_cost, i.cost] if costs else []),
                 str(i.incident_id)]
                for i in inv.incidents()
            ],
        )  # fmt: skip
    for title, head, rows in extra:
        sheet(title, head, rows)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
