"""The seams the [SIM] Greater Tunis flood exercise found (six gouvernorats: Tunis, Ariana, Ben Arous, Manouba, Nabeul,
Bizerte; 2026-12-05), between stages built in separate pull requests.

1. The seats loop stopped for every axis when a gouvernorat's sub-axis, whose area is the root's wide area, tried to
   attach a neighbouring gouvernorat's intervention (409 ``incident_out_of_axis``). A sub-axis takes its own
   gouvernorat's interventions only, and a national root attaches each one to the sub-axis of its gouvernorat.
2. A directive «for all the bodies» rang, and was given to, the regional directorate of a gouvernorat the crisis does
   not cover. It is for the national bodies and the regional bodies of the axis's gouvernorats.
3. A directive naming a sub-unit of a body was read, and answered for the body, by a member of another sub-unit.
4. A gouvernorat that recovered first leaves the crisis on its own (Yamen 2026-12-05: «نعم يمكن غلق الولاية إذا تعافت
   ولكن جزئيا ... ويمكن العودة في أي وقت»): its part closes partially, its level goes back to «normal», the commander
   brings it back at any time, and the final closing of the crisis makes it final.
5. The national memory names the axis events in Arabic (it showed «opened», «seat_routed»), in Tunis time, with the
   gouvernorats by name.
"""

import uuid
from typing import Any

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from tests.test_crew import Staff
from tests.test_crisis import NABEUL, URL, _key, commander, incident, room  # noqa: F401 - the signing key fixture

BEN_AROUS, BIZERTE, SFAX = 13, 23, 61
STAFF = "/api/v1/staff"
BODY = f"{STAFF}/body"
WIDE = {
    "type": "Polygon",
    "coordinates": [[[9.60, 36.30], [11.10, 36.30], [11.10, 37.40], [9.60, 37.40], [9.60, 36.30]]],
}


def committee(staff: Staff) -> dict[str, str]:
    return staff(["central_committee"], gouvernorat=None)


async def _clean() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE crisis.axis SET status='closed', closure='final', closed_at=now() WHERE status='open'")
        )
        await s.execute(
            text(
                "UPDATE crisis.command_activation SET state='ended', ended_at=now(), end_reason='test' "
                "WHERE state='active'"
            )
        )


async def _crisis(client: httpx.AsyncClient, staff: Staff, session: AsyncSession) -> tuple[str, dict[int, str]]:
    """A Nabeul axis over the whole north-east, escalated to Ben Arous and Bizerte, with crisis management active."""
    await _clean()
    body = {"name": "فيضانات تونس الكبرى [SIM]", "kind": "flood", "level": 3, "gouvernorat_code": NABEUL, "area": WIDE}
    r = await client.post(f"{URL}/axes", json=body, headers=commander(staff))
    assert r.status_code == 201, r.text
    r = await client.post(
        f"{URL}/axes/{r.json()['id']}/escalate",
        json={"gouvernorats": [BEN_AROUS, BIZERTE], "reason": "امتداد الفيضانات"},
        headers=commander(staff),
    )
    assert r.status_code == 200, r.text
    root = r.json()["id"]
    detail = (await client.get(f"{URL}/axes/{root}", headers=commander(staff))).json()["axis"]
    kids = {k["gouvernorat_code"]: k["id"] for k in detail["children"]}
    seed = await incident(session)
    await session.execute(
        text(
            "INSERT INTO crisis.command_activation (incident_id, axis_id, reference, reference_date, activated_by) "
            "VALUES (:i, :a, 'برقية 21', current_date, 'test')"
        ),
        {"i": seed, "a": root},
    )
    await session.commit()
    return root, kids


async def _inside_body(name: str, code: int | None) -> str:
    body_id = uuid.uuid4()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO liaison.body (id, category, name, mode, gouvernorat_code) "
                "VALUES (:id, 'civil', :n, 'inside', :g)"
            ),
            {"id": body_id, "n": name, "g": code},
        )
    return str(body_id)


async def _member(
    staff: Staff, client: httpx.AsyncClient, body_id: str, sub_unit: str | None = None
) -> tuple[dict[str, str], str]:
    account, token = f"acc-{uuid.uuid4().hex[:12]}", f"tok-{uuid.uuid4().hex}"
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO liaison.body_account (body_id, full_name, username, sub_unit, status, account_id, "
                "requested_by, decided_at) VALUES (:b, 'عضو [SIM]', :u, :s, 'active', :a, 'test', now())"
            ),
            {"b": body_id, "u": f"m.{uuid.uuid4().hex[:8]}", "s": sub_unit, "a": account},
        )
    headers = staff(["partner_body"], None, sub=account)
    assert (await client.put(f"{BODY}/device", json={"push_token": token}, headers=headers)).status_code == 204
    return headers, token


async def _rung(token: str) -> int:
    async with get_system_sessionmaker()() as s:
        found = await s.execute(
            text("SELECT 1 FROM notify.outbox WHERE channel = 'staff_push' AND address = :t"), {"t": token}
        )
        return len(found.all())


async def _ids(client: httpx.AsyncClient, staff: Staff, axis_id: str) -> list[str]:
    return [i["id"] for i in (await client.get(f"{URL}/axes/{axis_id}", headers=commander(staff))).json()["incidents"]]


async def test_auto_attach_takes_each_gouvernorat_to_its_own_sub_axis(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    from app.modules.crisis import seats

    root, kids = await _crisis(client, staff, session)
    for axis_id, who in ((root, commander(staff)), (kids[NABEUL], room(staff))):
        r = await client.put(
            f"{URL}/axes/{axis_id}/auto-attach", json={"auto_attach": True, "auto_route": "info"}, headers=who
        )
        assert r.status_code == 200, r.text
    ben_arous = await incident(session, code=BEN_AROUS, lat=36.70, lon=10.27)
    nabeul = await incident(session, lat=36.46, lon=10.74)
    async with get_system_sessionmaker()() as s:
        result: dict[str, Any] = await seats.tick(s)
        await s.commit()
    assert result["attached"] >= 2
    assert ben_arous in await _ids(client, staff, kids[BEN_AROUS])
    assert nabeul in await _ids(client, staff, kids[NABEUL])
    assert ben_arous not in await _ids(client, staff, kids[NABEUL])
    # The suggestions of a sub-axis keep to its gouvernorat too.
    later = await incident(session, code=BEN_AROUS, lat=36.71, lon=10.28)
    sug = (await client.get(f"{URL}/axes/{kids[NABEUL]}/suggestions", headers=room(staff))).json()
    rows = sug if isinstance(sug, list) else sug.get("items", [])
    assert later not in [x["id"] for x in rows]
    await client.post(f"{URL}/axes/{root}/close", json={"summary": "انتهاء الفيضانات [SIM]"}, headers=commander(staff))


async def test_a_directive_for_all_reaches_the_bodies_the_crisis_concerns(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    root, _ = await _crisis(client, staff, session)
    national = await _inside_body("[SIM] الحرس الوطني", None)
    covered = await _inside_body("[SIM] الصحة ببن عروس", BEN_AROUS)
    outside = await _inside_body("[SIM] الصحة بصفاقس", SFAX)
    members = {b: await _member(staff, client, b) for b in (national, covered, outside)}
    r = await client.post(
        f"{URL}/axes/{root}/directives",
        json={
            "kind": "recommendation",
            "category": "support",
            "body": "رفع الجاهزية القصوى [SIM]",
            "executor": "central",
            "bodies_audience": "all",
        },
        headers=committee(staff),
    )
    assert r.status_code == 201, r.text
    directive = r.json()["id"]
    assert await _rung(members[national][1]) == 1
    assert await _rung(members[covered][1]) == 1
    assert await _rung(members[outside][1]) == 0
    seen = {
        b: [d["id"] for d in (await client.get(f"{BODY}/directives", headers=h)).json()["items"]]
        for b, (h, _) in members.items()
    }
    assert directive in seen[national] and directive in seen[covered] and directive not in seen[outside]
    r = await client.post(
        f"{BODY}/directives/{directive}/status", json={"status": "received"}, headers=members[outside][0]
    )
    assert r.status_code == 404
    r = await client.post(
        f"{URL}/directives/{directive}/bodies/{outside}/status", json={"status": "received"}, headers=commander(staff)
    )
    assert (r.status_code, r.json()["detail"]) == (404, "target_not_found")
    await client.post(f"{URL}/axes/{root}/close", json={"summary": "انتهاء الفيضانات [SIM]"}, headers=commander(staff))


async def test_a_directive_for_a_sub_unit_is_its_members_and_the_whole_body(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    root, _ = await _crisis(client, staff, session)
    guard = await _inside_body("[SIM] الحرس الوطني", None)
    maritime, _t1 = await _member(staff, client, guard, "الحرس البحري")
    land, _t2 = await _member(staff, client, guard, "الحرس البري")
    whole, _t3 = await _member(staff, client, guard, None)
    r = await client.post(
        f"{URL}/axes/{root}/directives",
        json={
            "kind": "decision",
            "category": "evacuation",
            "body": "تسخير زوارق الحرس البحري [SIM]",
            "executor": "central",
            "bodies_audience": "listed",
            "targets": [{"body_id": guard, "sub_unit": "الحرس البحري"}],
        },
        headers=committee(staff),
    )
    assert r.status_code == 201, r.text
    directive = r.json()["id"]

    async def listed(headers: dict[str, str]) -> bool:
        return directive in [d["id"] for d in (await client.get(f"{BODY}/directives", headers=headers)).json()["items"]]

    assert await listed(maritime) and await listed(whole) and not await listed(land)
    r = await client.post(f"{BODY}/directives/{directive}/status", json={"status": "done"}, headers=maritime)
    assert r.status_code == 200, r.text
    r = await client.post(f"{BODY}/directives/{directive}/status", json={"status": "received"}, headers=land)
    assert r.status_code == 404
    issued = next(
        d
        for d in (await client.get(f"{URL}/axes/{root}", headers=commander(staff))).json()["directives"]
        if d["id"] == directive
    )
    assert [t["status"] for t in issued["targets"]] == ["done"]
    # Every listed body carried it out: the decision is done, and the crisis figures count it (Yamen 2026-12-05).
    assert issued["status"] == "done"
    figures = (await client.get(f"{URL}/axes/{root}", headers=commander(staff))).json()["axis"]["figures"]
    assert (figures["decisions_done"], figures["decisions"]) == (1, 1)
    await client.post(f"{URL}/axes/{root}/close", json={"summary": "انتهاء الفيضانات [SIM]"}, headers=commander(staff))


async def test_a_recovered_gouvernorat_leaves_the_crisis_and_comes_back(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    root, kids = await _crisis(client, staff, session)
    r = await client.post(
        f"{STAFF}/levels",
        json={"gouvernorat_codes": [NABEUL, BEN_AROUS, BIZERTE], "level": "crisis", "reason": "فيضانات [SIM]"},
        headers=commander(staff),
    )
    assert r.status_code == 200, r.text

    async def level(code: int) -> str:
        rows = (await client.get(f"{STAFF}/levels", headers=commander(staff))).json()
        return next(x["level"] for x in rows if x["gouvernorat_code"] == code)

    async def status(axis_id: str) -> tuple[str, str | None]:
        a = (await client.get(f"{URL}/axes/{axis_id}", headers=commander(staff))).json()["axis"]
        return a["status"], a["closure"]

    # Bizerte recovered: its part closes on its own, the crisis goes on.
    part = f"{URL}/axes/{kids[BIZERTE]}"
    r = await client.post(
        f"{part}/close", json={"summary": "انحسار المياه في بنزرت [SIM]"}, headers=room(staff, BIZERTE)
    )
    assert r.status_code == 403
    r = await client.post(f"{part}/close", json={"summary": "انحسار المياه في بنزرت [SIM]"}, headers=commander(staff))
    assert r.status_code == 200, r.text
    assert r.json()["can_reopen"] is True
    assert await status(kids[BIZERTE]) == ("closed", "partial")
    assert await status(root) == ("open", None)
    assert (await level(BIZERTE), await level(NABEUL)) == ("normal", "crisis")
    # A new intervention in Bizerte stays out of the crisis.
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("UPDATE crisis.axis SET auto_attach = true WHERE id = :i"), {"i": root})
    late = await incident(session, code=BIZERTE, lat=37.27, lon=9.87)
    from app.modules.crisis import seats

    async with get_system_sessionmaker()() as s:
        await seats.tick(s)
        await s.commit()
    assert late not in await _ids(client, staff, root)

    # The whole crisis closed partially and reopened: Bizerte stays out.
    r = await client.post(
        f"{URL}/axes/{root}/close", json={"summary": "هدوء مؤقت [SIM]", "final": False}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    r = await client.post(
        f"{URL}/axes/{root}/reopen", json={"reason": "عودة الأمطار على نابل [SIM]"}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    assert await status(kids[NABEUL]) == ("open", None)
    assert await status(kids[BIZERTE]) == ("closed", "partial")

    # Bizerte comes back at any time, on the commander's order.
    r = await client.post(
        f"{part}/reopen", json={"reason": "عودة الأمطار على بنزرت [SIM]"}, headers=room(staff, BIZERTE)
    )
    assert r.status_code == 403
    r = await client.post(f"{part}/reopen", json={"reason": "عودة الأمطار على بنزرت [SIM]"}, headers=commander(staff))
    assert r.status_code == 200, r.text
    assert await status(kids[BIZERTE]) == ("open", None)
    r = await client.post(f"{part}/close", json={"summary": "انحسار ثان في بنزرت [SIM]"}, headers=commander(staff))
    assert r.status_code == 200, r.text

    # The final closing of the crisis makes every part final, and writes one memory in words.
    r = await client.post(
        f"{URL}/axes/{root}/close", json={"summary": "انتهاء الفيضانات [SIM]"}, headers=commander(staff)
    )
    assert r.status_code == 200, r.text
    assert await status(kids[BIZERTE]) == ("closed", "final")
    assert (await level(NABEUL), await level(BEN_AROUS)) == ("normal", "normal")
    r = await client.post(
        f"{part}/reopen", json={"reason": "محاولة بعد الإغلاق النهائي [SIM]"}, headers=commander(staff)
    )
    assert r.status_code == 409
    memory_id = (
        r.json() and (await client.get(f"{URL}/axes/{root}", headers=commander(staff))).json()["axis"]["memory_id"]
    )
    entry = (await client.get(f"{STAFF}/memory/{memory_id}", headers=commander(staff))).json()
    summary = entry["summary"]["ar"]
    assert "**الولايات المعنية:** بن عروس، نابل، بنزرت" in summary
    assert "فتح المحور" in summary and "خروج ولاية من الأزمة" in summary
    assert "| opened |" not in summary and "part_closed" not in summary
