"""Stops outside the stations (Yamen 2026-11-30, additions/gasoil-app/review-ar.md): the stops of a tracked vehicle far
from any unit or excluded site, set against the interventions recorded, reviewed by the room, closed once reviewed,
shown in the decision window for verification and never counted as an intervention.

A fake Traccar answers the path of each device by its id, so the tests stay independent of the other devices."""

import secrets
import uuid
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.tracking import client as traccar_client
from app.modules.tracking import domain, fleet, service, stops
from tests.test_features import revoke, rule
from tests.test_fleet import _unit, _vehicle
from tests.test_tracking import Staff, _link, _position

URL = "/api/v1/staff/tracking"
JENDOUBA, SFAX = 32, 61
FORMATS = {"csv": "text/csv", "xlsx": "spreadsheetml", "pdf": "application/pdf"}
UNIT = (36.50, 8.78)
FAR_A = (36.60, 8.90)  # about 15 km from the unit
FAR_B = (36.70, 9.00)


class PathTraccar:
    """Answers each device's path from ``paths`` (the latest position of none: the loop of fixes is not tested here)."""

    def __init__(self) -> None:
        self.paths: dict[int, list[dict[str, Any]]] = {}

    def handler(self, request: httpx.Request) -> httpx.Response:
        if request.headers.get("authorization") != "Bearer tok-ro":
            return httpx.Response(401)
        if request.url.path == "/api/server":
            return httpx.Response(200, json={"version": "6.6"})
        if request.url.path in ("/api/devices", "/api/groups"):
            return httpx.Response(200, json=[])
        if request.url.path == "/api/positions":
            device = request.url.params.get("deviceId")
            return httpx.Response(200, json=self.paths.get(int(device), []) if device else [])
        return httpx.Response(404)


@pytest.fixture
async def gps() -> Any:
    fake = PathTraccar()
    traccar_client.set_transport(httpx.MockTransport(fake.handler))
    yield fake
    traccar_client.set_transport(None)


def _stay(device: int, at: datetime, place: tuple[float, float], minutes: int, every: int = 5) -> list[dict[str, Any]]:
    """Fixes every ``every`` minutes at a place (a few metres of jitter)."""
    return [
        _position(device, place[0] + (k % 2) * 0.0001, place[1], at + timedelta(minutes=m))
        for k, m in enumerate(range(0, minutes + 1, every))
    ]


def _away(place: tuple[float, float]) -> tuple[float, float]:
    """A place of this test only (another run of the tests leaves its interventions in the same database)."""
    return (place[0] + secrets.randbelow(4000) / 100_000, place[1] + secrets.randbelow(4000) / 100_000)


def _day() -> date:
    return fleet.today() - timedelta(days=2)


def _at(day: date, hour: int, minute: int = 0) -> datetime:
    return datetime(day.year, day.month, day.day, hour, minute, tzinfo=fleet.TUNIS).astimezone(UTC)


async def _tracked(client: httpx.AsyncClient, staff: Staff) -> tuple[dict[str, Any], dict[str, Any], int]:
    unit = await _unit(client, staff, JENDOUBA, *UNIT)
    vehicle = await _vehicle(client, staff, unit)
    did = secrets.randbelow(10**8) + 10**6
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO tracking.device (traccar_id, unique_id, name, resource_id, matched_by, gouvernorat_code) "
                "VALUES (:d, :u, 'x', :r, 'admin', :g)"
            ),
            {"d": did, "u": f"35{did}", "r": vehicle["id"], "g": JENDOUBA},
        )
        await s.commit()
    return unit, vehicle, did


async def _incident(at: datetime, place: tuple[float, float]) -> uuid.UUID:
    async with get_system_sessionmaker()() as s:
        iid = await s.scalar(
            text(
                "INSERT INTO ops.incident (category, gouvernorat_code, centroid, opened_at, status) "
                "VALUES ('fire', :g, ST_GeogFromText(:p), :at, 'closed') RETURNING id"
            ),
            {"g": JENDOUBA, "p": f"SRID=4326;POINT({place[1]} {place[0]})", "at": at},
        )
        await s.commit()
    assert iid is not None
    return uuid.UUID(str(iid))


async def _mission(vehicle_id: str, incident_id: uuid.UUID, start: datetime, end: datetime) -> None:
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO ops.assignment (incident_id, kind, resource_id, status, created_by, created_at, "
                "en_route_at, released_at, back_at_unit_at) VALUES (:i, 'resource', :r, 'released', 'test', :a, :a, "
                ":b, :b)"
            ),
            {"i": incident_id, "r": vehicle_id, "a": start, "b": end},
        )
        await s.commit()


def test_the_stops_of_a_path() -> None:
    t = datetime(2026, 11, 12, 8, 0, tzinfo=UTC)
    unit = (36.5, 8.78, 500)
    site = (36.8, 9.1, 300)

    def stay(place: tuple[float, float], start: int, minutes: int) -> list[tuple[datetime, float, float]]:
        return [(t + timedelta(minutes=start + m), place[0], place[1]) for m in range(0, minutes + 1, 5)]

    # Each stay is followed by a silence of more than half an hour (the drive between is not drawn).
    pts = (
        stay((36.5005, 8.7805), 0, 60)  # at the unit: not a stop
        + stay(FAR_A, 100, 45)  # 45 min far away: a probable intervention
        + stay(FAR_B, 200, 300)  # five hours: a long stop to check
        + stay((36.9, 9.2), 560, 3)  # three minutes: too short
        + stay((36.8005, 9.1), 620, 40)  # inside the excluded site
    )
    found = domain.find_stops(pts, [unit, site], min_minutes=5, radius_m=150, long_hours=4)
    assert [(f.klass, f.minutes) for f in found] == [("probable", 45), ("long", 300)]
    assert found[0].site_m is not None and found[0].site_m > 10_000
    # Without any site, the stay at the unit is a stop too.
    assert len(domain.find_stops(pts, [], min_minutes=5, radius_m=150, long_hours=4)) == 4
    # A fix soon after a stay ends it there (the vehicle left in between).
    moved = [*stay(FAR_A, 0, 20), (t + timedelta(minutes=30), FAR_B[0], FAR_B[1])]
    assert [f.minutes for f in domain.find_stops(moved, [], min_minutes=5, radius_m=150, long_hours=4)] == [30]


async def test_a_day_read_set_against_the_missions_and_reviewed(
    client: httpx.AsyncClient, staff: Staff, gps: PathTraccar
) -> None:
    _, vehicle, did = await _tracked(client, staff)
    vid = vehicle["id"]
    day = _day()
    far_a, far_b = _away(FAR_A), _away(FAR_B)
    # 09:00 a stop of 40 min at A, no mission (an intervention recorded nearby, the vehicle not on it); 13:00 a stop of
    # 30 min at B during a mission of the vehicle; the rest of the day at the unit.
    gps.paths[did] = (
        _stay(did, _at(day, 7), UNIT, 90)
        + _stay(did, _at(day, 9), far_a, 40)
        + _stay(did, _at(day, 13), far_b, 30)
        + _stay(did, _at(day, 15), UNIT, 60)
    )
    nearby = await _incident(_at(day, 8, 40), (far_a[0] + 0.001, far_a[1]))
    on_b = await _incident(_at(day, 12, 40), far_b)
    await _mission(vid, on_b, _at(day, 12, 45), _at(day, 14))
    await _link(client, staff)
    async with get_system_sessionmaker()() as s:
        client_ = service.client_of(await service.link(s))
        assert client_ is not None
        result = await stops.scan_day(s, client_, day, gouvernorat=JENDOUBA)
        await s.commit()
        # Read again, nothing is kept twice.
        again = await stops.scan_day(s, client_, day, gouvernorat=JENDOUBA)
        await s.commit()
    assert result.found >= 2 and again.kept == 0

    room = staff(["ops_manager"], gouvernorat=JENDOUBA)
    period = {"start": str(day), "end": str(day), "resource_id": vid}
    r = await client.get(f"{URL}/stops", params=period, headers=room)
    assert r.status_code == 200, r.text
    found = sorted(r.json(), key=lambda x: x["started_at"])
    assert [(x["klass"], x["state"], x["minutes"]) for x in found] == [
        ("probable", "open", 40),
        ("probable", "recorded", 30),
    ]
    a, b = found
    assert a["nearby_incident_id"] == str(nearby) and a["incident_id"] is None
    assert b["incident_id"] == str(on_b) and b["incident_category"] == "fire"
    # The other directorates and the field agents do not see them.
    other = staff(["ops_manager"], gouvernorat=SFAX)
    assert vid not in {x["resource_id"] for x in (await client.get(f"{URL}/stops", headers=other)).json()}
    assert (await client.get(f"{URL}/stops", headers=staff(["field_agent"], gouvernorat=JENDOUBA))).status_code == 403

    summary = (await client.get(f"{URL}/stops/summary", params=period | {"gouvernorat": JENDOUBA}, headers=room)).json()
    row = next(x for x in summary["rows"] if x["id"] == vid)
    assert (row["stops"], row["open"], row["recorded"], row["interventions"], row["ratio"]) == (2, 1, 1, 1, 2.0)
    assert row["tone"] == "red" and summary["tracked"] >= 1

    # The decision window shows the stop to verify (it is long enough), for verification.
    centre = staff(["ops_manager"], gouvernorat=None)
    now = (await client.get("/api/v1/staff/window/now", headers=centre)).json()
    assert now["stops"] is not None and a["id"] in {x["id"] for x in now["stops"]["items"]}
    item = next(x for x in now["stops"]["items"] if x["id"] == a["id"])
    assert item["nearby"] and item["minutes"] == 40
    # Hidden by the administrator, the alert leaves the window and nothing else changes.
    hidden = await rule(client, staff, feature_key="tracking.stops_window", effect="hide", target_kind="everyone",
                        target="*")  # fmt: skip
    assert hidden.status_code == 201, hidden.text
    try:
        assert (await client.get("/api/v1/staff/window/now", headers=centre)).json()["stops"] is None
        assert (await client.get(f"{URL}/stops", params=period, headers=room)).status_code == 200
    finally:
        await revoke(client, staff, hidden.json()["id"])

    offered = (await client.get(f"{URL}/stops/{a['id']}/candidates", headers=room)).json()
    assert offered and offered[0]["id"] == str(nearby) and offered[0]["distance_m"] < 200
    # The review: a reason or an intervention is required; another directorate does not find it.
    review = f"{URL}/stops/{a['id']}/review"
    assert (await client.post(review, json={"outcome": "not_intervention"}, headers=room)).status_code == 422
    assert (await client.post(review, json={"outcome": "intervention"}, headers=room)).status_code == 422
    body = {"outcome": "intervention", "incident_id": str(nearby), "note": "تدخل سُجّل متأخرا"}
    assert (await client.post(review, json=body, headers=other)).status_code == 404
    assert (await client.post(f"{URL}/stops/{b['id']}/review", json=body, headers=room)).status_code == 409
    r = await client.post(review, json=body, headers=room)
    assert r.status_code == 200, r.text
    assert (r.json()["state"], r.json()["incident_id"], r.json()["reviewed_at"] is not None) == (
        "intervention",
        str(nearby),
        True,
    )
    # A reviewed stop is closed for every surface.
    r = await client.post(review, json={"outcome": "not_intervention", "reason": "meal"}, headers=room)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    from sqlalchemy.exc import DBAPIError

    async with get_system_sessionmaker()() as s:
        await s.execute(text("SELECT set_config('ehimaya.scope', 'national', true)"))
        with pytest.raises(DBAPIError, match="record_closed"):
            await s.execute(text("UPDATE tracking.stop SET minutes = 1 WHERE id = :i"), {"i": a["id"]})
    now = (await client.get("/api/v1/staff/window/now", headers=centre)).json()
    assert a["id"] not in {x["id"] for x in now["stops"]["items"]}

    for fmt, media in FORMATS.items():
        for path in ("stops/export", "stops/summary/export", "stop-sites/export"):
            r = await client.get(f"{URL}/{path}", params={"format": fmt, "start": str(day)}, headers=room)
            assert r.status_code == 200 and media in r.headers["content-type"], (path, fmt, r.text[:200])


async def test_excluded_sites_and_thresholds(client: httpx.AsyncClient, staff: Staff, gps: PathTraccar) -> None:
    _, vehicle, did = await _tracked(client, staff)
    day = _day() - timedelta(days=1)
    far_a = _away(FAR_A)
    gps.paths[did] = _stay(did, _at(day, 10), far_a, 25)
    room = staff(["ops_manager"], gouvernorat=JENDOUBA)
    site = {"name": "ورشة جهوية", "kind": "workshop", "lat": far_a[0], "lon": far_a[1], "radius_m": 300}
    # A field agent never adds one; a regional room adds one in its gouvernorat.
    assert (await client.post(f"{URL}/stop-sites", json=site, headers=staff(["field_agent"]))).status_code == 403
    r = await client.post(f"{URL}/stop-sites", json=site, headers=room)
    assert r.status_code == 201, r.text
    sid = r.json()["id"]
    assert r.json()["gouvernorat_code"] == JENDOUBA
    await _link(client, staff)
    async with get_system_sessionmaker()() as s:
        client_ = service.client_of(await service.link(s))
        assert client_ is not None
        await stops.scan_day(s, client_, day, gouvernorat=JENDOUBA)
        await s.commit()
    params = {"start": str(day), "end": str(day), "resource_id": vehicle["id"]}
    assert (await client.get(f"{URL}/stops", params=params, headers=room)).json() == []

    # Archived (never deleted), the site no longer excludes; the administrator reads the period again.
    r = await client.patch(f"{URL}/stop-sites/{sid}", json={"radius_m": 250}, headers=room)
    assert r.status_code == 200 and r.json()["radius_m"] == 250
    r = await client.post(f"{URL}/stop-sites/{sid}/archive", headers=room)
    assert r.status_code == 200 and r.json()["state"] == "archived"
    assert (await client.patch(f"{URL}/stop-sites/{sid}", json={"note": "x"}, headers=room)).status_code == 409
    admin = staff(["sysadmin"], gouvernorat=None)
    scan = {"start": str(day), "end": str(day), "gouvernorat": JENDOUBA}
    assert (await client.post(f"{URL}/stops/scan", json=scan, headers=room)).status_code == 403
    r = await client.post(f"{URL}/stops/scan", json=scan, headers=admin)
    assert r.status_code == 200, r.text
    found = (await client.get(f"{URL}/stops", params=params, headers=room)).json()
    assert [(x["minutes"], x["state"]) for x in found] == [(25, "open")]

    # The thresholds are national: 30 minutes and the stop is gone at the next reading.
    assert (await client.put(f"{URL}/stops/settings", json={"stop_min_minutes": 30}, headers=room)).status_code == 403
    before = (await client.get(f"{URL}/stops/settings", headers=room)).json()
    try:
        r = await client.put(f"{URL}/stops/settings", json={"stop_min_minutes": 30}, headers=admin)
        assert r.status_code == 200 and r.json()["stop_min_minutes"] == 30
        assert (await client.post(f"{URL}/stops/scan", json=scan, headers=admin)).status_code == 200
        assert (await client.get(f"{URL}/stops", params=params, headers=room)).json() == []
    finally:
        await client.put(f"{URL}/stops/settings", json={"stop_min_minutes": before["stop_min_minutes"]}, headers=admin)
    layer = (await client.get(f"{URL}/stops/layer", headers=room)).json()
    assert sid not in {x["id"] for x in layer["sites"]}


async def _stop(vid: str, did: int, at: datetime, place: tuple[float, float], minutes: int, klass: str) -> None:
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO tracking.stop (resource_id, gouvernorat_code, device_id, started_at, ended_at, minutes, "
                "location, lat, lon, site_m, class) VALUES (:r, :g, :d, :a, :b, :m, ST_GeogFromText(:p), :la, :lo, "
                "9000, :k)"
            ),
            {"r": vid, "g": JENDOUBA, "d": did, "a": at, "b": at + timedelta(minutes=minutes), "m": minutes,
             "p": f"SRID=4326;POINT({place[1]} {place[0]})", "la": place[0], "lo": place[1], "k": klass},
        )  # fmt: skip
        await s.commit()


async def test_the_months_and_the_detected_sites(client: httpx.AsyncClient, staff: Staff) -> None:
    """The Sfax app's monthly synthesis, its GPS stops against the interventions recorded, the median length, the
    filters of the list and the sites detected where the vehicles keep stopping (Yamen 2026-11-30, the video)."""
    _, vehicle, did = await _tracked(client, staff)
    vid = vehicle["id"]
    day = _day()
    month = day.replace(day=1)
    spot = _away((36.80, 9.30))
    # Three stops of 10, 20 and 30 min at the same place (a few metres apart), a long stop elsewhere, one mission.
    for k, minutes in enumerate((10, 20, 30)):
        await _stop(vid, did, _at(day, 8 + k * 2), (spot[0] + k * 0.0002, spot[1]), minutes, "probable")
    await _stop(vid, did, _at(day, 16), _away(FAR_B), 300, "long")
    await _mission(vid, await _incident(_at(day, 7), _away(FAR_A)), _at(day, 7), _at(day, 7, 30))
    room = staff(["ops_manager"], gouvernorat=JENDOUBA)
    period = {"start": str(month), "end": str(day), "gouvernorat": JENDOUBA}

    r = await client.get(f"{URL}/stops/monthly", params=period, headers=room)
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["months"] == [str(month)]
    row = next(x for x in out["rows"] if x["id"] == vid)
    assert (row["month"], row["stops"], row["hours"], row["avg_minutes"]) == (str(month), 3, 1.0, 20)
    assert (row["long"], row["long_hours"], row["interventions"], row["gap"], row["ratio"]) == (1, 5.0, 1, 2, 3.0)
    total = out["totals"][0]
    assert total["stops"] >= 3 and total["interventions"] >= 1
    # By default the current year; the other directorates do not see the vehicle.
    assert (await client.get(f"{URL}/stops/monthly", headers=room)).json()["months"][0].endswith("-01-01")
    other = staff(["ops_manager"], gouvernorat=SFAX)
    assert vid not in {x["id"] for x in (await client.get(f"{URL}/stops/monthly", headers=other)).json()["rows"]}

    summary = (await client.get(f"{URL}/stops/summary", params=period, headers=room)).json()
    assert summary["median_minutes"] is not None and summary["sites"] >= 0
    # The list filtered by class and by minimal length.
    mine = {"start": str(day), "end": str(day), "resource_id": vid}
    found = (await client.get(f"{URL}/stops", params=mine | {"klass": "probable"}, headers=room)).json()
    assert sorted(x["minutes"] for x in found) == [10, 20, 30]
    found = (await client.get(f"{URL}/stops", params=mine | {"min_minutes": 25}, headers=room)).json()
    assert sorted(x["minutes"] for x in found) == [30, 300]

    # The three stops at the same place make a detected site, offered as an excluded site with its radius.
    spots = (await client.get(f"{URL}/stops/hotspots", params=period, headers=room)).json()
    near = [h for h in spots if abs(h["lat"] - spot[0]) < 0.002 and abs(h["lon"] - spot[1]) < 0.002]
    assert len(near) == 1, spots
    h = near[0]
    assert (h["stops"], h["vehicles"], h["open"], h["hours"], h["gouvernorat_code"]) == (3, 1, 3, 1.0, JENDOUBA)
    assert 150 <= h["radius_m"] <= 200
    assert (await client.get(f"{URL}/stops/hotspots", headers=staff(["field_agent"]))).status_code == 403

    for fmt, media in FORMATS.items():
        for path in ("stops/monthly/export", "stops/hotspots/export"):
            r = await client.get(f"{URL}/{path}", params=period | {"format": fmt}, headers=room)
            assert r.status_code == 200 and media in r.headers["content-type"], (path, fmt, r.text[:200])


async def test_the_loop_reads_the_days_not_read_yet(gps: PathTraccar, client: httpx.AsyncClient, staff: Staff) -> None:
    async with get_system_sessionmaker()() as s:
        await s.execute(text("UPDATE tracking.link SET enabled = false"))
        await s.commit()
        assert await stops.run_once(s, service.now()) == "off"
    await _link(client, staff)
    morning = datetime.combine(fleet.today(), datetime.min.time(), fleet.TUNIS).replace(hour=5)
    async with get_system_sessionmaker()() as s:
        assert await stops.run_once(s, morning.astimezone(UTC)) == "waiting"
        settings = await fleet.settings(s)
        settings.stops_scanned_on = fleet.today() - timedelta(days=3)
        await s.commit()
        at = morning.replace(hour=8).astimezone(UTC)
        assert await stops.run_once(s, at) in ("ok", "errors")
        await s.commit()
        assert (await fleet.settings(s)).stops_scanned_on == fleet.today() - timedelta(days=1)
