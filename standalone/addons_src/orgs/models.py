"""إدارة المؤسسات: المؤسسات وطاقة الاستيعاب."""

from ehimaya.orm import Model, Char, Integer, Many2one, Selection


class Org(Model):
    _name = "orgs.org"
    _description = "مؤسسة"
    _rec_name = "name"
    name = Char("المؤسسة", required=True)
    kind = Selection([("hospital", "مستشفى"), ("school", "مدرسة"), ("factory", "مصنع"), ("hotel", "نزل"), ("other", "أخرى")], "الصنف")
    governorate_id = Many2one("base.governorate", "الولاية")
    phone = Char("الهاتف")
    capacity = Integer("طاقة الاستيعاب")
