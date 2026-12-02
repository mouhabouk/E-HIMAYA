"""إدارة الموارد البشرية: الأعوان، الملف الإداري، الغيابات، القوة العامة اليومية، الكفاءات والتكوين.

The depth of the e-Himaya personnel (services/api/app/modules/personnel, phase H1, and the agents of inv.agent), rebuilt
as an independent system:

* A member of staff: a matricule that is never given twice, the name and phone encrypted (personal data, found by whole
  words), a category (intervention, operations room, administration), a rank, a post, a unit that sets the governorate.
* The administrative file: dated entries (promotion, appointment, transfer, sanction, reward). Rank, post and unit change
  only through the file. An entry takes effect on its date (never in the future); an older decision recorded late
  enters the file without changing the current value. A transfer between two governorates is the central department's,
  and the whole file follows the agent. Cancelling the latest entry of its kind gives back what it changed.
* Absences between two dates (both included), at most a year, never overlapping another one of the same agent.
* The state of each agent today (present, or the kind of absence) and the general strength of each unit for the day,
  kept by a periodic job: intervention, room and administrative staff on their own lines, never mixed among those
  ready to intervene.
"""

import datetime as dt

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Integer, Json, Many2one, Model, Selection, Text, action

CENTRAL = "central"
RANKS = [("agent", "عون"), ("corporal", "عريف"), ("sergeant", "رقيب"), ("adjudant", "وكيل"), ("lieutenant", "ملازم"),
         ("captain", "نقيب"), ("commandant", "رائد"), ("lt_colonel", "مقدم"), ("colonel", "عقيد"), ("general", "عميد")]
CATEGORIES = [("intervention", "أعوان التدخل"), ("room", "أعوان القاعة واللوجستيك"), ("admin", "الإداريون")]
ABSENCES = [("sick", "مرض"), ("rest", "راحة"), ("annual", "عطلة سنوية"), ("compensatory", "راحة تعويضية"),
            ("paternity", "عطلة أبوة"), ("maternity", "عطلة أمومة"), ("mission", "مأمورية"), ("training", "تكوين"),
            ("other", "أخرى")]
EVENTS = [("rank", "ترقية"), ("appointment", "تسمية في خطة"), ("transfer", "نقلة"), ("sanction", "عقوبة"),
          ("reward", "مكافأة")]
STATE_KINDS = ("rank", "appointment", "transfer")
MAX_DAYS = 366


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


def unit_gov(env, unit_id):
    u = env.get("base.unit", unit_id) if unit_id else None
    if u is None:
        raise UserError("الوحدة غير موجودة", 404)
    return u["governorate_id"]


def _date(v):
    if v in (None, ""):
        return None
    return v if isinstance(v, dt.date) else dt.date.fromisoformat(str(v)[:10])


def absence_on(env, agent_id, day):
    t = env.table("hr.absence")
    r = env.c.execute(sa.select(t.c.kind).where((t.c.agent_id == agent_id) & (t.c.state == "active")
                                                & (t.c.starts_on <= day) & (t.c.ends_on >= day))
                      .order_by(t.c.starts_on)).first()
    return r.kind if r else None


class Agent(Model):
    _name = "hr.agent"
    _description = "عون"
    _rec_name = "name"
    _order = "matricule"
    _attachments = True
    _delete = "admin"
    name = Char("الاسم واللقب", required=True, encrypted=True, search=True, help="معطى شخصي مشفّر؛ يُبحث فيه بالكلمات الكاملة")
    matricule = Char("المعرف", help="لا يُسند مرتين")
    category = Selection(CATEGORIES, "الصنف", default="intervention")
    rank = Selection(RANKS, "الرتبة", readonly=True, help="من الملف الإداري: ترقية")
    post = Char("الخطة", readonly=True, help="من الملف الإداري: تسمية")
    unit_id = Many2one("base.unit", "الوحدة", ondelete="RESTRICT", help="عند الإنشاء؛ ثم من الملف الإداري: نقلة أو تسمية")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    phone = Char("الهاتف", encrypted=True, search=True, list=False)
    hired_on = Date("تاريخ الانتداب", list=False)
    today = Selection([("present", "حاضر")] + ABSENCES, "حالة اليوم", readonly=True,
                      help="تحدّثها المهمة الدورية من الغيابات")

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _unique(cls, env, matricule, rid=None):
        t = env.table(cls._name)
        cond = t.c.matricule == matricule
        if rid:
            cond = cond & (t.c.id != rid)
        if env.c.execute(sa.select(t.c.id).where(cond)).first():
            raise UserError(f"المعرف {matricule} مسند لعون آخر", 409)

    @classmethod
    def on_create(cls, env, vals):
        vals["matricule"] = (vals.get("matricule") or "").strip()
        if not vals["matricule"]:
            raise UserError("مطلوب: المعرف")
        cls._unique(env, vals["matricule"])
        if not vals.get("unit_id"):
            raise UserError("مطلوب: الوحدة")
        vals["governorate_id"] = unit_gov(env, vals["unit_id"])
        if not is_central(env) and vals["governorate_id"] != my_gov(env):
            raise UserError("تسجل الإدارة الجهوية أعوان ولايتها", 403)
        if vals.get("rank") not in (None, *dict(RANKS)):
            raise UserError("رتبة غير معروفة")
        vals["today"] = "present"
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if "unit_id" in vals and vals["unit_id"] != rec["unit_id"]:
            raise UserError("الوحدة تتغير من الملف الإداري: نقلة أو تسمية", 409)
        if "matricule" in vals:
            vals["matricule"] = (vals["matricule"] or "").strip()
            if not vals["matricule"]:
                raise UserError("مطلوب: المعرف")
            cls._unique(env, vals["matricule"], rec["id"])
        return vals


class Event(Model):
    _name = "hr.event"
    _description = "قيد في الملف الإداري"
    _rec_name = "kind"
    _order = "effective_on desc, id desc"
    _workflow = "state"
    _delete = "nobody"
    agent_id = Many2one("hr.agent", "العون", required=True)
    kind = Selection(EVENTS, "القيد", required=True)
    effective_on = Date("تاريخ النفاذ", required=True, help="لا يكون في المستقبل: يُسجَّل يوم نفاذه")
    rank = Selection(RANKS, "الرتبة الجديدة", help="للترقية")
    title = Char("العنوان", help="الخطة للتسمية، وموضوع العقوبة أو المكافأة")
    unit_id = Many2one("base.unit", "الوحدة الجديدة", ondelete="RESTRICT", help="للنقلة، واختياريا للتسمية داخل الولاية")
    from_unit_id = Many2one("base.unit", "الوحدة السابقة", readonly=True, list=False, ondelete="RESTRICT")
    previous = Json("الحال السابقة", readonly=True, list=False)
    applied = Selection([("yes", "غيّر الحال"), ("late", "قرار أقدم: في الملف فقط")], "الأثر", readonly=True)
    reference = Char("المرجع", list=False)
    note = Text("ملاحظة", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    state = Selection([("active", "ساري"), ("cancelled", "ملغى")], "الحالة", transitions={"active": [], "cancelled": []},
                      default="active")
    cancel_reason = Text("سبب الإلغاء", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _later(cls, env, agent_id, kind, day, rid=None):
        t = env.table(cls._name)
        cond = (t.c.agent_id == agent_id) & (t.c.kind == kind) & (t.c.state == "active") & (t.c.effective_on > day)
        if rid:
            cond = cond & (t.c.id != rid)
        return env.c.execute(sa.select(t.c.id).where(cond)).first() is not None

    @classmethod
    def on_create(cls, env, vals):
        agent = env.get("hr.agent", vals.get("agent_id"), scoped=True)
        if agent is None:
            raise UserError("العون غير موجود", 404)
        day = _date(vals.get("effective_on"))
        if day is None:
            raise UserError("مطلوب: تاريخ النفاذ")
        if day > env.now.date():
            raise UserError("يُسجَّل القيد يوم نفاذه، لا قبله", 400)
        kind = vals.get("kind")
        vals["title"] = (vals.get("title") or "").strip() or None
        if kind in ("appointment", "sanction", "reward") and not vals["title"]:
            raise UserError("مطلوب: العنوان", 400)
        if kind == "rank" and vals.get("rank") not in dict(RANKS):
            raise UserError("مطلوب: الرتبة الجديدة", 400)
        if kind == "transfer" and not vals.get("unit_id"):
            raise UserError("مطلوب: الوحدة الجديدة", 400)
        vals.update(state="active", governorate_id=agent["governorate_id"], applied="yes", previous={})
        if kind in STATE_KINDS and cls._later(env, agent["id"], kind, day):
            vals["applied"] = "late"  # an older decision recorded late: in the file, the current value stays
            return vals
        changes = {}
        if kind == "rank":
            vals["previous"] = {"rank": agent["rank"]}
            changes["rank"] = vals["rank"]
        elif kind == "appointment":
            vals["previous"] = {"post": agent["post"]}
            changes["post"] = vals["title"]
            if vals.get("unit_id") and vals["unit_id"] != agent["unit_id"]:
                if unit_gov(env, vals["unit_id"]) != agent["governorate_id"]:
                    raise UserError("وحدة في ولاية أخرى: سجّل نقلة", 400)
                vals["previous"]["unit_id"] = agent["unit_id"]
                vals["from_unit_id"] = agent["unit_id"]
                changes["unit_id"] = vals["unit_id"]
        elif kind == "transfer":
            if vals["unit_id"] == agent["unit_id"]:
                raise UserError("العون في هذه الوحدة", 400)
            gid = unit_gov(env, vals["unit_id"])
            if gid != agent["governorate_id"] and not is_central(env):
                raise UserError("النقلة بين ولايتين للإدارة المركزية", 403)
            vals["previous"] = {"unit_id": agent["unit_id"], "governorate_id": agent["governorate_id"]}
            vals["from_unit_id"] = agent["unit_id"]
            changes.update(unit_id=vals["unit_id"], governorate_id=gid)
        if changes:
            env.write("hr.agent", agent["id"], changes, hooks=False)
            if changes.get("governorate_id") not in (None, agent["governorate_id"]):
                move_file(env, agent["id"], changes["governorate_id"])
                vals["governorate_id"] = changes["governorate_id"]
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.post("hr.agent", rec["agent_id"], "dossier", f"{dict(EVENTS)[rec['kind']]}: "
                 f"{dict(RANKS).get(rec.get('rank')) or rec.get('title') or env.display('base.unit', rec.get('unit_id')) or ''}",
                 {"event_id": rec["id"], "applied": rec["applied"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        allowed = {"reference", "note"}
        if set(vals) - allowed:
            raise UserError("قيد الملف لا يُعدَّل: ألغه بسبب وسجّل قيدا جديدا", 409)
        return vals

    @action("إلغاء القيد", states=["active"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        prev = rec.get("previous") or {}
        agent = env.get("hr.agent", rec["agent_id"])
        if rec["kind"] in STATE_KINDS and rec.get("applied") == "yes" and prev \
                and not cls._later(env, agent["id"], rec["kind"], _date(rec["effective_on"]), rec["id"]):
            back = {}
            if rec["kind"] == "rank":
                back["rank"] = prev.get("rank")
            elif rec["kind"] == "appointment":
                back["post"] = prev.get("post")
                if prev.get("unit_id"):
                    back["unit_id"] = prev["unit_id"]
            else:
                if prev["governorate_id"] != agent["governorate_id"] and not is_central(env):
                    raise UserError("إلغاء نقلة بين ولايتين للإدارة المركزية", 403)
                back.update(unit_id=prev["unit_id"], governorate_id=prev["governorate_id"])
            env.write("hr.agent", agent["id"], back, hooks=False)
            if back.get("governorate_id") not in (None, agent["governorate_id"]):
                move_file(env, agent["id"], back["governorate_id"])
        env.write(cls._name, rec["id"], {"cancel_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "cancelled", reason, check=False)
        env.post("hr.agent", rec["agent_id"], "dossier", f"أُلغي قيد {dict(EVENTS)[rec['kind']]}: {reason}", {"event_id": rec["id"]})


def move_file(env, agent_id, gid):
    """The file follows the agent to the new governorate (the central department moves it)."""
    for model in ("hr.event", "hr.absence"):
        t = env.table(model)
        env.c.execute(sa.update(t).where(t.c.agent_id == agent_id).values(governorate_id=gid))


class Absence(Model):
    _name = "hr.absence"
    _description = "غياب"
    _rec_name = "kind"
    _order = "starts_on desc, id desc"
    _workflow = "state"
    _delete = "nobody"
    agent_id = Many2one("hr.agent", "العون", required=True)
    kind = Selection(ABSENCES, "النوع", required=True)
    starts_on = Date("من", required=True)
    ends_on = Date("إلى", required=True, help="اليومان داخلان")
    reference = Char("المرجع", list=False)
    note = Text("ملاحظة", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    state = Selection([("active", "ساري"), ("cancelled", "ملغى")], "الحالة", transitions={"active": [], "cancelled": []},
                      default="active")
    cancel_reason = Text("سبب الإلغاء", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, env, agent_id, start, end, rid=None):
        start, end = _date(start), _date(end)
        if start is None or end is None or end < start:
            raise UserError("تاريخ النهاية قبل البداية", 400)
        if (end - start).days > MAX_DAYS:
            raise UserError("الغياب سنة على الأكثر", 400)
        t = env.table(cls._name)
        cond = (t.c.agent_id == agent_id) & (t.c.state == "active") & (t.c.starts_on <= end) & (t.c.ends_on >= start)
        if rid:
            cond = cond & (t.c.id != rid)
        if env.c.execute(sa.select(t.c.id).where(cond)).first():
            raise UserError("يتداخل مع غياب آخر لهذا العون", 409)

    @classmethod
    def on_create(cls, env, vals):
        agent = env.get("hr.agent", vals.get("agent_id"), scoped=True)
        if agent is None:
            raise UserError("العون غير موجود", 404)
        cls._check(env, agent["id"], vals.get("starts_on"), vals.get("ends_on"))
        vals.update(state="active", governorate_id=agent["governorate_id"])
        return vals

    @classmethod
    def after_create(cls, env, rec):
        refresh_today(env, rec["agent_id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["state"] != "active":
            raise UserError("غياب ملغى: لا يُعدَّل", 409)
        if "agent_id" in vals and vals["agent_id"] != rec["agent_id"]:
            raise UserError("لا يتغير عون الغياب", 409)
        merged = {**rec, **vals}
        cls._check(env, rec["agent_id"], merged["starts_on"], merged["ends_on"], rec["id"])
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        refresh_today(env, rec["agent_id"])

    @action("إلغاء الغياب", states=["active"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        env.write(cls._name, rec["id"], {"cancel_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "cancelled", reason, check=False)
        refresh_today(env, rec["agent_id"])


def refresh_today(env, agent_id, day=None):
    kind = absence_on(env, agent_id, day or env.now.date()) or "present"
    env.write("hr.agent", agent_id, {"today": kind}, hooks=False)


class Strength(Model):
    _name = "hr.strength"
    _description = "القوة العامة اليومية"
    _rec_name = "unit_id"
    _order = "date desc, governorate_id, unit_id"
    _delete = "nobody"
    date = Date("اليوم", readonly=True)
    unit_id = Many2one("base.unit", "الوحدة", readonly=True, ondelete="CASCADE")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    intervention_total = Integer("أعوان التدخل", readonly=True)
    intervention_present = Integer("الحاضرون منهم", readonly=True)
    room_total = Integer("أعوان القاعة", readonly=True, list=False)
    room_present = Integer("الحاضرون منهم", readonly=True, list=False)
    admin_total = Integer("الإداريون", readonly=True, list=False)
    admin_present = Integer("الحاضرون منهم", readonly=True, list=False)
    absent = Json("الغائبون حسب النوع", readonly=True, list=False)
    computed_at = Datetime("حُسبت", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        if env.user.id is not None:
            raise UserError("تحسبها المهمة الدورية", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("تحسبها المهمة الدورية", 409)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)


def daily(env):
    """The state of each agent today and the general strength of each unit for the day (kept by the hour)."""
    day = env.now.date()
    a, s = env.table("hr.agent"), env.table("hr.strength")
    agents = env.c.execute(sa.select(a.c.id, a.c.unit_id, a.c.governorate_id, a.c.category, a.c.today)).fetchall()
    units = {}
    changed = 0
    for ag in agents:
        kind = absence_on(env, ag.id, day) or "present"
        if kind != ag.today:
            env.c.execute(sa.update(a).where(a.c.id == ag.id).values(today=kind))
            changed += 1
        if ag.unit_id is None:
            continue
        u = units.setdefault(ag.unit_id, {"governorate_id": ag.governorate_id, "absent": {},
                                          **{f"{c}_{x}": 0 for c, _ in CATEGORIES for x in ("total", "present")}})
        cat = ag.category or "intervention"
        u[f"{cat}_total"] += 1
        if kind == "present":
            u[f"{cat}_present"] += 1
        else:
            u["absent"][kind] = u["absent"].get(kind, 0) + 1
    env.c.execute(sa.delete(s).where(s.c.date == day))
    for uid, vals in units.items():
        env.c.execute(sa.insert(s).values(date=day, unit_id=uid, computed_at=env.now, create_date=env.now,
                                          write_date=env.now, **vals))
    return {"agents": len(agents), "changed": changed, "units": len(units)}


class Skill(Model):
    _name = "hr.skill"
    _description = "كفاءة"
    _rec_name = "skill"
    agent_id = Many2one("hr.agent", "العون", required=True)
    skill = Char("الكفاءة", required=True, help="سياقة ثقيلة، غوص، إسعاف، تسلق...")
    level = Selection([("1", "مبتدئ"), ("2", "متمكن"), ("3", "خبير")], "المستوى")
    cert_expires = Date("انتهاء الشهادة")

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, g = env.table(cls._name), env.table("hr.agent")
        return t.c.agent_id.in_(sa.select(g.c.id).where(g.c.governorate_id == my_gov(env)))


class Training(Model):
    _name = "hr.training"
    _description = "تكوين"
    _rec_name = "course"
    agent_id = Many2one("hr.agent", "العون", required=True)
    course = Char("الدورة", required=True)
    date = Date("التاريخ")
    result = Selection([("passed", "ناجح"), ("failed", "راسب"), ("running", "جارٍ")], "النتيجة")

    @classmethod
    def scope(cls, env):
        return Skill.scope.__func__(cls, env)
