"""The partner bodies' seats in the crisis committee (0156): opened only while crisis management is active on the axis,
each scoped to its body, sub-unit and field; the structured updates (the member's own, or the room's for a body reached
by phone), shared or for the committee only; the automatic attachment (off by default) and the routing of the attached
interventions to the seats whose field covers them; frozen with the crisis' end; the three exports."""

import uuid

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.modules.crisis import seats
from tests.test_crisis import URL, Staff, commander, governor, incident, open_regional, room
from tests.test_crisis_board import no_crisis  # noqa: F401 - the fixture

BODY = "/api/v1/staff/body"


async def _body_inside(name: str) -> str:
    body_id = uuid.uuid4()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("INSERT INTO liaison.body (id, category, name, mode) VALUES (:id, 'civil', :n, 'inside')"),
            {"id": body_id, "n": name},
        )
    return str(body_id)


async def _member_of(body_id: str, sub_unit: str | None) -> tuple[str, str]:
    """An active member account of the body (as the system administrator would have accepted it)."""
    row_id, subject = uuid.uuid4(), f"kc-{uuid.uuid4().hex[:10]}"
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO liaison.body_account (id, body_id, full_name, username, sub_unit, status, account_id, "
                "requested_by, decided_at) VALUES (:id, :b, 'ممثّل الجهة [SIM]', :u, :sub, 'active', :a, 'test', now())"
            ),
            {"id": row_id, "b": body_id, "u": f"rep.{subject}", "sub": sub_unit, "a": subject},
        )
    return str(row_id), subject


async def _activate(axis_id: str, session: AsyncSession) -> None:
    incident_id = await incident(session)
    await session.execute(
        text(
            "INSERT INTO crisis.command_activation (incident_id, reference, reference_date, activated_by, axis_id) "
            "VALUES (:i, 'برقية [SIM] 12', current_date, 'test', :a)"
        ),
        {"i": incident_id, "a": axis_id},
    )
    await session.commit()


def member(staff: Staff, subject: str) -> dict[str, str]:
    return staff(["partner_body"], gouvernorat=None, sub=subject, name="ممثّل الحرس [SIM]")


async def _tick() -> dict[str, int]:
    async with get_system_sessionmaker()() as s:
        result = await seats.tick(s)
        await s.commit()
    return result


async def test_seats_updates_auto_attach_and_routing(
    client: httpx.AsyncClient,
    staff: Staff,
    session: AsyncSession,
    no_crisis: None,  # noqa: F811
) -> None:
    axis = await open_regional(client, staff)
    axis_id = axis["id"]
    seats_url = f"{URL}/axes/{axis_id}/seats"
    guard = await _body_inside("[SIM] الحرس الوطني")
    army = await _body_inside("[SIM] الجيش الوطني")
    land = {"body_id": guard, "sub_unit": "الحرس البري", "zone": "crisis_area", "categories": ["flood", "sos"]}

    # No seat before crisis management is active on the axis.
    r = await client.post(seats_url, json=land, headers=room(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "crisis_not_active")
    state = (await client.get(seats_url, headers=room(staff))).json()
    assert state["crisis_active"] is False and state["auto_attach"] is False and state["presets"]

    await _activate(axis_id, session)
    # A governor reads, the room manages.
    assert (await client.post(seats_url, json=land, headers=governor(staff))).status_code == 403
    r = await client.post(seats_url, json={**land, "categories": ["nonsense"]}, headers=room(staff))
    assert (r.status_code, r.json()["detail"]) == (422, "unknown_category")
    r = await client.post(seats_url, json=land, headers=room(staff))
    assert r.status_code == 201, r.text
    land_seat = r.json()
    assert land_seat["body_name"] == "[SIM] الحرس الوطني" and land_seat["status"] == "active"
    again = await client.post(seats_url, json=land, headers=room(staff))
    assert (again.status_code, again.json()["detail"]) == (409, "seat_taken")
    sea = {"body_id": guard, "sub_unit": "الحرس البحري", "zone": "coast", "categories": ["drowning"]}
    sea_seat = (await client.post(seats_url, json=sea, headers=room(staff))).json()
    order = {"body_id": army, "sub_unit": "الهندسة", "zone": "on_order", "holder_name": "العقيد [SIM]"}
    army_seat = (await client.post(seats_url, json=order, headers=commander(staff))).json()
    assert army_seat["holder"] == "العقيد [SIM]"

    edited = await client.patch(
        f"{URL}/seats/{land_seat['id']}", json={"zone_label": "خارج المناطق البلدية"}, headers=room(staff)
    )
    assert edited.status_code == 200 and edited.json()["zone_label"] == "خارج المناطق البلدية"

    # The automatic attachment: off by default, the room turns it on for the axis.
    before = await incident(session, category="drowning")  # opened after the axis, but nothing attaches it yet
    assert (await _tick())["attached"] == 0
    auto = await client.put(
        f"{URL}/axes/{axis_id}/auto-attach", json={"auto_attach": True, "auto_route": "request"}, headers=room(staff)
    )
    assert auto.status_code == 200 and auto.json()["auto_attach"] is True
    flood = await incident(session, category="flood", injured=2)
    outside = await incident(session, category="flood", lat=35.0, lon=9.0)
    result = await _tick()
    # The flood, the drowning and the activation's own intervention inside the area (not the one outside).
    assert result["attached"] >= 2 and result["routed"] >= 1
    attached = {i["id"] for i in (await client.get(f"{URL}/axes/{axis_id}", headers=room(staff))).json()["incidents"]}
    assert {flood, before} <= attached and outside not in attached

    # Routed by field: the flood to the land guard; the drowning is far from any beach, the army only on order.
    routes = (await client.get(f"{URL}/axes/{axis_id}/seat-routings", headers=room(staff))).json()
    ours = [r for r in routes if r["incident_id"] in (flood, before)]
    assert [(r["seat_id"], r["incident_id"], r["mode"]) for r in ours] == [(land_seat["id"], flood, "request")]
    assert ours[0]["injured"] == 2 and "title" not in ours[0]
    assert {r["seat_id"] for r in routes} == {land_seat["id"]}
    assert (await _tick())["routed"] == 0  # once only

    # The member of the land guard: its seat, its routed interventions, its updates; never the maritime seat's.
    _, subject = await _member_of(guard, "الحرس البري")
    mine = (await client.get(f"{BODY}/seats", headers=member(staff, subject))).json()
    assert [s["seat"]["id"] for s in mine] == [land_seat["id"]] and mine[0]["route"] == "request"
    routed = (await client.get(f"{BODY}/seats/{land_seat['id']}/incidents", headers=member(staff, subject))).json()
    assert flood in [r["incident_id"] for r in routed] and before not in [r["incident_id"] for r in routed]
    receipt = f"{BODY}/seats/{land_seat['id']}/incidents/{flood}/receipt"
    assert (await client.post(receipt, headers=member(staff, subject))).status_code == 204
    assert (
        await client.get(f"{BODY}/seats/{sea_seat['id']}/updates", headers=member(staff, subject))
    ).status_code == 404

    update = {
        "done": "إجلاء 14 عائلة من حي الوادي",
        "means": {"personnel": 30, "vehicles": 6},
        "needs": "زورقان مطاطيان",
        "visibility": "shared",
    }
    r = await client.post(f"{BODY}/seats/{land_seat['id']}/updates", json=update, headers=member(staff, subject))
    assert r.status_code == 201, r.text
    assert r.json()["channel"] == "system" and r.json()["means"]["vehicles"] == 6
    empty = await client.post(f"{BODY}/seats/{land_seat['id']}/updates", json={}, headers=member(staff, subject))
    assert empty.status_code == 422

    # Report 15 (ح6): the partner bodies' means join the axis figures, from the latest update of each seat.
    figures = (await client.get(f"{URL}/axes/{axis_id}", headers=room(staff))).json()["axis"]["figures"]
    assert figures["partner_means"] == {"personnel": 30, "vehicles": 6}
    later = {"done": "تعزيز الإجلاء", "means": {"personnel": 40, "vehicles": 6, "boats": 2}, "visibility": "shared"}
    r = await client.post(f"{BODY}/seats/{land_seat['id']}/updates", json=later, headers=member(staff, subject))
    assert r.status_code == 201, r.text
    figures = (await client.get(f"{URL}/axes/{axis_id}", headers=room(staff))).json()["axis"]["figures"]
    assert figures["partner_means"] == {"personnel": 40, "vehicles": 6, "boats": 2}

    # The room records the army's update by phone, for the committee only: the guard never sees it.
    secret = {"done": "فتح ممر بالهندسة", "visibility": "committee", "channel": "phone"}
    r = await client.post(f"{URL}/seats/{army_seat['id']}/updates", json=secret, headers=room(staff))
    assert r.status_code == 201 and r.json()["channel"] == "phone"
    army_update = r.json()["id"]
    seen = (await client.get(f"{BODY}/seats/{land_seat['id']}/updates", headers=member(staff, subject))).json()
    assert [u["body_name"] for u in seen] == ["[SIM] الحرس الوطني"] * 2
    every = (await client.get(f"{URL}/axes/{axis_id}/seat-updates", headers=governor(staff))).json()
    assert len(every) == 3
    found = (await client.get(f"{URL}/axes/{axis_id}/seat-updates", params={"q": "زورق"}, headers=room(staff))).json()
    assert len(found) == 1  # the first update's needs only

    # Archived with its reason, never deleted.
    archive = f"{URL}/seat-updates/{army_update}/archive"
    assert (await client.post(archive, json={"reason": "x"}, headers=room(staff))).status_code == 422
    r = await client.post(archive, json={"reason": "مكرّرة مع حيثية سابقة"}, headers=room(staff))
    assert r.status_code == 200 and r.json()["status"] == "archived"
    assert (await client.post(archive, json={"reason": "مرة ثانية"}, headers=room(staff))).status_code == 409

    for path in ("seats/export", "seat-updates/export", "seat-routings/export"):
        for fmt in ("csv", "xlsx", "pdf"):
            exported = await client.get(f"{URL}/axes/{axis_id}/{path}", params={"format": fmt}, headers=room(staff))
            assert exported.status_code == 200, (path, fmt, exported.text)

    # Frozen with its reason; a frozen seat takes nothing more.
    frozen = await client.post(
        f"{URL}/seats/{sea_seat['id']}/freeze", json={"reason": "انتهى دور الحرس البحري"}, headers=room(staff)
    )
    assert frozen.status_code == 200 and frozen.json()["status"] == "frozen"
    r = await client.patch(f"{URL}/seats/{sea_seat['id']}", json={"zone_label": "أي شيء"}, headers=room(staff))
    assert r.status_code == 409
    listed = (await client.get(seats_url, headers=room(staff))).json()["items"]
    assert sea_seat["id"] not in {s["id"] for s in listed}
    assert len((await client.get(seats_url, params={"frozen": True}, headers=room(staff))).json()["items"]) == 3

    # The crisis ends: the loop freezes the seats still open and turns the switch off; the member has no seat left.
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE crisis.command_activation SET state = 'ended', ended_at = now() WHERE axis_id = :a"),
            {"a": axis_id},
        )
    assert (await _tick())["frozen"] == 2
    state = (await client.get(seats_url, headers=room(staff))).json()
    assert state["items"] == [] and state["auto_attach"] is False and state["crisis_active"] is False
    assert (await client.get(f"{BODY}/seats", headers=member(staff, subject))).json() == []

    # Report 15 (ح9): the national memory names the partner bodies, the means of their last update and their receipts.
    from app.modules.crisis.seats import memory_section

    async with get_system_sessionmaker()() as s:
        section = await memory_section(s, [uuid.UUID(axis_id)])
    assert "| [SIM] الحرس الوطني | الحرس البري | أفراد 40، عربات 6، زوارق 2 | 0 / 0 |" in section
    assert "| [SIM] الجيش الوطني | الهندسة | — | 0 / 0 |" in section


async def test_sim_scene_of_the_demonstration(no_crisis: None) -> None:  # noqa: F811
    """The [SIM] scene of ``python -m app.demo seed``: four representations (health too), reports routed, idempotent."""
    from app.demo_crisis import AXIS_NAME, seed_crisis_seats

    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE crisis.axis SET status = 'closed', closure = 'final', closed_at = now() "
                "WHERE name = :n AND status = 'open'"
            ),
            {"n": AXIS_NAME},
        )
    async with get_system_sessionmaker()() as s, s.begin():
        first = await seed_crisis_seats(s, 51, 35.8256, 10.6360)
    assert first["added"] is True and first["routed"] >= 2, first
    async with get_system_sessionmaker()() as s, s.begin():
        again = await seed_crisis_seats(s, 51, 35.8256, 10.6360)
        n = await s.scalar(
            text("SELECT count(*) FROM crisis.seat s JOIN crisis.axis a ON a.id = s.axis_id WHERE a.number = :n"),
            {"n": first["axis"]},
        )
        health = (
            await s.execute(
                text(
                    "SELECT i.category, i.title FROM crisis.seat_routing r JOIN crisis.seat s ON s.id = r.seat_id "
                    "JOIN crisis.axis a ON a.id = s.axis_id JOIN ops.incident i ON i.id = r.incident_id "
                    "WHERE a.number = :n AND s.sub_unit = 'الإدارة الجهوية للصحة'"
                ),
                {"n": first["axis"]},
            )
        ).all()
    assert again == {"axis": first["axis"], "added": False} and n == 4
    # The regional health directorate receives the flood with casualties, not the flood without any.
    titles = {t for _, t in health}
    assert "[SIM] انهيار سقف منزل غمرته المياه" in titles and "[SIM] طريق مقطوع بين قريتين" not in titles, health
