"""المواطنون والمتطوعون والأطباء: شبكة المتطوعين ونداؤهم حول حادث، والأطباء المسجلون واللجنة الطبية.

The depth of the e-Himaya volunteers and doctors modules (services/api/app/modules/volunteers, doctors and the call-outs
of ops/interventions; FR-A-020…023, FR-C-04, phase C1-a, phase 10 §4.2), rebuilt as an independent system:

* A citizen declares himself a volunteer (his own account): his skills, his availability (continuous or intermittent),
  the period he gives (two years at most, starting within a year). The room of his governorate reviews the application:
  approved, rejected with a reason, suspended with a reason and reinstated, each decision kept in the reviews' log.
  A volunteer who changes his skills once approved is checked again; one who withdraws stops at once.
* «جاهز»: an approved volunteer within his period, who gave the location consent, says he is ready for some hours (never
  past his period); his exact position stays in his own record of presence, which nobody else reads (the system
  administrator neither); the rooms see a point rounded to about 100 m and a distance rounded to 50 or 100 m. Withdrawing
  the consent drops the position and ends the readiness at once.
* The call-out around an incident (regional rooms only, on an open incident of theirs): the ready volunteers of the
  room's governorate with the skill, within the radius of the incident, not already engaged elsewhere, nearest first,
  twice the number requested; each answers (accepts with the minutes to arrive, or declines), the room marks the
  arrival; the call-out is filled when enough accepted, reopened when one withdraws, cancelled or closed by the room;
  every step goes to the incident's timeline.
* A citizen declares himself a doctor (volunteer or Civil Protection, with its unit and staff number): his specialties,
  his licence number, where he works (his governorate is where he works); the room reviews him; what the room checked
  (kind, numbers, governorate, specialties) changed once approved sends him back to the review. He says he is available
  for some hours. Withdrawing clears his numbers.
* The national medical committee: the system administrator appoints an approved Civil Protection doctor (never himself)
  for some months, within the number of seats (a setting), renews, revokes with a reason; the terms end by themselves.
"""

import datetime as dt
import json
import math
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
YES_NO = [("yes", "نعم"), ("no", "لا")]
SKILLS = [("first_aid", "الإسعافات الأولية"), ("diving", "الغوص"), ("heavy_vehicles", "سياقة العربات الثقيلة"), ("firefighting", "الإطفاء"),
          ("search_rescue", "البحث والإنقاذ"), ("logistics", "الإسناد اللوجستي"), ("medical", "الرعاية الطبية"), ("other", "أخرى")]
SPECIALTIES = [("general_practice", "طب عام"), ("emergency_medicine", "طب الاستعجالي"), ("anesthesia_icu", "تخدير وإنعاش"),
               ("cardiology", "أمراض القلب"), ("pulmonology", "أمراض الصدر"), ("neurology", "أمراض الأعصاب"), ("pediatrics", "طب الأطفال"),
               ("obstetrics_gynecology", "طب النساء والتوليد"), ("internal_medicine", "الطب الباطني"), ("endocrinology", "الغدد الصماء"),
               ("nephrology", "أمراض الكلى"), ("gastroenterology", "أمراض الجهاز الهضمي"), ("allergy_immunology", "الحساسية والمناعة"),
               ("infectious_diseases", "الأمراض المعدية"), ("dermatology_burns", "الجلد والحروق"), ("orthopedics", "جراحة العظام"),
               ("general_surgery", "الجراحة العامة"), ("psychiatry", "الطب النفسي"), ("toxicology", "علم السموم"), ("ophthalmology", "طب العيون"),
               ("ent", "أمراض الأنف والأذن والحنجرة")]
STATUS = [("pending", "في الانتظار"), ("approved", "مقبول"), ("rejected", "مرفوض"), ("suspended", "موقوف"), ("withdrawn", "منسحب")]
DECISIONS = {"approve": ("pending", "approved"), "reject": ("pending", "rejected"), "suspend": ("approved", "suspended"),
             "reinstate": ("suspended", "approved")}
DECISION_LABELS = [("approve", "قبول"), ("reject", "رفض"), ("suspend", "إيقاف"), ("reinstate", "إعادة"), ("withdraw", "انسحاب"),
                   ("review_again", "إعادة المراجعة"), ("appoint", "تعيين في اللجنة"), ("renew", "تجديد العضوية"), ("revoke", "إنهاء العضوية")]
MAX_PERIOD_DAYS = 730
MAX_START_DAYS = 365
FIX_FRESH_MIN = 15
FIX_MIN_INTERVAL_S = 20
TUNISIA_BBOX = (7.4, 30.0, 11.7, 37.6)
_DOCTOR_CHECKED = ("kind", "licence_no", "cp_staff_no", "governorate_id", "specialties")


# ---------------------------------------------------------------- pure rules
def normalize_list(value, choices):
    """A list of keys or labels (or a text split by commas) as the labels in the catalogue's order, and the unknown ones."""
    items = value if isinstance(value, (list, tuple)) else re.split(r"[،,\n]+", value or "")
    keys, labels = dict(choices), {v: k for k, v in choices}
    got, unknown = set(), []
    for item in (str(i).strip() for i in items):
        if not item:
            continue
        if item in keys:
            got.add(item)
        elif item in labels:
            got.add(labels[item])
        else:
            unknown.append(item)
    return "، ".join(label for k, label in choices if k in got), unknown


def keys_of(value, choices):
    labels = {v: k for k, v in choices}
    return [labels[s.strip()] for s in (value or "").split("،") if s.strip() in labels]


def normalize_phone(raw):
    value = re.sub(r"[\s.-]", "", raw or "")
    if re.fullmatch(r"\d{8}", value):
        value = "+216" + value
    elif value.startswith("00216"):
        value = "+" + value[2:]
    return value if re.fullmatch(r"\+216\d{8}", value) else None


def period_error(start, end, today):
    if start is None:
        return "بداية الفترة مطلوبة"
    if start > today + dt.timedelta(days=MAX_START_DAYS):
        return "تبدأ الفترة خلال سنة على الأكثر"
    if end is not None and (end < start or end > today + dt.timedelta(days=MAX_PERIOD_DAYS)):
        return "نهاية الفترة بعد بدايتها وخلال سنتين على الأكثر"
    return None


def in_period(start, end, day):
    return start is not None and start <= day and (end is None or day <= end)


def ready_until(now, hours, period_end):
    """The end of a readiness: never past the declared period (the end of its last day, Tunisian time)."""
    until = now + dt.timedelta(hours=hours)
    if period_end is not None:
        until = min(until, dt.datetime.combine(period_end + dt.timedelta(days=1), dt.time()) - dt.timedelta(hours=1))
    return until


def distance_m(lat1, lon1, lat2, lon2):
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371000 * math.asin(math.sqrt(h))


def coarse_distance(meters):
    """What the rooms see: to 50 m under 500 m, to 100 m beyond."""
    step = 50 if meters < 500 else 100
    return int(round(meters / step) * step)


def coarse_point(lat, lon):
    return round(lat, 3), round(lon, 3)


def in_tunisia(lat, lon):
    return TUNISIA_BBOX[1] <= lat <= TUNISIA_BBOX[3] and TUNISIA_BBOX[0] <= lon <= TUNISIA_BBOX[2]


def doctor_needs_review(old, new):
    """What the room checked changed (or the doctor came back): reviewed again before anything reaches him."""
    if old["status"] in ("rejected", "withdrawn"):
        return True
    return old["status"] == "approved" and any((old.get(k) or None) != (new.get(k) or None) for k in _DOCTOR_CHECKED)


def pick(candidates, requested):
    """The volunteers called: not engaged elsewhere, nearest first, twice the number requested (100 at most)."""
    free = sorted((c for c in candidates if not c["busy"]), key=lambda c: c["distance"])
    return free[: min(requested * 2, 100)]


# ---------------------------------------------------------------- who is who
def _apps(env):
    try:
        return json.loads(getattr(env.user, "apps", None) or "[]")
    except ValueError:
        return []


def is_staff(env):
    """The operations rooms (who hold the operations system) and the administrator; every other account is a citizen."""
    return env.user.is_admin or "opscentres" in _apps(env)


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


def _mine(env, model):
    if env.user.id is None or not getattr(env.user, "login", None) or is_staff(env):
        return None
    t = env.table(model)
    r = env.c.execute(sa.select(t.c.id).where(t.c.login == env.user.login).order_by(t.c.id.desc())).first()
    return r.id if r else None


def my_volunteer(env):
    return _mine(env, "citizens.volunteer")


def my_doctor(env):
    return _mine(env, "citizens.doctor")


def today_tn(env):
    return (env.now + dt.timedelta(hours=1)).date()


def _gov_scope(env, col):
    if is_central(env):
        return None
    return col == my_gov(env)


def _room(env, gov_id):
    if not is_staff(env) or not (is_central(env) or (gov_id is not None and gov_id == my_gov(env))):
        raise UserError("لغرفة عمليات الولاية", 403)


def _self(env, rec):
    if is_staff(env) or not rec.get("login") or rec["login"] != env.user.login:
        raise UserError("لصاحب الحساب وحده", 403)


def _date(v):
    return dt.date.fromisoformat(v) if isinstance(v, str) and v else v


def _review(env, subject, rid, decision, reason=None):
    env.create("citizens.review", {"_system": True, "subject": subject, f"{subject}_id": rid, "decision": decision,
                                   "reason": reason, "actor": env.user.name, "at": env.now})


# ---------------------------------------------------------------- volunteers
class Volunteer(Model):
    _name = "citizens.volunteer"
    _description = "متطوع"
    _rec_name = "name"
    _order = "status, name"
    _workflow = "status"
    _delete = "nobody"
    name = Char("الاسم", required=True)
    login = Char("حساب الدخول", help="حساب المواطن الذي يصرّح ويستعمل التطبيق؛ يبقى فارغا لمتطوع تسجله الغرفة")
    phone = Char("الهاتف", encrypted=True, search=False, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", required=True, help="تنادي غرفتها المتطوع وتراجع طلبه")
    skills = Char("المهارات", required=True, help="من القائمة: " + "، ".join(label for _, label in SKILLS))
    other_skill = Char("مهارة أخرى", encrypted=True, search=False, list=False)
    availability = Selection([("continuous", "متواصلة"), ("intermittent", "متقطعة")], "التوفر", required=True, default="intermittent")
    period_from = Date("بداية الفترة", required=True)
    period_to = Date("نهاية الفترة", list=False, help="سنتان على الأكثر")
    notes = Text("ملاحظات المتطوع", encrypted=True, list=False)
    status = Selection(STATUS, "الحالة", readonly=True, transitions={k: [] for k, _ in STATUS}, default="pending")
    review_reason = Char("سبب القرار", readonly=True, list=False)
    reviewed_by = Char("راجعه", readonly=True, list=False)
    reviewed_at = Datetime("وقت المراجعة", readonly=True, list=False)
    submitted_at = Datetime("وقت التصريح", readonly=True, list=False)
    location_consent = Selection(YES_NO, "موافقة مشاركة الموقع", readonly=True, default="no", list=False,
                                 help="يقرأ المتطوع ما يُشارَك ومع من ولكم من الوقت قبل أن يوافق")
    consent_at = Datetime("وقت الموافقة", readonly=True, list=False)
    ready_until = Datetime("جاهز إلى", readonly=True)
    lat = Float("الموقع التقريبي: العرض", readonly=True, list=False, help="مقرّب إلى نحو 100 م؛ الموقع الدقيق لا يراه غير المتطوع")
    lon = Float("الموقع التقريبي: الطول", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            return t.c.login == env.user.login if getattr(env.user, "login", None) else sa.false()
        return _gov_scope(env, t.c.governorate_id)

    @classmethod
    def _check(cls, env, m, rid=None):
        skills, unknown = normalize_list(m.get("skills"), SKILLS)
        if unknown:
            raise UserError(f"مهارة غير معروفة: {'، '.join(unknown)}", 400)
        if not skills:
            raise UserError("مهارة واحدة على الأقل", 400)
        m["skills"] = skills
        if "other" not in keys_of(skills, SKILLS):
            m["other_skill"] = None
        err = period_error(_date(m.get("period_from")), _date(m.get("period_to")), today_tn(env))
        if err:
            raise UserError(err, 400)
        if m.get("phone"):
            p = normalize_phone(m["phone"])
            if not p:
                raise UserError("الهاتف: رقم تونسي من 8 أرقام", 400)
            m["phone"] = p
        if m.get("login"):
            t = env.table(cls._name)
            q = sa.select(t.c.id).where(t.c.login == m["login"])
            if rid:
                q = q.where(t.c.id != rid)
            if env.c.execute(q).first():
                raise UserError("لهذا الحساب تصريح تطوع من قبل", 409)
        return m

    @classmethod
    def on_create(cls, env, vals):
        if is_staff(env):
            _room(env, vals.get("governorate_id"))
        else:
            vals["login"] = env.user.login
        vals = cls._check(env, vals)
        vals.update(status="pending", submitted_at=env.now, location_consent="no", ready_until=None, lat=None, lon=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if is_staff(env):
            _room(env, rec["governorate_id"])
            if "governorate_id" in vals:
                _room(env, vals["governorate_id"])
        else:
            _self(env, rec)
            vals.pop("login", None)
            if rec["status"] == "suspended":
                raise UserError("تصريح موقوف: تراجعه الغرفة", 409)
        m = cls._check(env, {**rec, **vals}, rec["id"])
        vals = {k: m[k] for k in vals}
        if "skills" in vals:
            vals["skills"] = m["skills"]
        if "other_skill" in m and m["other_skill"] is None:
            vals["other_skill"] = None
        again = rec["status"] in ("rejected", "withdrawn") or (rec["status"] == "approved" and m["skills"] != rec["skills"])
        if again:
            vals.update(status="pending", submitted_at=env.now, review_reason=None, ready_until=None, lat=None, lon=None)
            env._citizens_again = rec["id"]
        elif not in_period(_date(m["period_from"]), _date(m["period_to"]), today_tn(env)) and rec["ready_until"]:
            vals.update(ready_until=None, lat=None, lon=None)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if getattr(env, "_citizens_again", None) == rec["id"]:
            env._citizens_again = None
            _drop_presence(env, rec["id"])
            _review(env, "volunteer", rec["id"], "review_again", "تغيّرت المهارات" if old["status"] == "approved" else None)
            env.post(cls._name, rec["id"], "review", "يُراجع التصريح من جديد قبل أي نداء")

    def _decide(cls, env, rec, decision, reason):
        _room(env, rec["governorate_id"])
        if decision in ("reject", "suspend") and not (reason or "").strip():
            raise UserError("اذكر السبب", 400)
        new = DECISIONS[decision][1]
        vals = {"reviewed_by": env.user.name, "reviewed_at": env.now, "review_reason": reason}
        if new != "approved":
            vals.update(ready_until=None, lat=None, lon=None)
            _drop_presence(env, rec["id"])
        env.write(cls._name, rec["id"], vals, hooks=False)
        env.set_state(cls._name, rec["id"], new, reason, check=False)
        _review(env, "volunteer", rec["id"], decision, reason)

    @action("قبول", states=["pending"])
    def approve(cls, env, rec):
        cls._decide(cls, env, rec, "approve", None)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        cls._decide(cls, env, rec, "reject", reason)

    @action("إيقاف", states=["approved"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def suspend(cls, env, rec, reason):
        cls._decide(cls, env, rec, "suspend", reason)

    @action("إعادة", states=["suspended"])
    def reinstate(cls, env, rec):
        cls._decide(cls, env, rec, "reinstate", None)

    @action("الانسحاب", states=["pending", "approved"], danger=True, confirm="ينتهي الاستعداد ويُحذف الموقع")
    def withdraw(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"ready_until": None, "lat": None, "lon": None}, hooks=False)
        _drop_presence(env, rec["id"])
        env.set_state(cls._name, rec["id"], "withdrawn", None, check=False)
        _review(env, "volunteer", rec["id"], "withdraw")

    @action("الموافقة على مشاركة الموقع", when={"location_consent": ["no"]},
            confirm="يُشارَك موقعك مع غرفة عمليات ولايتك وحدها، مقرّبا إلى نحو 100 م، ما دمت «جاهزا» فقط؛ تسحب الموافقة متى شئت")
    def give_consent(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"location_consent": "yes", "consent_at": env.now}, hooks=False)

    @action("سحب موافقة الموقع", when={"location_consent": ["yes"]}, danger=True)
    def withdraw_consent(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"location_consent": "no", "consent_at": None, "ready_until": None, "lat": None, "lon": None},
                  hooks=False)
        _drop_presence(env, rec["id"])
        env.post(cls._name, rec["id"], "ready", "سُحبت موافقة الموقع: حُذف الموقع وانتهى الاستعداد")

    @action("جاهز", states=["approved"], params=[{"name": "hours", "string": "لكم ساعة", "kind": "integer", "required": True}])
    def ready(cls, env, rec, hours):
        _self(env, rec)
        hours = int(hours)
        top = int(env.setting("citizens.ready_max_hours", 12))
        if not 1 <= hours <= top:
            raise UserError(f"من ساعة إلى {top} ساعة", 400)
        if rec["location_consent"] != "yes":
            raise UserError("الموافقة على مشاركة الموقع أولا", 409)
        if not in_period(rec["period_from"], rec["period_to"], today_tn(env)):
            raise UserError("خارج فترة التطوع", 409)
        fix = presence_of(env, rec["id"])
        if fix is None or fix["at"] < env.now - dt.timedelta(minutes=FIX_FRESH_MIN):
            raise UserError("الموقع الحالي مطلوب", 409)
        until = ready_until(env.now, hours, rec["period_to"])
        lat, lon = coarse_point(fix["lat"], fix["lon"])
        env.write(cls._name, rec["id"], {"ready_until": until, "lat": lat, "lon": lon}, hooks=False)
        env.post(cls._name, rec["id"], "ready", f"جاهز إلى {(until + dt.timedelta(hours=1)):%Y-%m-%d %H:%M}")

    @action("لست جاهزا", when={"ready_until": "set"})
    def not_ready(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"ready_until": None, "lat": None, "lon": None}, hooks=False)
        env.post(cls._name, rec["id"], "ready", "انتهى الاستعداد")


def presence_of(env, vid):
    t = env.table("citizens.presence")
    r = env.c.execute(sa.select(t).where(t.c.volunteer_id == vid)).first()
    return dict(r._mapping) if r else None


def _drop_presence(env, vid):
    env.c.execute(sa.delete(env.table("citizens.presence")).where(env.table("citizens.presence").c.volunteer_id == vid))


def is_ready(rec, now):
    return rec["status"] == "approved" and rec["ready_until"] is not None and rec["ready_until"] > now


class Presence(Model):
    """The volunteer's exact position, read by himself only (and by the call-out, to measure the distance)."""
    _name = "citizens.presence"
    _description = "موقع المتطوع"
    _rec_name = "volunteer_id"
    volunteer_id = Many2one("citizens.volunteer", "المتطوع", readonly=True)
    lat = Float("خط العرض", required=True)
    lon = Float("خط الطول", required=True)
    accuracy_m = Integer("الدقة (م)")
    at = Datetime("الوقت", readonly=True)

    @classmethod
    def scope(cls, env):
        mine = my_volunteer(env)
        return env.table(cls._name).c.volunteer_id == mine if mine else sa.false()

    @classmethod
    def _check(cls, env, vid, lat, lon):
        vol = env.get("citizens.volunteer", vid)
        if vol["location_consent"] != "yes":
            raise UserError("الموافقة على مشاركة الموقع أولا", 409)
        if lat is None or lon is None or not in_tunisia(float(lat), float(lon)):
            raise UserError("موقع خارج البلاد", 400)
        return vol

    @classmethod
    def on_create(cls, env, vals):
        vid = my_volunteer(env)
        if not vid:
            raise UserError("للمتطوع وحده", 403)
        if presence_of(env, vid):
            raise UserError("موقعك مسجل: حدّثه", 409)
        cls._check(env, vid, vals.get("lat"), vals.get("lon"))
        vals.update(volunteer_id=vid, at=env.now)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["at"] and (env.now - rec["at"]).total_seconds() < FIX_MIN_INTERVAL_S:
            raise UserError("تحديث الموقع كل 20 ثانية على الأكثر", 429)
        vals.pop("volunteer_id", None)
        cls._check(env, rec["volunteer_id"], vals.get("lat", rec["lat"]), vals.get("lon", rec["lon"]))
        vals["at"] = env.now
        return vals

    @classmethod
    def after_create(cls, env, rec):
        cls._follow(env, rec)

    @classmethod
    def after_write(cls, env, rec, old):
        cls._follow(env, rec)

    @classmethod
    def _follow(cls, env, rec):
        vol = env.get("citizens.volunteer", rec["volunteer_id"])
        if is_ready(vol, env.now):
            lat, lon = coarse_point(rec["lat"], rec["lon"])
            env.write("citizens.volunteer", vol["id"], {"lat": lat, "lon": lon}, hooks=False)


# ---------------------------------------------------------------- call-outs
def _busy(env):
    t, c = env.table("citizens.target"), env.table("citizens.callout")
    return {r.volunteer_id for r in env.c.execute(
        sa.select(t.c.volunteer_id).join(c, c.c.id == t.c.callout_id)
        .where(t.c.status == "accepted", c.c.status.in_(("open", "filled"))))}


def candidates(env, gov_id, skill, lat, lon, radius_km):
    """The ready volunteers of the governorate with the skill, within the radius (exact distance, never shown)."""
    v, p = env.table("citizens.volunteer"), env.table("citizens.presence")
    today, label = today_tn(env), dict(SKILLS)[skill]
    busy = _busy(env)
    out = []
    for r in env.c.execute(sa.select(v.c.id, v.c.skills, v.c.period_from, v.c.period_to, p.c.lat, p.c.lon).join(p, p.c.volunteer_id == v.c.id)
                           .where(v.c.status == "approved", v.c.ready_until > env.now, v.c.governorate_id == gov_id)):
        if label not in (r.skills or "").split("، ") or not in_period(r.period_from, r.period_to, today):
            continue
        d = distance_m(lat, lon, r.lat, r.lon)
        if d <= radius_km * 1000:
            out.append({"id": r.id, "distance": d, "busy": r.id in busy})
    return out


class Callout(Model):
    _name = "citizens.callout"
    _description = "نداء متطوعين"
    _rec_name = "ref"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    ref = Char("المرجع", readonly=True)
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    skill = Selection(SKILLS, "المهارة", required=True)
    requested = Integer("العدد المطلوب", required=True, default=2)
    radius_km = Integer("نصف القطر (كم)", required=True, default=10)
    message = Text("الرسالة", help="ما يقرؤه المتطوع في التطبيق: أين يلتحق وبمن")
    governorate_id = Many2one("base.governorate", "الغرفة المنادية", readonly=True)
    status = Selection([("open", "مفتوح"), ("filled", "مكتمل"), ("cancelled", "ملغى"), ("closed", "مغلق")], "الحالة", readonly=True,
                       transitions={k: [] for k in ("open", "filled", "cancelled", "closed")}, default="open")
    sent = Integer("أُرسل إلى", readonly=True)
    accepted = Integer("قبلوا", readonly=True)
    created_by = Char("نادى", readonly=True, list=False)
    closed_at = Datetime("وقت الغلق", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            mine = my_volunteer(env)
            g = env.table("citizens.target")
            return t.c.id.in_(sa.select(g.c.callout_id).where(g.c.volunteer_id == mine)) if mine else sa.false()
        return _gov_scope(env, t.c.governorate_id)

    @classmethod
    def on_create(cls, env, vals):
        gid = my_gov(env) if is_staff(env) and not env.user.is_admin else None
        if not gid:
            raise UserError("تنادي الغرف الجهوية متطوعي ولايتها؛ الغرفة المركزية لا تنادي", 403)
        inc = env.get("opscentres.incident", vals.get("incident_id"), scoped=True)
        if inc is None:
            raise UserError("الحادث غير موجود", 404)
        if inc["status"] != "open":
            raise UserError("الحادث ليس مفتوحا", 409)
        if inc.get("lat") is None or inc.get("lon") is None:
            raise UserError("موقع الحادث مطلوب لقياس المسافات", 409)
        req, rad = int(vals.get("requested") or 0), int(vals.get("radius_km") or 0)
        if not 1 <= req <= 50 or not 1 <= rad <= 50:
            raise UserError("العدد من 1 إلى 50 ونصف القطر من 1 إلى 50 كم", 400)
        chosen = pick(candidates(env, gid, vals.get("skill"), inc["lat"], inc["lon"], rad), req)
        if not chosen:
            raise UserError("لا متطوع جاهز بهذه المهارة في نصف القطر", 409)
        env._citizens_chosen = chosen
        t = env.table(cls._name)
        year = today_tn(env).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.ref.like(f"CO-{year}-%"))).scalar() or 0
        vals.update(ref=f"CO-{year}-{n + 1:04d}", governorate_id=gid, status="open", sent=len(chosen), accepted=0, created_by=env.user.name)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        for c in env._citizens_chosen:
            env.create("citizens.target", {"_system": True, "callout_id": rec["id"], "volunteer_id": c["id"],
                                           "distance_m": coarse_distance(c["distance"])})
        env.post("opscentres.incident", rec["incident_id"], "callout",
                 f"نداء متطوعين {rec['ref']}: {dict(SKILLS)[rec['skill']]}، المطلوب {rec['requested']}، أُرسل إلى {rec['sent']}",
                 {"callout_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] in ("cancelled", "closed"):
            raise UserError("نداء مغلق", 409)
        _room(env, rec["governorate_id"])
        for k in ("incident_id", "skill", "radius_km"):
            if k in vals and vals[k] != rec[k]:
                raise UserError("لا يتغير حادث النداء ولا مهارته ولا نصف قطره: أطلق نداء جديدا", 409)
        if "requested" in vals and not 1 <= int(vals["requested"] or 0) <= 50:
            raise UserError("العدد من 1 إلى 50", 400)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if rec["requested"] != old["requested"]:
            refresh(env, rec["id"])

    def _end(cls, env, rec, new, note):
        _room(env, rec["governorate_id"])
        t = env.table("citizens.target")
        env.c.execute(sa.update(t).where((t.c.callout_id == rec["id"]) & (t.c.status == "sent")).values(status="expired"))
        env.write(cls._name, rec["id"], {"closed_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], new, note, check=False)
        env.post("opscentres.incident", rec["incident_id"], "callout",
                 f"نداء المتطوعين {rec['ref']}: {'أُلغي' if new == 'cancelled' else 'أُغلق'}" + (f" ({note})" if note else ""), {"callout_id": rec["id"]})

    @action("إلغاء النداء", states=["open", "filled"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        cls._end(cls, env, rec, "cancelled", reason)

    @action("غلق النداء", states=["open", "filled"])
    def close(cls, env, rec):
        cls._end(cls, env, rec, "closed", None)


def refresh(env, cid):
    """The count of those who accepted; filled when enough, open again when one withdraws."""
    t = env.table("citizens.target")
    rec = env.get("citizens.callout", cid)
    n = env.c.execute(sa.select(sa.func.count()).select_from(t).where((t.c.callout_id == cid) & t.c.status.in_(("accepted", "arrived")))).scalar()
    env.write("citizens.callout", cid, {"accepted": n}, hooks=False)
    if rec["status"] == "open" and n >= rec["requested"]:
        env.c.execute(sa.update(t).where((t.c.callout_id == cid) & (t.c.status == "sent")).values(status="expired"))
        env.set_state("citizens.callout", cid, "filled", f"{n}/{rec['requested']}", check=False)
    elif rec["status"] == "filled" and n < rec["requested"]:
        env.set_state("citizens.callout", cid, "open", f"{n}/{rec['requested']}", check=False)


class Target(Model):
    _name = "citizens.target"
    _description = "متطوع منادى"
    _rec_name = "volunteer_id"
    _order = "callout_id desc, distance_m"
    _workflow = "status"
    _delete = "nobody"
    callout_id = Many2one("citizens.callout", "النداء", readonly=True)
    volunteer_id = Many2one("citizens.volunteer", "المتطوع", readonly=True)
    distance_m = Integer("المسافة (م)", readonly=True, help="مقرّبة إلى 50 م دون 500 م وإلى 100 م بعدها")
    status = Selection([("sent", "أُرسل"), ("accepted", "قبل"), ("declined", "اعتذر"), ("expired", "انتهى"), ("arrived", "وصل")], "الحالة",
                       readonly=True, transitions={k: [] for k in ("sent", "accepted", "declined", "expired", "arrived")}, default="sent")
    eta_minutes = Integer("دقائق الوصول", readonly=True)
    responded_at = Datetime("وقت الرد", readonly=True, list=False)
    arrived_at = Datetime("وقت الوصول", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            mine = my_volunteer(env)
            return t.c.volunteer_id == mine if mine else sa.false()
        if is_central(env):
            return None
        c = env.table("citizens.callout")
        return t.c.callout_id.in_(sa.select(c.c.id).where(c.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُنادى المتطوع مع النداء", 409)
        vals["status"] = "sent"
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يتغير بالرد والوصول", 409)

    def _own(cls, env, rec):
        if my_volunteer(env) != rec["volunteer_id"]:
            raise UserError("للمتطوع المنادى وحده", 403)
        return env.get("citizens.callout", rec["callout_id"]), env.get("citizens.volunteer", rec["volunteer_id"])

    @action("أقبل", states=["sent", "declined", "expired", "accepted"],
            params=[{"name": "eta_minutes", "string": "أصل بعد (دقيقة)", "kind": "integer", "required": True}])
    def accept(cls, env, rec, eta_minutes):
        co, vol = cls._own(cls, env, rec)
        eta = int(eta_minutes)
        if not 1 <= eta <= 600:
            raise UserError("دقائق الوصول من 1 إلى 600", 400)
        if rec["status"] == "accepted":
            env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(eta_minutes=eta))
            return
        if co["status"] != "open":
            raise UserError("النداء مغلق أو مكتمل", 409)
        if vol["status"] != "approved":
            raise UserError("تصريح غير مقبول", 409)
        env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(eta_minutes=eta, responded_at=env.now))
        env.set_state(cls._name, rec["id"], "accepted", f"{eta} د", check=False)
        env.post("opscentres.incident", co["incident_id"], "callout", f"{vol['name']} قبل نداء {co['ref']}: يصل بعد {eta} د",
                 {"callout_id": co["id"], "target_id": rec["id"]})
        refresh(env, co["id"])

    @action("أعتذر", states=["sent", "accepted"], danger=True)
    def decline(cls, env, rec):
        co, vol = cls._own(cls, env, rec)
        env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(responded_at=env.now))
        env.set_state(cls._name, rec["id"], "declined", None, check=False)
        env.post("opscentres.incident", co["incident_id"], "callout", f"{vol['name']} اعتذر عن نداء {co['ref']}",
                 {"callout_id": co["id"], "target_id": rec["id"]})
        if co["status"] in ("open", "filled"):
            refresh(env, co["id"])

    @action("وصل إلى المكان", states=["accepted"])
    def arrived(cls, env, rec):
        co = env.get("citizens.callout", rec["callout_id"])
        _room(env, co["governorate_id"])
        env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(arrived_at=env.now))
        env.set_state(cls._name, rec["id"], "arrived", None, check=False)
        env.post("opscentres.incident", co["incident_id"], "callout",
                 f"{env.display('citizens.volunteer', rec['volunteer_id'])} وصل إلى المكان ({co['ref']})", {"callout_id": co["id"], "target_id": rec["id"]})


# ---------------------------------------------------------------- doctors
class Doctor(Model):
    _name = "citizens.doctor"
    _description = "طبيب"
    _rec_name = "name"
    _order = "status, name"
    _workflow = "status"
    _delete = "nobody"
    name = Char("الاسم", required=True)
    login = Char("حساب الدخول", help="حساب الطبيب الذي يصرّح ويستعمل التطبيق")
    phone = Char("الهاتف", encrypted=True, search=False, list=False)
    kind = Selection([("volunteer", "طبيب متطوع"), ("civil_protection", "طبيب الحماية المدنية")], "الصنف", required=True, default="volunteer")
    specialties = Char("الاختصاصات", required=True, help="من القائمة: " + "، ".join(label for _, label in SPECIALTIES))
    licence_no = Char("رقم الترسيم بالهيئة", encrypted=True, search=False, list=False)
    workplace = Char("مكان العمل", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", required=True, help="ولاية مكان العمل لا السكن")
    cp_unit = Char("وحدة الحماية المدنية", list=False)
    cp_staff_no = Char("المعرف الوظيفي", encrypted=True, search=False, list=False)
    terms = Selection(YES_NO, "قبول شروط الاستعمال", required=True, list=False)
    status = Selection(STATUS, "الحالة", readonly=True, transitions={k: [] for k, _ in STATUS}, default="pending")
    review_reason = Char("سبب القرار", readonly=True, list=False)
    reviewed_by = Char("راجعه", readonly=True, list=False)
    submitted_at = Datetime("وقت التصريح", readonly=True, list=False)
    available_until = Datetime("متاح إلى", readonly=True)
    committee_since = Datetime("عضو اللجنة الطبية منذ", readonly=True, list=False)
    committee_until = Datetime("عضو اللجنة الطبية إلى", readonly=True)
    committee_by = Char("عيّنه", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            return t.c.login == env.user.login if getattr(env.user, "login", None) else sa.false()
        return _gov_scope(env, t.c.governorate_id)

    @classmethod
    def _check(cls, env, m, rid=None):
        sp, unknown = normalize_list(m.get("specialties"), SPECIALTIES)
        if unknown:
            raise UserError(f"اختصاص غير معروف: {'، '.join(unknown)}", 400)
        if not sp:
            raise UserError("اختصاص واحد على الأقل", 400)
        m["specialties"] = sp
        if m.get("terms") != "yes":
            raise UserError("قبول شروط الاستعمال مطلوب", 400)
        if m.get("kind") == "civil_protection":
            if not (m.get("cp_unit") and m.get("cp_staff_no")):
                raise UserError("الوحدة والمعرف الوظيفي لطبيب الحماية المدنية", 400)
        else:
            m["cp_unit"] = m["cp_staff_no"] = None
        if m.get("phone"):
            p = normalize_phone(m["phone"])
            if not p:
                raise UserError("الهاتف: رقم تونسي من 8 أرقام", 400)
            m["phone"] = p
        if m.get("login"):
            t = env.table(cls._name)
            q = sa.select(t.c.id).where(t.c.login == m["login"])
            if rid:
                q = q.where(t.c.id != rid)
            if env.c.execute(q).first():
                raise UserError("لهذا الحساب تصريح طبيب من قبل", 409)
        return m

    @classmethod
    def on_create(cls, env, vals):
        if is_staff(env):
            _room(env, vals.get("governorate_id"))
        else:
            vals["login"] = env.user.login
        vals = cls._check(env, vals)
        vals.update(status="pending", submitted_at=env.now, available_until=None, committee_since=None, committee_until=None, committee_by=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if is_staff(env):
            _room(env, rec["governorate_id"])
        else:
            _self(env, rec)
            vals.pop("login", None)
            if rec["status"] == "suspended":
                raise UserError("تصريح موقوف: تراجعه الغرفة", 409)
        m = cls._check(env, {**rec, **vals}, rec["id"])
        vals = {k: m[k] for k in vals}
        for k in ("cp_unit", "cp_staff_no"):
            if m[k] is None and rec.get(k) is not None:
                vals[k] = None
        if doctor_needs_review(rec, m):
            vals.update(status="pending", submitted_at=env.now, review_reason=None, available_until=None,
                        committee_since=None, committee_until=None, committee_by=None)
            env._citizens_again = ("doctor", rec["id"])
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if getattr(env, "_citizens_again", None) == ("doctor", rec["id"]):
            env._citizens_again = None
            _review(env, "doctor", rec["id"], "review_again", "تغيّر ما راجعته الغرفة" if old["status"] == "approved" else None)
            env.post(cls._name, rec["id"], "review", "يُراجع الطبيب من جديد")

    def _decide(cls, env, rec, decision, reason):
        _room(env, rec["governorate_id"])
        if decision in ("reject", "suspend") and not (reason or "").strip():
            raise UserError("اذكر السبب", 400)
        new = DECISIONS[decision][1]
        vals = {"reviewed_by": env.user.name, "review_reason": reason}
        if new != "approved":
            vals.update(available_until=None, committee_since=None, committee_until=None, committee_by=None)
        env.write(cls._name, rec["id"], vals, hooks=False)
        env.set_state(cls._name, rec["id"], new, reason, check=False)
        _review(env, "doctor", rec["id"], decision, reason)

    @action("قبول", states=["pending"])
    def approve(cls, env, rec):
        cls._decide(cls, env, rec, "approve", None)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        cls._decide(cls, env, rec, "reject", reason)

    @action("إيقاف", states=["approved"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def suspend(cls, env, rec, reason):
        cls._decide(cls, env, rec, "suspend", reason)

    @action("إعادة", states=["suspended"])
    def reinstate(cls, env, rec):
        cls._decide(cls, env, rec, "reinstate", None)

    @action("الانسحاب", states=["pending", "approved", "suspended"], danger=True, confirm="تُحذف أرقامك المهنية ويبقى سجل القرارات")
    def withdraw(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"licence_no": None, "cp_staff_no": None, "available_until": None,
                                         "committee_since": None, "committee_until": None, "committee_by": None}, hooks=False)
        env.set_state(cls._name, rec["id"], "withdrawn", None, check=False)
        _review(env, "doctor", rec["id"], "withdraw")

    @action("متاح", states=["approved"], params=[{"name": "hours", "string": "لكم ساعة", "kind": "integer", "required": True}])
    def available(cls, env, rec, hours):
        _self(env, rec)
        hours = int(hours)
        if not 1 <= hours <= 72:
            raise UserError("من ساعة إلى 72 ساعة", 400)
        env.write(cls._name, rec["id"], {"available_until": env.now + dt.timedelta(hours=hours)}, hooks=False)

    @action("غير متاح", when={"available_until": "set"})
    def unavailable(cls, env, rec):
        _self(env, rec)
        env.write(cls._name, rec["id"], {"available_until": None}, hooks=False)

    @action("التعيين في اللجنة الطبية", states=["approved"], admin=True,
            params=[{"name": "months", "string": "لكم شهر", "kind": "integer", "required": True}])
    def appoint(cls, env, rec, months):
        if rec["kind"] != "civil_protection":
            raise UserError("اللجنة لأطباء الحماية المدنية المقبولين", 409)
        if rec.get("login") and rec["login"] == env.user.login:
            raise UserError("لا يعيّن المدير نفسه: النفاذ إلى الملفات يحتاج شخصا ثانيا", 403)
        months = int(months)
        if not 1 <= months <= 36:
            raise UserError("من شهر إلى 36 شهرا", 400)
        renewal = rec["committee_until"] is not None and rec["committee_until"] > env.now
        vals = {"committee_until": env.now + dt.timedelta(days=30 * months), "committee_by": env.user.name}
        if not renewal:
            t = env.table(cls._name)
            n = env.c.execute(sa.select(sa.func.count()).select_from(t).where((t.c.status == "approved") & (t.c.committee_until > env.now))).scalar()
            top = int(env.setting("citizens.committee_max", 7))
            if n >= top:
                raise UserError(f"اللجنة مكتملة ({top} أعضاء)", 409)
            vals["committee_since"] = env.now
        env.write(cls._name, rec["id"], vals, hooks=False)
        _review(env, "doctor", rec["id"], "renew" if renewal else "appoint", f"{months} شهرا")

    @action("إنهاء العضوية", when={"committee_until": "set"}, admin=True, danger=True,
            params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def revoke(cls, env, rec, reason):
        env.write(cls._name, rec["id"], {"committee_since": None, "committee_until": None, "committee_by": None}, hooks=False)
        _review(env, "doctor", rec["id"], "revoke", reason)


class Review(Model):
    """The reviews' log: every decision on a volunteer or a doctor, by whom, when, and why."""
    _name = "citizens.review"
    _description = "قرار مراجعة"
    _rec_name = "decision"
    _order = "at desc, id desc"
    _delete = "nobody"
    subject = Selection([("volunteer", "متطوع"), ("doctor", "طبيب")], "يخص", readonly=True)
    volunteer_id = Many2one("citizens.volunteer", "المتطوع", readonly=True)
    doctor_id = Many2one("citizens.doctor", "الطبيب", readonly=True)
    decision = Selection(DECISION_LABELS, "القرار", readonly=True)
    reason = Char("السبب", readonly=True)
    actor = Char("صاحب القرار", readonly=True)
    at = Datetime("الوقت", readonly=True)

    @classmethod
    def scope(cls, env):
        t, v, d = env.table(cls._name), env.table("citizens.volunteer"), env.table("citizens.doctor")
        cv, cd = Volunteer.scope(env), Doctor.scope(env)
        if cv is None and cd is None:
            return None
        return sa.or_(t.c.volunteer_id.in_(sa.select(v.c.id).where(cv if cv is not None else sa.true())),
                      t.c.doctor_id.in_(sa.select(d.c.id).where(cd if cd is not None else sa.true())))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُسجَّل مع القرار", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("سجل القرارات لا يُعدَّل", 409)


# ---------------------------------------------------------------- periodic
def tick(env):
    """Every quarter of an hour: the readiness ended (time or period), the availability ended, the committee terms ended."""
    out = {"ready": 0, "available": 0, "committee": 0}
    v, d = env.table("citizens.volunteer"), env.table("citizens.doctor")
    today = today_tn(env)
    for r in env.c.execute(sa.select(v.c.id, v.c.ready_until, v.c.period_from, v.c.period_to).where(v.c.ready_until.is_not(None))).fetchall():
        if r.ready_until <= env.now or not in_period(r.period_from, r.period_to, today):
            env.write("citizens.volunteer", r.id, {"ready_until": None, "lat": None, "lon": None}, hooks=False)
            out["ready"] += 1
    out["available"] = env.c.execute(sa.update(d).where(d.c.available_until <= env.now).values(available_until=None)).rowcount
    for r in env.c.execute(sa.select(d.c.id).where(d.c.committee_until <= env.now)).fetchall():
        env.write("citizens.doctor", r.id, {"committee_since": None, "committee_until": None, "committee_by": None}, hooks=False)
        env.post("citizens.doctor", r.id, "committee", "انتهت العضوية في اللجنة الطبية")
        out["committee"] += 1
    return out
