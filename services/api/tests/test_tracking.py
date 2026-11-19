"""OS11 package A (Yamen 2026-11-17/19, additions/31-traccar): the link with the Office's Traccar server.

A fake Traccar answers through httpx.MockTransport. Each test resets the one link row and uses its own device ids and
internal numbers, so the tests stay independent of each other and of the order they run in."""

import json
import secrets
from collections.abc import AsyncIterator, Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.tracking import client as traccar_client
from app.modules.tracking import domain, service
from tests.test_fleet import _unit, _vehicle

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/tracking"
PUSH = "/api/v1/tracking/traccar/positions"
JENDOUBA, SFAX = 32, 61


class FakeTraccar:
    def __init__(self) -> None:
        self.devices: list[dict[str, Any]] = []
        self.groups: list[dict[str, Any]] = []
        self.positions: list[dict[str, Any]] = []
        self.calls: list[str] = []
        self.refuse = False

    def handler(self, request: httpx.Request) -> httpx.Response:
        self.calls.append(request.url.path)
        if self.refuse or request.headers.get("authorization") != "Bearer tok-ro":
            return httpx.Response(401)
        body: Any = {
            "/api/server": {"version": "6.6"},
            "/api/devices": self.devices,
            "/api/groups": self.groups,
            "/api/positions": self.positions,
        }.get(request.url.path)
        return httpx.Response(200, json=body) if body is not None else httpx.Response(404)


@pytest.fixture
async def traccar() -> AsyncIterator[FakeTraccar]:
    fake = FakeTraccar()
    traccar_client.set_transport(httpx.MockTransport(fake.handler))
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text(
                "UPDATE tracking.link SET base_url = NULL, token_enc = NULL, enabled = false, mode = 'pull', "
                "push_secret_hash = NULL, last_push_at = NULL, down_since = NULL, last_ok_at = NULL, "
                "devices_synced_at = NULL"
            )
        )
        await s.commit()
    yield fake
    traccar_client.set_transport(None)


def _admin(staff: Staff) -> dict[str, str]:
    return staff(["sysadmin"], gouvernorat=None)


def _position(device_id: int, lat: float, lon: float, at: datetime, **attrs: Any) -> dict[str, Any]:
    return {
        "deviceId": device_id,
        "fixTime": at.astimezone(UTC).strftime("%Y-%m-%dT%H:%M:%S.000+00:00"),
        "latitude": lat,
        "longitude": lon,
        "speed": 27.0,  # knots
        "course": 90,
        "valid": True,
        "attributes": {"io87": 254_040_000, "ignition": True, "motion": True, "sat": 11, "power": 27.9, **attrs},
    }


async def _link(client: httpx.AsyncClient, staff: Staff, **extra: Any) -> dict[str, Any]:
    body = {"base_url": "https://gps.example.tn", "token": "tok-ro", "enabled": True, **extra}
    r = await client.put(f"{URL}/link", json=body, headers=_admin(staff))
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


def test_readings_keep_only_the_agreed_fields() -> None:
    at = datetime(2026, 11, 18, 9, 30, tzinfo=UTC)
    p = _position(7, 36.5, 8.78, at, phone="+21620000000", iccid="8921600000", ip="10.0.0.1", io89=40)
    r = domain.reading(p)
    assert (r.kmh, r.odometer_km, r.odometer_source, r.ignition, r.sat) == (50, 254040.0, "can", True, 11)
    assert not {"phone", "iccid", "ip"} & set(r.__dict__)
    # Without the CAN odometer, the device's own, then Traccar's sum.
    assert domain.odometer({"odometer": 1_500, "totalDistance": 9_000}) == (1.5, "device")
    assert domain.odometer({"totalDistance": 9_000}) == (9.0, "traccar")
    assert domain.code_key("51 260") == domain.code_key("51-260") == "51260"
    assert domain.match_gouvernorat("ادارة جندوبة", {32: ("جندوبة", "Jendouba"), 61: ("صفاقس", "Sfax")}) == 32
    assert domain.match_gouvernorat("الإدارة المركزية", {32: ("جندوبة", "Jendouba")}) is None
    stored = domain.secret_hash("s3cret")
    assert domain.push_secret_ok(stored, "Bearer s3cret") and not domain.push_secret_ok(stored, "Bearer other")
    assert not domain.push_secret_ok(None, "Bearer s3cret") and not domain.push_secret_ok(stored, "s3cret")
    with pytest.raises(ValueError):
        traccar_client.check_url("http://gps.example.tn")


async def test_the_link_is_the_national_administrators(
    client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar
) -> None:
    regional = staff(["sysadmin"], gouvernorat=JENDOUBA)
    r = await client.put(f"{URL}/link", json={"enabled": False}, headers=regional)
    assert r.status_code == 403
    r = await client.put(f"{URL}/link", json={"base_url": "http://gps.example.tn"}, headers=_admin(staff))
    assert r.status_code == 422 and r.json()["detail"] == "traccar_url_https"
    out = await _link(client, staff)
    # The token is written, never read back.
    assert out["token_set"] and out["mode"] == "pull" and "tok-ro" not in json.dumps(out)
    r = await client.post(f"{URL}/link/test", json={}, headers=_admin(staff))
    assert r.json() == {"ok": True, "error": None, "version": "6.6", "devices": 0, "groups": 0}
    traccar.refuse = True
    r = await client.post(f"{URL}/link/test", json={}, headers=_admin(staff))
    assert r.json()["ok"] is False and r.json()["error"] == "token_refused"
    # Push needs its secret first.
    r = await client.put(f"{URL}/link", json={"mode": "push"}, headers=_admin(staff))
    assert r.status_code == 422 and r.json()["detail"] == "push_secret_missing"
    # A room reads the link's health, never changes it.
    room = staff(["ops_manager"], gouvernorat=None)
    assert (await client.get(f"{URL}/link", headers=room)).status_code == 200
    assert (await client.put(f"{URL}/link", json={"enabled": False}, headers=room)).status_code == 403


async def test_pull_links_devices_by_internal_number_and_feeds_the_vehicles_layer(
    client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar
) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    code = f"{secrets.randbelow(80_000) + 10_000}"
    vehicle = await _vehicle(client, staff, unit, "ambulance", code=code)
    assert vehicle["positioning"] == "phone"
    # «51 260» and «51260» are the same vehicle: a second card is refused.
    spaced = f"{code[:2]} {code[2:]}"
    r = await client.post(
        "/api/v1/staff/inventory/vehicles",
        json={
            "unit_id": unit["id"],
            "category_key": "ambulance",
            "label": f"amb-{secrets.token_hex(3)}",
            "code": spaced,
        },
        headers=staff(["maintenance_officer"], gouvernorat=JENDOUBA),
    )
    assert r.status_code == 409 and r.json()["detail"] == "code_taken"

    did, gid, other = (secrets.randbelow(10**8) + 10**6 for _ in range(3))
    traccar.groups = [{"id": gid, "name": "إدارة جندوبة"}]
    traccar.devices = [
        {"id": did, "uniqueId": f"35{did}", "name": spaced, "groupId": gid, "status": "online", "phone": "+216"},
        {"id": other, "uniqueId": f"35{other}", "name": "غير معروف", "groupId": gid},
    ]
    at = datetime.now(UTC) - timedelta(seconds=20)
    traccar.positions = [_position(did, 36.51, 8.79, at)]
    await _link(client, staff)
    async with get_system_sessionmaker()() as s:
        assert await service.run_once(s, service.now()) == "ok"
        await s.commit()

    regional = staff(["maintenance_officer"], gouvernorat=JENDOUBA)
    devices = {d["traccar_id"]: d for d in (await client.get(f"{URL}/devices", headers=regional)).json()}
    assert devices[did]["resource_id"] == vehicle["id"] and devices[did]["matched_by"] == "auto"
    assert devices[did]["gouvernorat_code"] == JENDOUBA and devices[other]["resource_id"] is None
    # The other directorates do not see Jendouba's devices.
    sfax = staff(["maintenance_officer"], gouvernorat=SFAX)
    assert did not in {d["traccar_id"] for d in (await client.get(f"{URL}/devices", headers=sfax)).json()}

    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    layer = (await client.get("/api/v1/staff/field-map/vehicles", headers=head)).json()["items"]
    mine = [v for v in layer if v["id"] == vehicle["id"]]
    assert mine and mine[0]["source"] == "tracker" and abs(mine[0]["location"]["lat"] - 36.51) < 1e-6

    card = (await client.get(f"{URL}/vehicles/{vehicle['id']}", headers=head)).json()
    assert card["location_source"] == "tracker" and card["positioning"] == "gps"
    assert card["tracker"]["kmh"] == 50 and card["tracker"]["odometer_km"] == 254040.0
    assert card["odometer_km"] == 254040 and card["mission"] is None
    assert (
        await client.get(f"{URL}/vehicles/{vehicle['id']}", headers=staff(["ops_manager"], gouvernorat=SFAX))
    ).status_code == 404

    # An older position never replaces a newer one.
    traccar.positions = [_position(did, 36.0, 8.0, at - timedelta(minutes=5))]
    async with get_system_sessionmaker()() as s:
        assert (await service.poll(s, service.client_of(await service.link(s)), service.now()))["fixes"] == 0  # type: ignore[arg-type]
        await s.commit()

    # The devices tab exports in the three formats.
    for fmt, mark in (("csv", b"\xef\xbb\xbf"), ("xlsx", b"PK"), ("pdf", b"%PDF")):
        r = await client.get(f"{URL}/devices/export", params={"format": fmt}, headers=regional)
        assert r.status_code == 200 and r.content.startswith(mark), fmt
    assert (
        spaced.encode()
        in (await client.get(f"{URL}/devices/export", params={"format": "csv"}, headers=regional)).content
    )

    # Unlinked by the maintenance department: the vehicle goes back to the staff app.
    r = await client.patch(f"{URL}/devices/{did}", json={"unlink": True}, headers=regional)
    assert r.status_code == 200 and r.json()["resource_id"] is None
    card = (await client.get(f"{URL}/vehicles/{vehicle['id']}", headers=head)).json()
    assert card["positioning"] == "phone" and card["tracker"] is None
    # Linked again by hand; a second device on the same vehicle is refused.
    r = await client.patch(f"{URL}/devices/{did}", json={"resource_id": vehicle["id"]}, headers=regional)
    assert r.status_code == 200 and r.json()["matched_by"] == "admin"
    r = await client.patch(f"{URL}/devices/{other}", json={"resource_id": vehicle["id"]}, headers=regional)
    assert r.status_code == 409 and r.json()["detail"] == "vehicle_has_device"


async def test_a_vehicle_without_positioning_stays_off_the_map(
    client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar
) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    vehicle = await _vehicle(client, staff, unit, "fire_engine", positioning="none")
    assert vehicle["positioning"] == "none"
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text("UPDATE ops.resource SET location = 'SRID=4326;POINT(8.7 36.4)', location_at = now() WHERE id = :i"),
            {"i": vehicle["id"]},
        )
        await s.commit()
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    layer = (await client.get("/api/v1/staff/field-map/vehicles", headers=head)).json()
    assert vehicle["id"] not in {v["id"] for v in layer["items"]}
    # Still a resource of its unit.
    listed = (await client.get("/api/v1/staff/inventory/vehicles", headers=head, params={"unit_id": unit["id"]})).json()
    assert vehicle["id"] in {v["id"] for v in listed["items"]}


async def test_push_mode_takes_positions_with_the_shared_secret(
    client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar
) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    code = f"{secrets.randbelow(80_000) + 10_000}"
    vehicle = await _vehicle(client, staff, unit, "water_tanker", code=code)
    did = secrets.randbelow(10**8) + 10**6
    traccar.devices = [{"id": did, "uniqueId": f"35{did}", "name": code}]
    at = datetime.now(UTC) - timedelta(seconds=5)
    body = {"position": _position(did, 36.52, 8.80, at), "device": {"id": did, "name": code}}

    # Off or in pull mode, the receiver does not exist.
    assert (await client.post(PUSH, json=body, headers={"Authorization": "Bearer x"})).status_code == 404
    r = await client.post(f"{URL}/link/push-secret", headers=_admin(staff))
    assert r.status_code == 200, r.text
    secret = r.json()["secret"]
    assert r.json()["forward_url"].endswith(PUSH) and r.json()["header"] == f"Authorization: Bearer {secret}"
    out = await _link(client, staff, mode="push")
    assert out["mode"] == "push" and out["push_secret_set"] and secret not in json.dumps(out)
    r = await client.post(f"{URL}/sync", headers=_admin(staff))
    assert r.status_code == 200, r.text

    assert (await client.post(PUSH, json=body, headers={"Authorization": "Bearer wrong"})).status_code == 401
    assert (await client.post(PUSH, json=body)).status_code == 401
    r = await client.post(PUSH, json=body, headers={"Authorization": f"Bearer {secret}"})
    assert r.status_code == 200 and r.json() == {"status": "taken"}
    r = await client.post(PUSH, json=body, headers={"Authorization": f"Bearer {secret}"})
    assert r.json() == {"status": "ignored"}
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    card = (await client.get(f"{URL}/vehicles/{vehicle['id']}", headers=head)).json()
    assert card["location_source"] == "tracker" and abs(card["location"]["lat"] - 36.52) < 1e-6

    # Push mode never reads the positions; silent longer than down_after_s, the link is down.
    async with get_system_sessionmaker()() as s:
        traccar.calls.clear()
        assert await service.run_once(s, service.now()) == "ok"
        assert "/api/positions" not in traccar.calls
        assert await service.run_once(s, service.now() + timedelta(hours=1)) == "no_push"
        await s.rollback()

    # A new secret stops the old one at once.
    await client.post(f"{URL}/link/push-secret", headers=_admin(staff))
    r = await client.post(PUSH, json=body, headers={"Authorization": f"Bearer {secret}"})
    assert r.status_code == 401


async def test_the_link_goes_down_and_recovers(client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar) -> None:
    await _link(client, staff)
    async with get_system_sessionmaker()() as s:
        now = service.now()
        assert await service.run_once(s, now) == "ok"
        traccar.refuse = True
        assert await service.run_once(s, now + timedelta(seconds=60)) == "token_refused"
        row = await service.link(s)
        assert row.down_since is None
        assert await service.run_once(s, now + timedelta(minutes=10)) == "token_refused"
        assert row.down_since is not None
        traccar.refuse = False
        assert await service.run_once(s, now + timedelta(minutes=11)) == "ok"
        assert row.down_since is None and row.last_error is None
        await s.rollback()


async def test_the_axis_stops_the_push_receiver(client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar) -> None:
    from tests.test_features import revoke, rule

    r = await client.post(f"{URL}/link/push-secret", headers=_admin(staff))
    secret = r.json()["secret"]
    await _link(client, staff, mode="push")
    body = {"position": _position(1, 36.5, 8.7, datetime.now(UTC))}
    headers = {"Authorization": f"Bearer {secret}"}
    assert (await client.post(PUSH, json=body, headers=headers)).status_code == 200
    r = await rule(client, staff, feature_key="idea.tracking", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    try:
        assert (await client.post(PUSH, json=body, headers=headers)).status_code == 404
        assert (await client.get(f"{URL}/link", headers=_admin(staff))).status_code in (403, 404)
    finally:
        await revoke(client, staff, r.json()["id"])


async def test_the_card_of_a_vehicle_on_a_mission_and_its_odometer(
    client: httpx.AsyncClient, staff: Staff, traccar: FakeTraccar
) -> None:
    from tests.test_crew import write
    from tests.test_crew_field import _mission

    leader, path, incident_id, place = await _mission(client, staff, on_scene=False)
    assignment_id = path.rsplit("/", 1)[1]
    assert (await leader.post(f"{path}/status", write(status="en_route"))).status_code == 200
    async with get_system_sessionmaker()() as s:
        resource_id = await s.scalar(text("SELECT resource_id FROM ops.assignment WHERE id = :a"), {"a": assignment_id})
        did = secrets.randbelow(10**8) + 10**6
        await s.execute(
            text(
                "INSERT INTO tracking.device (traccar_id, unique_id, name, resource_id, matched_by, gouvernorat_code) "
                "VALUES (:d, :u, 'x', :r, 'admin', :g)"
            ),
            {"d": did, "u": f"35{did}", "r": resource_id, "g": SFAX},
        )
        await s.commit()
    await _link(client, staff)
    at = datetime.now(UTC) + timedelta(seconds=30)
    traccar.positions = [_position(did, place["lat"] + 0.05, place["lon"] + 0.05, at)]
    async with get_system_sessionmaker()() as s:
        await service.poll(s, service.client_of(await service.link(s)), service.now())  # type: ignore[arg-type]
        await s.commit()
    card = (await client.get(f"{URL}/vehicles/{resource_id}", headers=staff(["operator"]))).json()
    mission = card["mission"]
    assert mission["incident_id"] == incident_id and mission["status"] == "en_route"
    assert mission["to_incident"]["road_m"] > 0 and mission["to_incident"]["road_s"] > 0
    # The mission's odometer at departure comes from the tracker, marked as such.
    assert mission["odo_start_km"] == 254040
    async with get_system_sessionmaker()() as s:
        sources = await s.scalar(text("SELECT time_sources FROM ops.assignment WHERE id = :a"), {"a": assignment_id})
    assert sources["odo_start_km"] == "tracker"
