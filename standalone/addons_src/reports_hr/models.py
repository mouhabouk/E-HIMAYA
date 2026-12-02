"""ربط التدخلات بالأعوان المشاركين (جسر بين reports وhr)."""

from ehimaya.orm import Model, Char, Many2one


class Crew(Model):
    _name = "reports_hr.crew"
    _description = "عون في تدخل"
    _rec_name = "agent_id"
    intervention_id = Many2one("reports.intervention", "التدخل", required=True)
    agent_id = Many2one("hr.agent", "العون", required=True)
    role = Char("الدور")
