"""The shared intervention field map, OS25 (Yamen 2026-11-19; additions/41-field-map/plan.md): the symbols the system
administrator sets, what the commander and the team leader draw, the offline queue, the hot-zone alert with the roll
call (OS7), the dangerous addresses (OS8), the frozen map of a closed intervention, the history and the export."""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError

from app.core.db import get_system_sessionmaker
from app.modules.features import registry
from tests.test_crew import Staff
from tests.test_crew_field import _mission

URL = "/api/v1/staff/field-drawings"
SFAX = 61


def _iso(at: datetime) -> str:
    return at.astimezone(UTC).isoformat().replace("+00:00", "Z")


def _square(lat: float, lon: float, d: float = 0.002) -> dict[str, Any]:
    ring = [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d]]
    return {"type": "Polygon", "coordinates": [ring]}


def _point(lat: float, lon: float) -> dict[str, Any]:
    return {"type": "Point", "coordinates": [lon, lat]}


def _drawing(symbol: str, geometry: dict[str, Any], **extra: Any) -> dict[str, Any]:
    return {"client_uid": str(uuid.uuid4()), "symbol": symbol, "geometry": geometry, **extra}


def test_the_catalogue_holds_the_idea() -> None:
    import app.main  # noqa: F401 - installs the registry

    reg = registry.get()
    assert {r.value for r in reg.features["field_drawing.add"].roles} == {"field_commander", "ops_manager"}
    assert [f.key for f in reg.match("POST", "/field-drawings/incidents/{incident_id}/drawings")][:2] == [
        "field_drawing.add",
        "field_drawing",
    ]
    assert reg.match("GET", "/field-drawings/map")[0].key == "map.field_drawings"
    assert reg.match("GET", "/@crew/missions/{assignment_id}/field-map")[0].key == "field_missions.field_drawing"


async def test_the_symbols_are_the_administrators(client: httpx.AsyncClient, staff: Staff) -> None:
    room = staff(["operator"], SFAX)
    r = await client.get(f"{URL}/symbols", headers=room)
    assert r.status_code == 200, r.text
    keys = [s["key"] for s in r.json()]
    assert len(keys) >= 12 and keys[:2] == ["command_post", "hot_zone"]
    hot = next(s for s in r.json() if s["key"] == "hot_zone")
    assert hot["hot"] and hot["shape"] == "area"

    key = f"s{uuid.uuid4().hex[:8]}"
    body = {
        "key": key,
        "name_ar": "نقطة إسعاف متقدّمة",
        "name_fr": "Poste médical avancé",
        "name_en": "Advanced medical post",
        "colour": "#be123c",
        "shape": "point",
    }
    assert (await client.post(f"{URL}/symbols", json=body, headers=room)).status_code == 403
    admin = staff(["sysadmin"], gouvernorat=None)
    r = await client.post(f"{URL}/symbols", json=body, headers=admin)
    assert r.status_code == 201, r.text
    assert (await client.post(f"{URL}/symbols", json=body, headers=admin)).status_code == 409
    # A hot zone is an area.
    bad = {**body, "hot": True}
    del bad["key"]
    assert (await client.put(f"{URL}/symbols/{key}", json=bad, headers=admin)).status_code == 422
    r = await client.put(f"{URL}/symbols/{key}", json={**bad, "hot": False, "active": False}, headers=admin)
    assert r.status_code == 200 and r.json()["active"] is False


async def test_the_commander_draws_and_everyone_watches(client: httpx.AsyncClient, staff: Staff) -> None:
    _, _, incident_id, place = await _mission(client, staff)
    commander = staff(["field_commander"], SFAX, name="القائد الميداني")
    operator = staff(["operator"], SFAX)
    committee = staff(["local_committee"], SFAX)
    lat, lon = place["lat"], place["lon"]

    zone = _drawing("hot_zone", _square(lat, lon), text="مخزن الغاز")
    r = await client.post(f"{URL}/incidents/{incident_id}/drawings", json=zone, headers=commander)
    assert r.status_code == 201, r.text
    hot = r.json()
    assert hot["by_kind"] == "room" and hot["mine"] and hot["by_name"] == "القائد الميداني"
    assert hot["area_m2"] > 100_000 and hot["perimeter_m"] > 1_000 and hot["length_m"] is None
    # The same drawing sent again is stored once.
    again = await client.post(f"{URL}/incidents/{incident_id}/drawings", json=zone, headers=commander)
    assert again.status_code == 201 and again.json()["id"] == hot["id"]
    # A point is not an area; an operator watches.
    wrong = _drawing("hot_zone", _point(lat, lon))
    assert (
        await client.post(f"{URL}/incidents/{incident_id}/drawings", json=wrong, headers=commander)
    ).status_code == 422
    casualty = _drawing("casualty", _point(lat, lon), count=3)
    assert (
        await client.post(f"{URL}/incidents/{incident_id}/drawings", json=casualty, headers=operator)
    ).status_code == 403
    r = await client.post(f"{URL}/incidents/{incident_id}/drawings", json=casualty, headers=commander)
    assert r.status_code == 201 and r.json()["count"] == 3
    route = _drawing("access_route", {"type": "LineString", "coordinates": [[lon, lat], [lon + 0.01, lat]]})
    r = await client.post(f"{URL}/incidents/{incident_id}/drawings", json=route, headers=commander)
    assert r.status_code == 201 and 900 < r.json()["length_m"] < 1_000

    for headers in (operator, committee, commander):
        r = await client.get(f"{URL}/incidents/{incident_id}", headers=headers)
        assert r.status_code == 200, r.text
        assert {d["symbol"] for d in r.json()["drawings"]} == {"hot_zone", "casualty", "access_route"}
    seen = (await client.get(f"{URL}/incidents/{incident_id}", headers=commander)).json()
    assert seen["can_draw"] and seen["vehicles"] is not None
    assert not (await client.get(f"{URL}/incidents/{incident_id}", headers=operator)).json()["can_draw"]
    # Another gouvernorat does not see it.
    assert (await client.get(f"{URL}/incidents/{incident_id}", headers=staff(["operator"], 11))).status_code in (
        403,
        404,
    )

    # Edited (with its version), then removed: the history keeps the three steps.
    r = await client.patch(f"{URL}/drawings/{hot['id']}", json={"text": "مخزن غاز", "version": 1}, headers=commander)
    assert r.status_code == 200 and r.json()["version"] == 2
    stale = await client.patch(f"{URL}/drawings/{hot['id']}", json={"text": "x", "version": 1}, headers=commander)
    assert (stale.status_code, stale.json()["detail"]) == (409, "stale")
    assert (await client.delete(f"{URL}/drawings/{hot['id']}", headers=commander)).status_code == 204
    drawn = (await client.get(f"{URL}/incidents/{incident_id}", headers=operator)).json()["drawings"]
    assert hot["id"] not in {d["id"] for d in drawn}
    history = (await client.get(f"{URL}/incidents/{incident_id}/history", headers=operator)).json()
    assert [e["kind"] for e in history if e["drawing_id"] == hot["id"]] == ["add", "edit", "delete"]

    # The table of the elements, in the three formats.
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{URL}/incidents/{incident_id}/export", params={"format": fmt}, headers=operator)
        assert r.status_code == 200, (fmt, r.text)
    csv = (await client.get(f"{URL}/incidents/{incident_id}/export?format=csv", headers=operator)).content.decode()
    assert "مصاب" in csv and "طريق الوصول" in csv

    # The interactive map's layer shows the open interventions' drawings.
    layer = (await client.get(f"{URL}/map", headers=operator)).json()
    assert {i["drawing"]["symbol"] for i in layer["items"] if i["incident_id"] == incident_id} == {
        "casualty",
        "access_route",
    }


async def test_the_leader_draws_offline_and_the_hot_zone_alerts(client: httpx.AsyncClient, staff: Staff) -> None:
    leader, path, incident_id, place = await _mission(client, staff)
    lat, lon = place["lat"], place["lon"]
    fix = {"lat": lat, "lon": lon, "accuracy_m": 8.0, "at": _iso(datetime.now(UTC) - timedelta(seconds=5))}
    assert (await leader.post(f"{path}/positions", {"points": [fix]})).json() == {"accepted": 1}

    mine = await leader.get(f"{path}/field-map")
    assert mine.status_code == 200, mine.text
    assert mine.json()["can_draw"] and mine.json()["alerts"] == []
    # Drawn on the phone a minute ago, sent twice by its queue: stored once.
    zone = _drawing("hot_zone", _square(lat, lon), drawn_at=_iso(datetime.now(UTC) - timedelta(minutes=1)))
    first = await leader.post(f"{path}/field-map/drawings", zone)
    assert first.status_code == 201, first.text
    assert (await leader.post(f"{path}/field-map/drawings", zone)).json()["id"] == first.json()["id"]
    assert first.json()["by_kind"] == "crew" and first.json()["mine"]

    # Inside the hot zone without the roll call: the leader, the commander and the room are alerted together.
    alerts = (await leader.get(f"{path}/field-map")).json()["alerts"]
    assert len(alerts) == 1 and alerts[0]["mine"] and alerts[0]["zone_id"] == first.json()["id"]
    for role in ("field_commander", "operator"):
        board = (await client.get(f"{URL}/incidents/{incident_id}", headers=staff([role], SFAX))).json()
        assert [a["assignment_id"] for a in board["alerts"]] == [alerts[0]["assignment_id"]]
    # «سجّل دخول فريقي»: in the roll call, the alert goes.
    r = await leader.post(f"{path}/par/enter", {"zone": "hot"})
    assert r.status_code == 200, r.text
    assert (await leader.get(f"{path}/field-map")).json()["alerts"] == []

    # The leader edits his own drawing, not the commander's.
    commander = staff(["field_commander"], SFAX)
    other = (
        await client.post(
            f"{URL}/incidents/{incident_id}/drawings", json=_drawing("water", _point(lat, lon)), headers=commander
        )
    ).json()
    url = f"/api/v1/crew{path}/field-map/drawings"
    r = await client.patch(f"{url}/{other['id']}", json={"text": "x", "version": 1}, headers=leader.h)
    assert r.status_code == 404
    r = await client.patch(f"{url}/{first.json()['id']}", json={"text": "خزان", "version": 1}, headers=leader.h)
    assert r.status_code == 200 and r.json()["text"] == "خزان"


async def test_a_closed_intervention_freezes_its_map(client: httpx.AsyncClient, staff: Staff) -> None:
    leader, path, incident_id, place = await _mission(client, staff)
    lat, lon = place["lat"], place["lon"]
    commander = staff(["field_commander"], SFAX)
    before = datetime.now(UTC) - timedelta(minutes=2)
    drawn = (
        await client.post(
            f"{URL}/incidents/{incident_id}/drawings", json=_drawing("perimeter", _square(lat, lon)), headers=commander
        )
    ).json()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE ops.incident SET status = 'closed', closed_at = now() WHERE id = :id"), {"id": incident_id}
        )
    seen = (await client.get(f"{URL}/incidents/{incident_id}", headers=commander)).json()
    assert seen["incident"]["frozen"] and not seen["can_draw"] and seen["alerts"] == []

    r = await client.post(
        f"{URL}/incidents/{incident_id}/drawings", json=_drawing("note", _point(lat, lon)), headers=commander
    )
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    r = await client.patch(f"{URL}/drawings/{drawn['id']}", json={"text": "x", "version": 1}, headers=commander)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    assert (await client.delete(f"{URL}/drawings/{drawn['id']}", headers=commander)).status_code == 409

    # Drawn on the phone before the closing, received after it: kept and marked late. Drawn after: refused.
    late = await leader.post(f"{path}/field-map/drawings", _drawing("entry", _point(lat, lon), drawn_at=_iso(before)))
    assert late.status_code == 201, late.text
    assert late.json()["late"] is True
    after = await leader.post(f"{path}/field-map/drawings", _drawing("entry", _point(lat, lon)))
    assert (after.status_code, after.json()["detail"]) == (409, "closed_record")

    # The database refuses it too, whoever writes.
    async with get_system_sessionmaker()() as s:
        with pytest.raises(DBAPIError, match="record_closed"):
            await s.execute(text("UPDATE ops.field_drawing SET text = 'x' WHERE id = :id"), {"id": drawn["id"]})
        await s.rollback()
    # The history and the table stay readable.
    assert (await client.get(f"{URL}/incidents/{incident_id}/history", headers=commander)).status_code == 200


async def test_a_danger_zone_proposed_as_a_dangerous_address(client: httpx.AsyncClient, staff: Staff) -> None:
    _, _, incident_id, place = await _mission(client, staff)
    commander = staff(["field_commander"], SFAX)
    zone = (
        await client.post(
            f"{URL}/incidents/{incident_id}/drawings",
            json=_drawing("hot_zone", _square(place["lat"], place["lon"], 0.0005)),
            headers=commander,
        )
    ).json()
    categories = (await client.get("/api/v1/staff/address-warnings/categories", headers=commander)).json()
    category = next(c["key"] for c in categories if not c["personal"])
    body = {"category": category, "description": "مخزن غاز مكتشف أثناء التدخل"}
    r = await client.post(f"{URL}/drawings/{zone['id']}/address-warning", json=body, headers=commander)
    assert r.status_code == 200, r.text
    marker_id = r.json()["aw_marker_id"]
    assert marker_id
    assert (await client.post(f"{URL}/drawings/{zone['id']}/address-warning", json=body, headers=commander)).json()[
        "detail"
    ] == "already_proposed"
    pending = (
        await client.get("/api/v1/staff/address-warnings/markers", params={"status": "pending"}, headers=commander)
    ).json()
    assert marker_id in {m["id"] for m in pending["items"]}
