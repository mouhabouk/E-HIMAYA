"""تفقد الأعوان عند الخطر: كل فريق يدخل منطقة الخطر تحت عدّاد، ولا يُترك عون دون تأكيد.

The depth of the e-Himaya crew accountability (services/api/app/modules/par, OS7), rebuilt as an independent system
joined to the operations rooms (an assignment of an incident) and to the human resources (the agents):

* A team enters the hot or the warm zone for an assignment still under way: its members are the assignment's crew
  when the crew bridge is installed, otherwise the agents chosen on entry. A timer starts: the leader confirms that
  everyone is there before each interval of the governorate (hot 10 min, warm 15 min by default) runs out.
* The watch of each team: in time, soon (the last minute), late (within the grace), alarm (past it: logged once on the
  incident for the commander and the room), paused (with a reason; the timer is frozen and goes on from where it
  stopped), out. A periodic job keeps it by the quarter minute.
* A member may leave for a while (air, water or fuel, care, rest, another task): he is not counted until he is back;
  the leader never leaves his team. A team leaves the zone only whole: a member still away keeps it under watch.
* The room may set a special time for the next check, pause and resume, order an immediate general check (partial
  collapse, going defensive, evacuation, the commander's call) and confirm by radio.
* A missing resource (radio, breathing apparatus, thermal camera...) and who had it: a replacement is sent, then it is
  recovered. The leader's word from the scene: the situation, a request for reinforcement.
* The end of the check of an incident: once every team is out and nothing is missing; automatic when the incident is
  closed. Everything is written on the timeline of the incident, where the room already works.
"""

import datetime as dt

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Boolean, Char, Datetime, Integer, Json, Many2one, Model, Selection, Text, action

CENTRAL = "central"
DEFAULTS = {"hot_s": 600, "warm_s": 900, "grace_s": 60}
REMIND_S = 60
MAX_AHEAD_MIN = 12 * 60
ACTIVE = ("ordered", "en_route", "on_scene")
ZONES = [("hot", "المنطقة الساخنة"), ("warm", "المنطقة الدافئة")]
WATCH = [("ok", "في الوقت"), ("soon", "قريبا"), ("late", "متأخر"), ("alarm", "إنذار"), ("paused", "موقوف"),
         ("missing", "مورد مفقود"), ("out", "خرج")]
AWAY = [("air", "تزوّد بالهواء"), ("water_fuel", "تزوّد بالماء أو الوقود"), ("care", "إسعاف"), ("rest", "استراحة"),
        ("other", "مهمة أخرى")]
PAUSE = [("danger_over", "انتهى الخطر في المنطقة"), ("defensive", "تحوّل إلى الدفاع خارج المبنى"),
         ("ops_stopped", "توقّف العمليات مؤقتا"), ("comms_failure", "عطل في الاتصال أو التطبيق"), ("other", "سبب آخر")]
CHECK_ALL = [("collapse", "انهيار جزئي أو انفجار"), ("defensive", "التحوّل من الهجوم إلى الدفاع"),
             ("evacuation", "أمر بالإخلاء"), ("commander", "طلب القائد")]
SITUATION = [("controlled", "تمت السيطرة"), ("progress", "في طريق السيطرة"), ("not_controlled", "لم تتم السيطرة")]
RESOURCES = [("radio", "جهاز لاسلكي"), ("breathing", "جهاز تنفّس"), ("thermal", "كاميرا حرارية"), ("torch", "مصباح يدوي"),
             ("other", "مورد آخر")]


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


def _hm(at):
    return at.strftime("%H:%M")


def _mmss(seconds):
    s = max(0, int(seconds))
    return f"{s // 60}:{s % 60:02d}"


def _gov_scope(env, t):
    if is_central(env):
        return None
    g = my_gov(env)
    return sa.or_(t.c.governorate_id == g, t.c.unit_governorate_id == g)


# ---------------------------------------------------------------- the intervals of each governorate
class Setting(Model):
    _name = "par.setting"
    _description = "مدد التفقد في الولاية"
    _rec_name = "governorate_id"
    _order = "governorate_id"
    _delete = "nobody"
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    hot_s = Integer("المنطقة الساخنة (ثانية)", default=DEFAULTS["hot_s"], help="بين دقيقتين وساعة")
    warm_s = Integer("المنطقة الدافئة (ثانية)", default=DEFAULTS["warm_s"], help="بين دقيقتين وساعة")
    grace_s = Integer("مهلة السماح (ثانية)", default=DEFAULTS["grace_s"], help="بعدها الإنذار؛ بين 30 ثانية و5 دقائق")
    updated_by = Char("آخر من غيّرها", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        raise UserError("مدد كل ولاية موجودة منذ التثبيت", 409)

    @classmethod
    def on_write(cls, env, rec, vals):
        vals.pop("governorate_id", None)
        for k, lo, hi in (("hot_s", 120, 3600), ("warm_s", 120, 3600), ("grace_s", 30, 300)):
            if k in vals and not (lo <= int(vals[k] or 0) <= hi):
                raise UserError(f"{cls._fields[k].string}: بين {lo} و{hi}", 400)
        merged = {**rec, **vals}
        if int(merged["hot_s"]) > int(merged["warm_s"]):
            raise UserError("مدة المنطقة الساخنة لا تزيد على مدة الدافئة", 400)
        vals["updated_by"] = env.user.name
        return vals


def setting(env, gid):
    t = env.table("par.setting")
    r = env.c.execute(sa.select(t.c.hot_s, t.c.warm_s, t.c.grace_s).where(t.c.governorate_id == gid)).first() if gid else None
    return dict(r._mapping) if r else dict(DEFAULTS)


# ---------------------------------------------------------------- teams inside
class Team(Model):
    _name = "par.roll_call"
    _description = "فريق في منطقة الخطر"
    _rec_name = "label"
    _order = "entered_at desc, id desc"
    _kanban = "watch"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    assignment_id = Many2one("opscentres.assignment", "التكليف", required=True)
    label = Char("الفريق", readonly=True, help="من التكليف: رمز الوسيلة أو الوحدة")
    zone = Selection(ZONES, "المنطقة", default="hot")
    task = Text("المهمة", list=False)
    leader_id = Many2one("hr.agent", "رئيس الفريق", help="من طاقم التكليف إن وُجد")
    watch = Selection(WATCH, "التفقد", readonly=True)
    due_at = Datetime("التفقد القادم", readonly=True)
    entered_at = Datetime("الدخول", readonly=True)
    last_confirmed_at = Datetime("آخر تأكيد", readonly=True)
    next_at = Datetime("توقيت خاص", readonly=True, list=False)
    paused_at = Datetime("أوقف", readonly=True, list=False)
    pause_reason = Char("سبب الإيقاف", readonly=True, list=False)
    alarmed_at = Datetime("الإنذار", readonly=True, list=False)
    out_at = Datetime("الخروج", readonly=True, list=False)
    out_count = Integer("خرج منهم", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    unit_governorate_id = Many2one("base.governorate", "ولاية الوحدة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _gov_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        a = env.get("opscentres.assignment", vals.get("assignment_id"), scoped=True)
        if a is None:
            raise UserError("التكليف غير موجود", 404)
        if a["status"] not in ACTIVE:
            raise UserError("التكليف منتهٍ", 409)
        inc = env.get("opscentres.incident", a["incident_id"])
        if inc["status"] != "open":
            raise UserError("الحادث ليس مفتوحا", 409)
        if closure_of(env, inc["id"]):
            raise UserError("انتهى تفقد هذا الحادث", 409)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.assignment_id == a["id"]) & t.c.out_at.is_(None))).first():
            raise UserError("فريق هذا التكليف داخل المنطقة", 409)
        if vals.get("zone") not in dict(ZONES):
            vals["zone"] = "hot"
        unit = env.get("base.unit", a["unit_id"])
        vals.update(incident_id=inc["id"], label=(a.get("resource") or unit["name"])[:120],
                    task=vals.get("task") or a.get("order"), governorate_id=inc.get("governorate_id"),
                    unit_governorate_id=unit["governorate_id"], entered_at=env.now, last_confirmed_at=env.now,
                    next_at=None, paused_at=None, alarmed_at=None, out_at=None)
        crew = crew_of(env, a["id"])
        if crew:
            lead = [c for c in crew if c["role"] == "leader"]
            vals["leader_id"] = vals.get("leader_id") or (lead[0]["agent_id"] if lead else crew[0]["agent_id"])
        if not vals.get("leader_id"):
            raise UserError("مطلوب: رئيس الفريق (أو طاقم التكليف)", 400)
        env._par_members = sorted({vals["leader_id"], *(c["agent_id"] for c in crew), *(vals.pop("members", None) or [])})
        return vals

    @classmethod
    def after_create(cls, env, rec):
        line = env.table("par.roll_line")
        members = getattr(env, "_par_members", None) or [rec["leader_id"]]
        for aid in members:
            env.c.execute(sa.insert(line).values(roll_call_id=rec["id"], agent_id=aid, status="inside",
                                                 role="leader" if aid == rec["leader_id"] else "member",
                                                 at=env.now, create_date=env.now, write_date=env.now))
        s = setting(env, rec["governorate_id"])
        refresh(env, rec["id"])
        log(env, rec, "enter", f"{rec['label']} دخل {dict(ZONES)[rec['zone']]} · {len(members)} أعوان · "
                               f"بدأ العدّاد ({interval(rec, s) // 60} د)")

    @classmethod
    def on_write(cls, env, rec, vals):
        allowed = {"task"}
        if set(vals) - allowed:
            raise UserError("الفريق يتغير بأزراره", 409)
        return vals

    # ---- the leader
    @action("تأكيد الحضور", when={"out_at": "unset", "paused_at": "unset"})
    def confirm(cls, env, rec):
        _inside(rec)
        if rec.get("paused_at"):
            raise UserError("التفقد موقوف", 409)
        env.write(cls._name, rec["id"], {"last_confirmed_at": env.now, "next_at": None, "alarmed_at": None}, hooks=False)
        n, away = headcount(env, rec["id"])
        log(env, rec, "confirm", f"{rec['label']} أكّد الحضور: {n} من {n}" + (f" · {away} خارج مؤقتا" if away else ""))
        refresh(env, rec["id"])

    @action("ردّ خبر", when={"out_at": "unset"}, params=[
        {"name": "situation", "string": "الوضع", "kind": "selection", "options": SITUATION, "required": True},
        {"name": "reinforcement", "string": "طلب تعزيز", "kind": "selection", "options": [("no", "لا"), ("yes", "نعم")]},
        {"name": "text", "string": "التفاصيل", "kind": "text"}])
    def sitrep(cls, env, rec, situation, reinforcement="no", text=None):
        if situation not in dict(SITUATION):
            raise UserError("وضع غير معروف", 400)
        env.create("par.sitrep", {"roll_call_id": rec["id"], "situation": situation,
                                  "reinforcement": reinforcement == "yes", "text": text})

    @action("مورد مفقود", when={"out_at": "unset"}, params=[
        {"name": "resource", "string": "المورد", "kind": "selection", "options": RESOURCES, "required": True},
        {"name": "agent", "string": "كان مع", "kind": "many2one", "comodel": "hr.agent", "required": True},
        {"name": "place", "string": "آخر موقع", "kind": "text"}])
    def report_missing(cls, env, rec, resource, agent, place=None):
        env.create("par.missing", {"roll_call_id": rec["id"], "resource": resource, "agent_id": agent, "place": place})

    @action("خروج الفريق كاملا", when={"out_at": "unset"}, confirm="كل الأعوان خارج المنطقة؟")
    def exit_zone(cls, env, rec):
        _inside(rec)
        line = env.table("par.roll_line")
        away = env.c.execute(sa.select(sa.func.count()).select_from(line).where(
            (line.c.roll_call_id == rec["id"]) & (line.c.status == "away"))).scalar()
        if away:
            raise UserError(f"{away} من الأعوان خارج مؤقتا ولم يعودوا: يبقى الفريق تحت التفقد", 409)
        n = env.c.execute(sa.update(line).where((line.c.roll_call_id == rec["id"]) & (line.c.status == "inside"))
                          .values(status="out", at=env.now, write_date=env.now)).rowcount
        env.write(cls._name, rec["id"], {"out_at": env.now, "out_count": n, "paused_at": None, "pause_reason": None,
                                         "watch": "out", "due_at": None}, hooks=False)
        log(env, rec, "out", f"{rec['label']} خرج من منطقة الخطر كاملا: {n} من {n} · أوقِف العدّاد")

    # ---- the room
    @action("تأكيد باللاسلكي", when={"out_at": "unset"})
    def radio_confirm(cls, env, rec):
        _inside(rec)
        env.write(cls._name, rec["id"], {"last_confirmed_at": env.now, "next_at": None, "alarmed_at": None}, hooks=False)
        n, _ = headcount(env, rec["id"])
        log(env, rec, "confirm", f"{rec['label']} أكّد الحضور: {n} من {n} · أكّده القائد على اللاسلكي")
        refresh(env, rec["id"])

    @action("توقيت خاص للتفقد القادم", when={"out_at": "unset"}, params=[
        {"name": "minutes", "string": "بعد (دقيقة)", "kind": "int", "required": True}])
    def set_next(cls, env, rec, minutes):
        _inside(rec)
        m = int(minutes or 0)
        if m <= 0:
            raise UserError("الوقت مضى", 400)
        if m > MAX_AHEAD_MIN:
            raise UserError("أبعد من اثنتي عشرة ساعة", 400)
        at = env.now + dt.timedelta(minutes=m)
        env.write(cls._name, rec["id"], {"next_at": at, "alarmed_at": None}, hooks=False)
        log(env, rec, "next", f"توقيت خاص للتفقّد القادم {_hm(at)} · {rec['label']}")
        refresh(env, rec["id"])

    @action("إلغاء التوقيت الخاص", when={"out_at": "unset", "next_at": "set"})
    def clear_next(cls, env, rec):
        env.write(cls._name, rec["id"], {"next_at": None}, hooks=False)
        log(env, rec, "next_clear", "أُلغي التوقيت الخاص · تعود المدة العادية")
        refresh(env, rec["id"])

    @action("إيقاف التفقد", when={"out_at": "unset", "paused_at": "unset"}, params=[
        {"name": "reason", "string": "السبب", "kind": "selection", "options": PAUSE, "required": True},
        {"name": "detail", "string": "التفاصيل", "kind": "text"}])
    def pause(cls, env, rec, reason, detail=None):
        _inside(rec)
        detail = (detail or "").strip()
        if reason not in dict(PAUSE):
            raise UserError("سبب غير معروف", 400)
        if reason == "other" and len(detail) < 2:
            raise UserError("مطلوب: تفاصيل السبب", 400)
        text = dict(PAUSE)[reason] + (f" · {detail}" if detail else "")
        env.write(cls._name, rec["id"], {"paused_at": env.now, "pause_reason": text, "alarmed_at": None}, hooks=False)
        log(env, rec, "pause", f"أُوقف التفقّد · {rec['label']} · السبب: {text}")
        refresh(env, rec["id"])

    @action("استئناف التفقد", when={"out_at": "unset", "paused_at": "set"})
    def resume(cls, env, rec):
        held = env.now - rec["paused_at"]  # the timer goes on from where it stopped
        vals = {"paused_at": None, "pause_reason": None, "last_confirmed_at": rec["last_confirmed_at"] + held}
        if rec.get("next_at"):
            vals["next_at"] = rec["next_at"] + held
        env.write(cls._name, rec["id"], vals, hooks=False)
        log(env, rec, "resume", f"استُؤنف التفقّد · {rec['label']}")
        refresh(env, rec["id"])

    @action("تفقد عام فوري", when={"out_at": "unset"}, danger=True, params=[
        {"name": "reason", "string": "السبب", "kind": "selection", "options": CHECK_ALL, "required": True}])
    def check_all(cls, env, rec, reason):
        if reason not in dict(CHECK_ALL):
            raise UserError("سبب غير معروف", 400)
        t = env.table(cls._name)
        rows = env.c.execute(sa.select(t.c.id).where((t.c.incident_id == rec["incident_id"]) & t.c.out_at.is_(None)
                                                     & t.c.paused_at.is_(None))).fetchall()
        for r in rows:
            env.write(cls._name, r.id, {"next_at": env.now, "alarmed_at": None}, hooks=False)
            refresh(env, r.id)
        env.post("opscentres.incident", rec["incident_id"], "par", f"تفقّد عام فوري · السبب: {dict(CHECK_ALL)[reason]}",
                 {"teams": [r.id for r in rows]})


def _inside(rec):
    if rec.get("out_at"):
        raise UserError("الفريق خارج المنطقة", 409)


def interval(rec, s):
    return s["hot_s"] if rec["zone"] == "hot" else s["warm_s"]


def headcount(env, team_id):
    line = env.table("par.roll_line")
    rows = env.c.execute(sa.select(line.c.status).where(line.c.roll_call_id == team_id)).fetchall()
    return sum(r.status == "inside" for r in rows), sum(r.status == "away" for r in rows)


def log(env, rec, kind, text, data=None):
    """One line on the team, and the same on the incident: the room follows the check where it already works."""
    env.post("par.roll_call", rec["id"], kind, text, data)
    env.post("opscentres.incident", rec["incident_id"], "par", text, {"team_id": rec["id"], "par": kind, **(data or {})})


def crew_of(env, assignment_id):
    """The crew of the assignment, when the crew bridge (opscentres_hr) is installed; nothing otherwise."""
    if "opscentres_hr.crew" not in env.P.models:
        return []
    t = env.table("opscentres_hr.crew")
    return [dict(r._mapping) for r in env.c.execute(sa.select(t.c.agent_id, t.c.role).where(
        (t.c.assignment_id == assignment_id) & t.c.released_at.is_(None)))]


def open_missing(env, team_id):
    m = env.table("par.missing")
    return env.c.execute(sa.select(m.c.id).where((m.c.roll_call_id == team_id) & (m.c.state != "recovered"))).first() is not None


def watch_of(rec, s, now, missing):
    """in time, soon, late, alarm; paused (frozen), missing, out."""
    if rec.get("out_at"):
        return "out", None
    due = rec.get("next_at") or rec["last_confirmed_at"] + dt.timedelta(seconds=interval(rec, s))
    if missing:
        return "missing", due
    if rec.get("paused_at"):
        return "paused", due
    left = (due - now).total_seconds()
    if left > REMIND_S:
        return "ok", due
    if left > 0:
        return "soon", due
    return ("late" if left > -s["grace_s"] else "alarm"), due


def refresh(env, team_id):
    rec = env.get("par.roll_call", team_id)
    s = setting(env, rec["governorate_id"])
    w, due = watch_of(rec, s, env.now, open_missing(env, team_id))
    vals = {}
    if w != rec.get("watch"):
        vals["watch"] = w
    if due != rec.get("due_at"):
        vals["due_at"] = due
    if w == "alarm" and not rec.get("alarmed_at"):
        vals["alarmed_at"] = env.now
        log(env, rec, "alarm", f"{rec['label']} لم يؤكّد الحضور بعد مهلة السماح · إنذار القائد والقاعة")
    if vals:
        env.write("par.roll_call", team_id, vals, hooks=False)
    return w


def tick(env):
    """By the quarter minute: the watch of every team inside, an alarm logged once."""
    t = env.table("par.roll_call")
    out = {}
    for r in env.c.execute(sa.select(t.c.id).where(t.c.out_at.is_(None))).fetchall():
        w = refresh(env, r.id)
        out[w] = out.get(w, 0) + 1
    return out


# ---------------------------------------------------------------- members
class Member(Model):
    _name = "par.roll_line"
    _description = "عون في منطقة الخطر"
    _rec_name = "agent_id"
    _order = "roll_call_id desc, role, id"
    _delete = "nobody"
    roll_call_id = Many2one("par.roll_call", "الفريق", required=True)
    agent_id = Many2one("hr.agent", "العون", required=True)
    role = Selection([("leader", "رئيس الفريق"), ("member", "عون")], "الدور", readonly=True)
    status = Selection([("inside", "في المنطقة"), ("away", "خارج مؤقتا"), ("out", "خرج")], "الحالة", readonly=True)
    away_why = Selection(AWAY, "سبب الخروج المؤقت", readonly=True)
    at = Datetime("منذ", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t, g = env.table(cls._name), env.table("par.roll_call")
        return t.c.roll_call_id.in_(sa.select(g.c.id).where(_gov_scope(env, g)))

    @classmethod
    def on_create(cls, env, vals):
        team = env.get("par.roll_call", vals.get("roll_call_id"), scoped=True)
        if team is None:
            raise UserError("الفريق غير موجود", 404)
        _inside(team)
        if env.get("hr.agent", vals.get("agent_id")) is None:
            raise UserError("العون غير موجود", 404)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.roll_call_id == team["id"]) & (t.c.agent_id == vals["agent_id"]))).first():
            raise UserError("العون في الفريق", 409)
        vals.update(role="member", status="inside", away_why=None, at=env.now)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "join", f"التحق بالفريق · {env.display('hr.agent', rec['agent_id'])} ({team['label']})")

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("العون يتغير بأزراره", 409)

    @action("خروج مؤقت", states=None, when={"status": ["inside"]}, params=[
        {"name": "why", "string": "السبب", "kind": "selection", "options": AWAY, "required": True}])
    def go_away(cls, env, rec, why):
        if rec["role"] == "leader":
            raise UserError("رئيس الفريق لا يغادر فريقه", 400)
        if why not in dict(AWAY):
            raise UserError("سبب غير معروف", 400)
        env.write(cls._name, rec["id"], {"status": "away", "away_why": why, "at": env.now}, hooks=False)
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "away", f"خروج مؤقت · {env.display('hr.agent', rec['agent_id'])} ({team['label']}) · "
                               f"{dict(AWAY)[why]} · لا يُحسب في التفقّد حتى يعود")

    @action("عاد إلى المنطقة", when={"status": ["away"]})
    def come_back(cls, env, rec):
        gone = (env.now - rec["at"]).total_seconds()
        env.write(cls._name, rec["id"], {"status": "inside", "away_why": None, "at": env.now}, hooks=False)
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "back", f"عاد إلى المنطقة · {env.display('hr.agent', rec['agent_id'])} · غاب {_mmss(gone)} "
                               f"({dict(AWAY).get(rec['away_why'], '')})")


# ---------------------------------------------------------------- missing resources
class Missing(Model):
    _name = "par.missing"
    _description = "مورد مفقود"
    _rec_name = "resource"
    _order = "reported_at desc, id desc"
    _workflow = "state"
    _delete = "nobody"
    roll_call_id = Many2one("par.roll_call", "الفريق", required=True)
    resource = Selection(RESOURCES, "المورد", required=True)
    agent_id = Many2one("hr.agent", "كان مع", required=True)
    place = Char("آخر موقع")
    state = Selection([("open", "مفقود"), ("replacement", "أُرسل بديل"), ("recovered", "استُرجع")], "الحالة",
                      transitions={"open": [], "replacement": [], "recovered": []}, default="open")
    reported_at = Datetime("أُبلغ", readonly=True)
    replacement_at = Datetime("البديل", readonly=True, list=False)
    recovered_at = Datetime("الاسترجاع", readonly=True, list=False)
    incident_id = Many2one("opscentres.incident", "الحادث", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    unit_governorate_id = Many2one("base.governorate", "ولاية الوحدة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _gov_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        team = env.get("par.roll_call", vals.get("roll_call_id"), scoped=True)
        if team is None:
            raise UserError("الفريق غير موجود", 404)
        _inside(team)
        line = env.table("par.roll_line")
        if not env.c.execute(sa.select(line.c.id).where((line.c.roll_call_id == team["id"])
                                                        & (line.c.agent_id == vals.get("agent_id")))).first():
            raise UserError("العون ليس من الفريق", 400)
        vals.update(state="open", reported_at=env.now, incident_id=team["incident_id"],
                    governorate_id=team["governorate_id"], unit_governorate_id=team["unit_governorate_id"],
                    place=" ".join((vals.get("place") or "").split()) or None)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "missing", f"مورد مفقود · {dict(RESOURCES)[rec['resource']]} · كان مع "
                                  f"{env.display('hr.agent', rec['agent_id'])} ({team['label']})"
                                  + (f" · آخر موقع: {rec['place']}" if rec.get("place") else ""), {"missing_id": rec["id"]})
        refresh(env, team["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        if set(vals) - {"place"}:
            raise UserError("البلاغ يتغير بأزراره", 409)
        return vals

    @action("أُرسل بديل", states=["open"])
    def replacement(cls, env, rec):
        env.write(cls._name, rec["id"], {"replacement_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "replacement", check=False)
        log(env, env.get("par.roll_call", rec["roll_call_id"]), "replacement", f"أُرسل بديل · {dict(RESOURCES)[rec['resource']]}")

    @action("استُرجع المورد", states=["open", "replacement"])
    def recovered(cls, env, rec):
        env.write(cls._name, rec["id"], {"recovered_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "recovered", check=False)
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "recovered", f"استُرجع المورد · {dict(RESOURCES)[rec['resource']]} · أُلغي البلاغ")
        refresh(env, team["id"])


# ---------------------------------------------------------------- the leader's word
class Sitrep(Model):
    _name = "par.sitrep"
    _description = "ردّ خبر"
    _rec_name = "situation"
    _order = "id desc"
    _delete = "nobody"
    roll_call_id = Many2one("par.roll_call", "الفريق", required=True)
    situation = Selection(SITUATION, "الوضع", required=True)
    reinforcement = Boolean("طلب تعزيز")
    text = Text("التفاصيل")
    by = Char("من", readonly=True)
    incident_id = Many2one("opscentres.incident", "الحادث", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)
    unit_governorate_id = Many2one("base.governorate", "ولاية الوحدة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _gov_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        team = env.get("par.roll_call", vals.get("roll_call_id"), scoped=True)
        if team is None:
            raise UserError("الفريق غير موجود", 404)
        vals.update(by=env.user.name, incident_id=team["incident_id"], governorate_id=team["governorate_id"],
                    unit_governorate_id=team["unit_governorate_id"], text=(vals.get("text") or "").strip() or None)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        team = env.get("par.roll_call", rec["roll_call_id"])
        log(env, team, "sitrep", f"ردّ خبر من {team['label']} · {dict(SITUATION)[rec['situation']]}"
                                 + (" · طلب تعزيز" if rec.get("reinforcement") else "")
                                 + (f" · {rec['text']}" if rec.get("text") else ""))

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("ردّ الخبر لا يُعدَّل", 409)


# ---------------------------------------------------------------- the end of the check
class Closure(Model):
    _name = "par.closure"
    _description = "نهاية التفقد"
    _rec_name = "incident_id"
    _order = "closed_at desc"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    closed_at = Datetime("انتهى", readonly=True)
    closed_by = Char("أنهاه", readonly=True)
    automatic = Boolean("بغلق الحادث", readonly=True)
    summary = Json("الحصيلة", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        inc = env.get("opscentres.incident", vals.get("incident_id"), scoped=True)
        if inc is None:
            raise UserError("الحادث غير موجود", 404)
        if closure_of(env, inc["id"]):
            raise UserError("انتهى تفقد هذا الحادث", 409)
        t = env.table("par.roll_call")
        teams = env.c.execute(sa.select(t.c.id, t.c.out_at).where(t.c.incident_id == inc["id"])).fetchall()
        automatic = bool(vals.get("automatic")) and env.user.id is None
        if not automatic:
            if not teams:
                raise UserError("لا فريق دخل منطقة الخطر في هذا الحادث", 409)
            if any(r.out_at is None for r in teams):
                raise UserError("فرق ما تزال داخل المنطقة", 409)
            m = env.table("par.missing")
            if env.c.execute(sa.select(m.c.id).where((m.c.incident_id == inc["id"]) & (m.c.state != "recovered"))).first():
                raise UserError("مورد مفقود لم يُسترجع", 409)
        return {"incident_id": inc["id"], "closed_at": env.now, "closed_by": None if automatic else env.user.name,
                "automatic": automatic, "summary": _summary(env, inc["id"], [r.id for r in teams]),
                "governorate_id": inc.get("governorate_id")}

    @classmethod
    def after_create(cls, env, rec):
        t = env.table("par.roll_call")
        for r in env.c.execute(sa.select(t.c.id).where((t.c.incident_id == rec["incident_id"]) & t.c.out_at.is_(None))).fetchall():
            env.write("par.roll_call", r.id, {"out_at": env.now, "watch": "out", "due_at": None}, hooks=False)
        s = rec["summary"]
        env.post("opscentres.incident", rec["incident_id"], "par",
                 f"انتهى التفقّد · {s['teams']} فرق · {s['agents']} عونا · {s['sitreps']} ردّ خبر · {s['missing']} مورد مفقود"
                 + (" · بغلق الحادث" if rec.get("automatic") else ""), {"closure_id": rec["id"]})

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("نهاية التفقد لا تُعدَّل", 409)


def closure_of(env, incident_id):
    t = env.table("par.closure")
    return env.c.execute(sa.select(t.c.id).where(t.c.incident_id == incident_id)).first() is not None


def _summary(env, incident_id, team_ids):
    line, sit, m = env.table("par.roll_line"), env.table("par.sitrep"), env.table("par.missing")
    count = lambda t, cond: env.c.execute(sa.select(sa.func.count()).select_from(t).where(cond)).scalar() or 0
    return {"teams": len(team_ids), "agents": count(line, line.c.roll_call_id.in_(team_ids)) if team_ids else 0,
            "sitreps": count(sit, sit.c.incident_id == incident_id), "missing": count(m, m.c.incident_id == incident_id)}


def incident_moved(env, rec, old, new, note):
    """The incident was closed: the check ends by itself, archived with it."""
    if new != "closed" or closure_of(env, rec["id"]):
        return
    t = env.table("par.roll_call")
    if not env.c.execute(sa.select(t.c.id).where(t.c.incident_id == rec["id"])).first():
        return
    from ehimaya.env import Env
    sysenv = Env(env.P, env.c, now=env.now)  # the platform itself closes it
    sysenv.create("par.closure", {"incident_id": rec["id"], "automatic": True})
