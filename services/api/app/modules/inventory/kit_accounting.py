"""The general inventory of what the units consumed, for analytical accounting (OS6, Yamen 2026-11-16: «جرد عام
لاحتساب الاستهلاكات بكل وحدة وتصدير جدول لاعتماده في المحاسبة التحليلية»).

For a period and a scope, by unit: the missions of its vehicles, the distance they travelled (odometer before and
after each mission), what the mission records used (water, foam, fuel ...), the kit items taken from the vehicles and
those the store put back. The same figures by mission, and an xlsx workbook with three sheets that the accounting
office takes as it is. Nothing is computed twice: the distance comes from the missions' odometers, the kit from
the kit's movements.
"""

import io
import uuid
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.inventory.models import KitEvent
from app.modules.ops.models import Assignment, Incident, Resource, Unit
from app.modules.ops.record import CONSUMABLES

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


@dataclass(slots=True)
class MissionLine:
    assignment_id: uuid.UUID
    at: datetime
    incident_category: str | None
    vehicle_id: uuid.UUID
    vehicle_label: str
    unit_id: uuid.UUID
    unit_name: str
    gouvernorat_code: int
    odo_start_km: int | None
    odo_end_km: int | None
    crew_count: int | None
    record: dict[str, float]
    kit: dict[str, int] = field(default_factory=dict)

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


@dataclass(slots=True)
class Inventory:
    start: datetime
    end: datetime
    units: list[UnitLine]
    missions: list[MissionLine]


def _add(into: dict[str, Any], key: str, n: float) -> None:
    into[key] = into.get(key, 0) + n


async def gather(session: AsyncSession, code: int | None, start: datetime, end: datetime) -> Inventory:
    """The missions created in ``[start, end)`` and the kit movements of the same period, in ``code`` (None: all)."""
    q = (
        select(Assignment, Resource, Unit, Incident.category)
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
    for a, r, u, category in (await session.execute(q)).all():
        m = MissionLine(
            a.id, a.created_at, category, r.id, r.label, u.id, u.name_ar, u.gouvernorat_code, a.odo_start_km,
            a.odo_end_km, a.crew_count, {k: float(v) for k, v in (a.consumables or {}).items() if v},
        )  # fmt: skip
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
    for m in missions:
        m.kit = {k: v for k, v in m.kit.items() if v}
    for line in units.values():
        line.kit_used = {k: v for k, v in line.kit_used.items() if v}
        line.kit_gap = {k: v for k, v in line.kit_gap.items() if v}
    ordered = sorted(units.values(), key=lambda x: (x.gouvernorat_code, x.unit_name))
    return Inventory(start, end, ordered, missions)


def render_xlsx(
    inv: Inventory,
    item_names: dict[str, str],
    gouvernorat_names: dict[int, str],
    period: str,
    extra: Sequence[tuple[str, list[str], list[list[object]]]] = (),
) -> bytes:
    """Three sheets, right to left, numbers as numbers: by unit, by mission, and the kit items by unit; then the
    ``extra`` sheets (OS11 package B: the fuel by refuel and the costs by vehicle)."""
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
    sheet(
        "حسب الوحدة",
        ["الولاية", "الوحدة", "الوسائل", "المهمات", "المسافة المقطوعة (كم)", "مهمات دون عداد",
         *RECORD_AR.values(), *(f"{item_names.get(k, k)} (مستهلك)" for k in kit_keys),
         *(f"{item_names.get(k, k)} (مزوّد)" for k in kit_keys)],
        [
            [gname(u.gouvernorat_code, str(u.gouvernorat_code)), u.unit_name, len(u.vehicles), u.missions,
             u.distance_km, u.without_odometer, *(u.record.get(k, 0) for k in RECORD_AR),
             *(u.kit_used.get(k, 0) for k in kit_keys), *(u.kit_restocked.get(k, 0) for k in kit_keys)]
            for u in inv.units
        ],
        first=True,
    )  # fmt: skip
    sheet(
        "حسب المهمة",
        ["التاريخ (UTC)", "نوع التدخل", "الوسيلة", "الوحدة", "العداد قبل", "العداد بعد", "المسافة (كم)", "الطاقم",
         *RECORD_AR.values(), "مستهلكات المحتوى", "معرّف المهمة"],
        [
            [m.at.strftime("%Y-%m-%d %H:%M"), m.incident_category or "", m.vehicle_label, m.unit_name, m.odo_start_km,
             m.odo_end_km, m.distance_km, m.crew_count, *(m.record.get(k, 0) for k in RECORD_AR),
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
    for title, head, rows in extra:
        sheet(title, head, rows)
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
