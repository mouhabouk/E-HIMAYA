# covers: UC-04
"""OS23: the extra forecasting sources (docs/phase-os23/design-os23.md): the SPI drought index from the rain archive,
the GloFAS river discharge forecast at the river points, their place in the flood advisory and the fire readiness
level, the screens that read them, and the administrator who hides or reveals the whole idea."""

from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime, timedelta

import httpx
import pytest
from sqlalchemy import text

from app.core.config import get_settings
from app.core.db import get_system_sessionmaker
from app.modules.forecast import sources, sources_config, sources_service
from tests.weatherhelpers import seed_grid, weather_env

__all__ = ["weather_env"]  # fixtures
Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/forecast-sources"
JENDOUBA = 32
NORTH_WEST = (36.3, 8.2, 37.1, 9.1)


# ---------------------------------------------------------------- SPI (pure)


def test_gamma_and_normal_helpers() -> None:
    # P(X <= x) of a gamma of shape 1 is 1 - exp(-x).
    assert sources.gammainc(1.0, 2.0) == pytest.approx(1 - 2.718281828**-2, abs=1e-6)
    assert sources.gammainc(3.0, 30.0) == pytest.approx(1.0, abs=1e-6)
    assert sources.norm_ppf(0.5) == pytest.approx(0.0, abs=1e-9)
    assert sources.norm_ppf(0.975) == pytest.approx(1.959964, abs=1e-5)
    assert sources.norm_ppf(0.001) == pytest.approx(-3.090232, abs=1e-5)


def test_spi_against_its_history() -> None:
    history = [80.0, 95.0, 110.0, 120.0, 100.0, 90.0, 105.0, 130.0, 70.0, 115.0, 98.0, 102.0]
    assert sources.spi(history[:9], 100.0) is None  # fewer than ten years
    mid = sources.spi(history, 102.0)
    assert mid is not None and abs(mid) < 0.3
    dry = sources.spi(history, 30.0)
    wet = sources.spi(history, 200.0)
    assert dry is not None and dry <= -2.0
    assert wet is not None and wet >= 2.0
    # Never past the limits of the standard, even for a month without rain.
    zero = sources.spi(history, 0.0)
    assert zero is not None and zero >= -sources.SPI_LIMIT
    assert sources.spi_class(-2.1) == "extreme_dry"
    assert sources.spi_class(-1.5) == "severe_dry"
    assert sources.spi_class(-1.0) == "moderate_dry"
    assert sources.spi_class(0.4) == "normal"
    assert sources.spi_class(1.7) == "severe_wet"


def test_spi_of_a_monthly_series() -> None:
    assert sources.months_back(2026, 2, 3) == [(2026, 2), (2026, 1), (2025, 12)]
    monthly = {(y, m): 30.0 + (y % 7) * 3 for y in range(1990, 2027) for m in range(1, 13)}
    monthly[(2026, 10)] = monthly[(2026, 9)] = monthly[(2026, 8)] = 1.0
    value, rain, normal = sources.spi_of_series(monthly, 2026, 10, 3, 1996, 2025)
    assert value is not None and value < -2
    assert rain == 3.0
    assert normal is not None and normal > 90
    # A missing month: no index rather than a wrong one.
    del monthly[(2026, 9)]
    assert sources.spi_of_series(monthly, 2026, 10, 3, 1996, 2025) == (None, None, None)


# ---------------------------------------------------------------- GloFAS (pure)


def test_gumbel_thresholds_and_annual_maxima() -> None:
    maxima = [200.0, 350.0, 280.0, 500.0, 260.0, 310.0, 900.0, 240.0, 330.0, 410.0, 290.0, 370.0]
    th = sources.gumbel_thresholds(maxima)
    assert th is not None and 0 < th[2] < th[5] < th[20]
    assert sources.gumbel_thresholds(maxima[:5]) is None
    assert sources.gumbel_thresholds([100.0] * 12) is None
    start = date(2020, 1, 1)
    daily = [(start + timedelta(days=i), float(i % 400)) for i in range(366 + 365 + 30)]
    assert sources.annual_maxima(daily) == [365.0, 399.0]  # the last, partial year is left out


def test_day_stats_and_river_level() -> None:
    th = {2: 100.0, 5: 200.0, 20: 400.0}
    calm = sources.day_stats([10.0, 20.0, 30.0, 40.0], th)
    assert (calm.min, calm.median, calm.max) == (10.0, 25.0, 40.0)
    assert calm.exceed == {2: 0.0, 5: 0.0, 20: 0.0}
    wave = sources.day_stats([50.0, 150.0, 250.0, 450.0, 500.0, 120.0, 90.0, 410.0, 230.0, 300.0], th)
    assert wave.exceed[20] == 0.3 and wave.exceed[2] == 0.8
    out = sources.river_level([calm, calm, wave], probability=0.3, horizon_days=10)
    assert (out.level, out.day, out.return_period, out.probability) == ("high", 2, 20, 0.3)
    # Beyond the horizon, the wave does not count.
    assert sources.river_level([calm, calm, wave], 0.3, 2).level == "minimal"
    # A higher share asked: the 20-year threshold is not enough, the 5-year one is.
    assert sources.river_level([wave], 0.5, 10).level == "moderate"


def test_combined_flood_level_and_drought_readiness() -> None:
    assert sources.combined_flood_level("low", "high") == ("high", "river")
    assert sources.combined_flood_level("high", "moderate") == ("high", "rain")
    assert sources.combined_flood_level("moderate", None) == ("moderate", "rain")
    assert sources.readiness_with_drought(3, -1.8, -1.5, 2) == (4, True)
    assert sources.readiness_with_drought(5, -2.5, -1.5, 2) == (5, False)
    assert sources.readiness_with_drought(1, -2.5, -1.5, 2) == (1, False)
    assert sources.readiness_with_drought(3, -1.2, -1.5, 2) == (3, False)
    assert sources.readiness_with_drought(3, None, -1.5, 2) == (3, False)


def test_settings_validation() -> None:
    assert sources_config.validate_settings(sources_config.DEFAULT_SETTINGS)["spi_scales"] == [1, 3, 6]
    with pytest.raises(ValueError):
        sources_config.Settings.model_validate({**sources_config.DEFAULT_SETTINGS, "spi_scales": [1, 6]})
    with pytest.raises(ValueError):
        sources_config.Settings.model_validate({**sources_config.DEFAULT_SETTINGS, "probability": 0.95})


def test_the_open_meteo_key_moves_to_the_customer_host() -> None:
    from app.modules.forecast import glofas

    params = {"latitude": "36.6"}
    assert glofas.with_key("https://flood-api.open-meteo.com", params, None) == (
        "https://flood-api.open-meteo.com",
        params,
    )
    assert glofas.with_key("https://archive-api.open-meteo.com", params, "k") == (
        "https://customer-archive-api.open-meteo.com",
        {"latitude": "36.6", "apikey": "k"},
    )
    # A self-hosted server keeps its address.
    assert glofas.with_key("http://openmeteo.local:8080", params, "k")[0] == "http://openmeteo.local:8080"


async def test_the_open_meteo_key_test() -> None:
    import httpx as hx

    from app.modules.forecast import glofas

    def answer(request: hx.Request) -> hx.Response:
        assert request.url.host.startswith("customer-")
        if request.url.params.get("apikey") == "good":
            return hx.Response(200, json={"daily": {}})
        return hx.Response(400, json={"reason": "API key invalid"})

    transport = hx.MockTransport(answer)
    assert await glofas.test_open_meteo("good", transport) == (True, "ok")
    assert await glofas.test_open_meteo("bad", transport) == (False, "token_refused")


def test_the_simulator_is_stable() -> None:
    assert sources.simulated_month_mm(36.5, 8.8, 2000, 1) == sources.simulated_month_mm(36.5, 8.8, 2000, 1)
    ens = sources.simulated_ensemble("medjerda", 300.0, date(2026, 11, 17), days=12, members=51)
    assert len(ens) == 12 and all(len(d) == 51 and min(d) > 0 for d in ens)


# ---------------------------------------------------------------- the loop and the screens (database)


async def _clear() -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM weather.river_forecast"))
        await s.execute(text("DELETE FROM weather.spi"))
        await s.execute(text("DELETE FROM weather.rain_month"))
        await s.execute(text("DELETE FROM weather.source_key"))
        await s.execute(
            text("UPDATE weather.river_point SET enabled = true, next_fetch_at = now() - interval '1 hour'")
        )


@pytest.fixture
async def sources_env(weather_env: None, monkeypatch: pytest.MonkeyPatch) -> AsyncIterator[datetime]:
    """The north-west grid, every point of it in one SPI cycle, and one simulated refresh of both sources."""
    settings = get_settings()
    monkeypatch.setattr(settings, "spi_points_per_cycle", 500)
    await _clear()
    await seed_grid(keep=NORTH_WEST)
    now = datetime.now(UTC)
    out = await sources_service.refresh(get_system_sessionmaker(), simulated=True, now=now)
    assert out["rivers"]["fetched"] == 14, out
    assert out["spi"]["computed"] > 0, out
    yield now
    await _clear()


async def test_rivers_and_spi_are_read_with_their_sim_mark(
    client: httpx.AsyncClient, staff: Staff, sources_env: datetime
) -> None:
    room = staff(["operator"], gouvernorat=JENDOUBA)
    r = await client.get(f"{URL}/rivers", headers=room)
    assert r.status_code == 200, r.text
    body = r.json()
    assert body["simulated"] is True and len(body["items"]) == 14
    assert "Copernicus" in body["attribution"]
    first = body["items"][0]
    assert first["outlook"]["simulated"] is True and first["thresholds"]
    r = await client.get(f"{URL}/rivers/{first['id']}", headers=room)
    assert r.status_code == 200, r.text
    detail = r.json()
    assert len(detail["days"]) >= 10 and detail["members"] == 51
    r = await client.get(f"{URL}/spi", params={"scale": 3}, headers=room)
    assert r.status_code == 200, r.text
    spi = r.json()
    assert spi["simulated"] is True and spi["cells"]
    assert all(-3.09 <= c["value"] <= 3.09 for c in spi["cells"])
    assert (await client.get(f"{URL}/spi", params={"scale": 2}, headers=room)).status_code == 422
    # A second cycle the same day fetches nothing: the points are not due.
    again = await sources_service.refresh(get_system_sessionmaker(), simulated=True, now=sources_env)
    assert again["rivers"]["fetched"] == 0


async def test_points_and_key_belong_to_the_administrator(
    client: httpx.AsyncClient, staff: Staff, sources_env: datetime
) -> None:
    room = staff(["ops_manager"], gouvernorat=JENDOUBA)
    admin = staff(["sysadmin"], gouvernorat=None)
    items = (await client.get(f"{URL}/rivers", headers=admin)).json()["items"]
    pid = items[0]["id"]
    assert (await client.patch(f"{URL}/rivers/{pid}", json={"enabled": False}, headers=room)).status_code == 403
    r = await client.patch(f"{URL}/rivers/{pid}", json={"enabled": False}, headers=admin)
    assert r.status_code == 200 and r.json()["enabled"] is False
    assert (await client.get(f"{URL}/key/ewds", headers=room)).status_code == 403
    assert (await client.get(f"{URL}/key/other", headers=admin)).status_code == 422
    r = await client.get(f"{URL}/key/open_meteo", headers=admin)
    assert r.status_code == 200 and r.json()["has_key"] is False
    r = await client.put(f"{URL}/key/ewds", json={"api_key": "sim-0123456789abcdef"}, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["has_key"] is True and "0123456789abcdef" not in (r.json()["key_hint"] or "")
    # The key is stored encrypted, never in clear.
    async with get_system_sessionmaker()() as s:
        raw = (await s.execute(text("SELECT encode(api_key, 'escape') FROM weather.source_key"))).scalar_one()
    assert "0123456789abcdef" not in raw
    # The Open-Meteo key entered by the administrator goes before the environment's.
    r = await client.put(f"{URL}/key/open_meteo", json={"api_key": "sim-om-key-0001"}, headers=admin)
    assert r.status_code == 200 and r.json()["key_hint"] == "••••0001"
    assert await sources_service.open_meteo_key(get_system_sessionmaker()) == "sim-om-key-0001"


async def test_a_river_point_added_then_archived(
    client: httpx.AsyncClient, staff: Staff, sources_env: datetime
) -> None:
    room = staff(["ops_manager"], gouvernorat=JENDOUBA)
    admin = staff(["sysadmin"], gouvernorat=None)
    body = {
        "key": "sim_test_point",
        "name": {"ar": "نقطة تجربة", "fr": "Point d'essai", "en": "Test point"},
        "river": {"ar": "وادي تجربة", "fr": "Oued d'essai", "en": "Test river"},
        "lat": 36.5,
        "lon": 8.8,
    }
    try:
        assert (await client.post(f"{URL}/rivers", json=body, headers=room)).status_code == 403
        r = await client.post(f"{URL}/rivers", json=body, headers=admin)
        assert r.status_code == 201, r.text
        pid = r.json()["id"]
        assert (await client.post(f"{URL}/rivers/{pid}/archive", headers=room)).status_code == 403
        r = await client.post(f"{URL}/rivers/{pid}/archive", headers=admin)
        assert r.status_code == 200 and r.json()["enabled"] is False and r.json()["archived_at"]
        listed = (await client.get(f"{URL}/rivers", headers=admin)).json()["items"]
        assert pid not in {p["id"] for p in listed} and len(listed) == 14
        archived = (await client.get(f"{URL}/rivers", params={"archived": True}, headers=admin)).json()["items"]
        assert [p["id"] for p in archived] == [pid]
        # Closed: it cannot be followed again.
        r = await client.patch(f"{URL}/rivers/{pid}", json={"enabled": True}, headers=admin)
        assert r.status_code == 409 and r.json()["detail"] == "closed_record"
    finally:
        async with get_system_sessionmaker()() as s, s.begin():
            await s.execute(text("DELETE FROM weather.river_point WHERE key = 'sim_test_point'"))


async def test_the_administrator_hides_and_reveals_the_idea(
    client: httpx.AsyncClient, staff: Staff, sources_env: datetime
) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    room = staff(["operator"], gouvernorat=JENDOUBA)
    r = await client.post(
        "/api/v1/staff/features/rules",
        json={
            "feature_key": "forecast_sources",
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
        assert (await client.get(f"{URL}/rivers", headers=room)).status_code == 403
        assert (await client.get(f"{URL}/spi", headers=room)).status_code == 403
        # Hidden for everyone: the loop fetches nothing, and the stored data stays.
        assert await sources_service.hidden_for_everyone()
        assert await sources_service.refresh(get_system_sessionmaker(), simulated=True) == {}
        async with get_system_sessionmaker()() as s:
            assert (await s.execute(text("SELECT count(*) FROM weather.river_forecast"))).scalar_one() > 0
    finally:
        r = await client.post(
            f"/api/v1/staff/features/rules/{rule_id}/revoke", json={"reason": "[SIM] كشف الفكرة"}, headers=admin
        )
        assert r.status_code == 200, r.text
    assert (await client.get(f"{URL}/rivers", headers=room)).status_code == 200
