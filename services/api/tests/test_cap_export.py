"""OS1: the alerts also as OASIS CAP 1.2 XML, shown or hidden by the system administrator (design-os1.md).

Every message built is checked against the official OASIS CAP 1.2 schema (tests/data/cap-v1.2.xsd, the copy of
google/cap-library).
"""

import json
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime
from pathlib import Path
from typing import Any

import httpx
import pytest
import xmlschema
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.features import service as features_service
from app.modules.notify import cap
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service
from tests.test_notifications import SFAX_SQUARE, alert_body, info_body

Staff = Callable[..., dict[str, str]]
SCHEMA = xmlschema.XMLSchema(Path(__file__).with_name("data") / "cap-v1.2.xsd")
NS = {"cap": cap.NS}
URL = "/api/v1/staff/notifications"


async def _set(enabled: bool = False, **changes: Any) -> None:
    """The settings of the export, and its axis «idea.cap» shown (``enabled``) or stopped for everyone (2026-11-16)."""
    value = {**settings_domain.DEFAULTS[settings_domain.CAP_EXPORT], **changes}
    value = settings_domain.validate(settings_domain.CAP_EXPORT, value)
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE access.feature_rule SET revoked_at = now(), revoked_by_name = 'test', revoke_reason = 'test' "
                "WHERE feature_key = :k AND target_kind = 'everyone' AND revoked_at IS NULL"
            ),
            {"k": cap.AXIS},
        )
        if not enabled:
            await s.execute(
                text(
                    "INSERT INTO access.feature_rule (feature_key, effect, target_kind, target, reason, created_by) "
                    "VALUES (:k, 'hide', 'everyone', '*', '[SIM] CAP موقوف', 'test')"
                ),
                {"k": cap.AXIS},
            )
        await s.execute(
            text(
                "INSERT INTO platform.setting (key, value, version) VALUES (:k, CAST(:v AS jsonb), 1) "
                "ON CONFLICT (key) DO UPDATE SET value = excluded.value, version = platform.setting.version + 1"
            ),
            {"k": settings_domain.CAP_EXPORT, "v": json.dumps(value, ensure_ascii=False)},
        )
    settings_service.invalidate()
    features_service.invalidate()


@pytest.fixture(autouse=True)
async def _hidden_after() -> AsyncIterator[None]:
    yield
    await _set()


def valid(xml: str) -> dict[str, Any]:
    SCHEMA.validate(xml)
    decoded: dict[str, Any] = SCHEMA.to_dict(xml)  # type: ignore[assignment]
    return decoded


async def published(client: httpx.AsyncClient, staff: Staff, **body: Any) -> dict[str, Any]:
    manager, local = staff(["ops_manager"], gouvernorat=61), staff(["local_committee"], gouvernorat=61)
    r = await client.post(URL, json=alert_body(**body), headers=manager)
    assert r.status_code == 201, r.text
    r = await client.post(f"{URL}/{r.json()['id']}/publish", headers=local)
    assert r.status_code == 200, r.text
    out: dict[str, Any] = r.json()
    # Only the CAP side is under test: the pushes of these alerts are not sent (they would reach other tests' phones).
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("UPDATE notify.dispatch SET status = 'skipped' WHERE message_id = :m"), {"m": out["id"]})
    return out


async def test_hidden_by_default_builds_nothing(client: httpx.AsyncClient, staff: Staff) -> None:
    # Stopped from the start (migration 0118), on the permissions page as the axis «idea.cap».
    await _set()
    alert = await published(client, staff)
    assert alert["cap"] == []
    reader = staff(["operator"], gouvernorat=61)
    r = await client.get(f"{URL}/{alert['id']}/cap", headers=reader)
    assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
    assert (await client.get("/api/v1/cap/feed.atom")).status_code == 404


async def test_alert_and_cancel_are_valid_cap(client: httpx.AsyncClient, staff: Staff) -> None:
    await _set(enabled=True)
    alert = await published(
        client,
        staff,
        area={"polygon": SFAX_SQUARE},
        instruction={"ar": "ابتعدوا عن الأودية", "fr": "Éloignez-vous des oueds"},
        cap_urgency="Immediate",
    )
    [ref] = alert["cap"]
    assert ref["msg_type"] == "Alert" and ref["status"] == "Test"
    reader = staff(["operator"], gouvernorat=61)
    side = (await client.get(f"{URL}/{alert['id']}/cap", headers=reader)).json()
    assert side["enabled"] and side["proposed"] == {
        "urgency": "Immediate",
        "certainty": "Likely",
        "response": "Monitor",
    }
    doc = valid(side["items"][0]["xml"])
    assert doc["status"] == "Test" and doc["msgType"] == "Alert" and doc["scope"] == "Public"
    infos = doc["info"]
    assert [i["language"] for i in infos] == ["ar-TN", "fr-TN", "en"]
    fr = infos[1]
    assert (fr["category"], fr["severity"], fr["urgency"], fr["certainty"]) == (
        ["Met"],
        "Severe",
        "Immediate",
        "Likely",
    )
    assert fr["instruction"] == "Éloignez-vous des oueds" and "instruction" not in infos[2]
    # A weather alert names the weather institute, which issues the first warning.
    assert fr["parameter"][0]["value"] == "Institut National de la Météorologie"
    [area] = fr["area"]
    [polygon] = area["polygon"]
    points = polygon.split()
    assert points[0] == points[-1] and len(points) == 5 and points[0] == "34.70000,10.70000"
    assert {"valueName": "ISO3166-2", "value": "TN-61"} in area["geocode"]

    local = staff(["local_committee"], gouvernorat=61)
    r = await client.post(f"{URL}/{alert['id']}/cancel", headers=local)
    assert r.status_code == 200 and [c["msg_type"] for c in r.json()["cap"]] == ["Alert", "Cancel"]
    side = (await client.get(f"{URL}/{alert['id']}/cap", headers=reader)).json()
    cancel = valid(side["items"][1]["xml"])
    assert cancel["msgType"] == "Cancel" and ref["identifier"] in cancel["references"]
    assert cancel["info"][0]["responseType"] == ["AllClear"] and cancel["info"][0]["urgency"] == "Past"


async def test_information_and_targeted_messages_are_not_exported(client: httpx.AsyncClient, staff: Staff) -> None:
    await _set(enabled=True)
    editor = staff(["central_committee"], gouvernorat=None)
    r = await client.post(URL, json=info_body(), headers=staff(["content_editor"], gouvernorat=None))
    assert r.status_code == 201, r.text
    r = await client.post(f"{URL}/{r.json()['id']}/publish", headers=editor)
    assert r.status_code == 200 and r.json()["cap"] == []


async def test_feed_needs_a_key_until_the_public_feed_is_opened(client: httpx.AsyncClient, staff: Staff) -> None:
    await _set(enabled=True)
    alert = await published(client, staff)
    identifier = alert["cap"][0]["identifier"]
    assert (await client.get("/api/v1/cap/feed.atom")).json()["detail"] == "cap_key_required"

    admin = staff(["sysadmin"], gouvernorat=None)
    assert (
        await client.post("/api/v1/staff/settings/cap/partners", json={"name": "INM"}, headers=staff(["operator"]))
    ).status_code == 403
    r = await client.post(
        "/api/v1/staff/settings/cap/partners", json={"name": "المعهد الوطني للرصد الجوي"}, headers=admin
    )
    assert r.status_code == 201, r.text
    partner = r.json()
    key = partner["key"]
    assert key.endswith(partner["key_last4"])
    assert "key" not in (await client.get("/api/v1/staff/settings/cap/partners", headers=admin)).json()["items"][0]

    assert (await client.get("/api/v1/cap/feed.atom", headers={"X-CAP-Key": "cap_wrong"})).status_code == 401
    r = await client.get("/api/v1/cap/feed.atom", headers={"X-CAP-Key": key})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/atom+xml")
    assert identifier in r.text and r.headers["cache-control"] == "private, no-store"
    r = await client.get(f"/api/v1/cap/alerts/{identifier}.xml", params={"key": key})
    assert r.status_code == 200 and r.headers["content-type"].startswith("application/cap+xml")
    valid(r.text)

    # Opened on the Office's approval: everyone reads the «Actual» messages, never the trial's «Test» ones.
    with pytest.raises(ValueError):
        settings_domain.validate(
            settings_domain.CAP_EXPORT, {**settings_domain.DEFAULTS[settings_domain.CAP_EXPORT], "public": True}
        )
    await _set(enabled=True, public=True, approval_ref="2026/123", approval_date=date(2026, 11, 15).isoformat())
    assert identifier not in (await client.get("/api/v1/cap/feed.atom")).text
    assert (await client.get(f"/api/v1/cap/alerts/{identifier}.xml")).status_code == 404
    await _set(enabled=True, public=True, approval_ref="2026/123", approval_date="2026-11-15", status="Actual")
    actual = await published(client, staff)
    real = actual["cap"][0]["identifier"]
    r = await client.get("/api/v1/cap/feed.atom")
    assert r.status_code == 200 and real in r.text and r.headers["cache-control"] == "public, max-age=60"
    assert (await client.get(f"/api/v1/cap/alerts/{real}.xml")).status_code == 200

    r = await client.post(f"/api/v1/staff/settings/cap/partners/{partner['id']}/revoke", headers=admin)
    assert r.status_code == 200 and r.json()["revoked_at"]
    assert (await client.get("/api/v1/cap/feed.atom", headers={"X-CAP-Key": key})).status_code == 401
    # Hidden again: nothing answers.
    await _set()
    assert (await client.get(f"/api/v1/cap/alerts/{real}.xml")).status_code == 404


async def test_beach_alert_and_its_rise_to_red(client: httpx.AsyncClient, staff: Staff) -> None:
    await _set(enabled=True)
    async with get_system_sessionmaker()() as s, s.begin():
        layer = await s.scalar(
            text(
                "INSERT INTO geo.layer (key, name, icon, colour, created_by, updated_by) "
                'VALUES (:k, \'{"ar": "شواطئ", "fr": "Plages", "en": "Beaches"}\', '
                "'beach', '#00806A', 't', 't') RETURNING id"
            ),
            {"k": f"t_cap_{uuid.uuid4().hex[:8]}"},
        )
        feature = await s.scalar(
            text(
                "INSERT INTO geo.layer_feature (layer_id, ref, name, location, gouvernorat_code) "
                "VALUES (:l, 'b1', 'شاطئ الكورنيش', ST_GeogFromText('POINT(10.76 34.74)'), 61) RETURNING id"
            ),
            {"l": layer},
        )
        await s.execute(text("INSERT INTO coastal.beach (feature_id) VALUES (:f)"), {"f": feature})
        beach = (await s.execute(text("SELECT id, name FROM geo.layer_feature WHERE id = :f"), {"f": feature})).one()
        day = datetime.now(cap.TUNIS).date().replace(year=2099)
        ids = []
        for level in ("yellow", "red"):
            alert_id = uuid.uuid4()
            await s.execute(
                text("INSERT INTO coastal.alert (id, feature_id, day, level, score) VALUES (:i, :f, :d, :l, 70)"),
                {"i": alert_id, "f": beach.id, "d": day, "l": level},
            )
            row = await cap.on_coastal(s, alert_id, beach.id, beach.name, day, level, simulated=True)
            assert row is not None
            ids.append(row)
    first, second = (valid(r.xml) for r in ids)
    assert (first["msgType"], second["msgType"]) == ("Alert", "Update")
    assert ids[0].identifier in second["references"]
    info = second["info"][0]
    assert info["category"] == ["Safety"] and info["severity"] == "Severe" and info["responseType"] == ["Avoid"]
    assert info["area"][0]["circle"][0].endswith(" 1.5")
    assert second["status"] == "Test"
    assert ids[0].expires > datetime.now(UTC)
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM geo.layer WHERE id = :l"), {"l": layer})


def test_render_without_a_name_in_one_language() -> None:
    draft = cap.Draft(
        identifier="TN-ONPC-A-" + str(uuid.uuid4()) + "-alert",
        msg_type="Alert",
        status="Actual",
        sent=datetime(2026, 11, 15, 12, tzinfo=UTC),
        expires=datetime(2026, 11, 16, 12, tzinfo=UTC),
        category="Fire",
        event_key="forest_fire",
        severity="Severe",
        urgency="Immediate",
        certainty="Observed",
        response="Avoid",
        headline={"ar": "حريق غابة", "fr": "", "en": ""},
        description={"ar": "حريق نشط"},
        instruction={},
        area=cap.Area(desc={"ar": "منطقة"}, circles=[(36.7, 8.7, 3)]),
        web_id="x",
    )
    doc = valid(cap.render(draft, settings_domain.DEFAULTS[settings_domain.CAP_EXPORT]))
    assert [i["language"] for i in doc["info"]] == ["ar-TN"] and doc["sent"] == "2026-11-15T13:00:00+01:00"
    assert "parameter" not in doc["info"][0]


async def test_an_extreme_alert_updated_keeps_its_versions_and_sends_a_cap_update(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    """Report 19 (إ4): «قصوى» is CAP Extreme; updating a published alert keeps the version it replaced and goes out as
    a CAP «Update» that references the first message."""
    from datetime import timedelta

    await _set(enabled=True)
    alert = await published(client, staff, severity="extreme", area={"polygon": SFAX_SQUARE})
    assert alert["severity"] == "extreme"
    local, manager = staff(["local_committee"], gouvernorat=61), staff(["ops_manager"], gouvernorat=61)
    change = {
        "title": {"ar": "تحيين: فيضان وشيك", "fr": "Mise à jour : crue imminente"},
        "body": {"ar": "ارتفاع منسوب الوادي", "fr": "Le niveau de l'oued monte"},
        "instruction": {"ar": "اصعدوا إلى الطوابق العليا"},
        "severity": "high",
        "expires_at": (datetime.now(UTC) + timedelta(hours=12)).isoformat(),
        "reason": "تراجع الأمطار حسب آخر نشرة",
        "version": alert["version"],
    }
    url = f"{URL}/{alert['id']}/revise"
    assert (await client.post(url, json=change, headers=manager)).status_code == 403
    r = await client.post(url, json={**change, "reason": "x"}, headers=local)
    assert r.status_code == 422
    r = await client.post(url, json=change, headers=local)
    assert r.status_code == 200, r.text
    updated = r.json()
    assert updated["severity"] == "high" and updated["title"]["ar"] == "تحيين: فيضان وشيك"
    assert [c["msg_type"] for c in updated["cap"]] == ["Alert", "Update"]
    again = await client.post(url, json=change, headers=local)
    assert (again.status_code, again.json()["detail"]) == (409, "version_conflict")

    versions = (await client.get(f"{URL}/{alert['id']}/revisions", headers=local)).json()
    assert [(v["version"], v["severity"], v["reason"]) for v in versions] == [
        (alert["version"], "extreme", "تراجع الأمطار حسب آخر نشرة")
    ]
    assert versions[0]["title"]["ar"] == alert["title"]["ar"]
    for fmt in ("csv", "xlsx", "pdf"):
        exported = await client.get(f"{URL}/{alert['id']}/revisions/export", params={"format": fmt}, headers=local)
        assert exported.status_code == 200, (fmt, exported.text)

    reader = staff(["operator"], gouvernorat=61)
    items = (await client.get(f"{URL}/{alert['id']}/cap", headers=reader)).json()["items"]
    first, update = (valid(i["xml"]) for i in sorted(items, key=lambda i: i["sent"]))
    assert first["info"][0]["severity"] == "Extreme"
    assert update["msgType"] == "Update" and update["info"][0]["severity"] == "Severe"
    assert first["identifier"] in update["references"]
    async with get_system_sessionmaker()() as s, s.begin():
        purposes = await s.scalars(
            text("SELECT purpose FROM notify.dispatch WHERE message_id = :m ORDER BY purpose"), {"m": alert["id"]}
        )
        assert list(purposes) == ["publish", "update"]
        await s.execute(text("UPDATE notify.dispatch SET status = 'skipped' WHERE message_id = :m"), {"m": alert["id"]})
    # A cancelled alert is no longer updated.
    assert (await client.post(f"{URL}/{alert['id']}/cancel", headers=local)).status_code == 200
    r = await client.post(url, json={**change, "version": updated["version"] + 1}, headers=local)
    assert (r.status_code, r.json()["detail"]) == (409, "not_published")
