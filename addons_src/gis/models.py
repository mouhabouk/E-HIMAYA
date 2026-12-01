"""نظم المعلومات الجغرافية ومناطق الخطر: مناطق الخطر والأماكن الحساسة على الخريطة."""

from ehimaya.orm import Model, Char, Float, Many2one, Selection


class HazardZone(Model):
    _name = "gis.hazard_zone"
    _description = "منطقة خطر"
    _rec_name = "name"
    name = Char("المنطقة", required=True)
    kind = Selection([("flood", "فيضان"), ("fire", "حريق غابات"), ("landslide", "انزلاق"), ("industrial", "صناعي")], "الخطر")
    level = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("orange", "برتقالي"), ("red", "أحمر")], "الدرجة")
    governorate_id = Many2one("base.governorate", "الولاية")
    area_km2 = Float("المساحة كم²")


class Place(Model):
    _name = "gis.place"
    _description = "مكان حساس"
    _rec_name = "name"
    name = Char("المكان", required=True)
    kind = Char("الصنف")
    lat = Float("خط العرض")
    lon = Float("خط الطول")
    governorate_id = Many2one("base.governorate", "الولاية")
