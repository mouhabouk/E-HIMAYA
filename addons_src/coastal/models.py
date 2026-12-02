"""إدارة الشواطئ والإنقاذ البحري: الشواطئ وحراستها ورايتها، ظروف البحر اليومية وخطر الغرق المحسوب بقواعد معلنة،
تنبيهات الشواطئ، وعمليات الإنقاذ التي تغذّي الخطر.

The depth of the e-Himaya coastal module (services/api/app/modules/coastal, phase L1b), rebuilt as an independent
system:

* A beach: its place, the bearing of the open sea, its crowd, its guard (lifeguards and the dates of the summer
  guard), its flag set by the room (lowering it under the computed level needs a reason).
* The conditions of a day (the worst of the bathing hours): waves, current, sea and air temperature, wind and where
  it comes from. The drowning risk is computed from declared rules: waves by bands, an onshore wind (within the
  onshore angle of the open sea), a strong current, the season or the heat, a large crowd, an unguarded beach in
  season, the past drownings of the beach. Each rule that gives points is written as a factor, so the card says why
  a beach is red. A score from 0 to 100, green, yellow or red by the thresholds.
* The rules are one settings record the central room changes; a change recomputes the days from today on.
* Today's yellow or red opens a beach alert (one per beach and day; a rise to red raises it again); the room
  acknowledges it. The score supports a decision and never sends a public alert by itself.
* Rescues at a beach (persons, age, cause, outcome, lifeguard present); a drowning (hospital or death) counts in the
  past drownings of the beach for the years of the rules.
"""

import datetime as dt

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Boolean, Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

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


def _own(env, gov_id):
    if not is_central(env) and gov_id != my_gov(env):
        raise UserError("شاطئ ولاية أخرى: للغرفة المركزية", 403)


def _num(v, name, lo=None, hi=None, required=False):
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


LEVELS = [("green", "أخضر"), ("yellow", "أصفر"), ("red", "أحمر")]
RANK = {"green": 0, "yellow": 1, "red": 2}
CROWDS = [("low", "قليل"), ("medium", "متوسط"), ("high", "كثيف")]
FACTOR_LABELS = {"waves": "الأمواج", "onshore_wind": "رياح من البحر", "current": "تيار قوي", "season": "الموسم أو الحر",
                 "crowd": "اكتظاظ", "unguarded": "شاطئ غير محروس في الموسم", "past_drownings": "حالات غرق سابقة"}


# ================================================================ the declared rules (pure functions)
def wave_bands(text):
    """«0.5:0, 1:10, 1.5:25, 2.5:40, *:55» -> [[0.5, 0], [1.0, 10], ..., [None, 55]], ascending, the last open."""
    bands = []
    for part in str(text or "").replace("،", ",").split(","):
        if not part.strip():
            continue
        upper, _, pts = part.partition(":")
        bands.append([None if upper.strip() == "*" else float(upper), int(pts)])
    if not bands or bands[-1][0] is not None or any(b[0] is None for b in bands[:-1]):
        raise UserError("شرائح الأمواج: حدود تصاعدية ثم *:نقاط", 400)
    uppers = [b[0] for b in bands[:-1]]
    if uppers != sorted(uppers):
        raise UserError("شرائح الأمواج: حدود تصاعدية ثم *:نقاط", 400)
    return bands


def angle_between(a, b):
    d = abs(a - b) % 360.0
    return 360.0 - d if d > 180.0 else d


def assess(inp, r):
    """inp: day, waves, current, max_temp, wind, wind_from, seaward, crowd, guarded, incidents; r: the settings."""
    factors = []

    def add(code, points, value):
        if points:
            factors.append((code, int(points), value))

    if inp.get("waves") is not None:
        for upper, pts in wave_bands(r["wave_bands"]):
            if upper is None or inp["waves"] < upper:
                add("waves", pts, f"{inp['waves']:.1f} م")
                break
    wind, wfrom, sea = inp.get("wind"), inp.get("wind_from"), inp.get("seaward")
    if wind is not None and wfrom is not None and sea is not None and angle_between(wfrom, sea) < r["onshore_angle_deg"]:
        if wind > r["strong_onshore_kmh"]:
            add("onshore_wind", r["strong_onshore_points"], f"{wind:.0f} كم/س")
        elif wind > r["onshore_kmh"]:
            add("onshore_wind", r["onshore_points"], f"{wind:.0f} كم/س")
    if inp.get("current") is not None and inp["current"] > r["current_kmh"]:
        add("current", r["current_points"], f"{inp['current']:.1f} كم/س")
    months = [int(x) for x in str(r["season_months"]).replace("،", ",").split(",") if x.strip()]
    in_season = inp["day"].month in months
    hot = inp.get("max_temp") is not None and inp["max_temp"] > r["hot_c"]
    if in_season or hot:
        add("season", r["season_points"], f"{inp['max_temp']:.0f} °C" if hot else f"الشهر {inp['day'].month}")
    if inp.get("crowd") == "high":
        add("crowd", r["crowd_high_points"], "كثيف")
    if in_season and inp.get("guarded") is False:
        add("unguarded", r["unguarded_points"], "دون حراسة")
    if inp.get("incidents"):
        add("past_drownings", min(inp["incidents"] * r["incident_points"], r["incident_max"]), str(inp["incidents"]))
    score = max(0, min(100, sum(p for _, p, _ in factors)))
    level = "red" if score >= r["red"] else "yellow" if score >= r["yellow"] else "green"
    return score, level, factors


# ================================================================ the settings
class Setting(Model):
    _name = "coastal.setting"
    _description = "قواعد خطر الغرق"
    _rec_name = "name"
    _delete = "nobody"
    name = Char("القواعد", default="القواعد الوطنية", readonly=True)
    wave_bands = Char("شرائح الأمواج (م:نقاط)", default="0.5:0, 1:10, 1.5:25, 2.5:40, *:55", list=False)
    onshore_angle_deg = Float("زاوية رياح البحر (درجة)", default=60.0, list=False)
    onshore_kmh = Float("رياح من البحر (كم/س)", default=25.0, list=False)
    onshore_points = Integer("نقاط رياح البحر", default=10, list=False)
    strong_onshore_kmh = Float("رياح قوية من البحر (كم/س)", default=40.0, list=False)
    strong_onshore_points = Integer("نقاط الرياح القوية", default=15, list=False)
    current_kmh = Float("تيار قوي (كم/س)", default=1.8, list=False)
    current_points = Integer("نقاط التيار", default=10, list=False)
    season_months = Char("أشهر الموسم", default="6,7,8,9", list=False)
    hot_c = Float("الحر (°C)", default=30.0, list=False)
    season_points = Integer("نقاط الموسم", default=10, list=False)
    crowd_high_points = Integer("نقاط الاكتظاظ", default=5, list=False)
    unguarded_points = Integer("نقاط غياب الحراسة", default=10, list=False)
    incident_years = Integer("سنوات حالات الغرق", default=5, list=False)
    incident_points = Integer("نقاط كل حالة", default=5, list=False)
    incident_max = Integer("أقصى نقاط الحالات", default=15, list=False)
    yellow = Integer("عتبة الأصفر", default=35)
    red = Integer("عتبة الأحمر", default=60)
    updated_by = Char("عدّلها", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        if env.c.execute(sa.select(sa.func.count()).select_from(env.table(cls._name))).scalar():
            raise UserError("للقواعد سجل واحد: عدّله", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env):
            raise UserError("القواعد للغرفة المركزية", 403)
        m = {**rec, **vals}
        wave_bands(m["wave_bands"])
        if not 0 < int(m["yellow"]) < int(m["red"]) <= 100:
            raise UserError("العتبتان: 0 < الأصفر < الأحمر ≤ 100", 400)
        months = [x.strip() for x in str(m["season_months"]).replace("،", ",").split(",") if x.strip()]
        if not months or any(not x.isdigit() or not 1 <= int(x) <= 12 for x in months):
            raise UserError("أشهر الموسم أرقام من 1 إلى 12", 400)
        _num(m["onshore_angle_deg"], "زاوية رياح البحر", 0, 180)
        vals["updated_by"] = env.user.name
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        c = env.table("coastal.conditions")
        for r in env.c.execute(sa.select(c.c.id).where(c.c.day >= env.now.date())).fetchall():
            compute(env, r.id)


def settings(env):
    t = env.table("coastal.setting")
    r = env.c.execute(sa.select(t).order_by(t.c.id).limit(1)).first()
    if r is None:
        return env.create("coastal.setting", {})
    return dict(r._mapping)


# ================================================================ beaches
class Beach(Model):
    _name = "coastal.beach"
    _description = "شاطئ"
    _rec_name = "name"
    _order = "name"
    _delete = "admin"
    name = Char("الشاطئ", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    seaward_deg = Float("اتجاه عرض البحر (درجة)", list=False, help="من الشاطئ نحو البحر: 0 شمال، 90 شرق")
    crowd = Selection(CROWDS, "الاكتظاظ")
    guarded = Boolean("محروس")
    guard_from = Date("الحراسة من", list=False)
    guard_to = Date("الحراسة إلى", list=False)
    lifeguards = Integer("السبّاحون المنقذون", list=False)
    flag = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("red", "أحمر")], "الراية", readonly=True)
    flag_reason = Char("سبب الراية", readonly=True, list=False)
    level_today = Selection(LEVELS, "خطر اليوم", readonly=True)
    score_today = Integer("النقاط", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, m):
        _num(m.get("lat"), "خط العرض", 30.0, 37.6)
        _num(m.get("lon"), "خط الطول", 7.4, 11.7)
        _num(m.get("seaward_deg"), "اتجاه البحر", 0, 360)
        if m.get("lifeguards") not in (None, "") and int(m["lifeguards"]) < 0:
            raise UserError("عدد المنقذين لا يكون سالبا", 400)
        if m.get("guard_from") and m.get("guard_to") and _date(m["guard_from"]) > _date(m["guard_to"]):
            raise UserError("بداية الحراسة قبل نهايتها", 400)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._check(vals)
        vals.update(flag=None, level_today=None, score_today=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec["governorate_id"])
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"] and not is_central(env):
            raise UserError("لا تنقل الجهة شاطئا إلى ولاية أخرى", 403)
        cls._check({**rec, **vals})
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if any(rec.get(k) != old.get(k) for k in ("seaward_deg", "crowd", "guarded", "guard_from", "guard_to")):
            c = env.table("coastal.conditions")
            for r in env.c.execute(sa.select(c.c.id).where((c.c.beach_id == rec["id"]) & (c.c.day >= env.now.date()))).fetchall():
                compute(env, r.id)

    @action("رفع الراية", params=[
        {"name": "flag", "string": "الراية", "kind": "selection", "options": [("green", "أخضر"), ("yellow", "أصفر"), ("red", "أحمر")], "required": True},
        {"name": "reason", "string": "السبب", "kind": "text"}])
    def set_flag(cls, env, rec, flag, reason=None):
        _own(env, rec["governorate_id"])
        if flag not in RANK:
            raise UserError("راية غير معروفة", 400)
        if rec.get("level_today") and RANK[flag] < RANK[rec["level_today"]] and not (reason or "").strip():
            raise UserError("راية أدنى من خطر اليوم المحسوب: اذكر السبب", 400)
        env.write(cls._name, rec["id"], {"flag": flag, "flag_reason": reason}, hooks=False)
        env.post(cls._name, rec["id"], "flag", f"الراية: {dict(LEVELS)[flag]}" + (f" · {reason}" if reason else ""), {"flag": flag})


def guarded_on(beach, day):
    if not beach.get("guarded"):
        return False
    if beach.get("guard_from") and day < _date(beach["guard_from"]):
        return False
    if beach.get("guard_to") and day > _date(beach["guard_to"]):
        return False
    return True


def drownings(env, beach_id, day, years):
    r = env.table("coastal.rescue")
    since = dt.datetime.combine(day, dt.time()) - dt.timedelta(days=365 * years)
    return env.c.execute(sa.select(sa.func.count()).select_from(r).where(
        (r.c.beach_id == beach_id) & r.c.outcome.in_(("hospital", "death")) & (r.c.at >= since)
        & (r.c.at < dt.datetime.combine(day, dt.time()) + dt.timedelta(days=1)))).scalar() or 0


def compute(env, cid):
    """The risk of one day of a beach; today's yellow or red opens or raises the beach's alert."""
    rec = env.get("coastal.conditions", cid)
    beach = env.get("coastal.beach", rec["beach_id"])
    r = settings(env)
    day = _date(rec["day"])
    inp = {"day": day, "waves": rec.get("waves"), "current": rec.get("current_kmh"), "max_temp": rec.get("max_temp"),
           "wind": rec.get("wind_kmh"), "wind_from": rec.get("wind_from"), "seaward": beach.get("seaward_deg"),
           "crowd": beach.get("crowd"), "guarded": guarded_on(beach, day), "incidents": drownings(env, beach["id"], day, r["incident_years"])}
    score, level, factors = assess(inp, r)
    text = "\n".join(f"{FACTOR_LABELS[c]} ({v}): +{p}" for c, p, v in factors) or "لا عامل خطر"
    env.write("coastal.conditions", cid, {"score": score, "level": level, "factors": text}, hooks=False)
    if day == env.now.date():
        env.write("coastal.beach", beach["id"], {"level_today": level, "score_today": score}, hooks=False)
        if level in ("yellow", "red"):
            open_alert(env, beach, day, level, score)
    return score, level


def open_alert(env, beach, day, level, score):
    t = env.table("coastal.alert")
    cur = env.c.execute(sa.select(t).where((t.c.beach_id == beach["id"]) & (t.c.day == day))).first()
    if cur is None:
        a = env.create("coastal.alert", {"beach_id": beach["id"], "day": day, "level": level, "score": score, "_system": True})
        env.post("coastal.beach", beach["id"], "alert", f"تنبيه {dict(LEVELS)[level]}: {score}/100", {"alert_id": a["id"]})
    elif RANK[level] > RANK[cur.level]:
        env.write("coastal.alert", cur.id, {"previous_level": cur.level, "level": level, "score": score, "acked_by": None,
                                            "acked_at": None}, hooks=False)
        env.set_state("coastal.alert", cur.id, "open", f"ارتفع إلى {dict(LEVELS)[level]}", check=False)
        env.post("coastal.beach", beach["id"], "alert", f"التنبيه ارتفع إلى {dict(LEVELS)[level]}: {score}/100", {"alert_id": cur.id})


class Conditions(Model):
    _name = "coastal.conditions"
    _description = "ظروف البحر اليومية"
    _rec_name = "day"
    _order = "day desc, id desc"
    _delete = "admin"
    beach_id = Many2one("coastal.beach", "الشاطئ", required=True)
    day = Date("اليوم", required=True)
    waves = Float("الأمواج (م)")
    current_kmh = Float("التيار (كم/س)", list=False)
    sea_temp = Float("حرارة البحر °C", list=False)
    max_temp = Float("أقصى حرارة °C", list=False)
    wind_kmh = Float("الرياح (كم/س)")
    wind_from = Float("اتجاه الرياح (من)", list=False)
    score = Integer("نقاط الخطر", readonly=True)
    level = Selection(LEVELS, "الخطر", readonly=True)
    factors = Text("العوامل", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        b = env.table("coastal.beach")
        return env.table(cls._name).c.beach_id.in_(sa.select(b.c.id).where(b.c.governorate_id == my_gov(env)))

    @classmethod
    def _check(cls, m):
        _num(m.get("waves"), "الأمواج", 0, 20)
        _num(m.get("current_kmh"), "التيار", 0, 20)
        _num(m.get("sea_temp"), "حرارة البحر", 0, 40)
        _num(m.get("max_temp"), "الحرارة", -10, 55)
        _num(m.get("wind_kmh"), "الرياح", 0, 250)
        _num(m.get("wind_from"), "اتجاه الرياح", 0, 360)

    @classmethod
    def on_create(cls, env, vals):
        b = env.get("coastal.beach", vals.get("beach_id"), scoped=True)
        if b is None:
            raise UserError("الشاطئ غير موجود", 404)
        _own(env, b["governorate_id"])
        cls._check(vals)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.beach_id == b["id"]) & (t.c.day == _date(vals.get("day"))))).first():
            raise UserError("لهذا الشاطئ ظروف هذا اليوم: عدّلها", 409)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        compute(env, rec["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, env.get("coastal.beach", rec["beach_id"])["governorate_id"])
        if {"beach_id", "day"} & {k for k, v in vals.items() if rec.get(k) != v}:
            raise UserError("لا يتغير الشاطئ ولا اليوم", 409)
        cls._check({**rec, **vals})
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        compute(env, rec["id"])


class Alert(Model):
    _name = "coastal.alert"
    _description = "تنبيه شاطئ"
    _rec_name = "beach_id"
    _order = "day desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    beach_id = Many2one("coastal.beach", "الشاطئ", readonly=True)
    day = Date("اليوم", readonly=True)
    level = Selection(LEVELS, "الخطر", readonly=True)
    previous_level = Selection(LEVELS, "كان", readonly=True, list=False)
    score = Integer("النقاط", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    status = Selection([("open", "مفتوح"), ("acked", "أُقرّ")], "الحالة", transitions={"open": [], "acked": []}, default="open")
    acked_by = Char("أقرّه", readonly=True)
    acked_at = Datetime("الإقرار", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("تنبيه الشاطئ يُفتح من الخطر المحسوب", 409)
        vals.update(status="open", governorate_id=env.get("coastal.beach", vals["beach_id"])["governorate_id"])
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يُقرّ التنبيه بزره", 409)

    @action("إقرار", states=["open"])
    def ack(cls, env, rec):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"acked_by": env.user.name, "acked_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "acked", check=False)


# ================================================================ rescues
class Rescue(Model):
    _name = "coastal.rescue"
    _description = "إنقاذ"
    _rec_name = "beach_id"
    _order = "at desc, id desc"
    _delete = "admin"
    beach_id = Many2one("coastal.beach", "الشاطئ", required=True)
    at = Datetime("الوقت", required=True)
    persons = Integer("الأشخاص", default=1)
    age = Integer("السن", list=False)
    cause = Selection([("current", "تيار ساحب"), ("waves", "أمواج"), ("unguarded", "سباحة خارج الحراسة"), ("illness", "وعكة"),
                       ("boat", "قارب"), ("other", "أخرى")], "السبب")
    outcome = Selection([("saved", "أُنقذ"), ("hospital", "نُقل للمستشفى"), ("death", "وفاة")], "النتيجة", required=True)
    lifeguard_present = Selection([("yes", "منقذ حاضر"), ("no", "دون منقذ")], "الحراسة", list=False)
    notes = Text("ملاحظات", list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        b = env.table("coastal.beach")
        return env.table(cls._name).c.beach_id.in_(sa.select(b.c.id).where(b.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        b = env.get("coastal.beach", vals.get("beach_id"), scoped=True)
        if b is None:
            raise UserError("الشاطئ غير موجود", 404)
        _own(env, b["governorate_id"])
        at = vals.get("at")
        at = dt.datetime.fromisoformat(at) if isinstance(at, str) else at
        if at is None or at > env.now + dt.timedelta(minutes=5):
            raise UserError("وقت الإنقاذ لا يكون في المستقبل", 400)
        if int(vals.get("persons") or 0) < 1:
            raise UserError("شخص واحد على الأقل", 400)
        if vals.get("age") not in (None, "") and not 0 <= int(vals["age"]) <= 110:
            raise UserError("السن بين 0 و110", 400)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.post("coastal.beach", rec["beach_id"], "rescue",
                 f"إنقاذ: {rec['persons']} · {dict(cls._fields['outcome'].options)[rec['outcome']]}", {"rescue_id": rec["id"]})
        cls._refresh(env, rec)

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, env.get("coastal.beach", rec["beach_id"])["governorate_id"])
        if "beach_id" in vals and vals["beach_id"] != rec["beach_id"]:
            raise UserError("لا يتغير الشاطئ", 409)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        cls._refresh(env, rec)

    @classmethod
    def _refresh(cls, env, rec):
        if rec["outcome"] in ("hospital", "death"):
            c = env.table("coastal.conditions")
            for r in env.c.execute(sa.select(c.c.id).where((c.c.beach_id == rec["beach_id"]) & (c.c.day >= env.now.date()))).fetchall():
                compute(env, r.id)
