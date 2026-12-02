"""إدارة مراكز العمليات وتوزيع الوحدات: الحوادث، التكليفات، الدعم بين الولايات، التعليمات، المستويات العملياتية، المناوبات.

The depth of the e-Himaya operations rooms (services/api/app/modules/ops), rebuilt as an independent system:

* Operational level per governorate (levels.py, requirements §6.4): normal, crisis or disaster. A regional room moves
  its own governorate between normal and crisis; a disaster is declared and lifted by the central room only. A change
  reaches every open incident of the governorate (its level and its command level) and stays on the timeline.
* Incidents (incidents.py): a title, a category and its classification (FR-C-09: only the classifications of the
  category, or "other"), a severity, a position that sets the lead governorate, participating governorates, a status
  open -> closed or merged into another incident. The command level follows the rule of phase 9 §5.3: central when
  the incident has no lead, involves several governorates, sits in a governorate in crisis or disaster, or reaches the
  critical severity; regional otherwise. The central room may set it by hand, and give it back to the rule.
* Assignments (interventions.py): a unit and its means on an incident, ordered -> en route -> on scene -> released, or
  cancelled with a reason; every step keeps its time. The same means is never engaged twice at once, and an incident
  is not closed while means are still engaged.
* Support between governorates (requests.py): a room asks another governorate for means; only the asked room (or
  the central room) approves or refuses, and an approval may engage a unit of that governorate at once. The supporting
  governorate joins the incident.
* Directives (committee.py): the central room issues a directive to one governorate or to all; each regional room
  acknowledges it, and the directive shows who did and who did not.
* Shifts (shifts.py): one open shift per centre at a time; closing it requires the handover note.
"""

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Boolean, Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
CATEGORIES = [("sos", "نجدة عاجلة"), ("fire", "حريق"), ("flood", "فيضان"), ("traffic_accident", "حادث مرور"),
              ("drowning", "غرق"), ("landslide", "انزلاق تربة"), ("chemical_leak", "تسرب كيميائي"),
              ("medical", "حالة صحية"), ("other", "غيرها")]
CLASSIFICATIONS = {
    "fire": [("forest_fire", "حريق غابات"), ("crop_fire", "حريق مزروعات"), ("residential_fire", "حريق سكني"),
             ("industrial_fire", "حريق صناعي"), ("vehicle_fire", "حريق مركبة")],
    "flood": [("river_flood", "فيضان وادٍ"), ("urban_flood", "فيضان حضري"), ("flash_flood", "سيل جارف")],
    "traffic_accident": [("road_accident", "حادث طريق"), ("chemical_road_accident", "حادث نقل مواد خطرة"),
                         ("rail_accident", "حادث سكة حديدية")],
    "drowning": [("beach", "شاطئ"), ("dam_or_lake", "سد أو بحيرة"), ("well", "بئر")],
    "landslide": [("landslide", "انزلاق"), ("rockfall", "سقوط صخور"), ("building_collapse", "انهيار مبنى")],
    "chemical_leak": [("industrial_leak", "تسرب صناعي"), ("transport_leak", "تسرب أثناء النقل"), ("gas_leak", "تسرب غاز")],
    "medical": [("cardiac", "حالة قلبية"), ("trauma", "إصابة بليغة"), ("mass_casualty", "إصابات جماعية")],
    "sos": [], "other": [],
}
ALL_CLASSIFICATIONS = [o for opts in CLASSIFICATIONS.values() for o in opts] + [("other", "أخرى")]
LEVELS = [("normal", "عادي"), ("crisis", "أزمة"), ("disaster", "كارثة")]
LEVEL_MOVES = {"normal": ["crisis", "disaster"], "crisis": ["normal", "disaster"], "disaster": ["crisis", "normal"]}
COMMAND = [("regional", "جهوية"), ("central", "مركزية")]
COMMAND_REASONS = {"no_lead": "لا ولاية رئيسية", "multi_gouvernorat": "عدة ولايات", "lead_level": "مستوى الولاية",
                   "severity": "الخطورة", "automatic": "القاعدة الآلية", "manual": "حددته الغرفة المركزية"}
RESOURCE_KINDS = [("fire_engine", "شاحنة إطفاء"), ("water_tanker", "صهريج ماء"), ("ambulance", "سيارة إسعاف"),
                  ("rescue_vehicle", "وسيلة إنقاذ"), ("heavy_equipment", "آليات ثقيلة"), ("drone", "طائرة مسيّرة"),
                  ("large_extinguisher", "مطفأة كبيرة"), ("boat", "زورق"), ("command_vehicle", "وسيلة قيادة"),
                  ("other", "أخرى")]
ACTIVE = ("ordered", "en_route", "on_scene")
CRITICAL_SEVERITY = 4


# ---------------------------------------------------------------- helpers
def my_room(env):
    return getattr(env.user, "room", None) or CENTRAL


def is_central(env):
    return env.user.is_admin or my_room(env) == CENTRAL


def gov_id(env, code):
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.id).where(t.c.code == str(code))).first()
    return r.id if r else None


def my_gov(env):
    return None if my_room(env) == CENTRAL else gov_id(env, my_room(env))


def room_label(env):
    if my_room(env) == CENTRAL:
        return "الغرفة المركزية"
    return f"الغرفة الجهوية {env.display('base.governorate', my_gov(env)) or my_room(env)}"


def level_of(env, gid):
    if not gid:
        return "normal"
    t = env.table("opscentres.level")
    r = env.c.execute(sa.select(t.c.level).where(t.c.governorate_id == gid)).first()
    return (r.level if r else None) or "normal"


def participants(env, incident_id):
    t = env.table("opscentres.incident_gov")
    return [r.governorate_id for r in env.c.execute(sa.select(t.c.governorate_id).where(t.c.incident_id == incident_id))]


def automatic_level(env, rec):
    if not rec.get("governorate_id"):
        return "central", "no_lead"
    if [g for g in participants(env, rec["id"]) if g != rec["governorate_id"]]:
        return "central", "multi_gouvernorat"
    if level_of(env, rec["governorate_id"]) in ("crisis", "disaster"):
        return "central", "lead_level"
    if rec.get("severity") is not None and rec["severity"] >= int(env.setting("opscentres.critical_severity", CRITICAL_SEVERITY)):
        return "central", "severity"
    return "regional", "automatic"


def recompute_command(env, incident_id):
    """The automatic command level (not while the central room holds it by hand), recorded when it changes."""
    rec = env.get("opscentres.incident", incident_id)
    if rec["command_level_manual"] or rec["status"] == "merged":
        return
    level, reason = automatic_level(env, rec)
    vals = {"op_level": level_of(env, rec.get("governorate_id"))}
    if level != rec["command_level"] or COMMAND_REASONS[reason] != rec.get("command_level_reason"):
        vals.update(command_level=level, command_level_reason=COMMAND_REASONS[reason])
        if level != rec["command_level"]:
            labels = dict(COMMAND)
            env.post("opscentres.incident", incident_id, "command_level",
                     f"مستوى القيادة: {labels.get(rec['command_level'], '—')} ← {labels[level]} ({COMMAND_REASONS[reason]})",
                     {"from": rec["command_level"], "to": level, "reason": reason})
    env.write("opscentres.incident", incident_id, vals, hooks=False)


def _visible_incidents(env):
    """The incidents a regional room sees: those its governorate leads and those it takes part in."""
    gid = my_gov(env)
    t, p = env.table("opscentres.incident"), env.table("opscentres.incident_gov")
    return sa.or_(t.c.governorate_id == gid, t.c.id.in_(sa.select(p.c.incident_id).where(p.c.governorate_id == gid)))


def _check_open(env, incident_id):
    inc = env.get("opscentres.incident", incident_id)
    if inc is None:
        raise UserError("الحادث غير موجود", 404)
    if inc["status"] != "open":
        raise UserError("الحادث ليس مفتوحا", 409)
    return inc


# ---------------------------------------------------------------- centres
class Centre(Model):
    _name = "opscentres.centre"
    _description = "مركز عمليات"
    _rec_name = "name"
    name = Char("المركز", required=True)
    level = Selection([("national", "وطني"), ("regional", "جهوي"), ("local", "محلي")], "المستوى")
    governorate_id = Many2one("base.governorate", "الولاية")
    unit_id = Many2one("base.unit", "الوحدة الحاضنة", list=False)
    phone = Char("الهاتف")

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        return env.table(cls._name).c.governorate_id == my_gov(env)


# ---------------------------------------------------------------- operational level of each governorate
class Level(Model):
    _name = "opscentres.level"
    _description = "المستوى العملياتي للولاية"
    _rec_name = "governorate_id"
    _order = "governorate_id"
    _workflow = "level"
    _delete = "nobody"
    governorate_id = Many2one("base.governorate", "الولاية", required=True, ondelete="RESTRICT")
    level = Selection(LEVELS, "المستوى", transitions=LEVEL_MOVES, default="normal")
    since = Datetime("منذ", readonly=True)
    reason = Text("السبب", readonly=True)
    set_by = Char("حدده", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            raise UserError("تُنشأ مستويات الولايات من الغرفة المركزية", 403)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where(t.c.governorate_id == vals.get("governorate_id"))).first():
            raise UserError("لهذه الولاية مستوى من قبل", 409)
        vals["level"], vals["since"] = "normal", env.now
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"]:
            raise UserError("لا تتغير ولاية المستوى", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if not note:
            raise UserError("اذكر سبب تغيير المستوى", 400)
        if not is_central(env):
            # a regional room acts on its own governorate, between normal and crisis; a disaster is central
            if rec["governorate_id"] != my_gov(env):
                raise UserError("لا تغيّر الغرفة الجهوية إلا مستوى ولايتها", 403)
            if "disaster" in (old, new):
                raise UserError("إعلان الكارثة ورفعها للغرفة المركزية", 403)
        extra = {"since": env.now, "reason": note, "set_by": env.user.name}
        env.write(cls._name, rec["id"], {"level": new, **extra}, hooks=False)  # first, so that the incidents see it
        t = env.table("opscentres.incident")
        for inc in env.search("opscentres.incident", (t.c.governorate_id == rec["governorate_id"]) & (t.c.status == "open")):
            env.post("opscentres.incident", inc["id"], "level", f"المستوى العملياتي للولاية: {dict(LEVELS)[new]}", {"level": new})
            recompute_command(env, inc["id"])
        return extra


# ---------------------------------------------------------------- incidents
class Incident(Model):
    _name = "opscentres.incident"
    _description = "حادث"
    _rec_name = "name"
    _order = "opened_at desc, id desc"
    _workflow = "status"
    _attachments = True
    _delete = "admin"
    name = Char("الحادث", required=True)
    category = Selection(CATEGORIES, "الصنف", required=True)
    classification = Selection(ALL_CLASSIFICATIONS, "التصنيف", help="تصنيفات الصنف وحدها، أو «أخرى»")
    severity = Integer("الخطورة", help="1 إلى 5؛ تبلغ الخطورة الحرجة فتصير القيادة مركزية")
    status = Selection([("open", "مفتوح"), ("closed", "مغلق"), ("merged", "مدمج")], "الحالة",
                       transitions={"open": ["closed"], "closed": ["open"], "merged": []}, default="open")
    outcome = Selection([("resolved", "عولج"), ("false_alarm", "إنذار كاذب"), ("transferred", "أُحيل")], "النتيجة", list=False)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    governorate_id = Many2one("base.governorate", "الولاية الرئيسية", help="من الموقع؛ تقود غرفتها الحادث")
    delegation_id = Many2one("base.delegation", "المعتمدية", list=False)
    sector_id = Many2one("base.sector", "العمادة", list=False)
    address = Char("العنوان", list=False)
    op_level = Selection(LEVELS, "المستوى العملياتي", readonly=True)
    command_level = Selection(COMMAND, "مستوى القيادة", readonly=True)
    command_level_reason = Char("سبب مستوى القيادة", readonly=True, list=False)
    command_level_manual = Boolean("قيادة محددة يدويا", readonly=True, list=False)
    merged_into = Many2one("opscentres.incident", "أُدمج في", readonly=True, list=False)
    opened_by = Char("فتحه", readonly=True, list=False)
    opened_at = Datetime("وقت الفتح", readonly=True)
    closed_at = Datetime("وقت الإغلاق", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else _visible_incidents(env)

    @classmethod
    def _check_classification(cls, vals):
        c = vals.get("classification")
        if c and c != "other" and c not in [k for k, _ in CLASSIFICATIONS.get(vals.get("category"), [])]:
            raise UserError("التصنيف لا يوافق صنف الحادث")
        sev = vals.get("severity")
        if sev is not None and not 1 <= int(sev) <= 5:
            raise UserError("الخطورة من 1 إلى 5")

    @classmethod
    def on_create(cls, env, vals):
        cls._check_classification(vals)
        vals.update(status="open", opened_at=env.now, opened_by=f"{env.user.name} ({room_label(env)})",
                    command_level="regional", command_level_manual=False)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        rec = env.get(cls._name, rec["id"])
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            # a regional room opens an incident outside its governorate: it takes part in it, the lead stays there
            env.create("opscentres.incident_gov", {"incident_id": rec["id"], "governorate_id": my_gov(env),
                                                   "role": "participant", "reason": "فتحته هذه الغرفة"})
        recompute_command(env, rec["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] != "open":
            raise UserError("الحادث ليس مفتوحا: لا يُعدَّل", 409)
        cls._check_classification({**rec, **vals})
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if new == "closed":
            if not rec.get("outcome"):
                raise UserError("اختر نتيجة الحادث قبل إغلاقه", 400)
            a = env.table("opscentres.assignment")
            if env.c.execute(sa.select(a.c.id).where((a.c.incident_id == rec["id"]) & a.c.status.in_(ACTIVE))).first():
                raise UserError("وسائل ما زالت مكلفة بهذا الحادث: حررها أو ألغ تكليفها قبل الإغلاق", 409)
            return {"closed_at": env.now}
        if new == "open":
            if not note:
                raise UserError("اذكر سبب إعادة الفتح", 400)
            return {"closed_at": None, "outcome": None}
        return {}

    @classmethod
    def after_write(cls, env, rec, old):
        if any(rec.get(k) != old.get(k) for k in ("governorate_id", "severity")):
            recompute_command(env, rec["id"])

    @action("إضافة ولاية مشاركة", states=["open"], params=[
        {"name": "governorate", "string": "الولاية", "kind": "many2one", "comodel": "base.governorate", "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def add_governorate(cls, env, rec, governorate, reason):
        gid = int(governorate)
        if gid == rec.get("governorate_id") or gid in participants(env, rec["id"]):
            raise UserError("الولاية مشاركة من قبل", 409)
        env.create("opscentres.incident_gov", {"incident_id": rec["id"], "governorate_id": gid, "role": "participant",
                                               "reason": reason})
        env.post(cls._name, rec["id"], "governorate", f"ولاية مشاركة: {env.display('base.governorate', gid)}", {"reason": reason})
        recompute_command(env, rec["id"])

    @action("تحديد مستوى القيادة", states=["open"], params=[
        {"name": "level", "string": "المستوى", "kind": "selection", "required": True,
         "options": [["auto", "القاعدة الآلية"], ["regional", "جهوية"], ["central", "مركزية"]]},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def set_command_level(cls, env, rec, level, reason):
        if not is_central(env):
            raise UserError("تحدد الغرفة المركزية مستوى القيادة", 403)
        if level == "auto":
            env.write(cls._name, rec["id"], {"command_level_manual": False}, hooks=False)
            env.post(cls._name, rec["id"], "command_level", "عاد مستوى القيادة إلى القاعدة الآلية", {"reason": reason})
            recompute_command(env, rec["id"])
            return
        if level not in dict(COMMAND):
            raise UserError("مستوى غير معروف")
        env.write(cls._name, rec["id"], {"command_level": level, "command_level_manual": True,
                                         "command_level_reason": COMMAND_REASONS["manual"]}, hooks=False)
        env.post(cls._name, rec["id"], "command_level", f"مستوى القيادة: {dict(COMMAND)[level]} (يدويا): {reason}",
                 {"to": level, "manual": True, "reason": reason})

    @action("دمج في حادث آخر", states=["open"], danger=True, params=[
        {"name": "target", "string": "الحادث الذي يُدمج فيه", "kind": "many2one", "comodel": "opscentres.incident", "required": True}])
    def merge(cls, env, rec, target):
        tid = int(target)
        if tid == rec["id"]:
            raise UserError("لا يُدمج الحادث في نفسه", 409)
        if env.get(cls._name, tid, scoped=True) is None:
            raise UserError("الحادث غير موجود", 404)
        _check_open(env, tid)
        a = env.table("opscentres.assignment")
        env.c.execute(sa.update(a).where(a.c.incident_id == rec["id"]).values(incident_id=tid))  # the means follow
        env.write(cls._name, rec["id"], {"merged_into": tid}, hooks=False)
        env.set_state(cls._name, rec["id"], "merged", f"أُدمج في {env.display(cls._name, tid)}", check=False)  # only through this button
        env.post(cls._name, tid, "merge", f"أُدمج فيه الحادث {rec['name']}", {"from": rec["id"]})


class IncidentGov(Model):
    _name = "opscentres.incident_gov"
    _description = "ولاية مشاركة في حادث"
    _rec_name = "governorate_id"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", required=True, ondelete="RESTRICT")
    role = Selection([("participant", "مشاركة"), ("support", "داعمة")], "الدور", readonly=True)
    reason = Text("السبب", readonly=True)
    added_by = Char("أضافها", readonly=True)
    added_at = Datetime("وقت الإضافة", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        vals.update(added_by=env.user.name, added_at=env.now)
        vals.setdefault("role", "participant")
        return vals

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, i = env.table(cls._name), env.table("opscentres.incident")
        return t.c.incident_id.in_(sa.select(i.c.id).where(_visible_incidents(env)))


# ---------------------------------------------------------------- support between governorates
class Request(Model):
    _name = "opscentres.request"
    _description = "طلب دعم بين الولايات"
    _rec_name = "reason"
    _order = "requested_at desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    to_governorate_id = Many2one("base.governorate", "الولاية المطلوبة", required=True, ondelete="RESTRICT")
    resource_kind = Selection(RESOURCE_KINDS, "نوع الوسيلة", required=True)
    quantity = Integer("العدد", default=1)
    reason = Text("السبب", required=True)
    status = Selection([("pending", "ينتظر الجواب"), ("approved", "قُبل"), ("refused", "رُفض"), ("cancelled", "أُلغي")], "الحالة",
                       transitions={"pending": ["approved", "refused", "cancelled"], "approved": [], "refused": [], "cancelled": []},
                       default="pending")
    from_room = Char("رمز الغرفة الطالبة", readonly=True, list=False)
    from_room_name = Char("الغرفة الطالبة", readonly=True)
    requested_by = Char("طلبه", readonly=True, list=False)
    requested_at = Datetime("وقت الطلب", readonly=True)
    decided_by = Char("أجاب", readonly=True, list=False)
    decided_at = Datetime("وقت الجواب", readonly=True, list=False)
    decision_note = Text("ملاحظة الجواب", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.from_room == my_room(env), t.c.to_governorate_id == my_gov(env))

    @classmethod
    def on_create(cls, env, vals):
        inc = _check_open(env, vals.get("incident_id"))
        if env.get("opscentres.incident", inc["id"], scoped=True) is None:
            raise UserError("الحادث غير موجود", 404)
        if vals.get("to_governorate_id") == my_gov(env):
            raise UserError("لا تطلب الغرفة الدعم من ولايتها", 409)
        if (vals.get("quantity") or 1) < 1:
            raise UserError("العدد 1 فأكثر")
        vals.update(status="pending", from_room=my_room(env), from_room_name=room_label(env),
                    requested_by=env.user.name, requested_at=env.now)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.post("opscentres.incident", rec["incident_id"], "request",
                 f"طلب دعم من {env.display('base.governorate', rec['to_governorate_id'])}: {rec['quantity'] or 1} × "
                 f"{dict(RESOURCE_KINDS)[rec['resource_kind']]}", {"request_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] != "pending":
            raise UserError("أُجيب عن الطلب: لا يُعدَّل", 409)
        if {"incident_id", "to_governorate_id"} & set(vals) and any(vals[k] != rec[k] for k in ("incident_id", "to_governorate_id") if k in vals):
            raise UserError("ألغ الطلب وقدم طلبا جديدا", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if new in ("approved", "refused"):
            if not is_central(env) and rec["to_governorate_id"] != my_gov(env):
                raise UserError("تجيب عن الطلب الولايةُ المطلوبة أو الغرفة المركزية", 403)
            if new == "refused" and not note:
                raise UserError("اذكر سبب الرفض", 400)
            if new == "approved":
                _check_open(env, rec["incident_id"])
        if new == "cancelled":
            if not is_central(env) and rec["from_room"] != my_room(env):
                raise UserError("تلغي الطلبَ الغرفةُ التي قدمته", 403)
        if new == "approved":
            gid = rec["to_governorate_id"]
            inc = env.get("opscentres.incident", rec["incident_id"])
            if gid != inc.get("governorate_id") and gid not in participants(env, inc["id"]):
                env.create("opscentres.incident_gov", {"incident_id": inc["id"], "governorate_id": gid, "role": "support",
                                                       "reason": "قبلت طلب دعم"})
        labels = {"approved": "قُبل", "refused": "رُفض", "cancelled": "أُلغي"}
        env.post("opscentres.incident", rec["incident_id"], "request",
                 f"طلب الدعم من {env.display('base.governorate', rec['to_governorate_id'])}: {labels[new]}"
                 + (f" ({note})" if note else ""), {"request_id": rec["id"], "to": new})
        return {"decided_by": env.user.name, "decided_at": env.now, "decision_note": note}

    @action("قبول وتكليف وحدة", states=["pending"], params=[
        {"name": "unit", "string": "الوحدة", "kind": "many2one", "comodel": "base.unit", "required": True},
        {"name": "resource", "string": "الوسيلة", "kind": "char"},
        {"name": "note", "string": "ملاحظة", "kind": "text"}])
    def approve_and_assign(cls, env, rec, unit, resource=None, note=None):
        u = env.get("base.unit", int(unit))
        if u is None or u["governorate_id"] != rec["to_governorate_id"]:
            raise UserError("الوحدة ليست من الولاية المطلوبة", 403)
        env.set_state(cls._name, rec["id"], "approved", note)
        env.create("opscentres.assignment", {"incident_id": rec["incident_id"], "unit_id": u["id"], "request_id": rec["id"],
                                             "resource_kind": rec["resource_kind"], "resource": resource or None,
                                             "order": rec["reason"]})
        recompute_command(env, rec["incident_id"])


# ---------------------------------------------------------------- assignments
class Assignment(Model):
    _name = "opscentres.assignment"
    _description = "تكليف"
    _rec_name = "resource"
    _order = "ordered_at desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    unit_id = Many2one("base.unit", "الوحدة", required=True, ondelete="RESTRICT")
    resource_kind = Selection(RESOURCE_KINDS, "نوع الوسيلة")
    resource = Char("الوسيلة", help="رمز الوسيلة أو تسميتها؛ لا تُكلف الوسيلة نفسها مرتين في آن واحد")
    order = Text("أمر التكليف", list=False)
    crew_count = Integer("عدد الأعوان", list=False)
    contact_phone = Char("هاتف رئيس الفريق", encrypted=True, list=False)
    status = Selection([("ordered", "صدر الأمر"), ("en_route", "في الطريق"), ("on_scene", "في المكان"),
                        ("released", "حُرر"), ("cancelled", "أُلغي")], "الحالة",
                       transitions={"ordered": ["en_route", "on_scene", "cancelled"], "en_route": ["on_scene", "cancelled"],
                                    "on_scene": ["released"], "released": [], "cancelled": []}, default="ordered")
    request_id = Many2one("opscentres.request", "طلب الدعم", readonly=True, list=False)
    ordered_by = Char("أصدر الأمر", readonly=True, list=False)
    ordered_at = Datetime("وقت الأمر", readonly=True)
    en_route_at = Datetime("الانطلاق", readonly=True, list=False)
    on_scene_at = Datetime("الوصول", readonly=True, list=False)
    released_at = Datetime("التحرير", readonly=True, list=False)
    cancelled_at = Datetime("الإلغاء", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        """Whoever sees the incident sees its means; a room also sees the means of its own units sent elsewhere."""
        if is_central(env):
            return None
        t, i, u = env.table(cls._name), env.table("opscentres.incident"), env.table("base.unit")
        return sa.or_(t.c.incident_id.in_(sa.select(i.c.id).where(_visible_incidents(env))),
                      t.c.unit_id.in_(sa.select(u.c.id).where(u.c.governorate_id == my_gov(env))))

    @classmethod
    def on_create(cls, env, vals):
        inc = _check_open(env, vals.get("incident_id"))
        if not env.get("opscentres.incident", inc["id"], scoped=True) and not vals.get("request_id"):
            raise UserError("الحادث غير موجود", 404)
        if vals.get("resource"):
            t = env.table(cls._name)
            busy = env.c.execute(sa.select(t.c.id).where((t.c.unit_id == vals.get("unit_id")) & (t.c.resource == vals["resource"])
                                                         & t.c.status.in_(ACTIVE))).first()
            if busy:
                raise UserError(f"الوسيلة {vals['resource']} مكلفة من قبل", 409)
        vals.update(status="ordered", ordered_at=env.now, ordered_by=env.user.name)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.post("opscentres.incident", rec["incident_id"], "assignment",
                 f"تكليف: {env.display('base.unit', rec['unit_id'])} {rec.get('resource') or ''}".strip(),
                 {"assignment_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] in ("released", "cancelled"):
            raise UserError("التكليف منتهٍ: لا يُعدَّل", 409)
        for k in ("incident_id", "unit_id"):
            if k in vals and vals[k] != rec[k]:
                raise UserError("لا يتغير حادث التكليف ولا وحدته: ألغه وأصدر تكليفا جديدا", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if new == "cancelled" and not note:
            raise UserError("اذكر سبب الإلغاء", 400)
        extra = {f"{new}_at": env.now}
        if new == "on_scene" and not rec.get("en_route_at"):
            extra["en_route_at"] = env.now
        labels = {"en_route": "انطلقت", "on_scene": "وصلت إلى المكان", "released": "حُررت", "cancelled": "أُلغي تكليفها"}
        env.post("opscentres.incident", rec["incident_id"], "assignment",
                 f"{env.display('base.unit', rec['unit_id'])} {rec.get('resource') or ''}: {labels[new]}".replace("  ", " "),
                 {"assignment_id": rec["id"], "to": new})
        return extra


# ---------------------------------------------------------------- directives
class Directive(Model):
    _name = "opscentres.directive"
    _description = "تعليمة"
    _rec_name = "title"
    _order = "issued_at desc, id desc"
    _workflow = "state"
    _delete = "nobody"
    title = Char("العنوان", required=True)
    body = Text("نص التعليمة", required=True)
    urgency = Selection([("routine", "عادية"), ("urgent", "عاجلة"), ("flash", "فورية")], "الاستعجال", default="routine")
    governorate_id = Many2one("base.governorate", "إلى الولاية", help="فارغ: إلى كل الولايات")
    state = Selection([("draft", "مسودة"), ("issued", "صادرة"), ("closed", "مغلقة")], "الحالة",
                      transitions={"draft": ["issued"], "issued": ["closed"], "closed": []}, default="draft")
    issued_by = Char("أصدرها", readonly=True, list=False)
    issued_at = Datetime("وقت الإصدار", readonly=True)
    target_count = Integer("الولايات المعنية", readonly=True)
    ack_count = Integer("أقرّت بها", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, a = env.table(cls._name), env.table("opscentres.directive_ack")
        return (t.c.state != "draft") & t.c.id.in_(sa.select(a.c.directive_id).where(a.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            raise UserError("تُصدر التعليماتِ الغرفةُ المركزية", 403)
        vals.update(state="draft", ack_count=0, target_count=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["state"] != "draft":
            raise UserError("تعليمة صادرة: لا تُعدَّل", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if not is_central(env):
            raise UserError("تُصدر التعليماتِ الغرفةُ المركزية وتغلقها", 403)
        if new != "issued":
            return {}
        g = env.table("base.governorate")
        targets = [rec["governorate_id"]] if rec.get("governorate_id") else \
            [r.id for r in env.c.execute(sa.select(g.c.id).order_by(g.c.code))]
        for gid in targets:
            env.create("opscentres.directive_ack", {"directive_id": rec["id"], "governorate_id": gid})
        return {"issued_by": env.user.name, "issued_at": env.now, "target_count": len(targets), "ack_count": 0}

    @action("الإقرار بالاستلام", states=["issued"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def acknowledge(cls, env, rec, note=None):
        gid = my_gov(env)
        a = env.table("opscentres.directive_ack")
        row = env.c.execute(sa.select(a).where((a.c.directive_id == rec["id"]) & (a.c.governorate_id == gid))).first() if gid else None
        if row is None:
            raise UserError("تقرّ بالتعليمة الغرفُ الجهوية المعنية بها", 409)
        if row.acked_at:
            raise UserError("أقرت غرفتك بها من قبل", 409)
        env.c.execute(sa.update(a).where(a.c.id == row.id).values(acked_at=env.now, acked_by=env.user.name, note=note))
        n = env.c.execute(sa.select(sa.func.count()).select_from(a).where((a.c.directive_id == rec["id"]) & a.c.acked_at.is_not(None))).scalar()
        env.write(cls._name, rec["id"], {"ack_count": n}, hooks=False)


class DirectiveAck(Model):
    _name = "opscentres.directive_ack"
    _description = "إقرار بتعليمة"
    _rec_name = "governorate_id"
    _order = "directive_id desc, governorate_id"
    _delete = "nobody"
    directive_id = Many2one("opscentres.directive", "التعليمة", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", required=True, ondelete="RESTRICT")
    acked_by = Char("أقرّ بها", readonly=True)
    acked_at = Datetime("وقت الإقرار", readonly=True)
    note = Text("ملاحظة", readonly=True)

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("الإقرار من زر التعليمة", 409)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, d = env.table(cls._name), env.table("opscentres.directive")
        return (t.c.governorate_id == my_gov(env)) & t.c.directive_id.in_(sa.select(d.c.id).where(d.c.state != "draft"))


# ---------------------------------------------------------------- shifts
class Shift(Model):
    _name = "opscentres.shift"
    _description = "مناوبة"
    _rec_name = "team"
    _order = "date desc, id desc"
    _workflow = "state"
    _delete = "admin"
    centre_id = Many2one("opscentres.centre", "المركز", required=True)
    date = Date("التاريخ", required=True)
    team = Char("الفريق")
    chief = Char("رئيس المناوبة")
    ready_units = Integer("وحدات جاهزة")
    state = Selection([("open", "جارية"), ("closed", "مُسلَّمة")], "الحالة", transitions={"open": ["closed"], "closed": []},
                      default="open")
    started_at = Datetime("البداية", readonly=True)
    ended_at = Datetime("التسليم", readonly=True, list=False)
    handover = Text("محضر التسليم", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, c = env.table(cls._name), env.table("opscentres.centre")
        return t.c.centre_id.in_(sa.select(c.c.id).where(c.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        if env.get("opscentres.centre", vals.get("centre_id"), scoped=True) is None:
            raise UserError("المركز غير موجود", 404)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.centre_id == vals["centre_id"]) & (t.c.state == "open"))).first():
            raise UserError("في هذا المركز مناوبة جارية: سلّمها أولا", 409)
        vals.update(state="open", started_at=env.now)
        vals["date"] = vals.get("date") or env.now.date()
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["state"] == "closed":
            raise UserError("مناوبة مُسلَّمة: لا تُعدَّل", 409)
        if "centre_id" in vals and vals["centre_id"] != rec["centre_id"]:
            raise UserError("لا يتغير مركز المناوبة", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if not note:
            raise UserError("اكتب محضر التسليم", 400)
        return {"ended_at": env.now, "handover": note}
