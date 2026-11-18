"""The export rule (Yamen 2026-11-18, «قاعدة التصدير»): every table, list or report of the platform is exported as
CSV, Excel and PDF, with the same buttons and the same renderer on every surface.

* The renderer (``app.core.table_export``): the three formats of one table, Arabic kept, formulas kept as text.
* Every export route of the API offers the three formats; a route left out says why in ``NOT_TABULAR``.
* The table a screen computes itself goes through ``POST /exports/table`` (audited, any staff member).
"""

import io
import re
from collections.abc import Callable
from pathlib import Path
from typing import Any, get_args

import httpx
from openpyxl import load_workbook

from app.core import table_export
from app.main import app
from app.modules.analytics import domain as analytics_domain

THREE = {"csv", "xlsx", "pdf"}
WORDS = ("export", ".xlsx", ".csv")
# Routes named «export» that hand over a document, not a table, with the reason.
NOT_TABULAR = {
    # The person's own data under the law on personal data (2004-63): a machine-readable JSON archive by design.
    ("GET", "/api/v1/me/export"),
}


def _book() -> table_export.Book:
    return table_export.Book(
        "جرد الآليات",
        [
            table_export.Sheet(
                "الآليات", ["الولاية", "العدد", "ملاحظة"], [["تونس", 3, "=SUM(A1)"], ["أريانة", 1.5, None]]
            ),
            table_export.Sheet("المعدات", ["البند"], [["مضخة"]]),
        ],
        "[SIM] تجربة",
    )


def test_the_three_formats_of_one_table() -> None:
    book = _book()
    csv = table_export.render(book, "csv").decode("utf-8")
    assert csv.startswith("﻿")
    assert "تونس,3,'=SUM(A1)" in csv
    assert "المعدات" in csv
    xlsx = table_export.render(book, "xlsx")
    wb = load_workbook(io.BytesIO(xlsx))
    assert wb.sheetnames == ["الآليات", "المعدات"]
    ws = wb["الآليات"]
    assert ws.sheet_view.rightToLeft
    assert [c.value for c in ws[2]] == ["تونس", 3, "'=SUM(A1)"]
    pdf = table_export.render(book, "pdf")
    assert pdf.startswith(b"%PDF-")
    assert table_export.FORMATS == ("csv", "xlsx", "pdf")


def test_a_workbook_a_route_builds_reaches_csv_and_pdf() -> None:
    again = table_export.book_from_xlsx(table_export.to_xlsx(_book()), "جرد الآليات")
    assert [s.title for s in again.sheets] == ["الآليات", "المعدات"]
    assert again.sheets[0].head == ["الولاية", "العدد", "ملاحظة"]
    assert again.sheets[0].rows[0][:2] == ["تونس", 3]
    response = table_export.convert(table_export.to_xlsx(_book()), "csv", "x/../جرد", "جرد")
    assert response.media_type == "text/csv; charset=utf-8"
    # The file name keeps only safe characters.
    assert re.fullmatch(r'attachment; filename="[A-Za-z0-9._-]+\.csv"', response.headers["content-disposition"])


def test_a_long_table_prints_its_first_rows_and_says_so() -> None:
    rows = [[i] for i in range(table_export.PDF_MAX_ROWS + 5)]
    page = table_export.to_html(table_export.single("t", ["n"], rows))
    assert f"أول {table_export.PDF_MAX_ROWS} سطرا" in page


def _formats(schema: dict[str, Any], comps: dict[str, Any]) -> set[str]:
    if "$ref" in schema:
        schema = comps[schema["$ref"].split("/")[-1]]
    out: set[str] = set()
    for key in ("anyOf", "oneOf", "allOf"):
        for sub in schema.get(key, []):
            out |= _formats(sub, comps)
    out |= set(schema.get("enum", []))
    if "const" in schema:
        out.add(schema["const"])
    m = re.fullmatch(r"\^\(([a-z|]+)\)\$", schema.get("pattern", ""))
    if m:
        out |= set(m.group(1).split("|"))
    return out


def test_every_export_route_offers_the_three_formats() -> None:
    spec = app.openapi()
    comps = spec["components"]["schemas"]
    missing = []
    seen = 0
    for path, ops in spec["paths"].items():
        if not any(w in path for w in WORDS):
            continue
        for method, op in ops.items():
            if (method.upper(), path) in NOT_TABULAR:
                continue
            seen += 1
            found: set[str] = set()
            for p in op.get("parameters", []):
                if p["name"] in ("format", "fmt"):
                    found |= _formats(p["schema"], comps)
            body = op.get("requestBody", {}).get("content", {}).get("application/json", {}).get("schema")
            if body:
                body = comps[body["$ref"].split("/")[-1]] if "$ref" in body else body
                if "format" in body.get("properties", {}):
                    found |= _formats(body["properties"]["format"], comps)
            if not THREE <= found:
                missing.append((method.upper(), path, sorted(found)))
    assert seen >= 15
    assert not missing, f"export routes without CSV, Excel and PDF: {missing}"


def test_the_reports_of_the_repository_take_the_three_formats() -> None:
    assert set(get_args(analytics_domain.ReportFormat)) == THREE
    assert THREE <= set(analytics_domain.CONTENT_TYPES)


async def test_the_table_of_a_screen_as_a_file(client: httpx.AsyncClient, staff: Callable[..., dict[str, str]]) -> None:
    body = {
        "format": "xlsx",
        "name": "inspections-places",
        "title": "الأماكن المتفقدة",
        "sheets": [
            {"title": "الأماكن", "head": ["المكان", "العلامة"], "rows": [["مركز أريانة", 87.5], ["=1+1", None]]}
        ],
    }
    url = "/api/v1/staff/exports/table"
    assert (await client.post(url, json=body)).status_code == 401
    headers = staff(["operator"])
    for fmt in THREE:
        r = await client.post(url, json={**body, "format": fmt}, headers=headers)
        assert r.status_code == 200, r.text
        assert r.headers["content-type"].startswith(table_export.MEDIA_TYPES[fmt].split(";")[0])
        assert r.headers["content-disposition"] == f'attachment; filename="e-himaya-inspections-places.{fmt}"'
    r = await client.post(url, json=body, headers=headers)
    ws = load_workbook(io.BytesIO(r.content)).active
    assert ws is not None
    assert [c.value for c in ws[3]] == ["'=1+1", None]
    bad = {**body, "name": "../etc"}
    assert (await client.post(url, json=bad, headers=headers)).status_code == 422
    word = {**body, "format": "docx"}
    assert (await client.post(url, json=word, headers=headers)).status_code == 422


ROOT = Path(__file__).resolve().parents[3]
SURFACES = ("apps/dashboard/src", "apps/portal/src", "apps/mobile/lib")
# A file made by hand in the browser or the app instead of the shared export.
HAND_MADE = re.compile(r"new Blob\([^)]*text/csv|\btoCsv\(|\bexportCsv\(|statsCsv\(|ListToCsvConverter|'text/csv'")
EXPORT_CALL = re.compile(r"requestRaw\(`[^`]*/export`")


def _sources() -> list[Path]:
    out: list[Path] = []
    for base in SURFACES:
        for path in (ROOT / base).rglob("*"):
            if path.suffix in (".ts", ".tsx", ".dart") and ".test." not in path.name and "/test/" not in str(path):
                out.append(path)
    return out


def test_no_surface_makes_a_table_file_by_hand() -> None:
    """The dashboard, the portal and the apps hand a table to the shared export (the three buttons of
    ``ExportButtons`` and ``POST /exports/table``), never a CSV of their own."""
    found = [
        f"{p.relative_to(ROOT)}:{n}"
        for p in _sources()
        for n, line in enumerate(p.read_text(encoding="utf-8").splitlines(), 1)
        if HAND_MADE.search(line)
    ]
    assert not found, found


def test_every_export_call_of_the_dashboard_takes_the_three_formats() -> None:
    lib = ROOT / "apps/dashboard/src/lib"
    loose = [
        p.name
        for p in lib.glob("*.ts")
        if EXPORT_CALL.search(text := p.read_text(encoding="utf-8")) and "from \"./exports\"" not in text
    ]
    assert not loose, loose
    buttons = (ROOT / "apps/dashboard/src/components/ExportButtons.tsx").read_text(encoding="utf-8")
    assert "EXPORT_FORMATS.map" in buttons
    formats = (lib / "exports.ts").read_text(encoding="utf-8")
    assert 'EXPORT_FORMATS = ["csv", "xlsx", "pdf"] as const' in formats
