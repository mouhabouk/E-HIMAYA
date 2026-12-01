"""إدارة مراكز العمليات وتوزيع الوحدات: مراكز العمليات والمناوبات وجاهزية الوحدات."""

from ehimaya.orm import Model, Char, Date, Integer, Many2one, Selection


class Centre(Model):
    _name = "opscentres.centre"
    _description = "مركز عمليات"
    _rec_name = "name"
    name = Char("المركز", required=True)
    level = Selection([("national", "وطني"), ("regional", "جهوي"), ("local", "محلي")], "المستوى")
    governorate_id = Many2one("base.governorate", "الولاية")
    phone = Char("الهاتف")


class Shift(Model):
    _name = "opscentres.shift"
    _description = "مناوبة"
    _rec_name = "team"
    centre_id = Many2one("opscentres.centre", "المركز", required=True)
    date = Date("التاريخ", required=True)
    team = Char("الفريق")
    chief = Char("رئيس المناوبة")
    ready_units = Integer("وحدات جاهزة")
