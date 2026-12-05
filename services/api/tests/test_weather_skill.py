# covers: report 20 (ط3, ط4)
"""The forecasts issued are kept, compared with what was observed, and each suggestion with what followed it."""

import random
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, timedelta

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ops.models import Incident
from app.modules.weather import service, skill
from app.modules.weather.models import AlertSuggestion, ForecastIssue, GridPoint, Observation, ObservedDay

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/weather/skill"
SFAX = 61


async def test_each_refresh_keeps_its_forecast_and_the_days_observed(session: AsyncSession) -> None:
    now = datetime.now(UTC).replace(minute=0, second=0, microsecond=0)
    pid = random.randint(5_000_000, 9_000_000)
    lat, lon = 34.74, 10.76
    session.add(
        GridPoint(
            id=pid, lat=lat, lon=lon, location=f"SRID=4326;POINT({lon} {lat})", gouvernorat_code=SFAX, simulated=True
        )
    )
    await session.flush()
    ahead = now + timedelta(hours=30)
    session.add_all(
        [
            Observation(point_id=pid, at=ahead, wind_gust_kmh=999.0, forecast=True),
            Observation(point_id=pid, at=now - timedelta(hours=2), wind_gust_kmh=888.0, forecast=False),
        ]
    )
    await session.flush()
    await skill.record(session, now)
    issued = await session.get(ForecastIssue, (SFAX, "wind_gust", skill.local_day(ahead), skill.local_day(now)))
    assert issued is not None and issued.value >= 999 and issued.simulated
    seen = await session.get(ObservedDay, (SFAX, "wind_gust", skill.local_day(now - timedelta(hours=2))))
    assert seen is not None and seen.value >= 888
    # The next refresh forecasts less for the same hour: what was issued that day is its latest issue, kept apart from
    # what an earlier day had issued.
    await session.execute(
        Observation.__table__.update()
        .where(Observation.point_id == pid, Observation.at == ahead)
        .values(wind_gust_kmh=10.0)
    )
    await skill.record(session, now + timedelta(hours=1))
    rows = (
        await session.scalars(
            select(ForecastIssue).where(
                ForecastIssue.gouvernorat_code == SFAX,
                ForecastIssue.metric == "wind_gust",
                ForecastIssue.valid_day == skill.local_day(ahead),
            )
        )
    ).all()
    assert rows and all(r.issued_on <= r.valid_day for r in rows)


async def test_the_monthly_skill_and_what_followed_each_suggestion(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    rules = await service.effective_rules(session)
    threshold = rules[SFAX]["wind_gust"].threshold
    fire_rank = rules[SFAX]["fire_danger"].threshold
    year = random.randint(2040, 2090)
    month = f"{year}-03"
    d = [date(year, 3, n) for n in (10, 11, 12, 13)]
    over, under = threshold + 20, max(threshold - 20, 0)
    # Day 1: forecast two days ahead and seen (hit, lead 2); day 2: seen, not forecast (miss);
    # day 3: forecast, not seen (false alarm); day 4: neither (correct quiet day).
    session.add_all(
        [
            ForecastIssue(
                gouvernorat_code=SFAX,
                metric="wind_gust",
                valid_day=d[0],
                issued_on=d[0] - timedelta(days=2),
                value=over,
            ),
            ForecastIssue(
                gouvernorat_code=SFAX,
                metric="wind_gust",
                valid_day=d[0],
                issued_on=d[0] - timedelta(days=1),
                value=over,
            ),
            ForecastIssue(gouvernorat_code=SFAX, metric="wind_gust", valid_day=d[1], issued_on=d[0], value=under),
            ForecastIssue(gouvernorat_code=SFAX, metric="wind_gust", valid_day=d[2], issued_on=d[1], value=over),
            ForecastIssue(gouvernorat_code=SFAX, metric="wind_gust", valid_day=d[3], issued_on=d[2], value=under),
            ObservedDay(gouvernorat_code=SFAX, metric="wind_gust", day=d[0], value=over),
            ObservedDay(gouvernorat_code=SFAX, metric="wind_gust", day=d[1], value=over),
            ObservedDay(gouvernorat_code=SFAX, metric="wind_gust", day=d[2], value=under),
            ObservedDay(gouvernorat_code=SFAX, metric="wind_gust", day=d[3], value=under),
        ]
    )
    # A fire danger suggestion followed by a fire 5 hours later; a fire without any suggestion before it.
    created = datetime(year, 3, 20, 9, tzinfo=UTC)
    suggestion = AlertSuggestion(
        id=uuid.uuid4(),
        metric="fire_danger",
        gouvernorat_codes=[SFAX],
        hazard="forest_fire",
        severity="high",
        title={"ar": "خطر حرائق [SIM]"},
        body={"ar": "[SIM]"},
        evidence={"max_value": fire_rank},
        valid_from=created,
        valid_until=created + timedelta(hours=12),
        simulated=True,
        created_at=created,
    )
    warned = Incident(category="fire", gouvernorat_code=SFAX, opened_at=created + timedelta(hours=5))
    unwarned = Incident(category="flood", gouvernorat_code=SFAX, opened_at=datetime(year, 3, 25, 9, tzinfo=UTC))
    session.add_all([suggestion, warned, unwarned])
    await session.commit()

    r = await client.get(URL, params={"month": month}, headers=staff(["ops_manager"], gouvernorat=SFAX))
    assert r.status_code == 200, r.text
    out = r.json()
    score = next(s for s in out["scores"] if s["gouvernorat_code"] == SFAX and s["metric"] == "wind_gust")
    assert (score["days"], score["hits"], score["misses"], score["false_alarms"]) == (4, 1, 1, 1)
    assert score["pod"] == 0.5 and score["far"] == 0.5 and score["lead_days"] == 2
    mine = next(s for s in out["suggestions"] if s["id"] == str(suggestion.id))
    assert mine["incidents"] == 1 and mine["first_after_h"] == 5 and mine["measured"]
    covers = {c["incident_id"]: c for c in out["incidents"]}
    assert covers[str(warned.id)]["warned"] and covers[str(warned.id)]["lead_h"] == 5
    assert not covers[str(unwarned.id)]["warned"]
    # Another gouvernorat's room reads its own month only.
    other = (await client.get(URL, params={"month": month}, headers=staff(["ops_manager"], gouvernorat=23))).json()
    assert all(s["gouvernorat_code"] == 23 for s in other["scores"]) and not other["incidents"]
    assert (await client.get(URL, params={"month": "2031-13"}, headers=staff(["ops_manager"]))).status_code == 422
    # The export rule: the three sheets in CSV, Excel and PDF.
    headers = staff(["ops_manager"], gouvernorat=SFAX)
    csv = await client.get(f"{URL}/export", params={"month": month, "format": "csv"}, headers=headers)
    assert csv.status_code == 200 and "نجاعة التنبؤ" in csv.text and "هبات الرياح" in csv.text
    for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF-")):
        r = await client.get(f"{URL}/export", params={"month": month, "format": fmt}, headers=headers)
        assert r.status_code == 200 and r.content.startswith(magic)
