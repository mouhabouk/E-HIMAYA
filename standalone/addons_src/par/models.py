"""تفقد الأعوان عند الخطر: نداء الحضور: التأكد من سلامة كل عون في منطقة الخطر."""

from ehimaya.orm import Model, Char, Datetime, Many2one, Selection


class RollCall(Model):
    _name = "par.roll_call"
    _description = "نداء حضور"
    _rec_name = "label"
    label = Char("العملية", required=True)
    unit_id = Many2one("base.unit", "الوحدة")
    started_at = Datetime("البداية")
    state = Selection([("open", "جارٍ"), ("done", "اكتمل"), ("alarm", "عون مفقود")], "الحالة")


class RollLine(Model):
    _name = "par.roll_line"
    _description = "حضور عون"
    _rec_name = "agent_id"
    roll_call_id = Many2one("par.roll_call", "النداء", required=True)
    agent_id = Many2one("hr.agent", "العون", required=True)
    status = Selection([("present", "حاضر"), ("missing", "مفقود"), ("injured", "مصاب")], "الحالة")
    at = Datetime("الوقت")
