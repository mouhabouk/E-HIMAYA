"""إدارة التنبيهات والتواصل: الإشعارات الإعلامية والتنبيهات الجغرافية العاجلة، مراجعة الشخص الثاني، توزيعها على القنوات وصندوق
المواطن، وتصديرها بصيغة CAP 1.2.

The depth of the e-Himaya notify module (services/api/app/modules/notify: service, cap, delivery; FR-C-17, FR-C-18,
FR-A-060, phase 10 §5.1, OS1), rebuilt as an independent system:

* A message is informational (a topic, an audience: everyone, the volunteers, the doctors, or one account) or an urgent
  geographic alert (its severity, its category and hazard, its end within the days a setting allows, what people should
  do, the CAP urgency, certainty and response proposed from the hazard when left empty). Its area: the whole country,
  a governorate, a delegation, or a circle around a point. A regional room targets its own governorate only (the centre
  of a circle in it, a delegation of it); the central room the whole country.
* Drafted and edited (each edit counted, the last editor kept), then published. Four eyes: an alert is published by a
  second person; its author (or its last editor) publishes it alone only in an emergency, with its reason (10 letters
  at least), and a second person acknowledges it afterwards. An informational message is suspended where the level is
  «disaster»; an alert never. A published message is cancelled (the pending dispatches are skipped; the phones that
  showed an alert are told it is lifted); an alert expires at its end. A draft is deleted; a published one is kept.
* On publishing, one dispatch per channel; the periodic job computes the recipients at delivery time from the area and
  the audience (the citizens' accounts when the citizens system is installed): the app puts the message in each
  citizen's inbox (read by him, marked read), the SMS and e-mail record the count (no provider in this version).
* Every published alert for everyone is also a CAP 1.2 message (Alert when published, Cancel when cancelled), kept as it
  was built and never rewritten, «Test» until the administrator sets the export to «Actual».
"""

import datetime as dt
import json
import math
import re
import xml.etree.ElementTree as ET

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
YES_NO = [("yes", "نعم"), ("no", "لا")]
CHANNELS = [("push", "التطبيق"), ("sms", "رسائل قصيرة"), ("email", "البريد")]
TOPICS = [("activity", "نشاط"), ("awareness", "توعية"), ("training", "تكوين"), ("world_day", "يوم عالمي"), ("other", "أخرى")]
AUDIENCES = [("all", "الجميع"), ("volunteers", "المتطوعون"), ("doctors", "الأطباء"), ("user", "حساب واحد")]
SEVERITIES = [("high", "مرتفعة"), ("medium", "متوسطة"), ("low", "منخفضة")]
CATEGORIES = [("weather", "جوي"), ("climate", "مناخي"), ("hazard", "خطر")]
HAZARDS = [("heavy_rain", "أمطار غزيرة"), ("flood", "فيضان"), ("storm", "عاصفة رعدية"), ("wind", "رياح قوية"), ("heat_wave", "موجة حر"),
           ("cold_wave", "موجة برد"), ("sea", "بحر هائج"), ("forest_fire", "حريق غابات"), ("chemical", "تسرّب مواد خطرة"), ("other", "خطر")]
AREAS = [("national", "كامل البلاد"), ("governorate", "ولاية"), ("delegation", "معتمدية"), ("circle", "دائرة حول نقطة")]
URGENCY = [("Immediate", "فوري"), ("Expected", "متوقع"), ("Future", "لاحق")]
CERTAINTY = [("Observed", "مُعاين"), ("Likely", "مرجّح"), ("Possible", "ممكن")]
RESPONSE = [("Shelter", "الاحتماء"), ("Evacuate", "الإخلاء"), ("Prepare", "الاستعداد"), ("Execute", "التنفيذ"), ("Avoid", "التجنب"),
            ("Monitor", "المتابعة"), ("Assess", "التقييم"), ("None", "لا شيء")]
CAP_SEVERITY = {"high": "Severe", "medium": "Moderate", "low": "Minor"}
CAP_CATEGORY = {"heavy_rain": "Met", "flood": "Met", "storm": "Met", "wind": "Met", "heat_wave": "Met", "cold_wave": "Met", "sea": "Met",
                "forest_fire": "Fire", "chemical": "CBRNE", "other": "Other"}
CAP_CATEGORY_OF_KIND = {"weather": "Met", "climate": "Env", "hazard": "Safety"}
EVENT = {"heavy_rain": ("أمطار غزيرة", "Fortes pluies"), "flood": ("فيضان", "Inondation"), "storm": ("عاصفة رعدية", "Orage"),
         "wind": ("رياح قوية", "Vents forts"), "heat_wave": ("موجة حر", "Vague de chaleur"), "cold_wave": ("موجة برد", "Vague de froid"),
         "sea": ("بحر هائج", "Mer agitée"), "forest_fire": ("حريق غابات", "Feu de forêt"), "chemical": ("تسرّب مواد خطرة", "Fuite de matières dangereuses"),
         "other": ("خطر", "Danger"), "weather": ("تنبيه جوي", "Alerte météo"), "climate": ("تنبيه مناخي", "Alerte climatique"),
         "hazard": ("تنبيه خطر", "Alerte danger")}
DEFAULTS = {"forest_fire": ("Immediate", "Observed", "Avoid"), "chemical": ("Immediate", "Observed", "Shelter"),
            "flood": ("Expected", "Likely", "Prepare")}
FALLBACK = ("Expected", "Likely", "Monitor")
EMERGENCY_REASON_MIN = 10
CAP_NS = "urn:oasis:names:tc:emergency:cap:1.2"
CAP_SENDER = "alerts@protectioncivile.tn"
SENDER_NAME = {"ar": "الديوان الوطني للحماية المدنية", "fr": "Office national de la protection civile"}
_CONTENT = ("kind", "title", "body", "instruction", "title_fr", "body_fr", "instruction_fr", "channels", "topic", "audience", "target_login",
            "severity", "category", "hazard", "area", "governorate_id", "delegation_id", "lat", "lon", "radius_km", "expires_at",
            "cap_urgency", "cap_certainty", "cap_response")


# ---------------------------------------------------------------- pure rules
def normalize_channels(value):
    items = value if isinstance(value, (list, tuple)) else re.split(r"[،,\n]+", value or "")
    keys, labels = dict(CHANNELS), {v: k for k, v in CHANNELS}
    got, unknown = set(), []
    for item in (str(i).strip() for i in items):
        if not item:
            continue
        k = item if item in keys else labels.get(item)
        if k:
            got.add(k)
        else:
            unknown.append(item)
    return "، ".join(label for k, label in CHANNELS if k in got), unknown


def channel_keys(value):
    labels = {v: k for k, v in CHANNELS}
    return [labels[s.strip()] for s in (value or "").split("،") if s.strip() in labels]


def proposed(hazard, urgency=None, certainty=None, response=None):
    """Urgency, certainty and responseType: the editor's, or proposed from the hazard."""
    u, c, r = DEFAULTS.get(hazard or "", FALLBACK)
    return urgency or u, certainty or c, response or r


def expiry_error(now, expires, max_days):
    if expires is None:
        return "نهاية التنبيه مطلوبة"
    if not now < expires <= now + dt.timedelta(days=max_days):
        return f"نهاية التنبيه في المستقبل وخلال {max_days} أيام على الأكثر"
    return None


def four_eyes(actor, authors, reason):
    """'second' when another person publishes; 'alone' with a reason long enough; else the refusal."""
    if actor not in authors:
        return "second"
    reason = (reason or "").strip()
    if not reason:
        return "need_second"
    if len(reason) < EMERGENCY_REASON_MIN:
        return "short_reason"
    return "alone"


def distance_km(lat1, lon1, lat2, lon2):
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6371 * math.asin(math.sqrt(h))


def cap_time(at):
    """CAP time in Tunisia's offset (UTC+1, no summer time)."""
    return (at + dt.timedelta(hours=1)).strftime("%Y-%m-%dT%H:%M:%S") + "+01:00"


def render_cap(d):
    """The CAP 1.2 document of one message (``d``: identifier, msg_type, status, sent, expires, severity, hazard,
    category, urgency, certainty, response, headline/description/instruction per language, area_desc, circle, geocodes,
    references)."""
    ET.register_namespace("", CAP_NS)
    root = ET.Element(f"{{{CAP_NS}}}alert")

    def sub(parent, tag, value=None):
        el = ET.SubElement(parent, f"{{{CAP_NS}}}{tag}")
        if value is not None:
            el.text = str(value)
        return el

    for tag, value in (("identifier", d["identifier"]), ("sender", CAP_SENDER), ("sent", cap_time(d["sent"])), ("status", d["status"]),
                       ("msgType", d["msg_type"]), ("source", "e-Himaya"), ("scope", "Public")):
        sub(root, tag, value)
    if d["status"] == "Test":
        sub(root, "note", "Test: e-Himaya trial / رسالة تجربة / message de test")
    if d.get("references"):
        sub(root, "references", " ".join(f"{CAP_SENDER},{i},{cap_time(t)}" for i, t in d["references"]))
    cancelled = d["msg_type"] == "Cancel"
    key = d["hazard"] or d["kind_category"]
    for i, (lang, code) in enumerate((("ar", "ar-TN"), ("fr", "fr-TN"))):
        headline = (d["headline"].get(lang) or "").strip()
        if not headline:
            continue
        info = sub(root, "info")
        sub(info, "language", code)
        sub(info, "category", CAP_CATEGORY.get(d["hazard"] or "", CAP_CATEGORY_OF_KIND.get(d["kind_category"], "Other")))
        sub(info, "event", EVENT.get(key, EVENT["other"])[i])
        sub(info, "responseType", "AllClear" if cancelled else d["response"])
        sub(info, "urgency", "Past" if cancelled else d["urgency"])
        sub(info, "severity", "Minor" if cancelled else CAP_SEVERITY.get(d["severity"], "Unknown"))
        sub(info, "certainty", "Observed" if cancelled else d["certainty"])
        ec = sub(info, "eventCode")
        sub(ec, "valueName", "e-himaya:hazard")
        sub(ec, "value", key)
        sub(info, "effective", cap_time(d["sent"]))
        sub(info, "expires", cap_time(d["expires"]))
        sub(info, "senderName", SENDER_NAME[lang])
        sub(info, "headline", headline)
        if (d["description"].get(lang) or "").strip():
            sub(info, "description", d["description"][lang].strip())
        if (d["instruction"].get(lang) or "").strip() and not cancelled:
            sub(info, "instruction", d["instruction"][lang].strip())
        area = sub(info, "area")
        sub(area, "areaDesc", d["area_desc"])
        if d.get("circle"):
            lat, lon, km = d["circle"]
            sub(area, "circle", f"{lat:.5f},{lon:.5f} {km:g}")
        for name, value in d.get("geocodes", []):
            g = sub(area, "geocode")
            sub(g, "valueName", name)
            sub(g, "value", value)
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# ---------------------------------------------------------------- who is who
def _apps(env):
    try:
        return json.loads(getattr(env.user, "apps", None) or "[]")
    except ValueError:
        return []


def is_staff(env):
    return env.user.is_admin or "opscentres" in _apps(env)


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


def _staff(env):
    if not is_staff(env):
        raise UserError("لغرف العمليات", 403)


def _has(env, model):
    return model in env.P.models


def area_govs(env, m):
    """The governorates an area covers (None: the whole country)."""
    if m.get("area") == "national":
        return None
    if m.get("area") == "governorate":
        return [m.get("governorate_id")]
    if m.get("area") == "delegation":
        d = env.get("base.delegation", m.get("delegation_id"))
        return [d["governorate_id"]] if d else []
    from ehimaya import geo
    w = geo.locate(env.P, float(m["lat"]), float(m["lon"])) if m.get("lat") is not None and m.get("lon") is not None else {}
    return [w["governorate_id"][0]] if w else []


def _level(env, gid):
    t = env.table("opscentres.level")
    r = env.c.execute(sa.select(t.c.level).where(t.c.governorate_id == gid)).first()
    return r.level if r else "normal"


def in_disaster(env, govs):
    t = env.table("opscentres.level")
    q = sa.select(t.c.governorate_id).where(t.c.level == "disaster")
    disaster = {r.governorate_id for r in env.c.execute(q)}
    return bool(disaster) if govs is None else bool(disaster & set(govs))


# ---------------------------------------------------------------- messages
class Message(Model):
    _name = "alerts.message"
    _description = "إشعار أو تنبيه"
    _rec_name = "title"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    kind = Selection([("info", "إشعار إعلامي"), ("alert", "تنبيه جغرافي عاجل")], "النوع", required=True, default="info")
    title = Char("العنوان", required=True)
    body = Text("النص", required=True)
    instruction = Text("ما يفعله الناس", list=False, help="للتنبيه: التعليمات (تُصدَّر في CAP)")
    title_fr = Char("Titre", list=False)
    body_fr = Text("Texte", list=False)
    instruction_fr = Text("Consignes", list=False)
    channels = Char("القنوات", required=True, default="التطبيق", help="التطبيق، رسائل قصيرة، البريد")
    topic = Selection(TOPICS, "الموضوع", list=False, help="للإشعار الإعلامي")
    audience = Selection(AUDIENCES, "الجمهور", default="all", help="للإشعار الإعلامي؛ التنبيه للجميع")
    target_login = Char("الحساب المستهدف", list=False, help="لإشعار حساب واحد")
    severity = Selection(SEVERITIES, "الخطورة")
    category = Selection(CATEGORIES, "الفئة", list=False)
    hazard = Selection(HAZARDS, "الخطر", list=False)
    area = Selection(AREAS, "المنطقة", required=True, default="governorate")
    governorate_id = Many2one("base.governorate", "الولاية")
    delegation_id = Many2one("base.delegation", "المعتمدية", list=False)
    lat = Float("المركز: العرض", list=False)
    lon = Float("المركز: الطول", list=False)
    radius_km = Float("نصف القطر (كم)", list=False)
    expires_at = Datetime("ينتهي في", help="للتنبيه: خلال الأيام التي يسمح بها الإعداد")
    cap_urgency = Selection(URGENCY, "الاستعجال (CAP)", list=False, help="يُقترح من الخطر إن بقي فارغا")
    cap_certainty = Selection(CERTAINTY, "اليقين (CAP)", list=False)
    cap_response = Selection(RESPONSE, "الاستجابة (CAP)", list=False)
    status = Selection([("draft", "مسودة"), ("published", "منشور"), ("cancelled", "ملغى"), ("expired", "منتهٍ")], "الحالة", readonly=True,
                       transitions={k: [] for k in ("draft", "published", "cancelled", "expired")}, default="draft")
    creator_gov = Many2one("base.governorate", "غرفة الإنشاء", readonly=True, list=False)
    created_by = Char("أنشأه", readonly=True, list=False)
    updated_by = Char("آخر من عدّله", readonly=True, list=False)
    version = Integer("النسخة", readonly=True, list=False)
    published_by = Char("نشره", readonly=True, list=False)
    published_at = Datetime("وقت النشر", readonly=True)
    single_reviewer = Selection(YES_NO, "نُشر دون شخص ثان", readonly=True, list=False, default="no")
    emergency_reason = Char("سبب الاستعجال", readonly=True, list=False)
    reviewed_by = Char("اطّلع عليه بعد النشر", readonly=True, list=False)
    reviewed_at = Datetime("وقت الاطلاع", readonly=True, list=False)
    cancelled_at = Datetime("وقت الإلغاء", readonly=True, list=False)
    recipients = Integer("المستلمون", readonly=True)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            return sa.false()
        if is_central(env):
            return None
        g = my_gov(env)
        d = env.table("base.delegation")
        covers = sa.or_(t.c.area == "national", t.c.governorate_id == g,
                        t.c.delegation_id.in_(sa.select(d.c.id).where(d.c.governorate_id == g)))
        return sa.or_(t.c.creator_gov == g, sa.and_(t.c.status != "draft", covers))

    @classmethod
    def _check(cls, env, m):
        chans, unknown = normalize_channels(m.get("channels"))
        if unknown or not chans:
            raise UserError("القنوات: التطبيق، رسائل قصيرة، البريد", 400)
        m["channels"] = chans
        area = m.get("area")
        if area == "governorate" and not m.get("governorate_id"):
            raise UserError("الولاية مطلوبة", 400)
        if area == "delegation":
            if not m.get("delegation_id"):
                raise UserError("المعتمدية مطلوبة", 400)
            m["governorate_id"] = env.get("base.delegation", m["delegation_id"])["governorate_id"]
        if area == "circle":
            if m.get("lat") is None or m.get("lon") is None or not 0 < float(m.get("radius_km") or 0) <= 100:
                raise UserError("المركز ونصف القطر (حتى 100 كم)", 400)
            govs = area_govs(env, m)
            if not govs:
                raise UserError("مركز الدائرة خارج البلاد", 400)
            m["governorate_id"] = govs[0]
        if area == "national":
            m["governorate_id"] = m["delegation_id"] = None
        if area != "circle":
            m["lat"] = m["lon"] = m["radius_km"] = None
        if area != "delegation":
            m["delegation_id"] = None
        if m.get("kind") == "info":
            if area in ("delegation", "circle"):
                raise UserError("الإشعار الإعلامي: كامل البلاد أو ولاية", 400)
            if not m.get("topic") or not m.get("audience"):
                raise UserError("الموضوع والجمهور مطلوبان", 400)
            if m["audience"] == "user":
                if not m.get("target_login"):
                    raise UserError("الحساب المستهدف مطلوب", 400)
            else:
                m["target_login"] = None
            for k in ("severity", "category", "hazard", "expires_at", "cap_urgency", "cap_certainty", "cap_response", "instruction",
                      "instruction_fr"):
                m[k] = None
        else:
            if not m.get("severity") or not m.get("category") or m.get("expires_at") is None:
                raise UserError("الخطورة والفئة والنهاية مطلوبة", 400)
            exp = m["expires_at"]
            exp = dt.datetime.fromisoformat(exp) if isinstance(exp, str) else exp
            days = int(env.setting("alerts.max_days", 7))
            err = expiry_error(env.now, exp, days)
            if err:
                raise UserError(err, 400)
            m["expires_at"] = exp
            m["audience"], m["topic"], m["target_login"] = "all", None, None
        return m

    @classmethod
    def _scope_check(cls, env, m):
        """A regional room targets its own governorate only (a circle centred in it, a delegation of it)."""
        if is_central(env):
            return
        if m.get("area") == "national" or m.get("governorate_id") != my_gov(env):
            raise UserError("خارج نطاق الغرفة: ولايتها وحدها", 403)

    @classmethod
    def on_create(cls, env, vals):
        _staff(env)
        vals = cls._check(env, vals)
        cls._scope_check(env, vals)
        vals.update(status="draft", creator_gov=my_gov(env), created_by=env.user.login, updated_by=env.user.login, version=1,
                    single_reviewer="no", recipients=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _staff(env)
        if rec["status"] != "draft":
            raise UserError("نُشر: لا يُعدَّل (ألغه وأنشئ غيره)", 409)
        if "kind" in vals and vals["kind"] != rec["kind"]:
            raise UserError("لا يتغير النوع", 400)
        m = cls._check(env, {**rec, **vals})
        cls._scope_check(env, m)
        out = {k: m[k] for k in _CONTENT if k in m and m[k] != rec.get(k)}
        out.update(updated_by=env.user.login, version=(rec["version"] or 1) + 1)
        return out

    @action("النشر", states=["draft"], params=[{"name": "emergency_reason", "string": "سبب الاستعجال (إن نشرته وحدك)", "kind": "text"}])
    def publish(cls, env, rec, emergency_reason=None):
        _staff(env)
        cls._scope_check(env, rec)
        govs = area_govs(env, rec)
        if rec["kind"] == "info" and rec["audience"] != "user" and in_disaster(env, govs):
            raise UserError("الإشعارات الإعلامية معلّقة في مستوى الكارثة؛ التنبيهات لا", 409)
        vals = {"published_by": env.user.login, "published_at": env.now, "version": (rec["version"] or 1) + 1}
        if rec["kind"] == "alert":
            if rec["expires_at"] is None or rec["expires_at"] <= env.now:
                raise UserError("انتهى وقت التنبيه", 400)
            if int(env.setting("alerts.four_eyes", 1)):
                who = four_eyes(env.user.login, (rec["created_by"], rec["updated_by"]), emergency_reason)
                if who == "need_second":
                    raise UserError("ينشره شخص ثان، أو اذكر سبب الاستعجال", 403)
                if who == "short_reason":
                    raise UserError(f"سبب الاستعجال {EMERGENCY_REASON_MIN} أحرف على الأقل", 400)
                if who == "alone":
                    vals.update(single_reviewer="yes", emergency_reason=emergency_reason.strip())
            u, c, r = proposed(rec["hazard"], rec["cap_urgency"], rec["cap_certainty"], rec["cap_response"])
            vals.update(cap_urgency=u, cap_certainty=c, cap_response=r)
        env.write(cls._name, rec["id"], vals, hooks=False)
        env.set_state(cls._name, rec["id"], "published", vals.get("emergency_reason"), check=False)
        for ch in channel_keys(rec["channels"]):
            env.create("alerts.dispatch", {"_system": True, "message_id": rec["id"], "channel": ch, "purpose": "publish"})
        if rec["kind"] == "alert":
            keep_cap(env, env.get(cls._name, rec["id"]), "Alert")
            if vals.get("single_reviewer") == "yes":
                env.post(cls._name, rec["id"], "review", "نُشر دون شخص ثان: يطّلع عليه شخص ثان")

    @action("اطّلعت عليه بعد النشر", when={"single_reviewer": ["yes"], "reviewed_at": "unset"})
    def acknowledge(cls, env, rec):
        _staff(env)
        cls._scope_check(env, rec)
        if env.user.login in (rec["published_by"], rec["created_by"], rec["updated_by"]):
            raise UserError("يطّلع عليه شخص ثان", 403)
        env.write(cls._name, rec["id"], {"reviewed_by": env.user.login, "reviewed_at": env.now}, hooks=False)

    @action("الإلغاء", states=["published"], danger=True, confirm="يُرفع التنبيه عن الهواتف التي عرضته")
    def cancel(cls, env, rec):
        _staff(env)
        cls._scope_check(env, rec)
        d = env.table("alerts.dispatch")
        env.c.execute(sa.update(d).where((d.c.message_id == rec["id"]) & (d.c.status == "pending"))
                      .values(status="skipped", note="أُلغي", finished_at=env.now))
        env.write(cls._name, rec["id"], {"cancelled_at": env.now, "version": (rec["version"] or 1) + 1}, hooks=False)
        env.set_state(cls._name, rec["id"], "cancelled", None, check=False)
        if rec["kind"] == "alert":
            if "push" in channel_keys(rec["channels"]):
                env.create("alerts.dispatch", {"_system": True, "message_id": rec["id"], "channel": "push", "purpose": "cancel"})
            keep_cap(env, env.get(cls._name, rec["id"]), "Cancel")

    @action("حذف المسودة", states=["draft"], danger=True)
    def delete_draft(cls, env, rec):
        _staff(env)
        cls._scope_check(env, rec)
        env.c.execute(sa.delete(env.table(cls._name)).where(env.table(cls._name).c.id == rec["id"]))
        return {"deleted": True}


# ---------------------------------------------------------------- CAP
def area_desc(env, m):
    if m["area"] == "national":
        return "الجمهورية التونسية"
    if m["area"] == "delegation":
        return f"معتمدية {env.display('base.delegation', m['delegation_id'])}"
    gov = env.display("base.governorate", m["governorate_id"])
    if m["area"] == "circle":
        return f"دائرة {m['radius_km']:g} كم بولاية {gov}"
    return f"ولاية {gov}"


def _geocodes(env, m):
    if m["area"] in ("governorate", "delegation") and m.get("governorate_id"):
        g = env.get("base.governorate", m["governorate_id"])
        out = [("ISO3166-2", g["code"])] if g and g.get("code") else []
        if m["area"] == "delegation":
            d = env.get("base.delegation", m["delegation_id"])
            if d and d.get("ins_code"):
                out.append(("INS:delegation", d["ins_code"]))
        return out
    return [("ISO3166-1", "TN")] if m["area"] == "national" else []


def keep_cap(env, m, msg_type):
    t = env.table("alerts.cap")
    ident = f"TN-ONPC-A-{m['id']}-{'cancel' if msg_type == 'Cancel' else 'alert'}"
    if env.c.execute(sa.select(t.c.id).where(t.c.identifier == ident)).first():
        return
    refs = [(r.identifier, r.sent) for r in env.c.execute(sa.select(t.c.identifier, t.c.sent).where((t.c.message_id == m["id"]) & (t.c.msg_type != "Cancel")))]
    sent = (m["cancelled_at"] if msg_type == "Cancel" else m["published_at"]) or env.now
    status = "Actual" if int(env.setting("alerts.cap_actual", 0)) else "Test"
    d = {"identifier": ident, "msg_type": msg_type, "status": status, "sent": sent, "expires": m["expires_at"], "severity": m["severity"],
         "hazard": m["hazard"], "kind_category": m["category"], "urgency": m["cap_urgency"], "certainty": m["cap_certainty"],
         "response": m["cap_response"], "headline": {"ar": m["title"], "fr": m["title_fr"]}, "description": {"ar": m["body"], "fr": m["body_fr"]},
         "instruction": {"ar": m["instruction"], "fr": m["instruction_fr"]}, "area_desc": area_desc(env, m),
         "circle": (m["lat"], m["lon"], m["radius_km"]) if m["area"] == "circle" else None, "geocodes": _geocodes(env, m), "references": refs}
    env.create("alerts.cap", {"_system": True, "identifier": ident, "message_id": m["id"], "msg_type": msg_type, "status": status,
                              "sent": sent, "expires": m["expires_at"], "headline": m["title"], "xml": render_cap(d)})


class Cap(Model):
    """One CAP 1.2 message as it was built; never rewritten."""
    _name = "alerts.cap"
    _description = "رسالة CAP"
    _rec_name = "identifier"
    _order = "sent desc, id desc"
    _delete = "nobody"
    identifier = Char("المعرّف", readonly=True)
    message_id = Many2one("alerts.message", "التنبيه", readonly=True)
    msg_type = Selection([("Alert", "تنبيه"), ("Cancel", "إلغاء")], "النوع", readonly=True)
    status = Selection([("Actual", "فعلي"), ("Test", "تجربة")], "الوضع", readonly=True)
    sent = Datetime("الإرسال", readonly=True)
    expires = Datetime("الانتهاء", readonly=True)
    headline = Char("العنوان", readonly=True)
    xml = Text("وثيقة CAP 1.2", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        m = env.table("alerts.message")
        cond = Message.scope(env)
        return None if cond is None else env.table(cls._name).c.message_id.in_(sa.select(m.c.id).where(cond))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("تُبنى عند النشر والإلغاء", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("رسالة CAP لا تُعاد كتابتها", 409)


# ---------------------------------------------------------------- delivery
class Dispatch(Model):
    _name = "alerts.dispatch"
    _description = "توزيع على قناة"
    _rec_name = "channel"
    _order = "id desc"
    _delete = "nobody"
    message_id = Many2one("alerts.message", "الرسالة", readonly=True)
    channel = Selection(CHANNELS, "القناة", readonly=True)
    purpose = Selection([("publish", "نشر"), ("cancel", "رفع التنبيه")], "الغرض", readonly=True)
    status = Selection([("pending", "في الانتظار"), ("done", "تم"), ("skipped", "تُرك")], "الحالة", readonly=True)
    recipients = Integer("المستلمون", readonly=True)
    note = Char("ملاحظة", readonly=True)
    finished_at = Datetime("الانتهاء", readonly=True)

    @classmethod
    def scope(cls, env):
        m = env.table("alerts.message")
        cond = Message.scope(env)
        return None if cond is None else env.table(cls._name).c.message_id.in_(sa.select(m.c.id).where(cond))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُنشأ مع النشر", 409)
        vals.update(status="pending", recipients=0)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يتغير بالتوزيع", 409)


def recipients(env, m):
    """The citizens' accounts a message reaches, computed at delivery time: [(login, phone, governorate_id)]."""
    out = {}
    if m["audience"] == "user":
        return [(m["target_login"], None, None)] if m["target_login"] else []
    govs = area_govs(env, m)
    for model, aud in (("citizens.volunteer", "volunteers"), ("citizens.doctor", "doctors")):
        if not _has(env, model) or m["audience"] not in ("all", aud):
            continue
        t = env.table(model)
        cols = [t.c.login, t.c.phone, t.c.governorate_id] + ([t.c.lat, t.c.lon] if model == "citizens.volunteer" else [])
        q = sa.select(*cols).where(t.c.status == "approved")
        if govs is not None:
            q = q.where(t.c.governorate_id.in_(govs))
        for r in env.c.execute(q):
            if m["area"] == "circle" and model == "citizens.volunteer" and r.lat is not None and \
                    distance_km(m["lat"], m["lon"], r.lat, r.lon) > m["radius_km"]:
                continue
            key = r.login or f"~{model}:{r.phone}"
            out.setdefault(key, (r.login, r.phone, r.governorate_id))
    return list(out.values())


def deliver(env, d):
    m = env.get("alerts.message", d["message_id"])
    if m["status"] not in ("published", "cancelled", "expired") or (d["purpose"] == "publish" and m["status"] == "cancelled"):
        return 0
    people = recipients(env, m)
    note = None
    if d["channel"] == "push":
        n = 0
        rt = env.table("alerts.receipt")
        for login, _, gid in people:
            if not login:
                continue
            if d["purpose"] == "cancel":
                env.c.execute(sa.update(rt).where((rt.c.message_id == m["id"]) & (rt.c.login == login)).values(lifted_at=env.now))
            elif not env.c.execute(sa.select(rt.c.id).where((rt.c.message_id == m["id"]) & (rt.c.login == login))).first():
                env.create("alerts.receipt", {"_system": True, "message_id": m["id"], "login": login, "governorate_id": gid})
            n += 1
    elif d["channel"] == "sms":
        n = sum(1 for _, phone, _ in people if phone)
        note = "عدد الأرقام؛ لا مزوّد رسائل قصيرة في هذا الإصدار"
    else:
        n = sum(1 for login, _, _ in people if login and "@" in login)
        note = "عدد العناوين؛ لا مزوّد بريد في هذا الإصدار"
    env.c.execute(sa.update(env.table("alerts.dispatch")).where(env.table("alerts.dispatch").c.id == d["id"])
                  .values(status="done", recipients=n, note=note, finished_at=env.now))
    if d["purpose"] == "publish":
        mt = env.table("alerts.message")
        env.c.execute(sa.update(mt).where(mt.c.id == m["id"]).values(recipients=max(m["recipients"] or 0, n)))
    return n


class Receipt(Model):
    """The citizen's inbox: a message that reached his account, read or not, lifted when its alert was cancelled."""
    _name = "alerts.receipt"
    _description = "رسالة في صندوق المواطن"
    _rec_name = "message_id"
    _order = "id desc"
    _delete = "nobody"
    message_id = Many2one("alerts.message", "الرسالة", readonly=True)
    login = Char("الحساب", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    read_at = Datetime("قُرئت", readonly=True)
    lifted_at = Datetime("رُفع التنبيه", readonly=True)

    @classmethod
    def scope(cls, env):
        t = env.table(cls._name)
        if not is_staff(env):
            return t.c.login == env.user.login if getattr(env.user, "login", None) else sa.false()
        m = env.table("alerts.message")
        cond = Message.scope(env)
        return None if cond is None else t.c.message_id.in_(sa.select(m.c.id).where(cond))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يصل مع التوزيع", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("للقراءة", 409)

    @action("قرأتها", when={"read_at": "unset"})
    def mark_read(cls, env, rec):
        if is_staff(env) or rec["login"] != env.user.login:
            raise UserError("لصاحب الصندوق", 403)
        t = env.table(cls._name)
        env.c.execute(sa.update(t).where(t.c.id == rec["id"]).values(read_at=env.now))


# ---------------------------------------------------------------- periodic
def tick(env):
    """Every minute: the pending dispatches delivered; the alerts past their end expired."""
    out = {"delivered": 0, "expired": 0}
    d = env.table("alerts.dispatch")
    for r in env.c.execute(sa.select(d).where(d.c.status == "pending").order_by(d.c.id)).fetchall():
        deliver(env, dict(r._mapping))
        out["delivered"] += 1
    m = env.table("alerts.message")
    for r in env.c.execute(sa.select(m.c.id).where((m.c.kind == "alert") & (m.c.status == "published") & (m.c.expires_at <= env.now))).fetchall():
        env.set_state("alerts.message", r.id, "expired", None, check=False)
        out["expired"] += 1
    return out
