"""The summary of a crisis axis exported on demand (Yamen 2026-12-04: «تصدير حوصلة أزمة في صيغة PDF»): built by
the reports engine from the axis itself, open or closed, in PDF, Excel and CSV, with no personal name."""

import io

import httpx
from openpyxl import load_workbook

from tests.test_crisis import URL, Staff, commander, governor, open_regional, room


async def test_crisis_summary_in_three_formats(client: httpx.AsyncClient, staff: Staff) -> None:
    axis = await open_regional(client, staff)
    path = f"{URL}/axes/{axis['id']}/summary/export"
    r = await client.get(path, params={"format": "pdf"}, headers=room(staff))
    assert r.status_code == 200, r.text
    assert r.headers["content-type"] == "application/pdf" and r.content.startswith(b"%PDF")

    r = await client.post(
        f"{URL}/axes/{axis['id']}/close", json={"summary": "انحسار المياه وعودة الأهالي"}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    r = await client.get(path, params={"format": "xlsx", "lang": "fr"}, headers=governor(staff))
    assert r.status_code == 200, r.text
    book = load_workbook(io.BytesIO(r.content))
    cells = [str(c) for ws in book.worksheets for row in ws.iter_rows(values_only=True) for c in row if c]
    assert "انحسار المياه وعودة الأهالي" in cells and any("Clos définitivement" in c for c in cells)
    # Who closed it is not printed.
    assert not any("رئيس" in c for c in cells if c != axis["name"])
    r = await client.get(path, params={"format": "csv"}, headers=room(staff))
    assert r.status_code == 200 and "text/csv" in r.headers["content-type"]
