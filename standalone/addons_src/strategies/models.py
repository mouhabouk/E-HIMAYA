"""الاستراتيجيات: قائمة الاستراتيجيات والمراجع، البرامج الموسمية بنقاطها ونسخها، إجراءات البرامج، والتأمينات.

The depth of the e-Himaya strategies, programmes and securings modules (services/api/app/modules/strategies,
programmes; phases S, L2 and OS21) rebuilt as an independent system:

* The strategies menu: items the system administrator adds (a national strategy, a programme, a reference), each with
  its own page or a link, open to every room or to the central or the regional rooms only, in an order.
* Seasonal programmes (summer beaches, forest fire season, ...): validity dates, points with their governorate,
  place, staff and lifeguards, supervisor (phone encrypted) and status. Checks drop nothing silently: a point outside
  Tunisia or a reference used twice is refused; a point without a position, or with more lifeguards deployed than
  planned, keeps a warning. The totals are summed from the points and compared with the totals the file stated. The
  central room approves a programme; it then runs between its dates and ends by itself; every change to the points of
  an approved programme makes a new version, with what changed written field by field on the programme's timeline.
  A regional room sees and follows the points of its own governorate.
* The actions of a programme: owner, deadline, progress; late by itself when the deadline passes.
* Securings of the operations room: a preventive presence (raised to a large event with its reasons, and back), a
  drill, an awareness seminar; agents and vehicles, the commander, the log and the cases on site while it runs; the
  closing takes the report, frozen with its SHA-256 digest, which anyone may check again later.
"""

import datetime as dt
import hashlib
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
TUNIS_OFFSET = dt.timedelta(hours=1)
BOX = (30.0, 37.6, 7.4, 11.7)
KINDS = [("summer_beaches", "موسم الاصطياف والشواطئ"), ("forest_fires", "موسم حرائق الغابات"), ("ramadan", "شهر رمضان"),
         ("exams", "الامتحانات الوطنية"), ("winter", "موسم الأمطار والبرد"), ("other", "برنامج آخر")]
POINT_KINDS = [("beach_post", "مركز حراسة شاطئ"), ("forest_watch", "مركز مراقبة غابية"), ("advanced_post", "مركز متقدم"),
               ("first_aid", "نقطة إسعاف"), ("checkpoint", "نقطة تمركز"), ("other", "أخرى")]
POINT_STATUS = [("open", "مفتوحة"), ("closed", "مغلقة"), ("postponed", "مؤجلة")]
SECURING_KINDS = [("presence", "حضور وقائي"), ("drill", "تمرين"), ("seminar", "ندوة تحسيسية")]
TRACKED = ("name", "kind", "governorate_id", "lat", "lon", "staff", "lifeguards_planned", "lifeguards_deployed", "supervisor", "status")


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


def today(env):
    return (env.now + TUNIS_OFFSET).date()


def _date(v):
    if isinstance(v, str) and v:
        return dt.date.fromisoformat(v)
    return v or None


def _dtm(v):
    if isinstance(v, str) and v:
        v = dt.datetime.fromisoformat(v)
    if isinstance(v, dt.datetime) and v.tzinfo is not None:
        v = v.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return v or None


def _int(v, name, lo=0, hi=100000):
    if v in (None, ""):
        return None
    try:
        n = int(v)
    except (TypeError, ValueError):
        raise UserError(f"{name}: عدد صحيح", 400) from None
    if not lo <= n <= hi:
        raise UserError(f"{name} بين {lo} و{hi}", 400)
    return n


# ================================================================ pure functions
def position_check(lat, lon):
    """None, or why the position is refused (both or none, inside Tunisia)."""
    if lat in (None, "") and lon in (None, ""):
        return None
    if lat in (None, "") or lon in (None, ""):
        return "خط العرض وخط الطول معا"
    if not (BOX[0] <= float(lat) <= BOX[1] and BOX[2] <= float(lon) <= BOX[3]):
        return "الموقع خارج البلاد التونسية"
    return None


def warnings_of(p):
    out = []
    if p.get("lat") in (None, "") or p.get("lon") in (None, ""):
        out.append("دون موقع بعد")
    if (p.get("lifeguards_deployed") or 0) > (p.get("lifeguards_planned") or 0):
        out.append("منقذون أكثر من المبرمج")
    return "؛ ".join(out) or None


def diff(old, new, labels, shown=None):
    """What changed in a point, field by field: «الحالة: مفتوحة ← مغلقة» (``shown``: field -> {value: label})."""
    shown = shown or {}
    out = []
    for k in TRACKED:
        a, b = old.get(k), new.get(k)
        if a != b and k in new:
            a, b = shown.get(k, {}).get(a, a), shown.get(k, {}).get(b, b)
            out.append(f"{labels.get(k, k)}: {'—' if a in (None, '') else a} ← {'—' if b in (None, '') else b}")
    return out


def digest(fields):
    return hashlib.sha256("\x1f".join("" if f is None else str(f) for f in fields).encode()).hexdigest()


# ================================================================ the strategies menu
class Item(Model):
    _name = "strategies.item"
    _description = "عنصر الاستراتيجيات"
    _rec_name = "name"
    _order = "position, id"
    _delete = "admin"
    key = Char("المفتاح", required=True, help="حروف لاتينية صغيرة وأرقام: national_strategy")
    name = Char("العنصر", required=True)
    summary = Char("الملخص")
    body = Text("الصفحة", list=False, help="نص الصفحة؛ أو رابط")
    link = Char("الرابط", list=False, help="رابط موقع رسمي (https://) أو صفحة في المنظومة (/#/app/...)")
    audience = Selection([("all", "كل الغرف"), ("central", "الغرفة المركزية"), ("regional", "الغرف الجهوية")], "لمن", default="all")
    position = Integer("الترتيب", default=0)
    active = Selection([("yes", "ظاهر"), ("no", "مخفي")], "الحالة", default="yes")

    @classmethod
    def scope(cls, env):
        if env.user.is_admin:
            return None
        t = env.table(cls._name)
        return (t.c.active == "yes") & t.c.audience.in_(("all", "central" if is_central(env) else "regional"))

    @classmethod
    def _check(cls, env, m, rid=None):
        if not env.user.is_admin:
            raise UserError("قائمة الاستراتيجيات لمدير النظام", 403)
        if not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", m.get("key") or ""):
            raise UserError("المفتاح: حروف لاتينية صغيرة وأرقام", 400)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.key == m["key"]) & (t.c.id != (rid or 0)))).first():
            raise UserError("المفتاح مستعمل", 409)
        link = (m.get("link") or "").strip()
        if not link and not (m.get("body") or "").strip():
            raise UserError("صفحة أو رابط", 400)
        if link and not re.fullmatch(r"(https://[^\s]+|/[^\s]*)", link):
            raise UserError("الرابط: https:// أو صفحة في المنظومة تبدأ بـ /", 400)

    @classmethod
    def on_create(cls, env, vals):
        cls._check(env, vals)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._check(env, {**rec, **vals}, rec["id"])
        return vals


# ================================================================ seasonal programmes
class Programme(Model):
    _name = "strategies.programme"
    _description = "برنامج موسمي"
    _rec_name = "name"
    _order = "valid_from desc, id desc"
    _workflow = "state"
    _kanban = "state"
    _delete = "admin"
    name = Char("البرنامج", required=True)
    code = Char("الرمز", readonly=True)
    kind = Selection(KINDS, "الصنف", default="other")
    valid_from = Date("من")
    valid_to = Date("إلى")
    budget = Float("الميزانية (د)", list=False)
    state = Selection([("draft", "مشروع"), ("approved", "مصادق عليه"), ("running", "جارٍ"), ("ended", "انتهى")], "الحالة",
                      transitions={"draft": [], "approved": [], "running": [], "ended": []}, default="draft")
    version = Integer("النسخة", readonly=True)
    approved_by = Char("صادق عليه", readonly=True, list=False)
    approved_at = Datetime("وقت المصادقة", readonly=True, list=False)
    stated_points = Integer("النقاط المعلنة في الملف", list=False, help="يقارن بمجموع النقاط")
    stated_lifeguards = Integer("المنقذون المعلنون في الملف", list=False)
    points_count = Integer("النقاط", readonly=True)
    open_points = Integer("مفتوحة", readonly=True, list=False)
    no_position = Integer("دون موقع", readonly=True, list=False)
    governorates_count = Integer("الولايات", readonly=True, list=False)
    staff_total = Integer("الأعوان", readonly=True, list=False)
    lifeguards_total = Integer("المنقذون المبرمجون", readonly=True, list=False)
    totals_note = Char("مقارنة المجاميع", readonly=True, list=False)

    @classmethod
    def _check(cls, m):
        a, b = _date(m.get("valid_from")), _date(m.get("valid_to"))
        if a and b and b < a:
            raise UserError("تاريخ النهاية قبل البداية", 400)
        for k, name in (("stated_points", "النقاط المعلنة"), ("stated_lifeguards", "المنقذون المعلنون")):
            _int(m.get(k), name)
        if m.get("budget") not in (None, "") and float(m["budget"]) < 0:
            raise UserError("الميزانية لا تكون سالبة", 400)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            raise UserError("البرامج الموسمية للغرفة المركزية", 403)
        cls._check(vals)
        t = env.table(cls._name)
        year = (_date(vals.get("valid_from")) or today(env)).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.code.like(f"PRG-{year}-%"))).scalar() + 1
        vals.update(code=f"PRG-{year}-{n:02d}", state="draft", version=0, points_count=0, open_points=0, no_position=0,
                    governorates_count=0, staff_total=0, lifeguards_total=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env):
            raise UserError("البرامج الموسمية للغرفة المركزية", 403)
        if rec["state"] == "ended":
            raise UserError("برنامج انتهى: لا يُعدَّل", 409)
        if rec["state"] != "draft" and {"valid_from", "valid_to"} & set(vals):
            raise UserError("تواريخ برنامج مصادق عليه لا تتغير؛ أنهِه وابدأ برنامجا جديدا", 409)
        cls._check({**rec, **vals})
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if rec.get("stated_points") != old.get("stated_points") or rec.get("stated_lifeguards") != old.get("stated_lifeguards"):
            totals(env, rec["id"])

    @action("المصادقة", states=["draft"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def approve(cls, env, rec, note=None):
        if not is_central(env):
            raise UserError("المصادقة للغرفة المركزية", 403)
        if not rec["valid_from"] or not rec["valid_to"]:
            raise UserError("تاريخا الصلاحية قبل المصادقة", 400)
        if rec["valid_to"] < today(env):
            raise UserError("برنامج انتهت صلاحيته", 400)
        if not rec["points_count"]:
            raise UserError("برنامج دون نقاط", 400)
        env.write(cls._name, rec["id"], {"version": 1, "approved_by": env.user.name, "approved_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "approved", note, check=False)
        lifecycle(env, rec["id"])

    @action("إنهاء البرنامج", states=["approved", "running"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def finish(cls, env, rec, reason):
        if not is_central(env):
            raise UserError("للغرفة المركزية", 403)
        env.set_state(cls._name, rec["id"], "ended", reason, check=False)


def totals(env, pid):
    p, prog = env.table("strategies.point"), env.get("strategies.programme", pid)
    rows = [dict(r._mapping) for r in env.c.execute(sa.select(p).where(p.c.programme_id == pid))]
    live = [r for r in rows if r["status"] != "postponed"]
    vals = {"points_count": len(rows), "open_points": sum(r["status"] == "open" for r in rows),
            "no_position": sum(r["lat"] is None or r["lon"] is None for r in rows),
            "governorates_count": len({r["governorate_id"] for r in rows}), "staff_total": sum(r["staff"] or 0 for r in live),
            "lifeguards_total": sum(r["lifeguards_planned"] or 0 for r in live)}
    notes = []
    if prog.get("stated_points") is not None and prog["stated_points"] != vals["points_count"]:
        notes.append(f"النقاط: الملف {prog['stated_points']} والمجموع {vals['points_count']}")
    if prog.get("stated_lifeguards") is not None and prog["stated_lifeguards"] != vals["lifeguards_total"]:
        notes.append(f"المنقذون: الملف {prog['stated_lifeguards']} والمجموع {vals['lifeguards_total']}")
    vals["totals_note"] = "؛ ".join(notes) or ("تطابق" if prog.get("stated_points") is not None or prog.get("stated_lifeguards") is not None else None)
    env.write("strategies.programme", pid, vals, hooks=False)


def lifecycle(env, pid=None):
    """An approved programme runs between its dates; past its last day it ends."""
    t = env.table("strategies.programme")
    day, moved = today(env), {"running": 0, "ended": 0}
    stmt = sa.select(t.c.id, t.c.state, t.c.valid_from, t.c.valid_to).where(t.c.state.in_(("approved", "running")))
    if pid:
        stmt = stmt.where(t.c.id == pid)
    for r in env.c.execute(stmt).fetchall():
        if r.valid_to and r.valid_to < day:
            env.set_state("strategies.programme", r.id, "ended", "انتهت مدة الصلاحية", check=False)
            moved["ended"] += 1
        elif r.state == "approved" and r.valid_from and r.valid_from <= day:
            env.set_state("strategies.programme", r.id, "running", "بداية مدة الصلاحية", check=False)
            moved["running"] += 1
    return moved


class Point(Model):
    _name = "strategies.point"
    _description = "نقطة برنامج"
    _rec_name = "name"
    _order = "programme_id, ref"
    _delete = "nobody"
    programme_id = Many2one("strategies.programme", "البرنامج", required=True)
    ref = Char("المرجع", required=True, help="فريد في البرنامج")
    name = Char("المكان", required=True)
    kind = Selection(POINT_KINDS, "الصنف", default="other")
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    staff = Integer("الأعوان")
    lifeguards_planned = Integer("المنقذون المبرمجون", list=False)
    lifeguards_deployed = Integer("المنقذون في المكان", list=False)
    supervisor = Char("المشرف", list=False)
    phone = Char("هاتف المشرف", encrypted=True, list=False)
    status = Selection(POINT_STATUS, "الحالة", default="open")
    warning = Char("تنبيه", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, env, m, rid=None):
        prog = env.get("strategies.programme", m.get("programme_id"))
        if prog is None:
            raise UserError("البرنامج غير موجود", 404)
        if prog["state"] == "ended":
            raise UserError("برنامج انتهى: نقاطه لا تتغير", 409)
        why = position_check(m.get("lat"), m.get("lon"))
        if why:
            raise UserError(why, 400)
        for k, name in (("staff", "الأعوان"), ("lifeguards_planned", "المنقذون المبرمجون"), ("lifeguards_deployed", "المنقذون في المكان")):
            _int(m.get(k), name, 0, 500)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.programme_id == prog["id"]) & (t.c.ref == m.get("ref")) & (t.c.id != (rid or 0)))).first():
            raise UserError("مرجع مستعمل في البرنامج", 409)
        return prog

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._check(env, vals)
        vals["warning"] = warnings_of(vals)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env):
            if rec["governorate_id"] != my_gov(env) or vals.get("governorate_id", rec["governorate_id"]) != rec["governorate_id"]:
                raise UserError("نقاط ولايتك وحدها", 403)
        if vals.get("programme_id", rec["programme_id"]) != rec["programme_id"]:
            raise UserError("النقطة لا تنتقل إلى برنامج آخر", 409)
        cls._check(env, {**rec, **vals}, rec["id"])
        vals["warning"] = warnings_of({**rec, **vals})
        return vals

    @classmethod
    def after_create(cls, env, rec):
        cls._changed(env, rec["programme_id"], f"أُضيفت النقطة {rec['ref']} · {rec['name']}")

    @classmethod
    def after_write(cls, env, rec, old):
        labels = {k: f.string for k, f in cls._fields.items()}
        g = env.table("base.governorate")
        govs = dict(env.c.execute(sa.select(g.c.id, g.c.name)).fetchall())
        changes = diff(old, rec, labels, {"status": dict(POINT_STATUS), "kind": dict(POINT_KINDS), "governorate_id": govs})
        if changes:
            cls._changed(env, rec["programme_id"], f"النقطة {rec['ref']}: " + "؛ ".join(changes))

    @classmethod
    def _changed(cls, env, pid, text):
        prog = env.get("strategies.programme", pid)
        totals(env, pid)
        if prog["state"] in ("approved", "running"):
            v = (prog["version"] or 1) + 1
            env.write("strategies.programme", pid, {"version": v}, hooks=False)
            env.post("strategies.programme", pid, "revision", f"النسخة {v} · {text}", {"version": v})


# ================================================================ actions of a programme
class Action(Model):
    _name = "strategies.action"
    _description = "إجراء"
    _rec_name = "name"
    _order = "deadline, id"
    programme_id = Many2one("strategies.programme", "البرنامج", required=True)
    name = Char("الإجراء", required=True)
    owner = Char("المسؤول")
    deadline = Date("الأجل")
    progress = Float("نسبة الإنجاز %")
    state = Selection([("todo", "لم يبدأ"), ("doing", "قيد الإنجاز"), ("done", "منجز"), ("late", "متأخر")], "الحالة", readonly=True)

    @classmethod
    def _state(cls, env, m):
        p = float(m.get("progress") or 0)
        if not 0 <= p <= 100:
            raise UserError("نسبة الإنجاز من 0 إلى 100", 400)
        if p >= 100:
            return "done"
        d = _date(m.get("deadline"))
        if d and d < today(env):
            return "late"
        return "doing" if p > 0 else "todo"

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            raise UserError("إجراءات البرامج للغرفة المركزية", 403)
        vals["state"] = cls._state(env, vals)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env):
            raise UserError("إجراءات البرامج للغرفة المركزية", 403)
        if rec["state"] == "done" and float(vals.get("progress", 100) or 0) < 100:
            raise UserError("إجراء منجز: لا يعود", 409)
        vals["state"] = cls._state(env, {**rec, **vals})
        return vals


# ================================================================ securings
class Securing(Model):
    _name = "strategies.securing"
    _description = "تأمين"
    _rec_name = "title"
    _order = "starts_at desc, id desc"
    _workflow = "state"
    _kanban = "state"
    _delete = "nobody"
    code = Char("الرمز", readonly=True)
    title = Char("التأمين", required=True)
    kind = Selection(SECURING_KINDS, "النوع", required=True)
    level = Selection([("normal", "عادي"), ("large", "تظاهرة كبرى")], "المستوى", readonly=True)
    level_reasons = Text("أسباب المستوى", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    place = Char("المكان", required=True)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    starts_at = Datetime("البداية", required=True)
    ends_at = Datetime("النهاية", required=True)
    commander = Char("قائد الميدان")
    agents = Integer("الأعوان", list=False)
    vehicles = Integer("الوسائل", list=False)
    expected_people = Integer("الحضور المتوقع", list=False)
    state = Selection([("planned", "مبرمج"), ("running", "جارٍ"), ("closed", "مغلق"), ("cancelled", "أُلغي")], "الحالة",
                      transitions={"planned": [], "running": [], "closed": [], "cancelled": []}, default="planned")
    cases_count = Integer("الحالات", readonly=True)
    report = Text("تقرير المهمة", readonly=True, list=False)
    lessons = Text("الدروس", readonly=True, list=False)
    report_sha256 = Char("بصمة التقرير", readonly=True, list=False)
    closed_by = Char("أغلقه", readonly=True, list=False)
    closed_at = Datetime("وقت الإغلاق", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, m):
        why = position_check(m.get("lat"), m.get("lon"))
        if why:
            raise UserError(why, 400)
        a, b = _dtm(m.get("starts_at")), _dtm(m.get("ends_at"))
        if a and b and b <= a:
            raise UserError("النهاية بعد البداية", 400)
        for k, name in (("agents", "الأعوان"), ("vehicles", "الوسائل"), ("expected_people", "الحضور المتوقع")):
            _int(m.get(k), name, 0, 1_000_000)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._check(vals)
        t = env.table(cls._name)
        year = (_dtm(vals.get("starts_at")) or env.now).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.code.like(f"SEC-{year}-%"))).scalar() + 1
        vals.update(code=f"SEC-{year}-{n:04d}", level="normal", state="planned", cases_count=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._own(env, rec)
        if rec["state"] in ("closed", "cancelled"):
            raise UserError("تأمين مغلق: لا يُعدَّل", 409)
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"] and not is_central(env):
            raise UserError("لا تنقل الجهة تأمينا إلى ولاية أخرى", 403)
        cls._check({**rec, **vals})
        return vals

    @classmethod
    def _own(cls, env, rec):
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            raise UserError("تأمين ولاية أخرى", 403)

    @action("رفع إلى تظاهرة كبرى", states=["planned", "running"], when={"kind": ["presence"], "level": ["normal"]},
            params=[{"name": "reasons", "string": "الأسباب", "kind": "text", "required": True}])
    def raise_level(cls, env, rec, reasons):
        cls._own(env, rec)
        if rec["kind"] != "presence" or rec["level"] != "normal":
            raise UserError("الحضور الوقائي العادي وحده يُرفع", 409)
        env.write(cls._name, rec["id"], {"level": "large", "level_reasons": reasons}, hooks=False)
        env.post(cls._name, rec["id"], "level", f"رُفع إلى تظاهرة كبرى: {reasons}")

    @action("إرجاع إلى عادي", states=["planned", "running"], when={"level": ["large"]},
            params=[{"name": "reasons", "string": "الأسباب", "kind": "text", "required": True}])
    def lower_level(cls, env, rec, reasons):
        cls._own(env, rec)
        if rec["level"] != "large":
            raise UserError("التأمين عادي", 409)
        env.write(cls._name, rec["id"], {"level": "normal", "level_reasons": reasons}, hooks=False)
        env.post(cls._name, rec["id"], "level", f"أُرجع إلى عادي: {reasons}")

    @action("بداية التأمين", states=["planned"])
    def start(cls, env, rec):
        cls._own(env, rec)
        if not rec.get("commander"):
            raise UserError("قائد الميدان قبل البداية", 400)
        env.set_state(cls._name, rec["id"], "running", None, check=False)

    @action("إلغاء", states=["planned"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        cls._own(env, rec)
        env.set_state(cls._name, rec["id"], "cancelled", reason, check=False)

    @action("الإغلاق بالتقرير", states=["running"], params=[{"name": "report", "string": "تقرير المهمة", "kind": "text", "required": True},
                                                          {"name": "lessons", "string": "الدروس", "kind": "text"}])
    def close(cls, env, rec, report, lessons=None):
        cls._own(env, rec)
        if not (report or "").strip():
            raise UserError("التقرير مطلوب", 400)
        vals = {"report": report.strip(), "lessons": (lessons or "").strip() or None, "closed_by": env.user.name, "closed_at": env.now}
        env.write(cls._name, rec["id"], vals, hooks=False)
        env.write(cls._name, rec["id"], {"report_sha256": digest(frozen(env, rec["id"]))}, hooks=False)
        env.set_state(cls._name, rec["id"], "closed", None, check=False)

    @action("التحقق من البصمة", states=["closed"])
    def verify(cls, env, rec):
        ok = digest(frozen(env, rec["id"])) == rec["report_sha256"]
        env.post(cls._name, rec["id"], "verify", "البصمة مطابقة: التقرير لم يتغير" if ok else "البصمة لا تطابق: تغيّر التقرير أو سجله")
        if not ok:
            raise UserError("البصمة لا تطابق", 409)


def frozen(env, sid):
    """What the digest covers: the securing as closed and every line of its log."""
    s = env.get("strategies.securing", sid)
    lg = env.table("strategies.securing_log")
    lines = env.c.execute(sa.select(lg.c.kind, lg.c.at, lg.c.persons, lg.c.text).where(lg.c.securing_id == sid).order_by(lg.c.id)).fetchall()
    return [s["code"], s["title"], s["kind"], s["level"], s["place"], s["starts_at"], s["ends_at"], s["commander"], s["agents"],
            s["vehicles"], s["cases_count"], s["report"], s["lessons"], s["closed_by"], s["closed_at"]] + \
        [f"{x.kind}|{x.at}|{x.persons}|{x.text}" for x in lines]


class SecuringLog(Model):
    _name = "strategies.securing_log"
    _description = "سجل التأمين"
    _rec_name = "text"
    _order = "at desc, id desc"
    _delete = "nobody"
    securing_id = Many2one("strategies.securing", "التأمين", required=True)
    kind = Selection([("log", "سجل"), ("case", "حالة")], "النوع", default="log")
    at = Datetime("الوقت", readonly=True)
    persons = Integer("الأشخاص", help="للحالة: عدد الأشخاص، دون أسماء")
    text = Text("النص", required=True)
    author = Char("كتبه", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        s = env.table("strategies.securing")
        return env.table(cls._name).c.securing_id.in_(sa.select(s.c.id).where(s.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        s = env.get("strategies.securing", vals.get("securing_id"), scoped=True)
        if s is None:
            raise UserError("التأمين غير موجود", 404)
        if s["state"] != "running":
            raise UserError("السجل والحالات أثناء التأمين", 409)
        _int(vals.get("persons"), "الأشخاص", 0, 10000)
        vals.update(at=env.now, author=env.user.name)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        if rec["kind"] == "case":
            t = env.table(cls._name)
            n = env.c.execute(sa.select(sa.func.count()).select_from(t).where((t.c.securing_id == rec["securing_id"]) & (t.c.kind == "case"))).scalar()
            env.write("strategies.securing", rec["securing_id"], {"cases_count": n}, hooks=False)

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("سطر السجل لا يُعدَّل", 409)


def tick(env):
    """Every hour: the programmes' life cycle, and the actions whose deadline passed."""
    out = lifecycle(env)
    a = env.table("strategies.action")
    late = 0
    for r in env.c.execute(sa.select(a.c.id).where(a.c.state.in_(("todo", "doing")) & (a.c.deadline < today(env)))).fetchall():
        env.write("strategies.action", r.id, {"state": "late"}, hooks=False)
        env.post("strategies.action", r.id, "late", "فات الأجل")
        late += 1
    return {**out, "late": late}
