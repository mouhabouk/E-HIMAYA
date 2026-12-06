"""«ء-حماية شريك», phase 2 (0172): a request in every direction, the room following every one.

The room shares a report with a body inside the platform: the body reads it in its app (channel ``app``), answers it
with the steps of a share and writes short messages. A body asks another body: the asked body answers, the two write,
the room follows it in its inbox and cannot decline it in their place. A body asks the room: the room decides it in
its inbox as before. Our teams' positions only inside a request addressed to the body, gone once its report closes."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from tests.test_features import revoke, rule
from tests.test_liaison import SFAX, URL, Staff, _body, _place
from tests.test_operations import make_resource, new_incident

BODY = "/api/v1/staff/body"


async def _inside(
    client: httpx.AsyncClient, room: dict[str, str], staff: Staff, name: str
) -> tuple[str, dict[str, str]]:
    """A body inside the platform and one active member of it (its account id is the token's subject)."""
    body = await _body(client, room, name=f"[SIM] {name} {uuid.uuid4().hex[:4]}")
    sub = f"member-{uuid.uuid4().hex[:8]}"
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("UPDATE liaison.body SET mode = 'inside' WHERE id = :id"), {"id": body["id"]})
        await s.execute(
            text(
                "INSERT INTO liaison.body_account "
                "(body_id, full_name, username, status, account_id, requested_by, decided_at) "
                "VALUES (:b, :n, :u, 'active', :sub, 'test', now())"
            ),
            {"b": body["id"], "n": f"عضو {name}", "u": sub, "sub": sub},
        )
    return body["id"], staff(["partner_body"], gouvernorat=None, sub=sub, name=f"عضو {name}")


async def _mine(client: httpx.AsyncClient, member: dict[str, str], request_id: str) -> dict[str, Any]:
    r = await client.get(f"{BODY}/requests", headers=member)
    assert r.status_code == 200, r.text
    return next(x for x in r.json() if x["id"] == request_id)  # type: ignore[no-any-return]


async def test_the_room_shares_a_report_and_the_body_answers_from_its_app(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    room = staff(["operator"], SFAX, name="عون صفاقس")
    health, nurse = await _inside(client, room, staff, "الصحة")
    incident_id, _ = await new_incident(client, staff, _place())
    assert (
        await client.put(f"{URL}/incidents/{incident_id}/level", json={"level": 2}, headers=room)
    ).status_code == 200
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties", json={"parties": [{"body_id": health}]}, headers=room
    )
    party = next(p for p in r.json()["parties"] if p["body_id"] == health)
    assert party["channel"] == "app"
    offer = (await client.get(f"{URL}/incidents/{incident_id}/parties/{party['id']}/share", headers=room)).json()
    assert offer["channel"] == "app"

    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{party['id']}/share",
        json={"fields": ["kind", "location", "time"], "note": "مصابون في الطريق"},
        headers=room,
    )
    assert r.status_code == 201, r.text
    share = r.json()
    # Kept in the server for the app: received by the server at once, pending until the body reads it.
    assert share["channel"] == "app" and share["state"] == "pending" and not share["call_now"]

    mine = await _mine(client, nurse, share["id"])
    assert (mine["kind"], mine["direction"], mine["from_name"], mine["state"]) == ("share", "in", "القاعة", "pending")
    assert mine["can_answer"] and mine["can_message"] and mine["lat"] is not None

    answer = f"{BODY}/requests/{share['id']}/answer"
    r = await client.post(answer, json={"state": "accepted", "means": "سيارة إسعاف", "eta_min": 9}, headers=nurse)
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "accepted" and r.json()["means"] == "سيارة إسعاف"
    # Never back.
    r = await client.post(answer, json={"state": "received"}, headers=nurse)
    assert (r.status_code, r.json()["detail"]) == (409, "answer_refused")
    # A refusal says why.
    r = await client.post(answer, json={"state": "declined"}, headers=nurse)
    assert (r.status_code, r.json()["detail"]) == (422, "reason_required")

    r = await client.post(f"{BODY}/requests/{share['id']}/messages", json={"text": "نصل بعد تسع دقائق"}, headers=nurse)
    assert r.status_code == 200, r.text
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{party['id']}/messages", json={"text": "المدخل من الشمال"}, headers=room
    )
    assert r.status_code == 200, r.text
    view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
    seen = next(p for p in view["parties"] if p["id"] == party["id"])["share"]
    assert seen["state"] == "accepted" and seen["means"] == "سيارة إسعاف"
    assert [(m["direction"], m["text"]) for m in seen["messages"]] == [
        ("in", "نصل بعد تسع دقائق"),
        ("out", "المدخل من الشمال"),
    ]
    mine = await _mine(client, nurse, share["id"])
    assert [m["direction"] for m in mine["messages"]] == ["in", "out"]

    # PTN-03: our means on the report reach the body inside this request only, gone once it closes or is withheld.
    resource = await make_resource(client, staff)
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE ops.resource SET location = ST_GeogFromText('POINT(10.76 34.74)'), location_at = now() "
                "WHERE id = :id"
            ),
            {"id": resource["id"]},
        )
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments", json={"resource_id": resource["id"]}, headers=room
    )
    assert r.status_code == 201, r.text
    teams = (await _mine(client, nurse, share["id"]))["teams"]
    assert [(t["label"], round(t["lat"], 2)) for t in teams] == [(resource["label"], 34.74)]
    r = await rule(
        client, staff, feature_key="partner_body_requests.teams", effect="hide", target_kind="everyone", target="*"
    )
    stop = r.json()["id"]
    try:
        assert (await _mine(client, nurse, share["id"]))["teams"] == []
    finally:
        await revoke(client, staff, stop)
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("UPDATE ops.incident SET status = 'closed' WHERE id = :id"), {"id": incident_id})
    closed = await _mine(client, nurse, share["id"])
    assert closed["closed"] and closed["teams"] == [] and not closed["can_answer"]


async def test_a_body_asks_another_body_and_the_room_follows(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX, name="عون صفاقس")
    forests, ranger = await _inside(client, room, staff, "الغابات")
    equipment, engineer = await _inside(client, room, staff, "التجهيز")

    peers = (await client.get(f"{BODY}/peers", headers=ranger)).json()
    assert equipment in {p["id"] for p in peers} and forests not in {p["id"] for p in peers}

    place = _place()
    ask = {
        "to_body_id": equipment,
        "nature": "support",
        "title": "[SIM] جرافة لفتح مسلك نحو الحريق",
        "lat": place["lat"],
        "lon": place["lon"],
    }
    r = await client.post(f"{BODY}/requests", json=ask, headers=ranger)
    assert r.status_code == 201, r.text
    asked = r.json()
    assert (asked["direction"], asked["state"], asked["can_answer"]) == ("out", "pending", False)
    rid = asked["id"]

    theirs = await _mine(client, engineer, rid)
    assert theirs["direction"] == "in" and theirs["can_answer"] and theirs["by_name"] == "عضو الغابات"
    # The asking body does not answer its own request.
    r = await client.post(f"{BODY}/requests/{rid}/answer", json={"state": "received"}, headers=ranger)
    assert (r.status_code, r.json()["detail"]) == (403, "not_asked")
    r = await client.post(
        f"{BODY}/requests/{rid}/answer", json={"state": "en_route", "means": "جرافة", "eta_min": 30}, headers=engineer
    )
    assert r.status_code == 200 and r.json()["state"] == "en_route"
    for who, words in ((ranger, "المسلك من الجهة الغربية"), (engineer, "مفهوم")):
        assert (
            await client.post(f"{BODY}/requests/{rid}/messages", json={"text": words}, headers=who)
        ).status_code == 200
    mine = await _mine(client, ranger, rid)
    assert mine["state"] == "en_route" and [m["direction"] for m in mine["messages"]] == ["in", "out"]

    # The room follows it, and does not decline it in the asked body's place.
    keeper = staff(["ops_manager"], None, name="القاعة المركزية")
    between = (await client.get(f"{URL}/inbox", params={"between": "true"}, headers=keeper)).json()
    row = next(x for x in between if x["id"] == rid)
    assert row["to_body_id"] == equipment and row["answer_state"] == "en_route" and len(row["messages"]) == 2
    r = await client.post(f"{URL}/inbox/{rid}/decline", json={"reason": "خارج الاختصاص"}, headers=keeper)
    assert (r.status_code, r.json()["detail"]) == (409, "between_bodies")
    to_room = (await client.get(f"{URL}/inbox", params={"between": "false"}, headers=keeper)).json()
    assert rid not in {x["id"] for x in to_room}

    # A body that is not inside is not asked.
    outside = await _body(client, room)
    r = await client.post(f"{BODY}/requests", json={**ask, "to_body_id": outside["id"]}, headers=ranger)
    assert (r.status_code, r.json()["detail"]) == (404, "body_not_found")


async def test_a_body_asks_the_room(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX, name="عون صفاقس")
    _, officer = await _inside(client, room, staff, "الحرس")
    r = await client.post(
        f"{BODY}/requests", json={"nature": "incident", "title": "[SIM] غريق قرب الميناء", **_coords()}, headers=officer
    )
    assert r.status_code == 201, r.text
    rid = r.json()["id"]
    assert r.json()["to_name"] == "القاعة" and r.json()["state"] == "new" and not r.json()["can_message"]
    r = await client.post(f"{URL}/inbox/{rid}/decline", json={"reason": "بلاغ مكرر"}, headers=room)
    assert r.status_code == 200, r.text
    mine = await _mine(client, officer, rid)
    assert mine["state"] == "declined" and mine["closed"] and mine["reason"] == "بلاغ مكرر"
    r = await client.get(f"{BODY}/requests", params={"q": "غريق"}, headers=officer)
    assert [x["id"] for x in r.json()] == [rid]
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{BODY}/requests/export", params={"format": fmt}, headers=officer)
        assert r.status_code == 200, (fmt, r.text)


async def test_the_administrator_withholds_a_new_request(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    _, member = await _inside(client, room, staff, "الشرطة")
    r = await rule(
        client, staff, feature_key="partner_body_requests.add", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    stop = r.json()["id"]
    try:
        r = await client.post(f"{BODY}/requests", json={"title": "[SIM] دعم", **_coords()}, headers=member)
        assert r.status_code == 403, r.text
        assert (await client.get(f"{BODY}/requests", headers=member)).status_code == 200
    finally:
        await revoke(client, staff, stop)


def _coords() -> dict[str, float]:
    place = _place()
    return {"lat": place["lat"], "lon": place["lon"]}


async def test_the_body_colour_inside_the_royal_frame(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    body_id, member = await _inside(client, room, staff, "التجهيز")
    assert (await client.get(f"{BODY}/me", headers=member)).json()["colour"] is None
    current = (await client.get(f"{URL}/bodies/{body_id}", headers=room)).json()
    r = await client.patch(
        f"{URL}/bodies/{body_id}", json={"colour": "amber", "version": current["version"]}, headers=room
    )
    assert r.status_code == 200 and r.json()["colour"] == "amber", r.text
    assert (await client.get(f"{BODY}/me", headers=member)).json()["colour"] == "amber"
    # Never the emergency red.
    r = await client.patch(
        f"{URL}/bodies/{body_id}", json={"colour": "red", "version": r.json()["version"]}, headers=room
    )
    assert r.status_code == 422


# ---------------------------------------------------------------- short SMS codes: an answer without internet


def _eh4(key: str, member: str, request: str, code: str, eta: int = 0, at: datetime | None = None) -> str:
    """The message the partner app writes (apps/mobile/lib/staff/body_sms.dart)."""
    from app.modules.liaison import body_sms

    ts = str(int((at or datetime.now(UTC)).timestamp()))
    m, r = member.replace("-", ""), request.replace("-", "")
    signed = "|".join(("EH4", m, r, code, str(eta), ts))
    return f"EH4 {m} {r} {code} {eta} {ts} {body_sms.sign(key, signed)}"


async def test_a_body_answers_by_short_sms_without_internet(client: httpx.AsyncClient, staff: Staff) -> None:
    from tests.test_crew_offline import _sms

    room = staff(["operator"], SFAX)
    health, nurse = await _inside(client, room, staff, "الصحة")
    incident_id, _ = await new_incident(client, staff, _place())
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties", json={"parties": [{"body_id": health}]}, headers=room
    )
    party = next(p for p in r.json()["parties"] if p["body_id"] == health)
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{party['id']}/share",
        json={"fields": ["kind", "location", "time"]},
        headers=room,
    )
    assert r.status_code == 201, r.text
    share = r.json()["id"]

    key = (await client.post(f"{BODY}/sms-key", headers=nurse)).json()
    assert (await client.post(f"{BODY}/sms-key", headers=nurse)).json() == key  # made once, kept on the phone
    member = str(key["member_id"])

    # A wrong key: ignored. «A 9»: accepted, arriving in nine minutes; the room reads it as from the app.
    assert (await _sms(client, _eh4("0" * 32, member, share, "A", 9)))["reason"] == "invalid_signature"
    accepted = _eh4(key["key"], member, share, "A", 9, datetime.now(UTC) - timedelta(seconds=30))
    assert (await _sms(client, accepted))["status"] == "applied"
    assert (await _mine(client, nurse, share))["state"] == "accepted"
    # A replay is ignored; a step back is refused as in the app; «S»: on scene.
    assert (await _sms(client, accepted))["reason"] == "replayed"
    back = _eh4(key["key"], member, share, "R", at=datetime.now(UTC) - timedelta(seconds=20))
    assert (await _sms(client, back))["reason"] == "answer_refused"
    assert (await _sms(client, _eh4(key["key"], member, share, "S")))["status"] == "applied"
    assert (await _mine(client, nurse, share))["state"] == "on_scene"
    async with get_system_sessionmaker()() as s:
        via = (
            await s.scalars(
                text(
                    "SELECT details->>'via' FROM audit.log WHERE action = 'liaison.body_share_answer' "
                    "AND target = :t ORDER BY at"
                ),
                {"t": f"incident:{incident_id}"},
            )
        ).all()
    assert via == ["sms", "sms"]

    # The administrator withholds the short codes: the next message is ignored.
    r = await rule(
        client, staff, feature_key="partner_body_requests.sms", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    try:
        later = _eh4(key["key"], member, share, "D", at=datetime.now(UTC) + timedelta(seconds=5))
        assert (await _sms(client, later))["reason"] == "feature_hidden"
        assert (await client.post(f"{BODY}/sms-key", headers=nurse)).status_code == 403
    finally:
        await revoke(client, staff, r.json()["id"])


# ---------------------------------------------------------------- hand-over between bodies, on one record


async def test_a_mission_is_handed_over_between_bodies(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    health, nurse = await _inside(client, room, staff, "الصحة")
    forest, ranger = await _inside(client, room, staff, "الغابات")
    incident_id, _ = await new_incident(client, staff, _place())
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties",
        json={"parties": [{"body_id": health}, {"body_id": forest}]},
        headers=room,
    )
    parties = {p["body_id"]: p for p in r.json()["parties"]}

    # The room hands the injured over to health on the share it sent.
    share_url = f"{URL}/incidents/{incident_id}/parties/{parties[health]['id']}/share"
    r = await client.post(share_url, json={"fields": ["kind", "location", "time"]}, headers=room)
    assert r.status_code == 201, r.text
    assert r.json()["purpose"] == "inform"
    r = await client.post(f"{share_url}/handover", json={"what": "injured"}, headers=room)
    assert r.status_code == 200, r.text
    assert (r.json()["purpose"], r.json()["handover_what"]) == ("handover", "injured")
    assert (await client.post(f"{share_url}/handover", json={"what": "injured"}, headers=room)).status_code == 409
    mine = await _mine(client, nurse, r.json()["id"])
    assert (mine["nature"], mine["handover_what"]) == ("handover", "injured")

    # The forests were asked too; they hand the fire over to health: the report and the place go with it.
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{parties[forest]['id']}/share",
        json={"fields": ["kind", "location", "time"]},
        headers=room,
    )
    forest_share = r.json()["id"]
    hand = {
        "to_body_id": health,
        "nature": "handover",
        "handover_of": forest_share,
        "handover_what": "fire",
        "title": "[SIM] تسليم الحريق",
    }
    assert (
        await client.post(f"{BODY}/requests", json={**hand, "handover_what": None}, headers=ranger)
    ).status_code == 422
    r = await client.post(f"{BODY}/requests", json=hand, headers=ranger)
    assert r.status_code == 201, r.text
    given = r.json()
    assert (given["nature"], given["handover_of"], given["lat"] is not None) == ("handover", forest_share, True)
    # Once only, while open.
    r = await client.post(f"{BODY}/requests", json=hand, headers=ranger)
    assert (r.status_code, r.json()["detail"]) == (409, "already_handed_over")

    # Health takes it over with the same steps; the forests read it on the request they handed over.
    r = await client.post(f"{BODY}/requests/{given['id']}/answer", json={"state": "on_scene"}, headers=nurse)
    assert r.status_code == 200, r.text
    handed = await _mine(client, ranger, forest_share)
    assert (handed["handed_to"], handed["handed_state"]) == (given["to_name"], "on_scene")
    # The room follows it in its inbox, on the report.
    rows = (await client.get(f"{URL}/inbox", params={"between": True}, headers=room)).json()
    row = next(x for x in rows if x["id"] == given["id"])
    assert (row["kind"], row["handover_what"]) == ("handover", "fire")

    # The administrator withholds the hand-over.
    r = await rule(
        client, staff, feature_key="partner_body_requests.handover", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    stop = r.json()["id"]
    try:
        r = await client.post(
            f"{BODY}/requests", json={**hand, "handover_of": mine["id"], "to_body_id": forest}, headers=nurse
        )
        assert r.status_code == 403, r.text
    finally:
        await revoke(client, staff, stop)
