# ruff: noqa: E501  (the stylesheet reads best unwrapped)
"""Every table of OS11 exports in the three formats of the platform (Yamen 2026-11-18, standing rule: «CSV, Excel,
PDF»): CSV (UTF-8 with its mark, so Excel reads Arabic), Excel (openpyxl, right to left) and PDF (WeasyPrint, A4
landscape, the Office's heading). The same header and rows go to the three."""

import csv
import html
import io
from collections.abc import Sequence
from datetime import date, datetime
from typing import Any, Literal

from fastapi import Response
from openpyxl import Workbook
from openpyxl.styles import Font, PatternFill

from app.modules.ops import mission_sheet

Format = Literal["csv", "xlsx", "pdf"]
TUNIS = mission_sheet.TUNIS
MEDIA: dict[str, str] = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
_CSS = """
@page { size: A4 landscape; margin: 12mm; @bottom-center { content: counter(page) " / " counter(pages); font-size: 9pt; } }
body { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif; direction: rtl; font-size: 9pt; color: #111; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #1F3FA0; padding-bottom: 6px; }
h1 { font-size: 14pt; margin: 8px 0 2px; } .sub { color: #555; font-size: 9pt; margin-bottom: 8px; }
table { width: 100%; border-collapse: collapse; } th, td { border: 1px solid #999; padding: 3px 5px; text-align: right; }
th { background: #EEF0F4; } td.n { direction: ltr; text-align: left; unicode-bidi: isolate; }
"""


def cell(value: Any) -> Any:
    """A value as the three formats show it: times in Tunis, booleans as words, None empty."""
    if value is None:
        return ""
    if isinstance(value, bool):
        return "نعم" if value else "لا"
    if isinstance(value, datetime):
        return value.astimezone(TUNIS).strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    return value


def render(fmt: Format, title: str, sub: str, header: Sequence[str], rows: Sequence[Sequence[Any]]) -> bytes:
    values = [[cell(v) for v in row] for row in rows]
    if fmt == "csv":
        buf = io.StringIO()
        writer = csv.writer(buf)
        writer.writerow(header)
        writer.writerows(values)
        return ("﻿" + buf.getvalue()).encode("utf-8")
    if fmt == "xlsx":
        wb = Workbook()
        ws = wb.active
        assert ws is not None
        ws.title = title[:31]
        ws.sheet_view.rightToLeft = True
        ws.append(list(header))
        for c in ws[1]:
            c.font = Font(bold=True)
            c.fill = PatternFill("solid", fgColor="EEF0F4")
        for row in values:
            ws.append(row)
        out = io.BytesIO()
        wb.save(out)
        return out.getvalue()
    e = html.escape
    head = "".join(f"<th>{e(str(h))}</th>" for h in header)
    body = "".join(
        "<tr>"
        + "".join(
            f'<td class="n">{e(str(v))}</td>' if isinstance(v, int | float) else f"<td>{e(str(v))}</td>" for v in row
        )
        + "</tr>"
        for row in values
    )
    page = (
        f'<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{_CSS}</style></head><body>'
        '<div class="head"><div>الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية</div>'
        f'<div style="text-align:left">e-Himaya</div></div><h1>{e(title)}</h1><div class="sub">{e(sub)}</div>'
        f"<table><tr>{head}</tr>{body or f'<tr><td colspan={len(header)}>—</td></tr>'}</table></body></html>"
    )
    return mission_sheet.render_pdf(page)


def response(fmt: Format, name: str, content: bytes) -> Response:
    return Response(
        content,
        media_type=MEDIA[fmt],
        headers={"Content-Disposition": f'attachment; filename="{name}.{fmt}"', "Cache-Control": "no-store"},
    )
