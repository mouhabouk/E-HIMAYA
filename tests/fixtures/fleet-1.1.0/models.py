"""الأسطول والوسائل والصيانة: المركبات والصيانة والوقود."""

from ehimaya.orm import Model, Char, Date, Float, Integer, Many2one, Selection


class Vehicle(Model):
    _name = "fleet.vehicle"
    _description = "مركبة"
    _rec_name = "plate"
    plate = Char("رقم اللوحة", required=True)
    kind = Selection([("fpt", "شاحنة إطفاء"), ("vsav", "سيارة إسعاف"), ("ladder", "سلّم آلي"), ("tanker", "صهريج"), ("light", "سيارة خفيفة")], "الصنف")
    unit_id = Many2one("base.unit", "الوحدة")
    km = Integer("العداد كم")
    gps = Char("جهاز التتبع", help="رقم جهاز GPS المركّب في المركبة")
    state = Selection([("ready", "جاهزة"), ("mission", "في مهمة"), ("repair", "في الصيانة")], "الحالة")


class Maintenance(Model):
    _name = "fleet.maintenance"
    _description = "صيانة"
    _rec_name = "kind"
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    date = Date("التاريخ")
    kind = Char("نوع الصيانة")
    cost = Float("الكلفة (د)")


class Fuel(Model):
    _name = "fleet.fuel"
    _description = "تزوّد بالوقود"
    _rec_name = "card"
    vehicle_id = Many2one("fleet.vehicle", "المركبة", required=True)
    date = Date("التاريخ")
    fuel = Selection([("gasoil", "قازوال"), ("gasoil50", "قازوال 50"), ("petrol", "بنزين")], "الوقود")
    litres = Float("اللترات")
    card = Char("بطاقة Agilis")
