"""التصرف في التفقدات: المؤسسات الخاضعة للتفقد وزيارات الوقاية."""

from ehimaya.orm import Model, Char, Date, Many2one, Selection, Text


class Site(Model):
    _name = "inspections.site"
    _description = "منشأة"
    _rec_name = "name"
    name = Char("المنشأة", required=True)
    kind = Char("الصنف")
    governorate_id = Many2one("base.governorate", "الولاية")
    address = Char("العنوان")


class Visit(Model):
    _name = "inspections.visit"
    _description = "زيارة تفقد"
    _rec_name = "result"
    site_id = Many2one("inspections.site", "المنشأة", required=True)
    date = Date("التاريخ")
    result = Selection([("ok", "مطابقة"), ("reserve", "مطابقة باحتراز"), ("ko", "غير مطابقة")], "النتيجة")
    notes = Text("الملاحظات")
