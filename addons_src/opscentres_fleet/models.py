"""تكليف المركبات بالحوادث (جسر بين opscentres وfleet).

A vehicle that is ready (or waiting as reinforcement) is engaged on an assignment that is still under way: it goes on
a mission and cannot be engaged elsewhere. When the room releases or cancels the assignment, the platform tells this
bridge (``[[on]] model = "opscentres.assignment", event = "state"``) and the vehicle goes back to the state it had,
its odometer updated. Neither system knows the other: the bridge joins them, and leaves with either of them.
"""

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Integer, Many2one, Model, Selection

ACTIVE = ("ordered", "en_route", "on_scene")
LABELS = {"ready": "جاهزة بوحدتها", "reinforcement": "في تعزيز", "broken": "معطبة", "maintenance": "في الورشة",
          "retired": "مطروحة", "mission": "في مهمة"}


class Engagement(Model):
    _name = "opscentres_fleet.engagement"
    _description = "مركبة مكلفة"
    _rec_name = "vehicle_id"
    _order = "engaged_at desc, id desc"
    _delete = "nobody"
    assignment_id = Many2one("opscentres.assignment", "التكليف", required=True)
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True, ondelete="RESTRICT")
    km_out = Integer("العداد عند الانطلاق")
    km_back = Integer("العداد عند العودة", help="يُكتب قبل تحرير التكليف أو بعده؛ يحدّث عداد المركبة")
    previous_state = Selection([("ready", "جاهزة بوحدتها"), ("reinforcement", "في تعزيز")], "الحالة قبل المهمة", readonly=True)
    engaged_by = Char("كلّفها", readonly=True, list=False)
    engaged_at = Datetime("وقت التكليف", readonly=True)
    released_at = Datetime("وقت العودة", readonly=True)

    @classmethod
    def scope(cls, env):
        a = env.model("opscentres.assignment").scope(env)
        v = env.model("fleet.vehicle").scope(env)
        if a is None or v is None:
            return None
        t, at, vt = env.table(cls._name), env.table("opscentres.assignment"), env.table("fleet.vehicle")
        return sa.or_(t.c.assignment_id.in_(sa.select(at.c.id).where(a)), t.c.vehicle_id.in_(sa.select(vt.c.id).where(v)))

    @classmethod
    def on_create(cls, env, vals):
        a = env.get("opscentres.assignment", vals.get("assignment_id"), scoped=True)
        if a is None:
            raise UserError("التكليف غير موجود", 404)
        if a["status"] not in ACTIVE:
            raise UserError("التكليف منتهٍ", 409)
        v = env.get("fleet.vehicle", vals.get("vehicle_id"), scoped=True)
        if v is None:
            raise UserError("المركبة غير موجودة", 404)
        if v["state"] not in ("ready", "reinforcement"):
            raise UserError(f"المركبة {v['plate']} {LABELS.get(v['state'], v['state'])}: لا تُكلَّف", 409)
        if vals.get("km_out") is not None and v.get("km") is not None and int(vals["km_out"]) < v["km"]:
            raise UserError("العداد عند الانطلاق أقل من عداد المركبة", 409)
        vals.update(previous_state=v["state"], engaged_by=env.user.name, engaged_at=env.now, released_at=None)
        if vals.get("km_out") is None:
            vals["km_out"] = v.get("km")
        return vals

    @classmethod
    def after_create(cls, env, rec):
        v = env.get("fleet.vehicle", rec["vehicle_id"])
        a = env.get("opscentres.assignment", rec["assignment_id"])
        incident = env.display("opscentres.incident", a["incident_id"])
        if not a.get("resource"):
            env.write("opscentres.assignment", a["id"], {"resource": v.get("code") or v["plate"]}, hooks=False)
        env.set_state("fleet.vehicle", v["id"], "mission", f"مكلفة بالحادث: {incident}", check=False)
        env.post("opscentres.incident", a["incident_id"], "vehicle", f"المركبة {v['plate']} في مهمة",
                 {"vehicle_id": v["id"], "assignment_id": a["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        for k in ("assignment_id", "vehicle_id"):
            if k in vals and vals[k] != rec[k]:
                raise UserError("لا يتغير تكليف المركبة ولا المركبة", 409)
        if vals.get("km_back") is not None and rec.get("km_out") is not None and int(vals["km_back"]) < rec["km_out"]:
            raise UserError("العداد عند العودة أقل منه عند الانطلاق", 409)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if rec.get("km_back") is not None and rec["km_back"] != old.get("km_back"):
            v = env.get("fleet.vehicle", rec["vehicle_id"])
            if v.get("km") is None or rec["km_back"] > v["km"]:
                env.write("fleet.vehicle", v["id"], {"km": rec["km_back"]}, hooks=False)


def assignment_moved(env, rec, old, new, note):
    """An assignment was released or cancelled: its vehicles go back to the state they had before the mission."""
    if new not in ("released", "cancelled"):
        return
    t = env.table(Engagement._name)
    for e in env.search(Engagement._name, (t.c.assignment_id == rec["id"]) & t.c.released_at.is_(None)):
        env.write(Engagement._name, e["id"], {"released_at": env.now}, hooks=False)
        v = env.get("fleet.vehicle", e["vehicle_id"])
        if v["state"] != "mission":
            continue
        back = "reinforcement" if e["previous_state"] == "reinforcement" and v.get("host_unit_id") else "ready"
        vals = {}
        if e.get("km_back") is not None and (v.get("km") is None or e["km_back"] > v["km"]):
            vals["km"] = e["km_back"]
        if vals:
            env.write("fleet.vehicle", v["id"], vals, hooks=False)
        env.set_state("fleet.vehicle", v["id"], back, "انتهت المهمة" if new == "released" else "أُلغي التكليف", check=False)
