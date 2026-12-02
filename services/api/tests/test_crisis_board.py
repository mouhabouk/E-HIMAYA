"""Crisis management, second step (0148): the committee's instructions reach the partner bodies.

The crisis committee issues on an axis only while a national crisis is active; a directive goes to the rooms only, to
all the bodies, or to listed bodies (with a sub-unit); the server gives each body the directives for all and its own,
never another body's; the room records a contacted body's receipt after its call; the sysadmin alone sets a body's
mode."""

import uuid
from collections.abc import AsyncIterator

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from tests.test_crisis import URL, Staff, governor, incident, open_regional, room

LIAISON = "/api/v1/staff/liaison"


def committee(staff: Staff) -> dict[str, str]:
    return staff(["central_committee"], gouvernorat=None)


async def new_body(name: str) -> str:
    body_id = uuid.uuid4()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("INSERT INTO liaison.body (id, category, name) VALUES (:id, 'civil', :n)"),
            {"id": body_id, "n": name},
        )
    return str(body_id)


async def _end_all() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE crisis.command_activation SET state = 'ended', ended_at = now(), end_reason = 'test' "
                "WHERE state = 'active'"
            )
        )


@pytest.fixture
async def no_crisis() -> AsyncIterator[None]:
    await _end_all()
    yield
    await _end_all()


async def activate(session: AsyncSession) -> None:
    incident_id = await incident(session)
    await session.execute(
        text(
            "INSERT INTO crisis.command_activation (incident_id, reference, reference_date, activated_by) "
            "VALUES (:i, 'برقية 7', current_date, 'test')"
        ),
        {"i": incident_id},
    )
    await session.commit()


def _directive(**over: object) -> dict[str, object]:
    return {
        "kind": "decision",
        "category": "evacuation",
        "body": "إخلاء الحي المحاذي للوادي",
        "executor": "regional",
        **over,
    }


async def test_body_mode_by_the_sysadmin_only(client: httpx.AsyncClient, staff: Staff) -> None:
    body_id = await new_body("[SIM] الحرس الوطني")
    url = f"{LIAISON}/bodies/{body_id}/mode"
    inside = {"mode": "inside", "reason": "تفعيل الجهة داخل المنظومة"}
    assert (await client.put(url, json=inside, headers=staff(["ops_manager"], gouvernorat=None))).status_code == 403
    admin = staff(["sysadmin"], gouvernorat=None, name="مدير النظام")
    r = await client.put(url, json=inside, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["mode"] == "inside" and r.json()["mode_changed_by_name"] == "مدير النظام"
    again = await client.put(url, json=inside, headers=admin)
    assert (again.status_code, again.json()["detail"]) == (409, "mode_unchanged")
    back = await client.put(url, json={"mode": "contacted", "reason": "العودة إلى الهاتف"}, headers=admin)
    assert back.status_code == 200 and back.json()["mode"] == "contacted"


async def test_the_committee_writes_during_a_national_crisis_and_each_body_gets_its_own(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession, no_crisis: None
) -> None:
    axis = await open_regional(client, staff)
    guard, health = await new_body("[SIM] الحرس البحري"), await new_body("[SIM] الصحة")
    issue = f"{URL}/axes/{axis['id']}/directives"
    listed = _directive(bodies_audience="listed", targets=[{"body_id": guard, "sub_unit": "الحرس البحري"}])

    # No national crisis: the committee writes nothing.
    r = await client.post(issue, json=listed, headers=committee(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "crisis_inactive")

    await activate(session)
    r = await client.post(issue, json=listed, headers=committee(staff))
    assert r.status_code == 201, r.text
    own = r.json()
    assert own["issuer_role"] == "committee" and own["bodies_audience"] == "listed"
    assert [(t["body_id"], t["sub_unit"], t["status"]) for t in own["targets"]] == [(guard, "الحرس البحري", "issued")]

    r = await client.post(issue, json=_directive(kind="recommendation", bodies_audience="all"), headers=governor(staff))
    assert r.status_code == 201, r.text
    general = r.json()

    # Bad audiences.
    bad = await client.post(issue, json=_directive(bodies_audience="listed"), headers=committee(staff))
    assert (bad.status_code, bad.json()["detail"]) == (422, "targets_required")
    bad = await client.post(
        issue, json=_directive(bodies_audience="all", targets=[{"body_id": guard}]), headers=committee(staff)
    )
    assert (bad.status_code, bad.json()["detail"]) == (422, "targets_need_listed_audience")

    # The server filters: the guard gets both, health only the general one.
    async def given(body_id: str) -> dict[str, dict[str, object]]:
        r = await client.get(f"{URL}/bodies/{body_id}/directives", params={"axis_id": axis["id"]}, headers=room(staff))
        assert r.status_code == 200, r.text
        return {d["id"]: d for d in r.json()["items"]}

    assert set(await given(guard)) == {own["id"], general["id"]}
    assert set(await given(health)) == {general["id"]}

    # The room records health's receipt of the general one after the call; the guard never sees it.
    status_url = f"{URL}/directives/{general['id']}/bodies/{health}/status"
    r = await client.post(status_url, json={"status": "received", "channel": "phone"}, headers=room(staff))
    assert r.status_code == 200, r.text
    assert [(t["body_id"], t["listed"], t["status"]) for t in r.json()["targets"]] == [(health, False, "received")]
    assert (await given(health))[general["id"]]["targets"][0]["status"] == "received"
    assert (await given(guard))[general["id"]]["targets"] == []

    # Health is not listed on the guard's directive; the governor does not record a body's receipt.
    r = await client.post(
        f"{URL}/directives/{own['id']}/bodies/{health}/status", json={"status": "received"}, headers=room(staff)
    )
    assert (r.status_code, r.json()["detail"]) == (404, "target_not_found")
    r = await client.post(status_url, json={"status": "done"}, headers=governor(staff))
    assert r.status_code == 403
