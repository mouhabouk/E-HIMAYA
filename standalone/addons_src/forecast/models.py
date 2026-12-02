"""التنبؤ بالحرائق والفيضانات والكوارث: محطات القيس وقراءاتها اليومية، مؤشرات خطر الحرائق، قواعد الإنذار والتنبيهات
المقترحة، درجة التأهب اليومية لكل ولاية، النشرات، وتقدير انتشار حريق أو خطر فيضان لحادث.

The depth of the e-Himaya weather and forecast modules (services/api/app/modules/weather, forecast), rebuilt as an
independent system joined to the operations rooms (the spread runs of an incident):

* Stations and their daily noon readings (temperature, humidity, wind, gust, rain of 24 h and strongest hour). Each
  reading carries the Canadian Fire Weather Index System (FFMC, DMC, DC, ISI, BUI, FWI; Van Wagner 1987 with the
  forms of Wang et al. 2015) computed from the previous day's codes of its station, and the EFFIS danger class; a
  heavy-rain level (watch, warning). A changed reading recomputes the days after it.
* Alert rules per metric (fire danger, gust, rain of 24 h, rain of 1 h), national with a governorate's own rule in
  its place; a reading that meets a rule raises a suggested alert (prefilled text, evidence), one per metric,
  governorate and day; the room accepts it (its text edited) or dismisses it with a reason; a periodic job expires
  the forgotten ones.
* The fire readiness level of a governorate for a day (1 to 5): the FWI of its stations against their own history in
  the month (percentiles 50, 75, 90, 97), a low or moderate day never above 2, the EFFIS class without history; a
  proposal the room accepts, edits or refuses with a reason; a new value supersedes a proposal still pending and
  reopens a decided one.
* Bulletins: prefilled from the day's readings, published with a number, never changed after.
* Spread runs of an incident: fire (Rothermel 1972 with the 13 Anderson fuel models, wind and slope as vectors,
  elliptical shape of Anderson 1983) at several horizons, and a rainfall flood advisory; each with the assumptions it
  rests on, on the incident's timeline. Aids to a decision, never an order.
"""

import datetime as dt
import math
from dataclasses import dataclass

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"


def my_room(env):
    return getattr(env.user, "room", None) or CENTRAL


def is_central(env):
    return env.user.is_admin or my_room(env) == CENTRAL


def my_gov(env):
    if my_room(env) == CENTRAL:
        return None
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.id).where(t.c.code == my_room(env))).first()
    return r.id if r else None


def _own(env, gov_id, what="ولاية أخرى"):
    if not is_central(env) and gov_id != my_gov(env):
        raise UserError(f"{what}: للغرفة المركزية", 403)


def _num(v, name, lo=None, hi=None, required=True):
    if v in (None, ""):
        if required:
            raise UserError(f"مطلوب: {name}", 400)
        return None
    x = float(v)
    if (lo is not None and x < lo) or (hi is not None and x > hi):
        raise UserError(f"{name} بين {lo} و{hi}", 400)
    return x


def _date(v):
    return dt.date.fromisoformat(v) if isinstance(v, str) else v


# ================================================================ Canadian FWI System (pure functions)
FFMC_COEFFICIENT = 147.2
STARTUP = (85.0, 6.0, 15.0)
DMC_DAY_LENGTH_46N = (6.5, 7.5, 9.0, 12.8, 13.9, 13.9, 12.4, 10.9, 9.4, 8.0, 7.0, 6.0)
DMC_DAY_LENGTH_20N = (7.9, 8.4, 8.9, 9.5, 9.9, 10.2, 10.1, 9.7, 9.1, 8.6, 8.1, 7.8)
DC_DAY_LENGTH_NORTH = (-1.6, -1.6, -1.6, 0.9, 3.8, 5.8, 6.4, 5.0, 2.4, 0.4, -1.6, -1.6)
DANGERS = [("low", "منخفض"), ("moderate", "معتدل"), ("high", "مرتفع"), ("very_high", "مرتفع جدا"), ("extreme", "أقصى")]
DANGER_RANK = {k: i for i, (k, _) in enumerate(DANGERS)}
# EFFIS fire danger classes for the Mediterranean (lower FWI bound of each class).
DANGER_THRESHOLDS = ((38.0, "extreme"), (21.3, "very_high"), (11.2, "high"), (5.2, "moderate"))


def danger_class(fwi):
    return next((c for bound, c in DANGER_THRESHOLDS if fwi >= bound), "low")


def ffmc_to_moisture(ffmc):
    return FFMC_COEFFICIENT * (101.0 - ffmc) / (59.5 + ffmc)


def fine_fuel_moisture_code(ffmc_prev, temp, rh, wind, rain):
    mo = ffmc_to_moisture(ffmc_prev)
    if rain > 0.5:
        rf = rain - 0.5
        wetting = 42.5 * rf * math.exp(-100.0 / (251.0 - mo)) * (1.0 - math.exp(-6.93 / rf))
        if mo > 150.0:
            wetting += 0.0015 * (mo - 150.0) ** 2 * math.sqrt(rf)
        mo = min(mo + wetting, 250.0)
    drying = 0.18 * (21.1 - temp) * (1.0 - math.exp(-0.115 * rh))
    ed = 0.942 * rh ** 0.679 + 11.0 * math.exp((rh - 100.0) / 10.0) + drying
    ew = 0.618 * rh ** 0.753 + 10.0 * math.exp((rh - 100.0) / 10.0) + drying
    if mo > ed:
        ko = 0.424 * (1.0 - (rh / 100.0) ** 1.7) + 0.0694 * math.sqrt(wind) * (1.0 - (rh / 100.0) ** 8)
        m = ed + (mo - ed) * 10.0 ** (-(ko * 0.581 * math.exp(0.0365 * temp)))
    elif mo < ew:
        dry = (100.0 - rh) / 100.0
        k1 = 0.424 * (1.0 - dry ** 1.7) + 0.0694 * math.sqrt(wind) * (1.0 - dry ** 8)
        m = ew - (ew - mo) * 10.0 ** (-(k1 * 0.581 * math.exp(0.0365 * temp)))
    else:
        m = mo
    return float(min(max(59.5 * (250.0 - m) / (FFMC_COEFFICIENT + m), 0.0), 101.0))


def duff_moisture_code(dmc_prev, temp, rh, rain, month, lat=36.0):
    table = DMC_DAY_LENGTH_46N if lat > 30.0 else DMC_DAY_LENGTH_20N
    temp = max(temp, -1.1)
    drying = 1.894 * (temp + 1.1) * (100.0 - rh) * table[month - 1] * 1e-4
    po = dmc_prev
    if rain > 1.5:
        re = 0.92 * rain - 1.27
        mo = 20.0 + 280.0 / math.exp(0.023 * po)
        b = 100.0 / (0.5 + 0.3 * po) if po <= 33.0 else (14.0 - 1.3 * math.log(po) if po <= 65.0 else 6.2 * math.log(po) - 17.2)
        mr = mo + 1000.0 * re / (48.77 + b * re)
        po = max(43.43 * (5.6348 - math.log(mr - 20.0)), 0.0)
    return max(po + drying, 0.0)


def drought_code(dc_prev, temp, rain, month):
    temp = max(temp, -2.8)
    evaporation = max((0.36 * (temp + 2.8) + DC_DAY_LENGTH_NORTH[month - 1]) / 2.0, 0.0)
    do = dc_prev
    if rain > 2.8:
        rd = 0.83 * rain - 1.27
        qo = 800.0 * math.exp(-do / 400.0)
        do = max(do - 400.0 * math.log(1.0 + 3.937 * rd / qo), 0.0)
    return max(do + evaporation, 0.0)


def initial_spread_index(ffmc, wind):
    m = ffmc_to_moisture(ffmc)
    return float(0.208 * math.exp(0.05039 * wind) * 91.9 * math.exp(-0.1386 * m) * (1.0 + m ** 5.31 / 4.93e7))


def buildup_index(dmc, dc):
    if dmc == 0.0 and dc == 0.0:
        return 0.0
    if dmc <= 0.4 * dc:
        u = 0.8 * dmc * dc / (dmc + 0.4 * dc)
    else:
        u = dmc - (1.0 - 0.8 * dc / (dmc + 0.4 * dc)) * (0.92 + (0.0114 * dmc) ** 1.7)
    return max(u, 0.0)


def fire_weather_index(isi, bui):
    f_d = 0.626 * bui ** 0.809 + 2.0 if bui <= 80.0 else 1000.0 / (25.0 + 108.64 * math.exp(-0.023 * bui))
    b = 0.1 * isi * f_d
    return math.exp(2.72 * (0.434 * math.log(b)) ** 0.647) if b > 1.0 else float(b)


def daily(prev, temp, rh, wind, rain, month, lat=36.0):
    """One day of the system from yesterday's codes (ffmc, dmc, dc) and today's noon weather."""
    rh, wind, rain = min(max(rh, 0.0), 100.0), max(wind, 0.0), max(rain, 0.0)
    ffmc = fine_fuel_moisture_code(prev[0], temp, rh, wind, rain)
    dmc = duff_moisture_code(prev[1], temp, rh, rain, month, lat)
    dc = drought_code(prev[2], temp, rain, month)
    isi, bui = initial_spread_index(ffmc, wind), buildup_index(dmc, dc)
    return {"ffmc": ffmc, "dmc": dmc, "dc": dc, "isi": isi, "bui": bui, "fwi": fire_weather_index(isi, bui)}


RAIN_WARNING, RAIN_WATCH = (20.0, 50.0), (10.0, 30.0)


def heavy_rain_level(rain_1h, rain_24h):
    one, day = rain_1h or 0.0, rain_24h or 0.0
    if one >= RAIN_WARNING[0] or day >= RAIN_WARNING[1]:
        return "warning"
    if one >= RAIN_WATCH[0] or day >= RAIN_WATCH[1]:
        return "watch"
    return "none"


# ================================================================ fire readiness (pure functions)
PERCENTILES = (50, 75, 90, 97)
LOW_FWI, LOW_CAP = 11.2, 2
READY_LEVELS = [("1", "1 عادي"), ("2", "2 يقظة"), ("3", "3 تأهب"), ("4", "4 تأهب مرتفع"), ("5", "5 تأهب أقصى")]


def percentiles(values):
    s = sorted(values)
    out = {}
    for p in PERCENTILES:
        k = (len(s) - 1) * p / 100
        lo, hi = math.floor(k), math.ceil(k)
        out[p] = round(s[lo] + (s[hi] - s[lo]) * (k - lo), 2)
    return out


def level_of(fwi, pct):
    """The level of one station on one day, and why: its history in the month, the low cap, or EFFIS."""
    if pct is None:
        return DANGER_RANK[danger_class(fwi)] + 1, "effis"
    rank = 1 + sum(fwi >= pct[p] for p in PERCENTILES)
    if fwi < LOW_FWI and rank > LOW_CAP:
        return LOW_CAP, "low_cap"
    return rank, "percentile"


# ================================================================ Rothermel surface fire spread (pure functions)
TONS_PER_ACRE = 2000.0 / 43560.0
MPH_TO_FT_MIN = 88.0
KMH_TO_MPH = 1.0 / 1.609344
PARTICLE_DENSITY, HEAT_CONTENT = 32.0, 8000.0
TOTAL_MINERAL, EFFECTIVE_MINERAL = 0.0555, 0.010
SAV_10H, SAV_100H = 109.0, 30.0
MAX_LB = 8.0
_SAV_BINS = (1200.0, 192.0, 96.0, 48.0, 16.0)


@dataclass(frozen=True)
class FuelModel:
    number: int
    name: str
    load_1h: float
    load_10h: float
    load_100h: float
    load_herb: float
    load_woody: float
    sav_1h: float
    sav_live: float
    depth_ft: float
    mx_dead: float
    waf: float


FUEL_MODELS = {m.number: m for m in (
    FuelModel(1, "short grass", 0.74, 0.0, 0.0, 0.0, 0.0, 3500, 1500, 1.0, 0.12, 0.36),
    FuelModel(2, "timber grass and understory", 2.0, 1.0, 0.5, 0.5, 0.0, 3000, 1500, 1.0, 0.15, 0.36),
    FuelModel(3, "tall grass", 3.01, 0.0, 0.0, 0.0, 0.0, 1500, 1500, 2.5, 0.25, 0.44),
    FuelModel(4, "chaparral", 5.01, 4.01, 2.0, 0.0, 5.01, 2000, 1500, 6.0, 0.20, 0.55),
    FuelModel(5, "brush", 1.0, 0.5, 0.0, 0.0, 2.0, 2000, 1500, 2.0, 0.20, 0.42),
    FuelModel(6, "dormant brush, hardwood slash", 1.5, 2.5, 2.0, 0.0, 0.0, 1750, 1500, 2.5, 0.25, 0.44),
    FuelModel(7, "southern rough", 1.13, 1.87, 1.5, 0.0, 0.37, 1750, 1500, 2.5, 0.40, 0.44),
    FuelModel(8, "short needle litter", 1.5, 1.0, 2.5, 0.0, 0.0, 2000, 1500, 0.2, 0.30, 0.28),
    FuelModel(9, "long needle or hardwood litter", 2.92, 0.41, 0.15, 0.0, 0.0, 2500, 1500, 0.2, 0.25, 0.28),
    FuelModel(10, "timber litter and understory", 3.01, 2.0, 5.01, 0.0, 2.0, 2000, 1500, 1.0, 0.25, 0.36),
    FuelModel(11, "light logging slash", 1.5, 4.51, 5.51, 0.0, 0.0, 1500, 1500, 1.0, 0.15, 0.36),
    FuelModel(12, "medium logging slash", 4.01, 14.03, 16.53, 0.0, 0.0, 1500, 1500, 2.3, 0.20, 0.43),
    FuelModel(13, "heavy logging slash", 7.01, 23.04, 28.05, 0.0, 0.0, 1500, 1500, 3.0, 0.25, 0.46),
)}
# Fuel classes of the rooms → Anderson (1982) models chosen for Tunisian vegetation, and a sheltered wind factor.
FUELS = {"grass": (1, None), "shrub": (4, None), "timber_litter": (9, 0.15), "mixed": (2, None)}
FUEL_LABELS = [("mixed", "مختلط (غابة مفتوحة بأعشاب وشجيرات)"), ("grass", "أعشاب وحصائد"), ("shrub", "أحراش وشجيرات (ماكي)"),
               ("timber_litter", "فرش الصنوبر والفلين تحت الغطاء")]
DRY_MONTHS = (6, 7, 8, 9)


def _bin(sav):
    return next((i for i, b in enumerate(_SAV_BINS) if sav >= b), len(_SAV_BINS))


def _category(parts):
    areas = [s * load / PARTICLE_DENSITY for load, s, _ in parts]
    total = sum(areas)
    if total <= 0:
        return None
    w = [a / total for a in areas]
    return total, sum(x * p[1] for x, p in zip(w, parts)), w


def _net_load(parts, weights):
    bins = {}
    for w, p in zip(weights, parts):
        bins[_bin(p[1])] = bins.get(_bin(p[1]), 0.0) + w
    return sum(bins[_bin(p[1])] * p[0] * (1.0 - TOTAL_MINERAL) for p in parts)


def _damping(m, mx):
    if mx <= 0 or m >= mx:
        return 0.0
    r = m / mx
    return max(1.0 - 2.59 * r + 5.11 * r ** 2 - 3.52 * r ** 3, 0.0)


def length_to_breadth(u_mph):
    u = max(u_mph, 0.0)
    return min(max(0.936 * math.exp(0.2566 * u) + 0.461 * math.exp(-0.1548 * u) - 0.397, 1.0), MAX_LB)


def spread(model, moisture, midflame_mph, wind_towards_deg=0.0, slope_fraction=0.0, upslope_deg=0.0):
    """Rothermel (1972) head rate of spread (ft/min) with wind and slope combined as vectors (Rothermel 1983), the
    wind limit of Andrews et al. (2013); moisture: (dead 1 h, 10 h, 100 h, live herb, live woody), fractions."""
    t = TONS_PER_ACRE
    dead = [p for p in ((model.load_1h * t, model.sav_1h, moisture[0]), (model.load_10h * t, SAV_10H, moisture[1]),
                        (model.load_100h * t, SAV_100H, moisture[2])) if p[0] > 0]
    live = [p for p in ((model.load_herb * t, model.sav_live, moisture[3]), (model.load_woody * t, model.sav_live, moisture[4])) if p[0] > 0]
    dc, lc = _category(dead), _category(live)
    area = dc[0] + (lc[0] if lc else 0.0)
    f_dead, f_live = dc[0] / area, (lc[0] if lc else 0.0) / area
    sigma = f_dead * dc[1] + (f_live * lc[1] if lc else 0.0)
    bulk = sum(p[0] for p in dead + live) / model.depth_ft
    beta = bulk / PARTICLE_DENSITY
    relative = beta / (3.348 * sigma ** -0.8189)
    a = 133.0 * sigma ** -0.7913
    gamma = sigma ** 1.5 / (495.0 + 0.0594 * sigma ** 1.5) * relative ** a * math.exp(a * (1.0 - relative))
    eta_s = min(0.174 * EFFECTIVE_MINERAL ** -0.19, 1.0)
    m_dead = sum(w * p[2] for w, p in zip(dc[2], dead))
    reaction = gamma * _net_load(dead, dc[2]) * HEAT_CONTENT * _damping(m_dead, model.mx_dead) * eta_s
    if lc is not None:
        m_live = sum(w * p[2] for w, p in zip(lc[2], live))
        fine_dead = sum(p[0] * math.exp(-138.0 / p[1]) for p in dead)
        fine_live = sum(p[0] * math.exp(-500.0 / p[1]) for p in live)
        fdm = sum(p[0] * math.exp(-138.0 / p[1]) * p[2] for p in dead) / fine_dead
        mx_live = max(2.9 * (fine_dead / fine_live) * (1.0 - fdm / model.mx_dead) - 0.226, model.mx_dead)
        reaction += gamma * _net_load(live, lc[2]) * HEAT_CONTENT * _damping(m_live, mx_live) * eta_s
    xi = math.exp((0.792 + 0.681 * sigma ** 0.5) * (beta + 0.1)) / (192.0 + 0.2595 * sigma)
    sink = 0.0
    for frac, parts, ws in ((f_dead, dead, dc[2]), (f_live, live, lc[2] if lc else [])):
        for w, p in zip(ws, parts):
            sink += frac * w * math.exp(-138.0 / p[1]) * (250.0 + 1116.0 * p[2])
    sink *= bulk
    r0 = reaction * xi / sink if sink > 0 else 0.0
    c = 7.47 * math.exp(-0.133 * sigma ** 0.55)
    b = 0.02526 * sigma ** 0.54
    e = 0.715 * math.exp(-3.59e-4 * sigma)
    wind = max(midflame_mph, 0.0) * MPH_TO_FT_MIN
    limit = 96.8 * reaction ** (1.0 / 3.0)
    limited = wind > limit
    wind = min(wind, limit)
    phi_w = c * wind ** b * relative ** -e if wind > 0 else 0.0
    phi_s = 5.275 * beta ** -0.3 * max(slope_fraction, 0.0) ** 2
    wx = phi_w * math.sin(math.radians(wind_towards_deg)) + phi_s * math.sin(math.radians(upslope_deg))
    wy = phi_w * math.cos(math.radians(wind_towards_deg)) + phi_s * math.cos(math.radians(upslope_deg))
    phi = math.hypot(wx, wy)
    heading = (math.degrees(math.atan2(wx, wy)) + 360.0) % 360.0 if phi > 0 else wind_towards_deg % 360.0
    ros = r0 * (1.0 + phi)
    eff_mph = ((phi * relative ** e / c) ** (1.0 / b) if phi > 0 else 0.0) / MPH_TO_FT_MIN
    lb = length_to_breadth(eff_mph)
    ecc = math.sqrt(lb ** 2 - 1.0) / lb
    intensity = reaction * (384.0 / sigma) * ros / 60.0 * 3.4613  # Byram, kW/m
    return {"ros_m_min": ros * 0.3048, "backing_m_min": ros * (1.0 - ecc) / (1.0 + ecc) * 0.3048, "heading_deg": heading,
            "length_to_breadth": lb, "intensity_kw_m": intensity, "flame_m": float(0.0775 * intensity ** 0.46),
            "wind_limited": limited}


def midflame_wind_mph(wind_10m_kmh, model, sheltered=None):
    return wind_10m_kmh * KMH_TO_MPH / 1.15 * (sheltered if sheltered is not None else model.waf)


def ellipse(s, minutes):
    head, back = s["ros_m_min"] * minutes, s["backing_m_min"] * minutes
    length = head + back
    width = length / s["length_to_breadth"]
    return {"minutes": minutes, "head_m": head, "back_m": back, "length_m": length, "width_m": width,
            "area_ha": math.pi * (length / 2) * (width / 2) / 10_000.0}


# Flood advisory levels: rain observed 24 h + next 24 h (mm), strongest hour (mm/h).
FLOOD_LEVELS = (("high", 100.0, 30.0), ("moderate", 50.0, 20.0), ("low", 20.0, 10.0))


def flood_level(total_mm, max_1h):
    return next((n for n, tot, hr in FLOOD_LEVELS if total_mm >= tot or max_1h >= hr), "minimal")


ASSUMPTIONS = {
    "ignition_centroid": "نقطة الاشتعال هي موقع الحادث.",
    "default_fuel": "لا توجد طبقة غطاء نباتي: استُعمل نموذج الوقود «مختلط» (أندرسون 2).",
    "dead_moisture_from_ffmc": "رطوبة الوقود الميت من مؤشر FFMC لليوم (+1٪ و+2٪ للأقطار الأكبر).",
    "dead_moisture_default": "لا يتوفر مؤشر FFMC: رطوبة الوقود الميت مفترضة 8٪.",
    "live_moisture_season": "رطوبة الوقود الحي مفترضة حسب الفصل (80٪ صيفا، 120٪ في باقي السنة).",
    "no_slope": "لم يُذكر الانحدار: اعتُبر صفرا.",
    "wind_from_station": "الرياح من قراءة المحطة الأقرب لليوم.",
    "wind_10m_to_midflame": "الرياح على ارتفاع 10 م محوّلة إلى مستوى اللهب بمعامل تعديل الرياح للنموذج.",
    "wind_limit": "طُبّق حدّ سرعة الرياح في نموذج روثرميل (Andrews وآخرون 2013).",
    "uniform_conditions": "الطقس والوقود والانحدار عند نقطة الاشتعال مفترضة ثابتة على كامل المساحة وطوال المدة.",
    "no_suppression": "لا يأخذ في الحسبان أي تدخل للإطفاء ولا الحواجز (طرقات، أودية).",
    "simulated_weather": "[SIM] الطقس المستعمل مُحاكى وليس بيانات حقيقية.",
    "flood_point_rain": "الأمطار هي أمطار المحطة الأقرب، مفترضة متجانسة على المنطقة.",
    "flood_no_hydraulics": "لا يحسب التدفق في الأودية ولا قدرة التصريف ولا تشبّع التربة.",
}


# ================================================================ stations and readings
class Station(Model):
    _name = "forecast.station"
    _description = "محطة قيس"
    _rec_name = "name"
    _order = "name"
    _delete = "admin"
    name = Char("المحطة", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    lat = Float("خط العرض", required=True)
    lon = Float("خط الطول", required=True)
    source = Selection([("manual", "قراءة يدوية"), ("provider", "مزوّد الطقس"), ("simulated", "محاكاة [SIM]")], "المصدر", default="manual")
    last_day = Date("آخر قراءة", readonly=True)
    last_fwi = Float("آخر FWI", readonly=True)
    last_danger = Selection(DANGERS, "خطر الحرائق", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        _own(env, vals.get("governorate_id"))
        _num(vals.get("lat"), "خط العرض", 30.0, 37.6)
        _num(vals.get("lon"), "خط الطول", 7.4, 11.7)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec["governorate_id"])
        if "governorate_id" in vals:
            _own(env, vals["governorate_id"])
        return vals

    @action("حساب المرجع الشهري من السجل", confirm="تُحسب المئينات من قراءات كل شهر فيه ثلاثون يوما على الأقل؟")
    def compute_climate(cls, env, rec):
        _own(env, rec["governorate_id"])
        o, cl = env.table("forecast.observation"), env.table("forecast.climate")
        by_month = {}
        for r in env.c.execute(sa.select(o.c.day, o.c.fwi).where((o.c.station_id == rec["id"]) & (o.c.kind == "observed")
                                                                 & o.c.fwi.isnot(None))):
            by_month.setdefault(_date(r.day).month, []).append((r.fwi, _date(r.day).year))
        done = 0
        for month, rows in sorted(by_month.items()):
            if len(rows) < 30:
                continue
            p = percentiles([v for v, _ in rows])
            vals = {"p50": p[50], "p75": p[75], "p90": p[90], "p97": p[97], "days": len(rows),
                    "first_year": min(y for _, y in rows), "last_year": max(y for _, y in rows)}
            old = env.c.execute(sa.select(cl.c.id).where((cl.c.station_id == rec["id"]) & (cl.c.month == month))).first()
            if old:
                env.write("forecast.climate", old.id, vals, hooks=False)
            else:
                env.create("forecast.climate", {"station_id": rec["id"], "month": month, **vals, "_computed": True})
            done += 1
        env.post(cls._name, rec["id"], "climate", f"المرجع الشهري: {done} شهرا" if done else "لا شهر فيه ثلاثون قراءة بعد")


class Climate(Model):
    _name = "forecast.climate"
    _description = "مرجع شهري لمؤشر FWI"
    _rec_name = "month"
    _order = "station_id, month"
    station_id = Many2one("forecast.station", "المحطة", required=True)
    month = Integer("الشهر", required=True)
    p50 = Float("المئين 50", required=True)
    p75 = Float("المئين 75", required=True)
    p90 = Float("المئين 90", required=True)
    p97 = Float("المئين 97", required=True)
    days = Integer("الأيام", readonly=True)
    first_year = Integer("من سنة", readonly=True, list=False)
    last_year = Integer("إلى سنة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        s = env.table("forecast.station")
        return env.table(cls._name).c.station_id.in_(sa.select(s.c.id).where(s.c.governorate_id == my_gov(env)))

    @classmethod
    def _check(cls, env, m):
        if not 1 <= int(m.get("month") or 0) <= 12:
            raise UserError("الشهر من 1 إلى 12", 400)
        ps = [float(m[k]) for k in ("p50", "p75", "p90", "p97")]
        if ps != sorted(ps) or ps[0] < 0:
            raise UserError("المئينات تصاعدية", 400)

    @classmethod
    def on_create(cls, env, vals):
        st = env.get("forecast.station", vals.get("station_id"), scoped=True)
        if st is None:
            raise UserError("المحطة غير موجودة", 404)
        _own(env, st["governorate_id"])
        computed = vals.pop("_computed", False)
        cls._check(env, vals)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.station_id == st["id"]) & (t.c.month == int(vals["month"])))).first():
            raise UserError("لهذا الشهر مرجع", 409)
        if not computed:
            vals.update(days=None, first_year=None, last_year=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, env.get("forecast.station", rec["station_id"])["governorate_id"])
        cls._check(env, {**rec, **vals})
        return vals


def _station_of(env, sid):
    st = env.get("forecast.station", sid, scoped=True)
    if st is None:
        raise UserError("المحطة غير موجودة", 404)
    return st


def recompute(env, station_id, from_day):
    """The indices of a station's readings from a day on, each from the codes of the day before."""
    o = env.table("forecast.observation")
    st = env.get("forecast.station", station_id)
    prev = env.c.execute(sa.select(o).where((o.c.station_id == station_id) & (o.c.day < from_day)).order_by(o.c.day.desc()).limit(1)).first()
    rows = env.c.execute(sa.select(o).where((o.c.station_id == station_id) & (o.c.day >= from_day)).order_by(o.c.day)).fetchall()
    last_day = _date(prev.day) if prev else None
    codes = (prev.ffmc, prev.dmc, prev.dc) if prev and prev.ffmc is not None else None
    for r in rows:
        day = _date(r.day)
        startup = codes is None or last_day != day - dt.timedelta(days=1)
        ix = daily(STARTUP if startup else codes, r.temperature, r.humidity, r.wind, r.rain_24h or 0.0, day.month, st["lat"])
        vals = {k: round(v, 2) for k, v in ix.items()}
        vals.update(danger=danger_class(ix["fwi"]), heavy_rain=heavy_rain_level(r.rain_1h, r.rain_24h),
                    startup="yes" if startup else "no")
        env.write("forecast.observation", r.id, vals, hooks=False)
        codes, last_day = (ix["ffmc"], ix["dmc"], ix["dc"]), day
    last = env.c.execute(sa.select(o).where(o.c.station_id == station_id).order_by(o.c.day.desc()).limit(1)).first()
    env.write("forecast.station", station_id, {"last_day": last.day if last else None, "last_fwi": last.fwi if last else None,
                                               "last_danger": last.danger if last else None}, hooks=False)
    for r in rows:
        evaluate(env, env.get("forecast.observation", r.id))
    for day in sorted({_date(r.day) for r in rows}):
        readiness(env, st["governorate_id"], day)


class Observation(Model):
    _name = "forecast.observation"
    _description = "قراءة يومية"
    _rec_name = "day"
    _order = "day desc, id desc"
    _delete = "admin"
    station_id = Many2one("forecast.station", "المحطة", required=True)
    day = Date("اليوم", required=True)
    kind = Selection([("observed", "مقيسة"), ("forecast", "متوقعة")], "النوع", default="observed")
    temperature = Float("الحرارة °C", required=True)
    humidity = Float("الرطوبة %", required=True)
    wind = Float("الرياح كم/س", required=True)
    gust = Float("الهبّات كم/س", list=False)
    wind_from = Float("اتجاه الرياح (من، درجة)", list=False)
    rain_24h = Float("أمطار 24 س (مم)", default=0.0)
    rain_1h = Float("أقوى ساعة (مم)", list=False)
    ffmc = Float("FFMC", readonly=True, list=False)
    dmc = Float("DMC", readonly=True, list=False)
    dc = Float("DC", readonly=True, list=False)
    isi = Float("ISI", readonly=True, list=False)
    bui = Float("BUI", readonly=True, list=False)
    fwi = Float("FWI", readonly=True)
    danger = Selection(DANGERS, "خطر الحرائق", readonly=True)
    heavy_rain = Selection([("none", "لا"), ("watch", "يقظة"), ("warning", "إنذار")], "أمطار غزيرة", readonly=True)
    startup = Selection([("no", "من اليوم السابق"), ("yes", "قيم البداية")], "الرموز", readonly=True, list=False,
                        help="دون قراءة الأمس تبدأ الرموز من قيمها المعيارية (85، 6، 15)")

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        s = env.table("forecast.station")
        return env.table(cls._name).c.station_id.in_(sa.select(s.c.id).where(s.c.governorate_id == my_gov(env)))

    @classmethod
    def _check(cls, m):
        _num(m.get("temperature"), "الحرارة", -30, 60)
        _num(m.get("humidity"), "الرطوبة", 0, 100)
        _num(m.get("wind"), "الرياح", 0, 250)
        _num(m.get("gust"), "الهبّات", 0, 300, required=False)
        _num(m.get("wind_from"), "اتجاه الرياح", 0, 360, required=False)
        _num(m.get("rain_24h"), "أمطار 24 ساعة", 0, 1000, required=False)
        _num(m.get("rain_1h"), "أقوى ساعة", 0, 300, required=False)

    @classmethod
    def on_create(cls, env, vals):
        st = _station_of(env, vals.get("station_id"))
        _own(env, st["governorate_id"])
        cls._check(vals)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.station_id == st["id"]) & (t.c.day == _date(vals.get("day"))))).first():
            raise UserError("لهذه المحطة قراءة في هذا اليوم: عدّلها", 409)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        recompute(env, rec["station_id"], _date(rec["day"]))

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, env.get("forecast.station", rec["station_id"])["governorate_id"])
        if {"station_id", "day"} & {k for k, v in vals.items() if rec.get(k) != v}:
            raise UserError("لا تتغير المحطة ولا اليوم", 409)
        cls._check({**rec, **vals})
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        recompute(env, rec["station_id"], _date(rec["day"]))


# ================================================================ alert rules and suggested alerts
METRICS = [("fire_danger", "خطر الحرائق (رتبة 0 إلى 4)"), ("wind_gust", "الهبّات (كم/س)"), ("rain_24h", "أمطار 24 ساعة (مم)"),
           ("rain_1h", "أمطار ساعة (مم)")]
SEVERITIES = [("low", "منخفضة"), ("medium", "متوسطة"), ("high", "عالية")]
HAZARDS = {"fire_danger": "حرائق الغابات", "wind_gust": "رياح قوية", "rain_24h": "أمطار غزيرة", "rain_1h": "أمطار غزيرة"}
DEFAULT_RULES = (("fire_danger", 3, "medium"), ("wind_gust", 70, "medium"), ("rain_24h", 50, "medium"), ("rain_1h", 20, "high"))


class Rule(Model):
    _name = "forecast.rule"
    _description = "قاعدة إنذار"
    _rec_name = "metric"
    _order = "governorate_id, metric"
    _delete = "admin"
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: القاعدة الوطنية، وقاعدة الولاية تحلّ محلها")
    metric = Selection(METRICS, "المؤشر", required=True)
    threshold = Float("العتبة", required=True)
    severity = Selection(SEVERITIES, "الأهمية", default="medium")
    enabled = Selection([("yes", "مفعّلة"), ("no", "موقوفة")], "الحالة", default="yes")
    updated_by = Char("عدّلها", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def _check(cls, env, m):
        thr = _num(m.get("threshold"), "العتبة", 0)
        if m.get("metric") == "fire_danger" and (thr > 4 or thr != int(thr)):
            raise UserError("عتبة خطر الحرائق رتبة من 0 إلى 4", 400)

    @classmethod
    def on_create(cls, env, vals):
        if vals.get("governorate_id") is None and not is_central(env):
            vals["governorate_id"] = my_gov(env)
        _own(env, vals.get("governorate_id"), "قاعدة وطنية أو لولاية أخرى")
        cls._check(env, vals)
        t = env.table(cls._name)
        gov = vals.get("governorate_id")
        cond = t.c.governorate_id.is_(None) if gov is None else t.c.governorate_id == gov
        if env.c.execute(sa.select(t.c.id).where(cond & (t.c.metric == vals["metric"]))).first():
            raise UserError("لهذا المؤشر قاعدة في هذا النطاق: عدّلها", 409)
        vals["updated_by"] = env.user.name
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec.get("governorate_id"), "قاعدة وطنية أو لولاية أخرى")
        if {"governorate_id", "metric"} & {k for k, v in vals.items() if rec.get(k) != v}:
            raise UserError("لا يتغير نطاق القاعدة ولا مؤشرها", 409)
        cls._check(env, {**rec, **vals})
        vals["updated_by"] = env.user.name
        return vals


def rules_for(env, gov_id):
    t = env.table("forecast.rule")
    rows = env.c.execute(sa.select(t).where(sa.or_(t.c.governorate_id == gov_id, t.c.governorate_id.is_(None)))).fetchall()
    out = {r.metric: r for r in rows if r.governorate_id is None}
    out.update({r.metric: r for r in rows if r.governorate_id == gov_id})
    return {m: r for m, r in out.items() if r.enabled == "yes"}


def _value(metric, ob):
    if metric == "fire_danger":
        return None if ob.get("danger") is None else float(DANGER_RANK[ob["danger"]])
    return {"wind_gust": ob.get("gust"), "rain_24h": ob.get("rain_24h"), "rain_1h": ob.get("rain_1h")}[metric]


def _texts(metric, value, where, day):
    d = f"{day:%d/%m}"
    if metric == "fire_danger":
        lvl = dict(DANGERS)[DANGERS[int(value)][0]]
        return (f"خطر حرائق {lvl}", f"يبلغ مؤشر خطر الحرائق مستوى {lvl} في {where} يوم {d}. تجنّبوا إشعال النار في الغابات "
                                    "والحقول وقربها، وأبلغوا فورا عن أي دخان على الرقم 198.")
    if metric == "wind_gust":
        return (f"رياح قوية تصل {round(value)} كم/س", f"هبّات رياح تصل إلى {round(value)} كم/س في {where} يوم {d}. ثبّتوا الأشياء "
                                                      "القابلة للتطاير وتجنّبوا الوقوف قرب الأشجار واللافتات.")
    return (f"أمطار غزيرة ({round(value)} مم)", f"كميات أمطار تصل إلى {round(value)} مم في {where} يوم {d}. تجنّبوا عبور الأودية "
                                                 "والمنخفضات وأبلغوا عن أي فيضان على الرقم 198.")


def evaluate(env, ob):
    """A reading that meets a rule of its governorate raises a suggested alert, one per metric, governorate and day."""
    st = env.get("forecast.station", ob["station_id"])
    gov = st["governorate_id"]
    day = _date(ob["day"])
    sg = env.table("forecast.suggestion")
    for metric, rule in rules_for(env, gov).items():
        value = _value(metric, ob)
        if value is None or value < rule.threshold:
            continue
        old = env.c.execute(sa.select(sg).where((sg.c.metric == metric) & (sg.c.governorate_id == gov) & (sg.c.day == day))).first()
        evidence = f"{st['name']}: {round(value, 1)} (العتبة {rule.threshold:g})" + (f" · FWI {ob['fwi']:.1f}" if ob.get("fwi") is not None else "")
        if old is not None:
            if old.status == "pending" and value > (old.value or 0):
                title, body = _texts(metric, value, env.display("base.governorate", gov), day)
                env.write("forecast.suggestion", old.id, {"value": value, "evidence": evidence, "title": title, "body": body,
                                                          "station_id": st["id"]}, hooks=False)
            continue
        title, body = _texts(metric, value, env.display("base.governorate", gov), day)
        start = dt.datetime.combine(day, dt.time(0))
        env.create("forecast.suggestion", {"metric": metric, "governorate_id": gov, "day": day, "severity": rule.severity,
                                           "hazard": HAZARDS[metric], "value": value, "station_id": st["id"], "title": title,
                                           "body": body, "evidence": evidence, "valid_from": start,
                                           "valid_until": start + dt.timedelta(days=1), "_system": True})


class Suggestion(Model):
    _name = "forecast.suggestion"
    _description = "تنبيه مقترح"
    _rec_name = "title"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    title = Char("العنوان", required=True)
    body = Text("النص", required=True)
    metric = Selection(METRICS, "المؤشر", readonly=True)
    hazard = Char("الخطر", readonly=True)
    severity = Selection(SEVERITIES, "الأهمية", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    day = Date("اليوم", readonly=True)
    value = Float("القيمة", readonly=True)
    station_id = Many2one("forecast.station", "المحطة", readonly=True)
    evidence = Text("الدليل", readonly=True)
    valid_from = Datetime("من", readonly=True, list=False)
    valid_until = Datetime("إلى", readonly=True, list=False)
    status = Selection([("pending", "ينتظر"), ("accepted", "قُبل"), ("dismissed", "رُفض"), ("expired", "انتهى أجله")], "الحالة",
                       transitions={"pending": [], "accepted": [], "dismissed": [], "expired": []}, default="pending")
    decided_by = Char("قرّره", readonly=True, list=False)
    dismiss_reason = Text("سبب الرفض", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("التنبيه المقترح تصنعه القواعد من القراءات", 409)
        vals["status"] = "pending"
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.post("forecast.station", rec["station_id"], "suggestion", f"تنبيه مقترح: {rec['title']}", {"suggestion_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec["governorate_id"])
        if rec["status"] != "pending":
            raise UserError("تنبيه مقرَّر", 409)
        if set(vals) - {"title", "body"}:
            raise UserError("يُعدَّل العنوان والنص فقط", 409)
        return vals

    @action("قبول التنبيه", states=["pending"])
    def accept(cls, env, rec):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "accepted", rec["title"], check=False)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def dismiss(cls, env, rec, reason):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"decided_by": env.user.name, "dismiss_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "dismissed", reason, check=False)


def tick(env):
    """Every quarter hour: the suggested alerts nobody decided before their end expire."""
    sg = env.table("forecast.suggestion")
    n = 0
    for r in env.c.execute(sa.select(sg.c.id).where((sg.c.status == "pending") & (sg.c.valid_until <= env.now))).fetchall():
        env.set_state("forecast.suggestion", r.id, "expired", "لم يُقرَّر قبل نهاية صلاحيته", check=False)
        n += 1
    return {"expired": n}


# ================================================================ fire readiness of a governorate for a day
def readiness(env, gov, day):
    """The proposed level of a governorate for a day: the highest of its stations. A new value supersedes a pending
    proposal and reopens a decided one."""
    o, s, cl = env.table("forecast.observation"), env.table("forecast.station"), env.table("forecast.climate")
    best = None
    for r in env.c.execute(sa.select(o.c.station_id, o.c.fwi, s.c.name).join(s, s.c.id == o.c.station_id)
                           .where((s.c.governorate_id == gov) & (o.c.day == day) & o.c.fwi.isnot(None))).fetchall():
        c = env.c.execute(sa.select(cl).where((cl.c.station_id == r.station_id) & (cl.c.month == day.month))).first()
        lvl, why = level_of(r.fwi, {50: c.p50, 75: c.p75, 90: c.p90, 97: c.p97} if c else None)
        if best is None or (lvl, why != "effis") > (best[0], best[1] != "effis"):
            best = (lvl, why, r.name, r.fwi)
    if best is None:
        return None
    t = env.table("forecast.readiness")
    cur = env.c.execute(sa.select(t).where((t.c.governorate_id == gov) & (t.c.day == day) & (t.c.status != "superseded"))
                        .order_by(t.c.id.desc())).first()
    if cur is not None and cur.level == str(best[0]):
        env.write("forecast.readiness", cur.id, {"basis": _basis(best)}, hooks=False)
        return cur.id
    new = env.create("forecast.readiness", {"governorate_id": gov, "day": day, "level": str(best[0]), "why": best[1],
                                            "basis": _basis(best), "replaces_id": cur.id if cur else None, "_system": True})
    if cur is not None:
        env.set_state("forecast.readiness", cur.id, "superseded", f"قيمة جديدة: المستوى {best[0]}", check=False)
    return new["id"]


def _basis(best):
    why = {"percentile": "مقارنة بتاريخ المحطة في الشهر", "low_cap": "يوم منخفض أو معتدل الخطر لا يتجاوز 2",
           "effis": "دون تاريخ: صنف EFFIS لليوم"}[best[1]]
    return f"{best[2]}: FWI {best[3]:.1f} · {why}"


class Readiness(Model):
    _name = "forecast.readiness"
    _description = "درجة التأهب اليومية"
    _rec_name = "day"
    _order = "day desc, id desc"
    _workflow = "status"
    _kanban = "status"
    _delete = "nobody"
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    day = Date("اليوم", readonly=True)
    level = Selection(READY_LEVELS, "المستوى المقترح", readonly=True)
    why = Selection([("percentile", "تاريخ المحطة"), ("low_cap", "سقف اليوم المعتدل"), ("effis", "صنف EFFIS")], "الأساس", readonly=True, list=False)
    basis = Char("التفصيل", readonly=True, list=False)
    status = Selection([("pending", "ينتظر القرار"), ("accepted", "قُبل"), ("edited", "عُدّل"), ("refused", "رُفض"), ("superseded", "عُوّض")],
                       "الحالة", transitions={k: [] for k in ("pending", "accepted", "edited", "refused", "superseded")}, default="pending")
    decided_level = Selection(READY_LEVELS, "المستوى المقرَّر", readonly=True)
    reason = Text("السبب", readonly=True, list=False)
    decided_by = Char("قرّره", readonly=True, list=False)
    replaces_id = Many2one("forecast.readiness", "يعوّض", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("درجة التأهب تُقترح من القراءات", 409)
        vals.update(status="pending", decided_level=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("تُقرَّر الدرجة بأزرارها", 409)

    @action("قبول", states=["pending"])
    def accept(cls, env, rec):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"decided_level": rec["level"], "decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "accepted", f"المستوى {rec['level']}", check=False)

    @action("تعديل المستوى", states=["pending"], params=[
        {"name": "level", "string": "المستوى", "kind": "selection", "options": READY_LEVELS, "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def edit(cls, env, rec, level, reason):
        _own(env, rec["governorate_id"])
        if level not in dict(READY_LEVELS) or level == rec["level"]:
            raise UserError("اختر مستوى آخر", 400)
        env.write(cls._name, rec["id"], {"decided_level": level, "reason": reason, "decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "edited", f"{rec['level']} ← {level}: {reason}", check=False)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def refuse(cls, env, rec, reason):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"reason": reason, "decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "refused", reason, check=False)


# ================================================================ bulletins
BULLETIN_LEVELS = [("green", "أخضر"), ("yellow", "أصفر"), ("orange", "برتقالي"), ("red", "أحمر")]


class Bulletin(Model):
    _name = "forecast.bulletin"
    _description = "نشرة"
    _rec_name = "hazard"
    _order = "date desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    number = Char("الرقم", readonly=True)
    date = Date("التاريخ", required=True)
    hazard = Selection([("fire", "حرائق"), ("flood", "فيضانات"), ("heat", "حرارة"), ("wind", "رياح")], "الخطر", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: نشرة وطنية")
    level = Selection(BULLETIN_LEVELS, "الدرجة")
    text = Text("النص")
    basis = Text("المعطيات", readonly=True, list=False)
    status = Selection([("draft", "مسودة"), ("published", "نُشرت")], "الحالة", transitions={"draft": [], "published": []}, default="draft")
    published_by = Char("نشرها", readonly=True, list=False)
    published_at = Datetime("النشر", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        vals.update(status="draft", number=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec.get("governorate_id"), "نشرة وطنية أو لولاية أخرى")
        if rec["status"] != "draft":
            raise UserError("النشرة المنشورة لا تُعدَّل: أصدر نشرة جديدة", 409)
        if not is_central(env) and vals.get("governorate_id", rec.get("governorate_id")) != my_gov(env):
            raise UserError("نشرة الولاية تبقى لولايتها", 403)
        return vals

    @action("ملء من القراءات", states=["draft"])
    def prefill(cls, env, rec):
        _own(env, rec.get("governorate_id"), "نشرة وطنية أو لولاية أخرى")
        o, s = env.table("forecast.observation"), env.table("forecast.station")
        q = sa.select(o, s.c.name).join(s, s.c.id == o.c.station_id).where(o.c.day == _date(rec["date"]))
        if rec.get("governorate_id"):
            q = q.where(s.c.governorate_id == rec["governorate_id"])
        rows = env.c.execute(q).fetchall()
        if not rows:
            raise UserError("لا قراءات في هذا اليوم", 409)
        if rec["hazard"] == "fire":
            top = max(rows, key=lambda r: r.fwi or 0)
            rank = DANGER_RANK.get(top.danger or "low", 0)
            level = ["green", "green", "yellow", "orange", "red"][rank]
            basis = f"أعلى FWI: {top.fwi:.1f} ({dict(DANGERS)[top.danger]}) في {top.name}"
        elif rec["hazard"] == "flood":
            top = max(rows, key=lambda r: (r.rain_24h or 0, r.rain_1h or 0))
            level = {"none": "green", "watch": "yellow", "warning": "orange"}[top.heavy_rain or "none"]
            if (top.rain_24h or 0) >= 100 or (top.rain_1h or 0) >= 30:
                level = "red"
            basis = f"أعلى أمطار: {top.rain_24h or 0:g} مم في 24 س، {top.rain_1h or 0:g} مم في ساعة ({top.name})"
        elif rec["hazard"] == "wind":
            top = max(rows, key=lambda r: r.gust or r.wind or 0)
            g = top.gust or top.wind or 0
            level = "red" if g >= 100 else "orange" if g >= 70 else "yellow" if g >= 50 else "green"
            basis = f"أقوى هبّة: {g:g} كم/س ({top.name})"
        else:
            top = max(rows, key=lambda r: r.temperature)
            t = top.temperature
            level = "red" if t >= 45 else "orange" if t >= 40 else "yellow" if t >= 35 else "green"
            basis = f"أعلى حرارة: {t:g} °C ({top.name})"
        env.write(cls._name, rec["id"], {"level": level, "basis": basis, "text": rec.get("text") or basis}, hooks=False)

    @action("نشر", states=["draft"], confirm="تُنشر النشرة ولا تُعدَّل بعدها؟")
    def publish(cls, env, rec):
        _own(env, rec.get("governorate_id"), "نشرة وطنية أو لولاية أخرى")
        if not rec.get("level") or not (rec.get("text") or "").strip():
            raise UserError("مطلوب: الدرجة والنص", 400)
        t = env.table(cls._name)
        year = _date(rec["date"]).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.number.like(f"BM-{year}-%"))).scalar() + 1
        env.write(cls._name, rec["id"], {"number": f"BM-{year}-{n:04d}", "published_by": env.user.name, "published_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "published", check=False)


# ================================================================ spread runs of an incident
def _nearest_reading(env, lat, lon, day):
    o, s = env.table("forecast.observation"), env.table("forecast.station")
    rows = env.c.execute(sa.select(o, s.c.lat, s.c.lon, s.c.name, s.c.source).join(s, s.c.id == o.c.station_id)
                         .where(o.c.day == day)).fetchall()
    if not rows:
        return None
    return min(rows, key=lambda r: (r.lat - lat) ** 2 + ((r.lon - lon) * math.cos(math.radians(lat))) ** 2)


class Run(Model):
    _name = "forecast.run"
    _description = "تقدير انتشار"
    _rec_name = "name"
    _order = "id desc"
    _delete = "nobody"
    name = Char("التقدير", readonly=True)
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    kind = Selection([("fire", "انتشار حريق"), ("flood", "خطر فيضان")], "النوع", required=True)
    fuel = Selection(FUEL_LABELS, "الغطاء النباتي", help="فارغ: مختلط، ويُذكر في الافتراضات")
    lat = Float("خط العرض", list=False, help="فارغ: موقع الحادث")
    lon = Float("خط الطول", list=False)
    wind = Float("الرياح كم/س", list=False, help="فارغ: من قراءة المحطة الأقرب")
    wind_from = Float("اتجاه الرياح (من)", list=False)
    slope_pct = Float("الانحدار %", list=False)
    upslope_deg = Float("اتجاه الصعود (درجة)", list=False)
    horizons = Char("الآفاق (دقائق)", default="30,60,120", list=False)
    rain_next_24h = Float("أمطار متوقعة 24 س (مم)", list=False)
    station_id = Many2one("forecast.station", "المحطة", readonly=True)
    ros_m_min = Float("سرعة الرأس م/د", readonly=True)
    backing_m_min = Float("سرعة الخلف م/د", readonly=True, list=False)
    heading_deg = Float("اتجاه الانتشار", readonly=True, list=False)
    length_to_breadth = Float("الطول/العرض", readonly=True, list=False)
    intensity_kw_m = Float("شدة خط النار كو/م", readonly=True, list=False)
    flame_m = Float("طول اللهب م", readonly=True, list=False)
    flood_level = Selection([("minimal", "ضعيف"), ("low", "منخفض"), ("moderate", "متوسط"), ("high", "مرتفع")], "مستوى الفيضان", readonly=True)
    result = Text("النتيجة", readonly=True)
    assumptions = Text("الافتراضات", readonly=True)
    created_by = Char("طلبه", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env) or "opscentres.incident" not in env.P.models:
            return None
        inc = env.table("opscentres.incident")
        sub = env.scoped("opscentres.incident", sa.select(inc.c.id))
        return env.table(cls._name).c.incident_id.in_(sub)

    @classmethod
    def on_create(cls, env, vals):
        inc = env.get("opscentres.incident", vals.get("incident_id"), scoped=True)
        if inc is None:
            raise UserError("الحادث غير موجود", 404)
        notes = []
        lat, lon = vals.get("lat"), vals.get("lon")
        if lat is None or lon is None:
            lat, lon = inc.get("lat"), inc.get("lon")
            if lat is None or lon is None:
                raise UserError("حادث دون موقع: اذكر نقطة البداية", 409)
            notes.append("ignition_centroid")
        lat, lon = float(lat), float(lon)
        day = env.now.date()
        ob = _nearest_reading(env, lat, lon, day)
        vals.update(lat=lat, lon=lon, station_id=ob.station_id if ob else None, created_by=env.user.name)
        if ob is not None and ob.source == "simulated":
            notes.append("simulated_weather")
        if vals["kind"] == "fire":
            cls._fire(env, vals, ob, notes, day)
        else:
            cls._flood(env, vals, ob, notes)
        vals["name"] = f"{dict(cls._fields['kind'].options)[vals['kind']]} · {inc.get('name') or inc['id']} · {env.now:%d/%m %H:%M}"
        vals["assumptions"] = "\n".join(f"• {ASSUMPTIONS[k]}" for k in dict.fromkeys(notes))
        return vals

    @classmethod
    def _fire(cls, env, vals, ob, notes, day):
        try:
            horizons = [int(x) for x in str(vals.get("horizons") or "30,60,120").replace("،", ",").split(",") if x.strip()]
        except ValueError:
            raise UserError("الآفاق أعداد دقائق مفصولة بفواصل", 400)
        if not horizons or len(horizons) > 6 or any(not 5 <= m <= 720 for m in horizons):
            raise UserError("من أفق إلى ستة، كل أفق بين 5 و720 دقيقة", 400)
        if not vals.get("fuel"):
            vals["fuel"] = "mixed"
            notes.append("default_fuel")
        number, sheltered = FUELS[vals["fuel"]]
        model = FUEL_MODELS[number]
        if ob is not None and ob.ffmc is not None:
            dead = ffmc_to_moisture(ob.ffmc) / 100.0
            notes.append("dead_moisture_from_ffmc")
        else:
            dead = 0.08
            notes.append("dead_moisture_default")
        live = 0.8 if day.month in DRY_MONTHS else 1.2
        notes.append("live_moisture_season")
        if vals.get("wind") is None:
            if ob is None:
                raise UserError("لا قراءة اليوم في أي محطة: اذكر الرياح", 409)
            vals["wind"], vals["wind_from"] = ob.wind, ob.wind_from if vals.get("wind_from") is None else vals["wind_from"]
            notes.append("wind_from_station")
        wind = _num(vals["wind"], "الرياح", 0, 250)
        wfrom = _num(vals.get("wind_from") or 0, "اتجاه الرياح", 0, 360)
        slope = _num(vals.get("slope_pct"), "الانحدار", 0, 300, required=False)
        if slope is None:
            notes.append("no_slope")
        notes.append("wind_10m_to_midflame")
        s = spread(model, (dead, dead + 0.01, dead + 0.02, live, live), midflame_wind_mph(wind, model, sheltered),
                   (wfrom + 180.0) % 360.0, (slope or 0) / 100.0, float(vals.get("upslope_deg") or 0))
        if s["wind_limited"]:
            notes.append("wind_limit")
        notes += ["uniform_conditions", "no_suppression"]
        lines = []
        for m in sorted(set(horizons)):
            e = ellipse(s, m)
            lines.append(f"بعد {m} د: {e['area_ha']:.1f} هك · الرأس {e['head_m']:.0f} م · الطول {e['length_m']:.0f} م · العرض {e['width_m']:.0f} م")
        vals.update(horizons=",".join(map(str, sorted(set(horizons)))), ros_m_min=round(s["ros_m_min"], 2),
                    backing_m_min=round(s["backing_m_min"], 2), heading_deg=round(s["heading_deg"]),
                    length_to_breadth=round(s["length_to_breadth"], 2), intensity_kw_m=round(s["intensity_kw_m"]),
                    flame_m=round(s["flame_m"], 1), flood_level=None,
                    result=f"نموذج روثرميل، {model.name} (أندرسون {number})\n" + "\n".join(lines))

    @classmethod
    def _flood(cls, env, vals, ob, notes):
        if ob is None:
            raise UserError("لا قراءة اليوم في أي محطة قريبة", 409)
        notes += ["flood_point_rain", "flood_no_hydraulics"]
        nxt = _num(vals.get("rain_next_24h") or 0, "الأمطار المتوقعة", 0, 1000)
        total = (ob.rain_24h or 0) + nxt
        lvl = flood_level(total, ob.rain_1h or 0)
        vals.update(flood_level=lvl, ros_m_min=None, fuel=None,
                    result=f"مقيسة 24 س: {ob.rain_24h or 0:g} مم + متوقعة: {nxt:g} مم = {total:g} مم · أقوى ساعة {ob.rain_1h or 0:g} مم"
                           f" ({ob.name}) · تقدير وليس نموذجا هيدروليكيا")

    @classmethod
    def after_create(cls, env, rec):
        label = (f"انتشار حريق: {rec['ros_m_min']} م/د نحو {rec['heading_deg']:.0f}°" if rec["kind"] == "fire"
                 else f"خطر فيضان: {dict(cls._fields['flood_level'].options)[rec['flood_level']]}")
        env.post("opscentres.incident", rec["incident_id"], "forecast", f"{label} · تقدير للمساعدة على القرار وليس أمرا",
                 {"run_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("التقدير لا يُعدَّل: اطلب تقديرا جديدا", 409)
