"""التحليل والمعرفة: الذاكرة الوطنية للأحداث بمراجعة شخص ثانٍ ونسخها، ومكتبة الإجراءات والمراجع.

The depth of the e-Himaya knowledge module (services/api/app/modules/knowledge: memory, domain; FR-C-22, the national
memory, phase 8), rebuilt as an independent system:

* A memory entry is the after-action record of an event: its kind, its dates, its governorate (none: national), the
  incident it comes from, and five sections (summary, strengths, weaknesses, lessons, recommendations) with its sources.
  Started from an incident, it is prefilled with the facts only (times, resources, timeline, no personal data).
* The review: draft -> in review -> published by a second person (never the author nor the last editor), or sent back
  with a note; archived with a note, restored as a draft. Every save and every move is a version with what changed.
* The readers read the published copy (an edit of a published entry does not hide it, until the new version is
  published), by its access: every room, the central room and the governorate's room, or the central room only.
* The writers: the central room any entry, a regional room the entries of its governorate. A draft never published
  may be deleted by its author.
* The library keeps the procedures and references (every room or the central room), archived and restored.
"""

import datetime as dt
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
EVENTS = [("fire", "حريق"), ("forest_fire", "حريق غابات"), ("flood", "فيضان"), ("storm", "عاصفة"), ("earthquake", "زلزال"),
          ("landslide", "انزلاق أرضي"), ("traffic_accident", "حادث مرور"), ("chemical", "حادث كيميائي"), ("collapse", "انهيار بناية"),
          ("drowning", "غرق"), ("mass_gathering", "تظاهرة كبرى"), ("exercise", "تمرين"), ("other", "أخرى")]
INCIDENT_EVENT = {"fire": "fire", "flood": "flood", "traffic_accident": "traffic_accident", "chemical_leak": "chemical", "landslide": "landslide",
                  "drowning": "drowning"}
ACCESS = [("all", "كل الغرف"), ("governorate", "المركزية وغرفة الولاية"), ("central", "الغرفة المركزية وحدها")]
SECTIONS = ("summary", "strengths", "weaknesses", "lessons", "recommendations")
CONTENT = ("title", "event_type", "incident_id", "governorate_id", "started_at", "ended_at", *SECTIONS, "sources", "access")
CHANGES = [("created", "إنشاء"), ("edited", "تعديل"), ("in_review", "إرسال للمراجعة"), ("published", "نشر"),
           ("changes_requested", "طلب تعديلات"), ("archived", "أرشفة"), ("restored", "استرجاع")]


# ================================================================ pure rules
def sources_ok(text):
    """One source a line: «title | https://...» or a title alone. Returns the error in words, or None."""
    for line in (text or "").splitlines():
        if not line.strip():
            continue
        title, _, url = line.partition("|")
        if not title.strip():
            return "كل مصدر بعنوانه"
        if url.strip() and not re.fullmatch(r"https://\S+", url.strip()):
            return "رابط المصدر يبدأ بـ https://"
    return None


def changed(old, new, labels):
    """The fields that changed, by their labels («العنوان، الدروس»)."""
    return "، ".join(labels[k] for k in CONTENT if k in new and (old.get(k) or None) != (new.get(k) or None))


def duration(a, b):
    if not a or not b:
        return None
    m = int((b - a).total_seconds() // 60)
    return f"{m // 60} س {m % 60} د" if m >= 60 else f"{m} د"


# ================================================================ helpers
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


def covers(env, gov_id):
    """A room writes an entry only when its governorate is the room's (the central room: any)."""
    return is_central(env) or (gov_id is not None and gov_id == my_gov(env))


def _uid(env):
    return env.user.id if env.user.id is not None else 0


def _dt(v):
    if isinstance(v, str) and v:
        v = dt.datetime.fromisoformat(v)
        if v.tzinfo is not None:
            v = v.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return v or None


# ================================================================ the national memory
class Entry(Model):
    _name = "knowledge.entry"
    _description = "حدث في الذاكرة الوطنية"
    _rec_name = "title"
    _order = "started_at desc, id desc"
    _workflow = "status"
    _delete = "nobody"
    title = Char("العنوان", required=True)
    event_type = Selection(EVENTS, "نوع الحدث", required=True)
    incident_id = Many2one("opscentres.incident", "الحادث", help="اختياري: يملأ الوقائع آليا عند الإنشاء")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: حدث وطني تكتبه الغرفة المركزية")
    started_at = Datetime("البداية", required=True)
    ended_at = Datetime("النهاية", list=False)
    summary = Text("الخلاصة والوقائع")
    strengths = Text("نقاط القوة")
    weaknesses = Text("نقاط الضعف")
    lessons = Text("الدروس المستخلصة")
    recommendations = Text("التوصيات")
    sources = Text("المصادر", help="مصدر في كل سطر: العنوان | https://...")
    access = Selection(ACCESS, "من يقرؤه بعد النشر", default="all")
    status = Selection([("draft", "مسودة"), ("in_review", "في المراجعة"), ("published", "منشور"), ("archived", "مؤرشف")], "الحالة",
                       readonly=True, transitions={k: [] for k in ("draft", "in_review", "published", "archived")}, default="draft")
    version = Integer("النسخة", readonly=True)
    published_version = Integer("النسخة المنشورة", readonly=True)
    published_at = Datetime("النشر", readonly=True, list=False)
    author = Char("الكاتب", readonly=True)
    author_uid = Integer("رقم الكاتب", readonly=True, list=False)
    editor = Char("آخر من عدّل", readonly=True, list=False)
    editor_uid = Integer("رقم آخر من عدّل", readonly=True, list=False)
    reviews = Text("المراجعات", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.author_uid == _uid(env))

    @classmethod
    def _check(cls, m):
        a, b = _dt(m.get("started_at")), _dt(m.get("ended_at"))
        if a and b and b < a:
            raise UserError("النهاية بعد البداية", 400)
        err = sources_ok(m.get("sources"))
        if err:
            raise UserError(err, 400)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = vals.get("governorate_id") or my_gov(env)
        if not covers(env, vals.get("governorate_id")):
            raise UserError("حدث ولاية أخرى", 403)
        if vals.get("incident_id"):
            inc = env.get("opscentres.incident", vals["incident_id"], scoped=True)
            if inc is None:
                raise UserError("الحادث غير موجود", 404)
            if inc["status"] == "merged":
                raise UserError("حادث مدمج: اكتب الحدث على الحادث الذي أُدمج فيه", 409)
            prefill(env, inc, vals)
        cls._check(vals)
        vals.update(status="draft", version=1, published_version=None, author=env.user.name, author_uid=_uid(env), editor=env.user.name,
                    editor_uid=_uid(env), reviews=None)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        record(env, rec, "created", None, None)

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] not in ("draft", "published"):
            raise UserError("في المراجعة أو مؤرشف: لا يُعدَّل", 409)
        if not covers(env, rec["governorate_id"]) or ("governorate_id" in vals and not covers(env, vals["governorate_id"])):
            raise UserError("حدث ولاية أخرى", 403)
        if "incident_id" in vals and vals["incident_id"] != rec["incident_id"]:
            raise UserError("الحادث يُختار عند الإنشاء", 409)
        cls._check({**rec, **vals})
        what = changed(rec, vals, {k: cls._fields[k].string for k in CONTENT})
        if not what:
            return {}
        vals.update(version=rec["version"] + 1, editor=env.user.name, editor_uid=_uid(env))
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if rec["version"] != old["version"]:
            record(env, rec, "edited", None, changed(old, rec, {k: cls._fields[k].string for k in CONTENT}))

    @classmethod
    def _move(cls, env, rec, new, change, note=None, need_note=False):
        if not covers(env, rec["governorate_id"]):
            raise UserError("حدث ولاية أخرى", 403)
        if need_note and not (note or "").strip():
            raise UserError("الملاحظة مطلوبة", 400)
        env.write(cls._name, rec["id"], {"version": rec["version"] + 1}, hooks=False)
        env.set_state(cls._name, rec["id"], new, note, check=False)
        rec = env.get(cls._name, rec["id"])
        record(env, rec, change, note, None)
        return rec

    @classmethod
    def _self(cls, env, rec):
        return _uid(env) in (rec["author_uid"], rec["editor_uid"])

    @action("إرسال للمراجعة", states=["draft", "published"])
    def submit(cls, env, rec):
        for f in ("summary", "lessons"):
            if not (rec[f] or "").strip():
                raise UserError(f"{cls._fields[f].string} قبل المراجعة", 400)
        if rec["status"] == "published" and rec["version"] == rec["published_version"]:
            raise UserError("لا تغيير منذ النشر", 409)
        cls._move(env, rec, "in_review", "in_review")

    @action("نشر", states=["in_review"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def publish(cls, env, rec, note=None):
        if cls._self(env, rec):
            raise UserError("ينشره شخص ثانٍ: لا الكاتب ولا آخر من عدّل", 403)
        rec = cls._review(env, rec, "approved", note)
        rec = cls._move(env, rec, "published", "published", note)
        env.write(cls._name, rec["id"], {"published_version": rec["version"], "published_at": env.now}, hooks=False)
        publish_copy(env, env.get(cls._name, rec["id"]))

    @action("طلب تعديلات", states=["in_review"], params=[{"name": "note", "string": "ما يجب تعديله", "kind": "text", "required": True}])
    def request_changes(cls, env, rec, note):
        if cls._self(env, rec):
            raise UserError("يراجعه شخص ثانٍ", 403)
        rec = cls._review(env, rec, "changes_requested", note)
        cls._move(env, rec, "draft", "changes_requested", note, need_note=True)

    @action("أرشفة", states=["draft", "published"], danger=True, params=[{"name": "note", "string": "السبب", "kind": "text", "required": True}])
    def archive(cls, env, rec, note):
        cls._move(env, rec, "archived", "archived", note, need_note=True)
        m = env.table("knowledge.memory")
        env.c.execute(sa.delete(m).where(m.c.entry_id == rec["id"]))

    @action("استرجاع", states=["archived"])
    def restore(cls, env, rec):
        cls._move(env, rec, "draft", "restored")

    @action("حذف المسودة", states=["draft"], danger=True, confirm="تُحذف المسودة ونسخها نهائيا؟")
    def delete_draft(cls, env, rec):
        if rec["published_version"] is not None:
            raise UserError("نُشر مرة: يُؤرشف ولا يُحذف", 409)
        if not env.user.is_admin and rec["author_uid"] != _uid(env):
            raise UserError("يحذفها كاتبها", 403)
        v = env.table("knowledge.entry_version")
        env.c.execute(sa.delete(v).where(v.c.entry_id == rec["id"]))
        env.c.execute(sa.delete(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]))

    @classmethod
    def _review(cls, env, rec, decision, note):
        line = f"{env.user.name}: {'موافقة' if decision == 'approved' else 'طلب تعديلات'} على النسخة {rec['version']}" + (f" ({note})" if note else "")
        env.write(cls._name, rec["id"], {"reviews": "؛ ".join(x for x in (rec["reviews"], line) if x)}, hooks=False)
        return env.get(cls._name, rec["id"])


def record(env, rec, change, note, what):
    env.create("knowledge.entry_version", {"_system": True, "entry_id": rec["id"], "version": rec["version"], "status": rec["status"],
                                           "change": change, "note": note, "changed": what, "by": env.user.name})


def publish_copy(env, rec):
    """The readers' copy of the published version, replacing the previous one."""
    m = env.table("knowledge.memory")
    env.c.execute(sa.delete(m).where(m.c.entry_id == rec["id"]))
    env.create("knowledge.memory", {"_system": True, "entry_id": rec["id"], "version": rec["version"], "published_at": rec["published_at"],
                                    **{k: rec[k] for k in ("title", "event_type", "governorate_id", "started_at", "ended_at", *SECTIONS, "sources",
                                                           "access")}})


def prefill(env, inc, vals):
    """The facts of an incident, without personal data: the figures, the times after the opening, the resources, the
    timeline; the author completes the rest."""
    a = env.table("opscentres.assignment")
    rows = env.c.execute(sa.select(a.c.resource_kind, a.c.resource, a.c.status, a.c.ordered_at, a.c.on_scene_at, a.c.unit_id)
                         .where(a.c.incident_id == inc["id"]).order_by(a.c.ordered_at)).fetchall()
    units = {r.id: r.name for r in env.c.execute(sa.select(env.table("base.unit").c.id, env.table("base.unit").c.name))}
    first = min((r.ordered_at for r in rows if r.ordered_at), default=None)
    scene = min((r.on_scene_at for r in rows if r.on_scene_at), default=None)
    im = env.P.ir_message
    events = env.c.execute(sa.select(sa.func.count()).select_from(im).where((im.c.res_model == "opscentres.incident") & (im.c.res_id == inc["id"]))).scalar()
    def label(model, field, value):
        return dict(env.model(model)._fields[field].options).get(value, value) if value else None
    cls = label("opscentres.incident", "classification", inc.get("classification"))
    facts = [f"الحادث: {inc['name']}", f"الصنف: {label('opscentres.incident', 'category', inc['category'])}" + (f" / {cls}" if cls else ""),
             f"الخطورة: {inc['severity'] if inc.get('severity') is not None else '—'}", f"الفتح: {inc['opened_at']}",
             f"الإغلاق: {inc['closed_at'] or '—'}", f"الوسائل المكلّفة: {len(rows)}",
             f"أول تكليف بعد الفتح: {duration(inc['opened_at'], first) or '—'}", f"أول وصول بعد الفتح: {duration(inc['opened_at'], scene) or '—'}",
             f"الإغلاق بعد الفتح: {duration(inc['opened_at'], inc['closed_at']) or '—'}"]
    res = [f"{units.get(r.unit_id, '—')} · {r.resource or label('opscentres.assignment', 'resource_kind', r.resource_kind) or '—'} · {label('opscentres.assignment', 'status', r.status)}" for r in rows]
    vals.setdefault("title", inc["name"])
    vals.setdefault("event_type", INCIDENT_EVENT.get(inc["category"], "other"))
    vals["governorate_id"] = vals.get("governorate_id") or inc["governorate_id"]
    vals["started_at"] = vals.get("started_at") or inc["opened_at"]
    vals["ended_at"] = vals.get("ended_at") or inc["closed_at"]
    if not (vals.get("summary") or "").strip():
        vals["summary"] = "؛ ".join(facts + ([f"الوسائل: {' | '.join(res)}"] if res else []) + ([f"الخط الزمني: {events} حدثا"] if events else []))


class EntryVersion(Model):
    _name = "knowledge.entry_version"
    _description = "نسخة حدث"
    _rec_name = "change"
    _order = "entry_id desc, version desc, id desc"
    _delete = "nobody"
    entry_id = Many2one("knowledge.entry", "الحدث", readonly=True)
    version = Integer("النسخة", readonly=True)
    status = Selection([("draft", "مسودة"), ("in_review", "في المراجعة"), ("published", "منشور"), ("archived", "مؤرشف")], "الحالة", readonly=True)
    change = Selection(CHANGES, "التغيير", readonly=True)
    changed = Char("ما تغيّر", readonly=True)
    note = Char("الملاحظة", readonly=True)
    by = Char("بواسطة", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        e = env.table("knowledge.entry")
        return env.table(cls._name).c.entry_id.in_(sa.select(e.c.id).where(sa.or_(e.c.governorate_id == my_gov(env), e.c.author_uid == _uid(env))))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("النسخ تُكتب عند كل حفظ وكل انتقال", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("النسخة كما كانت", 409)


class Memory(Model):
    _name = "knowledge.memory"
    _description = "الذاكرة الوطنية (المنشور)"
    _rec_name = "title"
    _order = "started_at desc, id desc"
    _delete = "nobody"
    entry_id = Many2one("knowledge.entry", "الحدث", readonly=True, list=False)
    version = Integer("النسخة", readonly=True, list=False)
    title = Char("العنوان", readonly=True)
    event_type = Selection(EVENTS, "نوع الحدث", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    started_at = Datetime("البداية", readonly=True)
    ended_at = Datetime("النهاية", readonly=True, list=False)
    summary = Text("الخلاصة والوقائع", readonly=True)
    strengths = Text("نقاط القوة", readonly=True)
    weaknesses = Text("نقاط الضعف", readonly=True)
    lessons = Text("الدروس المستخلصة", readonly=True)
    recommendations = Text("التوصيات", readonly=True)
    sources = Text("المصادر", readonly=True)
    access = Selection(ACCESS, "يقرؤه", readonly=True, list=False)
    published_at = Datetime("النشر", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.access == "all", (t.c.access == "governorate") & (t.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُنشر الحدث من الذاكرة بزر «نشر»", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("المنشور كما نُشر: يُعدَّل الحدث ويُعاد نشره", 409)


# ================================================================ the library of procedures and references
class Article(Model):
    _name = "knowledge.article"
    _description = "إجراء أو مرجع"
    _rec_name = "title"
    _order = "category, title"
    _delete = "nobody"
    title = Char("العنوان", required=True)
    category = Char("الباب")
    body = Text("المحتوى")
    link = Char("رابط", list=False, help="https:// أو صفحة في المنظومة تبدأ بـ /")
    audience = Selection([("all", "كل الغرف"), ("central", "الغرفة المركزية")], "يقرؤه", default="all")
    active = Selection([("yes", "في المكتبة"), ("no", "مؤرشف")], "الحالة", default="yes", readonly=True)
    updated_by = Char("آخر من حدّثه", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return (t.c.audience == "all") & (t.c.active == "yes")

    @classmethod
    def _check(cls, env, m):
        if not is_central(env):
            raise UserError("المكتبة تحفظها الغرفة المركزية", 403)
        if m.get("link") and not re.fullmatch(r"(https://\S+|/\S*)", m["link"]):
            raise UserError("الرابط: https:// أو صفحة تبدأ بـ /", 400)

    @classmethod
    def on_create(cls, env, vals):
        cls._check(env, vals)
        vals.update(active="yes", updated_by=env.user.name)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._check(env, {**rec, **vals})
        if rec["active"] == "no":
            raise UserError("مؤرشف: أرجعه أولا", 409)
        vals["updated_by"] = env.user.name
        return vals

    @action("أرشفة", when={"active": ["yes"]}, danger=True)
    def archive(cls, env, rec):
        cls._check(env, rec)
        env.write(cls._name, rec["id"], {"active": "no"}, hooks=False)
        env.post(cls._name, rec["id"], "archive", "أُرشف: لا تراه الغرف")

    @action("إرجاع إلى المكتبة", when={"active": ["no"]})
    def restore(cls, env, rec):
        cls._check(env, rec)
        env.write(cls._name, rec["id"], {"active": "yes"}, hooks=False)
        env.post(cls._name, rec["id"], "restore", "أُرجع كما كان")



# ================================================================ the queue of events (platform 1.12.0)
def incident_closed(env, event):
    """Every closed incident goes by (``[[subscribe]] opscentres.incident.state``): one closed at severity 4 or more, or
    under central command, opens a draft in the national memory, prefilled with its facts, so its lessons get written.
    Once per incident; a moment after the closing, never in its way."""
    if (event.get("payload") or {}).get("to") != "closed":
        return
    inc = env.get("opscentres.incident", event["res_id"])
    if not inc or inc["status"] != "closed" or not ((inc.get("severity") or 0) >= 4 or inc.get("command_level") == "central"):
        return
    e = env.table("knowledge.entry")
    if env.c.execute(sa.select(e.c.id).where(e.c.incident_id == inc["id"])).first():
        return
    env.create("knowledge.entry", {"title": f"دروس الحادث: {inc['name']}"[:250],
                                   "event_type": INCIDENT_EVENT.get(inc["category"], "other"), "incident_id": inc["id"]})
