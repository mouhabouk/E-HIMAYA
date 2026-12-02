"""التفقدات الدورية للوحدات وغرف العمليات: نموذج الحساب، المتفقدون، أوامر المهمة، التقارير المختومة، وما تقرؤه الغرف.

The depth of the e-Himaya inspections module (services/api/app/modules/inspections: domain, service; phase I1,
docs/phase-i/design-i.md), rebuilt as an independent system:

* The general inspectorate (the system administrator here) keeps the calculation model (axes and items with their
  weights, the values of an answer, the weights of the items, the presence and the exit drill, the levels), the general
  recommendations printed on every mission order, and the disclosure policy. The model is versioned: the active one is
  never edited, a new version is made and activated; a report keeps the copy it was scored with.
* The inspectors: an account per inspector (internal or external with an end date), activated or rejected by the
  inspectorate, reported lost, closed; an external account past its end is closed by the periodic job.
* The mission orders: one inspector, a date and time, one or more places (a unit of the register, or an operations room,
  central or regional), each with the sections to inspect; a reference OM-year-number; cancelled with a reason while no
  report has started; the order text with the general recommendations; a notice the day before and a reminder.
* The report of each place: started by its inspector on the day or after, the items of the model answered (conform,
  remark, not conform), the presence and the exit drill; the score and the verdict computed as in the existing system
  (a missing element gives its weight to the items); recommendations (detailed with a priority, or general); signed and
  sent: a receipt T-date-number, sealed with SHA-256, nothing changes after; the previous score of the same place.
* What the rooms read: nothing of the units' inspections; of the inspection of an operations room, only what is
  disclosed to the central and the regional room (the inspection, the verdict, the score) and the recommendations
  addressed to them, by the policy and as the inspectorate decides after. Deleted to a bin with a reason, restored.
"""

import datetime as dt
import hashlib
import json
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Integer, Many2one, Model, Selection, Text, action

YES_NO = [("yes", "نعم"), ("no", "لا")]
AUDIENCES = [("none", "لا أحد"), ("regional", "الغرفة الجهوية"), ("central", "الغرفة المركزية"), ("both", "الغرفتان")]
ANSWERS = [("ok", "مطابق"), ("note", "ملاحظة"), ("ko", "غير مطابق")]
PRIORITIES = [("high", "عالية"), ("medium", "متوسطة"), ("low", "منخفضة")]
KINDS = [("periodic", "دوري"), ("surprise", "فجئي")]
ROOMS = [("central", "قاعة العمليات المركزية"), ("regional", "قاعة عمليات جهوية")]
DISCLOSED = ("inspection", "verdict", "score")
# the first calculation model of the existing system (migration 0102, the approved prototype of 2026-11-11)
DEFAULT_PROFILE = {
    "axes": [{"key": "p", "name": "الأفراد", "weight": 35}, {"key": "r", "name": "الموارد", "weight": 40}],
    "items": [
        {"key": "p0", "axis": "p", "text": "الهندام والانضباط", "weight": 3},
        {"key": "p1", "axis": "p", "text": "معدات الحماية الفردية: الخوذة، البدلة، القفازات", "weight": 8},
        {"key": "p2", "axis": "p", "text": "الشهادات سارية المفعول (إسعاف، تنفس)", "weight": 10},
        {"key": "p3", "axis": "p", "text": "اللياقة البدنية: اختبار سريع", "weight": 7},
        {"key": "p4", "axis": "p", "text": "معرفة الأعوان لإجراءات المركز", "weight": 7},
        {"key": "r0", "axis": "r", "text": "جاهزية الآليات للخروج", "weight": 10},
        {"key": "r1", "axis": "r", "text": "أجهزة التنفس واختبار الضغط", "weight": 8},
        {"key": "r2", "axis": "r", "text": "معدات الإطفاء والإنقاذ", "weight": 7},
        {"key": "r3", "axis": "r", "text": "معدات الإسعاف وصلاحية المستهلكات", "weight": 6},
        {"key": "r4", "axis": "r", "text": "المخزون وسجل الصيانة", "weight": 5},
        {"key": "r5", "axis": "r", "text": "وسائل الاتصال (اللاسلكي)", "weight": 4}],
    "values": {"ok": 100, "note": 60, "ko": 20},
    "weights": {"items": 75, "presence": 15, "exit": 10},
    "exit": {"fast": 120, "ok": 180, "fast_value": 100, "ok_value": 75, "slow_value": 50},
    "levels": [{"name": "جاهز", "min": 85}, {"name": "جاهز بتحفّظ", "min": 70}, {"name": "غير جاهز", "min": 0}],
    "sections": ["القيادة والإدارة", "العمليات والتدخّل", "التجهيز والآليات", "الأفراد والتكوين", "الإسعاف", "الاتصالات والقاعة",
                 "المخزن والصيانة"],
}
DEFAULT_NOTES = ["الاستظهار بأمر المهمة لدى رئيس الوحدة عند الوصول.", "التفقّد يشمل الأقسام المذكورة في أمر المهمة دون غيرها.",
                 "تحرير تقرير مستقلّ لكل مقرّ، يوقّعه المتفقّد ومسؤول الوحدة.", "إرسال التقرير في اليوم نفسه.",
                 "المحافظة على سرّية المعطيات وعدم إطلاع غير المعنيين عليها."]
DEFAULT_POLICY = {"central_inspection": "yes", "central_verdict": "yes", "central_score": "yes", "regional_inspection": "yes",
                  "regional_verdict": "yes", "regional_score": "no", "rec_high": "both", "rec_medium": "both", "rec_low": "central",
                  "rec_general": "none"}


# ================================================================ pure rules (domain.py of the existing system)
def check_model(config):
    """The items of each axis add up to its weight, the axes to the items' weight, the three elements to 100, the exit
    thresholds and the levels are ordered, the sections named. Returns the error in words, or None."""
    try:
        axes, items, w, ex, levels = config["axes"], config["items"], config["weights"], config["exit"], config["levels"]
        keys = [a["key"] for a in axes]
        if not keys or len(set(keys)) != len(keys):
            return "المحاور: مفاتيح فريدة"
        if not items or len({i["key"] for i in items}) != len(items) or any(i["axis"] not in keys for i in items):
            return "البنود: مفاتيح فريدة ومحور معروف"
        for a in axes:
            if sum(int(i["weight"]) for i in items if i["axis"] == a["key"]) != int(a["weight"]):
                return f"بنود المحور «{a['name']}» لا تساوي وزنه {a['weight']}"
        if sum(int(a["weight"]) for a in axes) != int(w["items"]):
            return "المحاور لا تساوي وزن البنود"
        if int(w["items"]) + int(w["presence"]) + int(w["exit"]) != 100:
            return "البنود والحضور وتمرين الخروج لا تساوي 100"
        if not 0 < int(ex["fast"]) < int(ex["ok"]):
            return "عتبتا الخروج مرتبتان"
        mins = [int(lv["min"]) for lv in levels]
        if not levels or mins != sorted(mins, reverse=True) or mins[-1] != 0 or len(set(mins)) != len(mins):
            return "المستويات من الأعلى إلى 0"
        if not all(k in config["values"] for k in ("ok", "note", "ko")):
            return "قيم الإجابات الثلاث"
        if not config.get("sections") or not all(isinstance(s, str) and s.strip() for s in config["sections"]):
            return "الأقسام"
    except (KeyError, TypeError, ValueError):
        return "النموذج ناقص"
    return None


def items_value(config, answers):
    weights = {i["key"]: int(i["weight"]) for i in config["items"]}
    total = weight = 0
    for key, answer in answers.items():
        w = weights.get(key, 0)
        if w and answer in config["values"]:
            total += config["values"][answer] * w
            weight += w
    return round(total / weight) if weight else None


def exit_value(config, seconds):
    if seconds is None:
        return None
    t = config["exit"]
    if seconds <= t["fast"]:
        return int(t["fast_value"])
    return int(t["ok_value"]) if seconds <= t["ok"] else int(t["slow_value"])


def score(config, answers, present, expected, exit_seconds):
    """The readiness score (0-100); a missing element gives its weight to the items."""
    items = items_value(config, answers)
    if items is None:
        return None
    w = config["weights"]
    total, rest = items * w["items"], 0
    presence = None if present is None or not expected else min(100, round(present * 100 / expected))
    if presence is None:
        rest += w["presence"]
    else:
        total += presence * w["presence"]
    ex = exit_value(config, exit_seconds)
    if ex is None:
        rest += w["exit"]
    else:
        total += ex * w["exit"]
    total += items * rest
    return int(max(0, min(100, round(total / 100))))


def verdict(config, value):
    for level in config["levels"]:
        if value >= level["min"]:
            return str(level["name"])
    return str(config["levels"][-1]["name"])


def audience_flags(audience):
    """(to_central, to_regional) of an audience."""
    return audience in ("central", "both"), audience in ("regional", "both")


def room_view(disclosure, room):
    """What a room reads of a report: nothing unless the inspection itself is disclosed to it."""
    shown = disclosure.get(f"{room}_inspection") == "yes"
    return {"inspection": shown, "verdict": shown and disclosure.get(f"{room}_verdict") == "yes",
            "score": shown and disclosure.get(f"{room}_score") == "yes"}


def seal(fields):
    return hashlib.sha256("\x1f".join("" if f is None else str(f) for f in fields).encode()).hexdigest()


# ================================================================ helpers
def is_inspectorate(env):
    return bool(env.user.is_admin)


def tunis_today(env):
    return (env.now + dt.timedelta(hours=1)).date()


def my_inspector(env):
    """The active inspector account of the signed-in user, by its login."""
    if env.user.id is None or not getattr(env.user, "login", None):
        return None
    t = env.table("inspections.inspector")
    r = env.c.execute(sa.select(t.c.id).where((t.c.login == env.user.login) & (t.c.status == "active"))).first()
    return r.id if r else None


def my_gov(env):
    room = getattr(env.user, "room", None) or "central"
    if room == "central":
        return None
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.id).where(t.c.code == room)).first()
    return r.id if r else None


def _own_scope(cls, env):
    if is_inspectorate(env):
        return None
    mine = my_inspector(env)
    return env.table(cls._name).c.inspector_id == mine if mine else sa.false()


def _inspectorate(env, what="للتفتيش العام"):
    if not is_inspectorate(env):
        raise UserError(what, 403)


def active_profile(env):
    t = env.table("inspections.profile")
    r = env.c.execute(sa.select(t).where(t.c.active == "yes").order_by(t.c.id.desc())).first()
    if r is None:
        raise UserError("لا نموذج حساب مفعّل", 409)
    return dict(r._mapping)


def the_policy(env):
    t = env.table("inspections.policy")
    r = env.c.execute(sa.select(t).order_by(t.c.id)).first()
    return dict(r._mapping) if r else dict(DEFAULT_POLICY)


def _date(v):
    return dt.date.fromisoformat(v) if isinstance(v, str) and v else v


# ================================================================ settings of the inspectorate
class Profile(Model):
    _name = "inspections.profile"
    _description = "نموذج الحساب"
    _rec_name = "name"
    _order = "version desc"
    _delete = "nobody"
    name = Char("النموذج", required=True)
    version = Integer("النسخة", readonly=True)
    active = Selection([("yes", "مفعّل"), ("no", "غير مفعّل")], "الحالة", readonly=True)
    config = Text("المحاور والبنود والأوزان والمستويات (JSON)", required=True)
    summary = Char("الملخص", readonly=True)
    created_by = Char("أعدّه", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_inspectorate(env) or my_inspector(env) else sa.false()

    @classmethod
    def _parse(cls, text):
        try:
            config = json.loads(text) if isinstance(text, str) else text
        except ValueError:
            raise UserError("النموذج: JSON غير صحيح", 400)
        err = check_model(config) if isinstance(config, dict) else "النموذج ناقص"
        if err:
            raise UserError(f"النموذج: {err}", 400)
        return config

    @classmethod
    def _summary(cls, config):
        return (f"{len(config['axes'])} محاور · {len(config['items'])} بندا · البنود {config['weights']['items']} والحضور "
                f"{config['weights']['presence']} والخروج {config['weights']['exit']} · "
                + "، ".join(f"{lv['name']} ≥ {lv['min']}" for lv in config["levels"]))

    @classmethod
    def on_create(cls, env, vals):
        _inspectorate(env)
        config = cls._parse(vals.get("config"))
        t = env.table(cls._name)
        n = env.c.execute(sa.select(sa.func.max(t.c.version))).scalar() or 0
        vals.update(config=json.dumps(config, ensure_ascii=False), version=n + 1, active="no", summary=cls._summary(config),
                    created_by=env.user.name)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _inspectorate(env)
        if rec["active"] == "yes":
            raise UserError("النموذج المفعّل لا يُعدَّل: اصنع نسخة جديدة", 409)
        i = env.table("inspections.inspection")
        if env.c.execute(sa.select(i.c.id).where(i.c.profile_id == rec["id"])).first():
            raise UserError("نموذج حُسبت به تقارير: اصنع نسخة جديدة", 409)
        if "config" in vals:
            config = cls._parse(vals["config"])
            vals.update(config=json.dumps(config, ensure_ascii=False), summary=cls._summary(config))
        return vals

    @action("تفعيل", when={"active": ["no"]})
    def activate(cls, env, rec):
        _inspectorate(env)
        t = env.table(cls._name)
        env.c.execute(sa.update(t).where(t.c.active == "yes").values(active="no"))
        env.write(cls._name, rec["id"], {"active": "yes"}, hooks=False)
        env.post(cls._name, rec["id"], "active", f"فُعّلت النسخة {rec['version']}: التقارير الجديدة تُحسب بها")

    @action("نسخة جديدة")
    def new_version(cls, env, rec):
        _inspectorate(env)
        new = env.create(cls._name, {"name": rec["name"], "config": rec["config"]})
        env.post(cls._name, rec["id"], "copy", f"نُسخت إلى النسخة {new['version']}")
        return {"profile": new["id"]}


class OrderNote(Model):
    _name = "inspections.order_note"
    _description = "توصية عامة لأمر المهمة"
    _rec_name = "text"
    _order = "position, id"
    _delete = "admin"
    position = Integer("الترتيب", default=1)
    text = Char("التوصية", required=True)

    @classmethod
    def scope(cls, env):
        return None if is_inspectorate(env) or my_inspector(env) else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        _inspectorate(env)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _inspectorate(env)
        return vals


class Policy(Model):
    _name = "inspections.policy"
    _description = "سياسة الإطلاع"
    _rec_name = "name"
    _delete = "nobody"
    name = Char("السياسة", readonly=True)
    central_inspection = Selection(YES_NO, "الغرفة المركزية: التفقد", default="yes")
    central_verdict = Selection(YES_NO, "الغرفة المركزية: الحكم", default="yes")
    central_score = Selection(YES_NO, "الغرفة المركزية: النقطة", default="yes")
    regional_inspection = Selection(YES_NO, "الغرفة الجهوية: التفقد", default="yes")
    regional_verdict = Selection(YES_NO, "الغرفة الجهوية: الحكم", default="yes")
    regional_score = Selection(YES_NO, "الغرفة الجهوية: النقطة", default="no")
    rec_high = Selection(AUDIENCES, "التوصيات العالية إلى", default="both")
    rec_medium = Selection(AUDIENCES, "التوصيات المتوسطة إلى", default="both")
    rec_low = Selection(AUDIENCES, "التوصيات المنخفضة إلى", default="central")
    rec_general = Selection(AUDIENCES, "التوصيات العامة إلى", default="none")

    @classmethod
    def scope(cls, env):
        return None if is_inspectorate(env) else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("سياسة واحدة: تُعدَّل", 409)
        vals["name"] = "سياسة الإطلاع على تفقدات غرف العمليات"
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _inspectorate(env)
        vals.pop("name", None)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        env.post(cls._name, rec["id"], "policy", "تنطبق على التقارير الجديدة؛ زر «تطبيق على كل التقارير» للسابقة")

    @action("تطبيق على كل التقارير", confirm="يُعاد ما تقرؤه الغرف من كل تقارير غرف العمليات حسب السياسة؟")
    def apply_all(cls, env, rec):
        _inspectorate(env)
        i = env.table("inspections.inspection")
        n = 0
        for r in env.c.execute(sa.select(i.c.id).where((i.c.state == "submitted") & (i.c.target == "room"))).fetchall():
            apply_policy(env, r.id, rec)
            rebuild(env, r.id)
            n += 1
        env.post(cls._name, rec["id"], "policy", f"طُبّقت على {n} تقريرا")


def recommendation_audience(policy, kind, priority):
    value = policy.get("rec_general" if kind == "general" else f"rec_{priority or 'low'}") or "none"
    return value if value in dict(AUDIENCES) else "none"


def apply_policy(env, iid, policy):
    """The disclosure and the recommendations' rooms of a room's report, from the policy."""
    env.write("inspections.inspection", iid, {f"{room}_{f}": policy[f"{room}_{f}"] for room in ("central", "regional") for f in DISCLOSED},
              hooks=False)
    r = env.table("inspections.recommendation")
    for rec in env.c.execute(sa.select(r.c.id, r.c.kind, r.c.priority).where(r.c.inspection_id == iid)).fetchall():
        c, g = audience_flags(recommendation_audience(policy, rec.kind, rec.priority))
        env.c.execute(sa.update(r).where(r.c.id == rec.id).values(to_central="yes" if c else "no", to_regional="yes" if g else "no"))


# ================================================================ inspectors
class Inspector(Model):
    _name = "inspections.inspector"
    _description = "متفقد"
    _rec_name = "name"
    _order = "status, name"
    _workflow = "status"
    _delete = "nobody"
    name = Char("الاسم", required=True)
    kind = Selection([("internal", "داخلي"), ("external", "خارجي")], "الصنف", default="internal")
    matricule = Char("المعرف", required=True)
    organisation = Char("الهيكل", list=False)
    phone = Char("الهاتف", encrypted=True, search=False, list=False)
    email = Char("البريد", list=False)
    login = Char("حساب الدخول", help="اسم دخول المستخدم الذي يباشر به المتفقد مهامه")
    expires_on = Date("نهاية الحساب", help="للمتفقد الخارجي")
    status = Selection([("pending", "في الانتظار"), ("active", "نشط"), ("rejected", "مرفوض"), ("lost", "هاتف مفقود"), ("closed", "مغلق")],
                       "الحالة", readonly=True, transitions={k: [] for k in ("pending", "active", "rejected", "lost", "closed")}, default="pending")
    decided_by = Char("قرّره", readonly=True, list=False)
    reject_reason = Char("سبب الرفض", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_inspectorate(env):
            return None
        mine = my_inspector(env)
        return env.table(cls._name).c.id == mine if mine else sa.false()

    @classmethod
    def _check(cls, env, m, rid=None):
        if m.get("email") and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", m["email"]):
            raise UserError("البريد غير صحيح", 400)
        if m.get("phone") and not re.fullmatch(r"\+?[0-9 ]{6,20}", str(m["phone"])):
            raise UserError("الهاتف: أرقام فقط", 400)
        t = env.table(cls._name)
        for f in ("matricule", "login"):
            if m.get(f):
                q = sa.select(t.c.id).where((t.c[f] == m[f]) & (t.c.status != "closed"))
                if rid:
                    q = q.where(t.c.id != rid)
                if env.c.execute(q).first():
                    raise UserError("المعرف مستعمل" if f == "matricule" else "حساب الدخول لمتفقد آخر", 409)

    @classmethod
    def on_create(cls, env, vals):
        _inspectorate(env)
        cls._check(env, vals)
        vals["status"] = "pending"
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _inspectorate(env)
        if rec["status"] == "closed":
            raise UserError("حساب مغلق", 409)
        vals.pop("status", None)
        cls._check(env, {**rec, **vals}, rec["id"])
        return vals

    def _decide(cls, env, rec, new, note):
        _inspectorate(env)
        env.write(cls._name, rec["id"], {"decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], new, note, check=False)

    @action("تفعيل", states=["pending"], params=[{"name": "expires_on", "string": "نهاية الحساب (للخارجي)", "kind": "date"}])
    def activate(cls, env, rec, expires_on=None):
        end = _date(expires_on) or rec["expires_on"]
        if rec["kind"] == "external" and not end:
            raise UserError("المتفقد الخارجي: نهاية الحساب", 400)
        if end and end < tunis_today(env):
            raise UserError("نهاية الحساب في المستقبل", 400)
        if not rec["login"]:
            raise UserError("حساب الدخول قبل التفعيل", 400)
        env.write(cls._name, rec["id"], {"expires_on": end}, hooks=False)
        cls._decide(cls, env, rec, "active", f"حتى {end}" if end else None)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        env.write(cls._name, rec["id"], {"reject_reason": reason}, hooks=False)
        cls._decide(cls, env, rec, "rejected", reason)

    @action("الإبلاغ عن فقدان الهاتف", states=["active"], danger=True)
    def report_lost(cls, env, rec):
        cls._decide(cls, env, rec, "lost", "أوقف الحساب حتى يُعاد تفعيله")

    @action("إعادة التفعيل", states=["lost"])
    def reactivate(cls, env, rec):
        cls._decide(cls, env, rec, "active", "أُعيد التفعيل")

    @action("إغلاق الحساب", states=["pending", "active", "lost"], danger=True, confirm="يُغلق الحساب نهائيا؟")
    def close(cls, env, rec):
        cls._decide(cls, env, rec, "closed", None)



# ================================================================ mission orders
class Mission(Model):
    _name = "inspections.mission"
    _description = "أمر مهمة"
    _rec_name = "ref"
    _order = "on_date desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    ref = Char("المرجع", readonly=True)
    on_date = Date("التاريخ", required=True)
    at_time = Char("الساعة", required=True, help="HH:MM")
    kind = Selection(KINDS, "النوع", default="periodic")
    inspector_id = Many2one("inspections.inspector", "المتفقد", required=True)
    status = Selection([("planned", "مبرمجة"), ("live", "جارية"), ("done", "منجزة"), ("cancelled", "ملغاة")], "الحالة", readonly=True,
                       transitions={k: [] for k in ("planned", "live", "done", "cancelled")}, default="planned")
    sites_count = Integer("المقرات", readonly=True)
    order_text = Text("نص أمر المهمة", readonly=True)
    cancel_reason = Char("سبب الإلغاء", readonly=True, list=False)
    notice = Selection([("none", "—"), ("sent", "أُعلم"), ("reminded", "ذُكّر")], "الإعلام", readonly=True, list=False)
    created_by = Char("برمجه", readonly=True, list=False)

    scope = classmethod(_own_scope)

    @classmethod
    def _check(cls, env, m):
        if not re.fullmatch(r"([01][0-9]|2[0-3]):[0-5][0-9]", m.get("at_time") or ""):
            raise UserError("الساعة HH:MM", 400)
        d = _date(m.get("on_date"))
        if d is None or d < tunis_today(env):
            raise UserError("تاريخ المهمة اليوم أو بعده", 400)
        ins = env.get("inspections.inspector", m.get("inspector_id"))
        if ins is None or ins["status"] != "active":
            raise UserError("المتفقد غير نشط", 400)
        if ins["kind"] == "external" and ins["expires_on"] and d > ins["expires_on"]:
            raise UserError("التاريخ بعد نهاية حساب المتفقد", 400)
        return d

    @classmethod
    def on_create(cls, env, vals):
        _inspectorate(env)
        d = cls._check(env, vals)
        t = env.table(cls._name)
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.ref.like(f"OM-{d.year}-%"))).scalar() + 1
        vals.update(ref=f"OM-{d.year}-{n:04d}", status="planned", sites_count=0, notice="none", created_by=env.user.name)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        refresh_order(env, rec["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        _inspectorate(env)
        if rec["status"] != "planned" or started(env, rec["id"]):
            raise UserError("مهمة بدأت أو انتهت أو أُلغيت: كما هي", 409)
        cls._check(env, {**rec, **vals})
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        refresh_order(env, rec["id"])

    @action("إلغاء", states=["planned"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        _inspectorate(env)
        if started(env, rec["id"]):
            raise UserError("بدأ تفقد أحد المقرات: لا تُلغى", 409)
        env.write(cls._name, rec["id"], {"cancel_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "cancelled", reason, check=False)


def started(env, mid):
    i = env.table("inspections.inspection")
    return env.c.execute(sa.select(i.c.id).where(i.c.mission_id == mid)).first() is not None


def refresh_order(env, mid):
    """The order's text: reference, date and time, the inspector, the places with their sections, the general
    recommendations."""
    m = env.get("inspections.mission", mid)
    ins = env.get("inspections.inspector", m["inspector_id"])
    s, n = env.table("inspections.mission_site"), env.table("inspections.order_note")
    sites = env.c.execute(sa.select(s.c.position, s.c.place, s.c.sections).where(s.c.mission_id == mid).order_by(s.c.position)).fetchall()
    notes = [r.text for r in env.c.execute(sa.select(n.c.text).order_by(n.c.position, n.c.id))]
    parts = [f"أمر مهمة {m['ref']} — تفقد {dict(KINDS)[m['kind']]} يوم {m['on_date']} على الساعة {m['at_time']}",
             f"المتفقد: {ins['name']} ({ins['matricule']})"]
    parts += [f"المقر {r.position}: {r.place}" + (f" — الأقسام: {r.sections}" if r.sections else "") for r in sites]
    parts += [f"توصية {i}: {t}" for i, t in enumerate(notes, 1)]
    env.write("inspections.mission", mid, {"order_text": "؛ ".join(parts), "sites_count": len(sites)}, hooks=False)


def place_key(target, unit_id, room, gov):
    return f"u:{unit_id}" if target == "unit" else f"r:{room}:{gov or ''}"


class MissionSite(Model):
    _name = "inspections.mission_site"
    _description = "مقر في أمر المهمة"
    _rec_name = "place"
    _order = "mission_id desc, position"
    _kanban = "report_state"
    _delete = "nobody"
    mission_id = Many2one("inspections.mission", "أمر المهمة", required=True)
    position = Integer("الترتيب", readonly=True)
    target = Selection([("unit", "وحدة"), ("room", "قاعة عمليات")], "المقر", default="unit")
    unit_id = Many2one("base.unit", "الوحدة")
    room = Selection(ROOMS, "القاعة")
    governorate_id = Many2one("base.governorate", "الولاية")
    place = Char("المكان", readonly=True)
    sections = Char("الأقسام", help="من أقسام النموذج، مفصولة بفاصلة؛ فارغ: كل الأقسام")
    inspector_id = Many2one("inspections.inspector", "المتفقد", readonly=True)
    on_date = Date("التاريخ", readonly=True)
    arrived_at = Datetime("الوصول", readonly=True)
    left_at = Datetime("المغادرة", readonly=True)
    report_state = Selection([("todo", "لم يبدأ"), ("in_progress", "جارٍ"), ("submitted", "أُرسل"), ("cancelled", "ملغى")], "التقرير",
                             readonly=True)
    key = Char("مفتاح المكان", readonly=True, list=False)

    scope = classmethod(_own_scope)

    @classmethod
    def on_create(cls, env, vals):
        _inspectorate(env)
        m = env.get("inspections.mission", vals.get("mission_id"))
        if m is None:
            raise UserError("أمر المهمة غير موجود", 404)
        if m["status"] != "planned" or started(env, m["id"]):
            raise UserError("مهمة بدأت أو أُلغيت: مقراتها كما هي", 409)
        if vals.get("target", "unit") == "unit":
            u = env.get("base.unit", vals.get("unit_id"))
            if u is None:
                raise UserError("اختر الوحدة من السجل", 400)
            g = env.get("base.governorate", u["governorate_id"]) if u["governorate_id"] else None
            vals.update(target="unit", room=None, governorate_id=u["governorate_id"], place=u["name"] + (f" ({g['name']})" if g else ""))
        else:
            if vals.get("room") not in ("central", "regional"):
                raise UserError("القاعة: المركزية أو جهوية", 400)
            vals["unit_id"] = None
            if vals["room"] == "regional":
                g = env.get("base.governorate", vals.get("governorate_id"))
                if g is None:
                    raise UserError("ولاية القاعة الجهوية", 400)
                vals["place"] = f"قاعة العمليات الجهوية ب{g['name']}"
            else:
                vals.update(governorate_id=None, place="قاعة العمليات المركزية")
        known = active_profile(env)
        known = json.loads(known["config"])["sections"]
        secs = [x.strip() for x in re.split(r"[,،]", vals.get("sections") or "") if x.strip()]
        bad = [x for x in secs if x not in known]
        if bad:
            raise UserError(f"قسم غير موجود في النموذج: {bad[0]}", 400)
        vals["sections"] = "، ".join(secs) or None
        key = place_key(vals["target"], vals.get("unit_id"), vals.get("room"), vals.get("governorate_id"))
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.mission_id == m["id"]) & (t.c.key == key))).first():
            raise UserError("المقر مذكور في أمر المهمة", 409)
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.mission_id == m["id"])).scalar()
        vals.update(position=n + 1, key=key, inspector_id=m["inspector_id"], on_date=m["on_date"], report_state="todo")
        return vals

    @classmethod
    def after_create(cls, env, rec):
        refresh_order(env, rec["mission_id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("المقر كما في أمر المهمة", 409)

    @classmethod
    def _mine(cls, env, rec):
        if my_inspector(env) != rec["inspector_id"]:
            raise UserError("للمتفقد المكلَّف وحده", 403)
        m = env.get("inspections.mission", rec["mission_id"])
        if m["status"] == "cancelled":
            raise UserError("مهمة ملغاة", 409)
        return m

    @action("وصلت", when={"arrived_at": "unset"})
    def arrive(cls, env, rec):
        m = cls._mine(env, rec)
        if m["on_date"] > tunis_today(env):
            raise UserError("المهمة ليست اليوم", 409)
        env.write(cls._name, rec["id"], {"arrived_at": env.now}, hooks=False)
        env.post("inspections.mission", m["id"], "presence", f"وصل المتفقد إلى {rec['place']}")

    @action("غادرت", when={"left_at": "unset"})
    def leave(cls, env, rec):
        m = cls._mine(env, rec)
        if not rec["arrived_at"]:
            raise UserError("الوصول قبل المغادرة", 409)
        env.write(cls._name, rec["id"], {"left_at": env.now}, hooks=False)
        env.post("inspections.mission", m["id"], "presence", f"غادر المتفقد {rec['place']}")

    @action("بدء التفقد", when={"report_state": ["todo"]})
    def start(cls, env, rec):
        m = cls._mine(env, rec)
        i = env.table("inspections.inspection")
        old = env.c.execute(sa.select(i.c.id, i.c.state).where(i.c.site_id == rec["id"])).first()
        if old is not None:
            if old.state == "deleted":
                raise UserError("تقرير هذا المقر في سلة المحذوفات", 409)
            return {"inspection": old.id}
        if m["on_date"] > tunis_today(env):
            raise UserError("المهمة ليست اليوم", 409)
        p = active_profile(env)
        config = json.loads(p["config"])
        new = env.create("inspections.inspection", {
            "_system": True, "mission_id": m["id"], "site_id": rec["id"], "inspector_id": rec["inspector_id"], "target": rec["target"],
            "place": rec["place"], "unit_id": rec["unit_id"], "room": rec["room"], "governorate_id": rec["governorate_id"],
            "kind": m["kind"], "profile_id": p["id"], "profile_name": f"{p['name']} (النسخة {p['version']})",
            "key": rec["key"], "sections": rec["sections"]})
        axes = {a["key"]: a["name"] for a in config["axes"]}
        for pos, it in enumerate(config["items"], 1):
            env.create("inspections.answer", {"_system": True, "inspection_id": new["id"], "inspector_id": rec["inspector_id"], "position": pos,
                                              "item_key": it["key"], "axis": axes[it["axis"]], "text": it["text"], "weight": int(it["weight"])})
        env.write(cls._name, rec["id"], {"report_state": "in_progress"}, hooks=False)
        if m["status"] == "planned":
            env.set_state("inspections.mission", m["id"], "live", f"بدأ تفقد {rec['place']}", check=False)
        return {"inspection": new["id"]}


# ================================================================ reports
class Inspection(Model):
    _name = "inspections.inspection"
    _description = "تقرير تفقد"
    _rec_name = "place"
    _order = "id desc"
    _workflow = "state"
    _delete = "nobody"
    mission_id = Many2one("inspections.mission", "أمر المهمة", readonly=True)
    site_id = Many2one("inspections.mission_site", "المقر", readonly=True, list=False)
    inspector_id = Many2one("inspections.inspector", "المتفقد", readonly=True)
    place = Char("المكان", readonly=True)
    target = Selection([("unit", "وحدة"), ("room", "قاعة عمليات")], "المقر", readonly=True, list=False)
    unit_id = Many2one("base.unit", "الوحدة", readonly=True, list=False)
    room = Selection(ROOMS, "القاعة", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    kind = Selection(KINDS, "النوع", readonly=True, list=False)
    sections = Char("الأقسام", readonly=True, list=False)
    profile_id = Many2one("inspections.profile", "نموذج الحساب", readonly=True, list=False)
    profile_name = Char("النموذج", readonly=True, list=False)
    key = Char("مفتاح المكان", readonly=True, list=False)
    state = Selection([("in_progress", "جارٍ"), ("submitted", "مختوم"), ("deleted", "في السلة")], "الحالة", readonly=True,
                      transitions={k: [] for k in ("in_progress", "submitted", "deleted")}, default="in_progress")
    started_at = Datetime("البداية", readonly=True, list=False)
    present = Integer("الحاضرون", list=False)
    expected = Integer("المنتظرون", list=False)
    exit_seconds = Integer("تمرين الخروج (ثانية)", list=False)
    answered = Integer("البنود المجابة", readonly=True)
    score = Integer("النقطة", readonly=True)
    verdict = Char("الحكم", readonly=True)
    previous_score = Integer("النقطة السابقة للمكان", readonly=True)
    summary = Text("الخلاصة")
    head_name = Char("مسؤول الوحدة الموقِّع")
    signed_at = Datetime("التوقيع", readonly=True, list=False)
    receipt = Char("الوصل", readonly=True)
    seal = Char("البصمة SHA-256", readonly=True, list=False)
    central_inspection = Selection(YES_NO, "المركزية: التفقد", readonly=True, list=False)
    central_verdict = Selection(YES_NO, "المركزية: الحكم", readonly=True, list=False)
    central_score = Selection(YES_NO, "المركزية: النقطة", readonly=True, list=False)
    regional_inspection = Selection(YES_NO, "الجهوية: التفقد", readonly=True, list=False)
    regional_verdict = Selection(YES_NO, "الجهوية: الحكم", readonly=True, list=False)
    regional_score = Selection(YES_NO, "الجهوية: النقطة", readonly=True, list=False)
    prev_state = Char("الحالة قبل الحذف", readonly=True, list=False)
    delete_reason = Char("سبب الحذف", readonly=True, list=False)

    scope = classmethod(_own_scope)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يبدأ التقرير بزر «بدء التفقد» على المقر", 409)
        vals.update(state="in_progress", started_at=env.now, answered=0)
        return vals

    @classmethod
    def _mine(cls, env, rec):
        if my_inspector(env) != rec["inspector_id"]:
            raise UserError("للمتفقد صاحب التقرير وحده", 403)
        if rec["state"] != "in_progress":
            raise UserError("تقرير مختوم: لا يتغير", 409)

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._mine(env, rec)
        extra = set(vals) - {"present", "expected", "exit_seconds", "summary", "head_name"}
        if extra:
            raise UserError("يُحسب آليا", 409)
        m = {**rec, **vals}
        for f, hi in (("present", 500), ("expected", 500), ("exit_seconds", 3600)):
            if m.get(f) not in (None, "") and not 0 <= int(m[f]) <= hi:
                raise UserError(f"{cls._fields[f].string}: من 0 إلى {hi}", 400)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        recompute(env, rec["id"])

    @action("توقيع وإرسال", states=["in_progress"], confirm="يُختم التقرير ولا يتغير بعد ذلك؟")
    def submit(cls, env, rec):
        cls._mine(env, rec)
        config = config_of(env, rec)
        answers = answers_of(env, rec["id"])
        value = score(config, answers, rec["present"], rec["expected"], rec["exit_seconds"])
        if value is None:
            raise UserError("أجب عن بند واحد على الأقل", 400)
        if not (rec["head_name"] or "").strip():
            raise UserError("اسم مسؤول الوحدة الموقِّع", 400)
        r = env.table("inspections.recommendation")
        if env.c.execute(sa.select(r.c.id).where((r.c.inspection_id == rec["id"]) & (r.c.kind == "detailed") & r.c.priority.is_(None))).first():
            raise UserError("التوصية المفصّلة بأولويتها", 400)
        t = env.table(cls._name)
        stamp = tunis_today(env).strftime("%Y%m%d")
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.receipt.like(f"T-{stamp}-%"))).scalar() + 1
        prev = env.c.execute(sa.select(t.c.score).where((t.c.key == rec["key"]) & (t.c.state == "submitted") & (t.c.id != rec["id"]))
                             .order_by(t.c.signed_at.desc(), t.c.id.desc())).first()
        env.write(cls._name, rec["id"], {"score": value, "verdict": verdict(config, value), "signed_at": env.now, "receipt": f"T-{stamp}-{n:02d}",
                                         "previous_score": prev.score if prev else None}, hooks=False)
        if rec["target"] == "room":
            apply_policy(env, rec["id"], the_policy(env))
        else:
            env.c.execute(sa.update(r).where(r.c.inspection_id == rec["id"]).values(to_central="no", to_regional="no"))
        env.write(cls._name, rec["id"], {"seal": seal(frozen(env, rec["id"]))}, hooks=False)
        env.set_state(cls._name, rec["id"], "submitted", f"الوصل T-{stamp}-{n:02d} · النقطة {value}", check=False)
        rebuild(env, rec["id"])
        env.write("inspections.mission_site", rec["site_id"], {"report_state": "submitted"}, hooks=False)
        s = env.table("inspections.mission_site")
        left = env.c.execute(sa.select(sa.func.count()).select_from(s).where((s.c.mission_id == rec["mission_id"]) & (s.c.report_state != "submitted"))).scalar()
        if not left:
            env.set_state("inspections.mission", rec["mission_id"], "done", "أُرسلت تقارير كل المقرات", check=False)

    @action("التحقق من البصمة", states=["submitted"])
    def verify(cls, env, rec):
        ok = seal(frozen(env, rec["id"])) == rec["seal"]
        env.post(cls._name, rec["id"], "verify", "البصمة مطابقة: التقرير لم يتغير" if ok else "البصمة لا تطابق: تغيّر التقرير")
        if not ok:
            raise UserError("البصمة لا تطابق", 409)

    @action("ما تقرؤه الغرف", states=["submitted"], when={"target": ["room"]}, params=[
        {"name": "room", "string": "الغرفة", "kind": "selection", "required": True, "options": [["central", "المركزية"], ["regional", "الجهوية"]]},
        {"name": "inspection", "string": "التفقد", "kind": "selection", "required": True, "options": [["yes", "نعم"], ["no", "لا"]]},
        {"name": "verdict", "string": "الحكم", "kind": "selection", "required": True, "options": [["yes", "نعم"], ["no", "لا"]]},
        {"name": "score", "string": "النقطة", "kind": "selection", "required": True, "options": [["yes", "نعم"], ["no", "لا"]]}])
    def set_disclosure(cls, env, rec, room, inspection, verdict, score):
        _inspectorate(env)
        if room not in ("central", "regional"):
            raise UserError("الغرفة", 400)
        if room == "regional" and rec["room"] == "central":
            raise UserError("قاعة المركزية: لا غرفة جهوية", 400)
        env.write(cls._name, rec["id"], {f"{room}_inspection": inspection, f"{room}_verdict": verdict, f"{room}_score": score}, hooks=False)
        rebuild(env, rec["id"])
        env.post(cls._name, rec["id"], "disclosure", f"الغرفة {'المركزية' if room == 'central' else 'الجهوية'}: التفقد {inspection}، "
                 f"الحكم {verdict}، النقطة {score}")

    @action("حذف إلى السلة", states=["in_progress", "submitted"], danger=True,
            params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def to_bin(cls, env, rec, reason):
        _inspectorate(env)
        env.write(cls._name, rec["id"], {"prev_state": rec["state"], "delete_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "deleted", reason, check=False)
        rebuild(env, rec["id"])

    @action("استرجاع", states=["deleted"])
    def restore(cls, env, rec):
        _inspectorate(env)
        env.set_state(cls._name, rec["id"], rec["prev_state"] or "submitted", "استُرجع كما كان", check=False)
        env.write(cls._name, rec["id"], {"delete_reason": None}, hooks=False)
        rebuild(env, rec["id"])


def config_of(env, rec):
    """The model a report is scored with: the version it started with, never edited once used."""
    return json.loads(env.get("inspections.profile", rec["profile_id"])["config"])


def answers_of(env, iid):
    a = env.table("inspections.answer")
    return {r.item_key: r.answer for r in env.c.execute(sa.select(a.c.item_key, a.c.answer).where((a.c.inspection_id == iid) & a.c.answer.isnot(None)))}


def recompute(env, iid):
    rec = env.get("inspections.inspection", iid)
    config = config_of(env, rec)
    answers = answers_of(env, iid)
    value = score(config, answers, rec["present"], rec["expected"], rec["exit_seconds"])
    env.write("inspections.inspection", iid, {"answered": len(answers), "score": value,
                                              "verdict": verdict(config, value) if value is not None else None}, hooks=False)


def frozen(env, iid):
    """What the seal covers: the place, the answers, the elements, the score, the summary, the signatures, the
    recommendations."""
    rec = env.get("inspections.inspection", iid)
    a, r = env.table("inspections.answer"), env.table("inspections.recommendation")
    out = [rec["place"], rec["profile_id"], rec["present"], rec["expected"], rec["exit_seconds"], rec["score"], rec["verdict"], rec["summary"],
           rec["head_name"], rec["signed_at"], rec["receipt"]]
    out += [f"{x.item_key}={x.answer}" for x in env.c.execute(sa.select(a.c.item_key, a.c.answer).where(a.c.inspection_id == iid).order_by(a.c.position))]
    out += [f"{x.kind}|{x.item_key}|{x.priority}|{x.text}" for x in env.c.execute(sa.select(r.c.kind, r.c.item_key, r.c.priority, r.c.text)
                                                                                     .where(r.c.inspection_id == iid).order_by(r.c.position, r.c.id))]
    return out


class Answer(Model):
    _name = "inspections.answer"
    _description = "بند التفقد"
    _rec_name = "text"
    _order = "inspection_id desc, position"
    _delete = "nobody"
    inspection_id = Many2one("inspections.inspection", "التقرير", readonly=True)
    inspector_id = Many2one("inspections.inspector", "المتفقد", readonly=True, list=False)
    position = Integer("الترتيب", readonly=True, list=False)
    axis = Char("المحور", readonly=True)
    item_key = Char("البند", readonly=True, list=False)
    text = Char("نص البند", readonly=True)
    weight = Integer("الوزن", readonly=True)
    answer = Selection(ANSWERS, "الإجابة")

    scope = classmethod(_own_scope)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("البنود من نموذج الحساب", 409)
        vals["answer"] = None
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if set(vals) - {"answer"}:
            raise UserError("البند كما في النموذج", 409)
        Inspection._mine(env, env.get("inspections.inspection", rec["inspection_id"]))
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        recompute(env, rec["inspection_id"])


class Recommendation(Model):
    _name = "inspections.recommendation"
    _description = "توصية"
    _rec_name = "text"
    _order = "inspection_id desc, position, id"
    _delete = "nobody"
    inspection_id = Many2one("inspections.inspection", "التقرير", required=True)
    inspector_id = Many2one("inspections.inspector", "المتفقد", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    position = Integer("الترتيب", readonly=True, list=False)
    kind = Selection([("detailed", "مفصّلة"), ("general", "عامة")], "النوع", default="detailed")
    item_key = Char("البند", help="مفتاح بند النموذج (اختياري)", list=False)
    text = Text("التوصية", required=True, list=True)
    priority = Selection(PRIORITIES, "الأولوية")
    to_central = Selection(YES_NO, "إلى المركزية", readonly=True)
    to_regional = Selection(YES_NO, "إلى الجهوية", readonly=True)

    scope = classmethod(_own_scope)

    @classmethod
    def _check(cls, env, rep, m):
        if m.get("kind") == "general":
            m["priority"] = None
        elif m.get("priority") not in dict(PRIORITIES):
            raise UserError("التوصية المفصّلة بأولويتها", 400)
        if m.get("item_key") and m["item_key"] not in {i["key"] for i in config_of(env, rep)["items"]}:
            raise UserError("بند غير موجود في النموذج", 400)
        if not (m.get("text") or "").strip():
            raise UserError("نص التوصية", 400)

    @classmethod
    def on_create(cls, env, vals):
        rep = env.get("inspections.inspection", vals.get("inspection_id"), scoped=True)
        if rep is None:
            raise UserError("التقرير غير موجود", 404)
        Inspection._mine(env, rep)
        vals.setdefault("kind", "detailed")
        cls._check(env, rep, vals)
        t = env.table(cls._name)
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.inspection_id == rep["id"])).scalar()
        vals.update(position=n + 1, inspector_id=rep["inspector_id"], governorate_id=rep["governorate_id"], to_central="no", to_regional="no")
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        rep = env.get("inspections.inspection", rec["inspection_id"])
        Inspection._mine(env, rep)
        if set(vals) - {"kind", "item_key", "text", "priority"}:
            raise UserError("تُحدَّد الغرف عند الإرسال", 409)
        m = {**rec, **vals}
        cls._check(env, rep, m)
        vals["priority"] = m["priority"]
        return vals

    @action("سحب")
    def withdraw(cls, env, rec):
        Inspection._mine(env, env.get("inspections.inspection", rec["inspection_id"]))
        env.c.execute(sa.delete(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]))

    @action("الغرف التي تقرؤها", params=[
        {"name": "central", "string": "الغرفة المركزية", "kind": "selection", "required": True, "options": [["yes", "نعم"], ["no", "لا"]]},
        {"name": "regional", "string": "الغرفة الجهوية", "kind": "selection", "required": True, "options": [["yes", "نعم"], ["no", "لا"]]}])
    def set_audience(cls, env, rec, central, regional):
        _inspectorate(env)
        rep = env.get("inspections.inspection", rec["inspection_id"])
        if rep["state"] != "submitted" or rep["target"] != "room":
            raise UserError("توصيات تقارير غرف العمليات المختومة وحدها", 409)
        env.write(cls._name, rec["id"], {"to_central": central, "to_regional": regional}, hooks=False)
        rebuild(env, rep["id"])


# ================================================================ what the rooms read
class RoomResult(Model):
    _name = "inspections.room_result"
    _description = "نتيجة تفقد مُطلعة"
    _rec_name = "place"
    _order = "on_date desc, id desc"
    _delete = "nobody"
    inspection_id = Many2one("inspections.inspection", "التقرير", readonly=True, list=False)
    audience = Selection([("central", "الغرفة المركزية"), ("regional", "الغرفة الجهوية")], "الغرفة", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    place = Char("القاعة", readonly=True)
    on_date = Date("تاريخ التفقد", readonly=True)
    kind = Selection(KINDS, "النوع", readonly=True)
    verdict = Char("الحكم", readonly=True)
    score = Integer("النقطة", readonly=True)
    recommendations = Text("التوصيات الموجّهة", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_inspectorate(env):
            return None
        if my_inspector(env):
            return sa.false()
        t, g = env.table(cls._name), my_gov(env)
        if g is None:
            return t.c.audience == "central"
        return (t.c.audience == "regional") & (t.c.governorate_id == g)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يحدّدها التفتيش العام", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يحدّدها التفتيش العام", 409)


def rebuild(env, iid):
    """The rooms' reading of a report, rebuilt from its disclosure and its recommendations' rooms."""
    t = env.table("inspections.room_result")
    env.c.execute(sa.delete(t).where(t.c.inspection_id == iid))
    rep = env.get("inspections.inspection", iid)
    if rep["state"] != "submitted" or rep["target"] != "room":
        return 0
    r = env.table("inspections.recommendation")
    recs = env.c.execute(sa.select(r).where(r.c.inspection_id == iid).order_by(r.c.position, r.c.id)).fetchall()
    n = 0
    for room in ("central", "regional"):
        if room == "regional" and rep["room"] != "regional":
            continue
        view = room_view(rep, room)
        if not view["inspection"]:
            continue
        lines = [("" if x.priority is None else f"[{dict(PRIORITIES)[x.priority]}] ") + x.text for x in recs if getattr(x, f"to_{room}") == "yes"]
        env.create("inspections.room_result", {
            "_system": True, "inspection_id": iid, "audience": room, "governorate_id": rep["governorate_id"], "place": rep["place"],
            "on_date": (rep["signed_at"] + dt.timedelta(hours=1)).date(), "kind": rep["kind"],
            "verdict": rep["verdict"] if view["verdict"] else None, "score": rep["score"] if view["score"] else None,
            "recommendations": "؛ ".join(lines) or None})
        n += 1
    return n


# ================================================================ the first version's records, kept
class Site(Model):
    _name = "inspections.site"
    _description = "منشأة (الإصدار الأول)"
    _rec_name = "name"
    _delete = "nobody"
    name = Char("المنشأة", required=True)
    kind = Char("الصنف")
    governorate_id = Many2one("base.governorate", "الولاية")
    address = Char("العنوان")

    @classmethod
    def scope(cls, env):
        return None if is_inspectorate(env) else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        raise UserError("سجل الإصدار الأول: للاطلاع", 409)

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("سجل الإصدار الأول: للاطلاع", 409)


class Visit(Model):
    _name = "inspections.visit"
    _description = "زيارة (الإصدار الأول)"
    _rec_name = "result"
    _delete = "nobody"
    site_id = Many2one("inspections.site", "المنشأة", required=True)
    date = Date("التاريخ")
    result = Selection([("ok", "مطابقة"), ("reserve", "مطابقة باحتراز"), ("ko", "غير مطابقة")], "النتيجة")
    notes = Text("الملاحظات")

    scope = Site.scope
    on_create = Site.on_create
    on_write = Site.on_write


# ================================================================ the periodic job
def tick(env):
    """Every hour: the inspector is told of his mission the day before and reminded on the day; an external account
    past its end is closed."""
    out = {"notices": 0, "reminders": 0, "closed": 0}
    today = tunis_today(env)
    m = env.table("inspections.mission")
    for r in env.c.execute(sa.select(m.c.id, m.c.on_date, m.c.notice, m.c.ref).where((m.c.status == "planned") & (m.c.on_date >= today)
                                                                                      & (m.c.on_date <= today + dt.timedelta(days=1)))).fetchall():
        if r.on_date == today and r.notice != "reminded":
            env.write("inspections.mission", r.id, {"notice": "reminded"}, hooks=False)
            env.post("inspections.mission", r.id, "notice", f"تذكير: مهمة {r.ref} اليوم")
            out["reminders"] += 1
        elif r.on_date > today and r.notice == "none":
            env.write("inspections.mission", r.id, {"notice": "sent"}, hooks=False)
            env.post("inspections.mission", r.id, "notice", f"إعلام المتفقد: مهمة {r.ref} غدا")
            out["notices"] += 1
    i = env.table("inspections.inspector")
    for r in env.c.execute(sa.select(i.c.id).where((i.c.kind == "external") & (i.c.status.in_(["active", "lost"])) & (i.c.expires_on < today))).fetchall():
        env.set_state("inspections.inspector", r.id, "closed", "انتهت مدة الحساب", check=False)
        out["closed"] += 1
    return out
