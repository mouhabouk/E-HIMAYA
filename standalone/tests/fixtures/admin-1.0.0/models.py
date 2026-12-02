"""اللوحة الأم لمدير النظام: اللوحة الأم: المتجر، الكشف عن المنصة، السجل."""

from ehimaya.orm import Model, Char, Text


class Notice(Model):
    _name = "admin.notice"
    _description = "إعلان"
    _rec_name = "title"
    title = Char("العنوان", required=True)
    audience = Char("الموجه إليهم")
    body = Text("النص")
