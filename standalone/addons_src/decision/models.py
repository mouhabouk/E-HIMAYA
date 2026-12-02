"""لوحات القيادة والإحصائيات ودعم القرار: مقترحات الوسائل لكل حادث بقواعد معلنة يقرّرها القائد، وما حدث بعدها،
والمؤشرات المحسوبة ولوحات القيادة.

The depth of the e-Himaya decision support module (services/api/app/modules/decision: domain, recommendations, command,
outcomes; FR-C-11, AI5a, AI5c) rebuilt as an independent system:

* Declared rules (the transparent part): what each kind of incident needs as a first response, and what aggravates it
  (classification, severity), each rule with its reason. The central room tunes them; the defaults are those of the
  existing system.
* For each open incident, one proposal per resource kind it still lacks: what the rules ask for, minus what the
  assignments already engage, with the reasons, the ready vehicles that could go (those of the incident's governorate
  first; another governorate's need a support request), and the memory of commanders (how often the same proposal was
  adopted or rejected in incidents of the same category). The board follows the incident by itself: a new assignment
  covers a proposal (expired), a severity that rises asks for more.
* The commander adopts, adopts with another count, or rejects with a reason; adopting executes nothing (the existing
  assignment flow keeps its own checks); each decision is written to the incident's timeline.
* When the incident closes, each decision is linked to what followed: minutes to the closing, the resources of that
  kind ordered after it, the first arrival; a rejected proposal followed by the same resources is a lesson.
* Indicators computed every hour per governorate and nationally (open incidents, median times to the first order and
  to the arrival, ready vehicles, adoption of proposals), and boards that gather the ones a reader needs.
"""

import datetime as dt
import statistics

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
CATEGORIES = [("sos", "نجدة عاجلة"), ("fire", "حريق"), ("flood", "فيضان"), ("traffic_accident", "حادث مرور"),
              ("drowning", "غرق"), ("landslide", "انزلاق تربة"), ("chemical_leak", "تسرب كيميائي"),
              ("medical", "حالة صحية"), ("other", "غيرها")]
CLASSIFICATIONS = [("forest_fire", "حريق غابات"), ("crop_fire", "حريق مزروعات"), ("residential_fire", "حريق سكني"),
                   ("industrial_fire", "حريق صناعي"), ("vehicle_fire", "حريق مركبة"), ("river_flood", "فيضان وادٍ"),
                   ("urban_flood", "فيضان حضري"), ("flash_flood", "سيل جارف"), ("road_accident", "حادث طريق"),
                   ("chemical_road_accident", "حادث نقل مواد خطرة"), ("rail_accident", "حادث سكة حديدية"),
                   ("beach", "شاطئ"), ("dam_or_lake", "سد أو بحيرة"), ("well", "بئر"), ("landslide", "انزلاق"),
                   ("rockfall", "سقوط صخور"), ("building_collapse", "انهيار مبنى"), ("industrial_leak", "تسرب صناعي"),
                   ("transport_leak", "تسرب أثناء النقل"), ("gas_leak", "تسرب غاز"), ("cardiac", "حالة قلبية"),
                   ("trauma", "إصابة بليغة"), ("mass_casualty", "إصابات جماعية")]
RESOURCE_KINDS = [("fire_engine", "شاحنة إطفاء"), ("water_tanker", "صهريج ماء"), ("ambulance", "سيارة إسعاف"),
                  ("rescue_vehicle", "وسيلة إنقاذ"), ("heavy_equipment", "آليات ثقيلة"), ("drone", "طائرة مسيّرة"),
                  ("large_extinguisher", "مطفأة كبيرة"), ("boat", "زورق"), ("command_vehicle", "وسيلة قيادة"),
                  ("other", "أخرى")]
# the vehicles of the fleet register that answer a resource kind of the assignments
FLEET_KINDS = {"fire_engine": ("fpt",), "water_tanker": ("tanker",), "ambulance": ("vsav",), "rescue_vehicle": ("rescue",),
               "heavy_equipment": ("heavy",), "large_extinguisher": ("fpt",), "boat": ("boat",), "command_vehicle": ("command",),
               "other": ("light", "other"), "drone": ()}
ACTIVE = ("ordered", "en_route", "on_scene")
REASONS = [("already_done", "نُفّذ من قبل"), ("not_needed", "غير لازم"), ("no_resource", "لا وسيلة متاحة"),
           ("other", "سبب آخر")]
SUGGEST = 3

# the rules of the existing system (decision/domain.py BASE_NEEDS and recommendations.needs)
DEFAULT_RULES = [
    ("fire", None, None, "fire_engine", 1, "استجابة أولى لحريق"), ("fire", None, None, "water_tanker", 1, "استجابة أولى لحريق"),
    ("flood", None, None, "rescue_vehicle", 1, "استجابة أولى لفيضان"), ("flood", None, None, "boat", 1, "استجابة أولى لفيضان"),
    ("traffic_accident", None, None, "rescue_vehicle", 1, "استجابة أولى لحادث مرور"),
    ("traffic_accident", None, None, "ambulance", 1, "استجابة أولى لحادث مرور"),
    ("drowning", None, None, "boat", 1, "استجابة أولى لغرق"), ("drowning", None, None, "ambulance", 1, "استجابة أولى لغرق"),
    ("landslide", None, None, "heavy_equipment", 1, "استجابة أولى لانزلاق"),
    ("landslide", None, None, "rescue_vehicle", 1, "استجابة أولى لانزلاق"),
    ("chemical_leak", None, None, "fire_engine", 1, "استجابة أولى لتسرب كيميائي"),
    ("chemical_leak", None, None, "rescue_vehicle", 1, "استجابة أولى لتسرب كيميائي"),
    ("chemical_leak", None, None, "command_vehicle", 1, "استجابة أولى لتسرب كيميائي"),
    ("medical", None, None, "ambulance", 1, "استجابة أولى لحالة صحية"),
    ("sos", None, None, "rescue_vehicle", 1, "استجابة أولى لنجدة"), ("sos", None, None, "ambulance", 1, "استجابة أولى لنجدة"),
    ("other", None, None, "rescue_vehicle", 1, "استجابة أولى"),
    ("fire", "forest_fire", None, "fire_engine", 1, "حريق غابات"), ("fire", "forest_fire", None, "water_tanker", 1, "حريق غابات"),
    ("fire", "forest_fire", None, "heavy_equipment", 1, "فتح خطوط النار"),
    ("fire", "forest_fire", None, "drone", 1, "استطلاع ومراقبة القفزات"),
    ("fire", "industrial_fire", None, "large_extinguisher", 1, "موقع صناعي أو مواد خطرة"),
    ("fire", "industrial_fire", None, "command_vehicle", 1, "موقع صناعي أو مواد خطرة"),
    ("traffic_accident", "chemical_road_accident", None, "fire_engine", 1, "وقود أو مادة خطرة"),
    ("landslide", "building_collapse", None, "heavy_equipment", 1, "انهيار بناية"),
    ("landslide", "building_collapse", None, "command_vehicle", 1, "انهيار بناية"),
    ("medical", "mass_casualty", None, "ambulance", 3, "إصابات جماعية"),
    ("fire", None, 4, "fire_engine", 1, "خطورة عالية"), ("fire", None, 4, "command_vehicle", 1, "خطورة عالية"),
    ("flood", None, 4, "rescue_vehicle", 1, "خطورة عالية"), ("traffic_accident", None, 4, "ambulance", 2, "خطورة عالية"),
    ("drowning", None, 4, "rescue_vehicle", 1, "خطورة عالية"), ("landslide", None, 4, "heavy_equipment", 1, "خطورة عالية"),
    ("chemical_leak", None, 4, "large_extinguisher", 1, "خطورة عالية"), ("sos", None, 4, "ambulance", 1, "خطورة عالية"),
]

INDICATORS = [("open_incidents", "حوادث مفتوحة", "حادث"), ("incidents_24h", "حوادث آخر 24 ساعة", "حادث"),
              ("median_dispatch_min", "الوسيط: من فتح الحادث إلى أول أمر (30 يوما)", "دقيقة"),
              ("median_arrival_min", "الوسيط: من الأمر إلى الوصول (30 يوما)", "دقيقة"),
              ("ready_vehicles_pct", "الوسائل الجاهزة", "%"),
              ("adoption_pct", "المقترحات المعتمدة من المقرَّرة (90 يوما)", "%"),
              ("rejected_needed", "مقترحات رُفضت ثم احتيج إليها (90 يوما)", "مقترح")]
CODES = [(c, n) for c, n, _ in INDICATORS] + [("manual", "مؤشر يدوي")]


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


def _central(env, what):
    if not is_central(env):
        raise UserError(f"{what}: للغرفة المركزية", 403)


# ================================================================ pure functions
def needs(rules, category, classification, severity):
    """What the rules ask for an incident: {kind: [count, [reasons]]}, the rules in their order."""
    out = {}
    for r in rules:
        if r["category"] != category or (r.get("classification") and r["classification"] != classification):
            continue
        if r.get("min_severity") and (severity or 0) < r["min_severity"]:
            continue
        n = out.setdefault(r["resource_kind"], [0, []])
        n[0] += int(r["count"] or 0)
        if r.get("reason") and r["reason"] not in n[1]:
            n[1].append(r["reason"])
    return out


def median(values):
    vals = [v for v in values if v is not None]
    return round(statistics.median(vals), 1) if vals else None


def minutes(a, b):
    return round((b - a).total_seconds() / 60, 1) if a and b else None


# ================================================================ declared rules
class Rule(Model):
    _name = "decision.rule"
    _description = "قاعدة دعم القرار"
    _rec_name = "reason"
    _order = "category, min_severity, classification, id"
    _delete = "admin"
    category = Selection(CATEGORIES, "صنف الحادث", required=True)
    classification = Selection(CLASSIFICATIONS, "التصنيف", help="فارغ: كل تصنيفات الصنف")
    min_severity = Integer("من خطورة", help="فارغ: كل الخطورات؛ وإلا من هذه الخطورة (1 إلى 5)")
    resource_kind = Selection(RESOURCE_KINDS, "نوع الوسيلة", required=True)
    count = Integer("العدد", default=1)
    reason = Char("السبب", required=True, help="يظهر في المقترح: لماذا هذه الوسيلة")
    active = Selection([("yes", "تعمل"), ("no", "موقوفة")], "الحالة", default="yes")

    @classmethod
    def _check(cls, m):
        if not 1 <= int(m.get("count") or 0) <= 10:
            raise UserError("العدد من 1 إلى 10", 400)
        if m.get("min_severity") not in (None, "") and not 1 <= int(m["min_severity"]) <= 5:
            raise UserError("الخطورة من 1 إلى 5", 400)

    @classmethod
    def on_create(cls, env, vals):
        _central(env, "قواعد دعم القرار")
        vals.setdefault("count", 1)
        cls._check(vals)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _central(env, "قواعد دعم القرار")
        cls._check({**rec, **vals})
        return vals


def rules(env):
    t = env.table("decision.rule")
    return [dict(r._mapping) for r in env.c.execute(sa.select(t).where(t.c.active == "yes").order_by(t.c.id))]


# ================================================================ proposals
class Proposal(Model):
    _name = "decision.proposal"
    _description = "مقترح وسائل"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "state"
    _kanban = "state"
    _delete = "nobody"
    name = Char("المقترح", readonly=True)
    incident_id = Many2one("opscentres.incident", "الحادث", readonly=True)
    category = Selection(CATEGORIES, "صنف الحادث", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    resource_kind = Selection(RESOURCE_KINDS, "نوع الوسيلة", readonly=True)
    needed = Integer("تطلبه القواعد", readonly=True)
    engaged = Integer("مكلَّف", readonly=True)
    missing = Integer("ينقص", readonly=True)
    reasons = Text("لماذا", readonly=True, list=False)
    vehicles = Text("وسائل جاهزة مقترحة", readonly=True, list=False)
    memory = Char("ذاكرة القادة", readonly=True, list=False, help="ما فعله القادة بالمقترح نفسه في حوادث الصنف نفسه")
    state = Selection([("proposed", "مقترح"), ("adopted", "اعتُمد"), ("modified", "اعتُمد معدَّلا"), ("rejected", "رُفض"),
                       ("expired", "سقط")], "الحالة",
                      transitions={"proposed": [], "adopted": [], "modified": [], "rejected": [], "expired": []}, default="proposed")
    adopted_count = Integer("العدد المعتمد", readonly=True, list=False)
    reason_code = Selection(REASONS, "سبب الرفض", readonly=True, list=False)
    note = Text("ملاحظة القائد", readonly=True, list=False)
    decided_by = Char("قرّره", readonly=True, list=False)
    decided_at = Datetime("وقت القرار", readonly=True, list=False)
    closed_after_min = Float("دقائق حتى الإغلاق", readonly=True, list=False)
    ordered_after = Integer("أوامر بعد القرار", readonly=True, list=False, help="تكليفات من النوع نفسه بعد القرار")
    first_on_scene_min = Float("أول وصول بعد القرار (دقيقة)", readonly=True, list=False)
    lesson = Selection([("no", "لا"), ("yes", "رُفض ثم احتيج إليه")], "درس", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("المقترح يأتي من القواعد", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يُقرَّر المقترح بأزراره", 409)

    @classmethod
    def _decide(cls, env, rec, state, label, **vals):
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            raise UserError("مقترح ولاية أخرى", 403)
        env.write(cls._name, rec["id"], {**vals, "decided_by": env.user.name, "decided_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], state, vals.get("note"), check=False)
        env.post("opscentres.incident", rec["incident_id"], "decision", f"{label}: {rec['name']}" + (f" — {vals['note']}" if vals.get("note") else ""))

    @action("اعتماد", states=["proposed"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def adopt(cls, env, rec, note=None):
        cls._decide(env, rec, "adopted", "اعتُمد المقترح", adopted_count=rec["missing"], note=note)

    @action("اعتماد بعدد آخر", states=["proposed"], params=[{"name": "count", "string": "العدد", "kind": "integer", "required": True},
                                                           {"name": "note", "string": "ملاحظة", "kind": "text"}])
    def modify(cls, env, rec, count, note=None):
        count = int(count)
        if not 0 <= count <= 10 or count == rec["missing"]:
            raise UserError("عدد من 0 إلى 10 يختلف عن المقترح", 400)
        cls._decide(env, rec, "modified", f"اعتُمد معدَّلا ({count})", adopted_count=count, note=note)

    @action("رفض", states=["proposed"], danger=True, params=[
        {"name": "reason_code", "string": "السبب", "kind": "selection", "options": REASONS, "required": True},
        {"name": "note", "string": "ملاحظة", "kind": "text"}])
    def reject(cls, env, rec, reason_code, note=None):
        if reason_code not in dict(REASONS):
            raise UserError("سبب غير معروف", 400)
        if reason_code == "other" and not note:
            raise UserError("السبب الآخر يُكتب", 400)
        cls._decide(env, rec, "rejected", f"رُفض المقترح ({dict(REASONS)[reason_code]})", reason_code=reason_code, note=note)


def _vehicles(env, kind, gov_id):
    kinds = FLEET_KINDS.get(kind) or ()
    if not kinds:
        return "لا وسيلة في سجل الأسطول من هذا النوع"
    v, u, g = env.table("fleet.vehicle"), env.table("base.unit"), env.table("base.governorate")
    here = sa.or_(sa.and_(v.c.state == "ready", v.c.governorate_id == gov_id),
                  sa.and_(v.c.state == "reinforcement", v.c.host_governorate_id == gov_id))
    rows = env.c.execute(sa.select(v.c.code, v.c.plate, u.c.name.label("unit"), g.c.name.label("gov"), here.label("here"))
                         .join(u, u.c.id == sa.func.coalesce(v.c.host_unit_id, v.c.unit_id), isouter=True)
                         .join(g, g.c.id == v.c.governorate_id, isouter=True)
                         .where(v.c.kind.in_(kinds) & v.c.state.in_(("ready", "reinforcement")))
                         .order_by(sa.case((here, 0), else_=1), v.c.id).limit(SUGGEST)).fetchall()
    if not rows:
        return "لا وسيلة جاهزة من هذا النوع"
    return "؛ ".join(f"{r.code or r.plate} · {r.unit or '—'}" + ("" if r.here else f" (ولاية {r.gov}: طلب دعم)") for r in rows)


def _memory(env, category, kind, incident_id):
    p = env.table("decision.proposal")
    rows = env.c.execute(sa.select(p.c.state, sa.func.count()).where(
        (p.c.category == category) & (p.c.resource_kind == kind) & (p.c.incident_id != incident_id)
        & p.c.state.in_(("adopted", "modified", "rejected"))).group_by(p.c.state)).fetchall()
    n = dict(rows)
    total = sum(n.values())
    if not total:
        return "لا قرارات سابقة"
    return f"اعتُمد {n.get('adopted', 0)}، معدَّلا {n.get('modified', 0)}، رُفض {n.get('rejected', 0)} من {total} في حوادث الصنف نفسه"


def refresh(env, incident_id):
    """The board of an incident, after any change: one proposal per resource kind still missing."""
    inc = env.get("opscentres.incident", incident_id)
    if inc is None:
        return
    if inc["status"] != "open":
        close_out(env, inc)
        return
    want = needs(rules(env), inc["category"], inc.get("classification"), inc.get("severity"))
    a = env.table("opscentres.assignment")
    engaged = dict(env.c.execute(sa.select(a.c.resource_kind, sa.func.count()).where(
        (a.c.incident_id == incident_id) & a.c.status.in_(ACTIVE)).group_by(a.c.resource_kind)).fetchall())
    p = env.table("decision.proposal")
    have = {r.resource_kind: r for r in env.c.execute(sa.select(p).where(p.c.incident_id == incident_id))}
    labels = dict(RESOURCE_KINDS)
    for kind in list(want) + [k for k in have if k not in want]:
        need, why = want.get(kind, [0, []])
        eng = engaged.get(kind, 0)
        missing = need - eng
        cur = have.get(kind)
        vals = {"needed": need, "engaged": eng, "missing": max(missing, 0), "reasons": "؛ ".join(why) or None}
        if cur is None:
            if missing > 0:
                env.create("decision.proposal", {
                    **vals, "_system": True, "incident_id": incident_id, "category": inc["category"], "governorate_id": inc["governorate_id"],
                    "resource_kind": kind, "name": f"{missing} × {labels[kind]} · {inc['name']}",
                    "vehicles": _vehicles(env, kind, inc["governorate_id"]), "memory": _memory(env, inc["category"], kind, incident_id)})
        elif cur.state in ("proposed", "expired"):
            if missing > 0:
                vals.update(name=f"{missing} × {labels[kind]} · {inc['name']}", vehicles=_vehicles(env, kind, inc["governorate_id"]))
                env.write("decision.proposal", cur.id, vals, hooks=False)
                if cur.state == "expired":
                    env.set_state("decision.proposal", cur.id, "proposed", "يحتاجه الحادث من جديد", check=False)
            elif cur.state == "proposed":
                env.write("decision.proposal", cur.id, vals, hooks=False)
                env.set_state("decision.proposal", cur.id, "expired", "غطّته التكليفات" if eng else "لم تعد القواعد تطلبه", check=False)
        else:
            env.write("decision.proposal", cur.id, {"engaged": eng}, hooks=False)


def close_out(env, inc):
    """The incident closed: open proposals fall, each decision is linked to what followed."""
    p, a = env.table("decision.proposal"), env.table("opscentres.assignment")
    for r in env.c.execute(sa.select(p).where(p.c.incident_id == inc["id"])).fetchall():
        if r.state == "proposed":
            env.set_state("decision.proposal", r.id, "expired", "أُغلق الحادث", check=False)
        elif r.state in ("adopted", "modified", "rejected") and r.decided_at:
            after = env.c.execute(sa.select(a.c.ordered_at, a.c.on_scene_at).where(
                (a.c.incident_id == inc["id"]) & (a.c.resource_kind == r.resource_kind) & (a.c.ordered_at >= r.decided_at)
                & (a.c.status != "cancelled"))).fetchall()
            arrivals = [x.on_scene_at for x in after if x.on_scene_at]
            env.write("decision.proposal", r.id, {
                "closed_after_min": minutes(r.decided_at, inc.get("closed_at") or env.now), "ordered_after": len(after),
                "first_on_scene_min": minutes(r.decided_at, min(arrivals)) if arrivals else None,
                "lesson": "yes" if r.state == "rejected" and after else "no"}, hooks=False)


# listeners: the board follows the incidents and their assignments (manifest [[on]])
def incident_created(env, rec):
    refresh(env, rec["id"])


def incident_changed(env, rec, old):
    if any(rec.get(k) != old.get(k) for k in ("category", "classification", "severity", "governorate_id")):
        refresh(env, rec["id"])


def incident_moved(env, rec, old, new, note):
    refresh(env, rec["id"])


def assignment_created(env, rec):
    refresh(env, rec["incident_id"])


def assignment_moved(env, rec, old, new, note):
    refresh(env, rec["incident_id"])


# ================================================================ indicators and boards
class Indicator(Model):
    _name = "decision.indicator"
    _description = "مؤشر"
    _rec_name = "name"
    _order = "period desc, code, governorate_id"
    name = Char("المؤشر", required=True)
    code = Selection(CODES, "الرمز", default="manual")
    value = Float("القيمة")
    unit = Char("الوحدة")
    period = Char("الفترة", help="اليوم «2026-12-02» للمؤشرات المحسوبة")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغ: وطني")
    source = Selection([("auto", "محسوب"), ("manual", "يدوي")], "المصدر", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def on_create(cls, env, vals):
        if vals.pop("_system", False):
            vals["source"] = "auto"
            return vals
        _central(env, "المؤشرات اليدوية")
        if vals.get("code", "manual") != "manual":
            raise UserError("المؤشرات المحسوبة تحسبها المنظومة", 409)
        vals.update(code="manual", source="manual")
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["source"] == "auto":
            raise UserError("مؤشر محسوب: لا يُعدَّل", 409)
        _central(env, "المؤشرات اليدوية")
        if vals.get("code", "manual") != "manual":
            raise UserError("المؤشرات المحسوبة تحسبها المنظومة", 409)
        return vals


def compute(env, gov_id):
    """The indicators of a governorate (or the country with None), now."""
    i, a = env.table("opscentres.incident"), env.table("opscentres.assignment")
    v, p = env.table("fleet.vehicle"), env.table("decision.proposal")
    now = env.now
    gi = (lambda col: col == gov_id) if gov_id else (lambda col: sa.true())
    out = {"open_incidents": env.c.execute(sa.select(sa.func.count()).select_from(i).where((i.c.status == "open") & gi(i.c.governorate_id))).scalar(),
           "incidents_24h": env.c.execute(sa.select(sa.func.count()).select_from(i).where(
               (i.c.opened_at >= now - dt.timedelta(hours=24)) & gi(i.c.governorate_id))).scalar()}
    first = env.c.execute(sa.select(i.c.opened_at, sa.func.min(a.c.ordered_at)).join(a, a.c.incident_id == i.c.id).where(
        (i.c.opened_at >= now - dt.timedelta(days=30)) & gi(i.c.governorate_id)).group_by(i.c.id, i.c.opened_at)).fetchall()
    out["median_dispatch_min"] = median([minutes(o, f) for o, f in first])
    arr = env.c.execute(sa.select(a.c.ordered_at, a.c.on_scene_at).join(i, a.c.incident_id == i.c.id).where(
        (a.c.ordered_at >= now - dt.timedelta(days=30)) & a.c.on_scene_at.is_not(None) & gi(i.c.governorate_id))).fetchall()
    out["median_arrival_min"] = median([minutes(o, s) for o, s in arr])
    states = dict(env.c.execute(sa.select(v.c.state, sa.func.count()).where((v.c.state != "retired") & gi(v.c.governorate_id))
                                .group_by(v.c.state)).fetchall())
    total = sum(states.values())
    out["ready_vehicles_pct"] = round(100 * (states.get("ready", 0) + states.get("reinforcement", 0)) / total, 1) if total else None
    dec = dict(env.c.execute(sa.select(p.c.state, sa.func.count()).where(
        p.c.state.in_(("adopted", "modified", "rejected")) & (p.c.decided_at >= now - dt.timedelta(days=90)) & gi(p.c.governorate_id))
        .group_by(p.c.state)).fetchall())
    n = sum(dec.values())
    out["adoption_pct"] = round(100 * (dec.get("adopted", 0) + dec.get("modified", 0)) / n, 1) if n else None
    out["rejected_needed"] = env.c.execute(sa.select(sa.func.count()).select_from(p).where(
        (p.c.lesson == "yes") & (p.c.decided_at >= now - dt.timedelta(days=90)) & gi(p.c.governorate_id))).scalar()
    return out


def tick(env):
    """Every hour: today's indicators of each governorate and of the country (one row per indicator, kept up to date)."""
    t, g = env.table("decision.indicator"), env.table("base.governorate")
    period = env.now.date().isoformat()
    names = {c: (n, u) for c, n, u in INDICATORS}
    n = 0
    for gov_id in [None] + [r.id for r in env.c.execute(sa.select(g.c.id).order_by(g.c.id))]:
        for code, value in compute(env, gov_id).items():
            cond = (t.c.code == code) & (t.c.period == period) & (t.c.governorate_id.is_(None) if gov_id is None else t.c.governorate_id == gov_id)
            cur = env.c.execute(sa.select(t.c.id).where(cond)).first()
            vals = {"value": value, "name": names[code][0], "unit": names[code][1]}
            if cur:
                env.write("decision.indicator", cur.id, vals, hooks=False)
            else:
                env.create("decision.indicator", {**vals, "_system": True, "code": code, "period": period, "governorate_id": gov_id})
            n += 1
    return {"indicators": n}


class Board(Model):
    _name = "decision.board"
    _description = "لوحة قيادة"
    _rec_name = "name"
    name = Char("اللوحة", required=True)
    audience = Char("الجمهور")
    description = Text("الوصف")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغ: وطنية")
    codes = Char("المؤشرات", help="رموز المؤشرات المحسوبة مفصولة بفواصل، مثل open_incidents, median_arrival_min")
    summary = Text("آخر القيم", readonly=True)
    refreshed_at = Datetime("حُدّثت", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def _codes(cls, text):
        known = {c for c, _, _ in INDICATORS}
        codes = [c.strip() for c in (text or "").split(",") if c.strip()]
        bad = [c for c in codes if c not in known]
        if bad:
            raise UserError("مؤشرات غير معروفة: " + "، ".join(bad), 400)
        return codes

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._codes(vals.get("codes"))
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            raise UserError("لوحة وطنية: للغرفة المركزية", 403)
        cls._codes(vals.get("codes", rec["codes"]))
        return vals

    @action("تحديث القيم")
    def refresh(cls, env, rec):
        values = compute(env, rec["governorate_id"])
        names = {c: (n, u) for c, n, u in INDICATORS}
        lines = []
        for c in cls._codes(rec["codes"]) or [c for c, _, _ in INDICATORS]:
            val = values.get(c)
            lines.append(f"{names[c][0]}: {'—' if val is None else val} {names[c][1]}")
        env.write(cls._name, rec["id"], {"summary": "؛ ".join(lines), "refreshed_at": env.now}, hooks=False)
