"""إدارة الكوارث والتصرف في الأزمات: الأزمات الجارية والتمارين وخطط التدخل."""

from ehimaya.orm import Model, Char, Date, Datetime, Float, Many2one, Selection, Text


class Crisis(Model):
    _name = "disasters.crisis"
    _description = "أزمة"
    _rec_name = "name"
    name = Char("الأزمة", required=True)
    kind = Selection([("flood", "فيضانات"), ("fire", "حرائق كبرى"), ("quake", "زلزال"), ("industrial", "حادث صناعي"), ("other", "أخرى")], "الصنف")
    governorate_id = Many2one("base.governorate", "الولاية")
    started_at = Datetime("البداية")
    level = Selection([("green", "أخضر"), ("yellow", "أصفر"), ("orange", "برتقالي"), ("red", "أحمر")], "المستوى")
    state = Selection([("active", "جارية"), ("recovery", "تعافٍ"), ("closed", "منتهية")], "الحالة")


class Drill(Model):
    _name = "disasters.drill"
    _description = "تمرين"
    _rec_name = "name"
    name = Char("التمرين", required=True)
    date = Date("التاريخ")
    governorate_id = Many2one("base.governorate", "الولاية")
    scenario = Text("السيناريو")
    score = Float("التقييم /20")
