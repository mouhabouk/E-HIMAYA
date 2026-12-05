"""The four seams the connected national flood exercise found between stages built in separate pull requests
(additions/43-scenario-reports, report 14; Yamen approved the four recommendations on 2026-12-05).

1. A decision of the national committee on the national axis enters the register as central (it was refused by
   ``ck_document_level``: a 500).
2. A crew asks for a boat and divers as backup in a flood.
3. A final closing brings the gouvernorats of the axis back to the «normal» operational level (the committees, whose
   gate closed with the axis, could no longer lower it), unless the commander keeps them or another axis covers them.
4. The lesson of an intervention's closing evaluation is in the lessons register, and a crisis axis deposits the
   lessons of its attached interventions into its national memory draft.
"""

import secrets
import uuid

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from tests.scopehelpers import unit_with_resource
from tests.test_crew import Staff, write
from tests.test_crew_field import _mission
from tests.test_crisis import NABEUL, SOUSSE, URL, commander, incident, open_regional, room

STAFF = "/api/v1/staff"


async def _no_open_axis() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE crisis.axis SET status = 'closed', closure = 'final', closed_at = now() WHERE status = 'open'")
        )


async def _level(client: httpx.AsyncClient, staff: Staff, code: int) -> str:
    rows = (await client.get(f"{STAFF}/levels", headers=commander(staff))).json()
    return next(r["level"] for r in rows if r["gouvernorat_code"] == code)


async def test_national_committee_decision_on_the_national_axis_is_central(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    axis = await open_regional(client, staff)
    root = await client.post(
        f"{URL}/axes/{axis['id']}/escalate",
        json={"gouvernorats": [SOUSSE], "reason": "امتداد الفيضانات"},
        headers=commander(staff),
    )
    assert root.status_code == 200, root.text
    r = await client.post(
        f"{URL}/axes/{root.json()['id']}/directives",
        json={
            "kind": "decision",
            "category": "evacuation",
            "body": "تسخير زورقين لإجلاء حي الوفاء",
            "executor": "central",
        },
        headers=staff(["central_committee"], gouvernorat=None),
    )
    assert r.status_code == 201, r.text
    async with get_system_sessionmaker()() as s:
        level, code, issuer = (
            await s.execute(
                text("SELECT level, gouvernorat_code, issuer FROM register.document WHERE directive_id = :d"),
                {"d": r.json()["id"]},
            )
        ).one()
    assert (level, code, issuer) == ("central", None, "اللجنة الوطنية")
    await client.post(
        f"{URL}/axes/{root.json()['id']}/close", json={"summary": "انتهت الفيضانات"}, headers=commander(staff)
    )


async def test_a_crew_asks_for_a_boat_and_divers(client: httpx.AsyncClient, staff: Staff) -> None:
    leader, path, _, _ = await _mission(client, staff)
    r = await leader.post(f"{path}/situation", write(category="flood", severity=4, backup_kinds=["boat", "divers"]))
    assert r.status_code == 200, r.text
    assert r.json()["field_report"]["backup_kinds"] == ["boat", "divers"]


async def test_a_final_closing_brings_the_levels_back_to_normal(client: httpx.AsyncClient, staff: Staff) -> None:
    await _no_open_axis()
    levels = {"gouvernorat_codes": [NABEUL], "level": "crisis", "reason": "فيضانات"}
    for keep in (True, False):
        assert (
            await client.post(f"{STAFF}/levels", json=levels, headers=staff(["operator"], NABEUL))
        ).status_code == 200
        axis = await open_regional(client, staff)
        r = await client.post(
            f"{URL}/axes/{axis['id']}/close",
            json={"summary": "انحسار المياه نهائيا", "reset_levels": not keep},
            headers=commander(staff),
        )
        assert r.status_code == 200, r.text
        assert await _level(client, staff, NABEUL) == ("crisis" if keep else "normal")

    # A partial closing keeps the level (the crisis may come back), and so does another axis still open there.
    assert (await client.post(f"{STAFF}/levels", json=levels, headers=staff(["operator"], NABEUL))).status_code == 200
    first, other = (
        await open_regional(client, staff),
        await open_regional(client, staff, name="فيضانات نابل، الموجة الثانية"),
    )
    r = await client.post(
        f"{URL}/axes/{first['id']}/close",
        json={"summary": "انحسار مؤقت للمياه", "final": False},
        headers=commander(staff),
    )
    assert r.status_code == 200 and await _level(client, staff, NABEUL) == "crisis"
    r = await client.post(
        f"{URL}/axes/{first['id']}/close", json={"summary": "انتهت الموجة الأولى"}, headers=commander(staff)
    )
    assert r.status_code == 200 and await _level(client, staff, NABEUL) == "crisis"
    r = await client.post(
        f"{URL}/axes/{other['id']}/close", json={"summary": "انتهت الموجة الثانية"}, headers=commander(staff)
    )
    assert r.status_code == 200 and await _level(client, staff, NABEUL) == "normal"


async def test_incident_lessons_reach_the_register_and_the_axis_memory(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    await _no_open_axis()
    word = f"زوارق-{uuid.uuid4().hex[:6]}"
    axis = await open_regional(client, staff)
    attached = await incident(session)
    await session.commit()
    r = await client.post(f"{URL}/axes/{axis['id']}/incidents", json={"incident_id": attached}, headers=room(staff))
    assert r.status_code == 204, r.text
    r = await client.post(
        f"{STAFF}/incidents/{attached}/close",
        json={"outcome": "resolved", "summary": "إنقاذ ثمانية أشخاص", "lessons": f"تموضع {word} مسبقا قرب الأودية"},
        headers=staff(["field_commander"], NABEUL),
    )
    assert r.status_code == 200, r.text

    reader = staff(["ops_manager"], NABEUL)
    rows = (await client.get(f"{STAFF}/memory/lessons", params={"q": word, "state": "all"}, headers=reader)).json()
    rows = rows if isinstance(rows, list) else rows["items"]
    assert [(x["source"], x["parent_id"], x["deposited_at"]) for x in rows] == [("incident", attached, None)]

    r = await client.post(
        f"{URL}/axes/{axis['id']}/close", json={"summary": "انتهت الفيضانات"}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    r = await client.post(f"{URL}/axes/{axis['id']}/lessons/deposit", headers=commander(staff))
    assert r.status_code == 200 and r.json()["deposited"] == 1, r.text
    memory = (await client.get(f"{STAFF}/memory/{r.json()['memory_id']}", headers=commander(staff))).json()
    assert word in memory["lessons"]["ar"]
    rows = (await client.get(f"{STAFF}/memory/lessons", params={"q": word, "state": "all"}, headers=reader)).json()
    rows = rows if isinstance(rows, list) else rows["items"]
    assert rows[0]["deposited_at"] and rows[0]["memory_id"] == r.json()["memory_id"]

    # Deposited alone from the register, an intervention outside any axis gets a memory draft of its own.
    lone = await incident(session, code=NABEUL)
    await session.commit()
    await client.post(
        f"{STAFF}/incidents/{lone}/close",
        json={"outcome": "resolved", "summary": "تدخل خارج المحاور", "lessons": f"درس منفرد {word}"},
        headers=staff(["field_commander"], NABEUL),
    )
    r = await client.post(
        f"{STAFF}/memory/lessons/deposit", json={"source": "incident", "parent_id": lone}, headers=reader
    )
    assert r.status_code == 200 and r.json()["deposited"] == 1, r.text


async def test_air_means_are_asked_for_registered_and_named_after_their_owner(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    """Report 15 (ح1): a crew asks for a water bomber and a helicopter; the fleet registers them, lent by a body."""
    leader, path, _, _ = await _mission(client, staff)
    r = await leader.post(
        f"{path}/situation", write(category="fire", severity=4, backup_kinds=["water_bomber", "helicopter"])
    )
    assert r.status_code == 200, r.text
    assert r.json()["field_report"]["backup_kinds"] == ["water_bomber", "helicopter"]
    jendouba = staff(["operator"], gouvernorat=32)
    body = await client.post(
        "/api/v1/staff/liaison/bodies",
        json={
            "category": "international",
            "name": f"الحماية المدنية الجزائرية {secrets.token_hex(3)} [SIM]",
            "country": "DZ",
        },
        headers=jendouba,
    )
    assert body.status_code == 201, body.text
    plane = await unit_with_resource(client, staff, 32, {"lat": 36.5, "lon": 8.78}, kind="water_bomber")
    assert plane["kind"] == "water_bomber" and plane["owner_body_id"] is None
    fleet = staff(["maintenance_officer"], gouvernorat=32)
    edit = {k: plane[k] for k in ("unit_id", "kind", "label", "status")} | {"version": plane["version"]}
    r = await client.put(
        f"/api/v1/staff/resources/{plane['id']}", json=edit | {"owner_body_id": body.json()["id"]}, headers=fleet
    )
    assert r.status_code == 200, r.text
    assert r.json()["owner_body_name"] == body.json()["name"]
    bad = edit | {"version": r.json()["version"], "owner_body_id": "00000000-0000-0000-0000-000000000001"}
    r = await client.put(f"/api/v1/staff/resources/{plane['id']}", json=bad, headers=fleet)
    assert (r.status_code, r.json()["detail"]) == (422, "unknown_body")
    # Report 15 (ح5): the foreign team's vehicle, sent to an intervention, names its owner on the assignment.
    from tests.test_crew import new_report

    report = await new_report(client, {"lat": 36.5 + secrets.randbelow(500) / 100_000, "lon": 8.78, "accuracy_m": 10.0})
    r = await client.post(
        f"{STAFF}/reports/{report['id']}/incident",
        json={"action": "new", "override_reason": "حادث منفصل للاختبار"},
        headers=jendouba,
    )
    assert r.status_code == 200, r.text
    incident_id = r.json()["incident_id"]
    r = await client.post(
        f"{STAFF}/incidents/{incident_id}/assignments", json={"resource_id": plane["id"]}, headers=jendouba
    )
    assert r.status_code == 201, r.text
    assert r.json()["resource"]["owner_body_name"] == body.json()["name"]


async def test_an_earthquake_is_reported_and_classified_under_its_own_name(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    """Report 16 (ز1): the citizen reports an earthquake; the intervention keeps the category and its classes."""
    from tests.test_crew import new_report
    from tests.test_operations import random_place

    place = random_place()
    report = await new_report(client, place, category="earthquake", text="[SIM] انهيار جزئي لعمارة بعد هزة")
    assert report["category"] == "earthquake"
    r = await client.post(
        f"/api/v1/staff/reports/{report['id']}/incident",
        json={"action": "new", "override_reason": "حادث منفصل للاختبار"},
        headers=staff(["operator"]),
    )
    assert r.status_code == 200, r.text
    incident_id = r.json()["incident_id"]
    path = f"/api/v1/staff/incidents/{incident_id}"
    r = await client.patch(path, json={"classification": "building_collapse"}, headers=staff(["operator"]))
    assert r.status_code == 200 and r.json()["category"] == "earthquake"
    r = await client.patch(path, json={"classification": "forest_fire"}, headers=staff(["operator"]))
    assert r.json()["detail"] == "invalid_classification"
    labels = {c["code"]: c["label"] for c in (await client.get("/api/v1/reports/categories")).json()}
    assert labels["earthquake"] == "زلزال"
