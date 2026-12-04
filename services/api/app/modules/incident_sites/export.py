"""IL1 exports: the places with their coordinates for the bodies concerned (roads, forests, municipalities), and the
general count of two or three periods; Excel (openpyxl) and PDF (WeasyPrint), Arabic, no person named."""
# ruff: noqa: E501  (the page reads best unwrapped)

import html
import io
from datetime import date, datetime
from typing import Any

from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.modules.ops import mission_sheet

TUNIS = mission_sheet.TUNIS
_CSS = """
@page { size: A4 landscape; margin: 12mm; @bottom-center { content: counter(page) " / " counter(pages); font-size: 9pt; } }
body { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif; direction: rtl; font-size: 9.5pt; color: #111; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #1F3FA0; padding-bottom: 6px; font-weight: 600; }
h1 { font-size: 15pt; margin: 8px 0 2px; } .sub { color: #555; font-size: 9pt; margin-bottom: 8px; }
table { width: 100%; border-collapse: collapse; } th, td { border: 1px solid #999; padding: 3px 5px; text-align: right; }
th { background: #EEF0F4; } .ltr { direction: ltr; text-align: left; unicode-bidi: isolate; } .dot { display: inline-block; width: 9px; height: 9px; border-radius: 50%; }
"""


def _d(at: datetime | date) -> str:
    if isinstance(at, datetime):
        return at.astimezone(TUNIS).strftime("%d/%m/%Y")
    return at.strftime("%d/%m/%Y")


def _names(kinds: list[dict[str, Any]]) -> dict[str, dict[str, Any]]:
    return {k["key"]: k for k in kinds}


def _page(title: str, sub: str, body: str) -> str:
    e = html.escape
    return (
        f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{_CSS}</style></head><body>'
        '<div class="head"><div>الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية</div>'
        f'<div style="text-align:left">e-Himaya</div></div><h1>{e(title)}</h1><div class="sub">{e(sub)}</div>{body}</body></html>'
    )


def places_pdf(data: dict[str, Any], scope: str, only_recurring: bool) -> bytes:
    e = html.escape
    kinds = _names(data["kinds"])
    rows = [p for p in data["places"] if p["recurring"] or not only_recurring]
    body = "".join(
        f'<tr><td>{i}</td><td><span class="dot" style="background:{kinds[p["kind"]]["colour"]}"></span> {e(kinds[p["kind"]]["names"]["ar"])}</td>'
        f'<td>{p["count"]}</td><td class="ltr">{p["lat"]:.5f}, {p["lon"]:.5f}</td><td>{_d(p["first"])}</td><td>{_d(p["last"])}</td>'
        f"<td>{e('، '.join(p['units']) or '—')}</td><td>{'تقريبي' if p['approximate'] else ''}</td></tr>"
        for i, p in enumerate(rows, 1)
    )
    title = "الأماكن المتكررة للحوادث" if only_recurring else "المواقع الفعلية للحوادث"
    sub = f"{scope} · من {_d(data['from'])} إلى {_d(data['to'])} · دائرة الدمج {data['rules']['radius_m']} م · المتكرر: {data['rules']['repeat']} مرات فأكثر"
    table = (
        "<table><tr><th>#</th><th>النوع</th><th>العدد</th><th>الإحداثيات (WGS84)</th><th>أول تدخل</th><th>آخر تدخل</th>"
        f"<th>المراكز</th><th></th></tr>{body or '<tr><td colspan=8>—</td></tr>'}</table>"
    )
    return mission_sheet.render_pdf(_page(title, sub, table))


def _sheet_head(ws: Any, header: list[str]) -> None:
    ws.sheet_view.rightToLeft = True
    ws.append(header)
    for cell in ws[1]:
        cell.font = Font(bold=True)
        cell.fill = PatternFill("solid", fgColor="EEF0F4")


def places_xlsx(data: dict[str, Any], details: list[dict[str, Any]]) -> bytes:
    kinds = _names(data["kinds"])
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "الأماكن"
    _sheet_head(
        ws, ["المكان", "النوع", "العدد", "متكرر", "خط العرض", "خط الطول", "أول تدخل", "آخر تدخل", "المراكز", "تقريبي"]
    )
    for p in data["places"]:
        ws.append(
            [
                p["key"],
                kinds[p["kind"]]["names"]["ar"],
                p["count"],
                "نعم" if p["recurring"] else "",
                round(p["lat"], 5),
                round(p["lon"], 5),
                _d(p["first"]),
                _d(p["last"]),
                "، ".join(p["units"]),
                "نعم" if p["approximate"] else "",
            ]
        )
    wi = wb.create_sheet("التدخلات")
    _sheet_head(
        wi, ["المكان", "النوع", "الوصول", "المركز", "الآلية الأولى", "الدقة (م)", "المصدر", "خط العرض", "خط الطول"]
    )
    for p in details:
        for x in p["events"]:
            wi.append(
                [
                    p["key"],
                    kinds[p["kind"]]["names"]["ar"],
                    x["at"].astimezone(TUNIS).strftime("%d/%m/%Y %H:%M"),
                    x["unit"] or "",
                    x["vehicle"] or "",
                    round(x["accuracy_m"]) if x["accuracy_m"] is not None else "",
                    "موقع البلاغ (تقريبي)" if x["approximate"] else "GPS",
                    round(x["lat"], 5),
                    round(x["lon"], 5),
                ]
            )
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()


def _cell(v: float | None, suffix: str = "") -> str:
    return "—" if v is None else f"{v:g}{suffix}"


def _counts(data: dict[str, Any], values: list[int | None]) -> list[int | str]:
    """Self-audit item 5: a hidden small count prints "<N", as in every comparison of the platform."""
    floor = data.get("min_cell", 0)
    return [f"<{floor}" if v is None else v for v in values]


def compare_rows(data: dict[str, Any]) -> tuple[list[str], list[list[Any]], list[list[Any]]]:
    kinds = _names(data["kind_defs"])
    header = ["", *(f"{_d(p['from'])} - {_d(p['to'])}" for p in data["periods"])]
    by_kind = []
    for row in data["kinds"]:
        name = kinds[row["kind"]]["names"]["ar"]
        by_kind.append([name, *_counts(data, row["counts"])])
    by_kind.append(["المجموع", *_counts(data, data["total"]["counts"])])
    by_gov = [[r["name_ar"] or str(r["gouvernorat_code"]), *_counts(data, r["counts"])] for r in data["gouvernorats"]]
    return header, by_kind, by_gov


def compare_pdf(data: dict[str, Any], scope: str) -> bytes:
    e = html.escape
    kinds = _names(data["kind_defs"])
    periods = data["periods"]
    head = "".join(f"<th>{_d(p['from'])} – {_d(p['to'])}<br>({p['days']} يوما)</th>" for p in periods)

    def cells(row: dict[str, Any], share: bool) -> str:
        out = []
        for i, n in enumerate(_counts(data, row["counts"])):
            extra = []
            if share and row.get("share_pct"):
                extra.append(_cell(row["share_pct"][i], "%"))
            if i and row["change_pct"][i] is not None:
                sign = "+" if row["change_pct"][i] > 0 else ""
                extra.append(f"{sign}{row['change_pct'][i]:g}%")
            out.append(f"<td>{n}{(' <small>(' + ' · '.join(extra) + ')</small>') if extra else ''}</td>")
        return "".join(out)

    kind_rows = "".join(
        f"<tr><td>{e(kinds[r['kind']]['names']['ar'])}</td>{cells(r, True)}</tr>" for r in data["kinds"]
    )
    kind_rows += f"<tr><th>المجموع</th>{cells(data['total'], False)}</tr>"
    gov_rows = "".join(
        f"<tr><td>{e(r['name_ar'] or str(r['gouvernorat_code']))}</td>{cells(r, True)}</tr>"
        for r in data["gouvernorats"]
    )
    body = (
        f"<table><tr><th>النوع</th>{head}</tr>{kind_rows}</table>"
        "<p class='sub'>بين قوسين: النسبة من مجموع الفترة، والتغيّر مقارنة بالفترة الأولى. "
        f"كل عدد بين 1 و{data.get('min_cell', 0) - 1} يظهر في شكل ‎<{data.get('min_cell', 0)}‎ (حماية من التعرف على الأشخاص).</p>"
        f"<h1>حسب الولاية</h1><table><tr><th>الولاية</th>{head}</tr>{gov_rows or '<tr><td>—</td></tr>'}</table>"
    )
    return mission_sheet.render_pdf(_page("التعداد العام للتدخلات: مقارنة الفترات", scope, body))


def compare_xlsx(data: dict[str, Any]) -> bytes:
    header, by_kind, by_gov = compare_rows(data)
    wb = Workbook()
    ws = wb.active
    assert ws is not None
    ws.title = "حسب النوع"
    _sheet_head(ws, ["النوع", *header[1:]])
    for row in by_kind:
        ws.append(row)
    shares = wb.create_sheet("النسب والتغيّر")
    _sheet_head(shares, ["النوع", *(f"النسبة {h}" for h in header[1:]), *(f"التغيّر {h}" for h in header[2:])])
    kinds = _names(data["kind_defs"])
    for r in data["kinds"]:
        shares.append([kinds[r["kind"]]["names"]["ar"], *r["share_pct"], *r["change_pct"][1:]])
    wg = wb.create_sheet("حسب الولاية")
    _sheet_head(wg, ["الولاية", *header[1:]])
    for row in by_gov:
        wg.append(row)
    buf = io.BytesIO()
    wb.save(buf)
    return buf.getvalue()
