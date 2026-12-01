"""إدارة الموارد البشرية: الأعوان والرتب والتكوين."""

from ehimaya.orm import Model, Char, Date, Many2one, Selection


class Agent(Model):
    _name = "hr.agent"
    _description = "عون"
    _rec_name = "name"
    name = Char("الاسم واللقب", required=True)
    matricule = Char("المعرف")
    rank = Selection([("agent", "عون"), ("corporal", "عريف"), ("sergeant", "رقيب"), ("adjudant", "وكيل"), ("lieutenant", "ملازم"), ("captain", "نقيب"), ("commandant", "رائد"), ("colonel", "عقيد")], "الرتبة")
    unit_id = Many2one("base.unit", "الوحدة")
    phone = Char("الهاتف")
    hired_on = Date("تاريخ الانتداب")


class Training(Model):
    _name = "hr.training"
    _description = "تكوين"
    _rec_name = "course"
    agent_id = Many2one("hr.agent", "العون", required=True)
    course = Char("الدورة", required=True)
    date = Date("التاريخ")
    result = Selection([("passed", "ناجح"), ("failed", "راسب"), ("running", "جارٍ")], "النتيجة")
