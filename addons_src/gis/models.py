"""نظم المعلومات الجغرافية ومناطق الخطر: مناطق الخطر والأماكن الحساسة على الخريطة."""

from ehimaya.orm import Char, Date, Float, Many2one, Model, Selection, Text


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
    delegation_id = Many2one("base.delegation", "المعتمدية")
    sector_id = Many2one("base.sector", "العمادة")


class SurveyCampaign(Model):
    _name = "gis.survey_campaign"
    _description = "حملة مسح ميداني"
    _rec_name = "name"
    name = Char("الحملة", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    date_start = Date("تاريخ البداية")
    state = Selection([("plan", "مبرمجة"), ("field", "في الميدان"), ("done", "منتهية")], "الحالة")


class SurveyPoint(Model):
    _name = "gis.survey_point"
    _description = "نقطة مسح"
    _rec_name = "name"
    campaign_id = Many2one("gis.survey_campaign", "الحملة", required=True)
    name = Char("النقطة", required=True)
    kind = Selection([("hydrant", "مأخذ ماء"), ("hazard", "خطر"), ("access", "منفذ"), ("shelter", "ملجأ"), ("other", "أخرى")], "الصنف")
    lat = Float("خط العرض")
    lon = Float("خط الطول")
    governorate_id = Many2one("base.governorate", "الولاية")
    delegation_id = Many2one("base.delegation", "المعتمدية")
    sector_id = Many2one("base.sector", "العمادة")
    notes = Text("ملاحظات")
