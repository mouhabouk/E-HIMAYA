"""Crisis management, first step (Yamen 2026-12-02): the head of the central room makes an intervention a national
crisis; until then a committee writes nothing when the system administrator turned the gate on, and the room writes
down the instructions it receives."""

from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.settings import service as settings_service
from tests.test_crew import new_incident
from tests.test_operations import random_place

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff"
GATE = "crisis.committee_gate"


async def _gate_on() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO platform.setting (key, value, version) VALUES (:k, CAST(:v AS jsonb), 1) "
                "ON CONFLICT (key) DO UPDATE SET value = EXCLUDED.value"
            ),
            {"k": GATE, "v": "true"},
        )
    settings_service.invalidate()


@pytest.fixture
async def gate() -> AsyncIterator[None]:
    # Self-audit item 2: an open national axis is a national crisis; the axes other tests left open are closed first.
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE crisis.axis SET status = 'closed', closure = 'final', closed_at = now() WHERE status = 'open'"
            )
        )
    await _gate_on()
    yield
    async with get_system_sessionmaker()() as s, s.begin():
        # Back to the default (no row), as the other tests expect.
        await s.execute(text("DELETE FROM platform.setting WHERE key = :k"), {"k": GATE})
        await s.execute(text("UPDATE ops.level_state SET level = 'normal' WHERE gouvernorat_code = 61"))
    settings_service.invalidate()


def _instruction(**over: object) -> dict[str, object]:
    return {
        "source_kind": "regional_committee",
        "source_name": "اللجنة الجهوية بصفاقس",
        "given_by": "الكاتب العام للولاية",
        "channel": "phone",
        "received_at": "2026-12-02T18:00:00Z",
        "body": "إخلاء الحي المحاذي للوادي وفتح مركز إيواء بالمعهد",
        "read_back": True,
        **over,
    }


async def test_incoming_instructions(client: httpx.AsyncClient, staff: Staff) -> None:
    incident, _ = await new_incident(client, staff, random_place())
    room = staff(["operator"])
    r = await client.post(f"{URL}/incidents/{incident}/instructions", json=_instruction(), headers=room)
    assert r.status_code == 201, r.text
    row = r.json()
    assert row["read_back"] is True and row["state"] == "active" and row["gouvernorat_code"] == 61

    # Not for a committee account: it does not write in the room's log.
    r = await client.post(
        f"{URL}/incidents/{incident}/instructions", json=_instruction(), headers=staff(["local_committee"])
    )
    assert r.status_code == 403
    # A time in the future is refused.
    r = await client.post(
        f"{URL}/incidents/{incident}/instructions", json=_instruction(received_at="2099-01-01T00:00:00Z"), headers=room
    )
    assert r.status_code == 422

    r = await client.put(f"{URL}/instructions/{row['id']}", json=_instruction(channel="radio"), headers=room)
    assert r.status_code == 200 and r.json()["channel"] == "radio"

    found = await client.get(f"{URL}/incidents/{incident}/instructions", params={"q": "إيواء"}, headers=room)
    assert [i["id"] for i in found.json()] == [row["id"]]
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{URL}/incidents/{incident}/instructions/export", params={"format": fmt}, headers=room)
        assert r.status_code == 200, (fmt, r.text)

    r = await client.post(f"{URL}/instructions/{row['id']}/archive", json={"reason": "دُوّنت مرتين"}, headers=room)
    assert r.status_code == 200 and r.json()["state"] == "archived"
    # An archived instruction is closed for every surface.
    r = await client.put(f"{URL}/instructions/{row['id']}", json=_instruction(), headers=room)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    assert (await client.get(f"{URL}/incidents/{incident}/instructions", headers=room)).json() == []
    archived = await client.get(f"{URL}/incidents/{incident}/instructions", params={"archived": True}, headers=room)
    assert len(archived.json()) == 1


async def test_activation_by_the_head_of_the_central_room_only(client: httpx.AsyncClient, staff: Staff) -> None:
    incident, _ = await new_incident(client, staff, random_place())
    body = {"reference": "برقية عدد 12", "reference_date": "2026-12-02"}
    path = f"{URL}/incidents/{incident}/crisis-command"
    for who in (staff(["ops_manager"]), staff(["operator"], gouvernorat=None), staff(["central_committee"], None)):
        assert (await client.post(f"{path}/activate", json=body, headers=who)).status_code == 403
    head = staff(["ops_manager"], gouvernorat=None)
    state = (await client.get(path, headers=staff())).json()
    assert state["active"] is None and state["can_activate"] is False

    r = await client.post(f"{path}/activate", json=body, headers=head)
    assert r.status_code == 200, r.text
    assert r.json()["active"]["reference"] == "برقية عدد 12" and r.json()["can_activate"] is True
    assert (await client.post(f"{path}/activate", json=body, headers=head)).json()["detail"] == "crisis_already_active"
    # Every room sees it (the regional room of the intervention too).
    assert (await client.get(path, headers=staff())).json()["active"] is not None

    # Self-audit item 2: the national crisis is a national crisis axis, with the intervention attached.
    axis_id = (await client.get(path, headers=staff())).json()["active"]["axis_id"]
    assert axis_id
    axis = (await client.get(f"{URL}/crisis/axes/{axis_id}", headers=head)).json()
    assert axis["axis"]["scope"] == "national" and axis["axis"]["status"] == "open"
    assert [i["id"] for i in axis["incidents"]] == [incident]

    r = await client.post(f"{path}/end", json={"reason": "انتهاء الأزمة"}, headers=head)
    assert r.status_code == 200 and r.json()["active"] is None and len(r.json()["history"]) == 1
    # Yamen 2026-12-04: its end leaves the axis open; the commander closes it himself.
    axis = (await client.get(f"{URL}/crisis/axes/{axis_id}", headers=head)).json()["axis"]
    assert axis["status"] == "open"
    r = await client.post(f"{URL}/crisis/axes/{axis_id}/close", json={"summary": "انتهاء الأزمة"}, headers=head)
    assert r.status_code == 200, r.text
    # An ended activation is closed: nothing changes it any more.
    async with get_system_sessionmaker()() as s:
        ended = (
            await s.execute(text("SELECT state FROM crisis.command_activation WHERE incident_id = :i"), {"i": incident})
        ).scalar_one()
    assert ended == "ended"


async def test_committees_wait_for_the_activation(client: httpx.AsyncClient, staff: Staff, gate: None) -> None:
    levels = {"gouvernorat_codes": [61], "level": "crisis", "reason": "فيضانات"}
    local = staff(["local_committee"], gouvernorat=61)
    r = await client.post(f"{URL}/levels", json=levels, headers=local)
    assert (r.status_code, r.json()["detail"]) == (409, "crisis_inactive")
    directive = {"title": "إخلاء", "body": "إخلاء الأحياء المنخفضة", "urgency": "urgent", "gouvernorat_codes": [61]}
    r = await client.post(f"{URL}/directives", json=directive, headers=staff(["central_committee"], gouvernorat=None))
    assert (r.status_code, r.json()["detail"]) == (409, "crisis_inactive")

    # The room raises the level of its gouvernorat itself, on the committee's word written down.
    r = await client.post(f"{URL}/levels", json=levels, headers=staff(["operator"]))
    assert r.status_code == 200 and r.json()[0]["level"] == "crisis"
    r = await client.post(f"{URL}/levels", json={**levels, "level": "disaster"}, headers=staff(["operator"]))
    assert r.json()["detail"] == "level_not_allowed"

    # The head of the central room activates: the committees' permissions take effect by themselves.
    incident, _ = await new_incident(client, staff, random_place())
    head = staff(["ops_manager"], gouvernorat=None)
    path = f"{URL}/incidents/{incident}/crisis-command"
    r = await client.post(
        f"{path}/activate", json={"reference": "تعليمات عليا", "reference_date": "2026-12-02"}, headers=head
    )
    assert r.status_code == 200, r.text
    r = await client.post(f"{URL}/levels", json={**levels, "level": "normal"}, headers=local)
    assert r.status_code == 200, r.text
    await client.post(f"{path}/end", json={"reason": "انتهاء"}, headers=head)
    # The axis stays open until the commander closes it (Yamen 2026-12-04): the committees keep working until then.
    r = await client.post(f"{URL}/levels", json={**levels, "level": "normal"}, headers=local)
    assert r.status_code == 200, r.text
    axis_id = (await client.get(path, headers=head)).json()["history"][0]["axis_id"]
    r = await client.post(f"{URL}/crisis/axes/{axis_id}/close", json={"summary": "انتهاء الأزمة الوطنية"}, headers=head)
    assert r.status_code == 200, r.text
    r = await client.post(f"{URL}/levels", json=levels, headers=local)
    assert r.json()["detail"] == "crisis_inactive"


async def test_activation_joins_the_axis_of_its_intervention(
    client: httpx.AsyncClient, staff: Staff, gate: None
) -> None:
    """Self-audit item 2: an intervention of a regional axis made a national crisis escalates that axis (nothing
    copied); the committees' gate reads the axis, and closing the axis ends the national crisis."""
    incident, _ = await new_incident(client, staff, random_place())
    head = staff(["ops_manager"], gouvernorat=None)
    r = await client.post(
        f"{URL}/crisis/axes",
        json={"name": "فيضانات صفاقس", "kind": "flood", "level": 2, "gouvernorat_code": 61, "incident_ids": [incident]},
        headers=head,
    )
    assert r.status_code == 201, r.text
    regional = r.json()["id"]
    local = staff(["local_committee"], gouvernorat=61)
    levels = {"gouvernorat_codes": [61], "level": "crisis", "reason": "فيضانات"}
    # A regional axis is not a national crisis.
    assert (await client.post(f"{URL}/levels", json=levels, headers=local)).json()["detail"] == "crisis_inactive"

    path = f"{URL}/incidents/{incident}/crisis-command"
    r = await client.post(f"{path}/activate", json={"reference": "برقية", "reference_date": "2026-12-04"}, headers=head)
    assert r.status_code == 200, r.text
    root = r.json()["active"]["axis_id"]
    assert root != regional and r.json()["active"]["axis_number"]
    sub = (await client.get(f"{URL}/crisis/axes/{regional}", headers=head)).json()["axis"]
    assert sub["parent_id"] == root
    assert (await client.post(f"{URL}/levels", json=levels, headers=local)).status_code == 200

    r = await client.post(f"{URL}/crisis/axes/{root}/close", json={"summary": "انتهت الفيضانات"}, headers=head)
    assert r.status_code == 200, r.text
    assert (await client.get(path, headers=head)).json()["active"] is None
    r = await client.post(f"{URL}/levels", json={**levels, "level": "normal"}, headers=local)
    assert r.json()["detail"] == "crisis_inactive"
