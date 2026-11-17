"""Extra forecasting sources (OS23, docs/phase-os23/design-os23.md; Yamen 2026-11-17): pure functions, no I/O.

* SPI, the standardized precipitation index (McKee 1993; the method of monocongo/climate_indices, BSD-3): the rain of
  the last N months at a weather grid point, set against the same months of 30 years at that point (gamma fit with the
  share of dry spells), in standard deviations. Pure Python: no new library.
* GloFAS river discharge forecast (Copernicus Emergency Management Service): an ensemble of members for 30 days at a
  river point, set against the return periods (2, 5, 20 years) of that point, from the annual maxima of the GloFAS
  reanalysis by a Gumbel fit.

Both are inputs, never orders: the flood advisory takes the river level when it is higher than the rain level, and a
severe drought raises a forest zone of the fire readiness level (OS13) by one, as a proposal the room decides on.
"""

import math
import random
from collections.abc import Sequence
from dataclasses import dataclass
from datetime import date, timedelta
from typing import Literal

# ---------------------------------------------------------------- SPI

SPI_SCALES = (1, 3, 6, 12)
SPI_LIMIT = 3.09  # as climate_indices
MIN_YEARS = 10  # a fit needs this many past years with the same months


@dataclass(frozen=True, slots=True)
class GammaFit:
    alpha: float
    beta: float
    zeros: float  # share of the past seasons without rain


def gamma_fit(values: Sequence[float]) -> GammaFit | None:
    """Thom's maximum likelihood estimate of a two-parameter gamma on the non-zero values, and the share of zeros."""
    if not values:
        return None
    nz = [v for v in values if v > 0]
    zeros = 1 - len(nz) / len(values)
    if len(nz) < 3:
        return None
    mean = sum(nz) / len(nz)
    a = math.log(mean) - sum(math.log(v) for v in nz) / len(nz)
    if a <= 0:
        return None
    alpha = (1 + math.sqrt(1 + 4 * a / 3)) / (4 * a)
    return GammaFit(alpha, mean / alpha, zeros)


def gammainc(a: float, x: float) -> float:
    """Regularized lower incomplete gamma P(a, x): series below a + 1, continued fraction above."""
    if x <= 0:
        return 0.0
    gln = math.lgamma(a)
    if x < a + 1:
        ap, s, d = a, 1 / a, 1 / a
        for _ in range(500):
            ap += 1
            d *= x / ap
            s += d
            if abs(d) < abs(s) * 1e-12:
                break
        return s * math.exp(-x + a * math.log(x) - gln)
    tiny = 1e-300
    b, c, d = x + 1 - a, 1 / tiny, 1 / (x + 1 - a)
    h = d
    for i in range(1, 500):
        an = -i * (i - a)
        b += 2
        d = an * d + b
        d = tiny if abs(d) < tiny else d
        c = b + an / c
        c = tiny if abs(c) < tiny else c
        d = 1 / d
        h *= d * c
        if abs(d * c - 1) < 1e-12:
            break
    return 1 - math.exp(-x + a * math.log(x) - gln) * h


_A = (-3.969683028665376e01, 2.209460984245205e02, -2.759285104469687e02, 1.383577518672690e02, -3.066479806614716e01,
      2.506628277459239e00)  # fmt: skip
_B = (-5.447609879822406e01, 1.615858368580409e02, -1.556989798598866e02, 6.680131188771972e01, -1.328068155288572e01)
_C = (-7.784894002430293e-03, -3.223964580411365e-01, -2.400758277161838e00, -2.549732539343734e00,
      4.374664141464968e00, 2.938163982698783e00)  # fmt: skip
_D = (7.784695709041462e-03, 3.224671290700398e-01, 2.445134137142996e00, 3.754408661907416e00)


def norm_ppf(p: float) -> float:
    """Inverse of the standard normal distribution (Acklam's rational approximation, |error| < 1.2e-9)."""
    if not 0 < p < 1:
        raise ValueError("p_out_of_range")
    low = 0.02425

    def tail(q: float) -> float:
        num = ((((_C[0] * q + _C[1]) * q + _C[2]) * q + _C[3]) * q + _C[4]) * q + _C[5]
        return num / ((((_D[0] * q + _D[1]) * q + _D[2]) * q + _D[3]) * q + 1)

    if p < low:
        return tail(math.sqrt(-2 * math.log(p)))
    if p > 1 - low:
        return -tail(math.sqrt(-2 * math.log(1 - p)))
    q = p - 0.5
    r = q * q
    num = (((((_A[0] * r + _A[1]) * r + _A[2]) * r + _A[3]) * r + _A[4]) * r + _A[5]) * q
    return num / (((((_B[0] * r + _B[1]) * r + _B[2]) * r + _B[3]) * r + _B[4]) * r + 1)


def spi(history: Sequence[float], current: float) -> float | None:
    """SPI of ``current`` (rain over N months, mm) against ``history`` (the same N months of each past year)."""
    if len(history) < MIN_YEARS:
        return None
    fit = gamma_fit(history)
    if fit is None:
        return None
    h = fit.zeros + (1 - fit.zeros) * gammainc(fit.alpha, current / fit.beta) if current > 0 else fit.zeros
    h = min(max(h, 1e-6), 1 - 1e-6)
    return round(max(-SPI_LIMIT, min(SPI_LIMIT, norm_ppf(h))), 2)


SpiClass = Literal["extreme_dry", "severe_dry", "moderate_dry", "normal", "moderate_wet", "severe_wet", "extreme_wet"]


def spi_class(v: float) -> SpiClass:
    """The seven classes of McKee et al. (1993), as the WMO SPI user guide (2012)."""
    if v <= -2.0:
        return "extreme_dry"
    if v <= -1.5:
        return "severe_dry"
    if v <= -1.0:
        return "moderate_dry"
    if v < 1.0:
        return "normal"
    if v < 1.5:
        return "moderate_wet"
    if v < 2.0:
        return "severe_wet"
    return "extreme_wet"


def months_back(year: int, month: int, n: int) -> list[tuple[int, int]]:
    """The ``n`` months ending with (year, month), most recent first."""
    out = []
    for _ in range(n):
        out.append((year, month))
        month -= 1
        if month == 0:
            year, month = year - 1, 12
    return out


def spi_of_series(
    monthly: dict[tuple[int, int], float], year: int, month: int, scale: int, first_year: int, last_year: int
) -> tuple[float | None, float | None, float | None]:
    """SPI of the ``scale`` months ending in (year, month) against the same months of ``first_year``..``last_year``,
    with the rain of those months and its mean over the reference years. None where months are missing."""
    window = months_back(year, month, scale)
    if any(m not in monthly for m in window):
        return None, None, None
    current = sum(monthly[m] for m in window)
    history = []
    for y in range(first_year, last_year + 1):
        past = months_back(y, month, scale)
        if all(m in monthly for m in past):
            history.append(sum(monthly[m] for m in past))
    normal = round(sum(history) / len(history), 1) if history else None
    return spi(history, current), round(current, 1), normal


# ---------------------------------------------------------------- GloFAS

RETURN_PERIODS = (2, 5, 20)
RiverLevel = Literal["minimal", "low", "moderate", "high"]
RIVER_LEVELS: dict[int, RiverLevel] = {20: "high", 5: "moderate", 2: "low"}
FLOOD_RANK: dict[str, int] = {"minimal": 0, "low": 1, "moderate": 2, "high": 3}
EULER = 0.5772156649


def gumbel_thresholds(annual_maxima: Sequence[float]) -> dict[int, float] | None:
    """Discharge of each return period by a Gumbel fit (method of moments) of the annual maxima."""
    n = len(annual_maxima)
    if n < MIN_YEARS:
        return None
    mean = sum(annual_maxima) / n
    sd = math.sqrt(sum((x - mean) ** 2 for x in annual_maxima) / (n - 1))
    if sd <= 0:
        return None
    beta = sd * math.sqrt(6) / math.pi
    mu = mean - EULER * beta
    return {t: round(max(0.0, mu - beta * math.log(-math.log(1 - 1 / t))), 1) for t in RETURN_PERIODS}


def annual_maxima(daily: Sequence[tuple[date, float]]) -> list[float]:
    """The highest daily discharge of each full year of a series."""
    by_year: dict[int, list[float]] = {}
    for day, v in daily:
        by_year.setdefault(day.year, []).append(v)
    return [max(v) for y, v in sorted(by_year.items()) if len(v) >= 360]


@dataclass(frozen=True, slots=True)
class DayStat:
    min: float
    p25: float
    median: float
    p75: float
    max: float
    exceed: dict[int, float]  # return period -> share of the members above its threshold


def quantile(sorted_values: Sequence[float], p: float) -> float:
    k = (len(sorted_values) - 1) * p
    lo, hi = math.floor(k), math.ceil(k)
    return sorted_values[lo] + (sorted_values[hi] - sorted_values[lo]) * (k - lo)


def day_stats(members: Sequence[float], thresholds: dict[int, float] | None) -> DayStat:
    s = sorted(members)
    exceed = {t: round(sum(m > thresholds[t] for m in s) / len(s), 2) for t in RETURN_PERIODS} if thresholds else {}
    return DayStat(
        round(s[0], 1),
        round(quantile(s, 0.25), 1),
        round(quantile(s, 0.5), 1),
        round(quantile(s, 0.75), 1),
        round(s[-1], 1),
        exceed,
    )


@dataclass(frozen=True, slots=True)
class RiverOutlook:
    level: RiverLevel
    day: int | None  # index of the first day of that level (0 = the issue day)
    probability: float
    return_period: int | None


def river_level(days: Sequence[DayStat], probability: float, horizon_days: int) -> RiverOutlook:
    """The highest return period whose threshold at least ``probability`` of the members cross on one day of the
    next ``horizon_days``, with that day and the share."""
    best = RiverOutlook("minimal", None, 0.0, None)
    for i, d in enumerate(days[:horizon_days]):
        for t in sorted(RETURN_PERIODS, reverse=True):
            p = d.exceed.get(t, 0.0)
            if p >= probability:
                lv = RIVER_LEVELS[t]
                if FLOOD_RANK[lv] > FLOOD_RANK[best.level]:
                    best = RiverOutlook(lv, i, p, t)
                break
    return best


def combined_flood_level(rain_level: str, river: RiverLevel | None) -> tuple[str, Literal["rain", "river"]]:
    """The flood advisory keeps its rain level and takes the river level when it is higher; it says which."""
    if river is not None and FLOOD_RANK[river] > FLOOD_RANK[rain_level]:
        return river, "river"
    return rain_level, "rain"


# The weight of a river level in the weather component of a flood report's priority (ai.scoring).
RIVER_SIGNAL = {"minimal": 0.0, "low": 0.25, "moderate": 0.5, "high": 1.0}


# ---------------------------------------------------------------- fire readiness input (OS13)


def readiness_with_drought(level: int, spi3: float | None, raise_at: float, from_level: int) -> tuple[int, bool]:
    """A severe drought (SPI ≤ ``raise_at``) raises a zone by one level from ``from_level`` up, never above 5."""
    if spi3 is not None and spi3 <= raise_at and level >= from_level:
        return min(5, level + 1), level < 5
    return level, False


# ---------------------------------------------------------------- the simulator [SIM]

MONTH_SHARE = (0.13, 0.11, 0.11, 0.08, 0.05, 0.02, 0.005, 0.015, 0.08, 0.12, 0.13, 0.15)


def simulated_annual_mm(lat: float, lon: float) -> float:
    base = 60 + max(0.0, lat - 32.0) * 115
    if lon < 9.2 and lat > 36.3:
        base += 450 * (lat - 36.3)  # Kroumirie
    if lon > 10.5 and lat > 36.3:
        base += 80  # Cap Bon
    return base


def simulated_month_mm(lat: float, lon: float, year: int, month: int) -> float:
    """[SIM] The rain of one month at one point, the same on every call; the last months of the current year are dry
    in the north-west and wet on Cap Bon, so the layer shows both ends."""
    rng = random.Random(f"{lat:.2f}:{lon:.2f}:{year}:{month}")  # noqa: S311 (a simulator, not a secret)
    mean = simulated_annual_mm(lat, lon) * MONTH_SHARE[month - 1]
    if year >= date.today().year:
        dry = math.exp(-(((lat - 36.45) / 0.55) ** 2 + ((lon - 8.9) / 0.8) ** 2))
        wet = math.exp(-(((lat - 36.6) / 0.35) ** 2 + ((lon - 10.7) / 0.4) ** 2))
        mean *= max(0.05, 1 - 0.95 * dry + 1.2 * wet)
    if rng.random() < (0.55 if month in (6, 7, 8) else 0.08) * (1.6 if lat < 34 else 1):
        return 0.0
    return round(rng.gammavariate(1.3, mean / 1.3 / 0.9), 1)


def simulated_annual_maxima(key: str, mean_max: float, years: int = 40) -> list[float]:
    rng = random.Random(f"max:{key}")  # noqa: S311 (a simulator, not a secret)
    beta = mean_max * 0.55
    mu = mean_max - EULER * beta
    return [round(mu - beta * math.log(-math.log(max(rng.random(), 1e-9))), 1) for _ in range(years)]


def simulated_ensemble(
    key: str, threshold_2y: float, issued: date, days: int = 30, members: int = 51
) -> list[list[float]]:
    """[SIM] Members x days of discharge: a base flow and, some days, a flood wave of a size drawn per point and per
    issue, so the layer shows every level over time."""
    rng = random.Random(f"ens:{key}:{issued.isoformat()}")  # noqa: S311 (a simulator, not a secret)
    factor = rng.choice((0.2, 0.35, 0.5, 0.8, 1.1, 1.4, 1.9))
    peak = rng.randint(2, 7)
    base = threshold_2y * 0.06
    out = []
    for d in range(days):
        spread = 0.12 + 0.035 * d
        bump = threshold_2y * factor * math.exp(-(((d - peak) / (1.4 + 0.15 * peak)) ** 2))
        flow = base * (1 + 0.6 * math.exp(-(((d - peak - 4) / 6) ** 2))) + bump
        out.append([round(max(0.5, flow * math.exp(rng.gauss(0, spread))), 1) for _ in range(members)])
    return out


def issue_days(issued: date, n: int) -> list[date]:
    return [issued + timedelta(days=i) for i in range(n)]
