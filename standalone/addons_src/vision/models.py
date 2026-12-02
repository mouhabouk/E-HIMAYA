"""تحليل الصور والفيديو بالذكاء الاصطناعي: الكاميرات وأبراج المراقبة والطائرات المسيّرة، الإطارات المحلَّلة،
والاكتشافات المقترحة التي يقرّرها إنسان.

The depth of the e-Himaya streams and towers modules (services/api/app/modules/streams, towers; phases 6 and L5b),
rebuilt as an independent system:

* A camera: fixed, a watch tower, a drone or a phone; its place, the bearing and opening of its view and its range
  (the field of view is a wedge, or a full circle at 360°), and the key of its edge computer (stored encrypted
  apart from the camera, read and renewed by the system administrator only).
* An analysed frame: a label (fire, smoke, a person, a person lying, a person in water, a body part), a confidence.
  Frames under the minimum confidence are dropped. An edge computer sends its own confirmation (hits of the last
  frames, at least 3 of 5) signed with HMAC-SHA256 of «<code>|<at>|<label>|<confidence>|<hits>|<frames>|<sha256>»;
  an unsigned or badly signed event is refused, an event too far from the server's clock too. A plain frame is
  confirmed by the server: the label at the alert confidence in 3 of the camera's last 5 frames.
* A confirmed fire or smoke becomes a detection for the room (one open per camera: smoke then fire raises it, a second
  fire does not repeat it); a person found by the search detector is a suggestion for the operator, never an alert.
  The room confirms it or marks a false alarm with a reason; nothing is ever sent to the public by a camera. A
  periodic job expires the detections nobody looked at.
"""

import datetime as dt
import hashlib
import hmac
import math
import re
import secrets

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Float, Integer, Many2one, Model, Selection, Text, action

CENTRAL = "central"
LABELS = [("fire", "لهب"), ("smoke", "دخان"), ("person", "شخص"), ("person_lying", "شخص ملقى"), ("person_in_water", "شخص في الماء"),
          ("body_part", "جزء من جسم"), ("other", "أخرى")]
ALERT_LABELS = ("fire", "smoke")
PERSON_LABELS = ("person", "person_lying", "person_in_water", "body_part")
MIN_CONFIDENCE, ALERT_CONFIDENCE = 0.40, 0.60
CONFIRM_FRAMES, CONFIRM_HITS = 5, 3
CLOCK_SKEW = dt.timedelta(minutes=10)
EXPIRE_AFTER = dt.timedelta(hours=6)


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


def _own(env, gov_id):
    if not is_central(env) and gov_id != my_gov(env):
        raise UserError("كاميرا ولاية أخرى: للغرفة المركزية", 403)


# ================================================================ pure functions
def message(code, at, label, confidence, hits, frames, sha):
    return f"{code}|{at}|{label}|{confidence}|{hits}|{frames}|{sha}".encode()


def canon_at(at):
    """The time as signed: UTC to the second, «2026-07-14T13:05:00Z»."""
    if at.tzinfo is not None:
        at = at.astimezone(dt.timezone.utc).replace(tzinfo=None)
    return at.replace(microsecond=0).isoformat() + "Z"


def canon_conf(c):
    """The confidence as signed: up to four decimals, no trailing zero («0.87», «1»)."""
    return f"{float(c):.4f}".rstrip("0").rstrip(".")


def sign(key, *fields):
    return hmac.new(bytes.fromhex(key), message(*fields), hashlib.sha256).hexdigest()


def wedge(lat, lon, bearing, fov, range_m, steps=16):
    """The field of view as a closed ring of [lon, lat] (a full circle at 360°)."""
    earth = 6_371_000.0
    full = fov >= 360
    start, span = (0.0, 360.0) if full else (bearing - fov / 2, float(fov))
    ring = [] if full else [[lon, lat]]
    for i in range(steps + 1):
        a, d = math.radians(start + span * i / steps), range_m / earth
        la1, lo1 = math.radians(lat), math.radians(lon)
        la2 = math.asin(math.sin(la1) * math.cos(d) + math.cos(la1) * math.sin(d) * math.cos(a))
        lo2 = lo1 + math.atan2(math.sin(a) * math.sin(d) * math.cos(la1), math.cos(d) - math.sin(la1) * math.sin(la2))
        ring.append([round(math.degrees(lo2), 6), round(math.degrees(la2), 6)])
    ring.append(ring[0])
    return ring


def sees(cam, lat, lon):
    """Is the point inside the camera's field of view (range and opening)?"""
    dy = (lat - cam["lat"]) * 111_320.0
    dx = (lon - cam["lon"]) * 111_320.0 * math.cos(math.radians(cam["lat"]))
    if math.hypot(dx, dy) > cam["range_m"]:
        return False
    if cam["fov_deg"] >= 360:
        return True
    bearing = (math.degrees(math.atan2(dx, dy)) + 360) % 360
    d = abs(bearing - cam["bearing_deg"]) % 360
    return min(d, 360 - d) <= cam["fov_deg"] / 2


# ================================================================ cameras
class Camera(Model):
    _name = "vision.camera"
    _description = "كاميرا"
    _rec_name = "name"
    _order = "name"
    _delete = "admin"
    name = Char("الكاميرا", required=True)
    code = Char("الرمز", readonly=True)
    kind = Selection([("fixed", "ثابتة"), ("tower", "برج مراقبة"), ("drone", "طائرة مسيّرة"), ("app", "هاتف")], "الصنف", default="fixed")
    governorate_id = Many2one("base.governorate", "الولاية", required=True)
    lat = Float("خط العرض", list=False)
    lon = Float("خط الطول", list=False)
    bearing_deg = Integer("اتجاه النظر (درجة)", default=0, list=False)
    fov_deg = Integer("زاوية الرؤية (درجة)", default=360, list=False)
    range_m = Integer("المدى (م)", default=5000, list=False)
    stream = Char("رابط البث", list=False)
    status = Selection([("active", "تعمل"), ("offline", "منقطعة"), ("retired", "خارج الخدمة")], "الحالة", default="active")
    last_event_at = Datetime("آخر حدث", readonly=True)
    open_detections = Integer("اكتشافات مفتوحة", readonly=True)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def _check(cls, m):
        for k, lo, hi, name in (("lat", 30.0, 37.6, "خط العرض"), ("lon", 7.4, 11.7, "خط الطول"), ("bearing_deg", 0, 359, "اتجاه النظر"),
                                ("fov_deg", 1, 360, "زاوية الرؤية"), ("range_m", 50, 60000, "المدى")):
            v = m.get(k)
            if v not in (None, "") and not lo <= float(v) <= hi:
                raise UserError(f"{name} بين {lo} و{hi}", 400)
        if m.get("kind") == "tower" and (m.get("lat") in (None, "") or m.get("lon") in (None, "")):
            raise UserError("برج المراقبة يحتاج موقعه", 400)

    @classmethod
    def on_create(cls, env, vals):
        if not is_central(env):
            vals["governorate_id"] = my_gov(env)
        cls._check(vals)
        t = env.table(cls._name)
        n = (env.c.execute(sa.select(sa.func.max(t.c.id))).scalar() or 0) + 1
        prefix = {"tower": "TWR", "drone": "DRN", "app": "APP"}.get(vals.get("kind"), "CAM")
        vals.update(code=f"{prefix}-{n:04d}", last_event_at=None, open_detections=0)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.create("vision.device_key", {"camera_id": rec["id"], "key": secrets.token_hex(32), "_system": True})

    @classmethod
    def on_write(cls, env, rec, vals):
        _own(env, rec["governorate_id"])
        if "governorate_id" in vals and vals["governorate_id"] != rec["governorate_id"] and not is_central(env):
            raise UserError("لا تنقل الجهة كاميرا إلى ولاية أخرى", 403)
        cls._check({**rec, **vals})
        return vals

    @action("تجديد مفتاح الجهاز", admin=True, danger=True, confirm="يتوقف قبول أحداث الجهاز حتى يُركَّب المفتاح الجديد؟")
    def rotate_key(cls, env, rec):
        k = env.table("vision.device_key")
        env.c.execute(sa.update(k).where(k.c.camera_id == rec["id"]).values(key=secrets.token_hex(32)))
        env.post(cls._name, rec["id"], "key", "جُدّد مفتاح الجهاز")


def device_key(env, cam_id):
    k = env.table("vision.device_key")
    return env.c.execute(sa.select(k.c.key).where(k.c.camera_id == cam_id)).scalar()


class DeviceKey(Model):
    """The key of a camera's edge computer, apart from the camera: only the system administrator reads it (to install
    it on the tower); the operators who see the camera never see its key."""
    _name = "vision.device_key"
    _description = "مفتاح جهاز"
    _rec_name = "camera_id"
    _delete = "nobody"
    camera_id = Many2one("vision.camera", "الكاميرا", readonly=True)
    key = Char("المفتاح", readonly=True, encrypted=True, search=False)

    @classmethod
    def scope(cls, env):
        return None if env.user.is_admin else sa.false()

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُنشأ المفتاح مع الكاميرا", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يُجدَّد المفتاح من زر الكاميرا", 409)


# ================================================================ detections for the room (before the frames that point to them)
class Detection(Model):
    _name = "vision.detection"
    _description = "اكتشاف"
    _rec_name = "name"
    _order = "id desc"
    _workflow = "state"
    _kanban = "state"
    _delete = "nobody"
    name = Char("الاكتشاف", readonly=True)
    camera_id = Many2one("vision.camera", "الكاميرا", readonly=True)
    label = Selection(LABELS, "المكتشف", readonly=True)
    family = Selection([("alert", "إنذار حريق"), ("person", "اقتراح بحث")], "النوع", readonly=True)
    confidence = Float("أعلى ثقة", readonly=True)
    frames_count = Integer("الإطارات", readonly=True)
    first_at = Datetime("أول إطار", readonly=True)
    last_at = Datetime("آخر إطار", readonly=True, list=False)
    governorate_id = Many2one("base.governorate", "الولاية", readonly=True)
    state = Selection([("new", "جديد"), ("confirmed", "مؤكد"), ("false", "إنذار خاطئ"), ("expired", "انتهى")], "الحالة",
                      transitions={"new": [], "confirmed": [], "false": [], "expired": []}, default="new")
    decided_by = Char("قرّره", readonly=True, list=False)
    reason = Text("السبب", readonly=True, list=False)

    @classmethod
    def scope(cls, env):
        return None if is_central(env) else env.table(cls._name).c.governorate_id == my_gov(env)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("الاكتشاف يأتي من الإطارات المؤكدة", 409)
        cam = env.get("vision.camera", vals["camera_id"])
        vals.update(state="new", governorate_id=cam["governorate_id"], name=title(vals["label"], cam["name"]))
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("يُقرَّر الاكتشاف بأزراره", 409)

    @action("تأكيد", states=["new"], params=[{"name": "note", "string": "ملاحظة", "kind": "text"}])
    def confirm(cls, env, rec, note=None):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"decided_by": env.user.name, "reason": note}, hooks=False)
        env.set_state(cls._name, rec["id"], "confirmed", note, check=False)
        _count(env, rec["camera_id"])

    @action("إنذار خاطئ", states=["new"], danger=True, params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def dismiss(cls, env, rec, reason):
        _own(env, rec["governorate_id"])
        env.write(cls._name, rec["id"], {"decided_by": env.user.name, "reason": reason}, hooks=False)
        env.set_state(cls._name, rec["id"], "false", reason, check=False)
        _count(env, rec["camera_id"])


# ================================================================ analysed frames
class Frame(Model):
    _name = "vision.frame"
    _description = "إطار محلَّل"
    _rec_name = "label"
    _order = "at desc, id desc"
    _delete = "nobody"
    camera_id = Many2one("vision.camera", "الكاميرا", required=True)
    at = Datetime("الوقت", required=True)
    label = Selection(LABELS, "المكتشف", required=True)
    confidence = Float("الثقة", required=True)
    hits = Integer("الإصابات", list=False, help="حدث من حاسوب البرج: في كم إطارا من الإطارات الأخيرة")
    frames = Integer("من إطارات", list=False)
    frame_sha256 = Char("بصمة الصورة", list=False)
    signature = Char("التوقيع", list=False)
    origin = Selection([("server", "محلّل الخادم"), ("edge", "حاسوب البرج")], "المصدر", readonly=True)
    confirmed = Selection([("no", "لا"), ("yes", "مؤكد")], "التأكيد", readonly=True)
    detection_id = Many2one("vision.detection", "الاكتشاف", readonly=True)

    @classmethod
    def scope(cls, env):
        if is_central(env):
            return None
        c = env.table("vision.camera")
        return env.table(cls._name).c.camera_id.in_(sa.select(c.c.id).where(c.c.governorate_id == my_gov(env)))

    @classmethod
    def on_create(cls, env, vals):
        cam = env.get("vision.camera", vals.get("camera_id"), scoped=True)
        if cam is None:
            raise UserError("الكاميرا غير موجودة", 404)
        if cam["status"] == "retired":
            raise UserError("كاميرا خارج الخدمة", 409)
        raw_at = vals.get("at")
        at = dt.datetime.fromisoformat(raw_at) if isinstance(raw_at, str) else raw_at
        if at.tzinfo is not None:
            at = at.astimezone(dt.timezone.utc).replace(tzinfo=None)
        if abs(at - env.now) > CLOCK_SKEW:
            raise UserError("وقت الحدث بعيد عن ساعة الخادم", 400)
        conf = vals.get("confidence")
        if not 0 <= float(conf) <= 1:
            raise UserError("الثقة بين 0 و1", 400)
        edge = vals.get("signature") not in (None, "")
        if cam["kind"] == "tower" and not edge:
            raise UserError("حدث البرج يُوقَّع من حاسوبه", 401)
        if edge:
            fields = (cam["code"], canon_at(at), vals["label"], canon_conf(conf), str(vals.get("hits") or ""),
                      str(vals.get("frames") or ""), vals.get("frame_sha256") or "")
            if not re.fullmatch(r"[0-9a-f]{64}", str(vals["signature"])) or not re.fullmatch(r"([0-9a-f]{64})?", fields[6]) or \
                    not hmac.compare_digest(sign(device_key(env, cam["id"]) or "00", *fields), vals["signature"]):
                raise UserError("توقيع الحدث لا يطابق مفتاح الجهاز", 401)
            if int(vals.get("frames") or 0) != CONFIRM_FRAMES or not CONFIRM_HITS <= int(vals.get("hits") or 0) <= CONFIRM_FRAMES:
                raise UserError(f"حدث البرج: {CONFIRM_HITS} من {CONFIRM_FRAMES} إطارات على الأقل", 400)
        vals.update(at=at, confidence=float(conf), origin="edge" if edge else "server", confirmed="no", detection_id=None)
        if float(conf) < MIN_CONFIDENCE:
            raise UserError("ثقة دون الحد الأدنى: لا يُحفظ الإطار", 422)
        return vals

    @classmethod
    def after_create(cls, env, rec):
        env.write("vision.camera", rec["camera_id"], {"last_event_at": rec["at"]}, hooks=False)
        if rec["origin"] == "edge":
            confirm = True
        else:
            t = env.table(cls._name)
            last = env.c.execute(sa.select(t.c.label, t.c.confidence).where(t.c.camera_id == rec["camera_id"])
                                 .order_by(t.c.at.desc(), t.c.id.desc()).limit(CONFIRM_FRAMES)).fetchall()
            confirm = sum(r.label == rec["label"] and r.confidence >= ALERT_CONFIDENCE for r in last) >= CONFIRM_HITS
        if confirm and rec["label"] != "other":
            env.write(cls._name, rec["id"], {"confirmed": "yes"}, hooks=False)
            suggest(env, env.get(cls._name, rec["id"]))

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("الإطار المحلَّل لا يُعدَّل", 409)


def suggest(env, frame):
    """A confirmed frame: one open detection per camera and family (fire/smoke, person); smoke then fire raises it."""
    family = "alert" if frame["label"] in ALERT_LABELS else "person"
    d = env.table("vision.detection")
    cur = env.c.execute(sa.select(d).where((d.c.camera_id == frame["camera_id"]) & (d.c.family == family) & (d.c.state == "new"))).first()
    if cur is not None:
        raised = family == "alert" and cur.label == "smoke" and frame["label"] == "fire"
        vals = {"frames_count": (cur.frames_count or 0) + 1, "confidence": max(cur.confidence or 0, frame["confidence"]), "last_at": frame["at"]}
        if raised:
            vals.update(label="fire", name=title("fire", env.get("vision.camera", frame["camera_id"])["name"]))
        env.write("vision.detection", cur.id, vals, hooks=False)
        env.write("vision.frame", frame["id"], {"detection_id": cur.id}, hooks=False)
        if raised:
            env.post("vision.detection", cur.id, "raised", "الدخان صار لهبا")
        return cur.id
    cam = env.get("vision.camera", frame["camera_id"])
    det = env.create("vision.detection", {"camera_id": cam["id"], "label": frame["label"], "family": family, "confidence": frame["confidence"],
                                          "first_at": frame["at"], "last_at": frame["at"], "frames_count": 1, "_system": True})
    env.write("vision.frame", frame["id"], {"detection_id": det["id"]}, hooks=False)
    env.post("vision.camera", cam["id"], "detection", f"{'إنذار' if family == 'alert' else 'اقتراح'}: {dict(LABELS)[frame['label']]} "
             f"({frame['confidence']:.0%})", {"detection_id": det["id"]})
    _count(env, cam["id"])
    return det["id"]


def title(label, camera):
    return f"{dict(LABELS)[label]} · {camera}"


def _count(env, cam_id):
    d = env.table("vision.detection")
    n = env.c.execute(sa.select(sa.func.count()).select_from(d).where((d.c.camera_id == cam_id) & (d.c.state == "new"))).scalar()
    env.write("vision.camera", cam_id, {"open_detections": n}, hooks=False)


def tick(env):
    """Every ten minutes: detections nobody decided for six hours after their last frame expire."""
    d = env.table("vision.detection")
    n = 0
    for r in env.c.execute(sa.select(d.c.id, d.c.camera_id).where((d.c.state == "new") & (d.c.last_at < env.now - EXPIRE_AFTER))).fetchall():
        env.set_state("vision.detection", r.id, "expired", "لم يُقرَّر في ست ساعات", check=False)
        _count(env, r.camera_id)
        n += 1
    return {"expired": n}
