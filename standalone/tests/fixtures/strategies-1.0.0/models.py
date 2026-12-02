"""الاستراتيجيات: البرامج الاستراتيجية ومتابعة إنجاز إجراءاتها."""

from ehimaya.orm import Model, Char, Float, Integer, Many2one, Selection


class Programme(Model):
    _name = "strategies.programme"
    _description = "برنامج"
    _rec_name = "name"
    name = Char("البرنامج", required=True)
    year_start = Integer("من سنة")
    year_end = Integer("إلى سنة")
    budget = Float("الميزانية (د)")
    state = Selection([("draft", "مشروع"), ("running", "قيد الإنجاز"), ("done", "منجز")], "الحالة")


class Action(Model):
    _name = "strategies.action"
    _description = "إجراء"
    _rec_name = "name"
    programme_id = Many2one("strategies.programme", "البرنامج", required=True)
    name = Char("الإجراء", required=True)
    owner = Char("المسؤول")
    progress = Float("نسبة الإنجاز %")
