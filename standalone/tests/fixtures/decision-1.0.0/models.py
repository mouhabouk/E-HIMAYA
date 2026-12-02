"""لوحات القيادة والإحصائيات ودعم القرار: المؤشرات ولوحات القيادة لدعم القرار."""

from ehimaya.orm import Model, Char, Float, Many2one, Text


class Indicator(Model):
    _name = "decision.indicator"
    _description = "مؤشر"
    _rec_name = "name"
    name = Char("المؤشر", required=True)
    code = Char("الرمز")
    value = Float("القيمة")
    unit = Char("الوحدة")
    period = Char("الفترة")
    governorate_id = Many2one("base.governorate", "الولاية")


class Board(Model):
    _name = "decision.board"
    _description = "لوحة قيادة"
    _rec_name = "name"
    name = Char("اللوحة", required=True)
    audience = Char("الجمهور")
    description = Text("الوصف")
