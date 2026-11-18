"""Data sync across the platform (Yamen 2026-11-17; additions/37-data-sync/plan.md): the rules alone, then the path.

A place of a map layer corrected by the mapping team reaches the survey point called up from it (approved, «updated
by»), the changes feed of every screen and phone (read from the traceability, scoped by gouvernorat), the card's
history, the live event of the worker, and the administrator's monitor. The field only proposes; the period of each
surface is a setting; the axis is in the administrator's hands."""

import json
import secrets
import uuid
from collections.abc import Callable
from datetime import UTC, datetime
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.sync import domain, worker
from tests.test_features import revoke, rule
from tests.test_field_survey import URL, G, Survey, _sub

Staff = Callable[..., dict[str, str]]
SYNC = "/api/v1/staff/sync"
REASON = "[SIM] اختبار مزامنة البيانات"


# ---------------------------------------------------------------- the rules alone


def test_settings_cursor_scope_and_compaction() -> None:
    full = domain.validate_settings({"default_s": 30, "surfaces": {"staff_app": {"mode": "poll", "every_s": 10}}})
    assert set(full["surfaces"]) == set(domain.SURFACES)
    rules = domain.settings_of(full)
    assert domain.every_s(rules, "staff_app") == 10 and domain.every_s(rules, "survey_app") == 30
    assert domain.every_s(rules, "citizen_app") == 120
    with pytest.raises(ValueError):
        domain.validate_settings({"default_s": 2})
    with pytest.raises(ValueError):
        domain.validate_settings({"surfaces": {"fax": {}}})

    assert domain.parse_cursor("12.34") == (12, 34)
    assert domain.parse_cursor(None) is None and domain.parse_cursor("x.1") is None and domain.parse_cursor("1") is None

    now = datetime.now(UTC)
    a = domain.Item(source="journal", seq=1, kind="aw_marker", id="a", op="U", gouvernorat_code=32, at=now)
    b = domain.Item(source="log", seq=2, kind="layer_feature", id="b", op="U", layer="beaches", at=now)
    assert domain.visible(a, False, 32) and not domain.visible(a, False, 11) and domain.visible(b, False, 11)
    assert domain.gouvernorat_codes([a]) == [32] and domain.gouvernorat_codes([a, b]) == []

    many = [b.model_copy(update={"seq": i, "id": f"f{i}"}) for i in range(worker.EVENT_ITEMS + 5)]
    out = worker.compact([*many, a])
    assert [(i.kind, i.id) for i in out] == [("layer", "beaches"), ("aw_marker", "a")]
    assert len(worker.compact([a, a.model_copy(update={"seq": 9})])) == 1

    item = domain.log_item(
        5, "layer.feature_update", "layer:beaches", {"feature": "f1", "fields": ["props"], "actor_name": "س"}, now
    )
    assert item is not None and (item.kind, item.id, item.layer, item.by, item.fields) == (
        "layer_feature",
        "f1",
        "beaches",
        "س",
        ["props"],
    )
    assert domain.log_item(6, "layer.export", "layer:beaches", {}, now) is None
    row = domain.journal_item(
        7, "survey", "point", "U", {"id": "p1"}, ["values", "updated_at"], {"layer_id": "L"}, None, 32, now, "ع"
    )
    assert row is not None and (row.kind, row.id, row.layer, row.fields) == ("survey_point", "p1", "L", ["values"])
    # A part of a card names its card (Yamen 2026-11-18): an institution's equipment is a change of the institution.
    part = domain.journal_item(8, "org", "equipment", "U", {"id": "e1"}, ["name"], {"org_id": "o1"}, None, 32, now, "ع")
    assert part is not None and (part.kind, part.id) == ("org", "o1")
    status = domain.journal_item(
        9, "cap", "status", "I", {"id": "s1"}, None, {"hospital_id": "h1"}, None, 32, now, None
    )
    assert status is not None and (status.kind, status.id) == ("hospital", "h1")
    setting = domain.journal_item(
        10, "platform", "setting", "U", {"key": "sync.data"}, ["value"], None, None, None, now, "م"
    )
    assert setting is not None and (setting.kind, setting.id) == ("setting", "sync.data")
    public = domain.public_item(part)
    assert public.by is None and public.fields == [] and public.id == "o1"


# ---------------------------------------------------------------- the path


async def _changes(client: httpx.AsyncClient, h: dict[str, str], since: str | None, **params: Any) -> dict[str, Any]:
    r = await client.get(f"{SYNC}/changes", headers=h, params={**({"since": since} if since else {}), **params})
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def test_a_corrected_place_reaches_every_surface(client: httpx.AsyncClient, staff: Staff) -> None:
    sv = await Survey(client, staff).build(1)
    # A layer of the map with one place, called up by a survey; the agent surveys it.
    key = f"sy_{secrets.token_hex(3)}"
    r = await client.post(
        "/api/v1/staff/layers",
        headers=sv.admin,
        json={
            "key": key,
            "name": {"ar": "[SIM] مستشفيات", "fr": "Hôpitaux", "en": "Hospitals"},
            "icon": "pin",
            "colour": "#00695C",
            "source": "SIM",
            "licence": "SIM",
            "status": "published",
            "reason": REASON,
        },
    )
    assert r.status_code == 201, r.text
    lat, lon = sv.at(0, 0)
    r = await client.post(
        f"/api/v1/staff/layers/{key}/features",
        headers=sv.admin,
        json={"name": "مستشفى منزل تميم", "lat": lat, "lon": lon, "props": {"beds": "6"}, "reason": REASON},
    )
    assert r.status_code == 201, r.text
    place = r.json()
    r = await client.post(
        f"{URL}/layers/from-existing", headers=sv.admin, json={"layer_key": key, "key": key, "one": "مستشفى"}
    )
    assert r.status_code == 201, r.text
    survey = r.json()
    sv.mine.add(survey["id"])
    await sv.assign(survey, {"kind": "gouvernorat", "gouvernorat_code": G})
    phone = await sv.phone(0)

    room = staff(["operator"], gouvernorat=G, sub=f"room-{secrets.token_hex(3)}")
    other = staff(["operator"], gouvernorat=11, sub=f"room-{secrets.token_hex(3)}")
    first = await _changes(client, room, None, label="قاعة جندوبة")
    assert first["reset"] is True and first["items"] == [] and first["rule"]["every_s"] == 20
    assert first["rule"]["mode"] == "live"
    cursor, other_cursor = first["cursor"], (await _changes(client, other, None))["cursor"]
    r = await client.get("/api/v1/crew/sync/changes", headers=phone.h, params={"surface": "survey_app"})
    assert r.status_code == 200 and r.json()["rule"]["mode"] == "poll"
    phone_cursor = r.json()["cursor"]
    # The public apps (citizen, institution, portal) follow too, signed in or not, on their own period.
    r = await client.get("/api/v1/sync/changes", params={"surface": "citizen_app"})
    assert r.status_code == 200, r.text
    assert r.json()["reset"] is True and r.json()["rule"]["every_s"] == 120
    public_cursor = r.json()["cursor"]

    # Only the administrator and the mapping team change a card: an operator is refused, the team member is not.
    team = staff(["operator"], gouvernorat=None, sub=f"gis-{secrets.token_hex(3)}", name="فريق رسم الخرائط")
    patch = {"version": place["version"], "props": {"beds": "8"}, "reason": REASON}
    r = await client.patch(f"/api/v1/staff/layers/{key}/features/{place['id']}", headers=team, json=patch)
    assert r.status_code == 403
    r = await client.put(
        f"{URL}/layers/{survey['id']}/team",
        headers=sv.admin,
        json={"members": [{"subject": _sub(team), "name": "فريق رسم الخرائط"}]},
    )
    assert r.status_code == 200, r.text
    r = await client.patch(f"/api/v1/staff/layers/{key}/features/{place['id']}", headers=team, json=patch)
    assert r.status_code == 200, r.text
    # A second save on the old version is refused: nothing is overwritten.
    r = await client.patch(f"/api/v1/staff/layers/{key}/features/{place['id']}", headers=sv.admin, json=patch)
    assert r.status_code == 409

    # The survey point followed its place: new card, approved, updated by the mapping team.
    points = (await sv.map(survey))["points"]
    assert len(points) == 1 and points[0]["values"]["beds"] == "8"
    screen = await phone.screen()
    approved = screen["layers"][0]["approved"]
    assert [p["values"]["beds"] for p in approved] == ["8"]
    assert approved[0]["source_synced_by"] == "فريق رسم الخرائط" and screen["layers"][0]["radius_m"] == 50

    # The feeds: the room of the gouvernorat and the national layer's readers see it; nothing is lost.
    seen = await _changes(client, room, cursor, label="قاعة جندوبة")
    mine = [i for i in seen["items"] if i["id"] == place["id"]]
    assert mine and mine[0]["kind"] == "layer_feature" and mine[0]["layer"] == key
    assert mine[0]["by"] == "فريق رسم الخرائط" and mine[0]["fields"] == ["props"]
    assert any(i["kind"] == "survey_point" for i in seen["items"])
    assert any(i["id"] == place["id"] for i in (await _changes(client, other, other_cursor))["items"])
    r = await client.get(
        "/api/v1/crew/sync/changes", headers=phone.h, params={"surface": "survey_app", "since": phone_cursor}
    )
    assert any(i["id"] == place["id"] for i in r.json()["items"])
    # A layer kept for the staff is not shown to the public apps; nothing names who changed what.
    r = await client.get("/api/v1/sync/changes", params={"surface": "portal", "since": public_cursor})
    assert r.status_code == 200, r.text
    assert r.json()["rule"]["every_s"] == 60
    assert all(i["id"] != place["id"] and i["by"] is None and i["fields"] == [] for i in r.json()["items"])

    # The card's history, from the traceability.
    r = await client.get(f"{SYNC}/history", headers=room, params={"kind": "layer_feature", "id": place["id"]})
    assert r.status_code == 200, r.text
    assert [(h["action"], h["by"]) for h in r.json()][:2] == [
        ("layer.feature_update", "فريق رسم الخرائط"),
        ("layer.feature_create", "مدير النظام"),
    ]
    r = await client.get(f"{SYNC}/history", headers=room, params={"kind": "survey_point", "id": points[0]["id"]})
    assert r.status_code == 200 and r.json()[0]["op"] == "U"
    assert (await client.get(f"{SYNC}/history", headers=room, params={"kind": "x", "id": "1"})).status_code == 422

    # The monitor is the national system administrator's.
    assert (await client.get(f"{SYNC}/monitor", headers=room)).status_code == 403
    r = await client.get(f"{SYNC}/monitor", headers=sv.admin)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["today"] >= 2 and any(c["label"] == "قاعة جندوبة" and c["state"] == "ok" for c in body["clients"])
    assert any(i["id"] == place["id"] for i in body["latest"])


async def test_the_worker_sends_one_live_event() -> None:
    sessionmaker = get_system_sessionmaker()
    async with sessionmaker() as session:
        await session.execute(
            text(
                "SELECT audit.append('staff:sync-test', 'layer.feature_update', 'layer:sy_live', NULL, "
                "CAST(:d AS jsonb))"
            ),
            {"d": json.dumps({"feature": str(uuid.uuid4()), "fields": ["name"], "actor_name": "س"})},
        )
        await session.commit()
        log_head = int(await session.scalar(text("SELECT max(seq) FROM audit.log")) or 0)
        journal_head = int(await session.scalar(text("SELECT coalesce(max(id), 0) FROM audit.change")) or 0)
        before = int(await session.scalar(text("SELECT coalesce(max(id), 0) FROM events.outbox")) or 0)
    cursor, sent = await worker.step(sessionmaker, (journal_head, log_head - 1), set())
    assert cursor[1] == log_head and ("log", log_head) in sent
    # Sent once: the next pass over the same rows sends nothing.
    await worker.step(sessionmaker, (journal_head, log_head - 1), sent)
    async with sessionmaker() as session:
        rows = (
            await session.execute(
                text("SELECT payload FROM events.outbox WHERE id > :b AND subject = 'data.changed'"), {"b": before}
            )
        ).all()
    assert len(rows) == 1


async def test_settings_and_the_axis(client: httpx.AsyncClient, staff: Staff) -> None:
    admin = staff(["sysadmin"], gouvernorat=None, sub=f"admin-{secrets.token_hex(3)}")
    r = await client.get("/api/v1/staff/settings", headers=admin)
    assert r.status_code == 200, r.text
    row = next(s for s in r.json()["items"] if s["key"] == domain.SETTING)
    value = {**row["value"], "default_s": 45}
    r = await client.put(
        f"/api/v1/staff/settings/{domain.SETTING}",
        headers=admin,
        json={"value": {**value, "default_s": 1}, "version": row["version"], "reason": REASON},
    )
    assert r.status_code == 422
    r = await client.put(
        f"/api/v1/staff/settings/{domain.SETTING}",
        headers=admin,
        json={"value": value, "version": row["version"], "reason": REASON},
    )
    assert r.status_code == 200, r.text
    try:
        room = staff(["operator"], gouvernorat=G)
        assert (await _changes(client, room, None))["rule"]["every_s"] == 45
        r = await rule(client, staff, feature_key="idea.data_sync", effect="hide", target_kind="everyone", target="*")
        assert r.status_code == 201, r.text
        try:
            assert (await client.get(f"{SYNC}/changes", headers=room)).status_code == 403
        finally:
            await revoke(client, staff, r.json()["id"])
        assert (await client.get(f"{SYNC}/changes", headers=room)).status_code == 200
    finally:
        r = await client.get("/api/v1/staff/settings", headers=admin)
        row = next(s for s in r.json()["items"] if s["key"] == domain.SETTING)
        await client.put(
            f"/api/v1/staff/settings/{domain.SETTING}",
            headers=admin,
            json={"value": domain.DEFAULT_SETTINGS, "version": row["version"], "reason": REASON},
        )


async def test_places_kept_twice_link_to_their_map_feature(client: httpx.AsyncClient, staff: Staff) -> None:
    """Step 3: a liaison body kept apart from the map is offered the nearest feature, linked to it, and follows it."""
    sv = await Survey(client, staff).build(1)
    key = f"pl_{secrets.token_hex(3)}"
    r = await client.post(
        "/api/v1/staff/layers",
        headers=sv.admin,
        json={
            "key": key,
            "name": {"ar": "[SIM] مراكز", "fr": "Postes", "en": "Posts"},
            "icon": "pin",
            "colour": "#00695C",
            "source": "SIM",
            "licence": "SIM",
            "status": "published",
            "reason": REASON,
        },
    )
    assert r.status_code == 201, r.text
    lat, lon = sv.at(0, 0)
    near, far = [], []
    for name, d in (("مركز الحرس", 0.0004), ("مركز بعيد", 0.0008)):
        r = await client.post(
            f"/api/v1/staff/layers/{key}/features",
            headers=sv.admin,
            json={"name": name, "lat": lat + d, "lon": lon, "reason": REASON},
        )
        assert r.status_code == 201, r.text
        (near if not near else far).append(r.json())
    body_id = uuid.uuid4()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO liaison.body (id, category, name, location)"
                " VALUES (:id, 'security', '[SIM] الحرس الوطني', ST_SetSRID(ST_MakePoint(:lon, :lat), 4326)::geography)"
            ),
            {"id": body_id, "lat": lat, "lon": lon},
        )

    links = f"{SYNC}/links"
    room = staff(["operator"], gouvernorat=G, sub=f"room-{secrets.token_hex(3)}")
    assert (await client.get(links, headers=room, params={"kind": "liaison_body"})).status_code == 403

    async def row() -> dict[str, Any]:
        r = await client.get(links, headers=sv.admin, params={"kind": "liaison_body", "state": "all", "limit": 500})
        assert r.status_code == 200, r.text
        return next(x for x in r.json() if x["id"] == str(body_id))

    # The nearest feature is suggested; set aside, the next one is.
    found = await row()
    assert found["feature"] is None and found["suggestion"]["id"] == near[0]["id"]
    assert found["suggestion"]["layer"] == key and 30 < found["suggestion"]["distance_m"] < 60
    r = await client.post(
        f"{links}/liaison_body/{body_id}/dismiss", headers=sv.admin, json={"feature_id": near[0]["id"]}
    )
    assert r.status_code == 204, r.text
    assert (await row())["suggestion"]["id"] == far[0]["id"]

    # Linked: the card takes the feature's place, then follows it when the mapping team moves it.
    r = await client.put(f"{links}/liaison_body/{body_id}", headers=sv.admin, json={"feature_id": near[0]["id"]})
    assert r.status_code == 204, r.text
    found = await row()
    assert found["feature"]["id"] == near[0]["id"] and found["suggestion"] is None
    assert abs(found["lat"] - (lat + 0.0004)) < 1e-6
    cursor = (await _changes(client, sv.admin, None))["cursor"]
    r = await client.patch(
        f"/api/v1/staff/layers/{key}/features/{near[0]['id']}",
        headers=sv.admin,
        json={"version": near[0]["version"], "lat": lat + 0.001, "lon": lon + 0.001, "reason": REASON},
    )
    assert r.status_code == 200, r.text
    found = await row()
    assert abs(found["lat"] - (lat + 0.001)) < 1e-6 and abs(found["lon"] - (lon + 0.001)) < 1e-6
    # Its screens reload through the one change feed.
    seen = await _changes(client, sv.admin, cursor)
    assert any(i["kind"] == "liaison_body" and i["id"] == str(body_id) for i in seen["items"])

    # Unlinked: the card keeps its last position and no longer follows.
    r = await client.put(f"{links}/liaison_body/{body_id}", headers=sv.admin, json={"feature_id": None})
    assert r.status_code == 204 and (await row())["feature"] is None
    missing = await client.put(f"{links}/shelter/{uuid.uuid4()}", headers=sv.admin, json={"feature_id": None})
    assert missing.status_code == 404
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM liaison.body WHERE id = :id"), {"id": body_id})
