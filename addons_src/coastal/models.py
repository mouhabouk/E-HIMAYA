"""إدارة الشواطئ والإنقاذ البحري: الشواطئ المحروسة وعمليات الإنقاذ البحري."""

from ehimaya.orm import Model, Boolean, Char, Datetime, Integer, Many2one, Selection


class Beach(Model):
    _name = "coastal.beach"
    _description = "شاطئ"
    _rec_name = "name"
    name = Char("الشاطئ", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    guarded = Boolean("محروس")
    flag = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("red", "أحمر")], "الراية")


class Rescue(Model):
    _name = "coastal.rescue"
    _description = "إنقاذ"
    _rec_name = "beach_id"
    beach_id = Many2one("coastal.beach", "الشاطئ", required=True)
    at = Datetime("الوقت")
    persons = Integer("الأشخاص")
    outcome = Selection([("saved", "أُنقذ"), ("hospital", "نُقل للمستشفى"), ("death", "وفاة")], "النتيجة")
