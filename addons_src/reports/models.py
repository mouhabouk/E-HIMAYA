"""البلاغات والإنذارات وعمليات النجدة: من النداء إلى الإغلاق.

The depth of the e-Himaya reports (services/api/app/modules/reports), rebuilt as an independent system:

* Vocabulary (domain.py): nine categories; statuses received → in progress → intervened / ongoing → closed, or
  rejected, and only the allowed moves (FR-A-032).
* Tracking code EH-<yy>-<governorate>-<7 random digits> (FR-A-046): random, never sequential (audit R1, S07).
* Encrypted at rest: the text of the report, the caller's name and phone, the medical file (whole-word search through
  blind indexes). The position stays in clear: it decides who handles the report.
* Jurisdiction (jurisdiction.py, phase 9 §4): the room of the report's governorate handles it; a report whose
  position is not trusted waits for the central room to verify it. A room claims a report before acting on it (or
  with its first status change). Regional rooms see only the reports of their governorate, those they claimed and
  those referred to them.
* Claim deadlines (sla.py): the band comes from the priority (SOS is always critical; never below what the call card
  called for); the due time is the reception time plus the band's delay. The periodic job marks unclaimed reports
  late; the central room may then answer itself or refer the report to a region, which accepts or refuses.
* Guided call-taking cards (callcards.py, OS2): one approved version per category; the answers raise the band, never
  lower it, flag dangers, suggest resources and give the instructions read to the caller. A medical card is approved
  only after the medical staff validated it.
"""

import datetime as dt
import secrets

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import (Boolean, Char, Datetime, Float, Integer, Json, Many2one, Model, Selection, Text, action)

CATEGORIES = [("sos", "نجدة عاجلة"), ("fire", "حريق"), ("flood", "فيضان"), ("traffic_accident", "حادث مرور"),
              ("drowning", "غرق"), ("landslide", "انزلاق تربة"), ("chemical_leak", "تسرب كيميائي"),
              ("medical", "حالة صحية"), ("other", "غيرها")]
STATUSES = [("received", "مُستلم"), ("in_progress", "قيد المعالجة"), ("intervened", "تم التدخل"),
            ("ongoing", "تدخل متواصل"), ("closed", "مغلق"), ("rejected", "مرفوض")]
TRANSITIONS = {"received": ["in_progress", "rejected"],
               "in_progress": ["intervened", "ongoing", "closed", "rejected"],
               "intervened": ["ongoing", "closed"], "ongoing": ["intervened", "closed"],
               "closed": [], "rejected": []}
BANDS = [("critical", "حرج"), ("high", "عالٍ"), ("normal", "عادي"), ("low", "منخفض")]
ORDER = ["low", "normal", "high", "critical"]
ESCALATION = [("none", "لا تصعيد"), ("late", "متأخر"), ("central_responding", "تتكفل به الغرفة المركزية"),
              ("referred", "مُحال إلى ولاية"), ("referral_accepted", "قُبلت الإحالة"), ("referral_refused", "رُفضت الإحالة")]
GEO = [("trusted", "موثوق"), ("pending", "ينتظر التحقق"), ("contradictory", "متناقض"), ("verified", "تم التحقق")]
SLA_BANDS = {"critical": 85, "high": 70, "normal": 40}
CLAIM_DELAY = {"critical": 60, "high": 90, "normal": 120, "low": 180}
CENTRAL = "central"
OPEN = ("received", "in_progress", "intervened", "ongoing")


# ---------------------------------------------------------------- helpers
def higher(a, b):
    return a if b is None or ORDER.index(a) >= ORDER.index(b) else b


def band_of(priority, category, bands, floor=None):
    if category == "sos":
        band = "critical"
    elif priority is None:
        band = "normal"
    elif priority >= bands["critical"]:
        band = "critical"
    elif priority >= bands["high"]:
        band = "high"
    elif priority >= bands["normal"]:
        band = "normal"
    else:
        band = "low"
    return higher(band, floor) if floor in ORDER else band


def gov_code(env, gid):
    if not gid:
        return None
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.code).where(t.c.id == gid)).first()
    return r.code if r else None


def gov_id(env, code):
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.id).where(t.c.code == str(code))).first()
    return r.id if r else None


def room_name(env, room):
    if room in (None, ""):
        return None
    if room == CENTRAL:
        return "الغرفة المركزية"
    t = env.table("base.governorate")
    r = env.c.execute(sa.select(t.c.name).where(t.c.code == room)).first()
    return f"الغرفة الجهوية {r.name}" if r else room


def my_room(env):
    return getattr(env.user, "room", None) or CENTRAL


def tracking_code(env, received_at, gcode):
    t = env.table("reports.report")
    prefix = f"EH-{received_at.year % 100:02d}-{int(''.join(ch for ch in str(gcode or 0) if ch.isdigit()) or 0):02d}-"
    for _ in range(20):
        code = f"{prefix}{secrets.randbelow(10**7):07d}"
        if not env.c.execute(sa.select(t.c.id).where(t.c.tracking_code == code)).first():
            return code
    raise UserError("tracking codes exhausted")


def step(env, rec, kind, from_room, to_room, reason=None):
    env.create("reports.escalation", {"report_id": rec["id"], "kind": kind, "from_room": room_name(env, from_room),
                                      "to_room": room_name(env, to_room), "actor": env.user.name, "at": env.now,
                                      "reason": reason})


def sla(env, vals):
    bands = env.setting("reports.sla_bands", SLA_BANDS)
    delays = env.setting("reports.claim_delay_s", CLAIM_DELAY)
    band = band_of(vals.get("priority_score"), vals.get("kind"), bands, vals.get("call_card_floor"))
    return {"sla_band": band, "sla_due_at": vals["received_at"] + dt.timedelta(seconds=int(delays[band]))}


# ---------------------------------------------------------------- the report
class Report(Model):
    _name = "reports.report"
    _description = "بلاغ"
    _rec_name = "tracking_code"
    _order = "received_at desc, id desc"
    _workflow = "status"
    _attachments = True
    _delete = "admin"  # a report is closed or rejected, never deleted by a room

    tracking_code = Char("رمز التتبع", readonly=True, help="EH-السنة-الولاية-7 أرقام عشوائية: لا يُخمَّن")
    kind = Selection(CATEGORIES, "الصنف", required=True)
    status = Selection(STATUSES, "الحالة", transitions=TRANSITIONS, default="received")
    text_original = Text("نص البلاغ", encrypted=True, search=True, help="مشفّر في القاعدة؛ يُبحث فيه بالكلمات الكاملة")
    lang_original = Selection([("ar", "العربية"), ("fr", "الفرنسية"), ("en", "الإنجليزية"), ("other", "أخرى")], "لغة البلاغ", list=False)
    caller_name = Char("اسم المبلّغ", encrypted=True, search=True, list=False)
    caller_phone = Char("هاتف المبلّغ", encrypted=True, search=True, list=False)
    lat = Float("خط العرض", list=False, help="من هاتف المبلّغ أو بنقرة على الخريطة")
    lon = Float("خط الطول", list=False)
    location_accuracy_m = Float("دقة الموقع (م)", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", help="يُحدَّد آليا من الموقع، ويحدد الغرفة المسؤولة")
    delegation_id = Many2one("base.delegation", "المعتمدية", list=False)
    sector_id = Many2one("base.sector", "العمادة", list=False)
    address = Char("العنوان", list=False)
    source = Selection([("app", "تطبيق المواطن"), ("room", "غرفة العمليات"), ("sms", "رسالة قصيرة"), ("partner", "شريك")],
                       "المصدر", default="room", list=False)
    intake_channel = Selection([("phone_198", "النداء 198"), ("radio", "اللاسلكي"), ("walk_in", "حضوريا"),
                                ("partner", "جهة شريكة"), ("other", "أخرى")], "قناة الاستقبال", list=False)
    priority_score = Integer("درجة الأولوية", help="0 إلى 100", list=False)
    credibility_score = Integer("درجة المصداقية", help="0 إلى 100", list=False)
    needs_verification = Boolean("يحتاج تحققا بشريا", list=False)
    verification_reason = Char("سبب التحقق", list=False)
    geo_state = Selection(GEO, "حالة الموقع", readonly=True, list=False)
    geo_verified_by = Char("تحقق من الموقع", readonly=True, list=False)
    entered_room = Char("أدخلته غرفة", readonly=True, list=False)
    entered_by = Char("أدخله", readonly=True, list=False)
    claimed_room = Char("رمز الغرفة المتكفلة", readonly=True, list=False)
    claimed_room_name = Char("الغرفة المتكفلة", readonly=True)
    claimed_by_name = Char("تكفل به", readonly=True, list=False)
    claimed_at = Datetime("وقت التكفل", readonly=True, list=False)
    sla_band = Selection(BANDS, "مستوى الأجل", readonly=True)
    sla_due_at = Datetime("أجل التكفل", readonly=True)
    call_card_floor = Selection(BANDS, "مستوى بطاقة النداء", readonly=True, list=False)
    escalation_state = Selection(ESCALATION, "التصعيد", readonly=True, default="none")
    escalated_at = Datetime("وقت التصعيد", readonly=True, list=False)
    referred_to = Many2one("base.governorate", "مُحال إلى", readonly=True, list=False)
    received_at = Datetime("وقت الاستلام", readonly=True)
    first_response_at = Datetime("أول معالجة", readonly=True, list=False)
    team_en_route_at = Datetime("انطلاق الفريق", readonly=True, list=False)
    team_on_scene_at = Datetime("وصول الفريق", readonly=True, list=False)
    closed_at = Datetime("وقت الإغلاق", readonly=True, list=False)

    # ---------------------------------------------------------------- who sees what
    @classmethod
    def scope(cls, env):
        """A regional room sees the reports of its governorate, those it claimed and those referred to it; the
        central room and the administrator see all. A report whose position is not verified stays central."""
        room = my_room(env)
        if env.user.is_admin or room == CENTRAL:
            return None
        t = env.table("reports.report")
        gid = gov_id(env, room)
        return sa.or_(t.c.governorate_id == gid, t.c.claimed_room == room, t.c.referred_to == gid)

    # ---------------------------------------------------------------- creation and changes
    @classmethod
    def on_create(cls, env, vals):
        vals.setdefault("status", "received")
        vals["received_at"] = vals.get("received_at") or env.now
        vals["escalation_state"] = "none"
        vals["entered_room"] = vals.get("entered_room") or room_name(env, my_room(env))
        vals["entered_by"] = env.user.name
        if vals.get("lat") is None or vals.get("lon") is None:
            vals["geo_state"] = "pending"  # the central room verifies it before a region handles it
        else:
            vals["geo_state"] = "trusted"
        vals.update(sla(env, vals))
        return vals

    @classmethod
    def after_create(cls, env, rec):
        if rec.get("geo_state") == "trusted" and not rec.get("governorate_id"):
            env.write(cls._name, rec["id"], {"geo_state": "pending"}, hooks=False)  # outside every governorate
        gcode = gov_code(env, env.get(cls._name, rec["id"])["governorate_id"])
        env.write(cls._name, rec["id"], {"tracking_code": tracking_code(env, rec["received_at"], gcode)}, hooks=False)

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] in ("closed", "rejected"):
            raise UserError("البلاغ مغلق: لا يُعدَّل", 409)
        if ({"priority_score", "kind"} & set(vals)) and not rec.get("claimed_room"):
            merged = {**rec, **vals}
            new = sla(env, merged)
            if new["sla_band"] != rec.get("sla_band"):  # a priority change before a claim moves the deadline
                vals.update(sla_band=new["sla_band"], sla_due_at=max(new["sla_due_at"], env.now + dt.timedelta(seconds=5)))
        if {"lat", "lon"} & set(vals) and rec.get("geo_state") in ("pending", "contradictory") and not env.user.is_admin \
                and my_room(env) != CENTRAL:
            raise UserError("موقع هذا البلاغ ينتظر تحقق الغرفة المركزية", 403)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        extra = {}
        if not rec.get("claimed_room"):
            extra.update(cls._claim_values(env, rec))  # the first status change claims the report for the room
        if old == "received" and new != "received" and not rec.get("first_response_at"):
            extra["first_response_at"] = env.now
        if new in ("closed", "rejected"):
            extra["closed_at"] = env.now
            if new == "rejected" and not note:
                raise UserError("اذكر سبب الرفض", 400)
        return extra

    @classmethod
    def _claim_values(cls, env, rec):
        room = my_room(env)
        if rec.get("geo_state") in ("pending", "contradictory") and room != CENTRAL:
            raise UserError("موقع هذا البلاغ ينتظر تحقق الغرفة المركزية", 409)
        vals = {"claimed_room": room, "claimed_room_name": room_name(env, room), "claimed_by_name": env.user.name,
                "claimed_at": env.now}
        if room == CENTRAL and rec.get("escalation_state") in ("late", "referral_refused"):
            vals["escalation_state"] = "central_responding"
            step(env, rec, "central_claim", gov_code(env, rec.get("governorate_id")) or CENTRAL, CENTRAL)
        return vals

    # ---------------------------------------------------------------- buttons
    @action("تكفّل الغرفة بالبلاغ", states=list(OPEN), when={"claimed_room": "unset"})
    def claim(cls, env, rec):
        if rec.get("claimed_room"):
            if rec["claimed_room"] == my_room(env):
                raise UserError("غرفتك متكفلة به من قبل", 409)
            raise UserError(f"تتكفل به {rec.get('claimed_room_name')} ({rec.get('claimed_by_name')})", 409)
        env.write(cls._name, rec["id"], cls._claim_values(env, rec), hooks=False)

    @action("التخلي عن التكفل", states=list(OPEN), when={"claimed_room": "set"}, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def release(cls, env, rec, reason):
        if not rec.get("claimed_room"):
            raise UserError("لا غرفة متكفلة به", 409)
        if rec["claimed_room"] != my_room(env) and my_room(env) != CENTRAL and not env.user.is_admin:
            raise UserError("لا تتخلى إلا غرفته أو الغرفة المركزية", 403)
        env.write(cls._name, rec["id"], {"claimed_room": None, "claimed_room_name": None, "claimed_by_name": None,
                                         "claimed_at": None}, hooks=False)
        step(env, rec, "release", rec["claimed_room"], None, reason)

    @action("انطلق الفريق", states=["in_progress", "intervened", "ongoing"], when={"team_en_route_at": "unset"})
    def team_en_route(cls, env, rec):
        env.write(cls._name, rec["id"], {"team_en_route_at": rec.get("team_en_route_at") or env.now}, hooks=False)

    @action("وصل الفريق إلى المكان", states=["in_progress", "intervened", "ongoing"], when={"team_on_scene_at": "unset"})
    def team_on_scene(cls, env, rec):
        env.write(cls._name, rec["id"], {"team_en_route_at": rec.get("team_en_route_at") or env.now,
                                         "team_on_scene_at": rec.get("team_on_scene_at") or env.now}, hooks=False)

    @action("إحالة إلى ولاية", states=list(OPEN),
            when={"escalation_state": ["none", "late", "central_responding", "referral_refused", "referral_accepted"]}, params=[
        {"name": "to", "string": "الولاية", "kind": "many2one", "comodel": "base.governorate", "required": True},
        {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def refer(cls, env, rec, to, reason):
        if my_room(env) != CENTRAL and not env.user.is_admin:
            raise UserError("الإحالة للغرفة المركزية", 403)
        if rec.get("escalation_state") == "referred":
            raise UserError("إحالة سابقة تنتظر جوابا", 409)
        to = int(to[0] if isinstance(to, list) else to)
        env.write(cls._name, rec["id"], {"escalation_state": "referred", "referred_to": to, "escalated_at": env.now}, hooks=False)
        step(env, rec, "referral", rec.get("claimed_room") or CENTRAL, gov_code(env, to), reason)

    @action("قبول الإحالة", when={"escalation_state": ["referred"]}, params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def accept_referral(cls, env, rec, note=None):
        cls._referral(env, rec, True, note)

    @action("رفض الإحالة", danger=True, when={"escalation_state": ["referred"]}, params=[{"name": "note", "string": "السبب", "kind": "text", "required": True}])
    def refuse_referral(cls, env, rec, note):
        cls._referral(env, rec, False, note)

    @classmethod
    def _referral(cls, env, rec, accept, note):
        if rec.get("escalation_state") != "referred" or not rec.get("referred_to"):
            raise UserError("لا إحالة تنتظر جوابا", 409)
        room = gov_code(env, rec["referred_to"])
        if my_room(env) != room and not env.user.is_admin:
            raise UserError("يجيب عن الإحالة الولايةُ المحال إليها", 403)
        if accept:
            env.write(cls._name, rec["id"], {"escalation_state": "referral_accepted", "claimed_room": room,
                                             "claimed_room_name": room_name(env, room), "claimed_by_name": env.user.name,
                                             "claimed_at": env.now}, hooks=False)
            step(env, rec, "referral_accepted", rec.get("claimed_room") or CENTRAL, room, note)
        else:
            env.write(cls._name, rec["id"], {"escalation_state": "referral_refused", "referred_to": None}, hooks=False)
            step(env, rec, "referral_refused", room, CENTRAL, note)

    @action("التحقق من الموقع", when={"geo_state": ["pending", "contradictory"]}, params=[
        {"name": "governorate", "string": "الولاية الصحيحة", "kind": "many2one", "comodel": "base.governorate", "required": True}])
    def verify_geo(cls, env, rec, governorate):
        if my_room(env) != CENTRAL and not env.user.is_admin:
            raise UserError("التحقق من المواقع للغرفة المركزية", 403)
        if rec.get("geo_state") not in ("pending", "contradictory"):
            raise UserError("موقع هذا البلاغ لا ينتظر تحققا", 409)
        gid = int(governorate[0] if isinstance(governorate, list) else governorate)
        env.write(cls._name, rec["id"], {"geo_state": "verified", "governorate_id": gid, "geo_verified_by": env.user.name}, hooks=False)
        step(env, rec, "geo_verified", None, gov_code(env, gid))

    @action("بطاقة تلقي النداء", states=["received", "in_progress"], params=[
        {"name": "answers", "string": "الإجابات", "kind": "card", "model": "reports.call_card", "match": "kind", "required": True}])
    def take_call(cls, env, rec, answers):
        """Apply the answers of the approved card of the report's category: the band never goes down."""
        t = env.table("reports.call_card")
        card = env.c.execute(sa.select(t).where((t.c.kind == rec["kind"]) & (t.c.status == "approved"))
                             .order_by(t.c.version.desc())).first()
        if not card:
            raise UserError("لا بطاقة معتمدة لهذا الصنف", 409)
        content = card.content
        out = evaluate(content, answers or {})
        floor = higher(out["band"], rec.get("call_card_floor"))
        vals = {"call_card_floor": floor}
        if not rec.get("claimed_room"):
            merged = {**rec, "call_card_floor": floor}
            new = sla(env, merged)
            vals.update(sla_band=new["sla_band"], sla_due_at=min(new["sla_due_at"], rec["sla_due_at"] or new["sla_due_at"]))
        env.write(cls._name, rec["id"], vals, hooks=False)
        a = env.table("reports.call_card_answer")
        env.c.execute(sa.delete(a).where(a.c.report_id == rec["id"]))
        env.create("reports.call_card_answer", {"report_id": rec["id"], "card_id": card.id, "card_version": card.version,
                                                "answers": answers, "outcome": out, "entered_by": env.user.name})
        return out


# ---------------------------------------------------------------- call cards
def asked(content, answers):
    return [q for q in content.get("questions", [])
            if not q.get("when") or answers.get(q["when"]["question"]) == q["when"]["answer"]]


def evaluate(content, answers):
    """The band, flags, suggested resources and instructions the answers give (never below the card's base band; a
    decisive question left at «unknown» keeps it at «high» at least)."""
    labels = dict(BANDS)
    band = content.get("base_band", "normal")
    reasons = [f"نقطة البداية لبطاقة «{content.get('title')}»: {labels[band]}"]
    flags, means, instr = [], list(content.get("base_means", [])), []
    for q in asked(content, answers):
        eff = (q.get("effects") or {}).get(answers.get(q["id"]))
        if not eff:
            continue
        if eff.get("band"):
            band = higher(eff["band"], band)
        reasons.append(eff["why"] + (f" ← {labels[eff['band']]}" if eff.get("band") else ""))
        if eff.get("flag") and eff["flag"] not in flags:
            flags.append(eff["flag"])
        means += [m for m in eff.get("means", []) if m not in means]
        if eff.get("instruction") and eff["instruction"] not in instr:
            instr.append(eff["instruction"])
    if any(q.get("key") and answers.get(q["id"]) == "unknown" for q in asked(content, answers)) and higher("high", band) != band:
        band = "high"
        reasons.append("سؤال حاسم دون جواب («لا يعرف»): لا يقل عن عالٍ")
    texts = {k: v for k, v in (content.get("instructions") or {}).items() if k in instr}
    return {"band": band, "flags": flags, "reasons": reasons, "means": means, "instructions": texts}


CARD_STATES = [("draft", "مسودة"), ("submitted", "مقدَّمة للمراجعة"), ("returned", "أُعيدت بملاحظات"),
               ("approved", "معتمدة"), ("retired", "مسحوبة")]


class CallCard(Model):
    _name = "reports.call_card"
    _delete = "admin"
    _description = "بطاقة تلقي النداء"
    _rec_name = "title"
    _order = "kind, version desc"
    _workflow = "status"
    title = Char("العنوان", required=True)
    kind = Selection(CATEGORIES, "صنف البلاغ", required=True)
    version = Integer("النسخة", readonly=True)
    status = Selection(CARD_STATES, "الحالة", default="draft", transitions={
        "draft": ["submitted"], "submitted": ["returned", "approved"], "returned": ["submitted"],
        "approved": ["retired"], "retired": []})
    content = Json("المحتوى (الأسئلة والآثار والتعليمات)")
    sim = Boolean("نص تجريبي [SIM]")
    medical = Boolean("بطاقة طبية", help="لا تُعتمد إلا بعد مصادقة الطاقم الطبي")
    medical_validated_by = Char("صادق عليها طبيا", readonly=True, list=False)
    approved_by = Char("اعتمدها", readonly=True)
    approved_at = Datetime("وقت الاعتماد", readonly=True, list=False)
    returned_reason = Text("ملاحظات المراجعة", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        t = env.table(cls._name)
        last = env.c.execute(sa.select(sa.func.max(t.c.version)).where(t.c.kind == vals.get("kind"))).scalar()
        vals["version"] = (last or 0) + 1
        vals["medical"] = vals.get("medical") or vals.get("kind") in ("medical", "drowning")
        check_card(vals.get("content"))
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if rec["status"] not in ("draft", "returned"):
            raise UserError("نسخة مقدَّمة أو معتمدة لا تُعدَّل: أنشئ نسخة جديدة", 409)
        if "content" in vals:
            check_card(vals["content"])
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        if new == "returned":
            if not note:
                raise UserError("اكتب ملاحظات المراجعة", 400)
            return {"returned_reason": note}
        if new == "approved":
            if not env.user.is_admin and my_room(env) != CENTRAL:
                raise UserError("تعتمد البطاقاتِ الغرفةُ المركزية", 403)
            if rec["medical"] and not rec.get("medical_validated_by"):
                raise UserError("بطاقة طبية: تنتظر مصادقة الطاقم الطبي", 409)
            t = env.table(cls._name)
            for old_card in env.search(cls._name, (t.c.kind == rec["kind"]) & (t.c.status == "approved") & (t.c.id != rec["id"])):
                env.set_state(cls._name, old_card["id"], "retired", "حلت محلها نسخة أحدث")
            return {"approved_by": env.user.name, "approved_at": env.now}
        return {}

    @action("مصادقة الطاقم الطبي", states=["submitted"], params=[{"name": "name", "string": "اسم الطبيب", "kind": "char", "required": True}])
    def validate_medical(cls, env, rec, name):
        env.write(cls._name, rec["id"], {"medical_validated_by": name}, hooks=False)

    @action("نسخة جديدة من هذه البطاقة", states=["approved", "retired", "submitted"])
    def new_version(cls, env, rec):
        new = env.create(cls._name, {"title": rec["title"], "kind": rec["kind"], "content": rec["content"],
                                     "sim": rec["sim"], "medical": rec["medical"]})
        return {"id": new["id"]}


def check_card(content):
    if content is None:
        return
    if not isinstance(content, dict) or not content.get("questions"):
        raise UserError("المحتوى: عنوان وقائمة أسئلة")
    ids, seen = [q.get("id") for q in content["questions"]], set()
    if len(set(ids)) != len(ids):
        raise UserError("سؤال مكرر في البطاقة")
    for q in content["questions"]:
        if q.get("when") and q["when"].get("question") not in seen:
            raise UserError(f"السؤال التابع {q['id']} قبل السؤال الذي يتبعه")
        seen.add(q["id"])
        for eff in (q.get("effects") or {}).values():
            if eff.get("band") and eff["band"] not in ORDER:
                raise UserError(f"مستوى غير معروف: {eff['band']}")
            if eff.get("instruction") and eff["instruction"] not in (content.get("instructions") or {}):
                raise UserError(f"تعليمة غير معرفة: {eff['instruction']}")


class CallCardAnswer(Model):
    _name = "reports.call_card_answer"
    _delete = "nobody"
    _description = "إجابات بطاقة النداء"
    _rec_name = "entered_by"
    report_id = Many2one("reports.report", "البلاغ", required=True)
    card_id = Many2one("reports.call_card", "البطاقة", ondelete="RESTRICT")
    card_version = Integer("نسخة البطاقة")
    answers = Json("الإجابات")
    outcome = Json("النتيجة")
    entered_by = Char("أدخلها")

    @classmethod
    def scope(cls, env):
        return _through_report(env, cls._name)


# ---------------------------------------------------------------- escalation steps, interventions, medical file
class Escalation(Model):
    _name = "reports.escalation"
    _delete = "nobody"  # the trace of who handled what
    _description = "خطوة تصعيد"
    _rec_name = "kind"
    _order = "at desc, id desc"
    report_id = Many2one("reports.report", "البلاغ", required=True)
    kind = Selection([("late", "تأخر التكفل"), ("central_claim", "تكفل الغرفة المركزية"), ("referral", "إحالة"),
                      ("referral_accepted", "قبول الإحالة"), ("referral_refused", "رفض الإحالة"),
                      ("geo_verified", "تحقق من الموقع"), ("release", "تخلٍّ عن التكفل")], "الخطوة", readonly=True)
    from_room = Char("من", readonly=True)
    to_room = Char("إلى", readonly=True)
    actor = Char("الفاعل", readonly=True)
    at = Datetime("الوقت", readonly=True)
    reason = Text("السبب", readonly=True)

    @classmethod
    def scope(cls, env):
        return _through_report(env, cls._name)


class Intervention(Model):
    _name = "reports.intervention"
    _description = "تدخل"
    _rec_name = "unit_id"
    report_id = Many2one("reports.report", "البلاغ", required=True)
    unit_id = Many2one("base.unit", "الوحدة")
    team_leader = Char("رئيس الفريق")
    started_at = Datetime("الانطلاق")
    arrived_at = Datetime("الوصول")
    ended_at = Datetime("العودة")
    injured = Integer("مصابون")
    deaths = Integer("وفيات")
    rescued = Integer("تم إنقاذهم")
    notes = Text("ملاحظات")

    @classmethod
    def scope(cls, env):
        return _through_report(env, cls._name)


class Medical(Model):
    _name = "reports.medical"
    _description = "الملف الطبي المرفق"
    _rec_name = "report_id"
    report_id = Many2one("reports.report", "البلاغ", required=True)
    data = Json("الملف الطبي", encrypted=True, help="مشفّر؛ أرفقه المبلّغ بموافقته لهذا البلاغ وحده")
    attached_at = Datetime("وقت الإرفاق", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        vals["attached_at"] = env.now
        return vals

    @classmethod
    def scope(cls, env):
        return _through_report(env, cls._name)


def _through_report(env, model):
    """A record that belongs to a report is seen by whoever sees the report."""
    cond = Report.scope(env)
    if cond is None:
        return None
    r, t = env.table("reports.report"), env.table(model)
    return t.c.report_id.in_(sa.select(r.c.id).where(cond))


# ---------------------------------------------------------------- the periodic job
def sla_tick(env):
    """Mark late the reports nobody claimed in time (the SLA worker): the central room sees them on its late list."""
    t = env.table("reports.report")
    late = env.search("reports.report", (t.c.claimed_room.is_(None)) & (t.c.escalation_state == "none")
                      & (t.c.status == "received") & (t.c.sla_due_at < env.now), limit=200)
    for rec in late:
        env.write("reports.report", rec["id"], {"escalation_state": "late", "escalated_at": env.now}, hooks=False)
        step(env, rec, "late", gov_code(env, rec.get("governorate_id")) or CENTRAL, CENTRAL, "انقضى أجل التكفل")
        env.post("reports.report", rec["id"], "late", "انقضى أجل التكفل: البلاغ في قائمة المتأخرات")
    return {"late": len(late)}
