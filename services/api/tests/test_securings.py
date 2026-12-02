"""The securings of the operations room, OS21 (additions/39-event-coverage): programmed by the room of the gouvernorat,
resources linked without conflicts, the commander's log, cases and signed report from the staff app, the room's
approval, the closure frozen with its digest and gone from the map, the scope of the rooms and of the central room
with its undo and the administrator's grants, a type hidden alone, special types, lessons and the watch loop."""

import secrets
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select, text
from sqlalchemy.exc import DBAPIError

from app.core.db import get_system_sessionmaker
from app.modules.features import ideas, registry
from app.modules.programmes import securings
from app.modules.programmes.securing_models import SecuringLog
from tests.test_crew import Leader, write
from tests.test_features import admin, revoke, rule
from tests.test_field_agents import Agent
from tests.test_operations import make_resource, random_place

Staff = Any
URL = "/api/v1/staff/securings"
SIGN = "M10 60 C 30 20, 50 20, 60 50 L 90 40 Q 120 10 150 55"
SFAX = 61


def room(staff: Staff, code: int = SFAX, role: str = "operator", **claims: Any) -> dict[str, str]:
    return staff([role], code, **claims)


def central(staff: Staff, **claims: Any) -> dict[str, str]:
    return staff(["operator"], None, **claims)


def when(hours: float) -> str:
    return (datetime.now(UTC) + timedelta(hours=hours)).isoformat()


async def new_securing(
    client: httpx.AsyncClient, headers: dict[str, str], type_key: str = "presence", **extra: Any
) -> dict[str, Any]:
    place = random_place()
    body = {
        "type_key": type_key,
        "title": "مقابلة الدربي الجهوي [SIM]",
        "description": "ملعب الطيب المهيري، 4 مداخل، جمهور الفريقين [SIM]",
        "place_name": "ملعب الطيب المهيري",
        "lat": place["lat"],
        "lon": place["lon"],
        "starts_at": when(-0.5),
        "ends_at": when(3),
        "attendance": 12000,
        **extra,
    }
    r = await client.post(URL, json=body, headers=headers)
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def test_the_catalogue_and_the_axis_hold_the_securings() -> None:
    import app.main  # noqa: F401

    reg = registry.get()
    idea = next(i for i in ideas.IDEAS if i.key == "securings")
    assert idea.codes == ("OS21",) and idea.loops == ("securings-watch",) and idea.layers == ("securings",)
    for key in ("securings", "securings.closed", "securings.national", "map.securings", "orgs.securings"):
        assert key in reg.features, key
    assert {f.value for f in reg.items("securing_type")} == {"presence", "drill", "seminar", "special"}
    mine = [(m, p) for m, p in reg.routes if "/securings" in p]
    assert len(mine) >= 40
    for method, path in mine:
        chain = [f.key for f in reg.match(method, path)]
        assert "idea.securings" in chain, (method, path, chain)


async def test_from_programming_to_the_closed_report(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = room(staff, name="سامي الطرابلسي", matricule="61-4417")
    leader = Leader(client, staff)
    await leader.register()
    x = await new_securing(client, operator, commander_subject=leader.sub, commander_name="سامي الطرابلسي")
    sid = x["id"]
    assert x["status"] == "planned" and x["label"] == "حضور وقائي" and x["ref"].startswith("SEC-61-")
    assert x["can"]["upgrade"] and x["can"]["close"]

    # The room upgrades the presence to a large event, with its reasons; the name keeps its base.
    r = await client.post(f"{URL}/{sid}/level", json={"level": "major", "note": "مباراة حاسمة"}, headers=operator)
    assert r.json()["detail"] == "level_reasons_required"
    r = await client.post(
        f"{URL}/{sid}/level",
        json={"level": "major", "reasons": ["attendance", "broadcast"], "note": "12000 متفرج وبث مباشر [SIM]"},
        headers=operator,
    )
    assert r.status_code == 200, r.text
    assert r.json()["label"] == "حضور وقائي (تظاهرة كبرى)" and r.json()["level_reasons"] == ["attendance", "broadcast"]

    # Resources: an agent of the gouvernorat and a vehicle, linked to posts.
    agent = Agent(client, staff, function="agent")
    await agent.add()
    vehicle = await make_resource(client, staff, "ambulance")
    cands = (await client.get(f"{URL}/{sid}/candidates", headers=operator)).json()
    assert any(c["id"] == agent.row["id"] for c in cands) and any(c["id"] == vehicle["id"] for c in cands)
    r = await client.post(
        f"{URL}/{sid}/resources", json={"kind": "agent", "id": agent.row["id"], "post": "المدخل 1"}, headers=operator
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        f"{URL}/{sid}/resources",
        json={"kind": "vehicle", "id": vehicle["id"], "post": "نقطة الإسعاف"},
        headers=operator,
    )
    assert r.status_code == 201, r.text
    links = {res["kind"]: res for res in r.json()["resource_list"]}

    # The same agent at the same time on another securing: refused with the conflict, unless a reason is given.
    other = await new_securing(client, operator, type_key="seminar", title="ندوة تحسيسية في معهد [SIM]")
    r = await client.post(
        f"{URL}/{other['id']}/resources", json={"kind": "agent", "id": agent.row["id"]}, headers=operator
    )
    assert r.status_code == 409 and r.json()["detail"] == "resource_conflict"
    assert r.json()["conflicts"][0]["reason"] == "securing"
    r = await client.post(
        f"{URL}/{other['id']}/resources",
        json={"kind": "agent", "id": agent.row["id"], "override_reason": "الندوة في الاستراحة"},
        headers=operator,
    )
    assert r.status_code == 201, r.text
    # Upgrading is for a preventive presence only.
    r = await client.post(
        f"{URL}/{other['id']}/level", json={"level": "major", "reasons": ["vip"], "note": "زيارة"}, headers=operator
    )
    assert r.json()["detail"] == "level_presence_only"

    # A reference document, seen by the commander.
    r = await client.post(
        f"{URL}/{sid}/documents",
        params={"name": "مخطط الملعب.pdf", "visibility": "commander"},
        content=b"%PDF-1.4 [SIM]",
        headers={**operator, "Content-Type": "application/pdf"},
    )
    assert r.status_code == 201, r.text
    room_doc = await client.post(
        f"{URL}/{sid}/documents",
        params={"name": "مراسلة داخلية", "visibility": "room"},
        content=b"\x89PNG [SIM]",
        headers={**operator, "Content-Type": "image/png"},
    )
    assert room_doc.status_code == 201

    # It starts and shows on the map layer.
    assert (await client.post(f"{URL}/{sid}/start", headers=operator)).status_code == 200
    layer = (await client.get(f"{URL}/map", headers=operator)).json()
    assert any(f["properties"].get("id") == sid for f in layer["features"])

    # The commander on the staff app: the securing, the document for him only, the log and the cases (offline: once).
    # Every surface follows them through the data sync: the room's feed names the securing, never the case.
    feed = (await client.get("/api/v1/staff/sync/changes", headers=operator)).json()["cursor"]
    mine = (await leader.get("/securings")).json()
    assert [m["id"] for m in mine] == [sid]
    seen = (await leader.get(f"/securings/{sid}")).json()
    assert [d["name"] for d in seen["documents"]] == ["مخطط الملعب.pdf"]
    arrival = {**write(kind="arrival", resource_id=links["agent"]["id"]), "at": when(-0.4)}
    assert (await leader.post(f"/securings/{sid}/log", arrival)).status_code == 200
    again = await leader.post(f"/securings/{sid}/log", arrival)
    assert len([g for g in again.json()["log"] if g["kind"] == "arrival"]) == 1
    count = {**write(kind="attendance", figure=11500), "at": when(0)}
    assert (await leader.post(f"/securings/{sid}/log", count)).json()["attendance"] == 11500
    case = {"client_id": str(uuid.uuid4()), "at": when(0), "kind": "malaise", "count": 2, "post": "المدخل 1"}
    r = await client.post(f"/api/v1/crew/securings/{sid}/cases", json=[case, case], headers=leader.h)
    assert r.status_code == 200, r.text
    assert r.json()["cases"] == 2
    r = await client.get("/api/v1/staff/sync/changes", headers=operator, params={"since": feed})
    assert r.status_code == 200, r.text
    synced = [i for i in r.json()["items"] if i["kind"] == "securing"]
    assert sid in {i["id"] for i in synced}

    # A closure needs the commander's approved report.
    r = await client.post(f"{URL}/{sid}/close", json={"summary": "مرّت المقابلة دون حوادث تذكر [SIM]"}, headers=operator)
    assert r.json()["detail"] == "report_not_approved"

    report = {"narrative": "انتشار الأعوان في الموعد، حالتا توعّك عولجتا", "difficulties": "ازدحام المدخل 1"}
    r = await client.put(f"/api/v1/crew/securings/{sid}/report", json=report, headers=leader.h)
    assert r.status_code == 200, r.text
    sign = {"client_id": str(uuid.uuid4()), "statement": True, "signature": SIGN}
    r = await leader.post(f"/securings/{sid}/report/sign", sign)
    assert r.status_code == 200, r.text
    assert r.json()["report"]["state"] == "signed" and len(r.json()["report"]["digest"]) == 64
    # Returned with a note, corrected, signed again, approved.
    r = await client.post(f"{URL}/{sid}/report/return", json={"note": "أضف عدد الحضور"}, headers=operator)
    assert r.json()["report"]["state"] == "returned" and r.json()["report"]["digest"] is None
    r = await client.put(f"/api/v1/crew/securings/{sid}/report", json={**report, "attendance": 11500}, headers=leader.h)
    assert (await leader.post(f"/securings/{sid}/report/sign", sign)).json()["report"]["state"] == "signed"
    r = await client.post(f"{URL}/{sid}/report/approve", headers=operator)
    assert r.json()["report"]["state"] == "approved"

    # Lessons and recommendations: a recommendation done needs its proof.
    r = await client.post(
        f"{URL}/{sid}/lessons",
        json={
            "kind": "recommendation",
            "text": "فتح مدخل إضافي للإسعاف",
            "owner": "إدارة الملعب",
            "due_on": "2026-01-10",
        },
        headers=operator,
    )
    rec = r.json()["lessons"][0]
    assert rec["overdue"] is True
    r = await client.patch(f"{URL}/{sid}/lessons/{rec['id']}", json={"status": "done"}, headers=operator)
    assert r.json()["detail"] == "proof_required"
    r = await client.patch(
        f"{URL}/{sid}/lessons/{rec['id']}", json={"status": "done", "proof": "صورة المدخل [SIM]"}, headers=operator
    )
    assert r.json()["lessons"][0]["overdue"] is False
    later = {"kind": "recommendation", "text": "تركيز نقطة إسعاف عند المدخل 1", "owner": "الإدارة الجهوية"}
    assert (await client.post(f"{URL}/{sid}/lessons", json=later, headers=operator)).status_code == 201

    # A recommendation still open (Yamen 2026-11-19): the room agent who closes gives the reason, or nothing closes.
    summary = "مرّت المقابلة دون حوادث تذكر [SIM]"
    r = await client.post(f"{URL}/{sid}/close", json={"summary": summary}, headers=operator)
    assert r.status_code == 409 and r.json()["detail"] == "pending_recommendations"
    r = await client.post(f"{URL}/{sid}/close", json={"summary": summary, "pending_reason": "لاحقا"}, headers=operator)
    assert r.json()["detail"] == "pending_recommendations"

    # Closed: frozen with its digest, out of the map and of the staff app, in the closed half with its report.
    reason = "التوصية تتابعها الإدارة الجهوية مع إدارة الملعب قبل المقابلة القادمة"
    r = await client.post(f"{URL}/{sid}/close", json={"summary": summary, "pending_reason": reason}, headers=operator)
    assert r.status_code == 200, r.text
    closed = r.json()
    assert closed["status"] == "closed" and len(closed["closure_digest"]) == 64 and not closed["can"]["edit"]
    assert closed["pending_count"] == 1 and closed["pending_reason"] == reason
    assert closed["closed_by_name"] == "سامي الطرابلسي" and closed["closed_by_number"] == "61-4417"
    layer = (await client.get(f"{URL}/map", headers=operator)).json()
    assert not any(f["properties"].get("id") == sid for f in layer["features"])
    assert (await leader.get("/securings")).json() == []
    assert (await leader.get(f"/securings/{sid}")).status_code == 404
    assert sid in [c["id"] for c in (await client.get(f"{URL}/closed", headers=operator)).json()]
    page = await client.get(f"{URL}/{sid}/closure", params={"format": "html"}, headers=operator)
    assert page.status_code == 200 and closed["closure_digest"] in page.text and "مخطط الملعب.pdf" in page.text
    assert "حضور وقائي (تظاهرة كبرى)" in page.text and "انتشار الأعوان" in page.text
    assert closed["closed_by_number"] in page.text
    listed = next(c for c in (await client.get(f"{URL}/closed", headers=operator)).json() if c["id"] == sid)
    assert listed["closed_by_number"] == closed["closed_by_number"]
    assert "توصيات غير منجزة عند الغلق" in page.text and reason in page.text and "تركيز نقطة إسعاف" in page.text
    r = await client.post(f"{URL}/{sid}/resources", json={"kind": "agent", "id": agent.row["id"]}, headers=operator)
    assert r.json()["detail"] == "securing_closed"
    # Nobody changes a closed securing (Yamen 2026-11-18): not its data, its note, its report nor its documents...
    r = await client.patch(f"{URL}/{sid}", json={"title": "عنوان آخر بعد الغلق"}, headers=admin(staff))
    assert r.json()["detail"] == "securing_closed"
    r = await client.post(
        f"{URL}/{sid}/notes", json={**write(kind="note", text="بعد الغلق"), "at": when(0)}, headers=operator
    )
    assert r.json()["detail"] == "securing_closed"
    assert (await client.post(f"{URL}/{sid}/report/return", json={"note": "إعادة بعد الغلق"}, headers=operator)).json()[
        "detail"
    ] == "securing_closed"
    # ...and the database refuses it too, whoever writes.
    async with get_system_sessionmaker()() as db:
        for sql in (
            "UPDATE programme.securing SET title = 'x' WHERE id = :sid",
            "UPDATE programme.securing_case SET count = 9 WHERE securing_id = :sid",
            "DELETE FROM programme.securing_log WHERE securing_id = :sid",
        ):
            with pytest.raises(DBAPIError, match="securing_closed"):
                async with db.begin():
                    await db.execute(text(sql), {"sid": sid})
    # Its lessons and recommendations are still followed after the closure.
    r = await client.patch(f"{URL}/{sid}/lessons/{rec['id']}", json={"owner": "الإدارة الجهوية"}, headers=operator)
    assert r.status_code == 200, r.text
    assert r.json()["can"]["lessons"] and not r.json()["can"]["review"]


async def test_each_room_sees_its_own_and_the_central_room_chooses(client: httpx.AsyncClient, staff: Staff) -> None:
    x = await new_securing(client, room(staff))
    sid = x["id"]
    bizerte = room(staff, 23)
    assert (await client.get(f"{URL}/{sid}", headers=bizerte)).status_code == 404
    assert sid not in [i["id"] for i in (await client.get(URL, headers=bizerte)).json()["items"]]
    # A regional room programs in its own gouvernorat only.
    r = await client.post(
        URL,
        json={
            "type_key": "drill",
            "title": "عملية بيضاء",
            "gouvernorat_code": SFAX,
            "starts_at": when(1),
            "ends_at": when(2),
        },
        headers=bizerte,
    )
    assert r.json()["detail"] == "out_of_scope"

    # The central room sees every gouvernorat, then the ones it chose, and takes one back off («تراجع»).
    sub = str(uuid.uuid4())
    me = central(staff, sub=sub)
    assert (await client.get(f"{URL}/{sid}", headers=me)).status_code == 200
    assert (await client.post(f"{URL}/{sid}/start", headers=me)).json()["detail"] == "securing_room_only"
    r = await client.put(f"{URL}/scope", json={"gouvernorats": [23, SFAX]}, headers=me)
    assert r.json() == {"national": True, "gouvernorats": [23, SFAX], "granted": []}
    r = await client.put(f"{URL}/scope", json={"gouvernorats": [23]}, headers=me)
    assert (await client.get(f"{URL}/{sid}", headers=me)).status_code == 404
    national = (await client.get(f"{URL}/national", headers=me)).json()
    assert all(c["gouvernorat_code"] == 23 for c in national["compliance"])
    assert (await client.put(f"{URL}/scope", json={"gouvernorats": None}, headers=me)).json()["gouvernorats"] is None
    assert (await client.get(f"{URL}/{sid}", headers=me)).status_code == 200
    # The regional room never reads the central view.
    assert (await client.get(f"{URL}/national", headers=bizerte)).status_code == 403

    # The administrator discloses Sfax to the room of Bizerte, then withdraws it: refused at once; both logged.
    r = await client.post(f"{URL}/disclosures", json={"viewer": "g:23", "gouvernorat_code": SFAX}, headers=admin(staff))
    assert r.status_code == 201, r.text
    grant = next(d for d in r.json() if d["viewer"] == "g:23" and d["closed_at"] is None)
    assert (await client.get(f"{URL}/{sid}", headers=bizerte)).status_code == 200
    r = await client.post(
        f"{URL}/disclosures/{grant['id']}/revoke", json={"reason": "انتهت المهمة المشتركة"}, headers=bizerte
    )
    assert r.status_code == 403
    r = await client.post(
        f"{URL}/disclosures/{grant['id']}/revoke", json={"reason": "انتهت المهمة المشتركة"}, headers=admin(staff)
    )
    assert r.status_code == 200, r.text
    assert (await client.get(f"{URL}/{sid}", headers=bizerte)).status_code == 404


async def test_a_type_hidden_alone_and_a_special_type(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = room(staff)
    seminar = await new_securing(
        client, room(staff, role="ops_manager"), type_key="seminar", title="ندوة الوقاية [SIM]"
    )
    r = await rule(
        client,
        staff,
        feature_key="securings.type_seminar",
        effect="hide",
        target_kind="role",
        target="operator",
    )
    assert r.status_code == 201, r.text
    hidden = r.json()["id"]
    try:
        assert (await client.get(f"{URL}/{seminar['id']}", headers=operator)).status_code == 404
        r = await client.post(
            URL,
            json={"type_key": "seminar", "title": "ندوة", "starts_at": when(1), "ends_at": when(2)},
            headers=operator,
        )
        assert r.json()["detail"] == "type_unknown_or_hidden"
        # The other types and the data stay.
        assert (await client.get(f"{URL}/{seminar['id']}", headers=room(staff, role="ops_manager"))).status_code == 200
        await new_securing(client, operator, type_key="drill", title="عملية بيضاء بمستشفى [SIM]")
    finally:
        await revoke(client, staff, hidden)
    assert (await client.get(f"{URL}/{seminar['id']}", headers=operator)).status_code == 200

    # A special type built by the room head on a preventive presence, secret: its maker and commander only.
    key = f"visit_{secrets.token_hex(3)}"
    head = room(staff, role="ops_manager")
    assert (
        await client.post(f"{URL}/types", json={"key": key, "base": "presence", "name_ar": "x"}, headers=operator)
    ).status_code in (403, 422)
    r = await client.post(
        f"{URL}/types",
        json={
            "key": key,
            "base": "presence",
            "name_ar": "تأمينات خاصة: زيارة رسمية",
            "fields": [{"key": "route", "label": "المسار", "kind": "line"}],
            "secret": True,
        },
        headers=head,
    )
    assert r.status_code == 201, r.text
    assert r.json()["family"] == "special" and r.json()["gouvernorat_code"] == SFAX
    maker = room(staff, sub=str(uuid.uuid4()))
    visit = await new_securing(client, maker, type_key=key, title="زيارة رسمية [SIM]", fields={"route": "A-B"})
    assert visit["family"] == "special" and visit["fields"] == {"route": "A-B"}
    assert (await client.get(f"{URL}/{visit['id']}", headers=operator)).status_code == 404
    r = await client.post(
        URL,
        json={"type_key": key, "title": "زيارة", "starts_at": when(1), "ends_at": when(2), "fields": {"x": 1}},
        headers=maker,
    )
    assert r.json()["detail"] == "unknown_field"
    # A base type is never withdrawn here (the permissions page hides it).
    types = (await client.get(f"{URL}/types", headers=head)).json()
    base = next(t for t in types if t["key"] == "presence")
    r = await client.patch(f"{URL}/types/{base['id']}", json={"active": False}, headers=head)
    assert r.json()["detail"] == "builtin_type"


async def test_the_watch_alerts_once_and_a_case_becomes_an_intervention(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    operator = room(staff)
    leader = Leader(client, staff)
    await leader.register()
    x = await new_securing(client, operator, commander_subject=leader.sub, case_threshold=3)
    sid = x["id"]
    async with get_system_sessionmaker()() as s:
        assert (await securings.watch(s))["started"] >= 1
        await s.commit()
    cases = [
        {"client_id": str(uuid.uuid4()), "at": when(0), "kind": "crush", "count": 1, "severity": 3} for _ in range(3)
    ]
    r = await client.post(f"/api/v1/crew/securings/{sid}/cases", json=cases, headers=leader.h)
    assert r.status_code == 200, r.text
    async with get_system_sessionmaker()() as s:
        await securings.watch(s)
        await securings.watch(s)
        await s.commit()
        alerts = (
            await s.scalars(
                select(SecuringLog).where(SecuringLog.securing_id == uuid.UUID(sid), SecuringLog.kind == "alert")
            )
        ).all()
    assert sorted(a.key.split(":")[0] for a in alerts if a.key) == ["pattern", "threshold"]

    suggestion = (await client.get(f"{URL}/{sid}/suggestion", headers=operator)).json()
    assert suggestion["agents"] == 48 and suggestion["simulated"] is True

    case_id = (await client.get(f"{URL}/{sid}", headers=operator)).json()["case_list"][0]["id"]
    r = await client.post(f"{URL}/{sid}/cases/{case_id}/convert", headers=operator)
    assert r.status_code == 200, r.text
    assert r.json()["case"]["incident_id"] == r.json()["incident_id"]
    again = await client.post(f"{URL}/{sid}/cases/{case_id}/convert", headers=operator)
    assert again.json()["detail"] == "case_already_converted"


async def test_hidden_for_everyone_the_axis_stops(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = room(staff)
    r = await rule(client, staff, feature_key="idea.securings", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    stopped = r.json()["id"]
    try:
        r = await client.get(URL, headers=operator)
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        assert (await client.get(f"{URL}/map", headers=operator)).status_code == 403
    finally:
        await revoke(client, staff, stopped)
    assert (await client.get(URL, headers=operator)).status_code == 200
