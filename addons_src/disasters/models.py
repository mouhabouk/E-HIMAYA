"""إدارة الكوارث والتصرف في الأزمات: محور الأزمة وحوادثه ومراكز إيوائه وإجلاؤه وحاجياته وقراراته وتقارير وضعه، والتمارين.

The depth of the e-Himaya crisis axes (services/api/app/modules/crisis, phase L3) and exercises (modules/drill),
rebuilt as an independent system joined to the operations rooms (the incidents of an axis):

* A crisis axis, numbered AX-<year>-<n>: its kind, level (1 to 4), national or regional scope, sub-axes of a national
  axis, its plan. The central room opens one; a regional room asks for it (a declaration request the central room
  approves or refuses). Levels 3 and 4 are the central room's.
* The incidents of the operations rooms are attached to the axis (and detached with a reason); an incident outside
  the usual categories of the kind is attached all the same and flagged. The figures (incidents, open ones,
  shelters, occupants, evacuated, open needs, directives under way) are computed, never typed.
* Shelters (capacity, occupants never beyond it), evacuations, needs raised and met.
* Directives: numbered on the axis, a category, an executor (the regional room, the central room, a partner), a
  deadline, signed by the server (HMAC of everything the directive says, who issued it and when) so that a changed
  directive no longer verifies; issued by the central room on any axis and by the region on its own; the executing
  room moves it (received, in progress, done, failed with a reason); a central directive may override an earlier one.
  A periodic job reminds an hour before the deadline and marks the late ones, once.
* Situation reports: their figures taken at the time, sent, and the next one due by the level (24, 12, 6 or 2 hours).
* Closing an axis (its sub-axes with it), with the closing record: the figures, the hours, the summary.
* Exercises: planned, ready, running, ended or stopped; injects at minutes from the start; the rooms' responses and
  their delay; the evaluation; the report (answered, unanswered, median delay, mean score).
"""

import datetime as dt
import hashlib
import hmac
import json
import statistics

import sqlalchemy as sa

from ehimaya import crypto
from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
KINDS = [("flood", "فيضانات"), ("forest_fire", "حرائق غابات"), ("storm", "عاصفة"), ("earthquake", "زلزال"),
         ("technological", "حادث تكنولوجي"), ("health", "أزمة صحية"), ("other", "أخرى")]
LEVELS = [("1", "المستوى 1"), ("2", "المستوى 2"), ("3", "المستوى 3"), ("4", "المستوى 4")]
CATEGORIES = [("evacuation", "إجلاء"), ("resources", "وسائل"), ("closure", "غلق"), ("shelter", "إيواء"),
              ("support", "دعم"), ("plan", "خطة"), ("public_information", "إعلام العموم"), ("other", "أخرى")]
EXECUTORS = [("regional", "الغرفة الجهوية"), ("central", "الغرفة المركزية"), ("partner", "جهة شريكة")]
DIRECTIVE_STATES = [("issued", "صدر"), ("received", "استُلم"), ("in_progress", "قيد التنفيذ"), ("done", "نُفّذ"),
                    ("failed", "تعذّر"), ("overridden", "عُوّض")]
NEXT = {"issued": ["received", "in_progress", "done", "failed"], "received": ["in_progress", "done", "failed"],
        "in_progress": ["done", "failed"], "done": [], "failed": [], "overridden": []}
OPEN_DIRECTIVES = ("issued", "received", "in_progress")
_ANY = {"sos", "medical", "other", "traffic_accident"}
COMPATIBLE = {"flood": _ANY | {"flood", "drowning", "landslide"}, "forest_fire": _ANY | {"fire"},
              "storm": _ANY | {"flood", "fire", "landslide", "drowning"},
              "earthquake": _ANY | {"landslide", "fire", "chemical_leak"},
              "technological": _ANY | {"chemical_leak", "fire"}, "health": _ANY,
              "other": _ANY | {"fire", "flood", "drowning", "landslide", "chemical_leak"}}
SITREP_HOURS = {"1": 24, "2": 12, "3": 6, "4": 2}
REMIND_BEFORE = dt.timedelta(hours=1)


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


def manages(env, axis):
    """The central room on every axis, a regional room on the axes of its governorate."""
    return is_central(env) or (axis.get("governorate_id") is not None and axis["governorate_id"] == my_gov(env))


def _manage(env, axis):
    if not manages(env, axis):
        raise UserError("محور ولاية أخرى أو محور وطني: للغرفة المركزية", 403)
    if axis["status"] != "open":
        raise UserError("المحور مغلق", 409)


def axis_of(env, aid):
    a = env.get("disasters.crisis", aid, scoped=True)
    if a is None:
        raise UserError("المحور غير موجود", 404)
    return a


def _axis_scope(env, t):
    if is_central(env):
        return None
    ax = env.table("disasters.crisis")
    return t.c.axis_id.in_(sa.select(ax.c.id).where(ax.c.governorate_id == my_gov(env)))


def _count(env, t, cond):
    return env.c.execute(sa.select(sa.func.count()).select_from(t).where(cond)).scalar() or 0


def figures(env, ids):
    """The live figures of an axis or of a family of axes: computed, never typed."""
    ai, inc = env.table("disasters.axis_incident"), env.table("opscentres.incident")
    sh, ev, nd, dr = (env.table(f"disasters.{m}") for m in ("shelter", "evacuation", "need", "directive"))
    attached = sa.select(ai.c.incident_id).where(ai.c.axis_id.in_(ids) & ai.c.detached_at.is_(None))
    s = env.c.execute(sa.select(sa.func.coalesce(sa.func.sum(sh.c.capacity), 0), sa.func.coalesce(sa.func.sum(sh.c.occupants), 0))
                      .where(sh.c.axis_id.in_(ids))).first()
    return {"incidents": _count(env, inc, inc.c.id.in_(attached)),
            "incidents_open": _count(env, inc, inc.c.id.in_(attached) & (inc.c.status == "open")),
            "shelters": _count(env, sh, sh.c.axis_id.in_(ids)), "capacity": int(s[0]), "occupants": int(s[1]),
            "evacuated": int(env.c.execute(sa.select(sa.func.coalesce(sa.func.sum(ev.c.evacuated), 0)).where(ev.c.axis_id.in_(ids))).scalar()),
            "needs_open": _count(env, nd, nd.c.axis_id.in_(ids) & (nd.c.status == "raised")),
            "directives_open": _count(env, dr, dr.c.axis_id.in_(ids) & dr.c.status.in_(OPEN_DIRECTIVES))}


def describe(f):
    """The figures as the rooms read them."""
    return (f"الحوادث {f['incidents']} ({f['incidents_open']} مفتوحة) · مراكز الإيواء {f['shelters']}: {f['occupants']} / {f['capacity']}"
            f" · المُجلَون {f['evacuated']} · حاجيات قائمة {f['needs_open']} · قرارات جارية {f['directives_open']}")


def family(env, axis):
    t = env.table("disasters.crisis")
    return [axis["id"]] + [r.id for r in env.c.execute(sa.select(t.c.id).where(t.c.parent_id == axis["id"]))]


def refresh(env, aid):
    a = env.get("disasters.crisis", aid)
    f = figures(env, family(env, a))
    env.write("disasters.crisis", aid, {"incidents_count": f["incidents"], "occupants": f["occupants"],
                                        "evacuated": f["evacuated"], "needs_open": f["needs_open"]}, hooks=False)
    if a.get("parent_id"):
        refresh(env, a["parent_id"])


# ---------------------------------------------------------------- the axis
class Crisis(Model):
    _name = "disasters.crisis"
    _description = "محور أزمة"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    number = Char("الرقم", readonly=True)
    name = Char("المحور", required=True)
    kind = Selection(KINDS, "الصنف", required=True)
    level = Selection(LEVELS, "المستوى", default="1", help="عند الفتح؛ ثم بزر تغيير المستوى")
    scope_kind = Selection([("national", "وطني"), ("regional", "جهوي")], "النطاق", readonly=True)
    parent_id = Many2one("disasters.crisis", "المحور الوطني", help="محور جهوي فرعي من محور وطني")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: محور وطني")
    plan = Text("الخطة", list=False)
    status = Selection([("open", "مفتوح"), ("closed", "مغلق")], "الحالة",
                       transitions={"open": [], "closed": []}, default="open")
    opened_by = Char("فتحه", readonly=True, list=False)
    opened_at = Datetime("الفتح", readonly=True)
    closed_at = Datetime("الإغلاق", readonly=True, list=False)
    closing = Text("محضر الإغلاق", readonly=True)
    next_sitrep_at = Datetime("تقرير الوضع القادم", readonly=True)
    incidents_count = Integer("الحوادث", readonly=True)
    occupants = Integer("المؤوَون", readonly=True, list=False)
    evacuated = Integer("المُجلَون", readonly=True, list=False)
    needs_open = Integer("حاجيات قائمة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env) and not vals.pop("_approved", False):
            raise UserError("تطلب الغرفة الجهوية فتح المحور: طلب إعلان", 403)
        vals.pop("_approved", None)
        lvl = str(vals.get("level") or "1")
        if lvl not in SITREP_HOURS:
            raise UserError("مستوى غير معروف", 400)
        parent = None
        if vals.get("parent_id"):
            parent = env.get(cls._name, vals["parent_id"])
            if parent is None or parent.get("parent_id") or parent.get("governorate_id"):
                raise UserError("المحور الفرعي يتبع محورا وطنيا", 400)
            if parent["status"] != "open":
                raise UserError("المحور الوطني مغلق", 409)
            if not vals.get("governorate_id"):
                raise UserError("مطلوب: ولاية المحور الفرعي", 400)
            vals["kind"] = vals.get("kind") or parent["kind"]
        t = env.table(cls._name)
        year = env.now.year
        n = _count(env, t, t.c.number.like(f"AX-{year}-%")) + 1
        vals.update(number=f"AX-{year}-{n:03d}", level=lvl, status="open", opened_by=env.user.name, opened_at=env.now,
                    scope_kind="regional" if vals.get("governorate_id") else "national",
                    next_sitrep_at=env.now + dt.timedelta(hours=SITREP_HOURS[lvl]), closing=None,
                    incidents_count=0, occupants=0, evacuated=0, needs_open=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _manage(env, rec)
        if {k for k, v in vals.items() if rec.get(k) != v} - {"name", "plan"}:
            raise UserError("المحور يتغير بأزراره", 409)
        return vals

    @action("تغيير المستوى", states=["open"], params=[
        {"name": "level", "string": "المستوى", "kind": "selection", "options": LEVELS, "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def set_level(cls, env, rec, level, reason):
        _manage(env, rec)
        if level not in SITREP_HOURS or level == rec["level"]:
            raise UserError("اختر مستوى آخر", 400)
        if "3" <= max(level, rec["level"]) and not is_central(env):
            raise UserError("المستويان 3 و4 للغرفة المركزية", 403)
        due = env.now + dt.timedelta(hours=SITREP_HOURS[level])
        env.write(cls._name, rec["id"], {"level": level, "next_sitrep_at": min(due, rec["next_sitrep_at"] or due)}, hooks=False)
        env.post(cls._name, rec["id"], "level", f"المستوى {rec['level']} ← {level}: {reason}", {"from": rec["level"], "to": level})

    @action("إغلاق المحور", states=["open"], danger=True, params=[
        {"name": "summary", "string": "الخلاصة", "kind": "text", "required": True}])
    def close(cls, env, rec, summary):
        _manage(env, rec)
        if rec.get("parent_id"):
            raise UserError("يُغلق المحور الفرعي مع محوره الوطني", 409)
        ids = family(env, rec)
        hours = round((env.now - rec["opened_at"]).total_seconds() / 3600, 1)
        for aid in ids:
            text = f"{describe(figures(env, ids if aid == rec['id'] else [aid]))} · المدة {hours} ساعة"
            env.write(cls._name, aid, {"closed_at": env.now, "next_sitrep_at": None,
                                       "closing": f"{text}\n{summary}" if aid == rec["id"] else text}, hooks=False)
            env.set_state(cls._name, aid, "closed", summary, check=False)


def tick(env):
    """Every five minutes: a situation report late, a directive's deadline near, a directive late (each once)."""
    ax, d = env.table("disasters.crisis"), env.table("disasters.directive")
    out = {"sitrep_late": 0, "reminded": 0, "overdue": 0}
    for r in env.c.execute(sa.select(ax.c.id, ax.c.next_sitrep_at).where((ax.c.status == "open") & (ax.c.next_sitrep_at < env.now))).fetchall():
        m = env.P.ir_message
        if not env.c.execute(sa.select(m.c.id).where((m.c.res_model == "disasters.crisis") & (m.c.res_id == r.id)
                                                     & (m.c.kind == "sitrep_late") & (m.c.at >= r.next_sitrep_at))).first():
            env.post("disasters.crisis", r.id, "sitrep_late", "تقرير الوضع متأخر عن موعده")
            out["sitrep_late"] += 1
    for r in env.c.execute(sa.select(d).where(d.c.status.in_(OPEN_DIRECTIVES) & d.c.due_at.isnot(None))).fetchall():
        if r.due_at < env.now and r.overdue_at is None:
            env.write("disasters.directive", r.id, {"overdue_at": env.now}, hooks=False)
            env.post("disasters.crisis", r.axis_id, "overdue", f"القرار {r.number} تجاوز أجله", {"directive_id": r.id})
            out["overdue"] += 1
        elif r.due_at - REMIND_BEFORE <= env.now < r.due_at and r.reminded_at is None:
            env.write("disasters.directive", r.id, {"reminded_at": env.now}, hooks=False)
            env.post("disasters.crisis", r.axis_id, "remind", f"القرار {r.number}: أقل من ساعة على الأجل", {"directive_id": r.id})
            out["reminded"] += 1
    return out


# ---------------------------------------------------------------- the declaration request of a region
class Request(Model):
    _name = "disasters.request"
    _description = "طلب إعلان محور"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    name = Char("المحور المطلوب", required=True)
    kind = Selection(KINDS, "الصنف", required=True)
    level = Selection(LEVELS, "المستوى المقترح", default="1")
    facts = Text("الوقائع", required=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    status = Selection([("pending", "ينتظر"), ("approved", "قُبل"), ("refused", "رُفض")], "الحالة",
                       transitions={"pending": [], "approved": [], "refused": []}, default="pending")
    axis_id = Many2one("disasters.crisis", "المحور", readonly=True)
    decided_by = Char("قرّره", readonly=True, list=False)
    reason = Text("سبب الرفض", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if is_central(env):
            raise UserError("الغرفة المركزية تفتح المحور مباشرة", 409)
        if len((vals.get("facts") or "").strip()) < 10:
            raise UserError("صف الوقائع", 400)
        vals.update(governorate_id=my_gov(env), status="pending", axis_id=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] != "pending":
            raise UserError("طلب مقرَّر", 409)
        return vals

    @action("قبول وفتح المحور", states=["pending"], admin=False)
    def approve(cls, env, rec):
        if not is_central(env):
            raise UserError("للغرفة المركزية", 403)
        ax = env.create("disasters.crisis", {"name": rec["name"], "kind": rec["kind"], "level": rec["level"],
                                             "governorate_id": rec["governorate_id"], "plan": rec["facts"]})
        env.write(cls._name, rec["id"], {"axis_id": ax["id"], "decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "approved", ax["number"], check=False)

    @action("رفض", states=["pending"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def refuse(cls, env, rec, reason):
        if not is_central(env):
            raise UserError("للغرفة المركزية", 403)
        env.write(cls._name, rec["id"], {"reason": reason, "decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "refused", reason, check=False)


# ---------------------------------------------------------------- incidents of the axis
class AxisIncident(Model):
    _name = "disasters.axis_incident"
    _description = "حادث في المحور"
    _rec_name = "incident_id"
    _order = "id desc"
    _delete = "nobody"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    usual = Selection([("yes", "من أصناف المحور"), ("no", "خارج الأصناف المعتادة")], "التصنيف", readonly=True)
    attached_by = Char("ألحقه", readonly=True, list=False)
    detached_at = Datetime("فُصل", readonly=True)
    detach_reason = Char("سبب الفصل", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _axis_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        ax = axis_of(env, vals.get("axis_id"))
        _manage(env, ax)
        inc = env.get("opscentres.incident", vals.get("incident_id"), scoped=True)
        if inc is None:
            raise UserError("الحادث غير موجود", 404)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.incident_id == inc["id"]) & t.c.detached_at.is_(None))).first():
            raise UserError("الحادث ملحق بمحور", 409)
        vals.update(usual="yes" if inc["category"] in COMPATIBLE.get(ax["kind"], _ANY) else "no",
                    attached_by=env.user.name, detached_at=None)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        ax = env.get("disasters.crisis", rec["axis_id"])
        env.post("disasters.crisis", ax["id"], "incident", f"أُلحق الحادث: {env.display('opscentres.incident', rec['incident_id'])}"
                 + ("" if rec["usual"] == "yes" else " · خارج الأصناف المعتادة"), {"incident_id": rec["incident_id"]})
        env.post("opscentres.incident", rec["incident_id"], "axis", f"أُلحق بمحور الأزمة {ax['number']}: {ax['name']}",
                 {"axis_id": ax["id"]})
        refresh(env, ax["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يُفصل الحادث بزره", 409)

    @action("فصل الحادث", when={"detached_at": "unset"}, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def detach(cls, env, rec, reason):
        _manage(env, axis_of(env, rec["axis_id"]))
        env.write(cls._name, rec["id"], {"detached_at": env.now, "detach_reason": reason}, hooks=False)
        env.post("disasters.crisis", rec["axis_id"], "incident", f"فُصل الحادث: {env.display('opscentres.incident', rec['incident_id'])} · {reason}")
        refresh(env, rec["axis_id"])


class _AxisPart(Model):
    """A part of an axis that its managing room keeps (shelters, evacuations, needs)."""
    _delete = "nobody"

    @classmethod
    def scope(cls, env):
        return _axis_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        _manage(env, axis_of(env, vals.get("axis_id")))
        return cls._check(env, vals, None)

    @classmethod
    def on_write(cls, env, rec, vals):
        _manage(env, axis_of(env, rec["axis_id"]))
        if "axis_id" in vals and vals["axis_id"] != rec["axis_id"]:
            raise UserError("لا يتغير المحور", 409)
        return cls._check(env, vals, rec)

    @classmethod
    def _check(cls, env, vals, rec):
        return vals

    @classmethod
    def after_create(cls, env, rec):
        refresh(env, rec["axis_id"])

    @classmethod
    def after_write(cls, env, rec, old):
        refresh(env, rec["axis_id"])


class Shelter(_AxisPart):
    _name = "disasters.shelter"
    _description = "مركز إيواء"
    _rec_name = "name"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    name = Char("المركز", required=True)
    capacity = Integer("طاقة الاستيعاب", required=True)
    occupants = Integer("المؤوَون", default=0)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)

    @classmethod
    def _check(cls, env, vals, rec):
        m = {**(rec or {}), **vals}
        if int(m.get("capacity") or 0) <= 0:
            raise UserError("طاقة الاستيعاب موجبة", 400)
        if not 0 <= int(m.get("occupants") or 0) <= int(m["capacity"]):
            raise UserError("المؤوَون لا يتجاوزون طاقة الاستيعاب", 400)
        return vals


class Evacuation(_AxisPart):
    _name = "disasters.evacuation"
    _description = "إجلاء"
    _rec_name = "name"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    name = Char("المنطقة", required=True)
    evacuated = Integer("المُجلَون", default=0)

    @classmethod
    def _check(cls, env, vals, rec):
        if int({**(rec or {}), **vals}.get("evacuated") or 0) < 0:
            raise UserError("العدد لا يكون سالبا", 400)
        return vals


class Need(_AxisPart):
    _name = "disasters.need"
    _description = "حاجة"
    _rec_name = "label"
    _workflow = "status"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    label = Char("الحاجة", required=True)
    quantity = Integer("الكمية", required=True)
    status = Selection([("raised", "قائمة"), ("met", "لُبّيت")], "الحالة", transitions={"raised": [], "met": []}, default="raised")
    met_at = Datetime("لُبّيت في", readonly=True, list=False)

    @classmethod
    def _check(cls, env, vals, rec):
        if "quantity" in vals and int(vals["quantity"] or 0) <= 0:
            raise UserError("الكمية موجبة", 400)
        if rec is None:
            vals["status"] = "raised"
        return vals

    @action("لُبّيت", states=["raised"])
    def meet(cls, env, rec):
        _manage(env, axis_of(env, rec["axis_id"]))
        env.write(cls._name, rec["id"], {"met_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "met", check=False)
        refresh(env, rec["axis_id"])


# ---------------------------------------------------------------- directives
def _sign_key():
    return crypto._key(b"disasters.directive")


def payload(rec, axis_number):
    doc = {k: (rec.get(k).isoformat() if isinstance(rec.get(k), dt.datetime) else rec.get(k)) for k in
           ("id", "number", "category", "body", "executor", "executor_name", "due_at", "issued_by", "issued_at")}
    doc["axis"] = axis_number
    return json.dumps(doc, ensure_ascii=False, sort_keys=True).encode()


class Directive(Model):
    _name = "disasters.directive"
    _description = "قرار"
    _rec_name = "number"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    number = Integer("الرقم", readonly=True)
    category = Selection(CATEGORIES, "الصنف", required=True)
    body = Text("نص القرار", required=True)
    executor = Selection(EXECUTORS, "المنفّذ", required=True)
    executor_name = Char("الجهة المنفّذة", help="للجهة الشريكة")
    due_at = Datetime("الأجل")
    overrides_id = Many2one("disasters.directive", "يعوّض القرار", help="قرار مركزي يعوّض قرارا سابقا")
    status = Selection(DIRECTIVE_STATES, "الحالة", transitions={k: [] for k, _ in DIRECTIVE_STATES}, default="issued")
    status_reason = Text("سبب التعذّر", readonly=True, list=False)
    issued_by = Char("أصدره", readonly=True)
    issued_at = Datetime("الإصدار", readonly=True)
    signature = Char("التوقيع", readonly=True, list=False)
    verified = Selection([("yes", "التوقيع صحيح"), ("no", "التوقيع لا يطابق")], "التحقق", readonly=True, list=False)
    reminded_at = Datetime("التذكير", readonly=True, list=False)
    overdue_at = Datetime("تجاوز الأجل", readonly=True, list=False)
    done_at = Datetime("نُفّذ في", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _axis_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        ax = axis_of(env, vals.get("axis_id"))
        _manage(env, ax)
        if vals.get("executor") == "partner" and not (vals.get("executor_name") or "").strip():
            raise UserError("مطلوب: الجهة الشريكة المنفّذة", 400)
        if vals.get("due_at") and Datetime("x").parse(vals["due_at"]) <= env.now:
            raise UserError("الأجل مضى", 400)
        if vals.get("overrides_id"):
            old = env.get(cls._name, vals["overrides_id"])
            if old is None or old["axis_id"] != ax["id"]:
                raise UserError("القرار المعوَّض ليس من هذا المحور", 400)
            if not is_central(env):
                raise UserError("تعويض قرار للغرفة المركزية", 403)
            if old["status"] not in OPEN_DIRECTIVES:
                raise UserError("القرار المعوَّض منتهٍ", 409)
        t = env.table(cls._name)
        n = (env.c.execute(sa.select(sa.func.max(t.c.number)).where(t.c.axis_id == ax["id"])).scalar() or 0) + 1
        vals.update(number=n, status="issued", issued_by=env.user.name, issued_at=env.now.replace(microsecond=0))
        return vals

    @classmethod
    def after_create(cls, env, rec):
        ax = env.get("disasters.crisis", rec["axis_id"])
        sig = hmac.new(_sign_key(), payload(rec, ax["number"]), hashlib.sha256).hexdigest()
        env.write(cls._name, rec["id"], {"signature": sig, "verified": "yes"}, hooks=False)
        env.post("disasters.crisis", ax["id"], "directive", f"القرار {rec['number']} ({dict(CATEGORIES)[rec['category']]}): {rec['body']}",
                 {"directive_id": rec["id"]})
        if rec.get("overrides_id"):
            env.set_state(cls._name, rec["overrides_id"], "overridden", f"عوّضه القرار {rec['number']}", check=False)

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("القرار الموقَّع لا يُعدَّل: أصدر قرارا يعوّضه", 409)

    @classmethod
    def _executes(cls, env, rec):
        ax = env.get("disasters.crisis", rec["axis_id"])
        if rec["executor"] == "central":
            ok = is_central(env)
        else:
            ok = is_central(env) or (ax.get("governorate_id") is not None and ax["governorate_id"] == my_gov(env))
        if not ok:
            raise UserError("تحدّث حالة القرار الغرفة المنفّذة", 403)

    @classmethod
    def _move(cls, env, rec, new, reason=None):
        cls._executes(env, rec)
        if new not in NEXT[rec["status"]]:
            raise UserError("لا يمكن هذا الانتقال", 409)
        if new == "done":
            env.write(cls._name, rec["id"], {"done_at": env.now}, hooks=False)
        if new == "failed":
            env.write(cls._name, rec["id"], {"status_reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], new, reason, check=False)
        refresh(env, rec["axis_id"])

    @action("استُلم", states=["issued"])
    def receive(cls, env, rec):
        cls._move(env, rec, "received")

    @action("قيد التنفيذ", states=["issued", "received"])
    def start(cls, env, rec):
        cls._move(env, rec, "in_progress")

    @action("نُفّذ", states=["issued", "received", "in_progress"])
    def done(cls, env, rec):
        cls._move(env, rec, "done")

    @action("تعذّر التنفيذ", states=["issued", "received", "in_progress"], danger=True,
            params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def fail(cls, env, rec, reason):
        cls._move(env, rec, "failed", reason)

    @action("التحقق من التوقيع")
    def verify(cls, env, rec):
        ax = env.get("disasters.crisis", rec["axis_id"])
        good = hmac.compare_digest(rec.get("signature") or "", hmac.new(_sign_key(), payload(rec, ax["number"]), hashlib.sha256).hexdigest())
        env.write(cls._name, rec["id"], {"verified": "yes" if good else "no"}, hooks=False)
        env.post(cls._name, rec["id"], "verify", "التوقيع صحيح" if good else "التوقيع لا يطابق نص القرار")


# ---------------------------------------------------------------- situation reports
class Sitrep(Model):
    _name = "disasters.sitrep"
    _description = "تقرير الوضع"
    _rec_name = "number"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    axis_id = Many2one("disasters.crisis", "المحور", required=True)
    number = Integer("الرقم", readonly=True)
    figures = Text("الأرقام", readonly=True, list=True)
    incidents = Integer("الحوادث", readonly=True, list=False)
    occupants = Integer("المؤوَون", readonly=True, list=False)
    evacuated = Integer("المُجلَون", readonly=True, list=False)
    needs_open = Integer("حاجيات قائمة", readonly=True, list=False)
    directives_open = Integer("قرارات جارية", readonly=True, list=False)
    assessment = Text("التقييم")
    status = Selection([("draft", "مسودة"), ("sent", "أُرسل")], "الحالة", transitions={"draft": [], "sent": []}, default="draft")
    sent_by = Char("أرسله", readonly=True, list=False)
    sent_at = Datetime("أُرسل في", readonly=True)

    @classmethod
    def scope(cls, env):
        return _axis_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        ax = axis_of(env, vals.get("axis_id"))
        _manage(env, ax)
        t = env.table(cls._name)
        n = (env.c.execute(sa.select(sa.func.max(t.c.number)).where(t.c.axis_id == ax["id"])).scalar() or 0) + 1
        vals.update(number=n, status="draft", **cls._figures(env, ax))
        return vals

    @classmethod
    def _figures(cls, env, ax):
        f = figures(env, family(env, ax))
        return {"figures": describe(f), **{k: f[k] for k in ("incidents", "occupants", "evacuated", "needs_open", "directives_open")}}

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] != "draft":
            raise UserError("تقرير مرسَل لا يُعدَّل", 409)
        _manage(env, axis_of(env, rec["axis_id"]))
        if set(vals) - {"assessment"}:
            raise UserError("الأرقام تُحسب ولا تُكتب", 409)
        return vals

    @action("تحديث الأرقام", states=["draft"])
    def recompute(cls, env, rec):
        ax = axis_of(env, rec["axis_id"])
        env.write(cls._name, rec["id"], cls._figures(env, ax), hooks=False)

    @action("إرسال", states=["draft"], confirm="يُرسل التقرير بأرقامه الحالية؟")
    def send(cls, env, rec):
        ax = axis_of(env, rec["axis_id"])
        _manage(env, ax)
        if not (rec.get("assessment") or "").strip():
            raise UserError("مطلوب: التقييم", 400)
        env.write(cls._name, rec["id"], {**cls._figures(env, ax), "sent_by": env.user.name, "sent_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "sent", check=False)
        nxt = env.now + dt.timedelta(hours=SITREP_HOURS[ax["level"]])
        env.write("disasters.crisis", ax["id"], {"next_sitrep_at": nxt}, hooks=False)
        env.post("disasters.crisis", ax["id"], "sitrep", f"تقرير الوضع {rec['number']} · التالي قبل {nxt:%H:%M}", {"sitrep_id": rec["id"]})


# ---------------------------------------------------------------- exercises
class Drill(Model):
    _name = "disasters.drill"
    _description = "تمرين"
    _rec_name = "name"
    _order = "planned_start desc, id desc"
    _workflow = "status"
    _delete = "admin"
    name = Char("التمرين", required=True)
    scenario = Text("الهدف والسيناريو", list=False)
    kind = Selection(KINDS, "الخطر")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: تمرين وطني")
    planned_start = Datetime("البداية المبرمجة")
    duration_min = Integer("المدة (دقيقة)", default=120)
    status = Selection([("draft", "مسودة"), ("ready", "جاهز"), ("running", "جارٍ"), ("ended", "انتهى"), ("stopped", "أُوقف")],
                       "الحالة", transitions={"draft": ["ready"], "ready": ["draft"], "running": [], "ended": [], "stopped": []},
                       default="draft")
    started_at = Datetime("انطلق", readonly=True, list=False)
    ended_at = Datetime("انتهى", readonly=True, list=False)
    stop_reason = Text("سبب الإيقاف", readonly=True, list=False)
    conclusion = Text("الخلاصة", list=False)
    report = Text("التقرير", readonly=True)
    answered = Integer("أحداث أُجيبت", readonly=True, list=False)
    unanswered = Integer("أحداث بلا جواب", readonly=True, list=False)
    median_answer_min = Float("وسيط أول جواب (دقيقة)", readonly=True, list=False)
    score = Float("التقييم /20", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def _own(cls, env, rec):
        if not is_central(env) and rec.get("governorate_id") != my_gov(env):
            raise UserError("التمرين الوطني للغرفة المركزية", 403)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        if not 10 <= int(vals.get("duration_min") or 0) <= 24 * 60:
            raise UserError("المدة بين 10 دقائق ويوم", 400)
        vals.update(status="draft", report=None, score=None, answered=None, unanswered=None, median_answer_min=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._own(env, rec)
        if rec["status"] not in ("draft", "ended", "stopped") or (rec["status"] != "draft" and set(vals) - {"conclusion"}):
            raise UserError("يُعدَّل التمرين وهو مسودة، والخلاصة بعد نهايته", 409)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        cls._own(env, rec)
        if new == "ready" and not _count(env, env.table("disasters.inject"), env.table("disasters.inject").c.drill_id == rec["id"]):
            raise UserError("أضف أحداث السيناريو قبل أن يصير جاهزا", 409)
        return {}

    @action("انطلاق التمرين", states=["ready"])
    def start(cls, env, rec):
        cls._own(env, rec)
        env.write(cls._name, rec["id"], {"started_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "running", check=False)

    @action("إنهاء التمرين", states=["running"])
    def end(cls, env, rec):
        cls._own(env, rec)
        cls._finish(env, rec, "ended", None)

    @action("إيقاف التمرين", states=["running"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def stop(cls, env, rec, reason):
        cls._own(env, rec)
        cls._finish(env, rec, "stopped", reason)

    @classmethod
    def _finish(cls, env, rec, state, reason):
        rep = drill_report(env, {**rec, "ended_at": env.now})
        text = "\n".join(f"د {x['offset_min']} · {x['inject']}: " + (f"أول جواب بعد {x['first_answer_min']} د" if x["answered"] else "بلا جواب")
                         for x in rep["injects"])
        env.write(cls._name, rec["id"], {"ended_at": env.now, "stop_reason": reason, "report": text or "لم يُلعب أي حدث",
                                         "score": rep["mean_score"], "answered": rep["answered"], "unanswered": rep["unanswered"],
                                         "median_answer_min": rep["median_answer_min"]}, hooks=False)
        env.set_state(cls._name, rec["id"], state, reason, check=False)


def drill_report(env, d):
    """Answered and unanswered injects, the median delay of the first answer, the mean score."""
    i, r = env.table("disasters.inject"), env.table("disasters.response")
    played = (d["ended_at"] - d["started_at"]).total_seconds() / 60 if d.get("started_at") else 0
    lines, delays, scores = [], [], []
    for inj in env.c.execute(sa.select(i).where(i.c.drill_id == d["id"]).order_by(i.c.offset_min)).fetchall():
        if inj.offset_min > played:
            continue
        resp = env.c.execute(sa.select(r).where(r.c.inject_id == inj.id).order_by(r.c.id)).fetchall()
        first = resp[0].delay_min if resp else None
        if first is not None:
            delays.append(first)
        scores += [x.score for x in resp if x.score is not None]
        lines.append({"inject": inj.title, "offset_min": inj.offset_min, "answered": bool(resp), "first_answer_min": first})
    return {"injects": lines, "answered": sum(x["answered"] for x in lines), "unanswered": sum(not x["answered"] for x in lines),
            "median_answer_min": round(statistics.median(delays), 1) if delays else None,
            "mean_score": round(statistics.mean(scores), 2) if scores else None}


class Inject(Model):
    _name = "disasters.inject"
    _description = "حدث في السيناريو"
    _rec_name = "title"
    _order = "drill_id, offset_min"
    drill_id = Many2one("disasters.drill", "التمرين", required=True)
    offset_min = Integer("بعد (دقيقة)", required=True)
    title = Char("الحدث", required=True)
    body = Text("التفاصيل", list=False)
    expected = Text("الاستجابة المنتظرة", list=False)
    governorate_id = Many2one("base.governorate", "الولاية المعنية")

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, d = env.table(cls._name), env.table("disasters.drill")
        return t.c.drill_id.in_(sa.select(d.c.id).where(Drill.scope(env)))

    @classmethod
    def on_create(cls, env, vals):
        d = env.get("disasters.drill", vals.get("drill_id"), scoped=True)
        if d is None:
            raise UserError("التمرين غير موجود", 404)
        Drill._own(env, d)
        if d["status"] != "draft":
            raise UserError("السيناريو يُكتب والتمرين مسودة", 409)
        if not 0 <= int(vals.get("offset_min") or 0) <= int(d["duration_min"]):
            raise UserError("الحدث داخل مدة التمرين", 400)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        d = env.get("disasters.drill", rec["drill_id"])
        Drill._own(env, d)
        if d["status"] != "draft":
            raise UserError("السيناريو يُكتب والتمرين مسودة", 409)
        return vals


class Response(Model):
    _name = "disasters.response"
    _description = "استجابة لحدث"
    _rec_name = "action"
    _order = "id desc"
    _delete = "nobody"
    inject_id = Many2one("disasters.inject", "الحدث", required=True)
    action = Char("الإجراء", required=True)
    text = Text("التفاصيل", list=False)
    responded_by = Char("الغرفة", readonly=True)
    delay_min = Float("التأخير (دقيقة)", readonly=True, help="من موعد الحدث")
    plan_followed = Selection([("yes", "وفق الخطة"), ("partly", "جزئيا"), ("no", "خارج الخطة")], "التقييم")
    score = Float("العلامة /20")

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, i = env.table(cls._name), env.table("disasters.inject")
        return t.c.inject_id.in_(sa.select(i.c.id).where(Inject.scope(env)))

    @classmethod
    def on_create(cls, env, vals):
        inj = env.get("disasters.inject", vals.get("inject_id"), scoped=True)
        if inj is None:
            raise UserError("الحدث غير موجود", 404)
        d = env.get("disasters.drill", inj["drill_id"])
        if d["status"] != "running":
            raise UserError("التمرين ليس جاريا", 409)
        due = d["started_at"] + dt.timedelta(minutes=inj["offset_min"])
        if env.now < due:
            raise UserError("لم يحن موعد هذا الحدث", 409)
        vals.update(responded_by=env.user.name, delay_min=round((env.now - due).total_seconds() / 60, 1),
                    plan_followed=None, score=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if set(vals) - {"plan_followed", "score"}:
            raise UserError("الاستجابة لا تُعدَّل؛ يُقيَّم وحده", 409)
        if not is_central(env):
            raise UserError("يقيّم المقيّم المركزي", 403)
        if vals.get("score") is not None and not 0 <= float(vals["score"]) <= 20:
            raise UserError("العلامة بين 0 و20", 400)
        return vals
