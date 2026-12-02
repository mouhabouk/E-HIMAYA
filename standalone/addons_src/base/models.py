"""النواة: المراجع المشتركة لكل الأنظمة: الولايات والمعتمديات والعمادات (بحدودها) والوحدات."""

from ehimaya.orm import Char, Integer, Many2one, Model, Selection


class Governorate(Model):
    _name = "base.governorate"
    _description = "ولاية"
    _rec_name = "name"
    _order = "code"
    name = Char("الولاية", required=True)
    code = Char("الرمز (ISO 3166-2)")
    seat = Char("مقر الولاية")
    population = Integer("السكان 2024")


class Delegation(Model):
    _name = "base.delegation"
    _description = "معتمدية"
    _rec_name = "name"
    _order = "ins_code"
    name = Char("المعتمدية", required=True)
    name_fr = Char("Délégation")
    ins_code = Char("رمز المعهد الوطني للإحصاء")
    governorate_id = Many2one("base.governorate", "الولاية", required=True, ondelete="RESTRICT")
    population = Integer("السكان 2024")


class Sector(Model):
    _name = "base.sector"
    _description = "عمادة"
    _rec_name = "name"
    _order = "ins_code"
    name = Char("العمادة", required=True)
    name_fr = Char("Secteur (imada)")
    ins_code = Char("رمز المعهد الوطني للإحصاء")
    delegation_id = Many2one("base.delegation", "المعتمدية", required=True, ondelete="RESTRICT")
    governorate_id = Many2one("base.governorate", "الولاية", ondelete="RESTRICT")


class Unit(Model):
    _name = "base.unit"
    _description = "وحدة"
    _rec_name = "name"
    name = Char("الوحدة", required=True)
    kind = Selection([("national", "الغرفة الوطنية"), ("regional", "إدارة جهوية"), ("unit", "وحدة"), ("post", "مركز متقدم")], "الصنف", required=True)
    governorate_id = Many2one("base.governorate", "الولاية")
    phone = Char("الهاتف")
