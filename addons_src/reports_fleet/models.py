"""ربط التدخلات بالمركبات المشاركة (جسر بين reports وfleet)."""

from ehimaya.orm import Model, Float, Integer, Many2one


class Engagement(Model):
    _name = "reports_fleet.engagement"
    _description = "مركبة في تدخل"
    _rec_name = "vehicle_id"
    intervention_id = Many2one("reports.intervention", "التدخل", required=True)
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    km_out = Integer("الكيلومترات المقطوعة")
    fuel_litres = Float("الوقود المستهلك (ل)")
