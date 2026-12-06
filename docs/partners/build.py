"""Concept mockups of «ء-حماية شريك», the partner bodies' app, and the diagrams of the partner vision (Yamen, 2026-12-05).

Concept only: the app is not built. Each screen is drawn in the design system (docs/design-system.md: white base, royal
blue frame, category colours, IBM Plex Sans Arabic, Material Symbols) and carries the amber [SIM] badge. The texts come
from the partners-role proposal (parts 3 to 5) and from what the platform already holds (PRs 356-359, 365-376).

    python3 -I docs/partners/build.py          # writes docs/partners/mockups/*.html
    node docs/partners/render.mjs              # renders docs/partners/shots/*.png (Playwright, scale 2)
    python3 -I docs/partners/build.py --compress   # 256-colour PNGs (median cut, no dithering), a quarter of the size

The PNGs feed the atlas (scripts/atlas/concepts.py), the phase report, the project description and both decks.
"""

from __future__ import annotations

import html
from pathlib import Path

HERE = Path(__file__).resolve().parent
REPO = HERE.parents[1]
ICONS = REPO / "docs/deliverables/presentation/icons"
FONTS = "../../../apps/mobile/assets/fonts"
LOGO = "../../../apps/mobile/assets/brand/logo.png"
OUT = HERE / "mockups"

# Category colours of the design system (§2.1, §2.3): fill and tint/text pairs.
C = {
    "navy": ("#1F3FA0", "#E8EDFA", "#1F3FA0"), "red": ("#D7141A", "#FDE8E8", "#B3121A"),
    "green": ("#188038", "#E6F4EA", "#166B2E"), "purple": ("#7838A0", "#F2EAF8", "#5E2A80"),
    "teal": ("#00806A", "#E0F3EF", "#00695A"), "amber": ("#F5B400", "#FFF3D6", "#7A4B00"),
    "slate": ("#5B6478", "#EEF0F4", "#3E4657"), "sky": ("#1976D2", "#E3F0FB", "#0F5DA8"),
    "orange": ("#C25E00", "#FFF0E0", "#9A4A00"), "pink": ("#C2185B", "#FCE4EE", "#9C1449"),
}


def icon(name: str, color: str = "#FFFFFF", size: int = 22) -> str:
    svg = (ICONS / f"{name}.svg").read_text(encoding="utf-8")
    return svg.replace("<svg", f'<svg fill="{color}" width="{size}" height="{size}" aria-hidden="true"', 1) \
              .replace('height="48"', "").replace('width="48"', "")


def e(s: str) -> str:
    return html.escape(s, quote=True)


CSS = f"""
@font-face{{font-family:Plex;src:url({FONTS}/IBMPlexSansArabic-Regular.ttf);font-weight:400}}
@font-face{{font-family:Plex;src:url({FONTS}/IBMPlexSansArabic-Medium.ttf);font-weight:500}}
@font-face{{font-family:Plex;src:url({FONTS}/IBMPlexSansArabic-SemiBold.ttf);font-weight:600}}
@font-face{{font-family:Plex;src:url({FONTS}/IBMPlexSansArabic-Bold.ttf);font-weight:700}}
*{{box-sizing:border-box;margin:0;padding:0}}
body{{font-family:Plex,sans-serif;color:#182038;background:#fff}}
.phone{{width:390px;height:844px;overflow:hidden;position:relative;display:flex;flex-direction:column;background:#fff;
  border:4px solid #1F3FA0;border-radius:34px;box-shadow:inset 0 0 0 1px #C9A24A}}
.sb{{height:30px;display:flex;justify-content:space-between;align-items:center;padding:0 22px;font:600 13px Plex;color:#182038}}
.bar{{display:flex;align-items:center;gap:10px;padding:6px 16px 10px}}
.bar img{{width:34px;height:34px}}
.bar .t{{flex:1}}
.bar h1{{font:700 19px Plex}}
.bar .s{{font:500 12.5px Plex;color:#5B6478}}
.sim{{background:#F5B400;color:#182038;font:700 11px Plex;border-radius:999px;padding:3px 9px;white-space:nowrap}}
.body{{flex:1;overflow:hidden;padding:4px 14px 10px;display:flex;flex-direction:column;gap:10px}}
.card{{background:#fff;border:1px solid #E3E7EF;border-radius:16px;box-shadow:0 1px 3px rgb(24 32 56/6%);padding:12px}}
.tile{{width:40px;height:40px;border-radius:12px;display:flex;align-items:center;justify-content:center;flex:none}}
.row{{display:flex;align-items:center;gap:10px}}
.row .tx{{flex:1;min-width:0}}
.ct{{font:700 15px Plex}}
.cap{{font:500 12.5px Plex;color:#5B6478}}
.pill{{display:inline-block;border-radius:999px;padding:2px 10px;font:600 11.5px Plex;white-space:nowrap}}
.sec{{font:700 14px Plex;margin-top:2px}}
.chev{{color:#5B6478;font:700 18px Plex}}
.btns{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}}
.btn{{border-radius:14px;height:44px;display:flex;align-items:center;justify-content:center;gap:4px;font:700 13.5px Plex;
  border:1.5px solid #E3E7EF;background:#fff;color:#182038}}
.btn.p{{background:#1F3FA0;color:#fff;border-color:#1F3FA0}}
.btn.g{{background:#188038;color:#fff;border-color:#188038}}
.btn.r{{background:#fff;color:#B3121A;border-color:#F3B8B8}}
.btn.big{{height:52px;font-size:15.5px}}
.nav{{height:64px;border-top:1px solid #E3E7EF;display:flex;justify-content:space-around;align-items:center;padding-bottom:6px}}
.nav div{{display:flex;flex-direction:column;align-items:center;font:600 11px Plex;color:#5B6478;gap:2px}}
.nav div.on{{color:#1F3FA0}}
.map{{height:150px;border-radius:14px;position:relative;overflow:hidden;border:1px solid #E3E7EF;
  background:linear-gradient(135deg,#EAF3EC 0 40%,#E3EEF8 40% 100%)}}
.map svg.bg{{position:absolute;inset:0}}
.kpis{{display:grid;grid-template-columns:repeat(3,1fr);gap:6px}}
.kpi{{border-radius:12px;padding:8px;text-align:center}}
.kpi b{{display:block;font:700 20px Plex}}
.kpi span{{font:600 11px Plex}}
.foot{{font:500 11px Plex;color:#5B6478;text-align:center;padding:2px 10px 8px}}
.alert{{position:absolute;inset:0;background:linear-gradient(180deg,#0B1A3F,#152D78);color:#fff;display:flex;flex-direction:column;
  align-items:center;padding:60px 22px 26px;gap:12px;text-align:center}}
.ring{{width:120px;height:120px;border-radius:50%;background:#D7141A;display:flex;align-items:center;justify-content:center;
  box-shadow:0 0 0 14px rgb(215 20 26/25%),0 0 0 30px rgb(215 20 26/12%)}}
"""


def page(title: str, sub: str, body: str, nav: str | None = "inbox", overlay: str = "") -> str:
    navs = [("inbox", "الطلبات", "campaign"), ("map", "الخريطة", "map"), ("dir", "التعليمات", "policy"),
            ("me", "حسابي", "shield")]
    navhtml = "" if nav is None else '<div class="nav">' + "".join(
        f'<div class="{"on" if k == nav else ""}">{icon(i, "#1F3FA0" if k == nav else "#5B6478", 24)}{e(t)}</div>'
        for k, t, i in navs) + "</div>"
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{e(title)}</title>
<style>{CSS}</style></head><body><div class="phone">
<div class="sb"><span>09:41</span><span>ء-حماية شريك</span></div>
<div class="bar"><img src="{LOGO}" alt=""><div class="t"><h1>{e(title)}</h1><div class="s">{e(sub)}</div></div>
<span class="sim">[SIM] تصوّر</span></div>
<div class="body">{body}</div>{navhtml}{overlay}</div></body></html>"""


def tile(ic: str, tone: str, soft: bool = False) -> str:
    fill, tint, ink = C[tone]
    glyph = "#182038" if tone == "amber" and not soft else (ink if soft else "#FFFFFF")
    return f'<div class="tile" style="background:{tint if soft else fill}">{icon(ic, glyph)}</div>'


def pill(t: str, tone: str) -> str:
    _, tint, ink = C[tone]
    return f'<span class="pill" style="background:{tint};color:{ink}">{e(t)}</span>'


def navcard(ic: str, tone: str, t: str, s: str, end: str = '<span class="chev">‹</span>') -> str:
    return (f'<div class="card row">{tile(ic, tone)}<div class="tx"><div class="ct">{e(t)}</div>'
            f'<div class="cap">{e(s)}</div></div>{end}</div>')


def request(t: str, where: str, frm: str, tone: str = "red", ic: str = "campaign", tag: str = "طلب تدخل") -> str:
    return (f'<div class="card" style="border-color:{C[tone][0]};border-width:1.5px">'
            f'<div class="row">{tile(ic, tone)}<div class="tx"><div class="ct">{e(t)}</div>'
            f'<div class="cap">{e(where)}</div></div>{pill(tag, tone)}</div>'
            f'<div class="cap" style="margin-top:6px">من: {e(frm)}</div></div>')


def status_buttons(done: int = 1) -> str:
    names = ["استلمت", "أقبل", "أرفض", "في الطريق", "في المكان", "انتهى"]
    out = []
    for i, n in enumerate(names):
        cls = "btn p" if i == done else ("btn r" if n == "أرفض" else "btn")
        mark = "✓ " if i < done and n != "أرفض" else ""
        out.append(f'<div class="{cls}">{mark}{e(n)}</div>')
    return '<div class="sec">أزرار الحالة الموحّدة</div><div class="btns">' + "".join(out) + "</div>"


def mapbox(marks: str = "", h: int = 150) -> str:
    roads = ('<svg class="bg" viewBox="0 0 360 150" preserveAspectRatio="none"><path d="M0 110 C80 90 140 120 220 70 S330 40 360 30" '
             'stroke="#fff" stroke-width="9" fill="none"/><path d="M60 0 L120 150" stroke="#fff" stroke-width="6"/>'
             '<path d="M250 150 C240 110 280 90 300 0" stroke="#9EC5E8" stroke-width="10" fill="none"/></svg>')
    return f'<div class="map" style="height:{h}px">{roads}{marks}</div>'


def mark(x: int, y: int, tone: str, ic: str) -> str:
    return (f'<div style="position:absolute;left:{x}px;top:{y}px;width:30px;height:30px;border-radius:50% 50% 50% 0;'
            f'transform:rotate(-45deg);background:{C[tone][0]};display:flex;align-items:center;justify-content:center;'
            f'box-shadow:0 2px 4px rgb(0 0 0/25%)"><div style="transform:rotate(45deg);display:flex">{icon(ic, "#fff", 16)}</div></div>')


def kpis(items: list[tuple[str, str, str]]) -> str:
    return '<div class="kpis">' + "".join(
        f'<div class="kpi" style="background:{C[t][1]};color:{C[t][2]}"><b>{e(n)}</b><span>{e(l)}</span></div>'
        for n, l, t in items) + "</div>"


def foot(t: str) -> str:
    return f'<div class="foot">{e(t)}</div>'


# ---------------------------------------------------------------- shared screens
SCREENS: dict[str, tuple[str, str, str]] = {}  # id -> (title for captions, body, profile line)


def add(sid: str, caption: str, html_: str) -> None:
    SCREENS[sid] = (caption, html_, "")


add("c1-activation", "تفعيل الهاتف برمز QR تصدره الجهة", page("تفعيل الهاتف", "الخطوة الأولى لعون الجهة", f"""
<div class="card" style="text-align:center;padding:18px">
 <div class="ct" style="font-size:16px">امسح رمز التفعيل الذي سلّمته لك جهتك</div>
 <div class="cap" style="margin:4px 0 12px">الرمز مؤقت ويعمل مرة واحدة، ويحمل عنوان الخادم والجهة والملف</div>
 <svg width="170" height="170" viewBox="0 0 21 21" style="margin:auto;display:block;border:8px solid #fff;outline:1px solid #E3E7EF;border-radius:8px">
  <rect width="21" height="21" fill="#fff"/>
  {''.join(f'<rect x="{x}" y="{y}" width="1" height="1" fill="#182038"/>' for x in range(21) for y in range(21) if ((x*7+y*13+x*y) % 5 < 2) and not (x<8 and y<8) and not (x>12 and y<8) and not (x<8 and y>12))}
  <path d="M0 0h7v7H0zM14 0h7v7h-7zM0 14h7v7H0z" fill="#182038"/><path d="M1 1h5v5H1zM15 1h5v5h-5zM1 15h5v5H1z" fill="#fff"/>
  <path d="M2 2h3v3H2zM16 2h3v3h-3zM2 16h3v3H2z" fill="#182038"/>
 </svg>
</div>
<div class="card">
 <div class="row"><div class="tx"><div class="cap">الجهة</div><div class="ct">الحرس الوطني · إقليم نابل</div></div>{pill('شريك', 'teal')}</div>
 <div class="row" style="margin-top:8px"><div class="tx"><div class="cap">الملف</div><div class="ct">رئيس دورية</div></div></div>
 <div class="row" style="margin-top:8px"><div class="tx"><div class="cap">المصدر</div><div class="ct">المنظومة المتكاملة (مصدر واحد)</div></div>{icon('lock', '#188038', 20)}</div>
</div>
<div class="btn p big">تفعيل ثم اختيار الرقم السري</div>
{foot('الجهة تسحب التفعيل عن بعد إذا ضاع الهاتف، فيُمحى ما فيه عند اتصاله التالي')}""", nav=None))

add("c2-ringing", "طلب تدخل يرنّ فوق شاشة القفل", page("الطلبات", "", "", nav="inbox", overlay=f"""
<div class="alert"><span class="sim" style="position:absolute;top:16px;left:16px">[SIM] تصوّر</span>
<div style="font:600 13px Plex;opacity:.85">ء-حماية شريك · طلب تدخل عاجل</div>
<div class="ring">{icon('campaign', '#fff', 60)}</div>
<div style="font:700 24px Plex;margin-top:14px">غرق على الشاطئ</div>
<div style="font:500 15px Plex;opacity:.9">شاطئ المنصورة · قليبية · منذ دقيقة</div>
<div style="background:rgb(255 255 255/10%);border-radius:14px;padding:10px 14px;font:500 13.5px Plex;line-height:1.7">
 من: قاعة العمليات الجهوية بنابل<br>إلى: الحرس البحري (في مجال تدخلكم)<br>شخصان في الماء، فريق الحماية في الطريق</div>
<div style="flex:1"></div>
<div style="display:grid;grid-template-columns:1fr 1fr;gap:10px;width:100%">
 <div class="btn big" style="background:#fff;color:#B3121A;border:0">أرفض بسبب</div>
 <div class="btn big g" style="border:0">أقبل بالوسيلة</div></div>
<div style="font:500 12px Plex;opacity:.8">يرنّ حتى الاستلام · رسالة SMS بديلة عند غياب الإنترنت</div></div>"""))

add("c3-incident", "الحادثة: الخريطة والحالة والرسائل مع القاعة", page("غرق على الشاطئ", "طلب #N-2291 · قليبية", f"""
{mapbox(mark(150, 60, 'red', 'sos') + mark(240, 30, 'navy', 'shield') + mark(70, 95, 'sky', 'location_on'))}
<div class="row" style="gap:6px;flex-wrap:wrap">{pill('الطبقات المسموحة للجهة فقط', 'slate')}{pill('ملاحة', 'navy')}{pill('حالتكم: مقبول', 'green')}</div>
{status_buttons(3)}
<div class="sec">رسائل مربوطة بالحادثة</div>
<div class="card" style="padding:10px"><div class="cap">القاعة · 09:38</div><div style="font:500 14px Plex">الضحيتان شرق الحاجز الصخري، زورقكم الأقرب</div></div>
<div class="card" style="padding:10px;background:#E8EDFA;border-color:#E8EDFA"><div class="cap">أنتم · 09:40</div><div style="font:500 14px Plex">الزورق 3 انطلق، الوصول خلال 6 دقائق</div></div>
<div class="btns" style="grid-template-columns:1fr 1fr"><div class="btn">{icon('sms', '#1F3FA0', 18)} رسالة</div><div class="btn g">{icon('smartphone', '#fff', 18)} اتصال بالقاعة</div></div>""", nav="map"))

add("c4-directives", "تعليمات لجنة إدارة الأزمة: عامة أو خاصة بالجهة", page("التعليمات", "محور «فيضانات الوطن القبلي» · مفعّل", f"""
<div class="row" style="gap:6px">{pill('الكل', 'navy')}{pill('خاصة بجهتي', 'slate')}{pill('لم أؤكد', 'amber')}</div>
<div class="card"><div class="row">{tile('policy', 'purple')}<div class="tx"><div class="ct">تأمين محاور الإجلاء نحو مراكز الإيواء</div>
<div class="cap">خاصة: الحرس الوطني · الحرس البري · أجل 12:00</div></div></div>
<div class="row" style="margin-top:8px;gap:6px">{pill('مستلَمة', 'green')}{pill('قيد التنفيذ', 'navy')}</div>
<div class="btns" style="grid-template-columns:1fr 1fr;margin-top:8px"><div class="btn">تحيين الحالة</div><div class="btn p">منجز</div></div></div>
<div class="card"><div class="row">{tile('campaign', 'red')}<div class="tx"><div class="ct">منع المرور على جسر وادي الشيبة</div>
<div class="cap">عامة لكل الجهات المفعّلة · 08:15</div></div></div>
<div class="row" style="margin-top:8px;gap:6px">{pill('أكّدت الاستلام', 'green')}</div></div>
<div class="card"><div class="row">{tile('groups', 'teal')}<div class="tx"><div class="ct">اجتماع اللجنة الجهوية 15:00</div>
<div class="cap">دعوة: ممثل الجهة · بالصوت والصورة</div></div>{pill('أؤكد الحضور', 'navy')}</div></div>
{foot('الخادم يفرز: التعليمة الخاصة بجهة أخرى لا تصل هذا الهاتف أصلا')}""", nav="dir"))

add("c5-request-any", "طلب في كل الاتجاهات: جهة إلى جهة أو إلى القاعة", page("طلب جديد", "من: الصحة · طاقم SAMU", f"""
<div class="card"><div class="ct">إلى من؟</div><div class="cap" style="margin-bottom:8px">الطلب يتمّ في كل الاتجاهات: بين الجهات، وبين الجهة والقاعة</div>
<div class="row" style="gap:6px;flex-wrap:wrap">{pill('القاعة الجهوية بسوسة', 'slate')}{pill('الحرس الوطني ✓', 'navy')}{pill('التجهيز', 'slate')}{pill('الغابات', 'slate')}</div></div>
<div class="card"><div class="ct">الطلب</div><div style="border:1.5px solid #E3E7EF;border-radius:12px;padding:10px;font:500 14px Plex;margin-top:6px;height:64px">فتح ممرّ لسيارة الإسعاف على A1 · كلم 54</div>
<div class="row" style="gap:6px;margin-top:8px">{pill('الأولوية: عاجل', 'red')}{pill('مربوط بالحادثة #N-3110', 'navy')}</div></div>
<div class="card row" style="background:#E0F3EF;border-color:#E0F3EF">{tile('location_on', 'teal')}<div class="tx"><div class="ct">موقع فريق الحماية</div><div class="cap">يظهر للجهة المطلوبة في هذا الطلب فقط، ويُحجب عند غلقه</div></div>{pill('لهذا الطلب', 'teal')}</div>
<div class="card row">{tile('visibility_off', 'slate', True)}<div class="tx"><div class="ct">خارج الطلب</div><div class="cap">لا ترى أي جهة مواقع فرقنا</div></div></div>
<div class="btn p big">إرسال الطلب</div>
{foot('القاعة ترى كل طلب بين الجهات وتتابعه، دون أن يمرّ بها')}""", nav="inbox"))

# ---------------------------------------------------------------- the twelve profiles (proposal part 3)
PROFILES = [
    ("p01-guard-patrol", "الحرس الوطني", "رئيس دورية", "navy", "shield", f"""
{request('طريق مقطوع بالمياه', 'الطريق الجهوية 27 · بني خلاد', 'قاعة العمليات الجهوية بنابل', 'red', 'thunderstorm')}
{mapbox(mark(120, 70, 'red', 'thunderstorm') + '<div style="position:absolute;left:150px;top:40px;width:120px;height:8px;background:repeating-linear-gradient(90deg,#D7141A 0 10px,#fff 10px 16px);transform:rotate(-20deg);border-radius:4px"></div>')}
{navcard('flag', 'navy', 'تسجيل غلق طريق أو حاجز', 'برسمه على الخريطة فيظهر في الخريطة التفاعلية')}
{navcard('location_on', 'purple', 'مسح المفقود', 'القطاعات وما مُسح منها: 4 من 9')}
{navcard('groups', 'green', 'تنفيذ أمر الإجلاء', 'عدّ من أُخلي: 37 شخصا')}
<div class="btns" style="grid-template-columns:1fr 1fr"><div class="btn r">أرفض بسبب</div><div class="btn p">أقبل باسم الدورية</div></div>"""),
    ("p02-guard-coast", "الحرس البحري", "قائد زورق", "sky", "location_on", f"""
<div class="sec">ألوان الشواطئ اليوم</div>
<div class="card" style="padding:8px 12px">{''.join(f'<div class="row" style="padding:5px 0;border-bottom:1px solid #E3E7EF"><div class="tx"><div class="ct" style="font-size:14px">{b}</div></div>{pill(t, c)}</div>' for b, t, c in [('المنصورة · قليبية', 'أحمر: سباحة ممنوعة', 'red'), ('الحمامات الشمالية', 'برتقالي: حذر', 'orange'), ('رأس الدرك', 'أخضر', 'green')])}</div>
{request('غرق: شخصان في الماء', 'المنصورة · 300 م من الحاجز', 'قاعة العمليات الجهوية بنابل', 'red', 'sos')}
{mapbox(mark(220, 50, 'red', 'sos') + mark(160, 90, 'sky', 'location_on'), 130)}
{navcard('thunderstorm', 'sky', 'تنبيهات الشواطئ والطقس البحري', 'رياح 45 كلم/س · موج 2.5 م')}"""),
    ("p03-police-field", "الشرطة", "عون ميداني", "slate", "policy", f"""
{request('تأمين محيط حريق مستودع', 'المنطقة الصناعية · بن عروس', 'قاعة العمليات الجهوية ببن عروس', 'orange', 'local_fire_department', 'تأمين')}
{mapbox(mark(150, 55, 'orange', 'local_fire_department') + '<div style="position:absolute;left:105px;top:20px;width:120px;height:110px;border:3px dashed #3E4657;border-radius:50%"></div>')}
{navcard('flag', 'slate', 'تأمين المحيط وتحويل المرور', 'نقطتا تحويل · الطريق X20')}
{navcard('groups', 'teal', 'التطابق مع المركز في التظاهرة', 'موقع الحماية والحالات الجارية')}
{navcard('location_on', 'amber', 'اقتراح عنوان خطر', 'يصل إلى تحذيرات العنوان بعد المراجعة')}"""),
    ("p04-police-investigation", "الشرطة", "ضابط بحث", "slate", "gavel", f"""
<div class="card"><div class="ct">طلب المحضر والصور</div><div class="cap" style="margin:4px 0 8px">لا يُفتح إلا بسبب مكتوب يُسجَّل في سجل التدقيق</div>
<div style="border:1.5px solid #E3E7EF;border-radius:12px;padding:10px;font:500 13.5px Plex;color:#5B6478;height:70px">السبب: بحث عدلي، إنابة عدد 2026/114…</div>
<div class="btn p" style="margin-top:8px">إرسال الطلب إلى القاعة</div></div>
{navcard('fact_check', 'navy', 'التحقق من بصمة المحضر', 'مسح رمز QR المحضر: البصمة مطابقة', pill('مطابق', 'green'))}
{navcard('verified', 'green', 'ختم الأدلة', 'الصور والتسجيلات بختمها الزمني')}
{navcard('visibility_off', 'slate', 'ما لا يظهر أبدا', 'هوية المبلّغ وهاتفه دون سبب مكتوب')}"""),
    ("p05-health-samu", "الصحة", "طاقم SAMU", "green", "medical_services", f"""
{request('اصطدام حافلة: مصابون', 'الطريق السيارة A1 · كلم 54', 'قاعة العمليات الجهوية بسوسة', 'red', 'medical_services')}
<div class="sec">الفرز الميداني START (بالعدد، دون هوية)</div>
{kpis([('3', 'أحمر · فوري', 'red'), ('7', 'أصفر · مؤجل', 'amber'), ('12', 'أخضر · بسيط', 'green')])}
<div class="sec">المستشفى من الطاقة الحية</div>
{navcard('apartment', 'green', 'سهلول الجامعي · 14 دقيقة', 'استعجالي متاح · أسرّة إنعاش 2', pill('إبلاغ مسبق', 'navy'))}
{navcard('apartment', 'slate', 'فرحات حشاد · 19 دقيقة', 'قارب التشبع', pill('مشبع', 'red'))}"""),
    ("p06-health-hospital", "الصحة", "منسّق مستشفى", "green", "apartment", f"""
<div class="card"><div class="row">{tile('apartment', 'green')}<div class="tx"><div class="ct">مستشفى سهلول الجامعي</div><div class="cap">آخر تحيين منذ 12 دقيقة</div></div>{pill('تذكير بالتحيين', 'amber')}</div></div>
<div class="sec">تحيين الطاقة بلمسة</div>
{''.join(f'<div class="card row" style="padding:10px 12px"><div class="tx"><div class="ct">{n}</div></div><div class="btn" style="width:40px;height:40px">−</div><div style="font:700 22px Plex;width:44px;text-align:center">{v}</div><div class="btn p" style="width:40px;height:40px">+</div></div>' for n, v in [('أسرّة متاحة', '18'), ('الاستعجالي', '4'), ('إنعاش', '2'), ('أكسجين (ساعات)', '36')])}
{navcard('medical_services', 'red', 'مصابون معلَنون: 3 (أحمر)', 'طاقم SAMU سوسة · الوصول 10:12', pill('تأكيد الاستقبال', 'green'))}"""),
    ("p07-committee-governor", "اللجنة الجهوية", "الوالي، رئيس اللجنة", "purple", "account_tree", f"""
<div class="card"><div class="row">{tile('gavel', 'purple')}<div class="tx"><div class="ct">طلب قرار: إجلاء حي الرياض</div><div class="cap">من قائد الميدان · منذ 8 دقائق</div></div>{pill('عاجل', 'red')}</div></div>
<div class="sec">نافذة القرار المصغّرة</div>
{kpis([('312', 'معرّضون', 'red'), ('2', 'مراكز إيواء', 'teal'), ('A2', 'مستوى الولاية', 'amber')])}
{mapbox(mark(140, 60, 'red', 'thunderstorm') + mark(230, 40, 'teal', 'apartment'), 120)}
<div class="btn p big">{icon('verified', '#fff', 20)} توقيع القرار بالبصمة</div>
<div class="btn r">رفع الولاية إلى «أزمة»</div>"""),
    ("p08-committee-member", "اللجنة الجهوية", "عضو ممثل جهة", "purple", "groups", f"""
<div class="card"><div class="row">{tile('groups', 'teal')}<div class="tx"><div class="ct">اجتماع اللجنة الجهوية بنابل</div><div class="cap">اليوم 15:00 · بالصوت والصورة من اللوحة</div></div></div>
<div class="btns" style="grid-template-columns:1fr 1fr;margin-top:8px"><div class="btn r">أعتذر</div><div class="btn g">أؤكد الحضور</div></div></div>
<div class="sec">تعليمات جهتي</div>
{navcard('policy', 'purple', 'فتح مسلك بديل نحو مركز الإيواء 2', 'التجهيز · أجل 14:00', pill('قيد التنفيذ', 'navy'))}
{navcard('policy', 'purple', 'جرد الآليات المتاحة في الإقليم', 'التجهيز · منجز 11:20', pill('منجز', 'green'))}
{navcard('fact_check', 'slate', 'محضر الاجتماع السابق', 'مغلق للقراءة فقط · PDF')}"""),
    ("p09-committee-national", "اللجنة الوطنية", "رئيس اللجنة أو الوزير", "purple", "public", f"""
<div class="sec">الصورة الوطنية للولايات</div>
<div class="card" style="padding:10px"><div style="display:grid;grid-template-columns:repeat(6,1fr);gap:4px">{''.join(f'<div style="height:30px;border-radius:6px;background:{c};font:700 10px Plex;color:{"#182038" if c in ("#F5B400","#E6F4EA") else "#fff"};display:flex;align-items:center;justify-content:center">{n}</div>' for n, c in [('تونس', '#F5B400'), ('أريانة', '#E6F4EA'), ('بن عروس', '#F5B400'), ('منوبة', '#E6F4EA'), ('نابل', '#D7141A'), ('زغوان', '#F5B400')] + [(w, '#E6F4EA') for w in ['بنزرت', 'باجة', 'جندوبة', 'الكاف', 'سليانة', 'سوسة', 'المنستير', 'المهدية', 'صفاقس', 'القيروان', 'القصرين', 'سيدي بوزيد']])}</div>
<div class="row" style="gap:6px;margin-top:8px">{pill('أزمة 1', 'red')}{pill('يقظة 3', 'amber')}{pill('عادي 20', 'green')}</div></div>
{navcard('gavel', 'purple', 'طلبات القرار: 2', 'نابل: إعلان كارثة · زغوان: تعزيز جوي', pill('2', 'red'))}
<div class="btn p big">إعلان الكارثة والتعليمات للجان</div>
{foot('تتبّع الاستلام لكل لجنة ولكل جهة')}"""),
    ("p10-forest-tower", "إدارة الغابات", "مراقب برج أو عون غابي", "teal", "local_fire_department", f"""
<div class="card"><div class="ct">بلاغ بؤرة من البرج</div><div class="cap">برج جبل عبد الرحمان · مجال الرؤية 270°</div>
<div class="row" style="margin-top:8px;gap:12px"><div style="width:110px;height:110px;border-radius:50%;border:2px solid #E3E7EF;position:relative;flex:none">
<div style="position:absolute;left:50%;top:8px;width:4px;height:47px;background:#D7141A;transform-origin:bottom;transform:translateX(-50%) rotate(52deg);border-radius:2px"></div>
<span style="position:absolute;top:2px;left:50%;transform:translateX(-50%);font:700 11px Plex">ش</span></div>
<div class="tx"><div class="cap">اتجاه الدخان</div><div class="ct" style="font-size:22px">52° شمال شرق</div><div class="cap">المسافة التقديرية 4.2 كلم</div>{pill('صورة مرفقة', 'teal')}</div></div>
<div class="btn r" style="margin-top:8px;background:#D7141A;color:#fff;border-color:#D7141A">إرسال البلاغ إلى القاعة</div></div>
{navcard('map', 'teal', 'المسلك ونقطة الماء على الخريطة', 'الدلالة لفرق الحماية')}
{navcard('timer', 'orange', 'مراقبة عودة الاشتعال', 'بعد الإطفاء · 48 ساعة')}"""),
    ("p11-army-liaison", "الجيش الوطني", "ضابط الاتصال", "orange", "flag", f"""
{request('طلب دعم: إجلاء جوي', 'بني خلاد · عائلات محاصرة بالمياه', 'لجنة إدارة الأزمة (الأمر موقّع)', 'orange', 'flag', 'طلب دعم')}
<div class="card"><div class="ct">القبول بالوسيلة والموعد</div>
<div class="row" style="margin-top:8px;gap:6px">{pill('مروحية', 'navy')}{pill('الموعد 13:30', 'navy')}</div>
<div class="row" style="margin-top:8px;gap:6px">{pill('مقبول', 'green')}{pill('قيد التنفيذ', 'amber')}</div></div>
{mapbox(mark(130, 60, 'orange', 'flag') + mark(220, 40, 'sky', 'location_on'), 120)}
{navcard('location_on', 'sky', 'مناطق الهبوط ونقاط الماء', 'من الخريطة التفاعلية')}
{foot('لا تُخزَّن مواقع وحدات الجيش ولا وسائله: القبول والموعد وحالة التنفيذ فقط')}"""),
    ("p12-equipment-engineer", "إدارة التجهيز", "مهندس أو رئيس حظيرة", "amber", "engineering", f"""
{request('طلب آلية: جرافة', 'الطريق المحلية 541 · انزلاق تربة', 'قاعة العمليات الجهوية بزغوان', 'amber', 'engineering', 'آلية')}
{navcard('flag', 'red', 'غلق طريق أو فتحه على الخريطة', 'جسر وادي الشيبة: مغلق منذ 07:40')}
<div class="card"><div class="ct">معاينة بناء بالصور</div><div class="cap">نهج الجمهورية عدد 14 · 3 صور</div>
<div class="btns" style="margin-top:8px"><div class="btn" style="border-color:#188038;color:#166B2E">صالح</div><div class="btn p" style="background:#F5B400;border-color:#F5B400;color:#182038">مشروط</div><div class="btn r">ممنوع الدخول</div></div></div>
<div class="btns" style="grid-template-columns:1fr 1fr"><div class="btn r">أرفض بسبب</div><div class="btn p">أقبل بالموعد 10:30</div></div>"""),
]

for sid, body_, profile, tone, ic, inner in PROFILES:
    head = f'<div class="card row" style="background:{C[tone][1]};border-color:{C[tone][1]}">{tile(ic, tone)}<div class="tx"><div class="ct">{e(body_)}</div><div class="cap" style="color:{C[tone][2]}">ملف: {e(profile)}</div></div>{pill("شريك", "teal")}</div>'
    SCREENS[sid] = (f"{body_} · {profile}", page(body_, profile, head + inner), profile)


# ---------------------------------------------------------------- landscape diagrams
DCSS = CSS + """
.sheet{width:1600px;height:900px;padding:40px 56px;display:flex;flex-direction:column;gap:18px;background:#fff;
  border:10px solid #1F3FA0;box-shadow:inset 0 0 0 2px #C9A24A;position:relative}
.sheet h1{font:700 34px Plex}
.sheet .lead{font:500 19px Plex;color:#5B6478}
.sheet .sim{position:absolute;top:30px;left:40px;font-size:15px;padding:5px 14px}
.box{border-radius:18px;border:1.5px solid #E3E7EF;padding:16px 18px;background:#fff;box-shadow:0 1px 3px rgb(24 32 56/6%)}
.box .ct{font-size:19px}.box .cap{font-size:15px;line-height:1.6}
.sheet .pill{font-size:15px;padding:4px 14px}
"""


def sheet(title: str, lead: str, inner: str) -> str:
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>{e(title)}</title><style>{DCSS}</style></head>
<body><div class="sheet"><span class="sim">[SIM] تصوّر</span><div class="row" style="gap:16px"><img src="{LOGO}" style="width:56px" alt="">
<div><h1>{e(title)}</h1><div class="lead">{e(lead)}</div></div></div>{inner}</div></body></html>"""


BODIES = [("الحرس الوطني", "navy", "shield"), ("الشرطة", "slate", "policy"), ("الجيش الوطني", "orange", "flag"),
          ("الصحة", "green", "medical_services"), ("إدارة الغابات", "teal", "local_fire_department"),
          ("إدارة التجهيز", "amber", "engineering"), ("اللجان الجهوية", "purple", "account_tree"),
          ("اللجنة الوطنية", "purple", "public")]


def body_chip(n: str, t: str, ic: str) -> str:
    return (f'<div class="box row" style="padding:10px 12px">{tile(ic, t)}<div class="tx"><div class="ct" style="font-size:17px">{e(n)}</div>'
            f'<div class="cap" style="font-size:13px">شريك · تطبيق «ء-حماية شريك»</div></div></div>')


DIAGRAMS = {
    "d1-coordination": ("كيف يتمّ التنسيق: كل جهة شريك", sheet(
        "كيف يتمّ التنسيق: كل جهة شريك",
        "مصدر واحد للمعلومة: القاعة تستقبل وتوجّه، لجنة إدارة الأزمة تأمر، والجهات الشريكة تستلم وتنفّذ وتردّ",
        f"""<div style="display:grid;grid-template-columns:1fr 1.15fr 1fr;gap:26px;flex:1;align-items:center">
<div style="display:flex;flex-direction:column;gap:10px">{''.join(body_chip(*b) for b in BODIES[:4])}</div>
<div style="display:flex;flex-direction:column;gap:16px">
 <div class="box" style="border:2px solid #7838A0"><div class="row">{tile('gavel', 'purple')}<div class="tx"><div class="ct">لجنة إدارة الأزمة (اللوحة)</div>
 <div class="cap">تفتح الموضوع، تفعّل مقاعد الجهات، تصدر الأوامر والتعليمات العامة والخاصة، وتتابع مصفوفة الجهات</div></div></div></div>
 <div style="text-align:center;font:700 26px Plex;color:#7838A0">⇅</div>
 <div class="box" style="border:2px solid #1F3FA0"><div class="row">{tile('hub', 'navy')}<div class="tx"><div class="ct">القاعة المركزية والقاعات الجهوية</div>
 <div class="cap">تستقبل البلاغات كما اليوم، تلحق ما يخص الأزمة بمحورها، وتوجّه الطلب إلى الجهة التي يقع في مجالها</div></div></div></div>
 <div style="text-align:center;font:700 26px Plex;color:#1F3FA0">⇅</div>
 <div class="box" style="background:#E0F3EF;border-color:#E0F3EF"><div class="row">{tile('database', 'teal')}<div class="tx"><div class="ct">المصدر الواحد والمزامنة</div>
 <div class="cap">محور الأزمة، نافذة القرار، الخريطة التفاعلية، طلبات التدخل والموارد: نفس المعلومة في اللوحة وفي كل تطبيق</div></div></div></div>
</div>
<div style="display:flex;flex-direction:column;gap:10px">{''.join(body_chip(*b) for b in BODIES[4:])}</div></div>
<div class="row" style="gap:10px;justify-content:center">{pill('طلب تدخل ← استلمت ← أقبل ← في الطريق ← في المكان ← انتهى', 'navy')}{pill('الطلب في كل الاتجاهات: جهة ↔ جهة ↔ القاعة', 'teal')}{pill('الخادم يفرض مجال كل جهة: ما خارجه غير موجود', 'slate')}{pill('مدير النظام يكشف ويحجب كل جزء', 'amber')}</div>""")),
    "d2-today-tomorrow": ("اليوم بلا اتفاقية، وغدا بضغطة زر", sheet(
        "اليوم بلا اتفاقية، وغدا بضغطة زر",
        "البنية الأساسية جاهزة في المنظومة؛ عند إمضاء الاتفاقية يفعّل مدير النظام الجهة، ثم تُبرمج الجزئيات حسب خصوصيتها",
        f"""<div style="display:grid;grid-template-columns:1fr 150px 1fr;gap:20px;flex:1;align-items:stretch">
<div class="box" style="display:flex;flex-direction:column;gap:12px"><div class="row">{tile('smartphone', 'slate')}<div class="tx"><div class="ct" style="font-size:24px">اليوم: جهة اتصال</div><div class="cap">الوضع الافتراضي، دون اتفاقية</div></div></div>
{''.join(f'<div class="row" style="gap:8px">{icon("check_circle", "#5B6478", 22)}<div class="cap" style="font-size:17px;color:#182038">{e(t)}</div></div>' for t in ['الجهة في دليل الاتصال برقمها ومسؤولها', 'القاعة تطلب تدخّلها بالهاتف كما الآن', 'العون يدوّن الاستلام والتنفيذ بعد المكالمة', 'لا حساب لها ولا ترى شيئا من المنظومة', 'تمثيليتها في لجنة الأزمة تجريبية [SIM]'])}
<div style="flex:1"></div><div class="box" style="background:#EEF0F4;border-color:#EEF0F4"><div class="cap" style="margin-bottom:8px">دليل الاتصال (نظام الاتصال OS20)</div>
{''.join(f'<div class="row" style="padding:6px 0;border-top:1px solid #E3E7EF">{tile(ic, t, True)}<div class="tx"><div class="ct" style="font-size:16px">{e(n)}</div><div class="cap" style="font-size:13px">{e(w)}</div></div><div class="btn g" style="width:120px;height:40px">اتصال</div></div>' for n, w, t, ic in [('الحرس الوطني · إقليم نابل', 'ضابط الاستمرار', 'navy', 'shield'), ('الإدارة الجهوية للصحة', 'منسّق الاستعجالي', 'green', 'medical_services'), ('إدارة التجهيز بنابل', 'رئيس الدائرة', 'amber', 'engineering')])}</div></div>
<div style="display:flex;flex-direction:column;align-items:center;justify-content:center;gap:14px">
<div style="width:120px;height:62px;border-radius:999px;background:#188038;position:relative;box-shadow:inset 0 0 0 3px #C9A24A"><div style="position:absolute;left:8px;top:7px;width:48px;height:48px;border-radius:50%;background:#fff"></div></div>
<div style="font:700 18px Plex;text-align:center">ضغطة زر<br><span class="cap" style="font-size:14px">مدير النظام، جهة بجهة</span></div>
<div style="font:700 40px Plex;color:#188038">←</div></div>
<div class="box" style="border:2px solid #188038;display:flex;flex-direction:column;gap:12px"><div class="row">{tile('handshake', 'green')}<div class="tx"><div class="ct" style="font-size:24px">غدا: جهة داخل المنظومة</div><div class="cap">بعد اتفاقية ممضاة</div></div></div>
{''.join(f'<div class="row" style="gap:8px">{icon("check_circle", "#188038", 22)}<div class="cap" style="font-size:17px;color:#182038">{e(t)}</div></div>' for t in ['تُفتح حساباتها ويديرها مسؤول حسابات الجهة', 'تستلم الطلبات والتعليمات في تطبيقها وتردّ', 'الإشعار الفوري يرنّ على هاتف العضو', 'مقعدها في لجنة الأزمة حقيقي ويُرفع [SIM]', 'جزئياتها تُبرمج حسب خصوصيتها (مكتبتها)'])}
<div style="flex:1"></div><div class="row" style="gap:14px;justify-content:center">{''.join(f'<img src="../shots/{n}.png" style="height:330px;border-radius:16px" alt="">' for n in ['c2-ringing', 'p01-guard-patrol', 'p05-health-samu', 'p12-equipment-engineer'])}</div></div></div>
<div class="box row" style="background:#FFF3D6;border-color:#FFF3D6">{tile('rocket_launch', 'amber')}<div class="tx"><div class="ct">لا يُعاد البناء: نفس الشيفرة، نفس المصدر، نفس الكتالوج</div><div class="cap">التطبيق نسخة ثالثة من شيفرة Flutter الحالية (tn.ehimaya.partners)، والشاشات تظهر حسب الجهة والملف من الكتالوج دون إصدار جديد</div></div></div>""")),
    "d3-layers": ("البنية الأساسية والجزئيات حسب كل جهة", sheet(
        "البنية الأساسية والجزئيات حسب كل جهة",
        "ثلاث طبقات: ما هو منجز ومشترك، ثم مكتبة لكل جهة تُبرمج عند الاتفاقية، ثم الجسور مع أنظمة الجهات",
        f"""<div style="display:flex;flex-direction:column;gap:22px;flex:1;justify-content:center">
<div class="box" style="border:2px solid #E3E7EF"><div class="row" style="margin-bottom:10px">{tile('lan' if False else 'hub', 'teal')}<div class="tx"><div class="ct">3. الجسور (interop)</div><div class="cap">جهة لها منظومتها: تبادل EDXL وCAP 1.2 مع المنظومة المتكاملة، والتطبيق يتصل بمصدرها</div></div>{pill('بعد الاتفاقية', 'amber')}</div></div>
<div class="box" style="border:2px solid #F5B400"><div class="row" style="margin-bottom:10px">{tile('account_tree', 'amber')}<div class="tx"><div class="ct">2. الجزئيات: مكتبة لكل جهة (12 ملفا في 8 جهات)</div><div class="cap">تُبرمج حسب خصوصية كل جهة على البنية نفسها</div></div>{pill('تصوّر · تُبرمج عند الاتفاقية', 'amber')}</div>
<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px">{''.join(f'<div class="box" style="padding:8px 10px"><div class="ct" style="font-size:15px">{e(n)}</div><div class="cap" style="font-size:13px">{e(s)}</div></div>' for n, s in [('الحرس الوطني', 'غلق الطرق، المفقود، الإجلاء، الشواطئ'), ('الشرطة', 'التأمين والمرور، المحضر بسبب مكتوب'), ('الصحة', 'الفرز START، الطاقة الحية للمستشفى'), ('اللجان', 'القرار الموقّع، رفع الولاية، المحضر'), ('الغابات', 'بلاغ البرج، المسلك، عودة الاشتعال'), ('الجيش', 'الدعم بالوسيلة والموعد، مناطق الهبوط'), ('التجهيز', 'الآليات، الطرق، معاينة البناء'), ('اللجنة الوطنية', 'الصورة الوطنية، إعلان الكارثة')])}</div></div>
<div class="box" style="border:2px solid #188038"><div class="row" style="margin-bottom:10px">{tile('verified', 'green')}<div class="tx"><div class="ct">1. البنية الأساسية المشتركة</div><div class="cap">موجودة في المنظومة اليوم، تخدم كل الجهات</div></div>{pill('منجز', 'green')}</div>
<div style="display:grid;grid-template-columns:repeat(4,1fr);gap:8px">{''.join(f'<div class="row" style="gap:6px">{icon("check_circle", "#188038", 20)}<div class="cap" style="color:#182038;font-size:14px">{e(t)}</div></div>' for t in ['وضع الجهة: اتصال أو داخل المنظومة', 'حسابات الجهات ومسؤول حساباتها', 'الإشعار الفوري على هاتف العضو', 'تعليمات اللجنة العامة والخاصة', 'تمثيلية الجهات في لجنة الأزمة', 'الإلحاق الآلي والتوجيه [SIM]', 'المحور المغلق ذاكرة للجهات', 'الكتالوج والمزامنة والتصدير والغلق'])}</div></div></div>""")),
    "d4-activation": ("تسلسل التفعيل: من الاتفاقية إلى أول طلب", sheet(
        "تسلسل التفعيل: من الاتفاقية إلى أول طلب",
        "ستّ خطوات، كل خطوة مسجّلة بتاريخها وكاتبها، والمدقق يقرأ السجل بعد الأزمة",
        '<div style="display:grid;grid-template-columns:repeat(6,1fr);gap:12px;flex:1;align-items:center">' + "".join(
            f'<div class="box" style="height:330px;display:flex;flex-direction:column;gap:10px;border-top:6px solid {C[t][0]}">'
            f'<div style="font:700 40px Plex;color:{C[t][0]}">{i}</div>{tile(ic, t)}<div class="ct">{e(h)}</div><div class="cap">{e(s)}</div></div>'
            for i, (h, s, t, ic) in enumerate([
                ("اتفاقية ممضاة", "بين الديوان والجهة، مع قائمة ممثليها وملفاتهم", "slate", "gavel"),
                ("ضغطة زر", "مدير النظام يحوّل الجهة من «جهة اتصال» إلى «داخل المنظومة» ويكشف مكتبتها", "green", "rocket_launch"),
                ("الحسابات", "مسؤول حسابات الجهة يضيف أعوانها ضمن السقف، ومدير النظام يقبل", "navy", "groups"),
                ("تفعيل الهواتف", "كل عون يمسح رمز QR مؤقتا: الخادم والجهة والملف", "teal", "smartphone"),
                ("المقعد في الأزمة", "رئيس القاعة يفعّل إدارة الأزمة، والمدير يفعّل مقعد الجهة ومجالها", "purple", "account_tree"),
                ("أول طلب", "بلاغ في مجال الجهة: يُلحق ويوجّه آليا فيرنّ هاتف العون", "red", "campaign"),
            ], 1)) + "</div>" + '<div style="display:grid;grid-template-columns:repeat(3,1fr);gap:12px">' + "".join(
            f'<div class="box row" style="background:{C[t][1]};border-color:{C[t][1]}">{tile(ic, t)}<div class="tx"><div class="ct">{e(h)}</div><div class="cap">{e(s)}</div></div></div>'
            for h, s, t, ic in [
                ("مجال كل مقعد", "الجهة، الوحدة الفرعية، النطاق الجغرافي، أصناف الحوادث؛ الخادم يفرضه في كل قراءة", "navy", "map"),
                ("خصوصية كل جهة", "الجيش: لا مواقع ولا وسائل · الصحة: أعداد دون هوية · هوية المبلّغ بسبب مكتوب فقط", "slate", "visibility_off"),
                ("الإنهاء", "غلق موضوع الأزمة يجمّد حسابات الممثلين آليا، والملف للقراءة فقط ذاكرةً للجهات", "purple", "lock"),
            ]) + "</div>")),
}


def contact_sheet() -> str:
    cards = "".join(
        f'<figure style="margin:0;text-align:center"><img src="../shots/{sid}.png" style="width:100%;border-radius:18px;box-shadow:0 2px 6px rgb(0 0 0/12%)" alt="{e(cap)}">'
        f'<figcaption style="font:700 15px Plex;margin-top:6px">{e(cap)}</figcaption></figure>'
        for sid, (cap, _, _) in SCREENS.items() if sid.startswith("p"))
    return f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>ملفات الجهات</title><style>{DCSS}
.grid{{display:grid;grid-template-columns:repeat(6,1fr);gap:18px 16px}}</style></head><body>
<div class="sheet" style="height:auto;width:1600px"><span class="sim">[SIM] تصوّر</span><div class="row" style="gap:16px"><img src="{LOGO}" style="width:56px" alt="">
<div><h1>«ء-حماية شريك»: اثنا عشر ملفا في ثماني جهات</h1><div class="lead">تطبيق واحد لكل الجهات؛ الشاشات تظهر حسب الجهة والملف من الكتالوج، فوق نواة مشتركة واحدة</div></div></div>
<div class="grid">{cards}</div></div></body></html>"""


def main() -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for sid, (_, doc, _) in SCREENS.items():
        (OUT / f"{sid}.html").write_text(doc, encoding="utf-8")
    for sid, (_, doc) in DIAGRAMS.items():
        (OUT / f"{sid}.html").write_text(doc, encoding="utf-8")
    (OUT / "d5-profiles.html").write_text(contact_sheet(), encoding="utf-8")
    print(f"{len(SCREENS)} screens, {len(DIAGRAMS) + 1} sheets → {OUT}")


CAPTIONS = {**{k: v[0] for k, v in SCREENS.items()}, **{k: v[0] for k, v in DIAGRAMS.items()},
            "d5-profiles": "اثنا عشر ملفا في ثماني جهات"}

def compress() -> None:
    from PIL import Image

    for f in sorted((HERE / "shots").glob("*.png")):
        Image.open(f).convert("RGB").quantize(256, method=Image.Quantize.MEDIANCUT, dither=Image.Dither.NONE).save(f, optimize=True)


if __name__ == "__main__":
    import sys

    compress() if "--compress" in sys.argv else main()
