"""الأسطول والوسائل والصيانة: المركبات وحالاتها، الورشة وكلفتها، الوقود.

The depth of the e-Himaya fleet (services/api/app/modules/inventory/fleet.py, OS3), rebuilt as an independent system:

* One register of vehicles: a Tunisian plate number («123 تونس 4567», written one way, never twice), a code, a kind,
  a home unit (which sets the governorate), the odometer that never goes back.
* The state of a vehicle: ready at its unit, reinforcement waiting at another unit, broken, in the workshop,
  decommissioned, on a mission. The operations rooms set the operational state (ready, reinforcement, broken) of the
  vehicles of their governorate, or of those waiting at one of their units; between two governorates the central room
  decides. The workshop and the decommissioning keep their own buttons. A vehicle on a mission changes only when the
  mission ends (the bridge with the operations rooms).
* Every change is a line on the vehicle's timeline (who, when, from which state to which, why).
* A workshop stay is a maintenance record opened when the vehicle goes in and closed when it comes back, with its
  days and its costs (parts, labour, external), and the odometer read on the way out.
* Fuel: the Agilis card, the litres, the odometer read at the pump.
"""

import datetime as dt
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
PLATE = re.compile(r"^(\d{1,3}) ?تونس ?(\d{1,4})$")
STATES = [("ready", "جاهزة بوحدتها"), ("mission", "في مهمة"), ("reinforcement", "تعزيز بوحدة أخرى"),
          ("broken", "معطبة"), ("maintenance", "في الورشة"), ("retired", "مطروحة")]
KINDS = [("fpt", "شاحنة إطفاء"), ("vsav", "سيارة إسعاف"), ("ladder", "سلّم آلي"), ("tanker", "صهريج"),
         ("light", "سيارة خفيفة"), ("rescue", "مركبة إنقاذ"), ("heavy", "آلية ثقيلة"), ("boat", "زورق"),
         ("command", "مركبة قيادة"), ("other", "أخرى")]


def normal_plate(raw):
    """«123 تونس 4567» with single spaces; refused when it is not a plate number."""
    if raw in (None, ""):
        return None
    found = PLATE.match(" ".join(str(raw).split()))
    if found is None:
        raise UserError("رقم اللوحة: «123 تونس 4567»")
    return f"{int(found.group(1))} تونس {int(found.group(2))}"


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
    return u["governorate_id"] if u else None


def may_handle(env, rec):
    """The room of the vehicle's governorate, or of the unit where it waits as reinforcement; the central room: all."""
    return is_central(env) or my_gov(env) in (rec.get("governorate_id"), rec.get("host_governorate_id"))


class Vehicle(Model):
    _name = "fleet.vehicle"
    _description = "مركبة"
    _rec_name = "plate"
    _order = "plate"
    _workflow = "state"
    _attachments = True
    _delete = "admin"  # a vehicle is decommissioned, kept with its history
    plate = Char("رقم اللوحة", required=True, help="رقم منجمي: «123 تونس 4567»")
    code = Char("الرمز", help="رمز المركبة في الوحدة، مثل FPT-12")
    kind = Selection(KINDS, "الصنف")
    unit_id = Many2one("base.unit", "الوحدة", ondelete="RESTRICT", help="مطلوبة؛ تحدد ولاية المركبة")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, help="ولاية وحدتها")
    km = Integer("العداد كم", help="لا ينقص أبدا")
    year = Integer("سنة الصنع", list=False)
    acquired_on = Date("تاريخ الاقتناء", list=False)
    gps = Char("جهاز التتبع", help="رقم جهاز GPS المركّب في المركبة", list=False)
    # transitions without moves: the state changes only through the buttons, each with what it needs
    state = Selection(STATES, "الحالة", transitions={k: [] for k, _ in STATES}, default="ready")
    host_unit_id = Many2one("base.unit", "وحدة التعزيز", readonly=True, list=False)
    host_governorate_id = Many2one("base.governorate", "ولاية التعزيز", readonly=True, list=False)
    stationed_since = Datetime("بوحدة التعزيز منذ", readonly=True, list=False)
    fault = Text("العطب", readonly=True, list=False)
    workshop = Char("الورشة", readonly=True, list=False)
    maint_until = Date("العودة المرتقبة من الورشة", readonly=True, list=False)
    retired_on = Date("تاريخ الطرح", readonly=True, list=False)
    retire_decision = Char("مقرر الطرح", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, g = env.table(cls._name), my_gov(env)
        return sa.or_(t.c.governorate_id == g, t.c.host_governorate_id == g)

    @classmethod
    def _unique(cls, env, plate, rid=None):
        t = env.table(cls._name)
        cond = t.c.plate == plate
        if rid:
            cond = cond & (t.c.id != rid)
        if env.c.execute(sa.select(t.c.id).where(cond)).first():
            raise UserError(f"المركبة {plate} مسجلة من قبل", 409)

    @classmethod
    def on_create(cls, env, vals):
        vals["plate"] = normal_plate(vals.get("plate"))
        cls._unique(env, vals["plate"])
        if vals.get("km") is not None and int(vals["km"]) < 0:
            raise UserError("العداد لا يكون سالبا")
        if not vals.get("unit_id"):
            raise UserError("مطلوب: الوحدة")
        vals["governorate_id"] = unit_gov(env, vals.get("unit_id"))
        if not is_central(env) and vals["governorate_id"] != my_gov(env):
            raise UserError("تسجل الغرفة مركبات ولايتها", 403)
        vals["state"] = vals.get("state") if vals.get("state") in ("ready", "broken", "maintenance") else "ready"
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["state"] == "retired":
            raise UserError("مركبة مطروحة: تبقى في الأرشيف كما هي", 409)
        if "plate" in vals:
            vals["plate"] = normal_plate(vals["plate"])
            cls._unique(env, vals["plate"], rec["id"])
        if vals.get("km") is not None and rec.get("km") is not None and int(vals["km"]) < rec["km"]:
            raise UserError("العداد لا ينقص", 409)
        if "unit_id" in vals and vals["unit_id"] != rec["unit_id"]:
            if rec["state"] in ("mission", "reinforcement"):
                raise UserError("المركبة في مهمة أو تعزيز: تُنقل بعد عودتها", 409)
            vals["governorate_id"] = unit_gov(env, vals["unit_id"])
            if not is_central(env):
                raise UserError("نقل مركبة إلى وحدة أخرى للغرفة المركزية", 403)
        return vals

    # ---------------------------------------------------------------- the rooms: operational state
    @classmethod
    def _room(cls, env, rec):
        if not may_handle(env, rec):
            raise UserError("ليست مركبة ولايتك", 403)
        if rec["state"] == "mission":
            raise UserError("المركبة في مهمة: تتغير حالتها عند تحريرها", 409)

    @classmethod
    def _move(cls, env, rec, new, note, **vals):
        env.write(cls._name, rec["id"], vals, hooks=False)
        env.set_state(cls._name, rec["id"], new, note, check=False)

    @action("جاهزة بوحدتها", states=["reinforcement", "broken"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def set_ready(cls, env, rec, note=None):
        cls._room(env, rec)
        back = "عادت إلى وحدتها" if rec["state"] == "reinforcement" else "أُصلح العطب"
        cls._move(env, rec, "ready", note or back, host_unit_id=None, host_governorate_id=None, stationed_since=None, fault=None)

    @action("تعزيز بوحدة أخرى", states=["ready", "reinforcement", "broken"], params=[
        {"name": "unit", "string": "وحدة التعزيز", "kind": "many2one", "comodel": "base.unit", "required": True},
        {"name": "note", "string": "ملاحظة", "kind": "text"}])
    def send_reinforcement(cls, env, rec, unit, note=None):
        cls._room(env, rec)
        uid = int(unit)
        if uid == rec["unit_id"]:
            raise UserError("اختر وحدة غير وحدتها", 400)
        host = env.get("base.unit", uid)
        if host is None:
            raise UserError("الوحدة غير موجودة", 404)
        if not is_central(env) and {host["governorate_id"], rec["governorate_id"]} != {my_gov(env)}:
            raise UserError("التعزيز بين ولايتين تقرره الغرفة المركزية", 403)
        cls._move(env, rec, "reinforcement", note or f"تعزيز بـ{host['name']}", host_unit_id=uid,
                  host_governorate_id=host["governorate_id"], stationed_since=env.now, fault=None)

    @action("الإعلام بعطب", states=["ready", "reinforcement"], danger=True, params=[
        {"name": "fault", "string": "العطب", "kind": "text", "required": True}])
    def report_broken(cls, env, rec, fault):
        cls._room(env, rec)
        fault = (fault or "").strip()
        if len(fault) < 3:
            raise UserError("صف العطب", 400)
        cls._move(env, rec, "broken", fault, fault=fault, host_unit_id=None, host_governorate_id=None, stationed_since=None)

    # ---------------------------------------------------------------- the workshop and the decommissioning
    @action("إدخال الورشة", states=["ready", "reinforcement", "broken"], params=[
        {"name": "workshop", "string": "الورشة", "kind": "char", "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True},
        {"name": "until", "string": "العودة المرتقبة", "kind": "date"}])
    def start_maintenance(cls, env, rec, workshop, reason, until=None):
        cls._room(env, rec)
        until = dt.date.fromisoformat(until) if until else None
        if until and until < env.now.date():
            raise UserError("تاريخ العودة المرتقبة مضى", 400)
        env.create("fleet.maintenance", {"vehicle_id": rec["id"], "date": env.now.date(), "kind": reason,
                                         "workshop": workshop, "fault": rec.get("fault"), "since": env.now,
                                         "until": until, "km_in": rec.get("km")})
        cls._move(env, rec, "maintenance", f"{workshop}: {reason}", workshop=workshop, maint_until=until,
                  host_unit_id=None, host_governorate_id=None, stationed_since=None)

    @action("الخروج من الورشة", states=["maintenance"], params=[
        {"name": "km", "string": "العداد عند الخروج", "kind": "int"},
        {"name": "cost_parts", "string": "كلفة القطع (د)", "kind": "int"},
        {"name": "cost_labour", "string": "كلفة اليد العاملة (د)", "kind": "int"},
        {"name": "cost_external", "string": "كلفة خارجية (د)", "kind": "int"},
        {"name": "invoice_ref", "string": "مرجع الفاتورة", "kind": "char"},
        {"name": "note", "string": "ملاحظة", "kind": "text"}])
    def end_maintenance(cls, env, rec, km=None, cost_parts=None, cost_labour=None, cost_external=None, invoice_ref=None, note=None):
        if not may_handle(env, rec):
            raise UserError("ليست مركبة ولايتك", 403)
        km = int(km) if km not in (None, "") else None
        if km is not None and rec.get("km") is not None and km < rec["km"]:
            raise UserError("العداد لا ينقص", 409)
        costs = {k: float(v) for k, v in (("cost_parts", cost_parts), ("cost_labour", cost_labour),
                                          ("cost_external", cost_external)) if v not in (None, "")}
        if any(v < 0 for v in costs.values()):
            raise UserError("الكلفة لا تكون سالبة", 400)
        m = env.table("fleet.maintenance")
        stay = env.c.execute(sa.select(m).where((m.c.vehicle_id == rec["id"]) & m.c.ended_at.is_(None))
                             .order_by(m.c.id.desc())).first()
        if stay is not None:
            since = stay.since if not isinstance(stay.since, str) else dt.datetime.fromisoformat(stay.since)
            env.write("fleet.maintenance", stay.id, {"ended_at": env.now, "days": (env.now - since).days if since else None,
                                                     "km_out": km, "invoice_ref": invoice_ref, "note": note, **costs,
                                                     "cost": sum(costs.values()) if costs else None}, hooks=False)
        vals = {"workshop": None, "maint_until": None, "fault": None}
        if km is not None:
            vals["km"] = km
        cls._move(env, rec, "ready", note or "خرجت من الورشة", **vals)

    @action("طرح المركبة", danger=True, confirm="مركبة مطروحة لا تُكلَّف أبدا وتبقى في الأرشيف بتاريخها. أتأكد؟",
            states=["ready", "reinforcement", "broken", "maintenance"], params=[
        {"name": "decision", "string": "مقرر الطرح", "kind": "char", "required": True},
        {"name": "retired_on", "string": "تاريخ الطرح", "kind": "date", "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def retire(cls, env, rec, decision, retired_on, reason):
        if not is_central(env):
            raise UserError("طرح المركبات للغرفة المركزية بعد المقرر", 403)
        day = dt.date.fromisoformat(retired_on)
        if day > env.now.date():
            raise UserError("تاريخ الطرح في المستقبل", 400)
        cls._move(env, rec, "retired", f"{decision}: {reason}", retired_on=day, retire_decision=decision, workshop=None,
                  maint_until=None, host_unit_id=None, host_governorate_id=None, stationed_since=None)


def vehicle_scope(env, model):
    """A record that belongs to a vehicle is seen by whoever sees the vehicle."""
    cond = Vehicle.scope(env)
    if cond is None:
        return None
    v, t = env.table("fleet.vehicle"), env.table(model)
    return t.c.vehicle_id.in_(sa.select(v.c.id).where(cond))


class Maintenance(Model):
    _name = "fleet.maintenance"
    _description = "صيانة"
    _rec_name = "kind"
    _order = "date desc, id desc"
    _delete = "admin"
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    date = Date("التاريخ")
    kind = Char("نوع الصيانة")
    workshop = Char("الورشة")
    fault = Text("العطب", list=False)
    since = Datetime("دخول الورشة", readonly=True, list=False)
    until = Date("العودة المرتقبة", readonly=True, list=False)
    ended_at = Datetime("الخروج", readonly=True)
    days = Integer("الأيام", readonly=True)
    km_in = Integer("العداد عند الدخول", readonly=True, list=False)
    km_out = Integer("العداد عند الخروج", readonly=True, list=False)
    cost_parts = Float("القطع (د)", list=False)
    cost_labour = Float("اليد العاملة (د)", list=False)
    cost_external = Float("خارجية (د)", list=False)
    cost = Float("الكلفة (د)", readonly=True)
    invoice_ref = Char("مرجع الفاتورة", list=False)
    note = Text("ملاحظة", list=False)

    @classmethod
    def scope(cls, env):
        return vehicle_scope(env, cls._name)

    @classmethod
    def _total(cls, vals, rec=None):
        parts = [({**(rec or {}), **vals}).get(k) for k in ("cost_parts", "cost_labour", "cost_external")]
        if any(p is not None and float(p) < 0 for p in parts):
            raise UserError("الكلفة لا تكون سالبة", 400)
        known = [float(p) for p in parts if p is not None]
        return sum(known) if known else ({**(rec or {}), **vals}).get("cost")

    @classmethod
    def on_create(cls, env, vals):
        vals["cost"] = cls._total(vals)
        vals["date"] = vals.get("date") or env.now.date()
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if {"cost_parts", "cost_labour", "cost_external"} & set(vals):
            vals["cost"] = cls._total(vals, rec)  # the costs of a stay can be completed when the invoice arrives
        return vals


class Fuel(Model):
    _name = "fleet.fuel"
    _description = "تزوّد بالوقود"
    _rec_name = "card"
    _order = "date desc, id desc"
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    date = Date("التاريخ")
    fuel = Selection([("gasoil", "قازوال"), ("gasoil50", "قازوال 50"), ("petrol", "بنزين")], "الوقود")
    litres = Float("اللترات")
    km = Integer("العداد عند التزود", help="يحدّث عداد المركبة، ولا يكون أقل منه")
    card = Char("بطاقة Agilis")

    @classmethod
    def scope(cls, env):
        return vehicle_scope(env, cls._name)

    @classmethod
    def on_create(cls, env, vals):
        if vals.get("litres") is not None and float(vals["litres"]) <= 0:
            raise UserError("اللترات أكثر من صفر", 400)
        v = env.get("fleet.vehicle", vals.get("vehicle_id"), scoped=True)
        if v is None:
            raise UserError("المركبة غير موجودة", 404)
        if vals.get("km") is not None:
            if v.get("km") is not None and int(vals["km"]) < v["km"]:
                raise UserError("العداد عند التزود أقل من عداد المركبة", 409)
            env.write("fleet.vehicle", v["id"], {"km": int(vals["km"])}, hooks=False)
        vals["date"] = vals.get("date") or env.now.date()
        return vals
