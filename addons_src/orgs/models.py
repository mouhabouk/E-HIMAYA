"""إدارة المؤسسات: سجل المؤسسات وتصنيفها، فريق السلامة والمواد الخطرة ومعدات الإطفاء، شهادة السلامة، وزيارات الوقاية.

The depth of the e-Himaya institutions module (services/api/app/modules/orgs: domain, service, certificate, prevention;
FR-B-001, FR-B-003, phases P2 and P3), rebuilt as an independent system:

* An institution registers (its representative's account, or its room for it): its tax or register identifier (checked
  and unique), its activity, its building (capacity, floors, height, open to the public), its place in the country. The
  room of its governorate reviews it: active, rejected with a reason, suspended and reinstated.
* Its classification as in the existing system (high rise above 28 m, industrial, building open to the public with its
  category by capacity, workplace) gives the safety requirements; what is missing and the readiness come from its
  registers: the safety team and its trainings, the hazardous materials and their data sheets, the fire equipment and
  its maintenance, the evacuation points, the safety file and plan. A report near it weighs by its sensitivity.
* The safety certificate: requested with a snapshot of what is declared, approved by the room with a validity (5 years
  at most) and a fingerprint SHA-256, or refused; a new approval supersedes the old one; revoked with a reason; reminded
  90 and 30 days before its end; and compared every day with today's declaration (what changed since it was certified).
* The prevention visit: requested by the institution or scheduled by the room; its grid built from the declaration
  (building, classification, hazardous materials, equipment, evacuation, team, documents, the site checks); the
  inspector's findings; the comparison and the suggested decision; decided (approved, with reservations and their
  deadlines, refused); the reservations answered by the institution and lifted by the room, overdue past their date.
"""

import datetime as dt
import hashlib
import json
import math
import re

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Date, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
YES_NO = [("yes", "نعم"), ("no", "لا")]
KINDS = [("health", "الصحة"), ("industrial", "الصناعة"), ("energy", "الطاقة"), ("tourism", "السياحة"), ("education", "التعليم"),
         ("social_care", "الرعاية الاجتماعية"), ("public_admin", "الإدارة العمومية"), ("culture_sport", "الثقافة والرياضة"),
         ("commercial", "التجارة"), ("transport", "النقل"), ("religious", "الشعائر الدينية"), ("other", "أخرى")]
FAMILIES = [("high_rise", "بناية مرتفعة"), ("industrial", "منشأة صناعية"), ("erp", "مؤسسة تستقبل العموم"), ("workplace", "مكان عمل")]
REQ_LABELS = {"safety_file": "ملف السلامة", "safety_plan": "مخطط السلامة", "safety_team": "فريق السلامة (ممثل وعضو)",
              "training": "تكوين الفريق ساري", "hazmat_sds": "بطاقات سلامة المواد الخطرة", "equipment": "معدات الإطفاء بصيانتها",
              "evacuation_points": "نقطة تجمع للإخلاء"}
EQUIPMENT = [("extinguisher", "مطفأة"), ("fire_hose_reel", "بكرة خرطوم"), ("sprinkler", "رشاشات آلية"), ("smoke_detector", "كاشف دخان"),
             ("alarm_panel", "لوحة إنذار"), ("emergency_lighting", "إنارة النجدة"), ("fire_door", "باب مقاوم للنار"), ("other", "أخرى")]
UNITS = [("kg", "كغ"), ("t", "طن"), ("l", "لتر"), ("m3", "م³")]
SITE_CHECKS = (("exits", "المخارج"), ("signage", "اللافتات"), ("emergency_lighting", "إنارة النجدة"), ("alarm", "الإنذار"),
               ("extinguishers_access", "النفاذ إلى المطافئ"), ("electrical", "التجهيزات الكهربائية"))
SECTION_LABELS = {"identity": "الهوية", "building": "البناية", "classification": "التصنيف", "hazmat": "المواد الخطرة", "equipment": "المعدات",
                  "evacuation": "الإخلاء", "safety_team": "فريق السلامة", "documents": "الوثائق", "site": "المعاينة"}
FIELD_LABELS = {"name": "الاسم", "kind": "النشاط", "identifier": "المعرّف", "capacity": "طاقة الاستيعاب", "floors": "الطوابق", "height_m": "الارتفاع",
                "receives_public": "يستقبل العموم", "address": "العنوان", "location": "الموقع", "family": "العائلة", "category": "الصنف",
                "high_rise": "مرتفعة", "items": "المواد", "files": "الملفات", "representative": "الممثل", "members": "الأعضاء", "points": "نقاط التجمع"}
HIGH_RISE_M = 28.0
ERP_CATEGORIES = ((1501, 1), (701, 2), (301, 3), (51, 4), (0, 5))
CERTIFICATE_MAX_YEARS = 5
CERTIFICATE_MOVE_M = 50
TRAINING_EXPIRING_DAYS = 60
MAINTENANCE_DUE_DAYS = 30
RESERVATION_MAX_MONTHS = 12
_BUILDING = ("capacity", "floors", "height_m", "receives_public", "address")


# ================================================================ pure rules (domain.py of the existing system)
def normalize_identifier(kind, raw):
    """Upper-case, without spaces; None when the format is wrong (tax number: 7 digits and a letter, with its optional
    suffix; register: 7 digits and a letter)."""
    value = re.sub(r"\s+", "", raw or "").upper()
    pattern = r"^\d{7}[A-Z](/[A-Z]/[A-Z]/\d{3})?$" if kind == "mf" else r"^\d{7}[A-Z]$"
    return value if re.match(pattern, value) else None


def normalize_phone(raw):
    value = re.sub(r"[\s.-]", "", raw or "")
    if re.fullmatch(r"\d{8}", value):
        value = "+216" + value
    elif value.startswith("00216"):
        value = "+" + value[2:]
    return value if re.fullmatch(r"\+216\d{8}", value) else None


def add_months(day, months):
    import calendar
    i = day.month - 1 + months
    y, m = day.year + i // 12, i % 12 + 1
    return dt.date(y, m, min(day.day, calendar.monthrange(y, m)[1]))


def training_status(last, months, today):
    if last is None:
        return "unknown", None
    exp = add_months(last, months)
    if exp < today:
        return "expired", exp
    return ("expiring" if exp <= today + dt.timedelta(days=TRAINING_EXPIRING_DAYS) else "valid"), exp


def maintenance_status(last, months, today):
    if last is None:
        return "unknown", None
    due = add_months(last, months)
    if due < today:
        return "overdue", due
    return ("due_soon" if due <= today + dt.timedelta(days=MAINTENANCE_DUE_DAYS) else "ok"), due


def classify(kind, capacity, height_m, receives_public, hazmat_count):
    """(family, category, high_rise, required) as in the existing system (FR-B-003, a working model [SIM])."""
    high_rise = height_m is not None and height_m > HIGH_RISE_M
    category = None
    if high_rise:
        family = "high_rise"
    elif kind == "industrial" or hazmat_count > 0:
        family = "industrial"
    elif receives_public:
        family = "erp"
        category = next(c for m, c in ERP_CATEGORIES if (capacity or 0) >= m)
    else:
        family = "workplace"
    required = ["safety_file", "safety_team", "equipment"]
    if family in ("high_rise", "industrial") or (family == "erp" and category <= 3):
        required += ["safety_plan", "training", "evacuation_points"]
    if family == "industrial" and hazmat_count > 0:
        required.append("hazmat_sds")
    return family, category, high_rise, required


def missing(required, facts):
    checks = {
        "safety_file": facts["safety_file"], "safety_plan": facts["safety_plan"],
        "safety_team": facts["representative"] and facts["members"] >= 1,
        "training": bool(facts["trainings"]) and not {"expired", "unknown"} & set(facts["trainings"]),
        "hazmat_sds": facts["hazmat_without_sds"] == 0,
        "equipment": bool(facts["equipment"]) and "overdue" not in facts["equipment"],
        "evacuation_points": facts["evacuation_points"] >= 1,
    }
    return [r for r in required if not checks[r]]


def readiness(required, missing_items):
    return 100 if not required else round(100 * (len(required) - len(set(missing_items))) / len(required))


def sensitivity(family, category, kind, hazmat_count):
    if hazmat_count > 0:
        return 1.0, "مواد خطرة"
    if family == "high_rise":
        return 0.8, "بناية مرتفعة"
    if family == "erp" and category is not None and category <= 2:
        return 0.8, "عموم كثير"
    if family == "erp" or kind in ("education", "health", "social_care"):
        return 0.6, "عموم أو فئات هشة"
    return 0.4, "مجاورة"


def _distance_m(a, b):
    la1, lo1, la2, lo2 = (math.radians(float(v)) for v in (a["lat"], a["lon"], b["lat"], b["lon"]))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * 6_371_000 * math.asin(math.sqrt(h))


def hazmat_line(h):
    q = str(h["quantity"])
    if "." in q:
        q = q.rstrip("0").rstrip(".")
    return f"{h['name']}" + (f" (UN {h['un_number']})" if h.get("un_number") else "") + f": {q} {h['unit']}"


def _team(s):
    team = s.get("team", [])
    return next((m["full_name"] for m in team if m["team_role"] == "representative"), None), sum(1 for m in team if m["team_role"] == "member")


def _docs(s):
    return {f"{d['kind']}:{d['sha256']}": f"{d['title']} v{d['version']}" for d in s.get("documents", []) if d["kind"] in ("safety_file", "safety_plan")}


def certificate_changes(certified, now):
    """(section, field, certified, current) of what changed in substance since the certificate."""
    out = []
    o, n = certified.get("org", {}), now.get("org", {})
    for section, fields in (("identity", ("name", "kind", "identifier")), ("building", _BUILDING)):
        out += [(section, f, o.get(f), n.get(f)) for f in fields if o.get(f) != n.get(f)]
    if o.get("location") and n.get("location") and _distance_m(o["location"], n["location"]) > CERTIFICATE_MOVE_M:
        out.append(("building", "location", o["location"], n["location"]))
    oc, nc = certified.get("classification", {}), now.get("classification", {})
    out += [("classification", f, oc.get(f), nc.get(f)) for f in ("family", "category", "high_rise") if oc.get(f) != nc.get(f)]
    oh, nh = sorted(hazmat_line(h) for h in certified.get("hazmat", [])), sorted(hazmat_line(h) for h in now.get("hazmat", []))
    if oh != nh:
        out.append(("hazmat", "items", oh, nh))
    od, nd = _docs(certified), _docs(now)
    if set(od) != set(nd):
        out.append(("documents", "files", sorted(od.values()), sorted(nd.values())))
    (orp, om), (nrp, nm) = _team(certified), _team(now)
    if orp != nrp:
        out.append(("safety_team", "representative", orp, nrp))
    if om != nm:
        out.append(("safety_team", "members", om, nm))
    oe = sum(1 for f in certified.get("features", []) if f["kind"] == "evacuation_point")
    ne = sum(1 for f in now.get("features", []) if f["kind"] == "evacuation_point")
    if oe != ne:
        out.append(("evacuation", "points", oe, ne))
    return out


def changes_text(changes):
    def v(x):
        return ("، ".join(map(str, x)) or "—") if isinstance(x, list) else ("—" if x is None else str(x))
    return "؛ ".join(f"{SECTION_LABELS[s]} · {FIELD_LABELS.get(f, f)}: {v(a)} ← {v(b)}" for s, f, a, b in changes) or None


def prevention_checklist(declared):
    """The inspection grid from the declaration, then the site checks: [(key, section, declared)]."""
    org = declared.get("org", {})
    items = [(f"building.{f}", "building", org.get(f)) for f in _BUILDING if f != "receives_public"]
    cls = declared.get("classification", {})
    items.append(("classification.family", "classification", dict(FAMILIES).get(cls.get("family"), cls.get("family"))))
    if cls.get("category") is not None:
        items.append(("classification.category", "classification", cls.get("category")))
    items += [(f"hazmat.{i}", "hazmat", line) for i, line in enumerate(sorted(hazmat_line(h) for h in declared.get("hazmat", [])))]
    counts = {}
    for e in declared.get("equipment", []):
        counts[e["kind"]] = counts.get(e["kind"], 0) + int(e.get("count") or 0)
    items += [(f"equipment.{k}", "equipment", c) for k, c in sorted(counts.items())]
    items.append(("evacuation.points", "evacuation", sum(1 for f in declared.get("features", []) if f["kind"] == "evacuation_point")))
    rep, members = _team(declared)
    items += [("safety_team.representative", "safety_team", rep), ("safety_team.members", "safety_team", members)]
    docs = {d["kind"]: f"{d['title']} v{d['version']}" for d in declared.get("documents", [])}
    items += [(f"documents.{k}", "documents", docs.get(k)) for k in ("safety_file", "safety_plan")]
    items += [(f"site.{k}", "site", None) for k, _ in SITE_CHECKS]
    return items


def reservation_state(due_on, responded, lifted, today):
    if lifted:
        return "lifted"
    if due_on < today:
        return "overdue"
    return "responded" if responded else "open"


def fingerprint(snapshot):
    return hashlib.sha256(json.dumps(snapshot, ensure_ascii=False, sort_keys=True, default=str).encode()).hexdigest()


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


def my_org(env):
    """The institution whose representative's account is the signed-in user (not rejected)."""
    if env.user.id is None or env.user.is_admin or not getattr(env.user, "login", None):
        return None
    t = env.table("orgs.org")
    r = env.c.execute(sa.select(t.c.id).where((t.c.login == env.user.login) & (t.c.status != "rejected"))).first()
    return r.id if r else None


def today_tn(env):
    return (env.now + dt.timedelta(hours=1)).date()


def is_room(env, gov_id):
    """A room acts on the institutions of its governorate (the central room on all); a representative never."""
    if my_org(env):
        return False
    return is_central(env) or (gov_id is not None and gov_id == my_gov(env))


def _room(env, gov_id):
    if not is_room(env, gov_id):
        raise UserError("لغرفة عمليات ولاية المؤسسة", 403)


def _date(v):
    return dt.date.fromisoformat(v) if isinstance(v, str) and v else v


def _org_scope(env, col):
    """The rows of an institution that a user sees: his own institution, or his governorate's (central: all)."""
    mine = my_org(env)
    if mine:
        return col == mine
    if is_central(env):
        return None
    o = env.table("orgs.org")
    return col.in_(sa.select(o.c.id).where(o.c.governorate_id == my_gov(env)))


def _writes(env, org_id):
    """The institution's representative (active institution) or its room may change its registers."""
    org = env.get("orgs.org", org_id)
    if org is None:
        raise UserError("المؤسسة غير موجودة", 404)
    if my_org(env) == org["id"]:
        if org["status"] in ("suspended", "rejected"):
            raise UserError("مؤسسة موقوفة", 409)
        return org
    _room(env, org["governorate_id"])
    return org


# ================================================================ the institutions
class Org(Model):
    _name = "orgs.org"
    _description = "مؤسسة"
    _rec_name = "name"
    _order = "name"
    _workflow = "status"
    _attachments = True
    _delete = "nobody"
    name = Char("المؤسسة", required=True)
    kind = Selection(KINDS, "النشاط", default="other")
    identifier_type = Selection([("mf", "المعرّف الجبائي"), ("rne", "السجل الوطني للمؤسسات")], "نوع المعرّف", default="mf", list=False)
    identifier = Char("المعرّف")
    capacity = Integer("طاقة الاستيعاب")
    floors = Integer("الطوابق", list=False)
    height_m = Float("الارتفاع (م)", list=False)
    receives_public = Selection(YES_NO, "يستقبل العموم", default="no", list=False)
    address = Char("العنوان", list=False)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    governorate_id = Many2one("base.governorate", "الولاية")
    manager_name = Char("المسؤول", list=False)
    manager_phone = Char("هاتف المسؤول", encrypted=True, search=False, list=False)
    contact_email = Char("البريد", list=False)
    contact_phone = Char("الهاتف")
    login = Char("حساب الممثل", list=False, help="اسم دخول ممثل المؤسسة")
    safety_file = Selection(YES_NO, "ملف السلامة مودَع", default="no", list=False, help="يُرفق في المرفقات")
    safety_plan = Selection(YES_NO, "مخطط السلامة مودَع", default="no", list=False)
    evacuation_points = Integer("نقاط التجمع للإخلاء", default=0, list=False)
    status = Selection([("pending_review", "في المراجعة"), ("active", "نشطة"), ("rejected", "مرفوضة"), ("suspended", "موقوفة")], "الحالة",
                       readonly=True, transitions={k: [] for k in ("pending_review", "active", "rejected", "suspended")}, default="pending_review")
    family = Selection(FAMILIES, "التصنيف", readonly=True)
    category = Integer("الصنف (1 إلى 5)", readonly=True, list=False)
    required = Char("المتطلبات", readonly=True, list=False)
    missing = Char("الناقص", readonly=True, list=False)
    readiness = Integer("الجاهزية %", readonly=True)
    sensitivity = Char("حساسية الموقع", readonly=True, list=False)
    certificate_state = Selection([("none", "لا شهادة"), ("valid", "سارية"), ("changed", "تغيّر منذ الشهادة"), ("expired", "منتهية")],
                                  "شهادة السلامة", readonly=True)
    review_reason = Char("سبب القرار", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _org_scope(env, env.table(cls._name).c.id)

    @classmethod
    def _check(cls, env, m, rid=None):
        if m.get("identifier") not in (None, ""):
            v = normalize_identifier(m.get("identifier_type") or "mf", m["identifier"])
            if v is None:
                raise UserError("المعرّف غير صحيح (7 أرقام وحرف)", 400)
            m["identifier"] = v
            t = env.table(cls._name)
            q = sa.select(t.c.id).where(t.c.identifier == v)
            if rid:
                q = q.where(t.c.id != rid)
            if env.c.execute(q).first():
                raise UserError("المعرّف مسجّل لمؤسسة أخرى", 409)
        for f in ("contact_phone", "manager_phone"):
            if m.get(f) not in (None, ""):
                v = normalize_phone(str(m[f]))
                if v is None:
                    raise UserError("الهاتف: 8 أرقام أو +216", 400)
                m[f] = v
        if m.get("contact_email") and not re.fullmatch(r"[^@\s]+@[^@\s]+\.[^@\s]+", m["contact_email"]):
            raise UserError("البريد غير صحيح", 400)
        for f, lo, hi in (("capacity", 0, 200000), ("floors", 0, 200), ("evacuation_points", 0, 200)):
            if m.get(f) not in (None, "") and not lo <= int(m[f]) <= hi:
                raise UserError(f"{cls._fields[f].string}: من {lo} إلى {hi}", 400)
        if m.get("height_m") not in (None, "") and not 0 <= float(m["height_m"]) <= 1000:
            raise UserError("الارتفاع غير معقول", 400)
        if (m.get("lat") in (None, "")) != (m.get("lon") in (None, "")):
            raise UserError("خط العرض والطول معا", 400)
        if m.get("lat") not in (None, "") and not (30.2 <= float(m["lat"]) <= 37.6 and 7.5 <= float(m["lon"]) <= 11.7):
            raise UserError("الموقع خارج البلاد", 400)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            if not (vals.get("identifier") or "").strip():
                raise UserError("المعرّف الجبائي أو معرّف السجل الوطني", 400)
            if not is_central(env):
                vals["governorate_id"] = vals.get("governorate_id") or my_gov(env)
            if my_org(env) is None and not is_room(env, vals.get("governorate_id")):
                raise UserError("مؤسسة ولاية أخرى", 403)
        cls._check(env, vals)
        vals.update(status="pending_review", certificate_state="none")
        return vals

    @classmethod
    def after_create(cls, env, rec):
        recompute(env, rec["id"])

    @classmethod
    def on_write(cls, env, rec, vals):
        _writes(env, rec["id"])
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"]:
            _room(env, vals["governorate_id"])
        if "login" in vals and my_org(env) == rec["id"]:
            raise UserError("حساب الممثل تغيّره الغرفة", 403)
        m = {**rec, **vals}
        cls._check(env, m, rec["id"])
        for f in ("identifier", "contact_phone", "manager_phone"):
            if f in vals:
                vals[f] = m[f]
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        recompute(env, rec["id"])

    def _decide(cls, env, rec, new, note):
        _room(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"review_reason": note}, hooks=False)
        env.set_state(cls._name, rec["id"], new, note, check=False)

    @action("قبول التسجيل", states=["pending_review"])
    def approve(cls, env, rec):
        if not rec["identifier"]:
            raise UserError("المعرّف قبل القبول", 400)
        cls._decide(cls, env, rec, "active", None)

    @action("رفض التسجيل", states=["pending_review"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        cls._decide(cls, env, rec, "rejected", reason)

    @action("إيقاف", states=["active"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def suspend(cls, env, rec, reason):
        cls._decide(cls, env, rec, "suspended", reason)

    @action("إعادة التنشيط", states=["suspended"])
    def reinstate(cls, env, rec):
        cls._decide(cls, env, rec, "active", None)


def snapshot(env, oid):
    """Today's declaration of an institution, in the existing system's shape."""
    o = env.get("orgs.org", oid)
    t, h, e = env.table("orgs.team"), env.table("orgs.hazmat"), env.table("orgs.equipment")
    family, category, high_rise, _ = classify(o["kind"], o["capacity"], o["height_m"], o["receives_public"] == "yes",
                                              env.c.execute(sa.select(sa.func.count()).select_from(h).where(h.c.org_id == oid)).scalar())
    return {
        "org": {"name": o["name"], "kind": o["kind"], "identifier": o["identifier"], "capacity": o["capacity"], "floors": o["floors"],
                "height_m": o["height_m"], "receives_public": o["receives_public"] == "yes", "address": o["address"],
                "location": {"lat": o["lat"], "lon": o["lon"]} if o["lat"] is not None else None},
        "classification": {"family": family, "category": category, "high_rise": high_rise},
        "hazmat": [{"name": r.name, "un_number": r.un_number, "quantity": r.quantity, "unit": r.unit}
                   for r in env.c.execute(sa.select(h.c.name, h.c.un_number, h.c.quantity, h.c.unit).where(h.c.org_id == oid).order_by(h.c.id))],
        "equipment": [{"kind": r.kind, "count": r.count} for r in env.c.execute(sa.select(e.c.kind, e.c.count).where(e.c.org_id == oid))],
        "team": [{"full_name": r.full_name, "team_role": r.team_role} for r in env.c.execute(sa.select(t.c.full_name, t.c.team_role).where(t.c.org_id == oid).order_by(t.c.id))],
        "features": [{"kind": "evacuation_point"}] * int(o["evacuation_points"] or 0),
        "documents": [{"kind": k, "title": REQ_LABELS[k], "version": 1, "sha256": "declared"} for k in ("safety_file", "safety_plan") if o[k] == "yes"],
    }


def recompute(env, oid):
    """The classification, the requirements, what is missing, the readiness and the sensitivity of an institution."""
    o = env.get("orgs.org", oid)
    t, h, e = env.table("orgs.team"), env.table("orgs.hazmat"), env.table("orgs.equipment")
    hz = env.c.execute(sa.select(h.c.sds).where(h.c.org_id == oid)).fetchall()
    team = env.c.execute(sa.select(t.c.team_role, t.c.training_status).where(t.c.org_id == oid)).fetchall()
    family, category, _, required = classify(o["kind"], o["capacity"], o["height_m"], o["receives_public"] == "yes", len(hz))
    facts = {"safety_file": o["safety_file"] == "yes", "safety_plan": o["safety_plan"] == "yes",
             "representative": any(r.team_role == "representative" for r in team), "members": sum(1 for r in team if r.team_role == "member"),
             "trainings": [r.training_status for r in team], "hazmat_without_sds": sum(1 for r in hz if r.sds != "yes"),
             "equipment": [r.status for r in env.c.execute(sa.select(e.c.status).where(e.c.org_id == oid))],
             "evacuation_points": int(o["evacuation_points"] or 0)}
    miss = missing(required, facts)
    s, why = sensitivity(family, category, o["kind"], len(hz))
    env.write("orgs.org", oid, {"family": family, "category": category, "required": "، ".join(REQ_LABELS[r] for r in required),
                                "missing": "، ".join(REQ_LABELS[r] for r in miss) or None, "readiness": readiness(required, miss),
                                "sensitivity": f"{s:.1f} · {why}"}, hooks=False)


class _Register(Model):
    """A register of an institution: read and changed by it and its room."""
    _delete = "user"

    @classmethod
    def scope(cls, env):
        return _org_scope(env, env.table(cls._name).c.org_id)

    @classmethod
    def on_create(cls, env, vals):
        _writes(env, vals.get("org_id"))
        return cls._clean(env, vals, None)

    @classmethod
    def on_write(cls, env, rec, vals):
        _writes(env, rec["org_id"])
        if "org_id" in vals and vals["org_id"] != rec["org_id"]:
            raise UserError("السطر لمؤسسته", 409)
        m = cls._clean(env, {**rec, **vals}, rec)
        for k in set(vals) | set(cls._computed):
            vals[k] = m[k]
        return vals

    _computed = ()

    @classmethod
    def _clean(cls, env, vals, rec):
        return vals

    @classmethod
    def after_create(cls, env, rec):
        recompute(env, rec["org_id"])

    @classmethod
    def after_write(cls, env, rec, old):
        recompute(env, rec["org_id"])


class Team(_Register):
    _name = "orgs.team"
    _description = "عضو فريق السلامة"
    _rec_name = "full_name"
    _order = "org_id, team_role desc, full_name"
    org_id = Many2one("orgs.org", "المؤسسة", required=True)
    full_name = Char("الاسم", required=True)
    team_role = Selection([("representative", "الممثل (مسؤول السلامة)"), ("member", "عضو")], "الدور", default="member")
    position = Char("الخطة", list=False)
    phone = Char("الهاتف", encrypted=True, search=False, list=False)
    last_training_on = Date("آخر تكوين")
    training_valid_months = Integer("صلاحية التكوين (شهر)", default=24, list=False)
    training_status = Selection([("valid", "ساري"), ("expiring", "ينتهي قريبا"), ("expired", "منتهٍ"), ("unknown", "غير معروف")], "التكوين",
                                readonly=True)
    training_expires_on = Date("ينتهي التكوين في", readonly=True)
    _computed = ("training_status", "training_expires_on", "phone")

    @classmethod
    def _clean(cls, env, vals, rec):
        if vals.get("team_role") == "representative":
            t = env.table(cls._name)
            q = sa.select(t.c.id).where((t.c.org_id == vals["org_id"]) & (t.c.team_role == "representative"))
            if rec:
                q = q.where(t.c.id != rec["id"])
            if env.c.execute(q).first():
                raise UserError("للمؤسسة ممثل واحد", 409)
        if vals.get("phone") not in (None, ""):
            p = normalize_phone(str(vals["phone"]))
            if p is None:
                raise UserError("الهاتف: 8 أرقام أو +216", 400)
            vals["phone"] = p
        months = int(vals.get("training_valid_months") or 24)
        if not 1 <= months <= 120:
            raise UserError("صلاحية التكوين من 1 إلى 120 شهرا", 400)
        last = _date(vals.get("last_training_on"))
        if last and last > today_tn(env):
            raise UserError("تاريخ التكوين في الماضي", 400)
        vals["training_status"], vals["training_expires_on"] = training_status(last, months, today_tn(env))
        return vals


class Hazmat(_Register):
    _name = "orgs.hazmat"
    _description = "مادة خطرة"
    _rec_name = "name"
    _order = "org_id, name"
    org_id = Many2one("orgs.org", "المؤسسة", required=True)
    name = Char("المادة", required=True)
    un_number = Char("رقم الأمم المتحدة")
    hazard_class = Char("صنف الخطر", list=False)
    quantity = Float("الكمية", required=True)
    unit = Selection(UNITS, "الوحدة", default="kg")
    storage_location = Char("مكان الخزن", list=False)
    sds = Selection(YES_NO, "بطاقة السلامة مودَعة", default="no")

    @classmethod
    def _clean(cls, env, vals, rec):
        if vals.get("un_number") and not re.fullmatch(r"\d{4}", str(vals["un_number"])):
            raise UserError("رقم الأمم المتحدة: 4 أرقام", 400)
        if vals.get("quantity") in (None, "") or float(vals["quantity"]) <= 0:
            raise UserError("الكمية أكبر من 0", 400)
        return vals


class Equipment(_Register):
    _name = "orgs.equipment"
    _description = "معدات إطفاء"
    _rec_name = "kind"
    _order = "org_id, kind"
    org_id = Many2one("orgs.org", "المؤسسة", required=True)
    kind = Selection(EQUIPMENT, "المعدات", required=True)
    count = Integer("العدد", default=1)
    location = Char("المكان", list=False)
    last_maintenance_on = Date("آخر صيانة")
    maintenance_interval_months = Integer("الصيانة كل (شهر)", default=12, list=False)
    status = Selection([("ok", "سليمة"), ("due_soon", "صيانة قريبة"), ("overdue", "صيانة متأخرة"), ("unknown", "غير معروف")], "الصيانة", readonly=True)
    due_on = Date("الصيانة القادمة", readonly=True)
    _computed = ("status", "due_on")

    @classmethod
    def _clean(cls, env, vals, rec):
        if not 1 <= int(vals.get("count") or 0) <= 100000:
            raise UserError("العدد من 1", 400)
        months = int(vals.get("maintenance_interval_months") or 12)
        if not 1 <= months <= 120:
            raise UserError("الصيانة من 1 إلى 120 شهرا", 400)
        last = _date(vals.get("last_maintenance_on"))
        if last and last > today_tn(env):
            raise UserError("تاريخ الصيانة في الماضي", 400)
        vals["status"], vals["due_on"] = maintenance_status(last, months, today_tn(env))
        return vals


# ================================================================ the safety certificate
class Certificate(Model):
    _name = "orgs.certificate"
    _description = "شهادة السلامة"
    _rec_name = "code"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    org_id = Many2one("orgs.org", "المؤسسة", required=True)
    code = Char("الرمز", readonly=True)
    status = Selection([("submitted", "مطلوبة"), ("approved", "سارية"), ("rejected", "مرفوضة"), ("superseded", "عوّضتها أخرى"),
                        ("revoked", "مسحوبة"), ("expired", "منتهية")], "الحالة", readonly=True,
                       transitions={k: [] for k in ("submitted", "approved", "rejected", "superseded", "revoked", "expired")}, default="submitted")
    certified = Text("ما شُهد عليه", readonly=True)
    missing = Char("الناقص عند الطلب", readonly=True, list=False)
    fingerprint = Char("البصمة SHA-256", readonly=True, list=False)
    valid_until = Date("صالحة إلى", readonly=True)
    changes = Text("ما تغيّر منذ الشهادة", readonly=True)
    reason = Char("سبب القرار", readonly=True, list=False)
    requested_by = Char("طلبها", readonly=True, list=False)
    reviewed_by = Char("قرّرها", readonly=True, list=False)
    reminded = Selection([("none", "—"), ("90", "قبل 90 يوما"), ("30", "قبل 30 يوما")], "التذكير", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _org_scope(env, env.table(cls._name).c.org_id)

    @classmethod
    def on_create(cls, env, vals):
        org = _writes(env, vals.get("org_id"))
        if org["status"] != "active":
            raise UserError("مؤسسة غير نشطة", 409)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.org_id == org["id"]) & (t.c.status == "submitted"))).first():
            raise UserError("طلب في المراجعة", 409)
        year = today_tn(env).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.code.like(f"CS-{year}-%"))).scalar() + 1
        snap = snapshot(env, org["id"])
        vals.update(code=f"CS-{year}-{n:04d}", status="submitted", certified=describe(snap), missing=org["missing"], fingerprint=fingerprint(snap),
                    requested_by=env.user.name, reminded="none", governorate_id=org["governorate_id"])
        env._orgs_snap = snap
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.create("orgs.snapshot", {"_system": True, "certificate_id": rec["id"], "data": json.dumps(env._orgs_snap, ensure_ascii=False, default=str)})

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("الشهادة كما طُلبت: تُقرَّر بأزرارها", 409)

    @action("الموافقة", states=["submitted"], params=[{"name": "valid_until", "string": "صالحة إلى", "kind": "date", "required": True}])
    def approve(cls, env, rec, valid_until):
        _room(env, rec["governorate_id"])
        if rec["missing"]:
            raise UserError(f"ينقص: {rec['missing']}", 409)
        d = _date(valid_until)
        today = today_tn(env)
        if d <= today or d > add_months(today, 12 * CERTIFICATE_MAX_YEARS):
            raise UserError(f"الصلاحية في المستقبل و{CERTIFICATE_MAX_YEARS} سنوات على الأكثر", 400)
        t = env.table(cls._name)
        for old in env.c.execute(sa.select(t.c.id).where((t.c.org_id == rec["org_id"]) & (t.c.status == "approved"))).fetchall():
            env.set_state(cls._name, old.id, "superseded", rec["code"], check=False)
        env.write(cls._name, rec["id"], {"valid_until": d, "reviewed_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "approved", f"صالحة إلى {d}", check=False)
        env.write("orgs.org", rec["org_id"], {"certificate_state": "valid"}, hooks=False)
        env.post("orgs.org", rec["org_id"], "certificate", f"شهادة السلامة {rec['code']} صالحة إلى {d}")

    @action("الرفض", states=["submitted"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        _room(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"reason": reason, "reviewed_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "rejected", reason, check=False)

    @action("السحب", states=["approved"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def revoke(cls, env, rec, reason):
        _room(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "revoked", reason, check=False)
        env.write("orgs.org", rec["org_id"], {"certificate_state": "none"}, hooks=False)

    @action("مقارنة بالوضع الحالي", states=["approved"])
    def compare(cls, env, rec):
        n = compare_certificate(env, rec)
        env.post(cls._name, rec["id"], "compare", f"التغييرات منذ الشهادة: {n}" if n else "لا تغيير منذ الشهادة")


def describe(s):
    o, c = s["org"], s["classification"]
    rep, members = _team(s)
    parts = [f"{o['name']} ({o['identifier'] or '—'})", f"{dict(KINDS).get(o['kind'], o['kind'])}",
             f"{dict(FAMILIES)[c['family']]}" + (f" صنف {c['category']}" if c["category"] else ""),
             f"الاستيعاب {o['capacity'] or 0}، {o['floors'] or 0} طوابق، {o['height_m'] or 0} م",
             f"الممثل: {rep or '—'}، الأعضاء: {members}", f"المواد الخطرة: {len(s['hazmat'])}",
             f"المعدات: {sum(int(e['count']) for e in s['equipment'])}", f"نقاط التجمع: {len(s['features'])}"]
    return "؛ ".join(parts)


class Snapshot(Model):
    """The certified declaration of a certificate, kept as it was (read by the comparison and the visit's grid)."""
    _name = "orgs.snapshot"
    _description = "التصريح المشهود عليه"
    _rec_name = "certificate_id"
    _delete = "nobody"
    certificate_id = Many2one("orgs.certificate", "الشهادة", readonly=True)
    data = Text("التصريح", readonly=True)

    @classmethod
    def scope(cls, env):
        c = env.table("orgs.certificate")
        cond = _org_scope(env, c.c.org_id)
        return None if cond is None else env.table(cls._name).c.certificate_id.in_(sa.select(c.c.id).where(cond))

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُحفظ مع الشهادة", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("كما شُهد عليه", 409)


def certified_of(env, cert_id):
    s = env.table("orgs.snapshot")
    r = env.c.execute(sa.select(s.c.data).where(s.c.certificate_id == cert_id)).first()
    return json.loads(r.data) if r else None


def compare_certificate(env, cert):
    changes = certificate_changes(certified_of(env, cert["id"]) or {}, snapshot(env, cert["org_id"]))
    env.write("orgs.certificate", cert["id"], {"changes": changes_text(changes)}, hooks=False)
    if cert["status"] == "approved":
        env.write("orgs.org", cert["org_id"], {"certificate_state": "changed" if changes else "valid"}, hooks=False)
    return len(changes)


# ================================================================ prevention visits
class Visit(Model):
    _name = "orgs.visit"
    _description = "زيارة وقاية"
    _rec_name = "ref"
    _order = "id desc"
    _workflow = "status"
    _delete = "nobody"
    org_id = Many2one("orgs.org", "المؤسسة", required=True)
    ref = Char("المرجع", readonly=True)
    origin = Selection([("request", "بطلب المؤسسة"), ("scheduled", "برمجتها الغرفة")], "المصدر", readonly=True)
    status = Selection([("requested", "مطلوبة"), ("scheduled", "مبرمجة"), ("inspected", "عوينت"), ("decided", "قُرّرت"), ("cancelled", "ملغاة")],
                       "الحالة", readonly=True, transitions={k: [] for k in ("requested", "scheduled", "inspected", "decided", "cancelled")},
                       default="requested")
    planned_on = Date("التاريخ")
    inspector = Char("المعاين")
    conform = Integer("مطابق", readonly=True)
    nonconform = Integer("غير مطابق", readonly=True)
    not_checked = Integer("لم يُعاين", readonly=True, list=False)
    suggested = Selection([("approved", "موافقة"), ("approved_with_reservations", "موافقة بتحفظات")], "القرار المقترح", readonly=True, list=False)
    decision = Selection([("approved", "موافقة"), ("approved_with_reservations", "موافقة بتحفظات"), ("refused", "رفض")], "القرار", readonly=True)
    decision_reason = Char("سبب القرار", readonly=True, list=False)
    next_visit_on = Date("الزيارة القادمة", readonly=True, list=False)
    changes = Text("ما تغيّر منذ الشهادة", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _org_scope(env, env.table(cls._name).c.org_id)

    @classmethod
    def on_create(cls, env, vals):
        org = _writes(env, vals.get("org_id"))
        if org["status"] != "active":
            raise UserError("مؤسسة غير نشطة", 409)
        t = env.table(cls._name)
        if env.c.execute(sa.select(t.c.id).where((t.c.org_id == org["id"]) & t.c.status.in_(["requested", "scheduled", "inspected"]))).first():
            raise UserError("زيارة مفتوحة لهذه المؤسسة", 409)
        mine = my_org(env) == org["id"]
        d = _date(vals.get("planned_on"))
        if not mine and d is None:
            raise UserError("تاريخ الزيارة", 400)
        if d and d < today_tn(env):
            raise UserError("التاريخ اليوم أو بعده", 400)
        year = today_tn(env).year
        n = env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.ref.like(f"PV-{year}-%"))).scalar() + 1
        vals.update(ref=f"PV-{year}-{n:04d}", origin="request" if mine else "scheduled", status="requested" if mine else "scheduled",
                    governorate_id=org["governorate_id"])
        if mine:
            vals.update(planned_on=None, inspector=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _room(env, rec["governorate_id"])
        if rec["status"] not in ("scheduled",) or set(vals) - {"planned_on", "inspector"}:
            raise UserError("الزيارة تُتابَع بأزرارها", 409)
        return vals

    @action("برمجة", states=["requested"], params=[{"name": "planned_on", "string": "التاريخ", "kind": "date", "required": True},
                                                    {"name": "inspector", "string": "المعاين", "kind": "text"}])
    def schedule(cls, env, rec, planned_on, inspector=None):
        _room(env, rec["governorate_id"])
        d = _date(planned_on)
        if d < today_tn(env):
            raise UserError("التاريخ اليوم أو بعده", 400)
        env.write(cls._name, rec["id"], {"planned_on": d, "inspector": inspector}, hooks=False)
        env.set_state(cls._name, rec["id"], "scheduled", f"يوم {d}", check=False)

    @action("بدء المعاينة", states=["scheduled"])
    def start(cls, env, rec):
        _room(env, rec["governorate_id"])
        f = env.table("orgs.finding")
        if env.c.execute(sa.select(f.c.id).where(f.c.visit_id == rec["id"])).first():
            raise UserError("بدأت المعاينة", 409)
        c = env.table("orgs.certificate")
        cert = env.c.execute(sa.select(c).where((c.c.org_id == rec["org_id"]) & (c.c.status == "approved"))).first()
        declared = (certified_of(env, cert.id) if cert else None) or snapshot(env, rec["org_id"])
        site = dict(SITE_CHECKS)
        for pos, (key, section, value) in enumerate(prevention_checklist(declared), 1):
            label = site.get(key.split(".", 1)[1]) if section == "site" else FIELD_LABELS.get(key.split(".", 1)[1], dict(EQUIPMENT).get(key.split(".", 1)[1], key))
            env.create("orgs.finding", {"_system": True, "visit_id": rec["id"], "position": pos, "key": key, "section": section, "label": label,
                                        "declared": None if value is None else (("نعم" if value else "لا") if isinstance(value, bool) else str(value)),
                                        "governorate_id": rec["governorate_id"]})
        if cert:
            env.write(cls._name, rec["id"], {"changes": changes_text(certificate_changes(declared, snapshot(env, rec["org_id"])))}, hooks=False)

    @action("إنهاء المعاينة", states=["scheduled"])
    def inspected(cls, env, rec):
        _room(env, rec["governorate_id"])
        f = env.table("orgs.finding")
        rows = env.c.execute(sa.select(f.c.result).where(f.c.visit_id == rec["id"])).fetchall()
        if not rows:
            raise UserError("ابدأ المعاينة أولا", 409)
        count = {k: sum(1 for r in rows if (r.result or "not_checked") == k) for k in ("conform", "nonconform", "not_checked")}
        org = env.get("orgs.org", rec["org_id"])
        suggested = "approved" if count["nonconform"] == 0 and not org["missing"] else "approved_with_reservations"
        env.write(cls._name, rec["id"], {**count, "suggested": suggested}, hooks=False)
        env.set_state(cls._name, rec["id"], "inspected", f"مطابق {count['conform']}، غير مطابق {count['nonconform']}، لم يُعاين {count['not_checked']}",
                      check=False)

    @action("القرار", states=["inspected"], params=[
        {"name": "decision", "string": "القرار", "kind": "selection", "required": True,
         "options": [["approved", "موافقة"], ["approved_with_reservations", "موافقة بتحفظات"], ["refused", "رفض"]]},
        {"name": "reason", "string": "السبب", "kind": "text"},
        {"name": "next_months", "string": "الزيارة القادمة بعد (شهر)", "kind": "integer"}])
    def decide(cls, env, rec, decision, reason=None, next_months=None):
        _room(env, rec["governorate_id"])
        if decision not in ("approved", "approved_with_reservations", "refused"):
            raise UserError("القرار", 400)
        if decision == "refused" and not (reason or "").strip():
            raise UserError("سبب الرفض", 400)
        r = env.table("orgs.reservation")
        n = env.c.execute(sa.select(sa.func.count()).select_from(r).where(r.c.visit_id == rec["id"])).scalar()
        if decision == "approved_with_reservations" and not n:
            raise UserError("أضف التحفظات بآجالها قبل القرار", 400)
        if decision != "approved_with_reservations" and n:
            raise UserError("التحفظات للموافقة بتحفظات وحدها", 400)
        months = int(next_months or 12)
        if not 1 <= months <= 60:
            raise UserError("الزيارة القادمة من 1 إلى 60 شهرا", 400)
        env.write(cls._name, rec["id"], {"decision": decision, "decision_reason": reason, "next_visit_on": add_months(today_tn(env), months)}, hooks=False)
        env.set_state(cls._name, rec["id"], "decided", dict(cls._fields["decision"].options)[decision], check=False)
        env.post("orgs.org", rec["org_id"], "prevention", f"زيارة الوقاية {rec['ref']}: {dict(cls._fields['decision'].options)[decision]}")

    @action("إلغاء", states=["requested", "scheduled"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def cancel(cls, env, rec, reason):
        if my_org(env) != rec["org_id"]:
            _room(env, rec["governorate_id"])
        env.set_state(cls._name, rec["id"], "cancelled", reason, check=False)


class Finding(Model):
    _name = "orgs.finding"
    _description = "بند المعاينة"
    _rec_name = "label"
    _order = "visit_id desc, position"
    _delete = "nobody"
    visit_id = Many2one("orgs.visit", "الزيارة", readonly=True)
    position = Integer("الترتيب", readonly=True, list=False)
    key = Char("المفتاح", readonly=True, list=False)
    section = Selection(list(SECTION_LABELS.items()), "القسم", readonly=True)
    label = Char("البند", readonly=True)
    declared = Char("المصرَّح به", readonly=True)
    result = Selection([("conform", "مطابق"), ("nonconform", "غير مطابق"), ("not_checked", "لم يُعاين")], "النتيجة")
    observed = Char("المعاين")
    note = Char("ملاحظة", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        if my_org(env):
            v = env.table("orgs.visit")
            return env.table(cls._name).c.visit_id.in_(sa.select(v.c.id).where((v.c.org_id == my_org(env)) & (v.c.status == "decided")))
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("البنود من تصريح المؤسسة", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        v = env.get("orgs.visit", rec["visit_id"])
        _room(env, v["governorate_id"])
        if v["status"] != "scheduled":
            raise UserError("انتهت المعاينة", 409)
        if set(vals) - {"result", "observed", "note"}:
            raise UserError("المصرَّح به كما هو", 409)
        return vals


class Reservation(Model):
    _name = "orgs.reservation"
    _description = "تحفظ"
    _rec_name = "text"
    _order = "due_on, id"
    _kanban = "state"
    _delete = "nobody"
    visit_id = Many2one("orgs.visit", "الزيارة", required=True)
    org_id = Many2one("orgs.org", "المؤسسة", readonly=True)
    text = Char("التحفظ", required=True)
    due_on = Date("الأجل", required=True)
    response = Text("ردّ المؤسسة", readonly=True)
    responded = Selection(YES_NO, "ردّت", readonly=True, list=False)
    lifted = Selection(YES_NO, "رُفع", readonly=True, list=False)
    state = Selection([("open", "مفتوح"), ("responded", "ردّت المؤسسة"), ("overdue", "فات أجله"), ("lifted", "رُفع")], "الحالة", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _org_scope(env, env.table(cls._name).c.org_id)

    @classmethod
    def on_create(cls, env, vals):
        v = env.get("orgs.visit", vals.get("visit_id"), scoped=True)
        if v is None:
            raise UserError("الزيارة غير موجودة", 404)
        _room(env, v["governorate_id"])
        if v["status"] != "inspected":
            raise UserError("التحفظات بعد المعاينة وقبل القرار", 409)
        d = _date(vals.get("due_on"))
        if d is None or d <= today_tn(env) or d > add_months(today_tn(env), RESERVATION_MAX_MONTHS):
            raise UserError(f"الأجل في المستقبل و{RESERVATION_MAX_MONTHS} شهرا على الأكثر", 400)
        t = env.table(cls._name)
        if env.c.execute(sa.select(sa.func.count()).select_from(t).where(t.c.visit_id == v["id"])).scalar() >= 50:
            raise UserError("50 تحفظا على الأكثر", 409)
        vals.update(org_id=v["org_id"], governorate_id=v["governorate_id"], responded="no", lifted="no", state="open", response=None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("التحفظ يُتابَع بأزراره", 409)

    @action("الردّ", when={"lifted": ["no"]}, params=[{"name": "response", "string": "ما أُنجز", "kind": "text", "required": True}])
    def respond(cls, env, rec, response):
        if my_org(env) != rec["org_id"]:
            raise UserError("تردّ المؤسسة", 403)
        env.write(cls._name, rec["id"], {"response": response, "responded": "yes",
                                         "state": reservation_state(rec["due_on"], True, False, today_tn(env))}, hooks=False)

    @action("رفع التحفظ", when={"lifted": ["no"]})
    def lift(cls, env, rec):
        _room(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"lifted": "yes", "state": "lifted"}, hooks=False)
        env.post("orgs.visit", rec["visit_id"], "reservation", f"رُفع التحفظ: {rec['text']}")


# ================================================================ the daily job
def tick(env):
    """Every day: the trainings and the maintenance by today's date, the readiness; the reservations past their date;
    the certificates reminded 90 and 30 days before their end, expired after it, and compared with the declaration."""
    today = today_tn(env)
    out = {"reminded": 0, "expired": 0, "changed": 0, "overdue": 0}
    orgs = set()
    t = env.table("orgs.team")
    for r in env.c.execute(sa.select(t.c.id, t.c.org_id, t.c.last_training_on, t.c.training_valid_months, t.c.training_status)).fetchall():
        st, exp = training_status(r.last_training_on, r.training_valid_months or 24, today)
        if st != r.training_status:
            env.write("orgs.team", r.id, {"training_status": st, "training_expires_on": exp}, hooks=False)
            orgs.add(r.org_id)
    e = env.table("orgs.equipment")
    for r in env.c.execute(sa.select(e.c.id, e.c.org_id, e.c.last_maintenance_on, e.c.maintenance_interval_months, e.c.status)).fetchall():
        st, due = maintenance_status(r.last_maintenance_on, r.maintenance_interval_months or 12, today)
        if st != r.status:
            env.write("orgs.equipment", r.id, {"status": st, "due_on": due}, hooks=False)
            orgs.add(r.org_id)
    for oid in orgs:
        recompute(env, oid)
    rv = env.table("orgs.reservation")
    for r in env.c.execute(sa.select(rv.c.id, rv.c.due_on, rv.c.responded, rv.c.lifted, rv.c.state)).fetchall():
        st = reservation_state(r.due_on, r.responded == "yes", r.lifted == "yes", today)
        if st != r.state:
            env.write("orgs.reservation", r.id, {"state": st}, hooks=False)
            out["overdue"] += st == "overdue"
    c = env.table("orgs.certificate")
    for r in env.c.execute(sa.select(c).where(c.c.status == "approved")).fetchall():
        cert = dict(r._mapping)
        left = (cert["valid_until"] - today).days
        if left < 0:
            env.set_state("orgs.certificate", cert["id"], "expired", None, check=False)
            env.write("orgs.org", cert["org_id"], {"certificate_state": "expired"}, hooks=False)
            out["expired"] += 1
            continue
        step = "30" if left <= 30 else "90" if left <= 90 else None
        if step and cert["reminded"] != step and not (step == "90" and cert["reminded"] == "30"):
            env.write("orgs.certificate", cert["id"], {"reminded": step}, hooks=False)
            env.post("orgs.org", cert["org_id"], "certificate", f"تنتهي شهادة السلامة {cert['code']} بعد {left} يوما: اطلب تجديدها")
            out["reminded"] += 1
        out["changed"] += bool(compare_certificate(env, cert))
    return out
