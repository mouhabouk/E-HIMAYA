"""سائقو المركبات من قائمة الأعوان (جسر بين fleet وhr)."""

from ehimaya.orm import Model, Date, Many2one


class Driver(Model):
    _name = "fleet_hr.driver"
    _description = "سائق مركبة"
    _rec_name = "agent_id"
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    agent_id = Many2one("hr.agent", "السائق", required=True)
    since = Date("منذ")
