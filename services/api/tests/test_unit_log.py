"""The unit activity log, OS12 (additions/31-unit-log): read from the mission without copying it, completed and
confirmed by the leader from the staff app, frozen with its digest, reminded by the room and the loop, printed alone
and as the axis' file, in the administrator's hands."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import select, text

from app.core.db import get_system_sessionmaker
from app.modules.features import registry
from app.modules.notify.models import Outbox
from app.modules.ops import unit_log
from app.modules.ops.models import UnitLog
from tests.test_buildings import SFAX, _axis, room
from tests.test_crew import Leader, _on_shift, write
from tests.test_features import revoke, rule
from tests.test_operations import new_incident

Staff = Any
URL = "/api/v1/staff"
SIGN = "M10 60 C 30 20, 50 20, 60 50 L 90 40 Q 120 10 150 55"


def _place() -> dict[str, float]:
    return {"lat": 34.70 + uuid.uuid4().int % 1000 / 10_000, "lon": 10.60 + uuid.uuid4().int % 1000 / 10_000}


async def _mission(client: httpx.AsyncClient, staff: Staff) -> tuple[str, Leader, dict[str, Any], str]:
    place = _place()
    incident_id, _ = await new_incident(client, staff, {**place, "accuracy_m": 10.0})
    leader, resource = await _on_shift(client, staff)
    r = await client.post(
        f"{URL}/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "حريق غابة، التوجه فورا"},
        headers=staff(["operator"], SFAX),
    )
    assert r.status_code == 201, r.text
    return incident_id, leader, resource, r.json()["id"]


def line(at: datetime, kind: str, **kw: Any) -> dict[str, Any]:
    return {"client_id": str(uuid.uuid4()), "at": at.isoformat(), "kind": kind, **kw}


async def test_the_catalogue_and_the_axis_hold_the_log() -> None:
    reg = registry.get()
    keys = {"incidents.unit_log", "incidents.unit_log_remind", "axes.unit_logs", "field_unit_log"}
    assert keys <= set(reg.features)
    mine = [(m, p) for m, p in reg.routes if "unit-log" in p]
    assert len(mine) == 10
    for method, path in mine:
        chain = reg.match(method, path)
        assert chain and chain[0].key.split(".")[0] in ("incidents", "axes", "field_unit_log"), (method, path)
        assert chain[0].key in keys | {"field_unit_log.line", "field_unit_log.confirm"}, (method, path)


async def test_from_the_mission_to_the_confirmed_sheet(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, resource, assignment_id = await _mission(client, staff)
    path = f"/missions/{assignment_id}"
    operator = staff(["operator"], SFAX)

    # The mission as it already is: steps, a situation report, a note of the room, a written note of the team.
    assert (await leader.post(f"{path}/ack", write())).status_code == 200
    assert (await leader.post(f"{path}/status", write(status="en_route"))).status_code == 200
    assert (await leader.post(f"{path}/status", write(status="on_scene"))).status_code == 200
    first = write(category="fire", severity=3, backup_needed=True, backup_kinds=["water_tanker"])
    assert (await leader.post(f"{path}/first-report", first)).status_code == 200
    assert (await leader.post(f"{path}/notes", write(body="الخط الثاني يحتاج خرطوما"))).status_code == 200

    # The room reads one line per unit, and the sheet; nothing was copied into a table of the log.
    r = await client.get(f"{URL}/incidents/{incident_id}/unit-logs", headers=operator)
    assert r.status_code == 200, r.text
    [summary] = r.json()
    unit_id = summary["unit_id"]
    assert summary["state"] == "draft" and summary["vehicles"] == [resource["label"]] and summary["people"] >= 2
    sheet = (await client.get(f"{URL}/incidents/{incident_id}/unit-logs/{unit_id}", headers=operator)).json()
    sources = {x["source"] for x in sheet["lines"]}
    assert {"mission", "vehicle", "sitrep"} <= sources
    texts = " | ".join(x["text"] for x in sheet["lines"])
    assert "في المكان" in texts and "تقرير الوضع الأول" in texts and "صهريج ماء" in texts
    assert "الخط الثاني يحتاج خرطوما" in texts
    assert sheet["leader"] == "سامي الطرابلسي" and {"علي", "منير"} <= {p["name"] for p in sheet["people"]}
    async with get_system_sessionmaker()() as s:
        assert await s.scalar(select(UnitLog).where(UnitLog.incident_id == uuid.UUID(incident_id))) is None

    # The leader reads it on the phone; no confirmation while the mission is open.
    mine = (await leader.get(f"{path}/unit-log")).json()
    assert mine["can_add"] and not mine["can_confirm"] and mine["state"] == "draft"
    sign = {"client_id": str(uuid.uuid4()), "statement": True, "signature": SIGN}
    assert (await leader.post(f"{path}/unit-log/confirm", sign)).json()["detail"] == "unit_log_mission_open"

    # A line of the leader: picked, inside the period, kept once.
    now = datetime.now(UTC)
    since = datetime.fromisoformat(sheet["since"])
    hose = line(since + timedelta(milliseconds=300), "equipment", text="تبديل خرطوم تالف", about=[resource["label"]])
    r = await leader.post(f"{path}/unit-log/lines", hose)
    assert r.status_code == 200, r.text
    assert (await leader.post(f"{path}/unit-log/lines", hose)).status_code == 200
    got = (await leader.get(f"{path}/unit-log")).json()
    assert [x["text"] for x in got["lines"] if x["source"] == "leader"] == ["عطب أو تجهيز تالف: تبديل خرطوم تالف"]
    early = line(now - timedelta(days=1), "rest")
    assert (await leader.post(f"{path}/unit-log/lines", early)).json()["detail"] == "line_out_of_period"
    assert (await leader.post(f"{path}/unit-log/lines", line(now, "other"))).json()["detail"] == "line_text_required"
    wrong = line(now, "correction", text="الساعة غير صحيحة", corrects="v:nothing")
    assert (await leader.post(f"{path}/unit-log/lines", wrong)).json()["detail"] == "correction_target_unknown"
    target = next(x["key"] for x in got["lines"] if x["source"] == "vehicle")
    fix = line(now, "correction", text="وصلنا قبل ذلك بدقيقتين", corrects=target)
    assert (await leader.post(f"{path}/unit-log/lines", fix)).status_code == 200

    # Another leader of the gouvernorat sees nothing of it.
    other = Leader(client, staff)
    await other.register()
    assert (await other.get(f"{path}/unit-log")).status_code == 404

    # The mission ends; the leader confirms and signs: the sheet is frozen with its digest.
    assert (await leader.post(f"{path}/status", write(status="released"))).status_code == 200
    ready = (await leader.get(f"{path}/unit-log")).json()
    assert ready["state"] == "review" and ready["can_confirm"]
    assert (await leader.post(f"{path}/unit-log/confirm", {**sign, "signature": "<script>"})).status_code == 422
    r = await leader.post(f"{path}/unit-log/confirm", sign)
    assert r.status_code == 200, r.text
    done = r.json()
    assert done["state"] == "confirmed" and done["confirmation"]["digest"] and not done["can_confirm"]
    assert (await leader.post(f"{path}/unit-log/confirm", sign)).status_code == 200  # sent twice
    async with get_system_sessionmaker()() as s:
        row = await s.scalar(select(UnitLog).where(UnitLog.incident_id == uuid.UUID(incident_id)))
        assert row is not None and row.snapshot is not None
        assert row.digest == unit_log.digest_of(row.snapshot)

    # A note of the room after the confirmation does not change the frozen sheet; the leader's addendum is dated.
    note = {"text": "ملاحظة متأخرة"}
    assert (await client.post(f"{URL}/incidents/{incident_id}/notes", json=note, headers=operator)).status_code < 300
    later = line(since + timedelta(milliseconds=500), "other", text="الخرطوم أُرسل للصيانة")
    r = await leader.post(f"{path}/unit-log/lines", later)
    assert r.status_code == 200, r.text
    frozen = (await client.get(f"{URL}/incidents/{incident_id}/unit-logs/{unit_id}", headers=operator)).json()
    assert frozen["lines"] == done["lines"] and frozen["confirmation"]["digest"] == done["confirmation"]["digest"]
    assert [x["text"] for x in frozen["addenda"]] == ["أخرى: الخرطوم أُرسل للصيانة"]

    # Printed for the report (the HTML of the same page), and on the leader's phone as PDF.
    r = await client.get(
        f"{URL}/incidents/{incident_id}/unit-logs/{unit_id}/print", params={"format": "html"}, headers=operator
    )
    assert r.status_code == 200 and "سجل نشاط الوحدة" in r.text and done["confirmation"]["digest"] in r.text
    assert "ملاحق بعد التوقيع" in r.text
    r = await leader.get(f"{path}/unit-log/print")
    assert r.status_code == 200 and r.content.startswith(b"%PDF")


async def test_the_room_reminds_and_the_axis_gathers(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, _, assignment_id = await _mission(client, staff)
    path = f"/missions/{assignment_id}"
    for step in ("en_route", "on_scene", "released"):
        assert (await leader.post(f"{path}/status", write(status=step))).status_code == 200
    operator = staff(["operator"], SFAX)
    [summary] = (await client.get(f"{URL}/incidents/{incident_id}/unit-logs", headers=operator)).json()
    remind = f"{URL}/incidents/{incident_id}/unit-logs/{summary['unit_id']}/remind"

    # The room rings the leader's phone (content-free push), not twice in ten minutes.
    r = await client.post(remind, headers=operator)
    assert r.status_code == 200, r.text and r.json()["reminded_at"]
    assert (await client.post(remind, headers=operator)).json()["detail"] == "unit_log_reminded_recently"
    async with get_system_sessionmaker()() as s:
        push = (
            await s.scalars(
                select(Outbox).where(Outbox.channel == "staff_push", Outbox.payload["type"].astext == "unit_log")
            )
        ).all()
        assert any(p.payload["data"]["assignment_id"] == assignment_id for p in push)
    # Another gouvernorat's room does not reach it.
    assert (await client.post(remind, headers=staff(["operator"], 11))).status_code in (403, 404)

    # The axis gathers the sheets of its interventions, and prints them as one file.
    axis = await _axis(client, staff, kind="forest_fire")
    r = await client.post(
        f"{URL}/crisis/axes/{axis['id']}/incidents", json={"incident_id": incident_id}, headers=room(staff)
    )
    assert r.status_code == 204, r.text
    r = await client.get(f"{URL}/crisis/axes/{axis['id']}/unit-logs", headers=room(staff))
    assert r.status_code == 200, r.text
    assert [x["incident_id"] for x in r.json()] == [incident_id] and r.json()[0]["state"] == "review"
    sheet = (await leader.get(f"{path}/unit-log")).json()
    assert sheet["axis_id"] == axis["id"]
    r = await client.get(
        f"{URL}/crisis/axes/{axis['id']}/unit-logs/print", params={"format": "html"}, headers=room(staff)
    )
    assert r.status_code == 200 and "الخط الزمني الموحّد" in r.text and "غير مؤكدة" in r.text
    other = await _axis(client, staff, kind="forest_fire")
    r = await client.get(
        f"{URL}/crisis/axes/{other['id']}/unit-logs/print", params={"incident_id": incident_id}, headers=room(staff)
    )
    assert r.json()["detail"] == "incident_not_found"


async def test_the_loop_reminds_once_after_the_mission(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, _, assignment_id = await _mission(client, staff)
    for step in ("en_route", "on_scene", "released"):
        assert (await leader.post(f"/missions/{assignment_id}/status", write(status=step))).status_code == 200
    axis = await _axis(client, staff, kind="forest_fire")
    r = await client.post(
        f"{URL}/crisis/axes/{axis['id']}/incidents", json={"incident_id": incident_id}, headers=room(staff)
    )
    assert r.status_code == 204, r.text

    def mine(sql: str) -> Any:
        return text(sql).bindparams(i=uuid.UUID(incident_id))

    async with get_system_sessionmaker()() as s, s.begin():
        # Too early: nothing; three hours later: the leader is reminded once.
        await unit_log.send_reminders(s)
        assert await s.scalar(mine("SELECT reminded_at FROM ops.unit_log WHERE incident_id = :i")) is None
        await unit_log.send_reminders(s, datetime.now(UTC) + timedelta(hours=3))
        first = await s.scalar(mine("SELECT reminded_at FROM ops.unit_log WHERE incident_id = :i"))
        assert first is not None
        await unit_log.send_reminders(s, datetime.now(UTC) + timedelta(hours=4))
        assert await s.scalar(mine("SELECT reminded_at FROM ops.unit_log WHERE incident_id = :i")) == first


async def test_hidden_for_the_leaders_then_back(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, _, assignment_id = await _mission(client, staff)
    r = await rule(client, staff, feature_key="idea.unit_log", effect="hide", target_kind="role", target="team_leader")
    assert r.status_code == 201, r.text
    hidden = r.json()["id"]
    try:
        r = await leader.get(f"/missions/{assignment_id}/unit-log")
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        operator = staff(["operator"], SFAX)
        assert (await client.get(f"{URL}/incidents/{incident_id}/unit-logs", headers=operator)).status_code == 200
    finally:
        await revoke(client, staff, hidden)
    assert (await leader.get(f"/missions/{assignment_id}/unit-log")).status_code == 200
