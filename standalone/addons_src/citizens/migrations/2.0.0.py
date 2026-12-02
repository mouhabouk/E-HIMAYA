"""From citizens 1.0.0 to 2.0.0: the volunteers and doctors of the first version stay. A volunteer was known: approved,
intermittent, his period from today; his free skills become the catalogue's (a word it knows, else «أخرى» with the text
kept), his phone a Tunisian number when it is one. A doctor is reviewed again (his licence and workplace were never
checked): pending, a volunteer doctor, his specialty the catalogue's (else «طب عام»), his terms to accept on his next
declaration (marked accepted for the record of the first version)."""

import datetime as dt
import re

import sqlalchemy as sa

SKILL_WORDS = (("إسعاف", "الإسعافات الأولية"), ("غوص", "الغوص"), ("سياق", "سياقة العربات الثقيلة"), ("إطفاء", "الإطفاء"),
               ("إنقاذ", "البحث والإنقاذ"), ("لوجست", "الإسناد اللوجستي"), ("تمريض", "الرعاية الطبية"), ("طب", "الرعاية الطبية"))
SPECIALTY_WORDS = (("استعجال", "طب الاستعجالي"), ("إنعاش", "تخدير وإنعاش"), ("تخدير", "تخدير وإنعاش"), ("قلب", "أمراض القلب"),
                   ("أطفال", "طب الأطفال"), ("جراح", "الجراحة العامة"), ("عظام", "جراحة العظام"), ("حروق", "الجلد والحروق"),
                   ("نفس", "الطب النفسي"), ("عيون", "طب العيون"))


def _phone(v):
    v = re.sub(r"[\s.-]", "", v or "")
    if re.fullmatch(r"\d{8}", v):
        v = "+216" + v
    return v if re.fullmatch(r"\+216\d{8}", v) else None


def skills_of(text):
    got = [label for word, label in SKILL_WORDS if word in (text or "")]
    out = list(dict.fromkeys(got))
    return ("، ".join(out), None) if out else ("أخرى", text or None)


def specialty_of(text):
    for word, label in SPECIALTY_WORDS:
        if word in (text or ""):
            return label
    return "طب عام"


def migrate(conn):
    today = (dt.datetime.utcnow() + dt.timedelta(hours=1)).date()
    v = sa.table("citizens_volunteer", *(sa.column(c) for c in ("id", "skills", "other_skill", "phone", "status", "availability",
                                                                 "period_from", "location_consent", "submitted_at")))
    for r in conn.execute(sa.select(v)).fetchall():
        skills, other = skills_of(r.skills)
        conn.execute(sa.update(v).where(v.c.id == r.id).values(skills=skills, other_skill=other, phone=_phone(r.phone), status="approved",
                                                               availability="intermittent", period_from=today, location_consent="no",
                                                               submitted_at=dt.datetime.utcnow().replace(microsecond=0)))
    cols = {c["name"] for c in sa.inspect(conn).get_columns("citizens_doctor")}
    d = sa.table("citizens_doctor", *(sa.column(c) for c in ("id", "specialties", "phone", "status", "kind", "workplace", "terms",
                                                              "review_reason")), *([sa.column("specialty")] if "specialty" in cols else []))
    for r in conn.execute(sa.select(d)).fetchall():
        m = r._mapping
        conn.execute(sa.update(d).where(d.c.id == m["id"]).values(
            specialties=specialty_of(m.get("specialty")), phone=_phone(m["phone"]), status="pending", kind="volunteer",
            workplace="غير محدد", terms="yes", review_reason=f"من الإصدار الأول: الاختصاص «{m.get('specialty') or '—'}» ومكان العمل يُراجعان"))
