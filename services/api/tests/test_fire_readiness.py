# covers: UC-04
"""OS13: the daily fire readiness level of the forest zones (docs/phase-os13/design-os13.md): the level rules, the
history of each point, the proposal of each gouvernorat, its decision, the day's programme, the map layer, the
priority of a fire report, and the administrator who hides or reveals the whole idea."""

from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.reports.domain import Category
from app.modules.reports.live import _route
from app.modules.weather import climate, readiness, readiness_service, service
from app.modules.weather.provider import SimProvider
from app.modules.weather.signals import weather_signal
from tests.weatherhelpers import seed_grid, weather_env

__all__ = ["weather_env"]  # fixtures
Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/fire-readiness"
JENDOUBA = 32
AIN_DRAHAM = "2255"
# Jendouba and its neighbours: a few grid points, enough for the zones of the gouvernorat.
NORTH_WEST = (36.3, 8.2, 37.1, 9.1)


# ---------------------------------------------------------------- the rules (pure)


def test_level_against_the_month_history() -> None:
    pct = {50: 10.0, 75: 18.0, 90: 26.0, 97: 34.0}
    assert readiness.level_of(5.0, pct).level == 1
    assert readiness.level_of(19.0, pct).level == 3
    assert readiness.level_of(40.0, pct).level == 5
    assert readiness.level_of(40.0, pct).rank == 98
    # A low absolute FWI never goes above 2, however unusual for the month.
    low = {50: 2.0, 75: 4.0, 90: 6.0, 97: 8.0}
    got = readiness.level_of(9.0, low)
    assert (got.level, got.why) == (2, "low_cap")
    # Without history: the EFFIS class, one step up.
    assert readiness.level_of(60.0, None).level == 5
    assert readiness.level_of(2.0, None).why == "effis"
    # A zone takes its highest point.
    best = readiness.zone_level([readiness.level_of(5.0, pct), readiness.level_of(30.0, pct)])
    assert best is not None and best.level == 4
    assert readiness.zone_level([]) is None


def test_percentiles_and_season() -> None:
    pct = readiness.percentiles([float(v) for v in range(1, 101)])
    assert pct[50] <= pct[75] <= pct[90] <= pct[97]
    assert readiness.in_season(date(2026, 7, 1), 6, 10)
    assert not readiness.in_season(date(2026, 11, 15), 6, 10)
    # A season over the new year.
    assert readiness.in_season(date(2026, 1, 10), 11, 2)


def test_the_action_table_and_its_programme_lines() -> None:
    settings = readiness.Settings.model_validate(readiness.DEFAULT_SETTINGS)
    actions = settings.model_dump()["actions"]
    lines = readiness.schedule_lines(5, actions, ["عين دراهم", "طبرقة"])
    assert lines and all(line.title.startswith("[تأهب الحرائق 5]") for line in lines)
    assert any("عين دراهم" in line.title for line in lines)
    assert len(readiness.schedule_lines(1, actions, ["x"])) < len(lines)
    assert readiness.schedule_lines(5, actions, ["Aïn Draham"], "fr")[0].title.startswith("[Préparation feux 5]")
    # The table is checked: the five levels, every line.
    with pytest.raises(ValueError):
        readiness.validate_settings({**readiness.DEFAULT_SETTINGS, "season_start_month": 13})
    broken = dict(readiness.DEFAULT_SETTINGS)
    broken["actions"] = {k: v for k, v in broken["actions"].items() if k != "3"}
    with pytest.raises(ValueError):
        readiness.validate_settings(broken)
    assert readiness.clock("06:30") == time(6, 30)


def test_monthly_history_of_the_simulator() -> None:
    daily = climate.simulated_daily_fwi(36.78, 8.81, date(2021, 1, 1), date(2022, 12, 31))
    months = climate.monthly_percentiles(daily)
    assert set(months) == set(range(1, 13))
    july, january = months[7][0], months[1][0]
    assert july[90] > january[90]
    assert months[7][1] == 62


def test_live_route() -> None:
    assert _route("fire_readiness.proposal", {"gouvernorat_code": JENDOUBA}) is not None


# ---------------------------------------------------------------- the proposal and its decision


async def _clear() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM sched.item WHERE suggestion_key LIKE 'readiness:%'"))
        await s.execute(text("UPDATE weather.fire_readiness SET replaces = NULL"))
        await s.execute(text("DELETE FROM weather.fire_readiness"))
        await s.execute(text("DELETE FROM weather.fwi_climate"))


@pytest.fixture
async def readiness_env(weather_env: None, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[datetime]:
    """The north-west grid, its simulated weather and history, and the proposals of today (noon UTC)."""
    await _clear()
    # Every day of the year is in season here, so that the test does not depend on the month it runs.
    monkeypatch.setattr(readiness, "in_season", lambda *_: True)
    await seed_grid(keep=NORTH_WEST)
    sm = get_system_sessionmaker()
    await service.refresh(sm, SimProvider())
    assert await climate.ensure(sm, SimProvider(), limit=50) > 0
    # Noon of today in Tunisia time, the day the proposals and the map count (not the UTC date, a day behind after
    # midnight in Tunisia).
    now = readiness_service.noon_of(readiness_service.local_now(datetime.now(UTC)).date())
    yield now
    await _clear()


async def _ain_draham(session: Any) -> tuple[int, float, float]:
    row = (
        await session.execute(
            text("SELECT id, ST_Y(label) AS lat, ST_X(label) AS lon FROM geo.delegation WHERE ins_code = :c"),
            {"c": AIN_DRAHAM},
        )
    ).one()
    return row.id, row.lat, row.lon


async def test_a_proposal_its_decision_and_the_programme(
    client: httpx.AsyncClient, staff: Staff, readiness_env: datetime
) -> None:
    now = readiness_env
    sm = get_system_sessionmaker()
    counters = await readiness_service.refresh(sm, now, simulated=True)
    assert counters["created"] >= 1
    # A second pass with the same forecast changes nothing.
    again = await readiness_service.refresh(sm, now, simulated=True)
    assert again["created"] == 0 and again["updated"] == 0

    day = readiness_service.local_now(now).date().isoformat()
    room = staff(["operator"], gouvernorat=JENDOUBA)
    r = await client.get(URL, params={"day": day}, headers=room)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["climate_points"] > 0 and body["climate_simulated"] and body["actions_simulated"]
    [proposal] = body["proposals"]
    assert proposal["gouvernorat_code"] == JENDOUBA and proposal["status"] == "pending"
    assert proposal["simulated"] and not proposal["can_decide"]
    assert len(proposal["levels"]) == 3 and all(1 <= v <= 5 for v in proposal["levels"])
    zones = {z["delegation_id"]: z for z in proposal["zones"]}
    async with sm() as s:
        draham, lat, lon = await _ain_draham(s)
    assert draham in zones and zones[draham]["percentiles"] is not None and zones[draham]["history_simulated"]
    # Another gouvernorat's room does not see it.
    other = (await client.get(URL, params={"day": day}, headers=staff(["operator"], gouvernorat=61))).json()
    assert other["proposals"] == []

    pid = proposal["id"]
    decide = f"{URL}/{pid}/decide"
    # An operator does not decide; a room head of another gouvernorat neither.
    assert (await client.post(decide, json={"decision": "accept"}, headers=room)).status_code == 403
    head_other = staff(["ops_manager"], gouvernorat=61)
    assert (await client.post(decide, json={"decision": "accept"}, headers=head_other)).status_code in (403, 404)
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    # An edit needs a reason and known zones.
    r = await client.post(decide, json={"decision": "edit", "levels": {str(draham): 5}}, headers=head)
    assert r.status_code == 422
    r = await client.post(decide, json={"decision": "edit", "levels": {"1": 5}, "reason": "[SIM] سبب"}, headers=head)
    assert r.status_code == 422 and r.json()["detail"] == "unknown_zone"
    # Report 20 (ط2): tomorrow's forecast is level 4 in every zone (the simulated weather may be calm).
    async with sm() as s, s.begin():
        await s.execute(
            text(
                "UPDATE weather.fire_readiness SET zones = (SELECT jsonb_agg(jsonb_set(z, '{levels,1}', '4')) "
                "FROM jsonb_array_elements(zones) z) WHERE id = :id"
            ),
            {"id": pid},
        )
    r = await client.post(
        decide,
        json={"decision": "edit", "levels": {str(draham): 5}, "reason": "[SIM] رياح الشهيلي منتظرة"},
        headers=head,
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["proposal"]["status"] == "edited" and out["proposal"]["decided_levels"] == {str(draham): 5}
    # The activities of level 5 join the day's programme of the gouvernorat as a draft.
    assert out["schedule"] == "added" and out["schedule_items"] > 0
    async with sm() as s:
        titles = (
            await s.scalars(
                text("SELECT title FROM sched.item WHERE suggestion_key LIKE :k AND suggestion_key NOT LIKE :t"),
                {"k": f"readiness:{pid}:%", "t": f"readiness:{pid}:d1:%"},
            )
        ).all()
        # Report 20 (ط2): tomorrow's forecast level prepares tomorrow's programme, as a draft.
        tomorrow = (
            await s.execute(
                text(
                    "SELECT i.on_date, p.status FROM sched.item i JOIN sched.period p ON p.id = i.period_id "
                    "WHERE i.suggestion_key LIKE :t"
                ),
                {"t": f"readiness:{pid}:d1:%"},
            )
        ).all()
    assert len(titles) == out["schedule_items"] and all("[تأهب الحرائق 5]" in t for t in titles)
    assert len(tomorrow) == out["tomorrow_items"] > 0
    next_day = readiness_service.local_now(now).date() + timedelta(days=1)
    assert all(row.on_date == next_day and row.status == "draft" for row in tomorrow)
    # Decided once.
    assert (await client.post(decide, json={"decision": "accept"}, headers=head)).status_code == 409

    # The map layer: today's level of the zone is the decided one.
    r = await client.get(f"{URL}/zones", headers=room)
    assert r.status_code == 200, r.text
    feature = next(f for f in r.json()["features"] if f["properties"]["delegation_id"] == draham)
    assert feature["properties"]["level"] == 5 and feature["properties"]["status"] == "edited"
    r = await client.get(f"{URL}/zones/{draham}", headers=room)
    assert r.status_code == 200, r.text

    # A fire report in the zone gets the decided level in its priority.
    async with sm() as s:
        level = await readiness_service.level_at(s, lat, lon)
        assert level is not None and level["level"] == 5
        signal = await weather_signal(s, Category.FIRE, lat, lon)
    assert signal is not None and signal[0] == 1.0 and signal[1]["source"] == "fire_readiness"


async def test_refused_needs_a_reason(client: httpx.AsyncClient, staff: Staff, readiness_env: datetime) -> None:
    await readiness_service.refresh(get_system_sessionmaker(), readiness_env, simulated=True)
    day = readiness_service.local_now(readiness_env).date().isoformat()
    central = staff(["central_committee"], gouvernorat=None)
    body = (await client.get(URL, params={"day": day, "gouvernorat": JENDOUBA}, headers=central)).json()
    [proposal] = body["proposals"]
    assert proposal["can_decide"]
    decide = f"{URL}/{proposal['id']}/decide"
    assert (await client.post(decide, json={"decision": "refuse"}, headers=central)).status_code == 422
    r = await client.post(decide, json={"decision": "refuse", "reason": "[SIM] تنبؤ غير موثوق"}, headers=central)
    assert r.status_code == 200, r.text
    assert r.json()["schedule"] == "skipped" and r.json()["proposal"]["status"] == "refused"
    # A refused level is not in force.
    async with get_system_sessionmaker()() as s:
        _, lat, lon = await _ain_draham(s)
        assert await readiness_service.level_at(s, lat, lon) is None


async def test_the_administrator_hides_and_reveals_the_idea(
    client: httpx.AsyncClient, staff: Staff, readiness_env: datetime
) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    room = staff(["operator"], gouvernorat=JENDOUBA)
    assert (await client.get(URL, headers=room)).status_code == 200
    r = await client.post(
        "/api/v1/staff/features/rules",
        json={
            "feature_key": "fire_readiness",
            "effect": "hide",
            "target_kind": "everyone",
            "target": "*",
            "reason": "[SIM] حجب الفكرة",
        },
        headers=admin,
    )
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]
    try:
        assert (await client.get(URL, headers=room)).status_code == 403
        assert (await client.get(f"{URL}/zones", headers=room)).status_code == 403
        # Hidden for everyone: nothing is computed.
        assert await readiness_service.hidden_for_everyone()
        counters = await readiness_service.refresh(get_system_sessionmaker(), readiness_env, simulated=True)
        assert counters == {"created": 0, "updated": 0, "reminded": 0}
    finally:
        r = await client.post(
            f"/api/v1/staff/features/rules/{rule_id}/revoke", json={"reason": "[SIM] كشف الفكرة"}, headers=admin
        )
        assert r.status_code == 200, r.text
    assert not await readiness_service.hidden_for_everyone()
    assert (await client.get(URL, headers=room)).status_code == 200
