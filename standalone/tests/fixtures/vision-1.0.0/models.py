"""تحليل الصور والفيديو بالذكاء الاصطناعي: الكاميرات والطائرات المسيّرة وما يكتشفه الذكاء الاصطناعي."""

from ehimaya.orm import Model, Char, Datetime, Float, Many2one, Selection


class Camera(Model):
    _name = "vision.camera"
    _description = "كاميرا"
    _rec_name = "name"
    name = Char("الكاميرا", required=True)
    kind = Selection([("tower", "برج مراقبة"), ("drone", "طائرة مسيّرة"), ("fixed", "ثابتة")], "الصنف")
    governorate_id = Many2one("base.governorate", "الولاية")
    stream = Char("رابط البث")


class Detection(Model):
    _name = "vision.detection"
    _description = "اكتشاف"
    _rec_name = "label"
    camera_id = Many2one("vision.camera", "الكاميرا", required=True)
    at = Datetime("الوقت")
    label = Selection([("smoke", "دخان"), ("fire", "لهب"), ("crowd", "ازدحام"), ("flood", "مياه")], "المكتشف")
    confidence = Float("الثقة")
    state = Selection([("new", "جديد"), ("confirmed", "مؤكد"), ("false", "إنذار خاطئ")], "الحالة")
