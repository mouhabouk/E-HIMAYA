"""إدارة التنبيهات والتواصل: حملات التنبيه والتواصل مع المواطنين."""

from ehimaya.orm import Model, Char, Datetime, Many2one, Selection, Text


class Campaign(Model):
    _name = "alerts.campaign"
    _description = "حملة تنبيه"
    _rec_name = "title"
    title = Char("العنوان", required=True)
    channel = Selection([("sms", "رسائل قصيرة"), ("app", "التطبيق"), ("email", "البريد"), ("radio", "الإذاعة")], "القناة")
    governorate_id = Many2one("base.governorate", "الولاية")
    sent_at = Datetime("الإرسال")
    state = Selection([("draft", "مسودة"), ("sent", "أُرسلت")], "الحالة")
    text = Text("النص")
