"""طاقم التكليف (جسر بين opscentres وhr).

The crew of an assignment, from the intervention staff present today: one team leader, a driver, members. An agent
absent today (from the absences of the human resources) or already on an assignment still under way is refused, and so
are the room and administrative staff, who are never counted among those ready to intervene. The assignment carries
the size of its crew and the leader's phone. When the room releases or cancels the assignment, the platform tells this
bridge (``[[on]] model = "opscentres.assignment", event = "state"``) and the crew is released. Neither system knows the
other: the bridge joins them, and leaves with either of them.
"""

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Many2one, Model, Selection, action

ACTIVE = ("ordered", "en_route", "on_scene")
ROLES = [("leader", "رئيس الفريق"), ("driver", "سائق"), ("member", "عون")]
ABSENT = {"sick": "في مرض", "rest": "في راحة", "annual": "في عطلة سنوية", "compensatory": "في راحة تعويضية",
          "paternity": "في عطلة أبوة", "maternity": "في عطلة أمومة", "mission": "في مأمورية", "training": "في تكوين",
          "other": "غائب"}


def _absent_today(env, agent_id):
    t = env.table("hr.absence")
    day = env.now.date()
    r = env.c.execute(sa.select(t.c.kind).where((t.c.agent_id == agent_id) & (t.c.state == "active")
                                                & (t.c.starts_on <= day) & (t.c.ends_on >= day))).first()
    return r.kind if r else None


class Crew(Model):
    _name = "opscentres_hr.crew"
    _description = "عون في طاقم تكليف"
    _rec_name = "agent_id"
    _order = "joined_at desc, id desc"
    _delete = "nobody"
    assignment_id = Many2one("opscentres.assignment", "التكليف", required=True)
    agent_id = Many2one("hr.agent", "العون", required=True, ondelete="RESTRICT")
    role = Selection(ROLES, "الدور", default="member")
    added_by = Char("ضمّه", readonly=True, list=False)
    joined_at = Datetime("وقت الضم", readonly=True)
    released_at = Datetime("وقت التحرير", readonly=True)

    @classmethod
    def scope(cls, env):
        a = env.model("opscentres.assignment").scope(env)
        g = env.model("hr.agent").scope(env)
        if a is None or g is None:
            return None
        t, at, gt = env.table(cls._name), env.table("opscentres.assignment"), env.table("hr.agent")
        return sa.or_(t.c.assignment_id.in_(sa.select(at.c.id).where(a)), t.c.agent_id.in_(sa.select(gt.c.id).where(g)))

    @classmethod
    def _active(cls, env, cond):
        t, at = env.table(cls._name), env.table("opscentres.assignment")
        return env.c.execute(sa.select(t.c.id, t.c.assignment_id).select_from(t.join(at, at.c.id == t.c.assignment_id))
                             .where(cond & t.c.released_at.is_(None) & at.c.status.in_(ACTIVE))).first()

    @classmethod
    def on_create(cls, env, vals):
        a = env.get("opscentres.assignment", vals.get("assignment_id"), scoped=True)
        if a is None:
            raise UserError("التكليف غير موجود", 404)
        if a["status"] not in ACTIVE:
            raise UserError("التكليف منتهٍ", 409)
        g = env.get("hr.agent", vals.get("agent_id"), scoped=True)
        if g is None:
            raise UserError("العون غير موجود", 404)
        if (g.get("category") or "intervention") != "intervention":
            raise UserError(f"{g['name']} ليس من أعوان التدخل", 409)
        kind = _absent_today(env, g["id"])
        if kind:
            raise UserError(f"{g['name']} {ABSENT.get(kind, 'غائب')} اليوم", 409)
        t = env.table(cls._name)
        if cls._active(env, t.c.agent_id == g["id"]):
            raise UserError(f"{g['name']} في طاقم تكليف جارٍ", 409)
        role = vals.get("role") or "member"
        if role not in dict(ROLES):
            raise UserError("دور غير معروف")
        if role == "leader" and cls._active(env, (t.c.assignment_id == a["id"]) & (t.c.role == "leader")):
            raise UserError("للتكليف رئيس فريق", 409)
        vals.update(role=role, added_by=env.user.name, joined_at=env.now, released_at=None)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        g = env.get("hr.agent", rec["agent_id"])
        a = env.get("opscentres.assignment", rec["assignment_id"])
        vals = {"crew_count": _count(env, a["id"])}
        if rec["role"] == "leader" and g.get("phone") and not a.get("contact_phone"):
            vals["contact_phone"] = g["phone"]
        env.write("opscentres.assignment", a["id"], vals, hooks=False)
        env.post("opscentres.incident", a["incident_id"], "crew",
                 f"{dict(ROLES)[rec['role']]}: {g['name']} ({env.display('base.unit', a['unit_id'])})",
                 {"agent_id": g["id"], "assignment_id": a["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        for k in ("assignment_id", "agent_id"):
            if k in vals and vals[k] != rec[k]:
                raise UserError("لا يتغير تكليف العون ولا العون: حرّره وأضف غيره", 409)
        if rec.get("released_at"):
            raise UserError("عون محرَّر: لا يُعدَّل", 409)
        if vals.get("role") == "leader" and rec["role"] != "leader":
            t = env.table(cls._name)
            if cls._active(env, (t.c.assignment_id == rec["assignment_id"]) & (t.c.role == "leader")):
                raise UserError("للتكليف رئيس فريق", 409)
        return vals

    @action("تحرير العون", when={"released_at": "unset"},
             params=[{"name": "reason", "string": "السبب", "kind": "text"}])
    def release(cls, env, rec, reason=None):
        env.write(cls._name, rec["id"], {"released_at": env.now}, hooks=False)
        a = env.get("opscentres.assignment", rec["assignment_id"])
        if a["status"] in ACTIVE:
            env.write("opscentres.assignment", a["id"], {"crew_count": _count(env, a["id"])}, hooks=False)
        env.post("opscentres.incident", a["incident_id"], "crew",
                 f"تحرّر {env.display('hr.agent', rec['agent_id'])}" + (f": {reason}" if reason else ""),
                 {"agent_id": rec["agent_id"], "assignment_id": a["id"]})


def _count(env, assignment_id):
    t = env.table(Crew._name)
    return env.c.execute(sa.select(sa.func.count()).select_from(t).where(
        (t.c.assignment_id == assignment_id) & t.c.released_at.is_(None))).scalar() or 0


def assignment_moved(env, rec, old, new, note):
    """An assignment was released or cancelled: its crew is free for another one."""
    if new not in ("released", "cancelled"):
        return
    t = env.table(Crew._name)
    env.c.execute(sa.update(t).where((t.c.assignment_id == rec["id"]) & t.c.released_at.is_(None))
                  .values(released_at=env.now, write_date=env.now))
