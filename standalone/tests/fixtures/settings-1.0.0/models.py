"""إعدادات النظام والحسابات: الحسابات والصلاحيات ومعايير النظام."""

from ehimaya.orm import Model, Char, Text


class Parameter(Model):
    _name = "settings.parameter"
    _description = "معيار"
    _rec_name = "key"
    key = Char("المفتاح", required=True)
    value = Char("القيمة")
    help = Text("الشرح")
