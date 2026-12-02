"""التحليل والمعرفة: الدروس المستخلصة وقاعدة المعرفة."""

from ehimaya.orm import Model, Char, Text


class Article(Model):
    _name = "knowledge.article"
    _description = "مقال"
    _rec_name = "title"
    title = Char("العنوان", required=True)
    category = Char("الباب")
    body = Text("المحتوى")


class Lesson(Model):
    _name = "knowledge.lesson"
    _description = "درس مستخلص"
    _rec_name = "title"
    title = Char("العنوان", required=True)
    incident_kind = Char("صنف الحادث")
    summary = Text("الخلاصة")
