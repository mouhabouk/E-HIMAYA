"""Actual incident locations, IL1 (additions/33-incident-locations): recorded when the first vehicle presses «وصلت
لمكان الحادث», merged into places of one kind with a repeat counter, proposed to the dangerous addresses, counted and
compared between periods, exported, and in the administrator's hands."""

import random
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.analytics import comparison
from app.modules.features import ideas, registry
from app.modules.incident_sites import domain
from tests.test_buildings import SFAX
from tests.test_crew import Leader, _on_shift, write
from tests.test_features import revoke, rule
from tests.test_operations import new_report

# The days and months of the platform are those of Tunis, not of the machine that runs the tests.
TUNIS = ZoneInfo("Africa/Tunis")

Staff = Any
URL = "/api/v1/staff"
SITES = f"{URL}/analytics/sites"


def _near(lat: float, lon: float, metres: float) -> dict[str, float]:
    return {"lat": lat + metres / 111_320, "lon": lon}


async def _incident(client: httpx.AsyncClient, staff: Staff, place: dict[str, float], category: str) -> str:
    report = await new_report(client, {**place, "accuracy_m": 10.0}, category=category)
    url = f"{URL}/reports/{report['id']}/incident"
    r = await client.post(url, json={"action": "new"}, headers=staff(["operator"]))
    if r.status_code == 409 and r.json().get("detail") == "possible_duplicate":
        r = await client.post(
            url, json={"action": "new", "override_reason": "[SIM] حادث آخر"}, headers=staff(["operator"])
        )
    assert r.status_code == 200, r.text
    return str(r.json()["incident_id"])


async def _vehicle(client: httpx.AsyncClient, staff: Staff, incident_id: str) -> tuple[Leader, str]:
    leader, resource = await _on_shift(client, staff)
    r = await client.post(
        f"{URL}/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "[SIM] التوجه فورا"},
        headers=staff(["operator"], SFAX),
    )
    assert r.status_code == 201, r.text
    return leader, r.json()["id"]


async def _arrive(leader: Leader, assignment_id: str, at: datetime, **fix: Any) -> None:
    path = f"/missions/{assignment_id}"
    stamp = at.isoformat()
    assert (await leader.post(f"{path}/ack", {**write(), "device_at": stamp})).status_code == 200
    r = await leader.post(f"{path}/status", {**write(status="en_route"), "device_at": stamp})
    assert r.status_code == 200, r.text
    r = await leader.post(f"{path}/status", {**write(status="on_scene", **fix), "device_at": stamp})
    assert r.status_code == 200, r.text


async def _site(incident_id: str) -> dict[str, Any] | None:
    async with get_system_sessionmaker()() as s:
        row = (
            await s.execute(
                text(
                    "SELECT source, approximate, accuracy_m, at, ST_Y(location::geometry) AS lat, "
                    "ST_X(location::geometry) AS lon, assignment_id FROM ops.incident_site WHERE incident_id = :i"
                ),
                {"i": uuid.UUID(incident_id)},
            )
        ).one_or_none()
    return dict(row._mapping) if row else None


def test_the_rules_without_the_database() -> None:
    rules = domain.Settings.model_validate(domain.DEFAULT_SETTINGS)
    assert domain.kind_of(rules.kinds, "drowning", "beach").key == "beach_rescue"  # type: ignore[union-attr]
    assert domain.kind_of(rules.kinds, "drowning", "open_sea").key == "sea_rescue"  # type: ignore[union-attr]
    assert domain.kind_of(rules.kinds, "drowning", "well").key == "drowning"  # type: ignore[union-attr]
    assert domain.kind_of(rules.kinds, "sos", None).key == "other"  # type: ignore[union-attr]
    assert domain.located(36.0, 10.0, 12, (36.1, 10.1), 30) == (36.0, 10.0, "gps")
    assert domain.located(36.0, 10.0, 64, (36.1, 10.1), 30) == (36.1, 10.1, "report")
    assert domain.located(None, None, None, (36.1, 10.1), 30) == (36.1, 10.1, "report")
    with pytest.raises(ValueError):
        domain.validate_settings({**domain.DEFAULT_SETTINGS, "kinds": [*domain.DEFAULT_KINDS, domain.DEFAULT_KINDS[0]]})
    bad = {**domain.DEFAULT_KINDS[0], "key": "sea", "classification": "boat"}
    with pytest.raises(ValueError):
        domain.validate_settings({**domain.DEFAULT_SETTINGS, "kinds": [bad]})

    # Two points 30 m apart are one place; a third at 80 m is another; an approximate point joins without moving it.
    t = datetime(2026, 7, 1, tzinfo=UTC)

    def pt(lat: float, approx: bool = False, acc: float = 5) -> domain.Point:
        return domain.Point(
            uuid.uuid4(), t, lat, 10.0, acc, approx, "traffic_accident", None, 61, None, None, None, None
        )

    a, b = pt(36.0), pt(36.0 + 30 / 111_320)
    c = pt(36.0 + 110 / 111_320)
    d = pt(36.0 + 10 / 111_320, approx=True, acc=80)
    places = domain.merge([a, b, c, d], rules)
    assert sorted(p.count for p in places) == [1, 3]
    big = next(p for p in places if p.count == 3)
    assert abs(big.lat - (36.0 + 15 / 111_320)) < 1e-6 and not big.approximate


def test_the_catalogue_and_the_axis_hold_the_board() -> None:
    import app.main  # noqa: F401

    reg = registry.get()
    keys = {"analytics.sites", "analytics.sites_export", "analytics.sites_suggest", "analytics.compare"}
    assert keys <= set(reg.features)
    for method, path in [r for r in reg.routes if "/analytics/sites" in r[1]]:
        chain = [f.key for f in reg.match(method, path)]
        assert chain[0] in keys | {"analytics.compare_export"} and "idea.incident_sites" in chain, (method, path)
    axis = next(i for i in ideas.IDEAS if i.key == "incident_sites")
    assert axis.layers == ("sites",) and "IL1" in axis.codes


async def test_from_the_arrival_to_the_recurring_place(client: httpx.AsyncClient, staff: Staff) -> None:
    base = {"lat": 34.70 + random.random() / 10, "lon": 10.60 + random.random() / 10}
    now = datetime.now(UTC)
    ids = []
    # Three road accidents at the same bend; two vehicles go to the first one.
    first = await _incident(client, staff, base, "traffic_accident")
    lead, a1 = await _vehicle(client, staff, first)
    second, a2 = await _vehicle(client, staff, first)
    await _arrive(lead, a1, now - timedelta(minutes=5), **_near(base["lat"], base["lon"], 4), accuracy_m=6)
    kept = await _site(first)
    assert kept and kept["source"] == "gps" and not kept["approximate"] and str(kept["assignment_id"]) == a1
    # A later vehicle adds nothing; one whose phone arrived earlier but was sent late takes the place.
    await _arrive(second, a2, now - timedelta(minutes=2), **_near(base["lat"], base["lon"], 40), accuracy_m=5)
    assert str((await _site(first))["assignment_id"]) == a1  # type: ignore[index]
    ids.append(first)

    for metres, acc in ((20, 8), (35, 12)):
        incident = await _incident(client, staff, base, "traffic_accident")
        leader, assignment = await _vehicle(client, staff, incident)
        await _arrive(
            leader, assignment, now - timedelta(minutes=1), **_near(base["lat"], base["lon"], metres), accuracy_m=acc
        )
        ids.append(incident)

    # A weak fix keeps the report position, marked approximate.
    weak = await _incident(client, staff, _near(base["lat"], base["lon"], 600), "fire")
    leader, assignment = await _vehicle(client, staff, weak)
    await _arrive(leader, assignment, now, **_near(base["lat"], base["lon"], 900), accuracy_m=64)
    site = await _site(weak)
    assert site and site["source"] == "report" and site["approximate"]
    assert abs(site["lat"] - (base["lat"] + 600 / 111_320)) < 1e-4

    commander = staff(["field_commander"], 61)
    r = await client.get(SITES, params={"gouvernorat": 61, "kind": "road"}, headers=commander)
    assert r.status_code == 200, r.text
    board = r.json()
    mine = [p for p in board["places"] if any(p["key"].endswith(i) for i in ids)]
    assert len(mine) == 1
    [bend] = mine
    assert bend["count"] == 3 and bend["recurring"] and bend["suggest"] and bend["aw_marker_id"] is None
    assert board["rules"]["radius_m"] == 50 and {k["key"] for k in board["kinds"]} >= {"road", "beach_rescue"}

    card = (await client.get(f"{SITES}/places/{bend['key']}", params={"gouvernorat": 61}, headers=commander)).json()
    assert len(card["events"]) == 3 and all(e["accuracy_m"] for e in card["events"])

    # Another gouvernorat's commander reads only their own.
    assert (
        await client.get(SITES, params={"gouvernorat": 61}, headers=staff(["field_commander"], 11))
    ).status_code == 403

    # Proposed to the dangerous addresses: pending there, and never twice.
    body = {"key": bend["key"], "address": "[SIM] منعرج الطريق الجهوية", "gouvernorat": 61}
    r = await client.post(f"{SITES}/suggest", json=body, headers=commander)
    assert r.status_code == 201, r.text
    assert r.json()["status"] == "pending"
    again = await client.post(f"{SITES}/suggest", json=body, headers=commander)
    assert (again.status_code, again.json()["detail"]) == (409, "place_already_marked")
    board = (await client.get(SITES, params={"gouvernorat": 61, "kind": "road"}, headers=commander)).json()
    assert next(p for p in board["places"] if p["key"] == bend["key"])["aw_marker_id"] == r.json()["marker_id"]

    # Exports: the places with their coordinates.
    for fmt, magic in (("pdf", b"%PDF"), ("xlsx", b"PK")):
        r = await client.get(f"{SITES}/export", params={"format": fmt, "gouvernorat": 61}, headers=commander)
        assert r.status_code == 200 and r.content[:4].startswith(magic), (fmt, r.status_code)


async def test_the_count_of_two_or_three_periods(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    # Small counts hidden as everywhere (self-audit item 5); a floor of 1 shows them all for the figures below.
    monkeypatch.setattr(comparison, "min_cell", lambda: 1)
    await _incident(client, staff, {"lat": 34.75, "lon": 10.72}, "traffic_accident")
    today = datetime.now(TUNIS).date()
    periods = [
        f"{today - timedelta(days=400)}..{today - timedelta(days=300)}",
        f"{today - timedelta(days=30)}..{today}",
    ]
    central = staff(["central_committee"], gouvernorat=None)
    r = await client.get(f"{SITES}/compare", params={"period": periods}, headers=central)
    assert r.status_code == 200, r.text
    data = r.json()
    assert len(data["periods"]) == 2 and data["periods"][1]["total"] >= 1
    road = next(k for k in data["kinds"] if k["kind"] == "road")
    assert road["counts"][1] >= 1 and road["share_pct"][1] is not None and road["change_pct"][0] is None
    sfax = next(g for g in data["gouvernorats"] if g["gouvernorat_code"] == 61)
    assert sfax["counts"][1] >= 1 and sfax["name_ar"]
    assert sum(k["counts"][1] for k in data["kinds"]) == data["periods"][1]["total"]

    joined = await client.get(f"{SITES}/compare", params={"period": ",".join(periods)}, headers=central)
    assert joined.status_code == 200 and joined.json()["periods"] == data["periods"]
    four = [*periods, *periods]
    assert (await client.get(f"{SITES}/compare", params={"period": ",".join(four)}, headers=central)).status_code == 422
    assert (await client.get(f"{SITES}/compare", params={"period": four}, headers=central)).status_code == 422
    bad = await client.get(f"{SITES}/compare", params={"period": ["2026-05-03..2024-05-01"]}, headers=central)
    assert bad.status_code == 422
    for fmt in ("pdf", "xlsx"):
        r = await client.get(f"{SITES}/compare/export", params={"period": periods, "format": fmt}, headers=central)
        assert r.status_code == 200, (fmt, r.text[:200])

    # Self-audit item 5: the same rule as the decision window's comparison. Under the floor a count is hidden, and no
    # share or change is computed on it; the exports print "<N".
    monkeypatch.setattr(comparison, "min_cell", lambda: 10**6)
    data = (await client.get(f"{SITES}/compare", params={"period": periods}, headers=central)).json()
    road = next(k for k in data["kinds"] if k["kind"] == "road")
    assert road["counts"][1] is None and road["share_pct"][1] is None and road["change_pct"][1] is None
    assert data["periods"][1]["total"] is None and data["min_cell"] == 10**6
    r = await client.get(f"{SITES}/compare/export", params={"period": periods, "format": "csv"}, headers=central)
    assert r.status_code == 200 and "<1000000" in r.content.decode("utf-8-sig")


async def test_the_administrator_sets_the_rules_and_stops_the_axis(client: httpx.AsyncClient, staff: Staff) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    settings = (await client.get(f"{URL}/settings", headers=admin)).json()
    current = next(s for s in settings["items"] if s["key"] == domain.SETTING)
    assert current["editable"] and current["value"]["radius_m"] == 50
    added = {
        "key": "rail",
        "names": {"ar": "حادث قطار", "fr": "Accident ferroviaire", "en": "Rail accident"},
        "colour": "#7F1D1D",
        "category": "traffic_accident",
        "classification": "rail_accident",
    }
    value = {**current["value"], "kinds": [*current["value"]["kinds"], added]}
    body = {"value": value, "version": current["version"], "reason": "[SIM] نوع جديد"}
    r = await client.put(f"{URL}/settings/{domain.SETTING}", json=body, headers=admin)
    assert r.status_code == 200, r.text
    try:
        kinds = (await client.get(SITES, headers=admin | staff(["central_committee"], gouvernorat=None))).json()[
            "kinds"
        ]
        assert "rail" in {k["key"] for k in kinds}
        commander = staff(["central_committee"], gouvernorat=None)
        r = await client.put(
            f"{URL}/settings/{domain.SETTING}", json={**body, "version": r.json()["version"]}, headers=commander
        )
        assert r.status_code == 403
    finally:
        latest = next(
            s
            for s in (await client.get(f"{URL}/settings", headers=admin)).json()["items"]
            if s["key"] == domain.SETTING
        )
        restore = {"value": current["value"], "version": latest["version"], "reason": "[SIM] رجوع"}
        assert (await client.put(f"{URL}/settings/{domain.SETTING}", json=restore, headers=admin)).status_code == 200

    # Stopped for everyone: the board is refused and nothing new is recorded; back, it all returns.
    r = await rule(client, staff, feature_key="idea.incident_sites", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    stopped = r.json()["id"]
    try:
        commander = staff(["field_commander"], 61)
        assert (await client.get(SITES, headers=commander)).json()["detail"] == "feature_hidden"
        incident = await _incident(client, staff, {"lat": 34.72, "lon": 10.66}, "fire")
        leader, assignment = await _vehicle(client, staff, incident)
        await _arrive(leader, assignment, datetime.now(UTC), lat=34.72, lon=10.66, accuracy_m=5)
        assert await _site(incident) is None
    finally:
        await revoke(client, staff, stopped)
    assert (await client.get(SITES, headers=staff(["field_commander"], 61))).status_code == 200
