"""نظم المعلومات الجغرافية ومناطق الخطر: مناطق الخطر، أماكن الغرف، والمسح الميداني بطبقاته ونقاطه وتعارضاته.

The depth of the e-Himaya field survey (services/api/app/modules/survey, FS1) and of the saved places of the rooms
(modules/places), rebuilt as an independent system:

* A survey layer (hotels, blue points, hospitals, schools, or a card of its own) with its merge radius, the accuracy
  it accepts and its card fields; open, closed, published by version; shown or not on the interactive map.
* Captures sent from the field as they are: the server sets aside a capture weaker than the layer's accuracy (it
  confirms nothing until accepted), checks the card (required fields, numbers within bounds, lists, stars, yes/no),
  and merges it into the nearest point of the layer within the radius (place = mean weighted by 1/accuracy², a point
  approved or kept apart by a decision does not move), or opens a new point.
* A point is «proposed» by one agent and «confirmed» by two or more; the layer's manager approves or rejects it; its
  governorate, delegation and sector come from its place.
* The table of conflicts: a point of another layer within the radius, two points of one layer at a borderline distance
  (0.9 R to 1.1 R), values that differ between merged captures. A conflict has a key: once settled, the same key is
  never raised again («both are right» stays settled; «same place» merges the two points).
* The saved places of each room on its map, and the hazard zones of each governorate.
"""

import math
from collections import Counter

import sqlalchemy as sa

from ehimaya import geo
from ehimaya.env import UserError
from ehimaya.orm import Boolean, Char, Datetime, Float, Integer, Json, Many2one, Model, Selection, Text, action

CENTRAL = "central"
R_EARTH = 6_371_000.0
BORDER_LOW, BORDER_HIGH = 0.9, 1.1
KINDS = {"cross": "طبقتان في مكان واحد", "border": "مسافة حدّية في الطبقة", "values": "قيم مختلفة"}
FIELD_TYPES = ("text", "number", "list", "stars", "yesno", "photo", "phone")
NO_DIFF_TYPES = ("photo",)


def _f(key, label, type_="text", **kw):
    return {"key": key, "label": label, "type": type_, "options": kw.get("options", []), "min": kw.get("min"),
            "max": kw.get("max"), "required": kw.get("required", False)}


BASE_FIELDS = [_f("name", "الاسم", required=True), _f("address", "العنوان")]
TEMPLATES = {
    "hotels": {"name": "الفنادق والنُّزل", "radius_m": 20, "fields": [
        _f("name", "اسم النزل", required=True), _f("stars", "عدد النجوم", "stars", min=1, max=5),
        _f("capacity", "طاقة الاستيعاب (سرير)", "number", min=0, max=10000), _f("floors", "عدد الطوابق", "number", min=0, max=80),
        _f("evacuation_plan", "مخطط إخلاء معلّق", "yesno"), _f("phone", "الهاتف", "phone"), _f("address", "العنوان"),
        _f("photo", "صورة الواجهة", "photo")]},
    "blue_points": {"name": "النقاط الزرقاء", "radius_m": 50, "fields": [
        _f("name", "التسمية", required=True),
        _f("state", "الحالة", "list", options=["صالحة", "معطّبة", "مغلقة"], required=True),
        _f("connection", "نوع الربط", "list", options=["فوهة حريق", "خزان", "حنفية عمومية", "بئر"]),
        _f("pressure", "الضغط (بار)", "number", min=0, max=20), _f("address", "العنوان"), _f("photo", "صورة", "photo")]},
    "hospitals": {"name": "المستشفيات", "radius_m": 40, "fields": [
        _f("name", "اسم المؤسسة", required=True), _f("beds", "عدد الأسرّة", "number", min=0, max=5000),
        _f("emergency", "قسم استعجالي", "yesno"), _f("helipad", "مهبط مروحية", "yesno"), _f("phone", "الهاتف", "phone"),
        _f("address", "العنوان")]},
    "schools": {"name": "المؤسسات التربوية", "radius_m": 30, "fields": [
        _f("name", "اسم المؤسسة", required=True),
        _f("level", "المستوى", "list", options=["ابتدائي", "إعدادي", "ثانوي", "جامعي"]),
        _f("pupils", "عدد التلاميذ", "number", min=0, max=20000), _f("shelter", "يصلح مأوى", "yesno"),
        _f("phone", "الهاتف", "phone"), _f("address", "العنوان")]},
}
TEMPLATE_CHOICES = [(k, v["name"]) for k, v in TEMPLATES.items()] + [("custom", "بطاقة خاصة")]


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


def distance_m(lat1, lon1, lat2, lon2):
    la1, lo1, la2, lo2 = map(math.radians, (lat1, lon1, lat2, lon2))
    h = math.sin((la2 - la1) / 2) ** 2 + math.cos(la1) * math.cos(la2) * math.sin((lo2 - lo1) / 2) ** 2
    return 2 * R_EARTH * math.asin(min(1.0, math.sqrt(h)))


def weight(accuracy_m):
    return 1.0 / max(float(accuracy_m or 1), 1.0) ** 2


def where(env, lat, lon):
    """The governorate of a place in Tunisia, or a refusal: a point outside the country is a mistake."""
    if lat is None or lon is None:
        raise UserError("مطلوب: الموقع", 400)
    w = geo.locate(env.P, float(lat), float(lon))
    if not w:
        raise UserError("الموقع خارج تراب الجمهورية", 400)
    return w["governorate_id"][0]


def _norm(v):
    return " ".join(str(v).split()).casefold()


def check_values(fields, values):
    """The card of a capture: required fields, numbers within bounds, lists, stars, yes/no. Returns clean values."""
    values = dict(values or {})
    out = {}
    for f in fields:
        k, v = f["key"], values.get(f["key"])
        if v in (None, "", []):
            if f.get("required"):
                raise UserError(f"مطلوب: {f['label']}", 400)
            continue
        t = f.get("type", "text")
        if t in ("number", "stars"):
            try:
                v = float(v)
            except (TypeError, ValueError):
                raise UserError(f"{f['label']}: رقم", 400) from None
            v = int(v) if v.is_integer() else v
            if (f.get("min") is not None and v < f["min"]) or (f.get("max") is not None and v > f["max"]):
                raise UserError(f"{f['label']}: بين {f.get('min')} و{f.get('max')}", 400)
        elif t == "list" and v not in f.get("options", []):
            raise UserError(f"{f['label']}: اختر من القائمة", 400)
        elif t == "yesno":
            if v not in (True, False, "yes", "no", "نعم", "لا"):
                raise UserError(f"{f['label']}: نعم أو لا", 400)
            v = v in (True, "yes", "نعم")
        else:
            v = " ".join(str(v).split())[:500]
        out[k] = v
    return out


def merged_values(rows, fields):
    """The values of a point from its captures (the most frequent, the latest on a tie) and the keys that differ."""
    no_diff = {f["key"] for f in fields if f.get("type") in NO_DIFF_TYPES}
    keys = []
    for r in rows:
        keys += [k for k in r if k not in keys]
    out, differ = {}, []
    for k in keys:
        seen = [r[k] for r in rows if r.get(k) not in (None, "", [])]
        if not seen:
            continue
        counts = Counter(_norm(v) for v in seen)
        best = max(counts.values())
        out[k] = next(v for v in reversed(seen) if counts[_norm(v)] == best)
        if len(counts) > 1 and k not in no_diff:
            differ.append(k)
    return out, differ


# ---------------------------------------------------------------- hazard zones
class HazardZone(Model):
    _name = "gis.hazard_zone"
    _description = "منطقة خطر"
    _rec_name = "name"
    _order = "governorate_id, name"
    name = Char("المنطقة", required=True)
    kind = Selection([("flood", "فيضان"), ("fire", "حريق غابات"), ("landslide", "انزلاق"), ("industrial", "صناعي")], "الخطر")
    level = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("orange", "برتقالي"), ("red", "أحمر")], "الدرجة",
                      default="green")
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    area_km2 = Float("المساحة كم²")
    note = Text("ملاحظة", list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, env, vals):
        if vals.get("area_km2") is not None and float(vals["area_km2"]) < 0:
            raise UserError("المساحة لا تكون سالبة", 400)
        if "governorate_id" in vals and not is_central(env) and vals["governorate_id"] != my_gov(env):
            raise UserError("تسجّل الولاية مناطق خطرها", 403)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.get("governorate_id") and not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._check(env, vals)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._check(env, vals)
        return vals

    @classmethod
    def after_write(cls, env, rec, old):
        if rec.get("level") != old.get("level"):
            lv = dict(cls._fields["level"].options)
            env.post(cls._name, rec["id"], "level", f"الدرجة: {lv.get(old.get('level'), '—')} ← {lv.get(rec['level'])}")


# ---------------------------------------------------------------- saved places of the rooms
class Place(Model):
    _name = "gis.place"
    _description = "مكان محفوظ"
    _rec_name = "name"
    _order = "name"
    name = Char("المكان", required=True)
    kind = Selection([("important", "مهم"), ("critical", "حساس"), ("other", "آخر")], "الصنف", default="important")
    note = Text("ملاحظة", list=False)
    lat = Float("خط العرض")
    lon = Float("خط الطول")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    delegation_id = Many2one("base.delegation", "المعتمدية", readonly=True)
    sector_id = Many2one("base.sector", "العمادة", readonly=True, list=False)
    saved_by = Char("حفظه", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        gid = where(env, vals.get("lat"), vals.get("lon"))
        if not is_central(env) and gid != my_gov(env):
            raise UserError("تحفظ الغرفة أماكن ولايتها", 403)
        vals["name"] = " ".join((vals.get("name") or "").split())[:200]
        vals["saved_by"] = env.user.name
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        if "lat" in vals or "lon" in vals:
            gid = where(env, vals.get("lat", rec["lat"]), vals.get("lon", rec["lon"]))
            if not is_central(env) and gid != my_gov(env):
                raise UserError("المكان يبقى في ولاية الغرفة", 403)
            vals.setdefault("lat", rec["lat"])
            vals.setdefault("lon", rec["lon"])
        return vals


# ---------------------------------------------------------------- survey layers
class Layer(Model):
    _name = "gis.survey_campaign"
    _description = "طبقة مسح ميداني"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "state"
    _delete = "admin"
    name = Char("الطبقة", required=True)
    template = Selection(TEMPLATE_CHOICES, "النوع", default="custom", help="يحدد البطاقة ومسافة الدمج الأولى")
    radius_m = Integer("مسافة الدمج (م)", help="لقطتان أقرب من هذه المسافة نقطة واحدة")
    accuracy_m = Integer("الدقة المقبولة (م)", default=30, help="لقطة أضعف منها تُعزل حتى تُقبل")
    fields = Json("حقول البطاقة", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", help="فارغة: طبقة وطنية للإدارة المركزية")
    shown = Boolean("على الخريطة التفاعلية", help="طبقة اختيارية في الخريطة، دون حذف مصدرها")
    state = Selection([("open", "مفتوحة للمسح"), ("closed", "مغلقة"), ("published", "منشورة")], "الحالة",
                      transitions={"open": ["closed"], "closed": ["open"], "published": ["open"]}, default="open")
    published_version = Integer("الإصدار المنشور", readonly=True)
    published_at = Datetime("نُشرت", readonly=True, list=False)
    points_count = Integer("النقاط", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        t = env.table(cls._name)
        return sa.or_(t.c.governorate_id == my_gov(env), t.c.governorate_id.is_(None))

    @classmethod
    def _own(cls, env, rec):
        if not is_central(env) and rec.get("governorate_id") != my_gov(env):
            raise UserError("الطبقة الوطنية للإدارة المركزية", 403)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            if vals.get("governorate_id") in (None, my_gov(env)):
                vals["governorate_id"] = my_gov(env)
            else:
                raise UserError("تفتح الولاية طبقاتها", 403)
        tpl = TEMPLATES.get(vals.get("template"))
        if not vals.get("fields"):
            vals["fields"] = tpl["fields"] if tpl else BASE_FIELDS
        vals["radius_m"] = int(vals.get("radius_m") or (tpl["radius_m"] if tpl else 50))
        cls._valid(vals)
        vals.update(state="open", published_version=0, points_count=0)
        return vals

    @staticmethod
    def _valid(vals):
        if "radius_m" in vals and not 5 <= int(vals["radius_m"] or 0) <= 500:
            raise UserError("مسافة الدمج بين 5 و500 م", 400)
        if "accuracy_m" in vals and not 3 <= int(vals["accuracy_m"] or 0) <= 200:
            raise UserError("الدقة المقبولة بين 3 و200 م", 400)
        if "fields" in vals:
            fs = vals["fields"]
            if not isinstance(fs, list) or not fs:
                raise UserError("حقول البطاقة: قائمة", 400)
            keys = [f.get("key") for f in fs]
            if len(set(keys)) != len(keys) or "name" not in keys:
                raise UserError("حقول البطاقة: مفاتيح لا تتكرر، والاسم منها", 400)
            for f in fs:
                if f.get("type", "text") not in FIELD_TYPES:
                    raise UserError(f"نوع حقل غير معروف: {f.get('type')}", 400)
                if f.get("type") == "list" and not f.get("options"):
                    raise UserError(f"{f.get('label')}: قائمة دون خيارات", 400)

    @classmethod
    def on_write(cls, env, rec, vals):
        cls._own(env, rec)
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"] and not is_central(env):
            raise UserError("ولاية الطبقة للإدارة المركزية", 403)
        cls._valid(vals)
        return vals

    @classmethod
    def on_state(cls, env, rec, old, new, note):
        cls._own(env, rec)
        return {}

    @action("نشر الطبقة", states=["open", "closed"], confirm="تُنشر النقاط المعتمدة إصدارا جديدا؟")
    def publish(cls, env, rec):
        cls._own(env, rec)
        p = env.table("gis.survey_point")
        n = env.c.execute(sa.select(sa.func.count()).select_from(p).where(
            (p.c.campaign_id == rec["id"]) & (p.c.state == "approved"))).scalar()
        if not n:
            raise UserError("لا نقطة معتمدة للنشر", 409)
        v = (rec.get("published_version") or 0) + 1
        env.write(cls._name, rec["id"], {"published_version": v, "published_at": env.now}, hooks=False)
        env.set_state(cls._name, rec["id"], "published", f"الإصدار {v}: {n} نقطة معتمدة", check=False)


def layer_of(env, lid, scoped=True):
    lay = env.get("gis.survey_campaign", lid, scoped=scoped)
    if lay is None:
        raise UserError("الطبقة غير موجودة", 404)
    return lay


def _point_scope(env, t):
    if is_central(env):
        return None
    lay = env.table("gis.survey_campaign")
    return sa.or_(t.c.governorate_id == my_gov(env),
                  t.c.campaign_id.in_(sa.select(lay.c.id).where(lay.c.governorate_id == my_gov(env))))


# ---------------------------------------------------------------- points
class Point(Model):
    _name = "gis.survey_point"
    _description = "نقطة مسح"
    _rec_name = "name"
    _order = "campaign_id, number"
    _workflow = "state"
    _kanban = "state"
    _delete = "nobody"
    campaign_id = Many2one("gis.survey_campaign", "الطبقة", required=True)
    number = Integer("الرقم", readonly=True)
    name = Char("النقطة", readonly=True)
    lat = Float("خط العرض", readonly=True)
    lon = Float("خط الطول", readonly=True)
    accuracy_m = Float("أفضل دقة (م)", readonly=True, list=False)
    values = Json("البطاقة", readonly=True, list=False)
    differ = Char("حقول مختلفة بين اللقطات", readonly=True, list=False)
    confirmations = Integer("تأكيدات", readonly=True, help="أعوان مختلفون")
    origin = Selection([("field", "من الميدان"), ("hand", "باليد")], "المصدر", readonly=True, list=False)
    locked = Boolean("أبقاها قرار في مكانها", readonly=True, list=False)
    state = Selection([("proposed", "مقترحة"), ("confirmed", "مؤكدة"), ("approved", "معتمدة"), ("rejected", "مرفوضة")],
                      "الحالة", transitions={k: [] for k in ("proposed", "confirmed", "approved", "rejected")},
                      default="proposed")
    decided_by = Char("قرّرها", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    delegation_id = Many2one("base.delegation", "المعتمدية", readonly=True)
    sector_id = Many2one("base.sector", "العمادة", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _point_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        if vals.get("origin") != "field":
            raise UserError("النقاط تأتي من لقطات الميدان", 409)
        vals.update(state="proposed", confirmations=0, locked=False)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("النقطة تتغير بلقطاتها وبالقرار", 409)

    @action("اعتماد النقطة", states=["proposed", "confirmed"])
    def approve(cls, env, rec):
        Layer._own(env, layer_of(env, rec["campaign_id"]))
        env.write(cls._name, rec["id"], {"decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "approved", check=False)
        raise_conflicts(env, rec["id"])

    @action("رفض النقطة", states=["proposed", "confirmed", "approved"], danger=True,
            params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reject(cls, env, rec, reason):
        Layer._own(env, layer_of(env, rec["campaign_id"]))
        env.write(cls._name, rec["id"], {"decided_by": env.user.name}, hooks=False)
        env.set_state(cls._name, rec["id"], "rejected", reason, check=False)
        close_conflicts(env, rec["id"], "rejected")
        count_points(env, rec["campaign_id"])


# ---------------------------------------------------------------- captures
class Capture(Model):
    _name = "gis.capture"
    _description = "لقطة ميدانية"
    _rec_name = "id"
    _order = "id desc"
    _delete = "nobody"
    campaign_id = Many2one("gis.survey_campaign", "الطبقة", required=True)
    lat = Float("خط العرض")
    lon = Float("خط الطول")
    accuracy_m = Float("الدقة (م)")
    values = Json("البطاقة", list=False)
    agent = Char("العون", readonly=True)
    status = Selection([("ok", "مدمجة"), ("weak", "ضعيفة الدقة"), ("withdrawn", "مسحوبة")], "الحالة", readonly=True)
    point_id = Many2one("gis.survey_point", "النقطة", readonly=True, ondelete="SET NULL")
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _point_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        lay = layer_of(env, vals.get("campaign_id"))
        if lay["state"] != "open":
            raise UserError("الطبقة مغلقة للمسح", 409)
        gid = where(env, vals.get("lat"), vals.get("lon"))
        if lay.get("governorate_id") and gid != lay["governorate_id"]:
            raise UserError("اللقطة خارج ولاية الطبقة", 400)
        acc = float(vals.get("accuracy_m") or 0)
        if acc <= 0:
            raise UserError("مطلوب: دقة الموقع", 400)
        vals.update(values=check_values(lay["fields"] or BASE_FIELDS, vals.get("values")), agent=env.user.name,
                    governorate_id=gid, point_id=None,
                    status="weak" if acc > (lay.get("accuracy_m") or 30) else "ok")
        return vals

    @classmethod
    def after_create(cls, env, rec):
        if rec["status"] == "ok":
            merge_capture(env, rec)

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("اللقطة تُرسل كما هي ولا تُعدَّل", 409)

    @action("قبول اللقطة الضعيفة", when={"status": ["weak"]})
    def accept(cls, env, rec):
        layer_of(env, rec["campaign_id"])
        env.write(cls._name, rec["id"], {"status": "ok"}, hooks=False)
        env.post(cls._name, rec["id"], "accept", "قُبلت رغم ضعف دقتها")
        merge_capture(env, env.get(cls._name, rec["id"]))

    @action("سحب اللقطة", when={"status": ["ok", "weak"]}, danger=True)
    def withdraw(cls, env, rec):
        env.write(cls._name, rec["id"], {"status": "withdrawn", "point_id": None}, hooks=False)
        if rec.get("point_id"):
            rebuild_point(env, rec["point_id"])


def merge_capture(env, cap):
    """Into the nearest live point of the layer within the radius, or a new point."""
    lay = env.get("gis.survey_campaign", cap["campaign_id"])
    p = env.table("gis.survey_point")
    best, dist = None, None
    for r in env.c.execute(sa.select(p.c.id, p.c.lat, p.c.lon).where(
            (p.c.campaign_id == lay["id"]) & (p.c.state != "rejected"))).fetchall():
        d = distance_m(cap["lat"], cap["lon"], r.lat, r.lon)
        if d <= lay["radius_m"] and (dist is None or d < dist):
            best, dist = r.id, d
    if best is None:
        num = (env.c.execute(sa.select(sa.func.max(p.c.number)).where(p.c.campaign_id == lay["id"])).scalar() or 0) + 1
        best = env.create("gis.survey_point", {"campaign_id": lay["id"], "number": num, "lat": cap["lat"],
                                               "lon": cap["lon"], "origin": "field"})["id"]
    env.write("gis.capture", cap["id"], {"point_id": best}, hooks=False)
    rebuild_point(env, best)


def rebuild_point(env, pid):
    """The place, values and confirmations of a point from its captures; then its conflicts."""
    pt = env.get("gis.survey_point", pid)
    lay = env.get("gis.survey_campaign", pt["campaign_id"])
    c = env.table("gis.capture")
    caps = [dict(r._mapping) for r in env.c.execute(sa.select(c).where((c.c.point_id == pid) & (c.c.status == "ok"))
                                                       .order_by(c.c.id))]
    vals = {}
    if caps:
        if pt["state"] != "approved" and not pt.get("locked"):
            ws = [weight(x["accuracy_m"]) for x in caps]
            vals["lat"] = sum(x["lat"] * w for x, w in zip(caps, ws)) / sum(ws)
            vals["lon"] = sum(x["lon"] * w for x, w in zip(caps, ws)) / sum(ws)
        vals["accuracy_m"] = min(x["accuracy_m"] for x in caps)
        values, differ = merged_values([x["values"] or {} for x in caps], lay["fields"] or BASE_FIELDS)
        labels = {f["key"]: f["label"] for f in (lay["fields"] or [])}
        vals.update(values=values, name=str(values.get("name") or f"نقطة {pt['number']}")[:200],
                    confirmations=len({x["agent"] for x in caps}), differ="، ".join(labels.get(k, k) for k in differ) or None)
        if pt["state"] in ("proposed", "confirmed"):
            vals["state"] = "confirmed" if vals["confirmations"] >= 2 else "proposed"
    elif pt.get("origin") == "field" and pt["state"] in ("proposed", "confirmed"):
        vals.update(state="rejected", confirmations=0)  # its last capture was withdrawn
    if vals:
        env.write("gis.survey_point", pid, vals, hooks=False)
    raise_conflicts(env, pid, differ if caps else [])
    count_points(env, lay["id"])


def count_points(env, lid):
    p = env.table("gis.survey_point")
    n = env.c.execute(sa.select(sa.func.count()).select_from(p).where((p.c.campaign_id == lid) & (p.c.state != "rejected"))).scalar()
    env.write("gis.survey_campaign", lid, {"points_count": n}, hooks=False)


# ---------------------------------------------------------------- conflicts
class Conflict(Model):
    _name = "gis.conflict"
    _description = "تعارض"
    _rec_name = "detail"
    _order = "state, id desc"
    _workflow = "state"
    _delete = "nobody"
    key = Char("المفتاح", readonly=True, list=False)
    kind = Selection(list(KINDS.items()), "النوع", readonly=True)
    campaign_id = Many2one("gis.survey_campaign", "الطبقة", readonly=True)
    point_id = Many2one("gis.survey_point", "النقطة", readonly=True)
    other_point_id = Many2one("gis.survey_point", "النقطة الأخرى", readonly=True)
    distance_m = Float("المسافة (م)", readonly=True)
    detail = Char("التعارض", readonly=True)
    state = Selection([("open", "مفتوح"), ("settled", "سُوّي")], "الحالة",
                      transitions={"open": [], "settled": []}, default="open")
    decision = Selection([("both", "كلاهما صحيح"), ("same", "نفس المكان: دُمجتا"), ("kept", "القيمة الغالبة صحيحة"),
                          ("rejected", "رُفضت النقطة")], "القرار", readonly=True)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return _point_scope(env, env.table(cls._name))

    @classmethod
    def on_create(cls, env, vals):
        if env.user.id is not None and not vals.get("_system"):
            raise UserError("التعارضات يرفعها الدمج", 409)
        vals.pop("_system", None)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("التعارض يُسوّى بأزراره", 409)

    @action("كلاهما صحيح", states=["open"], when={"kind": ["cross", "border"]})
    def both(cls, env, rec):
        Layer._own(env, layer_of(env, rec["campaign_id"]))
        for pid in (rec["point_id"], rec["other_point_id"]):
            env.write("gis.survey_point", pid, {"locked": True}, hooks=False)
        settle(env, rec, "both")

    @action("نفس المكان: ادمجهما", states=["open"], when={"kind": ["border"]}, confirm="تُنقل لقطات النقطة إلى الأخرى؟")
    def same(cls, env, rec):
        Layer._own(env, layer_of(env, rec["campaign_id"]))
        c = env.table("gis.capture")
        env.c.execute(sa.update(c).where(c.c.point_id == rec["point_id"]).values(point_id=rec["other_point_id"]))
        settle(env, rec, "same")
        env.write("gis.survey_point", rec["point_id"], {"confirmations": 0}, hooks=False)
        env.set_state("gis.survey_point", rec["point_id"], "rejected", "دُمجت في نقطة أخرى", check=False)
        close_conflicts(env, rec["point_id"], "rejected")
        rebuild_point(env, rec["other_point_id"])

    @action("القيمة الغالبة صحيحة", states=["open"], when={"kind": ["values"]})
    def keep(cls, env, rec):
        Layer._own(env, layer_of(env, rec["campaign_id"]))
        settle(env, rec, "kept")


def settle(env, rec, decision):
    env.write("gis.conflict", rec["id"], {"decision": decision}, hooks=False)
    env.set_state("gis.conflict", rec["id"], "settled", dict(Conflict._fields["decision"].options)[decision], check=False)


def close_conflicts(env, pid, decision):
    t = env.table("gis.conflict")
    for r in env.c.execute(sa.select(t.c.id).where(((t.c.point_id == pid) | (t.c.other_point_id == pid))
                                                  & (t.c.state == "open"))).fetchall():
        settle(env, env.get("gis.conflict", r.id), decision)


def _raise(env, key, vals):
    t = env.table("gis.conflict")
    if env.c.execute(sa.select(t.c.id).where(t.c.key == key)).first():
        return  # raised already: open, or settled for good
    env.create("gis.conflict", {"key": key, "state": "open", "_system": True, **vals})


def raise_conflicts(env, pid, differ=()):
    """Another layer at the same place, a borderline distance within the layer, values that differ."""
    pt = env.get("gis.survey_point", pid)
    if pt["state"] == "rejected":
        return
    lay = env.get("gis.survey_campaign", pt["campaign_id"])
    p, lt = env.table("gis.survey_point"), env.table("gis.survey_campaign")
    reach = 500 * BORDER_HIGH / 111_000
    rows = env.c.execute(sa.select(p.c.id, p.c.lat, p.c.lon, p.c.state, p.c.locked, p.c.campaign_id, lt.c.radius_m)
                         .select_from(p.join(lt, lt.c.id == p.c.campaign_id))
                         .where((p.c.id != pid) & (p.c.state != "rejected") & p.c.lat.between(pt["lat"] - reach, pt["lat"] + reach)
                                & p.c.lon.between(pt["lon"] - reach * 1.3, pt["lon"] + reach * 1.3))).fetchall()
    for q in rows:
        if pt["state"] == "approved" and q.state == "approved":
            continue  # both were decided
        d = distance_m(pt["lat"], pt["lon"], q.lat, q.lon)
        if q.campaign_id != pt["campaign_id"]:
            kind = "cross" if d <= max(lay["radius_m"], q.radius_m) else ""
        elif pt.get("locked") and q.locked:
            kind = ""
        else:
            kind = "border" if BORDER_LOW * lay["radius_m"] <= d <= BORDER_HIGH * lay["radius_m"] else ""
        if kind:
            a, b = sorted((pid, q.id))
            _raise(env, f"{kind}:{a}:{b}", {"kind": kind, "detail": KINDS[kind], "campaign_id": pt["campaign_id"], "point_id": pid,
                                            "other_point_id": q.id, "distance_m": round(d, 1),
                                            "governorate_id": pt.get("governorate_id")})
    for k in differ:
        label = next((f["label"] for f in (lay["fields"] or []) if f["key"] == k), k)
        _raise(env, f"values:{pid}:{k}", {"kind": "values", "campaign_id": pt["campaign_id"], "point_id": pid,
                                          "detail": f"{KINDS['values']}: {label}", "governorate_id": pt.get("governorate_id")})
