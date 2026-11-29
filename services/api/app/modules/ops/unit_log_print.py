"""The printed unit activity log (OS12): one A4 page per unit, Arabic, printed by WeasyPrint as the other documents;
the axis' file adds a cover with its units and the timeline of all of them."""
# ruff: noqa: E501  (the page reads best unwrapped)

import html
from datetime import datetime

from app.modules.ops import mission_sheet, unit_log
from app.modules.ops.unit_log import Sheet

TUNIS = mission_sheet.TUNIS


def _t(at: datetime | None) -> str:
    return at.astimezone(TUNIS).strftime("%H:%M") if at else "—"


def _d(at: datetime | None) -> str:
    return at.astimezone(TUNIS).strftime("%d/%m/%Y %H:%M") if at else "—"


_CSS = """
@page { size: A4; margin: 14mm 12mm 16mm; @bottom-center { content: counter(page) " / " counter(pages); font-size: 9pt; } }
body { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif; direction: rtl; font-size: 10pt; color: #111; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #111; padding-bottom: 6px; font-weight: 600; font-size: 9.5pt; }
h1 { text-align: center; font-size: 17pt; margin: 8px 0 0; } .sub { text-align: center; font-size: 9pt; color: #555; margin-bottom: 8px; }
h2 { font-size: 11pt; margin: 10px 0 4px; }
table { width: 100%; border-collapse: collapse; margin-bottom: 6px; } th, td { border: 1px solid #888; padding: 3px 5px; text-align: right; vertical-align: top; }
th { background: #EEF0F4; } td.t { width: 44px; font-weight: 700; white-space: nowrap; } td.s { width: 80px; color: #444; }
tr.leader td { background: #FFF3D6; } .sign { display: flex; gap: 14px; border-top: 2px solid #111; margin-top: 8px; padding-top: 6px; }
.sign > div { flex: 1; } .box { border: 1px dashed #888; height: 52px; border-radius: 6px; margin-top: 4px; }
.digest { font-family: monospace; font-size: 8pt; direction: ltr; text-align: left; word-break: break-all; }
.state { display: inline-block; border: 1px solid #B3121A; color: #B3121A; padding: 1px 8px; border-radius: 8px; font-weight: 700; }
.page { page-break-after: always; } .page:last-child { page-break-after: auto; }
"""


def _sheet_html(s: Sheet) -> str:
    e = html.escape
    people = "".join(
        f"<tr><td>{e(p.name)}</td><td>{e(p.rank or '—')}</td><td>{e(p.function or '—')}</td>"
        f"<td>{e(p.vehicle or '—')}</td><td>{_t(p.since)}</td><td>{_t(p.until)}</td></tr>"
        for p in s.people
    )
    vehicles = "".join(
        f"<tr><td>{e(v.label)}</td><td>{e(v.kind_label)}</td><td>{_t(v.since)}</td><td>{_t(v.until)}</td>"
        f"<td>{v.distance_km if v.distance_km is not None else '—'}</td><td>{e('، '.join(v.used) or '—')}</td></tr>"
        for v in s.vehicles
    )
    lines = "".join(
        f'<tr class="{"leader" if x.source == "leader" else ""}"><td class="t">{_t(x.at)}</td>'
        f'<td>{e(x.text)}</td><td class="s">{unit_log.SOURCES[x.source]}</td></tr>'
        for x in s.lines
    )
    addenda = "".join(
        f'<tr class="leader"><td class="t">{_t(x.at)}</td><td>{e(x.text)}</td><td class="s">{e(x.author or "")}</td></tr>'
        for x in s.addenda
    )
    if s.confirmation is not None:
        sig = (
            f'<svg viewBox="0 0 320 110" width="200" height="68"><path d="{e(s.confirmation.signature)}" fill="none" '
            'stroke="#111" stroke-width="2.4" stroke-linecap="round" stroke-linejoin="round"/></svg>'
            if s.confirmation.signature
            else ""
        )
        confirmed = (
            f"{e(s.leader or s.confirmation.by_name or '—')}<br>أُكِّدت {_d(s.confirmation.at)} من تطبيق التدخل الميداني"
            f'{sig}<div class="digest">SHA-256 {s.confirmation.digest}</div>'
        )
    else:
        confirmed = '<span class="state">غير مؤكدة</span><div class="box"></div>'
    return f"""<div class="page">
<div class="head"><div>الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية</div>
<div style="text-align:left">{e(s.unit)}<br>{e(s.incident_number)}</div></div>
<h1>سجل نشاط الوحدة</h1><div class="sub">نمط ICS-214 مكيّف للحماية المدنية</div>
<table><tr><th>1. العملية</th><td>{e(s.incident_title)}{("<br>" + e(s.place)) if s.place else ""}{("<br>" + e(s.axis_name)) if s.axis_name else ""}</td>
<th>2. الفترة</th><td>من {_d(s.since)}<br>إلى {_d(s.until)}</td></tr>
<tr><th>3. الوحدة</th><td>{e(s.unit)}</td><th>قائد الوحدة</th><td>{e(s.leader or "—")}</td></tr></table>
<h2>4. الأعوان ({len(s.people)})</h2><table><tr><th>الاسم</th><th>الرتبة</th><th>المهمة</th><th>الآلية</th><th>من</th><th>إلى</th></tr>{people or '<tr><td colspan="6">—</td></tr>'}</table>
<h2>5. الآليات وما استُعمل</h2><table><tr><th>الآلية</th><th>النوع</th><th>من</th><th>إلى</th><th>كلم</th><th>المستعمل</th></tr>{vehicles}</table>
<h2>6. سجل النشاط</h2><table><tr><th>الساعة</th><th>النشاط</th><th>المصدر</th></tr>{lines}</table>
{f"<h2>ملاحق بعد التوقيع</h2><table>{addenda}</table>" if addenda else ""}
<div class="sign"><div><h2>7. أعدّها وأكّدها</h2>{confirmed}</div>
<div><h2>8. اطّلع عليها</h2>ضابط القاعة الجهوية: الاسم والإمضاء والختم<div class="box"></div></div></div>
</div>"""


def render_html(sheets: list[Sheet], cover: str | None = None) -> str:
    body = (cover or "") + "".join(_sheet_html(s) for s in sheets)
    return f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{_CSS}</style></head><body>{body}</body></html>'


def cover_html(axis_name: str, title: str, sheets: list[Sheet]) -> str:
    """The first page of an axis' file: the operation, its units, then the timeline of all the units together."""
    e = html.escape
    units = "".join(
        f"<tr><td>{e(s.unit)}</td><td>{e(s.leader or '—')}</td><td>{len(s.people)}</td>"
        f"<td>{'مؤكدة ' + _d(s.confirmation.at) if s.confirmation else 'غير مؤكدة'}</td></tr>"
        for s in sheets
    )
    merged = sorted(((x, s.unit) for s in sheets for x in s.lines), key=lambda p: p[0].at)
    lines = "".join(
        f'<tr><td class="t">{_t(x.at)}</td><td>{e(x.text)}</td><td class="s">{e(u)}</td></tr>' for x, u in merged
    )
    return f"""<div class="page"><h1>{e(axis_name)}</h1><div class="sub">{e(title)} · سجلات نشاط الوحدات</div>
<h2>الوحدات ({len(sheets)})</h2><table><tr><th>الوحدة</th><th>القائد</th><th>أعوان</th><th>الحالة</th></tr>{units}</table>
<h2>الخط الزمني الموحّد</h2><table><tr><th>الساعة</th><th>النشاط</th><th>الوحدة</th></tr>{lines}</table></div>"""


def render_pdf(page: str) -> bytes:
    return mission_sheet.render_pdf(page)
