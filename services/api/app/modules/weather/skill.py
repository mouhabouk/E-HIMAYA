"""The skill of the forecast and of its suggestions (report 20, ط3 and ط4).

ط3: each refresh keeps what the forecast gave for the coming days (the highest value per gouvernorat, metric and day)
in ``weather.forecast_issue``, one row per issue day, so the next refresh no longer overwrites it; the hours observed
feed ``weather.observed_day``. The monthly report compares them against each gouvernorat's own threshold (its rule):
probability of detection, false alarm ratio and how many days ahead the hazard was first forecast.

ط4: each suggestion of the month with what happened after it (incidents of its hazard in its gouvernorats, during its
window and the six hours after), and each weather incident with whether a suggestion came before it and how long before.
"""

from collections import defaultdict
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import delete, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.modules.ops.models import Incident
from app.modules.weather.models import AlertSuggestion, ForecastIssue, ObservedDay

TUNIS = ZoneInfo("Africa/Tunis")
KEEP_DAYS = 400
# What happened after a suggestion: its window and these hours after it.
AFTER = timedelta(hours=6)
# The incidents each metric of a suggestion is about (wind has no category of its own: not measured here).
CATEGORIES: dict[str, tuple[str, ...]] = {
    "fire_danger": ("fire",),
    "rain_24h": ("flood", "landslide"),
    "rain_1h": ("flood", "landslide"),
    "wind_gust": (),
}

_VALUES = """
    CROSS JOIN LATERAL (VALUES
        ('fire_danger', CASE o.fire_danger WHEN 'low' THEN 0 WHEN 'moderate' THEN 1 WHEN 'high' THEN 2
                         WHEN 'very_high' THEN 3 WHEN 'extreme' THEN 4 END::real),
        ('wind_gust', o.wind_gust_kmh),
        ('rain_24h', o.precipitation_24h_mm),
        ('rain_1h', o.precipitation_mm)
    ) AS m(metric, v)
"""
_FORECAST = f"""
INSERT INTO weather.forecast_issue (gouvernorat_code, metric, valid_day, issued_on, value, issued_at, simulated)
SELECT g.gouvernorat_code, m.metric, (o.at AT TIME ZONE 'Africa/Tunis')::date, :today, max(m.v), :now,
       bool_or(g.simulated)
FROM weather.observation o JOIN weather.grid_point g ON g.id = o.point_id
{_VALUES}
WHERE o.forecast AND o.at > :now AND g.gouvernorat_code IS NOT NULL AND m.v IS NOT NULL
GROUP BY 1, 2, 3
ON CONFLICT (gouvernorat_code, metric, valid_day, issued_on)
DO UPDATE SET value = excluded.value, issued_at = excluded.issued_at, simulated = excluded.simulated
"""  # noqa: S608 (constant SQL fragments, values are bound)
_OBSERVED = f"""
INSERT INTO weather.observed_day (gouvernorat_code, metric, day, value, updated_at, simulated)
SELECT g.gouvernorat_code, m.metric, (o.at AT TIME ZONE 'Africa/Tunis')::date, max(m.v), :now, bool_or(g.simulated)
FROM weather.observation o JOIN weather.grid_point g ON g.id = o.point_id
{_VALUES}
WHERE NOT o.forecast AND o.at <= :now AND g.gouvernorat_code IS NOT NULL AND m.v IS NOT NULL
GROUP BY 1, 2, 3
ON CONFLICT (gouvernorat_code, metric, day)
DO UPDATE SET value = GREATEST(weather.observed_day.value, excluded.value), updated_at = excluded.updated_at,
              simulated = excluded.simulated
"""  # noqa: S608 (constant SQL fragments, values are bound)


def local_day(at: datetime) -> date:
    return at.astimezone(TUNIS).date()


async def record(session: AsyncSession, now: datetime) -> None:
    """Keep this refresh's forecast for the coming days and the hours observed (caller's transaction)."""
    today = local_day(now)
    await session.execute(text(_FORECAST), {"now": now, "today": today})
    await session.execute(text(_OBSERVED), {"now": now})
    oldest = today - timedelta(days=KEEP_DAYS)
    await session.execute(delete(ForecastIssue).where(ForecastIssue.valid_day < oldest))
    await session.execute(delete(ObservedDay).where(ObservedDay.day < oldest))


@dataclass
class Score:
    gouvernorat_code: int
    metric: str
    threshold: float
    days: int = 0
    hits: int = 0
    misses: int = 0
    false_alarms: int = 0
    leads: list[int] = field(default_factory=list)
    simulated: bool = False

    @property
    def pod(self) -> float | None:
        seen = self.hits + self.misses
        return round(self.hits / seen, 3) if seen else None

    @property
    def far(self) -> float | None:
        said = self.hits + self.false_alarms
        return round(self.false_alarms / said, 3) if said else None

    @property
    def lead_days(self) -> float | None:
        return round(sum(self.leads) / len(self.leads), 2) if self.leads else None


def month_bounds(month: date) -> tuple[date, date]:
    first = month.replace(day=1)
    nxt = (first + timedelta(days=32)).replace(day=1)
    return first, nxt


def _scope(codes: Any, gouvernorat: int | None) -> Any:
    return True if gouvernorat is None else codes == gouvernorat


async def scores(
    session: AsyncSession, month: date, thresholds: dict[int, dict[str, float]], gouvernorat: int | None
) -> list[Score]:
    """ط3: per gouvernorat and metric, the forecast issued before each day against what was observed that day."""
    first, nxt = month_bounds(month)
    observed = (
        await session.execute(
            select(ObservedDay).where(
                ObservedDay.day >= first, ObservedDay.day < nxt, _scope(ObservedDay.gouvernorat_code, gouvernorat)
            )
        )
    ).scalars()
    issues: dict[tuple[int, str, date], list[ForecastIssue]] = defaultdict(list)
    for f in (
        await session.execute(
            select(ForecastIssue).where(
                ForecastIssue.valid_day >= first,
                ForecastIssue.valid_day < nxt,
                ForecastIssue.issued_on < ForecastIssue.valid_day,
                _scope(ForecastIssue.gouvernorat_code, gouvernorat),
            )
        )
    ).scalars():
        issues[(f.gouvernorat_code, f.metric, f.valid_day)].append(f)
    out: dict[tuple[int, str], Score] = {}
    for o in observed:
        threshold = thresholds.get(o.gouvernorat_code, {}).get(o.metric)
        ahead = issues.get((o.gouvernorat_code, o.metric, o.day))
        if threshold is None or not ahead:
            continue  # no rule to judge by, or nothing forecast ahead of that day
        s = out.setdefault((o.gouvernorat_code, o.metric), Score(o.gouvernorat_code, o.metric, threshold))
        s.days += 1
        s.simulated = s.simulated or o.simulated or any(f.simulated for f in ahead)
        warned = [f for f in ahead if f.value >= threshold]
        happened = o.value >= threshold
        if happened and warned:
            s.hits += 1
            s.leads.append((o.day - min(f.issued_on for f in warned)).days)
        elif happened:
            s.misses += 1
        elif warned:
            s.false_alarms += 1
    return sorted(out.values(), key=lambda s: (s.gouvernorat_code, s.metric))


@dataclass
class SuggestionOutcome:
    suggestion: AlertSuggestion
    incidents: int
    first_after_h: float | None


@dataclass
class IncidentCover:
    incident_id: str
    category: str
    gouvernorat_code: int | None
    opened_at: datetime
    warned: bool
    lead_h: float | None


def _hours(delta: timedelta) -> float:
    return round(delta.total_seconds() / 3600, 1)


async def outcomes(
    session: AsyncSession, month: date, gouvernorat: int | None
) -> tuple[list[SuggestionOutcome], list[IncidentCover]]:
    """ط4: what happened after each suggestion of the month, and whether each weather incident was warned of."""
    first, nxt = month_bounds(month)
    start = datetime.combine(first, datetime.min.time(), TUNIS).astimezone(UTC)
    end = datetime.combine(nxt, datetime.min.time(), TUNIS).astimezone(UTC)
    weather_categories = sorted({c for cats in CATEGORIES.values() for c in cats})
    async with as_system(session):
        suggestions = list(
            await session.scalars(
                select(AlertSuggestion).where(
                    AlertSuggestion.valid_until >= start - AFTER,
                    AlertSuggestion.created_at < end,
                )
            )
        )
        incidents = list(
            await session.scalars(
                select(Incident).where(
                    Incident.category.in_(weather_categories),
                    Incident.opened_at >= start - timedelta(days=3),
                    Incident.opened_at < end + AFTER,
                    Incident.merged_into.is_(None),
                )
            )
        )
    if gouvernorat is not None:
        suggestions = [s for s in suggestions if gouvernorat in s.gouvernorat_codes]
        incidents = [i for i in incidents if i.gouvernorat_code == gouvernorat]

    def concerns(s: AlertSuggestion, i: Incident) -> bool:
        return (
            i.category in CATEGORIES.get(s.metric, ())
            and i.gouvernorat_code in s.gouvernorat_codes
            and s.created_at <= i.opened_at <= s.valid_until + AFTER
        )

    result: list[SuggestionOutcome] = []
    for s in sorted(suggestions, key=lambda s: s.created_at):
        if not (start <= s.created_at < end):
            continue
        after = sorted(i.opened_at for i in incidents if concerns(s, i))
        result.append(SuggestionOutcome(s, len(after), _hours(after[0] - s.created_at) if after else None))
    covers: list[IncidentCover] = []
    for i in sorted(incidents, key=lambda i: i.opened_at):
        if not (start <= i.opened_at < end):
            continue
        before = [s for s in suggestions if concerns(s, i)]
        lead = _hours(i.opened_at - min(s.created_at for s in before)) if before else None
        covers.append(IncidentCover(str(i.id), i.category, i.gouvernorat_code, i.opened_at, bool(before), lead))
    return result, covers
