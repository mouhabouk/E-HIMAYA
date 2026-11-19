"""The automatic link with the partner bodies that have a system, OS20-1 (docs/phase-os20-1/design-os20-1.md): the
agreements, a share and its stages, the messages, the call bar, the partners' signed calls, the inbox, the closed report
and the axis the system administrator stops."""

import json
import time
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.liaison import exchange
from app.modules.liaison.models import Exchange, Share
from tests.test_features import revoke, rule
from tests.test_liaison import SFAX, URL, Staff, _body, _place
from tests.test_operations import new_incident

PARTNER = "/api/v1/partners/liaison/events"
PROFILE = {"casualties": "send", "means": "send", "description": "send", "warnings": "send", "photos": "reason"}


def _keeper(staff: Staff) -> dict[str, str]:
    return staff(["ops_manager"], None, name="مدير العمليات الوطني")


async def _agreement(
    client: httpx.AsyncClient, staff: Staff, body_id: str, channel: str, **extra: Any
) -> dict[str, Any]:
    keeper = _keeper(staff)
    current = (await client.get(f"{URL}/bodies/{body_id}/agreement", headers=keeper)).json()
    payload = {"channel": channel, "reference": "اتفاقية 2026/14", "profile": PROFILE, **extra}
    payload["version"] = current["version"]
    r = await client.put(f"{URL}/bodies/{body_id}/agreement", json=payload, headers=keeper)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def _party(client: httpx.AsyncClient, staff: Staff, room: dict[str, str], body_id: str) -> tuple[str, str]:
    incident_id, _ = await new_incident(client, staff, _place())
    assert (
        await client.put(f"{URL}/incidents/{incident_id}/level", json={"level": 2}, headers=room)
    ).status_code == 200
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties", json={"parties": [{"body_id": body_id}]}, headers=room
    )
    assert r.status_code == 200, r.text
    party = next(p for p in r.json()["parties"] if p["body_id"] == body_id)
    return incident_id, party["id"]


def _signed(
    secret: str, key_id: str, payload: dict[str, Any], idem: str, at: float | None = None
) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(payload).encode()
    stamp = str(int(at if at is not None else time.time()))
    return raw, {
        "Content-Type": "application/json",
        "X-Ehimaya-Key-Id": key_id,
        "X-Ehimaya-Timestamp": stamp,
        "X-Ehimaya-Signature": exchange.sign(secret, stamp, raw),
        "Idempotency-Key": idem,
    }


# ---------------------------------------------------------------- the agreements


async def test_agreements_are_national_and_guard_personal_data(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    body = await _body(client, room)
    keeper = _keeper(staff)
    blank = (await client.get(f"{URL}/bodies/{body['id']}/agreement", headers=room)).json()
    assert blank["version"] == 0 and blank["channel"] == "phone"

    payload = {"channel": "trial", "profile": PROFILE, "version": 0}
    for who in (room, staff(["ops_manager"], SFAX), staff(["operator"], None)):
        r = await client.put(f"{URL}/bodies/{body['id']}/agreement", json=payload, headers=who)
        assert r.status_code == 403, r.text
    r = await client.put(
        f"{URL}/bodies/{body['id']}/agreement", json={**payload, "profile": {"photos": "send"}}, headers=keeper
    )
    assert r.status_code == 422 and r.json()["detail"] == "personal_needs_reason"
    r = await client.put(f"{URL}/bodies/{body['id']}/agreement", json={**payload, "channel": "two_way"}, headers=keeper)
    assert r.status_code == 422 and r.json()["detail"] == "endpoint_required"

    agreement = await _agreement(client, staff, body["id"], "trial")
    assert agreement["channel"] == "trial" and agreement["version"] == 1
    # The kind, the place and the time always go; a field left out is never sent.
    assert agreement["profile"]["kind"] == "send" and agreement["profile"]["reporter"] == "never"
    stale = {**payload, "version": 0}
    r = await client.put(f"{URL}/bodies/{body['id']}/agreement", json=stale, headers=keeper)
    assert r.status_code == 409 and r.json()["detail"] == "version_conflict"

    # A key is shown once; the test of the trial channel answers [SIM].
    r = await client.post(f"{URL}/bodies/{body['id']}/agreement/key", headers=keeper)
    assert r.status_code == 200, r.text
    assert len(r.json()["secret"]) >= 32 and r.json()["agreement"]["key_id"] == r.json()["key_id"]
    assert "secret" not in (await client.get(f"{URL}/bodies/{body['id']}/agreement", headers=keeper)).json()
    r = await client.post(f"{URL}/bodies/{body['id']}/agreement/test", headers=keeper)
    assert r.status_code == 200 and r.json()["test_ok"] and r.json()["test_detail"].startswith("[SIM]")
    seen = (await client.get(f"{URL}/bodies/{body['id']}", headers=room)).json()
    assert seen["channel"] == "trial"


# ---------------------------------------------------------------- a share on the trial channel


async def test_a_share_moves_through_its_stages(client: httpx.AsyncClient, staff: Staff, session: AsyncSession) -> None:
    room = staff(["operator"], SFAX, name="عون صفاقس")
    body = await _body(client, room)
    await _agreement(client, staff, body["id"], "trial")
    incident_id, party_id = await _party(client, staff, room, body["id"])
    path = f"{URL}/incidents/{incident_id}/parties/{party_id}/share"

    offer = (await client.get(path, headers=room)).json()
    assert offer["channel"] == "trial" and offer["profile"]["photos"] == "reason"
    assert {"kind", "location", "opened_at"} <= set(offer["preview"]) and "reporter" not in offer["preview"]

    fields = ["kind", "location", "time", "casualties"]
    r = await client.post(path, json={"fields": [*fields, "reporter"]}, headers=room)
    assert r.status_code == 422 and r.json()["detail"] == "field_not_allowed"
    r = await client.post(path, json={"fields": [*fields, "photos"]}, headers=room)
    assert r.status_code == 422 and r.json()["detail"] == "reason_required"
    r = await client.post(path, json={"fields": fields, "note": "حريق في مستودع"}, headers=room)
    assert r.status_code == 201, r.text
    share = r.json()
    assert share["state"] == "received" and share["simulated"] and share["by_name"] == "عون صفاقس"
    assert not share["call_now"] and share["reason"] is None
    assert (await client.post(path, json={"fields": fields}, headers=room)).json()["detail"] == "already_shared"

    # The report shows the body's channel and its share.
    view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
    party = next(p for p in view["parties"] if p["id"] == party_id)
    assert party["channel"] == "trial" and party["share"]["id"] == share["id"]

    # Messages both ways on the trial channel.
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{party_id}/messages", json={"text": "هل تحتاجون دعما؟"}, headers=room
    )
    assert r.status_code == 200 and r.json()["messages"][-1]["received_at"]
    r = await client.post(f"{URL}/incidents/{incident_id}/parties/{party_id}/share/update", headers=room)
    assert r.status_code == 200, r.text

    # The trial partner accepts, sets off and arrives [SIM]; never back.
    row = await session.get(Share, uuid.UUID(share["id"]))
    assert row is not None and row.received_at is not None
    start = row.received_at
    await exchange.simulate(session, start + timedelta(seconds=exchange.SIM_ACCEPT_S + 1))
    await session.refresh(row)
    assert row.state == "accepted" and row.means and row.eta_at
    await exchange.simulate(session, start + timedelta(seconds=exchange.SIM_EN_ROUTE_S + 2))
    await session.refresh(row)
    assert row.state == "en_route"
    assert row.eta_at is not None
    await exchange.simulate(session, row.eta_at + timedelta(seconds=1))
    await session.refresh(row)
    assert row.state == "on_scene"
    assert not await exchange.apply_share_event(session, row, "share.accepted", {}, datetime.now(UTC))
    await session.commit()

    log = (await client.get(f"{URL}/exchange", params={"body_id": body["id"]}, headers=room)).json()
    events = {e["event"] for e in log["items"]} if isinstance(log, dict) else {e["event"] for e in log}
    assert {"incident.shared", "message.sent", "incident.updated", "share.accepted", "share.on_scene"} <= events

    # Closed: the share is read-only.
    close = {"outcome": "resolved", "summary": "انتهى التدخل دون إصابات"}
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/close", json=close, headers=staff(["field_commander"])
    )
    assert r.status_code == 200, r.text
    r = await client.post(f"{URL}/incidents/{incident_id}/parties/{party_id}/share/update", headers=room)
    assert r.status_code == 409 and r.json()["detail"] == "closed_record"


async def test_a_phone_body_stays_on_the_phone(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    body = await _body(client, room)
    incident_id, party_id = await _party(client, staff, room, body["id"])
    path = f"{URL}/incidents/{incident_id}/parties/{party_id}/share"
    r = await client.post(path, json={"fields": ["kind", "location", "time"]}, headers=room)
    assert r.status_code == 409 and r.json()["detail"] == "phone_only"


# ---------------------------------------------------------------- a real endpoint


async def test_no_receipt_raises_the_call_bar(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    room = staff(["operator"], SFAX)
    body = await _body(client, room)
    await _agreement(client, staff, body["id"], "two_way", endpoint="https://partner.example.tn/ehimaya", attempts=1)
    key = (await client.post(f"{URL}/bodies/{body['id']}/agreement/key", headers=_keeper(staff))).json()
    secret = key["secret"]
    calls: list[httpx.Request] = []

    def down(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return httpx.Response(503)

    monkeypatch.setattr(exchange, "transport", httpx.MockTransport(down))
    incident_id, party_id = await _party(client, staff, room, body["id"])
    path = f"{URL}/incidents/{incident_id}/parties/{party_id}/share"
    r = await client.post(path, json={"fields": ["kind", "location", "time"]}, headers=room)
    assert r.status_code == 201, r.text
    assert r.json()["state"] == "pending" and r.json()["call_now"] and r.json()["attempts"] == 1
    # The call is signed with the body's key over «timestamp.body», with its idempotency key.
    sent = calls[0]
    stamp = sent.headers["X-Ehimaya-Timestamp"]
    assert exchange.signature_valid(secret, stamp, sent.content, sent.headers["X-Ehimaya-Signature"])
    assert sent.headers["Idempotency-Key"] and sent.headers["X-Ehimaya-Key-Id"] == key["key_id"]
    payload = json.loads(sent.content)
    assert (
        payload["event"] == "incident.shared"
        and "<alert" in payload["cap"]
        and payload["distribution"]["status"] == "Actual"
    )

    # A signed answer from the body: received; an unsigned one is not trusted.
    def up(request: httpx.Request) -> httpx.Response:
        raw = b'{"received":true}'
        now = str(int(time.time()))
        return httpx.Response(
            200,
            content=raw,
            headers={"X-Ehimaya-Timestamp": now, "X-Ehimaya-Signature": exchange.sign(secret, now, raw)},
        )

    monkeypatch.setattr(exchange, "transport", httpx.MockTransport(up))
    r = await client.post(
        f"{URL}/incidents/{incident_id}/parties/{party_id}/messages", json={"text": "تأكيد الاستلام"}, headers=room
    )
    assert r.status_code == 200 and r.json()["messages"][-1]["received_at"]


async def test_partners_call_with_signed_events(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    room = staff(["operator"], SFAX)
    body = await _body(client, room)
    await _agreement(client, staff, body["id"], "two_way", endpoint="https://partner.example.tn/ehimaya")
    key = (await client.post(f"{URL}/bodies/{body['id']}/agreement/key", headers=_keeper(staff))).json()
    secret, key_id = key["secret"], key["key_id"]
    monkeypatch.setattr(exchange, "transport", httpx.MockTransport(lambda _: httpx.Response(503)))
    incident_id, party_id = await _party(client, staff, room, body["id"])
    share = (
        await client.post(
            f"{URL}/incidents/{incident_id}/parties/{party_id}/share",
            json={"fields": ["kind", "location", "time"]},
            headers=room,
        )
    ).json()

    accepted = {"event": "share.accepted", "share": share["id"], "data": {"means": "دورية 12", "eta_min": 9}}
    raw, headers = _signed(secret, key_id, accepted, f"acc-{uuid.uuid4()}")
    r = await client.post(PARTNER, content=raw, headers=headers)
    assert r.status_code == 200, r.text
    assert exchange.signature_valid(
        secret, r.headers["X-Ehimaya-Timestamp"], r.content, r.headers["X-Ehimaya-Signature"]
    )
    again = await client.post(PARTNER, content=raw, headers=headers)
    assert again.json()["duplicate"] and again.json()["id"] == r.json()["id"]
    view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
    mine = next(p for p in view["parties"] if p["id"] == party_id)["share"]
    assert mine["state"] == "accepted" and mine["means"] == "دورية 12" and mine["eta_at"] and not mine["call_now"]

    message = {"event": "message.sent", "share": share["id"], "data": {"text": "وصلنا بعد 9 دقائق"}}
    raw, headers = _signed(secret, key_id, message, f"msg-{uuid.uuid4()}")
    assert (await client.post(PARTNER, content=raw, headers=headers)).status_code == 200

    # Refused and logged: a wrong signature, an unknown key, an old clock, an unknown event.
    raw, headers = _signed(secret, key_id, accepted, f"bad-{uuid.uuid4()}")
    r = await client.post(PARTNER, content=raw, headers={**headers, "X-Ehimaya-Signature": "sha256=00"})
    assert (r.status_code, r.json()["detail"]) == (401, "bad_signature")
    raw, headers = _signed(secret, "nokey", accepted, f"unk-{uuid.uuid4()}")
    assert (await client.post(PARTNER, content=raw, headers=headers)).json()["detail"] == "unknown_key"
    raw, headers = _signed(secret, key_id, accepted, f"old-{uuid.uuid4()}", time.time() - 3600)
    assert (await client.post(PARTNER, content=raw, headers=headers)).json()["detail"] == "clock_skew"
    raw, headers = _signed(secret, key_id, {"event": "share.deleted", "share": share["id"]}, f"evt-{uuid.uuid4()}")
    assert (await client.post(PARTNER, content=raw, headers=headers)).status_code == 422

    # An offer waits in the inbox of the room of the place.
    place = _place()
    offer = {
        "event": "incident.offered",
        "ref": "GN-2026-1180",
        "data": {"title": "حادث مرور على الطريق الوطني", "lat": place["lat"], "lon": place["lon"]},
    }
    raw, headers = _signed(secret, key_id, offer, f"off-{uuid.uuid4()}")
    r = await client.post(PARTNER, content=raw, headers=headers)
    assert r.status_code == 200 and r.json()["offer"]
    inbox = (await client.get(f"{URL}/inbox", params={"state": "new"}, headers=room)).json()
    items = inbox["items"] if isinstance(inbox, dict) else inbox
    assert r.json()["offer"] in {i["id"] for i in items}

    log = (await client.get(f"{URL}/exchange", params={"body_id": body["id"]}, headers=room)).json()
    rows = log["items"] if isinstance(log, dict) else log
    assert {"bad_signature", "clock_skew"} <= {row.get("error") for row in rows}


# ---------------------------------------------------------------- the inbox


async def test_the_inbox_needs_a_human(client: httpx.AsyncClient, staff: Staff, session: AsyncSession) -> None:
    room = staff(["operator"], SFAX, name="عون صفاقس")
    body = await _body(client, room)
    await _agreement(client, staff, body["id"], "trial")
    sim = {"body_id": body["id"], "title": "[SIM] تسرب غاز", "location": _place()}
    r = await client.post(f"{URL}/inbox/sim", json=sim, headers=room)
    assert r.status_code == 201, r.text
    first = r.json()
    assert first["state"] == "new" and first["simulated"]

    r = await client.post(f"{URL}/inbox/{first['id']}/decline", json={"reason": "خارج الاختصاص"}, headers=room)
    assert r.status_code == 200 and r.json()["state"] == "declined"
    r = await client.post(f"{URL}/inbox/{first['id']}/create", json={}, headers=room)
    assert r.status_code == 409

    second = (await client.post(f"{URL}/inbox/sim", json={**sim, "location": _place()}, headers=room)).json()
    r = await client.post(f"{URL}/inbox/{second['id']}/create", json={"category": "fire"}, headers=room)
    assert r.status_code == 200, r.text
    created = r.json()
    assert created["state"] == "created" and created["report_id"] and created["decided_by_name"] == "عون صفاقس"
    report = (await client.get(f"/api/v1/staff/reports/{created['report_id']}", headers=room)).json()
    assert report["intake_channel"] == "partner"

    third = (await client.post(f"{URL}/inbox/sim", json={**sim, "location": _place()}, headers=room)).json()
    incident_id, _ = await new_incident(client, staff, _place())
    r = await client.post(f"{URL}/inbox/{third['id']}/link", json={"incident_id": incident_id}, headers=room)
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "linked" and r.json()["incident_id"] == incident_id
    view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
    assert body["id"] in {p["body_id"] for p in view["parties"]}

    # The answers go back to the body (the trial partner receives them at once).
    replies = await session.scalars(
        select(Exchange.event).where(Exchange.body_id == uuid.UUID(body["id"]), Exchange.direction == "out")
    )
    assert {"offer.declined", "offer.taken"} <= set(replies)

    # A phone body cannot offer.
    phone = await _body(client, room)
    r = await client.post(f"{URL}/inbox/sim", json={**sim, "body_id": phone["id"]}, headers=room)
    assert r.status_code == 409 and r.json()["detail"] == "trial_only"


# ---------------------------------------------------------------- the axis in the administrator's hands


async def test_stopped_link_falls_back_to_the_phone(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    body = await _body(client, room)
    await _agreement(client, staff, body["id"], "trial")
    incident_id, party_id = await _party(client, staff, room, body["id"])
    r = await rule(
        client, staff, feature_key="idea.liaison_exchange", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    stop = r.json()["id"]
    try:
        view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
        party = next(p for p in view["parties"] if p["id"] == party_id)
        assert party["channel"] == "phone" and party["share"] is None and party["phones"]
        r = await client.post(
            f"{URL}/incidents/{incident_id}/parties/{party_id}/share",
            json={"fields": ["kind", "location", "time"]},
            headers=room,
        )
        assert r.status_code == 403 and r.json()["detail"] == "feature_hidden"
        assert (await client.get(f"{URL}/inbox", headers=room)).status_code == 403
        assert (await client.post(PARTNER, content=b"{}")).status_code == 503
        # The phone liaison itself stays.
        assert (await client.get(f"{URL}/bodies", headers=room)).status_code == 200
    finally:
        await revoke(client, staff, stop)
    view = (await client.get(f"{URL}/incidents/{incident_id}", headers=room)).json()
    assert next(p for p in view["parties"] if p["id"] == party_id)["channel"] == "trial"
