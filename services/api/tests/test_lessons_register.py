"""Self-audit on duplication, item 6: one register of the lessons and recommendations of every source (crisis axis,
securing, register document, inspection, virtual exercise), and every source deposits into the national memory."""

from typing import Any

import httpx

from tests.test_securings import URL as SECURINGS
from tests.test_securings import new_securing, room

Staff = Any
URL = "/api/v1/staff/memory/lessons"


async def test_one_register_and_every_source_reaches_the_memory(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = room(staff)
    manager = staff(["ops_manager"], 61, name="مدير القاعة")
    x = await new_securing(client, operator, title="حضور وقائي في المهرجان [SIM]")
    for body in (
        {"kind": "worked", "text": "تمركز سيارة الإسعاف عند المدخل الرئيسي [SIM]"},
        {"kind": "recommendation", "text": "إضافة مخرج نجدة ثان للملعب [SIM]", "owner": "البلدية"},
    ):
        r = await client.post(f"{SECURINGS}/{x['id']}/lessons", json=body, headers=operator)
        assert r.status_code == 201, r.text

    # The register reads the securing's lessons with their source and record.
    rows = (await client.get(URL, params={"source": "securing", "parent_id": x["id"]}, headers=manager)).json()
    assert {r["kind"] for r in rows} == {"lesson", "recommendation"}
    assert all(r["source"] == "securing" and r["parent_label"].startswith(x["ref"]) for r in rows)
    rec = next(r for r in rows if r["kind"] == "recommendation")
    assert rec["status"] == "open" and rec["owner"] == "البلدية" and rec["deposited_at"] is None
    # Search, and the three formats of the export.
    found = (await client.get(URL, params={"q": "مخرج نجدة ثان"}, headers=manager)).json()
    assert rec["id"] in {r["id"] for r in found}
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{URL}/export", params={"format": fmt, "source": "securing"}, headers=manager)
        assert r.status_code == 200, (fmt, r.text)

    # Deposited into the national memory: a draft of its own, written again on a new deposit.
    r = await client.post(f"{URL}/deposit", json={"source": "securing", "parent_id": x["id"]}, headers=manager)
    assert r.status_code == 200, r.text
    memory_id = r.json()["memory_id"]
    assert r.json()["deposited"] == 2
    entry = (await client.get(f"/api/v1/staff/memory/{memory_id}", headers=manager)).json()
    assert "مخرج نجدة ثان" in entry["recommendations"]["ar"] and "سيارة الإسعاف" in entry["lessons"]["ar"]
    rows = (await client.get(URL, params={"source": "securing", "parent_id": x["id"]}, headers=manager)).json()
    assert all(r["deposited_at"] and r["memory_id"] == memory_id for r in rows)
    again = await client.post(f"{URL}/deposit", json={"source": "securing", "parent_id": x["id"]}, headers=manager)
    assert again.json()["memory_id"] == memory_id

    # The room's operator may read the register but not write the memory; a record with nothing is refused.
    r = await client.post(f"{URL}/deposit", json={"source": "securing", "parent_id": x["id"]}, headers=operator)
    assert r.status_code == 403
    empty = await new_securing(client, operator, title="ندوة بلا دروس [SIM]", type_key="seminar")
    r = await client.post(f"{URL}/deposit", json={"source": "securing", "parent_id": empty["id"]}, headers=manager)
    assert r.status_code == 422 and r.json()["detail"] == "no_lessons"
