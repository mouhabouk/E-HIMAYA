"""النواة: الحسابات والولايات والوحدات: المراجع المشتركة لكل الأنظمة."""

from ehimaya.orm import Model, Char, Many2one, Selection


class Governorate(Model):
    _name = "base.governorate"
    _description = "ولاية"
    _rec_name = "name"
    name = Char("الولاية", required=True)
    code = Char("الرمز")
    seat = Char("مقر الولاية")


class Unit(Model):
    _name = "base.unit"
    _description = "وحدة"
    _rec_name = "name"
    name = Char("الوحدة", required=True)
    kind = Selection([("national", "الغرفة الوطنية"), ("regional", "إدارة جهوية"), ("unit", "وحدة"), ("post", "مركز متقدم")], "الصنف", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    phone = Char("الهاتف")
