"""Weather grid, hourly values, alert rules and suggested alerts (migration 0012)."""

import uuid
from datetime import date, datetime
from typing import Any

from geoalchemy2 import Geography
from sqlalchemy import Boolean, Date, DateTime, Float, ForeignKey, Integer, SmallInteger, Text, func
from sqlalchemy.dialects.postgresql import ARRAY, JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.core.crypto import EncryptedText
from app.core.db import Base

SOURCE_KEY_CONTEXT = "weather.source_key.api_key"


class GridPoint(Base):
    __tablename__ = "grid_point"
    __table_args__ = {"schema": "weather"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    codes: Mapped[dict[str, float] | None] = mapped_column(JSONB)
    codes_date: Mapped[date | None] = mapped_column(Date)
    fetched_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    next_fetch_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    source: Mapped[str | None] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Observation(Base):
    __tablename__ = "observation"
    __table_args__ = {"schema": "weather"}

    point_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("weather.grid_point.id", ondelete="CASCADE"), primary_key=True
    )
    at: Mapped[datetime] = mapped_column(DateTime(timezone=True), primary_key=True)
    temperature_c: Mapped[float | None] = mapped_column(Float(precision=24))
    relative_humidity_pct: Mapped[float | None] = mapped_column(Float(precision=24))
    wind_speed_kmh: Mapped[float | None] = mapped_column(Float(precision=24))
    wind_gust_kmh: Mapped[float | None] = mapped_column(Float(precision=24))
    wind_direction_deg: Mapped[float | None] = mapped_column(Float(precision=24))
    precipitation_mm: Mapped[float | None] = mapped_column(Float(precision=24))
    precipitation_24h_mm: Mapped[float | None] = mapped_column(Float(precision=24))
    weather_code: Mapped[int | None] = mapped_column(SmallInteger)
    ffmc: Mapped[float | None] = mapped_column(Float(precision=24))
    dmc: Mapped[float | None] = mapped_column(Float(precision=24))
    dc: Mapped[float | None] = mapped_column(Float(precision=24))
    isi: Mapped[float | None] = mapped_column(Float(precision=24))
    bui: Mapped[float | None] = mapped_column(Float(precision=24))
    fwi: Mapped[float | None] = mapped_column(Float(precision=24))
    fire_danger: Mapped[str | None] = mapped_column(Text)
    heavy_rain: Mapped[str] = mapped_column(Text, server_default="none")
    forecast: Mapped[bool] = mapped_column(Boolean, server_default="true")


class Rule(Base):
    __tablename__ = "rule"
    __table_args__ = {"schema": "weather"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    metric: Mapped[str] = mapped_column(Text)
    threshold: Mapped[float] = mapped_column(Float(precision=24))
    severity: Mapped[str] = mapped_column(Text)
    enabled: Mapped[bool] = mapped_column(Boolean, server_default="true")
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class AlertSuggestion(Base):
    __tablename__ = "alert_suggestion"
    __table_args__ = {"schema": "weather"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    metric: Mapped[str] = mapped_column(Text)
    gouvernorat_codes: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    category: Mapped[str] = mapped_column(Text, server_default="weather")
    hazard: Mapped[str] = mapped_column(Text)
    severity: Mapped[str] = mapped_column(Text)
    title: Mapped[dict[str, str]] = mapped_column(JSONB)
    body: Mapped[dict[str, str]] = mapped_column(JSONB)
    evidence: Mapped[dict[str, Any]] = mapped_column(JSONB, server_default="{}")
    valid_from: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    valid_until: Mapped[datetime] = mapped_column(DateTime(timezone=True))
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    dismiss_reason: Mapped[str | None] = mapped_column(Text)


class FireZone(Base):
    """A forest zone of the daily fire readiness level (OS13, migration 0115): one délégation."""

    __tablename__ = "fire_zone"
    __table_args__ = {"schema": "weather"}

    delegation_id: Mapped[int] = mapped_column(Integer, ForeignKey("geo.delegation.id"), primary_key=True)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    forest_km2: Mapped[float] = mapped_column(Float(precision=24))
    forest_areas: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    enabled: Mapped[bool] = mapped_column(Boolean, server_default="true")


class FwiClimate(Base):
    """The percentiles of the daily FWI of a grid point in one month, over the years of history (OS13)."""

    __tablename__ = "fwi_climate"
    __table_args__ = {"schema": "weather"}

    point_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("weather.grid_point.id", ondelete="CASCADE"), primary_key=True
    )
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    p50: Mapped[float] = mapped_column(Float(precision=24))
    p75: Mapped[float] = mapped_column(Float(precision=24))
    p90: Mapped[float] = mapped_column(Float(precision=24))
    p97: Mapped[float] = mapped_column(Float(precision=24))
    days: Mapped[int] = mapped_column(Integer)
    first_year: Mapped[int] = mapped_column(SmallInteger)
    last_year: Mapped[int] = mapped_column(SmallInteger)
    source: Mapped[str] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class FireReadiness(Base):
    """The readiness proposal of a gouvernorat for a day and its human decision (OS13)."""

    __tablename__ = "fire_readiness"
    __table_args__ = {"schema": "weather"}

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=uuid.uuid4)
    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    day: Mapped[date] = mapped_column(Date)
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    zones: Mapped[list[dict[str, Any]]] = mapped_column(JSONB, server_default="[]")
    levels: Mapped[list[int]] = mapped_column(ARRAY(SmallInteger))
    status: Mapped[str] = mapped_column(Text, server_default="pending")
    replaces: Mapped[uuid.UUID | None] = mapped_column(UUID(as_uuid=True), ForeignKey("weather.fire_readiness.id"))
    superseded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    decided_levels: Mapped[dict[str, int] | None] = mapped_column(JSONB)
    reason: Mapped[str | None] = mapped_column(Text)
    decided_by: Mapped[str | None] = mapped_column(Text)
    decided_by_name: Mapped[str | None] = mapped_column(Text)
    decided_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    reminded_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    schedule_items: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")


# ---------------------------------------------------------------- OS23: extra forecasting sources (migration 0127)


class RiverPoint(Base):
    """A river point of the GloFAS discharge forecast, with the return-period thresholds of its discharge."""

    __tablename__ = "river_point"
    __table_args__ = {"schema": "weather"}

    id: Mapped[int] = mapped_column(Integer, primary_key=True)
    key: Mapped[str] = mapped_column(Text, unique=True)
    name: Mapped[dict[str, str]] = mapped_column(JSONB)
    river: Mapped[dict[str, str]] = mapped_column(JSONB)
    lat: Mapped[float] = mapped_column(Float)
    lon: Mapped[float] = mapped_column(Float)
    location: Mapped[object] = mapped_column(Geography("POINT", srid=4326))
    gouvernorat_code: Mapped[int | None] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"))
    # Typical yearly peak (m3/s): only the simulator reads it.
    sim_mean_max: Mapped[float] = mapped_column(Float(precision=24), server_default="200")
    rp2: Mapped[float | None] = mapped_column(Float(precision=24))
    rp5: Mapped[float | None] = mapped_column(Float(precision=24))
    rp20: Mapped[float | None] = mapped_column(Float(precision=24))
    thresholds_source: Mapped[str | None] = mapped_column(Text)
    thresholds_years: Mapped[int | None] = mapped_column(SmallInteger)
    thresholds_simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    enabled: Mapped[bool] = mapped_column(Boolean, server_default="true")
    next_fetch_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    attempts: Mapped[int] = mapped_column(SmallInteger, server_default="0")
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    # Archived (migration 0140): out of the lists and the map, history kept, the row closed (closed/rules.py).
    state: Mapped[str] = mapped_column(Text, server_default="active")
    archived_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    archived_by_name: Mapped[str | None] = mapped_column(Text)

    def thresholds(self) -> dict[int, float] | None:
        if self.rp2 is None or self.rp5 is None or self.rp20 is None:
            return None
        return {2: self.rp2, 5: self.rp5, 20: self.rp20}


class RiverForecast(Base):
    """One GloFAS issue at a river point: the statistics of its members for each day, and the level they give."""

    __tablename__ = "river_forecast"
    __table_args__ = {"schema": "weather"}

    point_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("weather.river_point.id", ondelete="CASCADE"), primary_key=True
    )
    issued_on: Mapped[date] = mapped_column(Date, primary_key=True)
    days: Mapped[list[dict[str, Any]]] = mapped_column(JSONB)
    members: Mapped[int] = mapped_column(SmallInteger)
    level: Mapped[str] = mapped_column(Text)
    level_day: Mapped[int | None] = mapped_column(SmallInteger)
    probability: Mapped[float] = mapped_column(Float(precision=24), server_default="0")
    return_period: Mapped[int | None] = mapped_column(SmallInteger)
    source: Mapped[str] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class RainMonth(Base):
    """The rain of one month at a weather grid point (ERA5 archive, then the observed hours): the input of the SPI."""

    __tablename__ = "rain_month"
    __table_args__ = {"schema": "weather"}

    point_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("weather.grid_point.id", ondelete="CASCADE"), primary_key=True
    )
    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    mm: Mapped[float] = mapped_column(Float(precision=24))
    source: Mapped[str] = mapped_column(Text)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")


class Spi(Base):
    """The SPI of a grid point over ``scale`` months ending in (year, month)."""

    __tablename__ = "spi"
    __table_args__ = {"schema": "weather"}

    point_id: Mapped[int] = mapped_column(
        Integer, ForeignKey("weather.grid_point.id", ondelete="CASCADE"), primary_key=True
    )
    scale: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    year: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    month: Mapped[int] = mapped_column(SmallInteger, primary_key=True)
    value: Mapped[float] = mapped_column(Float(precision=24))
    rain_mm: Mapped[float] = mapped_column(Float(precision=24))
    normal_mm: Mapped[float | None] = mapped_column(Float(precision=24))
    first_year: Mapped[int] = mapped_column(SmallInteger)
    last_year: Mapped[int] = mapped_column(SmallInteger)
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
    computed_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class SourceKey(Base):
    """The access key of an outside forecasting source (Copernicus EWDS, Open-Meteo), encrypted at rest; the API never
    returns it, only its last four characters."""

    __tablename__ = "source_key"
    __table_args__ = {"schema": "weather"}

    key: Mapped[str] = mapped_column(Text, primary_key=True)
    api_key: Mapped[str | None] = mapped_column(EncryptedText(SOURCE_KEY_CONTEXT))
    last_test_ok: Mapped[bool | None] = mapped_column(Boolean)
    last_test_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True))
    last_test_detail: Mapped[str | None] = mapped_column(Text)
    updated_by: Mapped[str | None] = mapped_column(Text)
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())


class ForecastIssue(Base):
    """Report 20 (ط3): the highest value a day's forecast gave a gouvernorat for a coming day, kept as issued."""

    __tablename__ = "forecast_issue"
    __table_args__ = {"schema": "weather"}

    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    metric: Mapped[str] = mapped_column(Text, primary_key=True)
    valid_day: Mapped[date] = mapped_column(Date, primary_key=True)
    issued_on: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[float] = mapped_column(Float(precision=24))
    issued_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")


class ObservedDay(Base):
    """Report 20 (ط3): the highest value observed on a day in a gouvernorat."""

    __tablename__ = "observed_day"
    __table_args__ = {"schema": "weather"}

    gouvernorat_code: Mapped[int] = mapped_column(SmallInteger, ForeignKey("geo.gouvernorat.code"), primary_key=True)
    metric: Mapped[str] = mapped_column(Text, primary_key=True)
    day: Mapped[date] = mapped_column(Date, primary_key=True)
    value: Mapped[float] = mapped_column(Float(precision=24))
    updated_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now())
    simulated: Mapped[bool] = mapped_column(Boolean, server_default="false")
