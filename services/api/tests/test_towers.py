"""Watch towers (L5b, docs/phase-l/design-l5.md §3.2): the register and its scope, the camera's publish token and the
edge key shown once, the field of view, and the signed fire or smoke an edge computer confirmed in 3 of 5 frames,
relayed by the gateway beside MediaMTX (and every way an event is refused). An event becomes a suggestion in the
alert centre and a stream.alert, never an automatic report."""

import base64
import hashlib
import secrets
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.main import app
from app.modules.audit.models import AuditLog
from app.modules.reports.models import Media, Report
from app.modules.sensors import silence
from app.modules.sensors.models import SensorDevice
from app.modules.streams.models import LiveStream, StreamDetection
from app.modules.towers import domain
from app.modules.weather.models import AlertSuggestion
from tests.conftest import outbox_events

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/towers"
INGEST = "/internal/towers/events"
GATEWAY = {"X-Gateway-Token": "test-sensor-gateway-token-0001"}
JENDOUBA, BIZERTE = 32, 23
JPEG = b"\xff\xd8\xff\xe0" + b"\x00" * 64 + b"\xff\xd9"


def _code() -> str:
    return f"TWR-{secrets.token_hex(4)}"


async def _create(client: httpx.AsyncClient, staff: Staff, **extra: Any) -> dict[str, Any]:
    body = {
        "code": _code(),
        "label": "برج عين دراهم [SIM]",
        "lat": 36.78,
        "lon": 8.69,
        "bearing_deg": 90,
        "fov_deg": 60,
        "range_m": 8000,
        **extra,
    }
    r = await client.post(URL, json=body, headers=staff(["ops_manager"], gouvernorat=JENDOUBA))
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def _event(
    tower: str,
    key: str,
    *,
    label: str = "fire",
    confidence: str = "0.87",
    hits: str = "3",
    frames: str = "5",
    at: datetime | None = None,
    frame: bytes | None = JPEG,
) -> dict[str, str]:
    stamp = (at or datetime.now(UTC)).isoformat(timespec="seconds")
    sha = hashlib.sha256(frame).hexdigest() if frame else ""
    return {
        "tower": tower,
        "at": stamp,
        "label": label,
        "confidence": confidence,
        "hits": hits,
        "frames": frames,
        "model": "ehimaya-fire-v3 [SIM]",
        "frame_jpeg_b64": base64.b64encode(frame).decode() if frame else "",
        "sig": domain.sign(key, tower, stamp, label, confidence, hits, frames, sha),
    }


def test_rules_free_of_the_database() -> None:
    key = domain.new_key()
    fields = ("T1", "2026-10-28T20:00:00+01:00", "fire", "0.9", "3", "5", "")
    sig = domain.sign(key, *fields)
    assert domain.signature_valid(key, sig, *fields)
    # The same vector as the gateway's simulator and the edge program (services/sensor-gateway tests).
    vector = "da3de1c6f641ec22d489b15c5bb21af095bb49ba96726ef0440bf02abb79d959"
    assert domain.sign("00" * 32, "TWR-1", "2026-10-28T20:00:00+00:00", "fire", "0.87", "3", "5", "") == vector
    assert not domain.signature_valid(key, sig, *fields[:3], "0.91", *fields[4:])
    assert not domain.signature_valid(key, sig, *fields[:6], "zz")
    assert domain.parse_confidence("1.0") == 1.0 and domain.parse_confidence("1.5") is None
    assert domain.parse_confidence("0.5e1") is None
    assert domain.parse_confirmation("3", "5") == (3, 5)
    assert domain.parse_confirmation("2", "5") is None and domain.parse_confirmation("3", "4") is None
    # The wedge starts and ends at the tower; it opens around the bearing (east here) and reaches the range.
    ring = domain.wedge(36.0, 9.0, 90, 60, 10_000)
    assert ring[0] == ring[-1] == [9.0, 36.0]
    assert all(p[0] > 9.0 for p in ring[1:-1])
    circle = domain.wedge(36.0, 9.0, 0, 360, 1000)
    assert circle[0] == circle[-1] and [9.0, 36.0] not in circle


async def test_register_scope_and_secrets_shown_once(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    created = await _create(client, staff)
    tower, key = created["tower"], created["edge_key"]
    assert len(key) == 64 and created["publish_token"] and created["publish_url_rtsp"].endswith(f"live/{tower['id']}")
    assert tower["stream_status"] == "pending" and tower["last_event"] is None
    assert len(tower["field_of_view"]) == 19 and tower["field_of_view"][0] == [8.69, 36.78]
    # It is a fixed camera stream of the gouvernorat, so the existing stream wall shows it too.
    stream = await session.get(LiveStream, tower["id"])
    assert stream is not None and stream.source == "camera" and stream.gouvernorat_code == JENDOUBA
    listed = (await client.get(URL, headers=staff(["operator"], gouvernorat=JENDOUBA))).json()
    mine = next(t for t in listed["items"] if t["id"] == tower["id"])
    assert "edge_key" not in mine and listed["can_manage"] is False
    logs = (await session.scalars(select(AuditLog).where(AuditLog.target == f"stream:{tower['id']}"))).all()
    secrets_shown = (key, created["publish_token"])
    assert logs and all(s not in str(log.details) for log in logs for s in secrets_shown)
    other = (await client.get(URL, headers=staff(["operator"], gouvernorat=BIZERTE))).json()
    assert tower["id"] not in {t["id"] for t in other["items"]}
    central = (await client.get(URL, headers=staff(["operator"], gouvernorat=None))).json()
    assert tower["id"] in {t["id"] for t in central["items"]}
    # Only the operations manager registers, in their own gouvernorat; the code is unique.
    body = {"code": _code(), "label": "x [SIM]", "lat": 36.9, "lon": 8.7, "bearing_deg": 0, "fov_deg": 90}
    body["range_m"] = 5000
    assert (await client.post(URL, json=body, headers=staff(["operator"], gouvernorat=JENDOUBA))).status_code == 403
    manager = staff(["ops_manager"], gouvernorat=JENDOUBA)
    assert (await client.post(URL, json=body | {"gouvernorat_code": BIZERTE}, headers=manager)).status_code == 403
    assert (await client.post(URL, json=body | {"code": tower["code"].lower()}, headers=manager)).status_code == 409
    assert (await client.post(URL, json=body | {"fov_deg": 2}, headers=manager)).status_code == 422
    # Turning the camera moves its wedge; another gouvernorat's manager cannot (it reads as missing).
    edit = {"label": "برج [SIM]", "lat": 36.78, "lon": 8.69, "bearing_deg": 270, "fov_deg": 60, "range_m": 8000}
    r = await client.put(f"{URL}/{tower['id']}", json=edit, headers=staff(["ops_manager"], gouvernorat=BIZERTE))
    assert r.status_code == 404
    r = await client.put(f"{URL}/{tower['id']}", json=edit, headers=manager)
    assert r.status_code == 200 and all(p[0] <= 8.69 for p in r.json()["field_of_view"])
    # Rotation: a new key, and the old one no longer signs.
    rotated = await client.post(f"{URL}/{tower['id']}/key", headers=manager)
    assert rotated.status_code == 200 and rotated.json()["edge_key"] != key
    r = await client.post(INGEST, json=_event(tower["code"], key), headers=GATEWAY)
    assert r.json() == {"accepted": False, "reason": "bad_signature", "suggestion": False}


async def test_gateway_is_local_and_token_bound(client: httpx.AsyncClient, staff: Staff) -> None:
    created = await _create(client, staff)
    body = _event(created["tower"]["code"], created["edge_key"], label="smoke")
    assert (await client.post(INGEST, json=body)).status_code == 401
    outside = httpx.AsyncClient(
        transport=httpx.ASGITransport(app=app, client=("203.0.113.9", 4000)), base_url="http://api.test"
    )
    async with outside:
        assert (await outside.post(INGEST, json=body, headers=GATEWAY)).status_code == 403
    r = await client.post(INGEST, json=body, headers=GATEWAY)
    assert r.status_code == 200 and r.json() == {"accepted": True, "reason": None, "suggestion": True}


@pytest.mark.parametrize(
    ("change", "reason"),
    [
        ({"tower": "NOPE-1"}, "unknown_tower"),
        ({"frame_jpeg_b64": base64.b64encode(b"GIF89a").decode()}, "bad_frame"),
        ({"confidence": "0.99"}, "bad_signature"),
    ],
)
async def test_tampered_events_are_refused(
    client: httpx.AsyncClient, staff: Staff, change: dict[str, str], reason: str
) -> None:
    created = await _create(client, staff)
    body = _event(created["tower"]["code"], created["edge_key"]) | change
    r = await client.post(INGEST, json=body, headers=GATEWAY)
    assert r.json() == {"accepted": False, "reason": reason, "suggestion": False}


async def test_events_checked_kept_and_suggested(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    created = await _create(client, staff)
    tower, key = created["tower"], created["edge_key"]
    code = tower["code"]
    now = datetime.now(UTC)
    refused = {
        "bad_time": _event(code, key, at=now - timedelta(hours=1)),
        "bad_value": _event(code, key, label="person"),
        "not_confirmed": _event(code, key, hits="2"),
        "low_confidence": _event(code, key, confidence="0.2"),
    }
    for reason, body in refused.items():
        r = await client.post(INGEST, json=body, headers=GATEWAY)
        assert r.json()["reason"] == reason, (reason, r.text)
    smoke = _event(code, key, label="smoke", confidence="0.7", at=now - timedelta(minutes=2))
    r = await client.post(INGEST, json=smoke, headers=GATEWAY)
    assert r.json() == {"accepted": True, "reason": None, "suggestion": True}
    assert (await client.post(INGEST, json=smoke, headers=GATEWAY)).json()["reason"] == "replay"
    # Fire after smoke raises the suggestion; a second fire does not repeat it.
    fire = _event(code, key, at=now - timedelta(minutes=1))
    assert (await client.post(INGEST, json=fire, headers=GATEWAY)).json()["suggestion"] is True
    again = _event(code, key, confidence="0.9", frame=None)
    assert (await client.post(INGEST, json=again, headers=GATEWAY)).json() == {
        "accepted": True,
        "reason": None,
        "suggestion": False,
    }
    suggestions = (
        await session.scalars(
            select(AlertSuggestion)
            .where(AlertSuggestion.evidence["tower_id"].astext == tower["id"])
            .order_by(AlertSuggestion.created_at)
        )
    ).all()
    assert [(s.metric, s.severity) for s in suggestions] == [("tower_smoke", "medium"), ("tower_fire", "high")]
    first = suggestions[1]
    assert first.hazard == "forest_fire" and first.simulated and first.gouvernorat_codes == [JENDOUBA]
    assert first.evidence["hits"] == 3 and first.evidence["frames"] == 5 and first.evidence["bearing_deg"] == 90
    # The frame is kept beside the camera's stream; the detection is confirmed; no report is ever created.
    media = await session.get(Media, first.evidence["media_id"])
    assert media is not None and media.report_id is None and media.analysis and media.analysis["source"] == "edge"
    detections = (await session.scalars(select(StreamDetection).where(StreamDetection.stream_id == tower["id"]))).all()
    assert len(detections) == 3 and all(d.confirmed and (d.model or "").startswith("edge") for d in detections)
    assert await session.scalar(select(Report.id).where(Report.id == tower["id"])) is None
    reader = staff(["operator"], gouvernorat=JENDOUBA)
    listed = (await client.get(URL, headers=reader)).json()
    mine = next(t for t in listed["items"] if t["id"] == tower["id"])
    assert mine["last_event"]["label"] == "fire" and mine["last_event"]["confidence"] == pytest.approx(0.9)
    hist = (await client.get(f"{URL}/{tower['id']}/events", headers=reader)).json()
    assert [e["label"] for e in hist["items"]] == ["fire", "fire", "smoke"]
    editor = staff(["content_editor"], gouvernorat=JENDOUBA)
    page = await client.get("/api/v1/staff/weather/suggestions", headers=editor)
    assert page.status_code == 200, page.text
    assert {s["metric"] for s in page.json()["items"]} >= {"tower_fire", "tower_smoke"}


async def test_an_archived_tower_is_closed_and_its_camera_retired(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    created = await _create(client, staff)
    tower, key = created["tower"], created["edge_key"]
    manager, room = staff(["ops_manager"], gouvernorat=JENDOUBA), staff(["operator"], gouvernorat=JENDOUBA)
    url = f"{URL}/{tower['id']}"
    assert (await client.post(f"{url}/archive", headers=room)).status_code == 403
    r = await client.post(f"{url}/archive", headers=manager)
    assert r.status_code == 200, r.text
    assert r.json()["archived_at"] and r.json()["stream_status"] == "ended"
    assert tower["id"] not in {t["id"] for t in (await client.get(URL, headers=room)).json()["items"]}
    archived = (await client.get(URL, params={"archived": True}, headers=room)).json()["items"]
    assert tower["id"] in {t["id"] for t in archived}
    session.expire_all()
    stream = await session.get(LiveStream, tower["id"])
    assert stream is not None and stream.publish_token_hash is None and stream.end_reason == "staff_stopped"
    r = await client.post(INGEST, json=_event(tower["code"], key), headers=GATEWAY)
    assert r.json() == {"accepted": False, "reason": "unknown_tower", "suggestion": False}
    edit = {"label": "x [SIM]", "lat": 36.78, "lon": 8.69, "bearing_deg": 0, "fov_deg": 60, "range_m": 8000}
    r = await client.put(url, json=edit, headers=manager)
    assert r.status_code == 409 and r.json()["detail"] == "closed_record"


async def test_two_towers_cross_and_the_room_opens_an_intervention(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    """Report 19 (ب2, ب3): one tower gives a direction; a second tower seeing the fire within minutes gives the
    crossing of the two views, on both suggestions. The room opens an intervention from the suggestion at that place,
    with the frame; pressing again answers with the same intervention."""
    lat, lon = 36.5 + secrets.randbelow(300) / 1000, 8.5 + secrets.randbelow(300) / 1000
    west = await _create(client, staff, lat=lat, lon=lon, bearing_deg=90, fov_deg=60, range_m=8000)
    north = await _create(client, staff, lat=lat + 0.05, lon=lon + 0.05, bearing_deg=180, fov_deg=60, range_m=8000)
    now = datetime.now(UTC)
    smoke = _event(
        west["tower"]["code"], west["edge_key"], label="smoke", confidence="0.7", at=now - timedelta(minutes=3)
    )
    assert (await client.post(INGEST, json=smoke, headers=GATEWAY)).json()["suggestion"] is True
    fire = _event(north["tower"]["code"], north["edge_key"], at=now - timedelta(minutes=1))
    assert (await client.post(INGEST, json=fire, headers=GATEWAY)).json()["suggestion"] is True

    async def suggestion_of(tower: dict[str, Any]) -> AlertSuggestion:
        found = await session.scalar(
            select(AlertSuggestion)
            .where(AlertSuggestion.evidence["tower_id"].astext == tower["tower"]["id"])
            .execution_options(populate_existing=True)
        )
        assert found is not None
        return found

    first, second = await suggestion_of(west), await suggestion_of(north)
    estimate = second.evidence["estimate"]
    assert estimate["method"] == "cross" and first.evidence["estimate"] == estimate
    assert estimate["towers"] == [west["tower"]["code"], north["tower"]["code"]]
    assert lat < estimate["lat"] < lat + 0.05 and lon < estimate["lon"] < lon + 0.08 and estimate["radius_m"] > 0

    room = staff(["operator"], gouvernorat=JENDOUBA)
    path = f"/api/v1/staff/reports/from-tower/{second.id}"
    assert (
        await client.post(path, json={}, headers=staff(["content_editor"], gouvernorat=JENDOUBA))
    ).status_code == 403
    r = await client.post(path, json={}, headers=room)
    assert r.status_code == 200, r.text
    opened = r.json()
    assert opened["created"] is True
    report = await session.get(Report, opened["report_id"])
    assert report is not None and report.incident_id is not None and str(report.incident_id) == opened["incident_id"]
    assert report.category == "fire" and report.source == "room" and "تقاطع" in (report.text_original or "")
    media = await session.get(Media, second.evidence["media_id"])
    assert media is not None and str(media.report_id) == opened["report_id"]
    again = (await client.post(path, json={}, headers=room)).json()
    assert again == {**opened, "created": False}


async def test_the_owner_and_keeper_of_a_tower_and_its_silence(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    """Report 19 (ب1, ب6): a tower names its owner body and keeper; a silent tower or sensor is told once."""
    manager = staff(["ops_manager"], gouvernorat=JENDOUBA)
    r = await client.post(
        "/api/v1/staff/liaison/bodies",
        json={"category": "regional", "name": f"الإدارة الجهوية للغابات {secrets.token_hex(3)} [SIM]"},
        headers=staff(["operator"], gouvernorat=JENDOUBA),
    )
    assert r.status_code == 201, r.text
    owner = r.json()
    keeper = {"owner_body_id": owner["id"], "keeper_name": "حارس البرج [SIM]", "keeper_phone": "+216 78 000 111"}
    tower = (await _create(client, staff, **keeper))["tower"]
    assert tower["owner_body_name"] == owner["name"] and tower["keeper_phone"] == "+216 78 000 111"
    bad = {"code": _code(), "label": "x [SIM]", "lat": 36.9, "lon": 8.7, "bearing_deg": 0, "fov_deg": 90}
    bad |= {"range_m": 5000, "owner_body_id": "00000000-0000-0000-0000-000000000001"}
    r = await client.post(URL, json=bad, headers=manager)
    assert r.status_code == 422 and "unknown_body" in r.text
    assert (
        await client.post(URL, json=bad | {"owner_body_id": None, "keeper_phone": "call me"}, headers=manager)
    ).status_code == 422
    edit = {"label": tower["label"], "lat": 36.78, "lon": 8.69, "bearing_deg": 90, "fov_deg": 60, "range_m": 8000}
    r = await client.put(f"{URL}/{tower['id']}", json=edit | {"keeper_name": "حارس آخر [SIM]"}, headers=manager)
    assert r.status_code == 200 and r.json()["owner_body_id"] is None and r.json()["keeper_name"] == "حارس آخر [SIM]"
    r = await client.put(f"{URL}/{tower['id']}", json=edit | keeper, headers=manager)
    assert r.status_code == 200 and r.json()["owner_body_name"] == owner["name"]

    # The camera was live and stopped 40 minutes ago: told once, with the keeper to call.
    now = datetime.now(UTC)
    stream = await session.get(LiveStream, tower["id"])
    assert stream is not None
    stream.started_at, stream.ended_at, stream.status = now - timedelta(hours=2), now - timedelta(minutes=40), "ended"
    # A sensor that sent nothing for longer than its silence delay.
    sensor = SensorDevice(
        code=f"SNS-{secrets.token_hex(4)}",
        name="مقياس [SIM]",
        kind="rain_1h",
        gouvernorat_code=JENDOUBA,
        lat=36.8,
        lon=8.7,
        provider="INM [SIM]",
        watch_threshold=20,
        alarm_threshold=40,
        silent_after_min=30,
        key_enc=b"x",
        created_by="test",
        last_at=now - timedelta(hours=1),
    )
    session.add(sensor)
    await session.flush()
    assert await silence.sweep(session, now) >= 2
    told = [e["device"] for e in await outbox_events(session, "device.silent")]
    mine = next(d for d in told if d["id"] == tower["id"])
    assert mine["kind"] == "tower" and mine["owner_body"] == owner["name"] and mine["keeper_phone"] == "+216 78 000 111"
    assert any(d["id"] == str(sensor.id) and d["kind"] == "sensor" for d in told)
    # Once per silence: a second sweep says nothing new about them.
    await silence.sweep(session, now + timedelta(minutes=5))
    again = [e["device"]["id"] for e in await outbox_events(session, "device.silent")]
    assert again.count(tower["id"]) == 1 and again.count(str(sensor.id)) == 1


async def test_smoke_under_readiness_four_is_one_step_graver(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession, monkeypatch: pytest.MonkeyPatch
) -> None:
    """Report 19 (ب4): where the day's decided fire readiness is 4 or 5, a tower's smoke is suggested as high."""
    from app.modules.weather import readiness_service

    async def level_four(*_: Any, **__: Any) -> dict[str, Any]:
        return {"level": 4, "delegation_id": 0, "proposal_id": "x", "status": "accepted"}

    monkeypatch.setattr(readiness_service, "level_at", level_four)
    created = await _create(client, staff)
    tower, key = created["tower"], created["edge_key"]
    smoke = _event(tower["code"], key, label="smoke", confidence="0.7", at=datetime.now(UTC) - timedelta(minutes=1))
    assert (await client.post(INGEST, json=smoke, headers=GATEWAY)).json()["suggestion"] is True
    raised = await session.scalar(
        select(AlertSuggestion).where(AlertSuggestion.evidence["tower_id"].astext == tower["id"])
    )
    assert raised is not None and (raised.metric, raised.severity) == ("tower_smoke", "high")
    assert raised.evidence["readiness_level"] == 4
