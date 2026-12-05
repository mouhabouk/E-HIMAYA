"""The official fuel report of a month (Yamen 2026-11-30, «تقرير استهلاك غازوال 50 مارس.xlsx»): the paper the
directorate signs and sends each month, for one kind of fuel, built from the fuel month instead of being typed again.

Its three parts, as on the workbook the directorate kept by hand:

* the head: the Republic, the Ministry and the Office, the period, the unit, the kind of fuel ticked, the report's
  number; the budget (the carry-over, the allocation delivered, the extra, their total, what was consumed, what
  remains, the Agilis balance and the gap);
* «جدول استهلاك المحروقات»: each vehicle of that fuel by its unit («مكان التعيين»), with its refuels in litres and in
  dinars, its tank at the start and at the end of the month, its consumption, its odometer at the start and at the
  end, the km run, the working hours, the consumption ratio and the number of interventions; a vehicle out of service
  shows why across its row; each unit has its subtotal, then the general total. The ratio counts 50 km for each hour
  of work (the note of the workbook): litres ÷ (km + 50 × hours);
* «الوصولات»: the refuels of each vehicle day by day, in dinars, with the month's total of each.

The notes (the missions outside, the vehicles of others refuelled with the card) and the four signatures are typed on
the month and kept with it; the signatures are carried to the next month. The report is a printed document: PDF and
Excel (the export rule keeps a printed document as it is).
"""

import html
import uuid
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import print_footer
from app.core.security import Principal
from app.modules.geo.models import Gouvernorat
from app.modules.tracking import fleet
from app.modules.tracking import fuel_month as fm
from app.modules.tracking.models import FuelMonth, Voucher

#: Each hour of work counts as this many km in the consumption ratio (the note of the directorate's workbook).
KM_PER_HOUR = 50
#: The four signatures of the workbook, by default.
SIGNATORIES = ("رئيس مكتب المحروقات", "رئيس قسم التجهيز", "رئيس مصلحة الشؤون الإدارية والمالية", "المدير الجهوي")
KIND_AR = {
    "fire_engine": "شاحنة إطفاء",
    "water_tanker": "صهريج ماء",
    "ambulance": "سيارة إسعاف",
    "rescue": "عربة إنقاذ",
    "heavy_equipment": "آلية ثقيلة",
    "drone": "طائرة مسيّرة",
    "command_vehicle": "سيارة قيادية",
    "boat": "زورق",
    "water_bomber": "طائرة إطفاء",
    "helicopter": "مروحية",
}
MONTH_AR = ["جانفي", "فيفري", "مارس", "أفريل", "ماي", "جوان", "جويلية", "أوت", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر"]


def ratio(litres: float | None, km: int | None, hours: float | None) -> float | None:
    """Litres per km, an hour of work counting as ``KM_PER_HOUR`` km (shown as a percentage)."""
    distance = (km or 0) + KM_PER_HOUR * (hours or 0)
    if litres is None or distance <= 0:
        return None
    return round(litres / distance, 4)


@dataclass(slots=True)
class Row:
    resource_id: uuid.UUID
    kind: str
    code: str | None
    label: str
    refuel_l: float
    refuel_dt: float
    tank_start_l: float | None
    tank_end_l: float | None
    litres: float | None
    odo_start: int | None
    odo_end: int | None
    km: int | None
    hours: float | None
    ratio: float | None
    missions: int
    out_reason: str | None
    days: dict[int, float] = field(default_factory=dict)


@dataclass(slots=True)
class Group:
    unit_name: str
    rows: list[Row]

    @property
    def refuel_l(self) -> float:
        return round(sum(r.refuel_l for r in self.rows), 1)

    @property
    def refuel_dt(self) -> float:
        return round(sum(r.refuel_dt for r in self.rows), 3)


@dataclass(slots=True)
class Report:
    gouvernorat_code: int
    gouvernorat_name: str
    month: date
    fuel_type: str
    fuel_name: str
    fuels: list[tuple[str, str]]
    state: str
    number: str | None
    carry_in: float | None
    allocation: float
    extra: float
    consumed: float
    agilis_balance: float | None
    gap_reason: str | None
    groups: list[Group]
    notes: str | None
    signatories: list[dict[str, str]]
    days: int
    printed_at: datetime

    @property
    def total(self) -> float | None:
        return None if self.carry_in is None else round(self.carry_in + self.allocation + self.extra, 3)

    @property
    def remaining(self) -> float | None:
        t = self.total
        return None if t is None else round(t - self.consumed, 3)

    @property
    def agilis_gap(self) -> float | None:
        r = self.remaining
        return None if r is None or self.agilis_balance is None else round(r - self.agilis_balance, 3)

    @property
    def refuel_l(self) -> float:
        return round(sum(g.refuel_l for g in self.groups), 1)

    @property
    def refuel_dt(self) -> float:
        return round(sum(g.refuel_dt for g in self.groups), 3)

    @property
    def period(self) -> str:
        return f"{MONTH_AR[self.month.month - 1]} {self.month.year}"


async def _vouchers(
    session: AsyncSession, ids: list[uuid.UUID], m: date, fuel: str
) -> dict[uuid.UUID, dict[int, tuple[float, float]]]:
    """The used vouchers of that fuel, by vehicle and day of the month: (litres, dinars)."""
    out: dict[uuid.UUID, dict[int, tuple[float, float]]] = {}
    if not ids:
        return out
    rows = await session.execute(
        select(Voucher.resource_id, Voucher.used_on, func.sum(Voucher.litres_given), func.sum(Voucher.cost))
        .where(
            Voucher.resource_id.in_(ids), Voucher.state == "used", Voucher.used_on >= m,
            Voucher.used_on < fm.next_month(m), func.coalesce(Voucher.fuel_type, fleet.DEFAULT_FUEL) == fuel,
        )
        .group_by(Voucher.resource_id, Voucher.used_on)
    )  # fmt: skip
    for rid, day, litres, cost in rows:
        if day is not None:
            out.setdefault(rid, {})[day.day] = (float(litres or 0), float(cost or 0))
    return out


def _signatories(row: FuelMonth | None, before: FuelMonth | None) -> list[dict[str, str]]:
    for r in (row, before):
        if r is not None and r.signatories:
            return [{"title": str(s.get("title", "")), "name": str(s.get("name", ""))} for s in r.signatories]
    return [{"title": t, "name": ""} for t in SIGNATORIES]


async def build(
    session: AsyncSession, principal: Principal, gouvernorat: int | None, m: date, fuel: str, now: datetime
) -> Report:
    month = await fm.load(session, principal, gouvernorat, m)
    names = await fleet.fuel_names(session)
    types = [(t.key, names.get(t.key, t.key)) for t in await fleet.fuel_types(session) if t.active or t.key == fuel]
    lines = [x for x in month.lines if x.fuel_type == fuel]
    ids = [x.resource_id for x in lines]
    odo = await fm.counters(session, ids, month.month)
    days = await _vouchers(session, ids, month.month, fuel)
    groups: dict[str, Group] = {}
    for x in lines:
        c = odo.get(x.resource_id)
        by_day = days.get(x.resource_id, {})
        refuel_dt = round(sum(v[1] for v in by_day.values()), 3)
        if not refuel_dt and x.refuel_l:
            refuel_dt = round(x.refuel_l * x.price, 3)
        km = x.km_kept if x.km_kept is not None else x.km_declared
        groups.setdefault(x.unit_name, Group(x.unit_name, [])).rows.append(
            Row(
                resource_id=x.resource_id, kind=KIND_AR.get(x.kind, x.kind), code=x.code, label=x.label,
                refuel_l=x.refuel_l, refuel_dt=refuel_dt, tank_start_l=x.tank_start_l, tank_end_l=x.tank_end_l,
                litres=x.litres, odo_start=c[0] if c else None, odo_end=c[1] if c else None, km=km, hours=x.hours,
                ratio=ratio(x.litres, km, x.hours), missions=x.missions,
                out_reason=x.out_reason if x.status == "out" else None,
                days={d: round(v[1], 3) for d, v in by_day.items()},
            )
        )  # fmt: skip
    gname = await session.scalar(select(Gouvernorat.name_ar).where(Gouvernorat.code == month.gouvernorat_code))
    before = await fm._row(session, month.gouvernorat_code, fm.previous_month(month.month))
    row = month.row
    by_fuel = {f["fuel_type"]: f for f in month.fuels()}
    return Report(
        gouvernorat_code=month.gouvernorat_code,
        gouvernorat_name=str(gname or month.gouvernorat_code),
        month=month.month,
        fuel_type=fuel,
        fuel_name=names.get(fuel, fuel),
        fuels=types,
        state=month.state,
        number=row.report_no if row is not None else None,
        carry_in=month.carry_in,
        allocation=month.allocation,
        extra=month.extra,
        consumed=round(float(by_fuel.get(fuel, {}).get("cost", 0.0)), 3),
        agilis_balance=month.agilis_balance,
        gap_reason=month.gap_reason,
        groups=list(groups.values()),
        notes=row.notes if row is not None else None,
        signatories=_signatories(row, before),
        days=(fm.next_month(month.month) - month.month).days,
        printed_at=now,
    )


# ---------------------------------------------------------------- the paper


def _n(v: float | int | None, digits: int = 1) -> str:
    if v is None:
        return ""
    if isinstance(v, int) or float(v).is_integer():
        return f"{int(v)}"
    return f"{v:.{digits}f}"


def _pct(v: float | None) -> str:
    return "" if v is None else f"{v * 100:.2f}%"


def _money(v: float | None) -> str:
    return "" if v is None else f"{v:.3f}"


CSS = """
@page { size: A4 landscape; margin: 10mm 8mm 32mm 8mm; %(page)s }
body { font-family: 'DejaVu Sans', sans-serif; direction: rtl; font-size: 8pt; color: #111; }
.head { display: flex; justify-content: space-between; align-items: flex-start; }
.head .state { font-weight: bold; line-height: 1.5; }
.head h1 { font-size: 13pt; margin: 0 0 2mm; text-align: center; }
.head .mid { text-align: center; }
table.fuels { width: auto; }
.fuels td { border: 1px solid #333; padding: 1mm 3mm; }
.fuels td.x { width: 6mm; text-align: center; font-weight: bold; }
table { border-collapse: collapse; width: 100%%; }
.budget td { border: 1px solid #333; padding: 1.2mm 2mm; }
.budget td.k { background: #eef1f6; font-weight: bold; }
.grid th, .grid td { border: 1px solid #333; padding: 0.8mm 1mm; text-align: center; }
.grid th { background: #eef1f6; }
.grid td.unit { font-weight: bold; writing-mode: horizontal-tb; }
.grid tr.sub td { background: #f6f6f6; font-weight: bold; }
.grid tr.total td { background: #e3e8f0; font-weight: bold; }
.grid td.out { font-style: italic; }
.note { margin-top: 2mm; }
.sign { display: flex; justify-content: space-between; margin-top: 8mm; text-align: center; }
.sign div { width: 24%%; } .sign b { display: block; margin-bottom: 12mm; }
h2 { font-size: 11pt; margin: 3mm 0 2mm; page-break-before: always; }
.days th, .days td { border: 1px solid #555; padding: 0.4mm 0.6mm; text-align: center; font-size: 6.5pt; }
.days th { background: #eef1f6; }
%(footer)s
"""


def render_html(r: Report) -> str:
    e = html.escape
    ticks = "".join(
        f'<tr><td class="x">{"X" if key == r.fuel_type else ""}</td><td>{e(name)}</td></tr>' for key, name in r.fuels
    )
    budget = (
        "<table class='budget'><tr>"
        f"<td class='k'>متبقي الشهر السابق (د)</td><td>{_money(r.carry_in)}</td>"
        f"<td class='k'>المقرر المسلم (د)</td><td>{_money(r.allocation)}</td>"
        f"<td class='k'>الكمية الإضافية (د)</td><td>{_money(r.extra)}</td>"
        f"<td class='k'>المجموع (د)</td><td>{_money(r.total)}</td></tr><tr>"
        f"<td class='k'>الاستهلاك (د)</td><td>{_money(r.consumed)}</td>"
        f"<td class='k'>المتبقي (د)</td><td>{_money(r.remaining)}</td>"
        f"<td class='k'>المتبقي بـ Agilis (د)</td><td>{_money(r.agilis_balance)}</td>"
        f"<td class='k'>الفارق (د)</td><td>{_money(r.agilis_gap)}</td></tr></table>"
    )
    head = (
        "<tr><th rowspan='2'>مكان التعيين</th><th colspan='2'>الوسيلة</th><th colspan='2'>التزويد</th>"
        "<th>الخزان</th><th>الخزان</th><th rowspan='2'>الاستهلاك (ل)</th><th>رقم العداد</th><th>رقم العداد</th>"
        "<th>المسافة</th><th>ساعات</th><th>نسبة</th><th>عدد</th></tr>"
        "<tr><th>النوع</th><th>الرقم</th><th>باللتر</th><th>بالدينار</th><th>بداية الشهر</th><th>آخر الشهر</th>"
        "<th>بداية الشهر</th><th>آخر الشهر</th><th>المقطوعة</th><th>العمل</th><th>الاستهلاك</th><th>التدخلات</th></tr>"
    )
    body: list[str] = []
    for g in r.groups:
        for i, x in enumerate(g.rows):
            unit = f"<td class='unit' rowspan='{len(g.rows) + 1}'>{e(g.unit_name)}</td>" if i == 0 else ""
            vehicle = f"<td>{e(x.kind)}</td><td>{e(x.code or x.label)}</td>"
            if x.out_reason:
                body.append(
                    f"<tr>{unit}{vehicle}<td>{_n(x.refuel_l)}</td><td>{_money(x.refuel_dt) if x.refuel_dt else ''}</td>"
                    f"<td class='out' colspan='9'>{e(x.out_reason)}</td></tr>"
                )
                continue
            body.append(
                f"<tr>{unit}{vehicle}<td>{_n(x.refuel_l)}</td><td>{_money(x.refuel_dt)}</td>"
                f"<td>{_n(x.tank_start_l)}</td><td>{_n(x.tank_end_l)}</td><td>{_n(x.litres, 2)}</td>"
                f"<td>{_n(x.odo_start)}</td><td>{_n(x.odo_end)}</td><td>{_n(x.km)}</td><td>{_n(x.hours)}</td>"
                f"<td>{_pct(x.ratio)}</td><td>{x.missions or ''}</td></tr>"
            )
        body.append(
            f"<tr class='sub'><td>المجموع</td><td></td><td>{_n(g.refuel_l)}</td><td>{_money(g.refuel_dt)}</td>"
            "<td colspan='9'></td></tr>"
        )
    body.append(
        f"<tr class='total'><td colspan='3'>المجموع العام لاستهلاك {e(r.fuel_name)}</td><td>{_n(r.refuel_l)}</td>"
        f"<td>{_money(r.refuel_dt)}</td><td colspan='9'>ملاحظة: عند احتساب نسبة الاستهلاك تضاف {KM_PER_HOUR} كيلومترًا"
        " للمسافة المقطوعة على كل ساعة عمل</td></tr>"
    )
    notes = "".join(f"<div>{e(line)}</div>" for line in (r.notes or "").splitlines() if line.strip())
    gap = f"<div>سبب الفارق مع Agilis: {e(r.gap_reason)}</div>" if r.gap_reason else ""
    sign = "".join(f"<div><b>{e(s['title'])}</b>{e(s['name'])}</div>" for s in r.signatories)
    # The vouchers: one column a vehicle, one row a day, in dinars.
    rows = [x for g in r.groups for x in g.rows]
    cols = "".join(f"<th>{e(x.code or x.label)}</th>" for x in rows)
    units = "".join(f"<th colspan='{len(g.rows)}'>{e(g.unit_name)}</th>" for g in r.groups)
    day_rows = "".join(
        f"<tr><th>{d}</th>" + "".join(f"<td>{_n(x.days.get(d), 3)}</td>" for x in rows) + "</tr>"
        for d in range(1, r.days + 1)
    )
    day_total = "<tr><th>المجموع</th>" + "".join(f"<td>{_money(x.refuel_dt)}</td>" for x in rows) + "</tr>"
    footer = print_footer.html(
        [
            "منصة ء-حماية · الديوان الوطني للحماية المدنية",
            f"جدول استهلاك {r.fuel_name} · {r.period} · طُبع في {r.printed_at.astimezone(fleet.TUNIS):%d/%m/%Y %H:%M}"
            + ("" if r.state == "closed" else " · الشهر لم يُغلق بعد"),
        ],
        f"ehimaya:fuel-report:{r.gouvernorat_code}:{r.month:%Y-%m}:{r.fuel_type}",
    )
    css = CSS % {"page": print_footer.PAGE_RULE, "footer": print_footer.CSS}
    last = (date(r.month.year, r.month.month, r.days)).strftime("%Y/%m/%d")
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{css}</style></head><body>
{footer}
<div class="head"><div class="state">الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية<br>
عدد/{e(r.number or "")}</div>
<div class="mid"><h1>جدول استهلاك المحروقات</h1>{r.month:%Y/%m/%d} إلى {last}<br>الإدارة الجهوية للحماية المدنية
بـ{e(r.gouvernorat_name)}</div>
<table class="fuels">{ticks}</table></div>
{budget}
<table class="grid">{head}{"".join(body)}</table>
<div class="note">{notes}{gap}</div>
<div class="sign">{sign}</div>
<h2>الوصولات المستعملة حسب اليوم (بالدينار) · {e(r.fuel_name)} · {r.period}</h2>
<table class="days"><tr><th rowspan="2">اليوم</th>{units}</tr><tr>{cols}</tr>{day_rows}{day_total}</table>
</body></html>"""


def render_pdf(r: Report) -> bytes:
    from weasyprint import HTML

    pdf: bytes = HTML(string=render_html(r)).write_pdf()
    return pdf


def render_xlsx(r: Report) -> bytes:
    """The same paper as a workbook laid out as the directorate's: the report sheet and the vouchers sheet."""
    import io

    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Border, Font, PatternFill, Side

    thin = Side(style="thin", color="333333")
    box = Border(left=thin, right=thin, top=thin, bottom=thin)
    bold = Font(bold=True)
    fill = PatternFill("solid", fgColor="EEF1F6")
    centre = Alignment(horizontal="center", vertical="center", wrap_text=True)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = f"{r.fuel_name}"[:31]
    ws.sheet_view.rightToLeft = True

    def put(row: int, col: int, value: Any, *, strong: bool = False, shade: bool = False, border: bool = True) -> None:
        c = ws.cell(row=row, column=col, value=value)
        c.alignment = centre
        if strong:
            c.font = bold
        if shade:
            c.fill = fill
        if border:
            c.border = box

    put(1, 1, "الجمهورية التونسية", strong=True, border=False)
    put(2, 1, "وزارة الداخلية", strong=True, border=False)
    put(3, 1, "الديوان الوطني للحماية المدنية", strong=True, border=False)
    put(4, 1, f"عدد/{r.number or ''}", border=False)
    put(1, 6, "جدول استهلاك المحروقات", strong=True, border=False)
    put(2, 6, f"{r.month:%Y/%m/%d} إلى {date(r.month.year, r.month.month, r.days):%Y/%m/%d}", border=False)
    put(3, 6, f"الإدارة الجهوية بـ{r.gouvernorat_name}", border=False)
    for i, (key, name) in enumerate(r.fuels):
        put(1 + i, 12, "X" if key == r.fuel_type else "")
        put(1 + i, 13, name)
    budget = [
        ("متبقي الشهر السابق (د)", r.carry_in), ("المقرر المسلم (د)", r.allocation), ("الكمية الإضافية (د)", r.extra),
        ("المجموع (د)", r.total), ("الاستهلاك (د)", r.consumed), ("المتبقي (د)", r.remaining),
        ("المتبقي بـ Agilis (د)", r.agilis_balance), ("الفارق (د)", r.agilis_gap),
    ]  # fmt: skip
    top = max(5, 1 + len(r.fuels)) + 1
    for i, (k, v) in enumerate(budget):
        row, col = top + i // 4, 1 + (i % 4) * 3
        put(row, col, k, strong=True, shade=True)
        put(row, col + 1, v)
    h = top + 3
    heads = ["مكان التعيين", "النوع", "الرقم", "التزويد باللتر", "التزويد بالدينار", "الخزان بداية الشهر",
             "الخزان آخر الشهر", "الاستهلاك (ل)", "رقم العداد بداية الشهر", "رقم العداد آخر الشهر",
             "المسافة المقطوعة", "ساعات العمل", "نسبة الاستهلاك", "عدد التدخلات"]  # fmt: skip
    for i, k in enumerate(heads):
        put(h, 1 + i, k, strong=True, shade=True)
    row = h + 1
    for g in r.groups:
        first = row
        for x in g.rows:
            put(row, 2, x.kind)
            put(row, 3, x.code or x.label)
            put(row, 4, x.refuel_l)
            put(row, 5, x.refuel_dt)
            if x.out_reason:
                ws.merge_cells(start_row=row, start_column=6, end_row=row, end_column=14)
                put(row, 6, x.out_reason)
            else:
                values = [x.tank_start_l, x.tank_end_l, x.litres, x.odo_start, x.odo_end, x.km, x.hours, x.ratio,
                          x.missions or None]  # fmt: skip
                for j, v in enumerate(values):
                    put(row, 6 + j, v)
                ws.cell(row=row, column=13).number_format = "0.00%"
            row += 1
        put(row, 2, "المجموع", strong=True, shade=True)
        put(row, 4, g.refuel_l, strong=True, shade=True)
        put(row, 5, g.refuel_dt, strong=True, shade=True)
        ws.merge_cells(start_row=first, start_column=1, end_row=row, end_column=1)
        put(first, 1, g.unit_name, strong=True)
        row += 1
    ws.merge_cells(start_row=row, start_column=1, end_row=row, end_column=3)
    put(row, 1, f"المجموع العام لاستهلاك {r.fuel_name}", strong=True, shade=True)
    put(row, 4, r.refuel_l, strong=True, shade=True)
    put(row, 5, r.refuel_dt, strong=True, shade=True)
    ws.merge_cells(start_row=row, start_column=6, end_row=row, end_column=14)
    put(row, 6, f"ملاحظة: عند احتساب نسبة الاستهلاك تضاف {KM_PER_HOUR} كيلومترًا للمسافة المقطوعة على كل ساعة عمل")
    row += 2
    for line in [*(r.notes or "").splitlines(), *([f"سبب الفارق مع Agilis: {r.gap_reason}"] if r.gap_reason else [])]:
        if line.strip():
            ws.cell(row=row, column=1, value=line)
            row += 1
    row += 1
    for i, s in enumerate(r.signatories):
        put(row, 1 + i * 4, s["title"], strong=True, border=False)
        put(row + 1, 1 + i * 4, s["name"], border=False)
    for letter, width in zip("ABCDEFGHIJKLMN", (14, 14, 10, 10, 11, 10, 10, 11, 12, 12, 10, 8, 10, 9), strict=True):
        ws.column_dimensions[letter].width = width

    days = wb.create_sheet("الوصولات")
    days.sheet_view.rightToLeft = True
    rows = [x for g in r.groups for x in g.rows]
    days.cell(
        row=1, column=1, value=f"الوصولات المستعملة حسب اليوم (بالدينار) · {r.fuel_name} · {r.period}"
    ).font = bold
    col = 2
    for g in r.groups:
        days.cell(row=2, column=col, value=g.unit_name).font = bold
        if len(g.rows) > 1:
            days.merge_cells(start_row=2, start_column=col, end_row=2, end_column=col + len(g.rows) - 1)
        col += len(g.rows)
    days.cell(row=3, column=1, value="اليوم").font = bold
    for j, x in enumerate(rows):
        days.cell(row=3, column=2 + j, value=x.code or x.label).font = bold
    for d in range(1, r.days + 1):
        days.cell(row=3 + d, column=1, value=d)
        for j, x in enumerate(rows):
            if d in x.days:
                days.cell(row=3 + d, column=2 + j, value=x.days[d])
    days.cell(row=4 + r.days, column=1, value="المجموع").font = bold
    for j, x in enumerate(rows):
        days.cell(row=4 + r.days, column=2 + j, value=x.refuel_dt).font = bold
    out = io.BytesIO()
    wb.save(out)
    return out.getvalue()
