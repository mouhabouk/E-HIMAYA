"""The closing report of a securing, OS21: an Arabic A4 document printed by WeasyPrint from the frozen closure (the
same digest as in the database, in the QR code), with the resources, the cases, the timeline, the commander's
signed report, the lessons and recommendations, and the list of the reference documents with their digests."""
# ruff: noqa: E501  (the page reads best unwrapped)

import html
from datetime import datetime
from typing import Any

import segno

from app.modules.ops import mission_sheet
from app.modules.programmes.securings import CASE_NAMES, REASON_NAMES

TUNIS = mission_sheet.TUNIS
KIND = {"agent": "عون", "vehicle": "آلية"}
LESSON = {"worked": "ما نجح", "improve": "ما يُحسَّن", "share": "ما يُنقل", "recommendation": "توصية"}
LESSON_STATUS = {"open": "مفتوحة", "in_progress": "جارية", "done": "منجزة", "dropped": "متروكة"}
LOG = {
    "arrival": "وصول",
    "away": "مغادرة المركز",
    "back": "عودة للمركز",
    "attendance": "الحضور الفعلي",
    "incident": "حادثة",
    "support": "طلب دعم",
    "par": "تفقّد الأفراد",
    "note": "ملاحظة",
    "alert": "إنذار",
    "level": "المستوى",
    "status": "الحالة",
}

_CSS = """
@page { size: A4; margin: 14mm 12mm 16mm; @bottom-center { content: counter(page) " / " counter(pages); font-size: 9pt; } }
body { font-family: "IBM Plex Sans Arabic", "Noto Sans Arabic", sans-serif; direction: rtl; font-size: 10pt; color: #111; }
.head { display: flex; justify-content: space-between; border-bottom: 2px solid #111; padding-bottom: 6px; font-weight: 600; font-size: 9.5pt; }
.head .qr { flex: none; text-align: center; } .head .qr img { width: 26mm; height: 26mm; }
h1 { text-align: center; font-size: 16pt; margin: 8px 0 0; } .sub { text-align: center; font-size: 9pt; color: #555; margin-bottom: 8px; }
h2 { font-size: 11pt; margin: 10px 0 4px; }
table { width: 100%; border-collapse: collapse; margin-bottom: 6px; } th, td { border: 1px solid #888; padding: 3px 5px; text-align: right; vertical-align: top; }
th { background: #EEF0F4; } td.t { width: 70px; white-space: nowrap; font-weight: 700; }
.box { border: 1px solid #888; border-radius: 6px; padding: 6px 8px; white-space: pre-wrap; }
.digest { font-family: monospace; font-size: 7.5pt; direction: ltr; text-align: left; word-break: break-all; }
.sim { display: inline-block; background: #F59E0B; color: #111; padding: 0 6px; border-radius: 6px; font-size: 8pt; font-weight: 700; }
"""


def _d(at: str | None) -> str:
    if not at:
        return "—"
    return datetime.fromisoformat(at).astimezone(TUNIS).strftime("%d/%m/%Y %H:%M")


def _t(at: str | None) -> str:
    return datetime.fromisoformat(at).astimezone(TUNIS).strftime("%d/%m %H:%M") if at else "—"


def render_html(ref: str, digest: str, closure: dict[str, Any], report: dict[str, Any] | None) -> str:
    e = html.escape
    x = closure["securing"]
    qr = segno.make(f"e-himaya:securing:{ref}:{digest}", error="m").svg_data_uri(scale=4, border=1)
    reasons = "، ".join(REASON_NAMES.get(r, r) for r in x.get("level_reasons") or [])
    resources = "".join(
        f"<tr><td>{KIND[r['kind']]}</td><td>{e(r['label'])}</td><td>{e(r['post'] or '—')}</td>"
        f"<td>{_t(r['starts_at'])} ← {_t(r['ends_at'])}</td><td>{_t(r['arrived_at'])}</td><td>{r['away_count']}</td></tr>"
        for r in x["resource_list"]
    )
    cases = "".join(
        f"<tr><td class='t'>{_t(c['at'])}</td><td>{CASE_NAMES[c['kind']]}</td><td>{c['count']}</td><td>{c['severity']}</td>"
        f"<td>{e(c['post'] or '—')}</td><td>{'تدخّل' if c['incident_id'] else {'treated': 'عولجت', 'evacuated': 'أُجليت', 'refused': 'رفض'}[c['outcome']]}</td></tr>"
        for c in x["case_list"]
    )
    log = "".join(
        f"<tr><td class='t'>{_t(g['at'])}</td><td>{LOG[g['kind']]}</td><td>{e(g['text'] or '')}"
        f"{(' · ' + str(g['figure'])) if g['figure'] is not None else ''}</td><td>{e(g['author_name'] or '')}</td></tr>"
        for g in x["log"]
    )
    lessons = "".join(
        f"<tr><td>{LESSON[r['kind']]}</td><td>{e(r['text'])}</td><td>{e(r['owner'] or '—')}</td>"
        f"<td>{r['due_on'] or '—'}</td><td>{LESSON_STATUS[r['status']] if r['kind'] == 'recommendation' else ''}</td></tr>"
        for r in x["lessons"]
    )
    docs = "".join(
        f"<tr><td>{e(d['name'])}</td><td>{d['size'] // 1024 or 1} ك.ب</td><td class='digest'>{d['digest']}</td></tr>"
        for d in closure.get("documents") or []
    )
    open_recs = closure.get("pending_recommendations") or []
    pending = (
        "<h2>توصيات غير منجزة عند الغلق</h2><table><tr><th>التوصية</th><th>المسؤول</th><th>الأجل</th><th>الحالة</th></tr>"
        + "".join(
            f"<tr><td>{e(r['text'])}</td><td>{e(r['owner'] or '—')}</td><td>{r['due_on'] or '—'}</td>"
            f"<td>{LESSON_STATUS[r['status']]}</td></tr>"
            for r in open_recs
        )
        + f'</table><div class="box"><b>تعليل الغلق:</b> {e(closure.get("pending_reason") or "")}</div>'
        if open_recs
        else ""
    )
    if report:
        commander = f"""<h2>تقرير القائد الميداني</h2>
<table><tr><th>القائد</th><td>{e(report.get("signed_by_name") or x.get("commander_name") or "—")}</td><th>وقّع</th><td>{_d(report.get("signed_at"))}</td></tr>
<tr><th>الحضور الفعلي</th><td>{report.get("attendance") if report.get("attendance") is not None else "—"}</td><th>اعتمدته القاعة</th><td>{e(report.get("reviewed_by_name") or "—")} {_d(report.get("reviewed_at"))}</td></tr></table>
<div class="box"><b>سير المهمة:</b> {e(report.get("narrative") or "")}</div>
<div class="box"><b>الصعوبات:</b> {e(report.get("difficulties") or "—")}</div>
<div class="box"><b>التوصيات:</b> {e(report.get("recommendations") or "—")}</div>
<div class="digest">SHA-256 {e(report.get("digest") or "")}</div>"""
    else:
        commander = ""
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><style>{_CSS}</style></head><body>
<div class="head"><div>الجمهورية التونسية<br>وزارة الداخلية<br>الديوان الوطني للحماية المدنية</div>
<div class="qr"><img src="{qr}" alt="QR"><div class="digest">{e(ref)}</div></div></div>
<h1>تقرير غلق تأمين</h1><div class="sub">{e(x["label"])} · {e(ref)}</div>
<table><tr><th>العنوان</th><td colspan="3">{e(x["title"])}</td></tr>
<tr><th>المكان</th><td>{e(x["place_name"] or "—")}{("<br>" + e(x["org"]["name"])) if x.get("org") else ""}</td><th>الولاية</th><td>{x["gouvernorat_code"]}</td></tr>
<tr><th>الفترة</th><td>من {_d(x["starts_at"])}<br>إلى {_d(x["ends_at"])}</td><th>الحضور</th><td>{x["attendance"] if x["attendance"] is not None else "—"}</td></tr>
<tr><th>المستوى</th><td>{"تظاهرة كبرى" if x["level"] == "major" else "عادي"}{(" · " + e(reasons)) if reasons else ""}</td><th>القائد الميداني</th><td>{e(x["commander_name"] or "—")}</td></tr></table>
{f'<h2>الوصف</h2><div class="box">{e(x["description"])}</div>' if x.get("description") else ""}
<h2>الموارد ({len(x["resource_list"])})</h2><table><tr><th>النوع</th><th>المورد</th><th>المركز</th><th>الفترة</th><th>الوصول</th><th>مغادرات</th></tr>{resources or '<tr><td colspan="6">—</td></tr>'}</table>
<h2>الحالات ({sum(c["count"] for c in x["case_list"])})</h2><table><tr><th>الساعة</th><th>الحالة</th><th>العدد</th><th>الخطورة</th><th>المركز</th><th>المآل</th></tr>{cases or '<tr><td colspan="6">—</td></tr>'}</table>
<h2>الخط الزمني</h2><table><tr><th>الساعة</th><th>الحدث</th><th>التفاصيل</th><th>من</th></tr>{log or '<tr><td colspan="4">—</td></tr>'}</table>
{commander}
{f"<h2>الدروس والتوصيات</h2><table><tr><th>الصنف</th><th>النص</th><th>المسؤول</th><th>الأجل</th><th>الحالة</th></tr>{lessons}</table>" if lessons else ""}
<h2>حوصلة القاعة</h2><div class="box">{e(closure["summary"])}</div>
{pending}
{f"<h2>الوثائق المرجعية المرفقة</h2><table><tr><th>الوثيقة</th><th>الحجم</th><th>البصمة</th></tr>{docs}</table>" if docs else ""}
<h2>الغلق</h2><table><tr><th>أغلقه</th><td>{e(closure.get("closed_by_name") or "—")}</td><th>الرقم</th><td dir="ltr">{e(closure.get("closed_by_number") or "—")}</td><th>في</th><td>{_d(closure.get("closed_at"))}</td></tr></table>
<div class="digest">SHA-256 {digest}</div>
<p class="sub">العتبات ونسب الموارد المقترحة <span class="sim">[SIM]</span> إلى أن يضبطها الديوان.</p>
</body></html>"""


def render_pdf(page: str) -> bytes:
    return mission_sheet.render_pdf(page)
