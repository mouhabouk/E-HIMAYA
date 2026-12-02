"""الجهات المشاركة والمتداخلة: دليل الجهات ومسؤوليها، إعلام الجهات بالحوادث بالهاتف وتتبع المكالمات، واتفاقيات الربط
الآلي ورسائلها الموقّعة.

The depth of the e-Himaya liaison module (services/api/app/modules/liaison: service, exchange, links; OS20 and OS20-1)
and the responders of decision support (FR-C-13), rebuilt as an independent system:

* The contact system: the partner bodies (SAMU, police, national guard, STEG, SONEDE, forests, ANPE, ...) of a
  governorate or national, with their officials in calling order (phones encrypted). A body is kept by its room: the
  regional room of its governorate, the central room for a national one. Archived, never deleted; restored as it was.
* Informing the bodies of an incident: the rules of the existing system suggest the bodies by the incident's category
  and classification, matched with the body of the incident's governorate, else the national one, else shown missing
  with its public number. The room confirms a suggestion or adds a body; the names are copied, so the history reads the
  same later. Each call is recorded: its result, what was asked and promised, the expected arrival, a follow-up reminder.
* The automatic link: a body whose agreement is signed gets a channel (notify, two way, or a trial with a simulated
  partner [SIM]). Sharing an incident is the agent's decision: only the fields the agreement's profile allows (the kind,
  the place and the time always; the reporter only with a written reason), signed HMAC-SHA256 with the body's key. A
  share the body has not acknowledged after the agreement's attempts asks the room to call it.
"""

import datetime as dt
import hashlib
import hmac
import json
import re
import secrets

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Datetime, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
KINDS = [("samu", "الإسعاف الطبي الاستعجالي"), ("police", "الأمن الوطني"), ("garde_nationale", "الحرس الوطني"),
         ("steg", "الشركة التونسية للكهرباء والغاز"), ("sonede", "الشركة الوطنية لاستغلال وتوزيع المياه"),
         ("forests", "الإدارة العامة للغابات"), ("anpe", "الوكالة الوطنية لحماية المحيط"), ("inm", "المعهد الوطني للرصد الجوي"),
         ("poison_center", "المركز الطبي للمساعدة الاستعجالية (مقاومة التسمم)"), ("municipality", "البلدية"),
         ("equipment", "الإدارة الجهوية للتجهيز"), ("army", "الجيش الوطني"), ("health", "الصحة"), ("ngo", "جمعية"), ("other", "أخرى")]
PUBLIC_PHONES = {"samu": "190", "police": "197", "garde_nationale": "193"}
# the existing system's rules (decision/domain.py AGENCY_RULES and the classification additions)
RULES = {
    "fire": [("police", "تأمين الطوق وتنظيم المرور"), ("steg", "قطع الغاز والكهرباء عن المباني المتضررة")],
    "flood": [("garde_nationale", "غلق المعابر والطرقات المغمورة"), ("steg", "قطع الكهرباء عن الأحياء المغمورة"),
              ("inm", "تطور الأمطار والتحذيرات"), ("sonede", "سلامة ماء الشرب"), ("municipality", "مراكز الإيواء المؤقت")],
    "traffic_accident": [("garde_nationale", "تأمين الطريق والمعاينات"), ("police", "تأمين الطريق داخل المدن")],
    "drowning": [("garde_nationale", "الحرس البحري والبحث في الماء")],
    "landslide": [("garde_nationale", "غلق الطرقات المهددة"), ("equipment", "الخبرة الجيوتقنية وحالة الطرقات"),
                  ("steg", "قطع الغاز والكهرباء"), ("sonede", "فحص قنوات الماء")],
    "chemical_leak": [("police", "الأطواق والإخلاء"), ("anpe", "التلوث البيئي"), ("poison_center", "التكفل بالمتسممين"),
                      ("samu", "التكفل الطبي بعد إزالة التلوث")],
    "medical": [("samu", "التكفل الطبي")],
    "sos": [("police", "تحديد الوضعية وتأمينها")],
    "other": [],
}
CLASS_RULES = {
    "forest_fire": [("forests", "مصالح الغابات وحراسها"), ("garde_nationale", "غلق الطرقات والإخلاء في الأرياف")],
    "gas_leak": [("steg", "قطع غاز الشبكة")],
    "building_collapse": [("equipment", "تقييم الهيكل والتدعيم"), ("municipality", "إيواء المتضررين")],
    "chemical_road_accident": [("anpe", "التلوث البيئي")],
}
RESULTS = [("reached", "تم الاتصال"), ("no_answer", "لا جواب"), ("busy", "مشغول"), ("wrong_number", "رقم خاطئ")]
CHANNELS = [("phone", "الهاتف وحده"), ("notify", "إعلام وإقرار"), ("two_way", "ربط في الاتجاهين"), ("trial", "تجربة مع شريك محاكى [SIM]")]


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


def _keeps(env, gov_id):
    """The room that keeps a body: the central room the national ones, a regional room those of its governorate."""
    if env.user.is_admin:
        return
    if gov_id is None and not is_central(env):
        raise UserError("جهة وطنية: تحفظها الغرفة المركزية", 403)
    if gov_id is not None and my_room(env) != CENTRAL and gov_id != my_gov(env):
        raise UserError("جهة ولاية أخرى", 403)


def _phone(v, name="الهاتف"):
    if v in (None, ""):
        return None
    v = re.sub(r"[\s.-]", "", str(v))
    if not re.fullmatch(r"\+?[0-9]{3,15}", v):
        raise UserError(f"{name}: أرقام فقط", 400)
    return v


# ================================================================ pure functions
def suggested_kinds(category, classification):
    """The bodies the rules call for an incident, in order, each once with its reasons."""
    out = {}
    for kind, why in RULES.get(category, []) + CLASS_RULES.get(classification or "", []):
        out.setdefault(kind, [])
        if why not in out[kind]:
            out[kind].append(why)
    return out


def sign(key_hex, timestamp, body):
    return hmac.new(bytes.fromhex(key_hex), f"{timestamp}.{body}".encode(), hashlib.sha256).hexdigest()


def payload(incident, profile, reason=None):
    """What the body receives: the kind, the place and the time always; the reporter only with a written reason."""
    data = {"id": incident["id"], "category": incident["category"], "classification": incident.get("classification"),
            "lat": incident.get("lat"), "lon": incident.get("lon"), "address": incident.get("address"),
            "opened_at": str(incident.get("opened_at") or "")}
    if profile.get("severity"):
        data["severity"] = incident.get("severity")
    if profile.get("reporter"):
        if not (reason or "").strip():
            raise UserError("بيانات المبلّغ لا تُرسل دون سبب مكتوب", 400)
        data["reporter_reason"] = reason.strip()
    return data


# ================================================================ the contact system
class Agency(Model):
    _name = "partners.agency"
    _description = "جهة"
    _rec_name = "name"
    _order = "governorate_id, kind, name"
    _delete = "nobody"
    name = Char("الجهة", required=True)
    kind = Selection(KINDS, "الصنف", default="other")
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغ: جهة وطنية تحفظها الغرفة المركزية")
    phone = Char("الهاتف")
    email = Char("البريد", list=False)
    active = Selection([("yes", "في الدليل"), ("no", "مؤرشفة")], "الحالة", default="yes", readonly=True)
    officials_count = Integer("المسؤولون", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env) and vals.get("governorate_id") in (None, ""):
            vals["governorate_id"] = my_gov(env)
        _keeps(env, vals.get("governorate_id"))
        vals["phone"] = _phone(vals.get("phone"))
        if vals.get("email") and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", vals["email"]):
            raise UserError("البريد غير صحيح", 400)
        vals.update(active="yes", officials_count=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _keeps(env, rec["governorate_id"])
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"]:
            _keeps(env, vals["governorate_id"])
        if rec["active"] == "no":
            raise UserError("جهة مؤرشفة: أرجعها أولا", 409)
        if "phone" in vals:
            vals["phone"] = _phone(vals["phone"])
        return vals

    @action("أرشفة", when={"active": ["yes"]}, danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def archive(cls, env, rec, reason):
        _keeps(env, rec["governorate_id"])
        if rec["active"] != "yes":
            raise UserError("الجهة مؤرشفة من قبل", 409)
        env.write(cls._name, rec["id"], {"active": "no"}, hooks=False)
        env.post(cls._name, rec["id"], "archive", f"أُرشفت: {reason}")

    @action("إرجاع إلى الدليل", when={"active": ["no"]})
    def restore(cls, env, rec):
        _keeps(env, rec["governorate_id"])
        if rec["active"] != "no":
            raise UserError("الجهة في الدليل", 409)
        env.write(cls._name, rec["id"], {"active": "yes"}, hooks=False)
        env.post(cls._name, rec["id"], "restore", "أُرجعت إلى الدليل بمسؤوليها وتاريخها")


class Official(Model):
    _name = "partners.official"
    _description = "مسؤول جهة"
    _rec_name = "name"
    _order = "agency_id, sequence, id"
    _delete = "nobody"
    agency_id = Many2one("partners.agency", "الجهة", required=True)
    name = Char("الاسم", required=True)
    role = Char("الصفة")
    phone = Char("الهاتف", encrypted=True, search=False)
    sequence = Integer("ترتيب الاتصال", default=1)
    active = Selection([("yes", "نشط"), ("no", "مؤرشف")], "الحالة", default="yes")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def on_create(cls, env, vals):
        ag = env.get("partners.agency", vals.get("agency_id"), scoped=True)
        if ag is None:
            raise UserError("الجهة غير موجودة", 404)
        _keeps(env, ag["governorate_id"])
        if ag["active"] != "yes":
            raise UserError("جهة مؤرشفة", 409)
        vals.update(phone=_phone(vals.get("phone")), governorate_id=ag["governorate_id"])
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _keeps(env, rec["governorate_id"])
        if vals.get("agency_id", rec["agency_id"]) != rec["agency_id"]:
            raise UserError("المسؤول لا ينتقل إلى جهة أخرى", 409)
        if vals.get("active") == "yes" and env.get("partners.agency", rec["agency_id"])["active"] != "yes":
            raise UserError("الجهة مؤرشفة: أرجعها أولا", 409)
        if "phone" in vals:
            vals["phone"] = _phone(vals["phone"])
        return vals

    @classmethod
    def after_create(cls, env, rec):
        _officials(env, rec["agency_id"])

    @classmethod
    def after_write(cls, env, rec, old):
        _officials(env, rec["agency_id"])


def _officials(env, aid):
    o = env.table("partners.official")
    n = env.c.execute(sa.select(sa.func.count()).select_from(o).where((o.c.agency_id == aid) & (o.c.active == "yes"))).scalar()
    env.write("partners.agency", aid, {"officials_count": n}, hooks=False)


# ================================================================ agreements and the automatic link
class Agreement(Model):
    _name = "partners.agreement"
    _description = "اتفاقية"
    _rec_name = "title"
    _order = "id desc"
    _delete = "admin"
    agency_id = Many2one("partners.agency", "الجهة", required=True)
    title = Char("الموضوع", required=True)
    signed_on = Date("تاريخ الإمضاء")
    expires_on = Date("تاريخ الانتهاء")
    channel = Selection(CHANNELS, "قناة الربط", default="phone")
    endpoint = Char("عنوان نظام الجهة", list=False, help="https://")
    key = Char("مفتاح التوقيع", readonly=True, encrypted=True, search=False, list=False)
    share_severity = Selection([("no", "لا"), ("yes", "نعم")], "ترسل الخطورة", default="yes", list=False)
    share_reporter = Selection([("no", "لا"), ("yes", "بسبب مكتوب")], "ترسل بيانات المبلّغ", default="no", list=False)
    ack_attempts = Integer("المحاولات قبل طلب الاتصال", default=3, list=False)
    state = Selection([("draft", "مشروع"), ("signed", "ممضاة"), ("expired", "منتهية")], "الحالة", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else sa.false()

    @classmethod
    def _check(cls, m):
        a, b = m.get("signed_on"), m.get("expires_on")
        a = dt.date.fromisoformat(a) if isinstance(a, str) and a else a
        b = dt.date.fromisoformat(b) if isinstance(b, str) and b else b
        if a and b and b <= a:
            raise UserError("الانتهاء بعد الإمضاء", 400)
        if m.get("channel") in ("notify", "two_way") and not re.fullmatch(r"https://[^\s]+", m.get("endpoint") or ""):
            raise UserError("الربط الآلي يحتاج عنوان نظام الجهة (https://)", 400)
        if not 1 <= int(m.get("ack_attempts") or 3) <= 10:
            raise UserError("المحاولات من 1 إلى 10", 400)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            raise UserError("الاتفاقيات وطنية: تحفظها الغرفة المركزية", 403)
        cls._check(vals)
        vals.update(state="draft", key=secrets.token_hex(32))
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if not is_central(env):
            raise UserError("الاتفاقيات وطنية: تحفظها الغرفة المركزية", 403)
        cls._check({**rec, **vals})
        return vals

    @action("إمضاء", when={"state": ["draft"]}, params=[{"name": "signed_on", "string": "تاريخ الإمضاء", "kind": "date", "required": True}])
    def sign_agreement(cls, env, rec, signed_on):
        if rec["state"] != "draft":
            raise UserError("الاتفاقية ممضاة من قبل", 409)
        d = dt.date.fromisoformat(signed_on) if isinstance(signed_on, str) else signed_on
        if rec["expires_on"] and rec["expires_on"] <= d:
            raise UserError("الانتهاء بعد الإمضاء", 400)
        env.write(cls._name, rec["id"], {"signed_on": d, "state": "signed"}, hooks=False)
        env.post(cls._name, rec["id"], "signed", f"أُمضيت في {d}")

    @action("مفتاح جديد", when={"state": ["draft", "signed"]}, danger=True, confirm="يتوقف قبول رسائل الجهة حتى تركّب المفتاح الجديد؟")
    def new_key(cls, env, rec):
        env.write(cls._name, rec["id"], {"key": secrets.token_hex(32)}, hooks=False)
        env.post(cls._name, rec["id"], "key", "جُدّد مفتاح التوقيع")


def channel_of(env, agency_id):
    """The working agreement of a body (signed, not expired), or None: the phone only."""
    t = env.table("partners.agreement")
    r = env.c.execute(sa.select(t).where((t.c.agency_id == agency_id) & (t.c.state == "signed") & (t.c.channel != "phone"))
                      .order_by(t.c.id.desc())).first()
    return dict(r._mapping) if r else None


# ================================================================ informing the bodies of an incident
class Party(Model):
    _name = "partners.party"
    _description = "جهة معلَمة"
    _rec_name = "agency_name"
    _order = "incident_id desc, id"
    _workflow = "state"
    _kanban = "state"
    _delete = "nobody"
    incident_id = Many2one("opscentres.incident", "الحادث", required=True)
    agency_id = Many2one("partners.agency", "الجهة", help="من الدليل؛ فارغة إذا لم توجد في الدليل")
    kind = Selection(KINDS, "الصنف", readonly=True)
    agency_name = Char("اسم الجهة", readonly=True, help="منسوخ: يبقى التاريخ كما كان")
    agency_phone = Char("هاتف الجهة", readonly=True)
    governorate_id = Many2one("base.governorate", "ولاية الحادث", readonly=True)
    reasons = Char("لماذا", readonly=True, list=False)
    origin = Selection([("rule", "اقترحتها القواعد"), ("room", "أضافتها الغرفة")], "المصدر", readonly=True)
    state = Selection([("suggested", "مقترحة"), ("missing", "غير موجودة في الدليل"), ("to_call", "للاتصال"), ("informed", "أُعلمت"),
                       ("removed", "أُزيلت")], "الحالة",
                      transitions={k: [] for k in ("suggested", "missing", "to_call", "informed", "removed")}, default="to_call")
    calls_count = Integer("المكالمات", readonly=True)
    last_result = Selection(RESULTS, "آخر نتيجة", readonly=True)
    eta_min = Integer("الوصول المتوقع (دقيقة)", readonly=True, list=False)
    share_state = Selection([("none", "—"), ("sent", "أُرسل"), ("acked", "أقرّت"), ("call_now", "اتصل بالجهة")], "الربط الآلي", readonly=True)
    share_attempts = Integer("محاولات الإرسال", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        system = vals.pop("_system", False)
        inc = env.get("opscentres.incident", vals.get("incident_id"), scoped=not system)
        if inc is None:
            raise UserError("الحادث غير موجود", 404)
        if inc["status"] != "open" and not system:
            raise UserError("حادث مغلق", 409)
        ag = env.get("partners.agency", vals.get("agency_id"), scoped=not system) if vals.get("agency_id") else None
        if ag is None and not system:
            raise UserError("اختر الجهة من الدليل", 400)
        if ag is not None:
            if ag["active"] != "yes":
                raise UserError("جهة مؤرشفة", 409)
            t = env.table(cls._name)
            if env.c.execute(sa.select(t.c.id).where((t.c.incident_id == inc["id"]) & (t.c.agency_id == ag["id"]) & (t.c.state != "removed"))).first():
                raise UserError("الجهة معلَمة بهذا الحادث من قبل", 409)
            vals.update(kind=ag["kind"], agency_name=ag["name"], agency_phone=ag["phone"])
        vals.setdefault("origin", "room")
        vals.setdefault("state", "to_call")
        vals.update(governorate_id=inc["governorate_id"], calls_count=0, share_state="none", share_attempts=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("تُتابَع الجهة بأزرارها ومكالماتها", 409)

    @classmethod
    def _own(cls, env, rec):
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            raise UserError("حادث ولاية أخرى", 403)

    @action("تأكيد الاقتراح", states=["suggested"])
    def confirm(cls, env, rec):
        cls._own(env, rec)
        env.set_state(cls._name, rec["id"], "to_call", None, check=False)

    @action("إزالة", states=["suggested", "missing", "to_call"], params=[{"name": "reason", "string": "السبب", "kind": "text"}])
    def remove(cls, env, rec, reason=None):
        cls._own(env, rec)
        if rec["calls_count"]:
            raise UserError("جهة اتُّصل بها: تبقى في تاريخ الحادث", 409)
        env.set_state(cls._name, rec["id"], "removed", reason or "اختيرت خطأ", check=False)

    @action("مشاركة الحادث آليا", states=["to_call", "informed"], params=[{"name": "reason", "string": "سبب إرسال بيانات المبلّغ", "kind": "text"}])
    def share(cls, env, rec, reason=None):
        cls._own(env, rec)
        ag = channel_of(env, rec["agency_id"]) if rec["agency_id"] else None
        if ag is None:
            raise UserError("لا اتفاقية ربط ممضاة مع الجهة: الهاتف وحده", 409)
        inc = env.get("opscentres.incident", rec["incident_id"])
        data = payload(inc, {"severity": ag["share_severity"] == "yes", "reporter": ag["share_reporter"] == "yes" and bool(reason)}, reason)
        body = json.dumps({"event": "incident.shared", "incident": data}, ensure_ascii=False, sort_keys=True)
        ts = str(int(env.now.replace(tzinfo=dt.timezone.utc).timestamp()))
        env.create("partners.exchange", {"_system": True, "party_id": rec["id"], "agreement_id": ag["id"], "direction": "out", "body": body,
                                         "signature": sign(ag["key"], ts, body), "timestamp": ts,
                                         "state": "acked" if ag["channel"] == "trial" else "queued"})
        acked = ag["channel"] == "trial"
        env.write(cls._name, rec["id"], {"share_state": "acked" if acked else "sent", "share_attempts": 1}, hooks=False)
        env.post("opscentres.incident", rec["incident_id"], "liaison", f"شورك الحادث آليا مع {rec['agency_name']}"
                 + (" — أقرّ الشريك المحاكى [SIM]" if acked else ""))


class Call(Model):
    _name = "partners.call"
    _description = "مكالمة"
    _rec_name = "result"
    _order = "id desc"
    _delete = "nobody"
    party_id = Many2one("partners.party", "الجهة المعلَمة", required=True)
    at = Datetime("الوقت", readonly=True)
    result = Selection(RESULTS, "النتيجة", required=True)
    asked = Text("ما طُلب", list=False)
    promised = Text("ما وُعد به", list=False)
    eta_min = Integer("الوصول المتوقع (دقيقة)")
    note = Text("ملاحظة", list=False)
    follow_up_at = Datetime("تذكير المتابعة")
    follow_up_done = Selection([("no", "لا"), ("yes", "تمت")], "المتابعة", default="no")
    reminded = Selection([("no", "لا"), ("yes", "نعم")], "ذُكّر", readonly=True, list=False)
    caller = Char("المتصل", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        p = env.get("partners.party", vals.get("party_id"), scoped=True)
        if p is None:
            raise UserError("الجهة المعلَمة غير موجودة", 404)
        if p["state"] not in ("to_call", "informed"):
            raise UserError("أكّد الجهة قبل الاتصال بها", 409)
        if vals.get("eta_min") not in (None, "") and not 0 <= int(vals["eta_min"]) <= 1440:
            raise UserError("الوصول المتوقع من 0 إلى 1440 دقيقة", 400)
        fu = vals.get("follow_up_at")
        fu = dt.datetime.fromisoformat(fu) if isinstance(fu, str) and fu else fu
        if fu and fu.tzinfo is not None:
            fu = fu.astimezone(dt.timezone.utc).replace(tzinfo=None)
        if fu and fu <= env.now:
            raise UserError("التذكير في المستقبل", 400)
        vals.update(at=env.now, caller=env.user.name, governorate_id=p["governorate_id"], follow_up_at=fu, follow_up_done="no", reminded="no")
        return vals

    @classmethod
    def after_create(cls, env, rec):
        p = env.get("partners.party", rec["party_id"])
        vals = {"calls_count": (p["calls_count"] or 0) + 1, "last_result": rec["result"]}
        if rec.get("eta_min") is not None:
            vals["eta_min"] = rec["eta_min"]
        env.write("partners.party", p["id"], vals, hooks=False)
        if rec["result"] == "reached" and p["state"] == "to_call":
            env.set_state("partners.party", p["id"], "informed", rec.get("promised"), check=False)
        label = dict(RESULTS)[rec["result"]]
        env.post("opscentres.incident", p["incident_id"], "liaison", f"مكالمة {p['agency_name']}: {label}"
                 + (f" — وُعد: {rec['promised']}" if rec.get("promised") else "") + (f" — الوصول بعد {rec['eta_min']} د" if rec.get("eta_min") else ""))

    @classmethod
    def on_write(cls, env, rec, vals):
        if set(vals) - {"follow_up_done"}:
            raise UserError("المكالمة لا تُعدَّل؛ تُعلَّم متابعتها وحدها", 409)
        if not is_central(env) and rec["governorate_id"] != my_gov(env):
            raise UserError("مكالمة ولاية أخرى", 403)
        return vals


class Exchange(Model):
    _name = "partners.exchange"
    _description = "رسالة ربط"
    _rec_name = "state"
    _order = "id desc"
    _delete = "nobody"
    party_id = Many2one("partners.party", "الجهة المعلَمة", readonly=True)
    agreement_id = Many2one("partners.agreement", "الاتفاقية", readonly=True)
    direction = Selection([("out", "صادرة"), ("in", "واردة")], "الاتجاه", readonly=True)
    body = Text("المحتوى", readonly=True, list=False)
    timestamp = Char("الختم الزمني", readonly=True, list=False)
    signature = Char("التوقيع HMAC-SHA256", readonly=True, list=False)
    state = Selection([("queued", "في الانتظار"), ("acked", "أقرّت"), ("call_now", "لم تُقرّ: اتصل")], "الحالة", readonly=True)
    attempts = Integer("المحاولات", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("الرسائل يرسلها زر المشاركة", 409)
        vals["attempts"] = 1
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("الرسالة كما أُرسلت", 409)


# ================================================================ listeners and the periodic job
def incident_created(env, rec):
    """The rules' bodies for a new incident: the governorate's, else the national one, else missing with its number."""
    a = env.table("partners.agency")
    for kind, why in suggested_kinds(rec["category"], rec.get("classification")).items():
        stmt = sa.select(a).where((a.c.kind == kind) & (a.c.active == "yes"))
        body = None
        if rec.get("governorate_id"):
            body = env.c.execute(stmt.where(a.c.governorate_id == rec["governorate_id"]).order_by(a.c.id)).first()
        body = body or env.c.execute(stmt.where(a.c.governorate_id.is_(None)).order_by(a.c.id)).first()
        vals = {"_system": True, "incident_id": rec["id"], "origin": "rule", "reasons": "؛ ".join(why)}
        if body:
            vals.update(agency_id=body.id, state="suggested")
        else:
            vals.update(kind=kind, agency_name=dict(KINDS)[kind], agency_phone=PUBLIC_PHONES.get(kind), state="missing")
        env.create("partners.party", vals)


def tick(env):
    """Every minute: shares not acknowledged ask for a call after their attempts; follow-ups due remind once; agreements
    past their end expire."""
    x, ag, p = env.table("partners.exchange"), env.table("partners.agreement"), env.table("partners.party")
    out = {"call_now": 0, "reminded": 0, "expired": 0}
    for r in env.c.execute(sa.select(x.c.id, x.c.party_id, x.c.attempts, ag.c.ack_attempts).join(ag, ag.c.id == x.c.agreement_id)
                           .where(x.c.state == "queued")).fetchall():
        n = (r.attempts or 1) + 1
        if n > (r.ack_attempts or 3):
            env.write("partners.exchange", r.id, {"state": "call_now", "attempts": n - 1}, hooks=False)
            party = env.get("partners.party", r.party_id)
            env.write("partners.party", r.party_id, {"share_state": "call_now", "share_attempts": n - 1}, hooks=False)
            env.post("opscentres.incident", party["incident_id"], "liaison", f"لم تُقرّ {party['agency_name']} بالمشاركة: اتصل بها")
            out["call_now"] += 1
        else:
            env.write("partners.exchange", r.id, {"attempts": n}, hooks=False)
            env.c.execute(sa.update(p).where(p.c.id == r.party_id).values(share_attempts=n))
    c = env.table("partners.call")
    for r in env.c.execute(sa.select(c.c.id, c.c.party_id).where((c.c.follow_up_done == "no") & (c.c.reminded == "no")
                                                                  & (c.c.follow_up_at <= env.now))).fetchall():
        party = env.get("partners.party", r.party_id)
        env.write("partners.call", r.id, {"reminded": "yes"}, hooks=False)
        env.post("opscentres.incident", party["incident_id"], "liaison", f"حان موعد متابعة {party['agency_name']}")
        out["reminded"] += 1
    today = (env.now + dt.timedelta(hours=1)).date()
    for r in env.c.execute(sa.select(ag.c.id).where((ag.c.state == "signed") & (ag.c.expires_on < today))).fetchall():
        env.write("partners.agreement", r.id, {"state": "expired"}, hooks=False)
        env.post("partners.agreement", r.id, "expired", "انتهت الاتفاقية: الهاتف وحده")
        out["expired"] += 1
    return out
