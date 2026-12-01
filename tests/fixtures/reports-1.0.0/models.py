"""البلاغات والإنذارات وعمليات النجدة: استقبال البلاغات وتتبع التدخلات من النداء إلى الإغلاق."""

from ehimaya.orm import Char, Datetime, Float, Integer, Many2one, Model, Selection, Text


class Report(Model):
    _name = "reports.report"
    _description = "بلاغ"
    _rec_name = "ref"
    ref = Char("المرجع", required=True)
    kind = Selection([("fire", "حريق"), ("road", "حادث مرور"), ("drowning", "غرق"), ("flood", "فيضان"), ("medical", "إسعاف"), ("other", "أخرى")], "الصنف", required=True)
    priority = Selection([("p1", "قصوى"), ("p2", "عالية"), ("p3", "عادية")], "الأولوية")
    lat = Float("خط العرض", list=False, help="من هاتف المبلّغ أو بنقرة على الخريطة")
    lon = Float("خط الطول", list=False)
    governorate_id = Many2one("base.governorate", "الولاية", help="يُحدَّد آليا من الموقع")
    delegation_id = Many2one("base.delegation", "المعتمدية", help="يُحدَّد آليا من الموقع")
    sector_id = Many2one("base.sector", "العمادة", help="يُحدَّد آليا من الموقع")
    address = Char("العنوان")
    caller_phone = Char("هاتف المبلّغ")
    reported_at = Datetime("وقت البلاغ")
    state = Selection([("new", "جديد"), ("dispatched", "وُجّهت الوحدة"), ("on_scene", "في المكان"), ("closed", "مغلق")], "الحالة")
    description = Text("الوصف")


class Intervention(Model):
    _name = "reports.intervention"
    _description = "تدخل"
    _rec_name = "unit_id"
    report_id = Many2one("reports.report", "البلاغ", required=True)
    unit_id = Many2one("base.unit", "الوحدة")
    started_at = Datetime("الانطلاق")
    ended_at = Datetime("العودة")
    injured = Integer("مصابون")
    deaths = Integer("وفيات")
    notes = Text("ملاحظات")
