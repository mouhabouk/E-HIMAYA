"""البلاغات والإنذارات وعمليات النجدة: استقبال البلاغات وتتبع التدخلات من النداء إلى الإغلاق."""

from ehimaya.orm import Model, Char, Datetime, Integer, Many2one, Selection, Text


class Report(Model):
    _name = "reports.report"
    _description = "بلاغ"
    _rec_name = "ref"
    ref = Char("المرجع", required=True)
    kind = Selection([("fire", "حريق"), ("road", "حادث مرور"), ("drowning", "غرق"), ("flood", "فيضان"), ("medical", "إسعاف"), ("other", "أخرى")], "الصنف", required=True)
    priority = Selection([("p1", "قصوى"), ("p2", "عالية"), ("p3", "عادية")], "الأولوية")
    governorate_id = Many2one("base.governorate", "الولاية")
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
