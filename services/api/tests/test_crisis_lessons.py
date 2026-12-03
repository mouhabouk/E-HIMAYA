"""After the crisis (0149): the lessons learned and recommendations of an axis, followed after it closes (owner,
deadline, status, proof; dropped with its reason, never deleted), exported in three formats and deposited into the
national memory draft written at the closing."""

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from tests.test_crisis import SOUSSE, URL, Staff, commander, governor, incident, open_regional, room


async def _national_axis(client: httpx.AsyncClient, staff: Staff, session: AsyncSession) -> str:
    axis = await open_regional(client, staff, level=4)
    attached = await incident(session)
    assert (
        await client.post(f"{URL}/axes/{axis['id']}/incidents", json={"incident_id": attached}, headers=room(staff))
    ).status_code == 204
    root = await client.post(
        f"{URL}/axes/{axis['id']}/escalate",
        json={"gouvernorats": [SOUSSE], "reason": "امتداد الفيضانات"},
        headers=commander(staff),
    )
    assert root.status_code == 200, root.text
    return str(root.json()["id"])


async def test_lessons_followed_after_closing_and_deposited(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    axis_id = await _national_axis(client, staff, session)
    lessons_url = f"{URL}/axes/{axis_id}/lessons"

    # Deposit waits for the closing.
    assert (await client.post(f"{lessons_url}/deposit", headers=commander(staff))).status_code == 409

    # A governor reads, but does not write.
    lesson = {"kind": "lesson", "text": "التنسيق مع الحرس الوطني تأخّر ساعتين", "owner": "قاعة العمليات"}
    assert (await client.post(lessons_url, json=lesson, headers=governor(staff))).status_code == 403
    added = await client.post(lessons_url, json=lesson, headers=commander(staff))
    assert added.status_code == 201, added.text
    lesson_id = added.json()["id"]
    reco = {"kind": "recommendation", "text": "خط اتصال مباشر مع الحرس الوطني", "due_on": "2026-01-01"}
    reco_id = (await client.post(lessons_url, json=reco, headers=commander(staff))).json()["id"]
    dropped = {"kind": "recommendation", "text": "توصية مكررة لا لزوم لها"}
    drop_id = (await client.post(lessons_url, json=dropped, headers=commander(staff))).json()["id"]

    # The axis closes: the lessons stay open to follow-up.
    closed = await client.post(
        f"{URL}/axes/{axis_id}/close", json={"summary": "انتهت الأزمة وعادت المياه"}, headers=commander(staff)
    )
    assert closed.status_code == 200, closed.text
    memory_id = closed.json()["memory_id"]

    # Done takes a proof.
    edit = f"{URL}/lessons/{reco_id}"
    assert (await client.patch(edit, json={"status": "done"}, headers=commander(staff))).status_code == 422
    done = await client.patch(edit, json={"status": "done", "proof": "مذكرة عدد 12"}, headers=commander(staff))
    assert done.status_code == 200, done.text
    assert done.json()["status"] == "done" and done.json()["overdue"] is False

    # Dropped with its reason, never deleted; then closed to edits.
    assert (
        await client.post(f"{URL}/lessons/{drop_id}/drop", json={"reason": "x"}, headers=commander(staff))
    ).status_code == 422
    gone = await client.post(
        f"{URL}/lessons/{drop_id}/drop", json={"reason": "مكررة مع غيرها"}, headers=commander(staff)
    )
    assert gone.status_code == 200 and gone.json()["status"] == "dropped"
    assert (
        await client.patch(f"{URL}/lessons/{drop_id}", json={"owner": "أحد"}, headers=commander(staff))
    ).status_code == 409

    listed = (await client.get(lessons_url, headers=governor(staff))).json()
    assert {r["id"] for r in listed} == {lesson_id, reco_id}
    every = (await client.get(lessons_url, params={"dropped": True}, headers=commander(staff))).json()
    assert len(every) == 3
    found = (await client.get(lessons_url, params={"q": "خط اتصال"}, headers=commander(staff))).json()
    assert [r["id"] for r in found] == [reco_id]

    for fmt in ("csv", "xlsx", "pdf"):
        exported = await client.get(f"{lessons_url}/export", params={"format": fmt}, headers=commander(staff))
        assert exported.status_code == 200, (fmt, exported.text)

    # Deposited into the memory draft: dropped ones left out.
    deposited = await client.post(f"{lessons_url}/deposit", headers=commander(staff))
    assert deposited.status_code == 200, deposited.text
    assert deposited.json() == {"memory_id": memory_id, "deposited": 2}
    memory = (await client.get(f"/api/v1/staff/memory/{memory_id}", headers=commander(staff))).json()
    assert "الحرس الوطني تأخّر" in memory["lessons"]["ar"]
    assert "خط اتصال مباشر" in memory["recommendations"]["ar"] and "مكررة" not in memory["recommendations"]["ar"]
    after = (await client.get(lessons_url, headers=commander(staff))).json()
    assert all(r["deposited_at"] for r in after)
