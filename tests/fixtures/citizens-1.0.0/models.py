"""المواطنون والمتطوعون والأطباء: المتطوعون والأطباء المسجلون."""

from ehimaya.orm import Model, Boolean, Char, Many2one


class Volunteer(Model):
    _name = "citizens.volunteer"
    _description = "متطوع"
    _rec_name = "name"
    name = Char("الاسم", required=True)
    phone = Char("الهاتف")
    governorate_id = Many2one("base.governorate", "الولاية")
    skills = Char("المهارات")
    available = Boolean("متاح")


class Doctor(Model):
    _name = "citizens.doctor"
    _description = "طبيب"
    _rec_name = "name"
    name = Char("الاسم", required=True)
    specialty = Char("الاختصاص")
    phone = Char("الهاتف")
    governorate_id = Many2one("base.governorate", "الولاية")
