"""التنبؤ بالحرائق والفيضانات والكوارث: نشرات التنبؤ ومحطات القيس."""

from ehimaya.orm import Model, Char, Date, Float, Many2one, Selection, Text


class Station(Model):
    _name = "forecast.station"
    _description = "محطة قيس"
    _rec_name = "name"
    name = Char("المحطة", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    lat = Float("خط العرض")
    lon = Float("خط الطول")


class Bulletin(Model):
    _name = "forecast.bulletin"
    _description = "نشرة"
    _rec_name = "hazard"
    date = Date("التاريخ", required=True)
    hazard = Selection([("fire", "حرائق"), ("flood", "فيضانات"), ("heat", "حرارة"), ("wind", "رياح")], "الخطر", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    level = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("orange", "برتقالي"), ("red", "أحمر")], "الدرجة")
    text = Text("النص")
