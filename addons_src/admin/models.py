"""اللوحة الأم لمدير النظام: إعلانات المدير إلى المستخدمين بإقرار قراءتها، ومراجعة الحسابات الدورية.

The depth of the administrator's mother panel of e-Himaya (the announcements and the account administration of
services/api/app/modules/access, features and audit; phase 9 §6, the four-eyes rules), rebuilt as an independent system;
the store, the reveal of the platform, the users and the journal stay in the platform itself:

* An announcement from the system administrator: to everyone, to the central room, to a regional room, or to the users
  of one system; shown between its start and its end; drafted, published, archived (by itself after its end). One that
  asks for it is acknowledged by each user once (who and when); the administrator sees how many did.
* The periodic review of the accounts: the administrator opens a review, which takes a picture of every account (its
  room, its systems, whether it administers); each line is kept or revoked with a reason; a revoked account is disabled
  at once in the platform and written in its journal; never the administrator's own account, never the last active
  administrator; the review closes when every line is decided.
"""

import json

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
YES_NO = [("yes", "نعم"), ("no", "لا")]
AUDIENCES = [("all", "الجميع"), ("central", "الغرفة المركزية"), ("room", "غرفة جهوية"), ("system", "مستخدمو منظومة")]


# ---------------------------------------------------------------- pure rules
def reaches(audience, room_code, app_key, user):
    """Whether an announcement reaches a user (``user``: room, apps list, is_admin)."""
    if user["is_admin"]:
        return True
    if audience == "all":
        return True
    if audience == "central":
        return (user["room"] or CENTRAL) == CENTRAL
    if audience == "room":
        return user["room"] == room_code
    return app_key in (user["apps"] or [])


def in_window(starts, ends, now):
    return (starts is None or starts <= now) and (ends is None or now < ends)


def can_revoke(target, actor_login, active_admins):
    """None when the account may be disabled, else the refusal."""
    if target["login"] == actor_login:
        return "لا يراجع المدير حسابه"
    if target["is_admin"] and active_admins <= 1:
        return "آخر مدير نشط لا يُعطَّل"
    return None


def _admin(env):
    if not env.user.is_admin:
        raise UserError("لمدير النظام وحده", 403)


def _apps(env):
    try:
        return json.loads(getattr(env.user, "apps", None) or "[]")
    except ValueError:
        return []


def _gov_code(env, gid):
    g = env.get("base.governorate", gid) if gid else None
    return g["code"] if g else None


# ---------------------------------------------------------------- announcements
class Notice(Model):
    _name = "admin.notice"
    _description = "إعلان"
    _rec_name = "title"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    title = Char("العنوان", required=True)
    body = Text("النص", required=True)
    audience = Selection(AUDIENCES, "الموجه إليهم", required=True, default="all")
    governorate_id = Many2one("base.governorate", "الغرفة الجهوية", list=False)
    app_key = Char("المنظومة", list=False, help="مفتاح المنظومة (مثلا opscentres)")
    starts_at = Datetime("يبدأ")
    ends_at = Datetime("ينتهي")
    ack_required = Selection(YES_NO, "يطلب إقرار القراءة", default="no")
    status = Selection([("draft", "مسودة"), ("published", "منشور"), ("archived", "مؤرشف")], "الحالة", readonly=True,
                       transitions={k: [] for k in ("draft", "published", "archived")}, default="draft")
    acks = Integer("أقرّوا", readonly=True)
    published_by = Char("نشره", readonly=True, list=False)
    published_at = Datetime("وقت النشر", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if env.user.is_admin:
            return None
        room = getattr(env.user, "room", None) or CENTRAL
        g = env.table("base.governorate")
        aud = [t.c.audience == "all", sa.and_(t.c.audience == "system", t.c.app_key.in_(_apps(env) or ["-"]))]
        if room == CENTRAL:
            aud.append(t.c.audience == "central")
        else:
            aud.append(sa.and_(t.c.audience == "room", t.c.governorate_id.in_(sa.select(g.c.id).where(g.c.code == room))))
        return sa.and_(t.c.status == "published", sa.or_(t.c.starts_at.is_(None), t.c.starts_at <= env.now),
                       sa.or_(t.c.ends_at.is_(None), t.c.ends_at > env.now), sa.or_(*aud))

    @classmethod
    def _check(cls, env, m):
        if m.get("audience") == "room" and not m.get("governorate_id"):
            raise UserError("الغرفة الجهوية مطلوبة", 400)
        if m.get("audience") == "system":
            if not m.get("app_key") or m["app_key"] not in env.P.manifests:
                raise UserError("منظومة منصبة مطلوبة", 400)
        else:
            m["app_key"] = None
        if m.get("audience") != "room":
            m["governorate_id"] = None
        s, e = m.get("starts_at"), m.get("ends_at")
        if s and e and str(e) <= str(s):
            raise UserError("النهاية بعد البداية", 400)
        return m

    @classmethod
    def on_create(cls, env, vals):
        _admin(env)
        vals = cls._check(env, vals)
        vals.update(status="draft", acks=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _admin(env)
        if rec["status"] == "archived":
            raise UserError("إعلان مؤرشف", 409)
        if rec["status"] == "published" and set(vals) & {"audience", "governorate_id", "app_key", "ack_required"}:
            raise UserError("نُشر: لا يتغير جمهوره (أرشفه وانشر غيره)", 409)
        m = cls._check(env, {**rec, **vals})
        return {k: m[k] for k in vals}

    @action("النشر", states=["draft"], admin=True)
    def publish(cls, env, rec):
        env.write(cls._name, rec["id"], {"published_by": env.user.name, "published_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "published", None, check=False)

    @action("الأرشفة", states=["draft", "published"], admin=True)
    def archive(cls, env, rec):
        env.set_state(cls._name, rec["id"], "archived", None, check=False)

    @action("قرأته", states=["published"], when={"ack_required": ["yes"]})
    def acknowledge(cls, env, rec):
        if env.user.is_admin:
            raise UserError("يقرّ به المستخدمون", 409)
        a = env.table("admin.ack")
        if env.c.execute(sa.select(a.c.id).where((a.c.notice_id == rec["id"]) & (a.c.login == env.user.login))).first():
            raise UserError("أقررت به من قبل", 409)
        env.create("admin.ack", {"_system": True, "notice_id": rec["id"], "login": env.user.login, "name": env.user.name, "at": env.now})
        n = env.c.execute(sa.select(sa.func.count()).select_from(a).where(a.c.notice_id == rec["id"])).scalar()
        env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(acks=n))


class Ack(Model):
    _name = "admin.ack"
    _description = "إقرار قراءة"
    _rec_name = "name"
    _order = "at desc, id desc"
    _delete = "nobody"
    notice_id = Many2one("admin.notice", "الإعلان", readonly=True)
    login = Char("الحساب", readonly=True)
    name = Char("الاسم", readonly=True)
    at = Datetime("الوقت", readonly=True)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        return None if env.user.is_admin else t.c.login == env.user.login

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُسجَّل بزر «قرأته»", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("لا يُعدَّل", 409)


# ---------------------------------------------------------------- account reviews
class Review(Model):
    _name = "admin.review"
    _description = "مراجعة الحسابات"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    name = Char("المراجعة", required=True)
    status = Selection([("open", "مفتوحة"), ("closed", "مغلقة")], "الحالة", readonly=True,
                       transitions={"open": [], "closed": []}, default="open")
    lines = Integer("الحسابات", readonly=True)
    revoked = Integer("عُطّلت", readonly=True)
    pending = Integer("لم يُقرَّر", readonly=True)
    started_by = Char("فتحها", readonly=True, list=False)
    closed_at = Datetime("وقت الغلق", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if env.user.is_admin else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        _admin(env)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where(t.c.status == "open")).first():
            raise UserError("مراجعة مفتوحة من قبل: أغلقها أولا", 409)
        vals.update(status="open", lines=0, revoked=0, pending=0, started_by=env.user.name)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        u = env.P.ir_user
        n = 0
        for r in env.c.execute(sa.select(u).where(u.c.active.is_(True)).order_by(u.c.id)).fetchall():
            env.create("admin.review_line", {"_system": True, "review_id": rec["id"], "user_id": r.id, "login": r.login, "user_name": r.name,
                                             "room": r.room or CENTRAL, "apps": "، ".join(json.loads(r.apps or "[]")) or "—",
                                             "is_admin": "yes" if r.is_admin else "no", "decision": "pending"})
            n += 1
        env.c.execute(sa.update(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]).values(lines=n, pending=n))

    @classmethod
    def on_write(cls, env, rec, vals):
        _admin(env)
        if rec["status"] == "closed":
            raise UserError("مراجعة مغلقة", 409)
        return {k: v for k, v in vals.items() if k == "name"}

    @action("غلق المراجعة", states=["open"], admin=True)
    def close(cls, env, rec):
        if rec["pending"]:
            raise UserError(f"لم يُقرَّر في {rec['pending']} حسابا", 409)
        env.write(cls._name, rec["id"], {"closed_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "closed", f"{rec['revoked']} عُطّلت من {rec['lines']}", check=False)


def _count(env, rid):
    t = env.table("admin.review_line")
    c = {k: env.c.execute(sa.select(sa.func.count()).select_from(t).where((t.c.review_id == rid) & (t.c.decision == k))).scalar()
         for k in ("pending", "revoke")}
    env.c.execute(sa.update(env.table("admin.review")).where(env.table("admin.review").c.id == rid)
                  .values(pending=c["pending"], revoked=c["revoke"]))


class ReviewLine(Model):
    _name = "admin.review_line"
    _description = "حساب في المراجعة"
    _rec_name = "login"
    _order = "review_id desc, id"
    _workflow = "decision"
    _delete = "nobody"
    review_id = Many2one("admin.review", "المراجعة", readonly=True)
    user_id = Integer("رقم الحساب", readonly=True, list=False)
    login = Char("الحساب", readonly=True)
    user_name = Char("الاسم", readonly=True)
    room = Char("الغرفة", readonly=True)
    apps = Char("المنظومات", readonly=True)
    is_admin = Selection(YES_NO, "مدير", readonly=True)
    decision = Selection([("pending", "لم يُقرَّر"), ("keep", "يبقى"), ("revoke", "عُطّل")], "القرار", readonly=True,
                         transitions={"pending": [], "keep": [], "revoke": []}, default="pending")
    note = Char("السبب", readonly=True)
    decided_by = Char("قرّره", readonly=True, list=False)
    decided_at = Datetime("وقت القرار", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if env.user.is_admin else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("تُبنى مع المراجعة", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("بزرّي «يبقى» و«تعطيل»", 409)

    def _open(cls, env, rec):
        if env.get("admin.review", rec["review_id"])["status"] != "open":
            raise UserError("مراجعة مغلقة", 409)

    @action("يبقى", states=["pending"], admin=True)
    def keep(cls, env, rec):
        cls._open(cls, env, rec)
        env.write(cls._name, rec["id"], {"decided_by": env.user.name, "decided_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "keep", None, check=False)
        _count(env, rec["review_id"])

    @action("تعطيل الحساب", states=["pending"], admin=True, danger=True,
            params=[{"name": "note", "string": "السبب", "kind": "text", "required": True}])
    def revoke(cls, env, rec, note):
        cls._open(cls, env, rec)
        u = env.P.ir_user
        target = env.c.execute(sa.select(u).where(u.c.id == rec["user_id"])).first()
        if target is None:
            raise UserError("الحساب غير موجود", 404)
        admins = env.c.execute(sa.select(sa.func.count()).select_from(u).where(u.c.active.is_(True) & u.c.is_admin.is_(True))).scalar()
        err = can_revoke(dict(target._mapping), env.user.login, admins)
        if err:
            raise UserError(err, 409)
        env.c.execute(sa.update(u).where(u.c.id == target.id).values(active=False))
        env.c.execute(sa.delete(env.P.ir_session).where(env.P.ir_session.c.user_id == target.id))
        env.P.log(env.c, "account_disabled", "admin", None, None, env.user.login,
                  json.dumps({"login": target.login, "review_id": rec["review_id"], "reason": note}, ensure_ascii=False))
        env.write(cls._name, rec["id"], {"note": note, "decided_by": env.user.name, "decided_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "revoke", note, check=False)
        _count(env, rec["review_id"])


def tick(env):
    """Every day: the announcements past their end archived."""
    t = env.table("admin.notice")
    n = 0
    for r in env.c.execute(sa.select(t.c.id).where((t.c.status == "published") & (t.c.ends_at <= env.now))).fetchall():
        env.set_state("admin.notice", r.id, "archived", "انتهى وقته", check=False)
        n += 1
    return {"archived": n}
