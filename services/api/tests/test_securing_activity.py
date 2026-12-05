"""Self-audit on duplication, item 10: a securing is an activity of the programme, never a second one. It creates its
activity in the programme that covers its day, or links the one the room programmed; the activity follows the
securing (title, day, hours, place, status) and the programme no longer edits, removes or follows it by hand."""

import secrets
from datetime import date, datetime, time, timedelta
from typing import Any

import httpx

from app.modules.schedule.domain import TUNIS
from tests.test_schedule import URL as SCHED
from tests.test_schedule import add, item, week
from tests.test_securings import URL, new_securing, room

Staff = Any


def monday() -> date:
    """A Monday of a past year of its own (as the schedule's tests), after 1911: before it Tunis kept its local mean
    time, an offset in seconds that an ISO time cannot carry."""
    day = date(secrets.choice(range(1912, 1999)), secrets.choice(range(1, 13)), 10)
    return day - timedelta(days=day.weekday())


def _at(day: Any, hour: int) -> str:
    # The hours of the programmes are those of Tunisia.
    return datetime.combine(day, time(hour), TUNIS).isoformat()


async def test_a_securing_is_its_activity_in_the_programme(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = room(staff)
    on = monday()
    p = await week(client, operator, on)
    pid = p["period"]["id"]

    # Made with no activity behind it: its activity is created in the programme that covers its day.
    x = await new_securing(
        client,
        operator,
        type_key="drill",
        title="عملية بيضاء في الميناء [SIM]",
        starts_at=_at(on + timedelta(days=1), 9),
        ends_at=_at(on + timedelta(days=1), 12),
    )
    assert x["activity"] is not None and x["activity"]["period_id"] == pid
    detail = (await client.get(f"{SCHED}/periods/{pid}", headers=operator)).json()
    made = next(i for i in detail["items"] if i["securing_id"] == x["id"])
    assert made["activity"] == "exercise" and made["securing_ref"] == x["ref"]
    assert made["title"] == "عملية بيضاء في الميناء [SIM]" and made["starts_at"] == "09:00:00"

    # The room had already programmed the seminar: the securing links that activity, it does not add one.
    p = await add(client, operator, p, item(on + timedelta(days=2), activity="awareness", title="[SIM] ندوة"))
    programmed = next(i for i in p["items"] if i["activity"] == "awareness")
    y = await new_securing(
        client,
        operator,
        type_key="seminar",
        title="ندوة تحسيسية في المعهد [SIM]",
        starts_at=_at(on + timedelta(days=2), 10),
        ends_at=_at(on + timedelta(days=2), 11),
        sched_item_id=programmed["id"],
    )
    assert y["activity"]["item_id"] == programmed["id"]
    detail = (await client.get(f"{SCHED}/periods/{pid}", headers=operator)).json()
    assert [i["activity"] for i in detail["items"]].count("awareness") == 1
    linked = next(i for i in detail["items"] if i["id"] == programmed["id"])
    assert linked["securing_id"] == y["id"] and linked["title"] == "ندوة تحسيسية في المعهد [SIM]"
    # One activity per securing.
    r = await client.post(
        URL,
        json={
            "type_key": "seminar",
            "title": "ندوة ثانية [SIM]",
            "starts_at": _at(on + timedelta(days=2), 14),
            "ends_at": _at(on + timedelta(days=2), 15),
            "sched_item_id": programmed["id"],
        },
        headers=operator,
    )
    assert r.status_code == 409 and r.json()["detail"] == "item_already_secured"

    # The securing is the source: its change reaches the activity; the programme cannot write over it.
    r = await client.patch(f"{URL}/{x['id']}", json={"title": "عملية بيضاء في المطار [SIM]"}, headers=operator)
    assert r.status_code == 200, r.text
    detail = (await client.get(f"{SCHED}/periods/{pid}", headers=operator)).json()
    made = next(i for i in detail["items"] if i["securing_id"] == x["id"])
    assert made["title"] == "عملية بيضاء في المطار [SIM]"
    edit = item(on + timedelta(days=1), activity="exercise", title="عنوان آخر", starts_at="09:00", ends_at="12:00")
    r = await client.put(f"{SCHED}/items/{made['id']}", json=edit, headers=operator)
    assert r.status_code == 409 and r.json()["detail"] == "follows_securing"
    r = await client.delete(f"{SCHED}/items/{made['id']}", headers=operator)
    assert r.status_code == 409 and r.json()["detail"] == "follows_securing"
    # What is the programme's own (the responsible, the staff) is still written there.
    keep = item(
        on + timedelta(days=1),
        activity="exercise",
        title=made["title"],
        starts_at="09:00",
        ends_at="12:00",
        place=made["place"],
        responsible="رئيس المركز",
        staff_count=9,
    )
    r = await client.put(f"{SCHED}/items/{made['id']}", json=keep, headers=operator)
    assert r.status_code == 200, r.text

    # Cancelled, the securing cancels its activity with its reason.
    r = await client.post(f"{URL}/{x['id']}/cancel", json={"reason": "رياح قوية [SIM]"}, headers=operator)
    assert r.status_code == 200, r.text
    detail = (await client.get(f"{SCHED}/periods/{pid}", headers=operator)).json()
    made = next(i for i in detail["items"] if i["securing_id"] == x["id"])
    assert made["status"] == "cancelled" and made["status_reason"] == "رياح قوية [SIM]"
