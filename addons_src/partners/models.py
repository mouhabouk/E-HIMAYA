"""الجهات المشاركة والمتداخلة: الجهات المتداخلة واتفاقيات التعاون."""

from ehimaya.orm import Model, Char, Date, Many2one, Selection


class Agency(Model):
    _name = "partners.agency"
    _description = "جهة"
    _rec_name = "name"
    name = Char("الجهة", required=True)
    kind = Selection([("ministry", "وزارة"), ("army", "جيش"), ("health", "صحة"), ("security", "أمن"), ("ngo", "جمعية"), ("other", "أخرى")], "الصنف")
    phone = Char("الهاتف")
    email = Char("البريد")


class Agreement(Model):
    _name = "partners.agreement"
    _description = "اتفاقية"
    _rec_name = "title"
    agency_id = Many2one("partners.agency", "الجهة", required=True)
    title = Char("الموضوع", required=True)
    signed_on = Date("تاريخ الإمضاء")
    expires_on = Date("تاريخ الانتهاء")
