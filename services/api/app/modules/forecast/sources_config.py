"""The national setting ``forecast.sources`` of the extra forecasting sources (OS23): how GloFAS is fetched, when a
river counts, and how the SPI enters the fire readiness level. Set by the system administrator in the weather
settings; the Copernicus EWDS token is kept apart, encrypted (``weather.source_key``)."""

from typing import Any, Literal

from pydantic import BaseModel, ConfigDict, Field, field_validator

from app.modules.forecast.sources import SPI_SCALES

SETTING = "forecast.sources"


class Settings(BaseModel):
    model_config = ConfigDict(extra="forbid")
    glofas_enabled: bool
    # «open_meteo»: the GloFAS forecast through the Open-Meteo Flood API, without a key (CC BY 4.0);
    # «ewds»: Copernicus EWDS with the administrator's token (its connection is tested; the data still comes through
    # Open-Meteo until the GRIB reader of EWDS is added, and the screens say so).
    glofas_method: Literal["open_meteo", "ewds"]
    # The share of the members above a threshold that counts (GloFAS reporting points: 30 %).
    probability: float = Field(ge=0.1, le=0.9)
    horizon_days: int = Field(ge=3, le=30)
    # A flood advisory reads the river points within this distance of its incident.
    river_distance_km: float = Field(ge=1, le=50)
    # The lowest river level that becomes an alert suggestion of the decision window.
    alert_from: Literal["moderate", "high"]
    spi_enabled: bool
    spi_scales: list[int] = Field(min_length=1, max_length=4)
    reference_years: int = Field(ge=10, le=40)
    # A forest zone whose 3-month SPI is at or below this rises one level, from ``fire_from_level`` up.
    fire_raise_at: float = Field(ge=-3.0, le=-1.0)
    fire_from_level: int = Field(ge=1, le=4)
    # Show the SPI of the place, for information, on the flood advisory (it never changes the level).
    flood_note: bool

    @field_validator("spi_scales")
    @classmethod
    def _scales(cls, v: list[int]) -> list[int]:
        if any(s not in SPI_SCALES for s in v) or 3 not in v:
            raise ValueError("spi_scales_need_3")
        return sorted(set(v))


DEFAULT_SETTINGS: dict[str, Any] = {
    "glofas_enabled": True,
    "glofas_method": "open_meteo",
    "probability": 0.3,
    "horizon_days": 10,
    "river_distance_km": 15.0,
    "alert_from": "moderate",
    "spi_enabled": True,
    "spi_scales": [1, 3, 6],
    "reference_years": 30,
    "fire_raise_at": -1.5,
    "fire_from_level": 2,
    "flood_note": True,
}


def validate_settings(value: Any) -> dict[str, Any]:
    return Settings.model_validate(value).model_dump()
