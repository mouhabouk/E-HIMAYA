"""A closed crisis axis, a national memory for the partner bodies (Yamen 2026-12-04, 0157).

«The axis stays open until the commander closes it himself, and he opens it when he is asked, read-only, for
reference: a national memory for the bodies.» The end of the national crisis leaves the axis open; once the commander
closes it, he opens it to the body that asked (or to all the bodies), and the body reads its closing record in its
window, never another body's opening; the opening is withdrawn with its reason, never deleted."""

import httpx

from tests.test_body_push import _as, _inside, _member
from tests.test_crisis import URL, Staff, commander, open_regional, room
from tests.test_crisis_board import new_body

BODY = "/api/v1/staff/body"


async def test_closed_axis_opened_to_the_body_that_asked(client: httpx.AsyncClient, staff: Staff) -> None:
    guard, health = await new_body("[SIM] الحرس البحري"), await new_body("[SIM] الصحة")
    for b in (guard, health):
        await _inside(b)
    guard_member, health_member = await _member(guard, None), await _member(health, None)
    axis = await open_regional(client, staff)
    shares = f"{URL}/axes/{axis['id']}/shares"
    ask = {"body_id": guard, "request": "طلب الحرس البحري بالهاتف"}

    # An open axis is not a memory yet.
    r = await client.post(shares, json=ask, headers=commander(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "axis_not_closed")
    r = await client.post(f"{URL}/axes/{axis['id']}/close", json={"summary": "انحسار المياه"}, headers=commander(staff))
    assert r.status_code == 200, r.text

    # The commander alone opens it; once per body.
    assert (await client.post(shares, json=ask, headers=room(staff))).status_code == 403
    r = await client.post(shares, json=ask, headers=commander(staff))
    assert r.status_code == 201, r.text
    opened = r.json()
    assert opened["body_name"] == "[SIM] الحرس البحري" and opened["status"] == "shared"
    again = await client.post(shares, json=ask, headers=commander(staff))
    assert (again.status_code, again.json()["detail"]) == (409, "already_shared")

    # The body reads the closing record, read-only; another body reads nothing of it.
    mine = (await client.get(f"{BODY}/memory", headers=_as(staff, guard_member))).json()["items"]
    entry = next(i for i in mine if i["axis_id"] == axis["id"])
    assert entry["summary"] == "انحسار المياه" and entry["closed_at"] and "incidents" in entry["figures"]
    theirs = (await client.get(f"{BODY}/memory", headers=_as(staff, health_member))).json()["items"]
    assert axis["id"] not in [i["axis_id"] for i in theirs]
    for fmt in ("csv", "xlsx", "pdf"):
        exported = await client.get(f"{BODY}/memory/export", params={"format": fmt}, headers=_as(staff, guard_member))
        assert exported.status_code == 200, (fmt, exported.text)
        exported = await client.get(f"{shares}/export", params={"format": fmt}, headers=commander(staff))
        assert exported.status_code == 200, (fmt, exported.text)

    # The axis itself changes no more.
    r = await client.patch(
        f"{URL}/axes/{axis['id']}", json={"name": "تعديل بعد الإغلاق", "version": 9}, headers=commander(staff)
    )
    assert r.status_code == 409

    # Withdrawn with its reason, kept in the list; a withdrawn opening changes no more.
    withdraw = f"{shares}/{opened['id']}/withdraw"
    r = await client.post(withdraw, json={"reason": "انتهى الغرض"}, headers=commander(staff))
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    assert (await client.post(withdraw, json={"reason": "مرة ثانية"}, headers=commander(staff))).status_code == 409
    mine = (await client.get(f"{BODY}/memory", headers=_as(staff, guard_member))).json()["items"]
    assert axis["id"] not in [i["axis_id"] for i in mine]
    listed = (await client.get(shares, params={"withdrawn": True}, headers=room(staff))).json()
    assert [s["status"] for s in listed] == ["withdrawn"]

    # Opened to all the bodies: every body reads it.
    r = await client.post(shares, json={"request": "قرار القائد: ذاكرة للجميع"}, headers=commander(staff))
    assert r.status_code == 201 and r.json()["body_id"] is None
    theirs = (await client.get(f"{BODY}/memory", headers=_as(staff, health_member))).json()["items"]
    assert axis["id"] in [i["axis_id"] for i in theirs]


async def test_partial_closing_is_reopened_by_the_commander(client: httpx.AsyncClient, staff: Staff) -> None:
    """Yamen 2026-12-04: «يغلق محور الأزمة جزئيا أو نهائيا»: an epidemic with no new case is closed partially and
    reopened when a case appears; a fire brought under control is closed finally and never reopened. Both are
    read-only while closed and both can be opened to the bodies as memory."""
    axis = await open_regional(client, staff)
    path = f"{URL}/axes/{axis['id']}"
    r = await client.post(
        f"{path}/close", json={"summary": "لا إصابات جديدة منذ أسبوعين", "final": False}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    closed = r.json()
    assert closed["status"] == "closed" and closed["closure"] == "partial" and closed["can_reopen"] is True
    # Read-only while closed, like any closed axis.
    r = await client.patch(
        path, json={"name": "تعديل بعد الإغلاق", "version": closed["version"]}, headers=commander(staff)
    )
    assert r.status_code == 409
    # Only the commander orders the reopening, with its reason.
    reason = {"reason": "ظهور حالة إصابة جديدة بعد شهرين"}
    assert (await client.post(f"{path}/reopen", json=reason, headers=room(staff))).status_code == 403
    r = await client.post(f"{path}/reopen", json=reason, headers=commander(staff))
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "open" and r.json()["closure"] is None
    detail = (await client.get(path, headers=commander(staff))).json()
    assert "reopened" in [e["kind"] for e in detail["timeline"]]
    memory_id = detail["axis"]["memory_id"]

    # Closed again partially, then made final: never reopened, one memory draft kept.
    again = {"summary": "انحسار الموجة الثانية نهائيا", "final": False}
    assert (await client.post(f"{path}/close", json=again, headers=commander(staff))).status_code == 200
    r = await client.post(f"{path}/close", json={**again, "final": True}, headers=commander(staff))
    assert r.status_code == 200 and r.json()["closure"] == "final" and r.json()["can_reopen"] is False
    assert r.json()["memory_id"] == memory_id
    # Audit 2026-12-05, item 2: the national memory took the second closing as a section of its own.
    entry = (await client.get(f"/api/v1/staff/memory/{memory_id}", headers=commander(staff))).json()
    assert "انحسار الموجة الثانية نهائيا" in entry["summary"]["ar"]
    assert "لا إصابات جديدة منذ أسبوعين" in entry["summary"]["ar"]
    r = await client.post(f"{path}/reopen", json=reason, headers=commander(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "axis_closed_final")
