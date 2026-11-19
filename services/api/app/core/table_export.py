"""Every table, list or report of the platform as a file in the same three formats: CSV, Excel and PDF (Yamen,
2026-11-18, standing rule «قاعدة التصدير»).

One shape, a ``Book`` of one or more ``Sheet`` (a title, the column heads and the rows), and one renderer per format,
so a table exported from the dashboard, the portal or an app reads the same everywhere:

* CSV: UTF-8 with a byte order mark (Excel then reads the Arabic), one block per sheet when there are several.
* Excel: one worksheet per sheet, right to left, the head in the platform's blue, frozen under the head.
* PDF: WeasyPrint, Arabic right to left, the office's heading, landscape when the table is wide, and the printed
  footer of every document (``print_footer``: who issued it, the page number and the QR code).

A route that already builds a workbook of its own reaches CSV and PDF through ``book_from_xlsx``; a route with a
printed page of its own (a bespoke PDF) keeps it and takes the two others from here. A cell that starts like a
formula is kept as text in CSV and Excel (CSV injection).
"""

import csv
import html
import io
import json
from collections.abc import Sequence
from dataclasses import dataclass, field
from datetime import date, datetime
from typing import Any, Literal, get_args
from zoneinfo import ZoneInfo

from fastapi import Response

Format = Literal["csv", "xlsx", "pdf"]
FORMATS: tuple[str, ...] = get_args(Format)
MEDIA_TYPES: dict[str, str] = {
    "csv": "text/csv; charset=utf-8",
    "xlsx": "application/vnd.openxmlformats-officedocument.spreadsheetml.sheet",
    "pdf": "application/pdf",
}
# A PDF of tens of thousands of lines helps nobody and holds the worker: past this the PDF prints the first rows and
# says so; CSV and Excel always carry every row.
PDF_MAX_ROWS = 3000
TUNIS = ZoneInfo("Africa/Tunis")
BLUE = "1F3FA0"


@dataclass
class Sheet:
    title: str
    head: list[str]
    rows: list[list[Any]] = field(default_factory=list)


@dataclass
class Book:
    title: str
    sheets: list[Sheet]
    subtitle: str = ""


def single(title: str, head: Sequence[str], rows: Sequence[Sequence[Any]], subtitle: str = "") -> Book:
    """The common case: one table."""
    return Book(title, [Sheet(title, list(head), [list(r) for r in rows])], subtitle)


# ---------------------------------------------------------------- cells


def text(value: Any) -> str:
    if value is None:
        return ""
    if isinstance(value, bool):
        return "نعم" if value else "لا"
    if isinstance(value, datetime):
        at = value.astimezone(TUNIS) if value.tzinfo else value
        return at.strftime("%d/%m/%Y %H:%M")
    if isinstance(value, date):
        return value.strftime("%d/%m/%Y")
    if isinstance(value, float):
        return f"{value:.6f}".rstrip("0").rstrip(".") if value == value else ""
    if isinstance(value, list | tuple):
        return "، ".join(text(v) for v in value)
    if isinstance(value, dict):
        return json.dumps(value, ensure_ascii=False)
    return str(value)


def _is_number(value: str) -> bool:
    try:
        float(value)
    except ValueError:
        return False
    return True


def formula_safe(value: str) -> str:
    """A cell that starts like a formula is read by spreadsheets as one (CSV injection): keep it text."""
    return "'" + value if value[:1] in ("=", "+", "-", "@", "\t", "\r") and not _is_number(value) else value


def _xlsx_cell(value: Any) -> Any:
    if value is None or isinstance(value, bool):
        return text(value) if isinstance(value, bool) else None
    if isinstance(value, int | float):
        return value
    if isinstance(value, datetime) and value.tzinfo:
        return value.astimezone(TUNIS).replace(tzinfo=None)
    if isinstance(value, date):
        return value
    return formula_safe(text(value))


# ---------------------------------------------------------------- the three formats


def to_csv(book: Book) -> bytes:
    buf = io.StringIO()
    out = csv.writer(buf)
    several = len(book.sheets) > 1
    for i, sheet in enumerate(book.sheets):
        if several:
            if i:
                out.writerow([])
            out.writerow([sheet.title])
        out.writerow([formula_safe(h) for h in sheet.head])
        for row in sheet.rows:
            out.writerow([formula_safe(text(v)) for v in row])
    return ("﻿" + buf.getvalue()).encode("utf-8")


_INVALID_SHEET = str.maketrans({c: " " for c in "[]:*?/\\"})


def to_xlsx(book: Book) -> bytes:
    from openpyxl import Workbook
    from openpyxl.styles import Alignment, Font, PatternFill
    from openpyxl.utils import get_column_letter

    wb = Workbook()
    first = wb.active
    assert first is not None
    wb.remove(first)
    used: set[str] = set()
    for n, sheet in enumerate(book.sheets, 1):
        name = (sheet.title.translate(_INVALID_SHEET).strip() or f"{n}")[:31]
        while name in used:
            name = f"{name[:28]} {n}"
        used.add(name)
        ws = wb.create_sheet(name)
        ws.sheet_view.rightToLeft = True
        ws.append([formula_safe(h) for h in sheet.head])
        for col in range(1, len(sheet.head) + 1):
            c = ws.cell(row=1, column=col)
            c.font = Font(bold=True, color="FFFFFF")
            c.fill = PatternFill("solid", fgColor=BLUE)
            c.alignment = Alignment(horizontal="center", vertical="center", wrap_text=True)
        for row in sheet.rows:
            ws.append([_xlsx_cell(v) for v in row])
        for i, head in enumerate(sheet.head, start=1):
            width = max([len(head)] + [len(text(r[i - 1])) for r in sheet.rows[:200] if len(r) >= i]) + 2
            ws.column_dimensions[get_column_letter(i)].width = min(max(width, 8), 60)
        ws.freeze_panes = "A2"
    if not book.sheets:
        wb.create_sheet(book.title.translate(_INVALID_SHEET)[:31] or "1")
    data = io.BytesIO()
    wb.save(data)
    return data.getvalue()


_CSS = """
@page { size: A4 %(orientation)s; margin: 12mm 12mm 32mm 12mm; }
body { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", "DejaVu Sans", sans-serif; direction: rtl;
  font-size: %(size)spt; color: #182038; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #1F3FA0; padding-bottom: 6px;
  font-weight: 600; font-size: 9pt; }
h1 { font-size: 15pt; margin: 8px 0 2px; } h2 { font-size: 11.5pt; margin: 12px 0 4px; color: #1F3FA0; }
.sub { color: #555; font-size: 9pt; margin-bottom: 6px; }
table { width: 100%%; border-collapse: collapse; page-break-inside: auto; }
thead { display: table-header-group; } tr { page-break-inside: avoid; }
th, td { border: 1px solid #C9CFDB; padding: 3px 5px; text-align: start; vertical-align: top; }
th { background: #1F3FA0; color: #fff; font-weight: 600; } tr:nth-child(even) td { background: #F7F8FB; }
td.num { direction: ltr; unicode-bidi: isolate; text-align: end; white-space: nowrap; }
.cut { color: #8a5a00; font-size: 8.5pt; margin-top: 4px; }
"""


def _numeric(value: Any) -> bool:
    return isinstance(value, int | float) and not isinstance(value, bool)


def to_html(book: Book, *, issued_at: datetime | None = None) -> str:
    e = html.escape
    at = (issued_at or datetime.now(TUNIS)).astimezone(TUNIS)
    widest = max((len(s.head) for s in book.sheets), default=1)
    orientation = "landscape" if widest > 6 else "portrait"
    size = "8" if widest > 10 else "9" if widest > 6 else "9.5"
    parts: list[str] = []
    for sheet in book.sheets:
        shown = sheet.rows[:PDF_MAX_ROWS]
        head = "".join(f"<th>{e(h)}</th>" for h in sheet.head)
        body = "".join(
            "<tr>"
            + "".join(f'<td{" class=num" if _numeric(v) else ""} dir="auto">{e(text(v))}</td>' for v in row)
            + "</tr>"
            for row in shown
        )
        empty = f'<tr><td colspan="{max(len(sheet.head), 1)}">—</td></tr>'
        cut = (
            f'<div class="cut">يعرض هذا الملف أول {len(shown)} سطرا من {len(sheet.rows)}؛ '
            "ملفا CSV وExcel يحملان كل الأسطر.</div>"
            if len(sheet.rows) > len(shown)
            else ""
        )
        title = f"<h2>{e(sheet.title)}</h2>" if len(book.sheets) > 1 or sheet.title != book.title else ""
        parts.append(f"{title}<table><thead><tr>{head}</tr></thead><tbody>{body or empty}</tbody></table>{cut}")
    count = sum(len(s.rows) for s in book.sheets)
    sub = " · ".join(x for x in (book.subtitle, f"{count} سطرا", at.strftime("%d/%m/%Y %H:%M")) if x)
    return (
        '<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">'
        f"<title>{e(book.title)}</title><style>{_CSS % {'orientation': orientation, 'size': size}}</style></head><body>"
        '<div class="head"><div>الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية</div>'
        '<div style="text-align:left">ء-حماية<br>e-Himaya</div></div>'
        f'<h1>{e(book.title)}</h1><div class="sub">{e(sub)}</div>{"".join(parts)}</body></html>'
    )


def to_pdf(book: Book, *, footer: list[str] | None = None) -> bytes:
    from weasyprint import HTML

    from app.core import print_footer

    page = to_html(book)
    lines = footer if footer is not None else [f"ء-حماية · {book.title}"]
    page = print_footer.apply(page, lines)
    pdf: bytes = HTML(string=page).write_pdf()
    return pdf


def render(book: Book, fmt: Format) -> bytes:
    if fmt == "csv":
        return to_csv(book)
    if fmt == "xlsx":
        return to_xlsx(book)
    if fmt == "pdf":
        return to_pdf(book)
    raise ValueError(fmt)


# ---------------------------------------------------------------- from a workbook a route already builds


def book_from_xlsx(data: bytes, title: str, subtitle: str = "") -> Book:
    """The sheets of a finished workbook (values only), the first non-empty row of each as its head: a route that
    builds its own workbook reaches CSV and PDF without writing the table twice."""
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(data), read_only=True, data_only=True)
    sheets: list[Sheet] = []
    for ws in wb.worksheets:
        rows = [list(r) for r in ws.iter_rows(values_only=True)]
        while rows and all(v is None for v in rows[-1]):
            rows.pop()
        rows = [r for r in rows if any(v is not None for v in r)]
        if not rows:
            continue
        width = max(len(r) for r in rows)
        rows = [r + [None] * (width - len(r)) for r in rows]
        # A title line above the head (one filled cell over a wider table) stays a line of its own.
        lead: list[list[Any]] = []
        while len(rows) > 1 and sum(v is not None for v in rows[0]) == 1 and width > 1:
            lead.append(rows.pop(0))
        head = [text(v) for v in rows[0]]
        name = " · ".join([ws.title, *(text(next(v for v in r if v is not None)) for r in lead)])
        sheets.append(Sheet(name, head, rows[1:]))
    wb.close()
    return Book(title, sheets, subtitle)


# ---------------------------------------------------------------- the response


def response(content: bytes, fmt: str, stem: str, headers: dict[str, str] | None = None) -> Response:
    safe = "".join(c if c.isascii() and (c.isalnum() or c in "-_.") else "-" for c in stem).strip("-") or "e-himaya"
    return Response(
        content,
        media_type=MEDIA_TYPES[fmt],
        headers={
            "Content-Disposition": f'attachment; filename="{safe}.{fmt}"',
            "Cache-Control": "no-store",
            **(headers or {}),
        },
    )


def respond(book: Book, fmt: Format, stem: str) -> Response:
    return response(render(book, fmt), fmt, stem)


def convert(xlsx: bytes, fmt: Format, stem: str, title: str, subtitle: str = "") -> Response:
    """A route's own workbook in the format asked: as is for Excel, through ``book_from_xlsx`` for CSV and PDF."""
    if fmt == "xlsx":
        return response(xlsx, fmt, stem)
    return respond(book_from_xlsx(xlsx, title, subtitle), fmt, stem)
