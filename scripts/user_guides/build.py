#!/usr/bin/env python3
"""Builds the user guides in PDF and Word (Yamen, 2026-12-07: «دليل استعمال لكل دور ونوع مستعمل ثم دليل استعمال لكل جهة»):

  * one guide per role of app/core/security.py (27): docs/user-guides/roles/<role>.md
  * one guide per party that uses the system (citizen, institution, inspector...): docs/user-guides/parties/<slug>.md

Nothing is written twice. The hand-written files hold what only a person can say (the mission, the day's work step by
step, the limits); the builder adds, on every run:

  * how to sign in, once per surface (SURFACES), in every guide that uses that surface;
  * the role's dashboard screens, tabs and buttons, from docs/user-guides/screens.json, which
    scripts/user_guides/screens.py writes from the permissions catalogue (what an account of that role holds by
    default), with the atlas screenshot of each screen when --shots is given;
  * the role's screens of the apps and the portal, from scripts/atlas/apps_catalog.py (title and purpose), with their
    screenshots;
  * the rules every page follows (the four buttons, the three exports, what the administrator hides, closed records).

    python3 scripts/user_guides/build.py <out-dir> [--shots <atlas>/shots]   # <out-dir>/user-guides/{أدوار,جهات}/*
    python3 scripts/user_guides/build.py --check                            # CI «Quality»

The HTML, Word and PDF machinery is the operator guides' own (scripts/operator_guides/build.py): same style, same
font, same reference document.
"""

from __future__ import annotations

import argparse
import importlib.util
import json
import re
import shutil
import subprocess
import sys
import tempfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "docs/user-guides"

def _load(name: str, path: Path):
    spec = importlib.util.spec_from_file_location(name, path)
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


apps_catalog = _load("apps_catalog", ROOT / "scripts/atlas/apps_catalog.py")
og = _load("operator_guides", ROOT / "scripts/operator_guides/build.py")  # CSS, reference document, Word fixes

# ---------------------------------------------------------------- the guides

# Every surface an account reaches, and how it signs in (said once here, shown in every guide that uses it).
SURFACES: dict[str, tuple[str, str]] = {
    "dashboard": ("لوحة القيادة (المتصفح)", (
        "تُفتح لوحة القيادة في المتصفح على عنوان المنظومة الذي تسلّمه الإدارة. الحساب شخصي ينشئه مسؤول الحسابات "
        "(الوطني أو الجهوي) بدور ونطاق: ولاية واحدة أو النطاق الوطني. عند أول دخول تغيّر كلمة المرور المؤقتة وتفعّل "
        "التحقق الثنائي بتطبيق رموز على الهاتف (TOTP)، ثم يُطلب الرمز في كل دخول. القائمة لا تعرض إلا ما يسمح به "
        "دورك ونطاقك وما كشفه مدير النظام، والخادم يرفض ما حُجب حتى لو فُتح الرابط مباشرة. بعد مدة خمول يحددها مدير "
        "النظام تُغلق الجلسة آليا. من قائمة الحساب: اللغة (العربية، الفرنسية، الإنجليزية)، المظهر الفاتح أو الداكن، "
        "شكل القائمة ومكانها، وتسجيل الخروج.")),
    "staff_app": ("تطبيق الأعوان «ء-حماية ميدان» (الهاتف)", (
        "يُفعَّل الهاتف مرة واحدة بالرقم المهني ورمز تفعيل يسلّمه رئيس القاعة أو مسؤول الحسابات (يعمل مرة واحدة)، ثم "
        "تختار رمزا سريا من ستة أرقام يفتح التطبيق في كل مرة. يُطلب الرمز بعد خمس دقائق خارج التطبيق، وخمسة رموز "
        "خاطئة تمسح معطيات الهاتف فيُعاد التفعيل. يقرأ العون ميثاق استعمال التطبيق ويقبله. ما يُسجَّل دون شبكة يبقى "
        "في الهاتف ويُرسل وحده عند عودتها. أزرار سلامة الطاقم («طلب تعزيز» و«خطر على الطاقم») ظاهرة دائما ولا يحجبها أحد.")),
    "partner_app": ("تطبيق «ء-حماية شريك» (الهاتف)", (
        "عضو الجهة الشريكة لا يُنشئ حسابه بنفسه: تطلبه جهته من نظام الاتصال، ويفعّله مدير النظام وحده. يُفعَّل الهاتف "
        "برمز التفعيل ثم برمز سري من ستة أرقام كتطبيق الأعوان. الحساب لا يصل إلا إلى نافذة جهته: تعليماتها وطلباتها "
        "وتمثيليتها في لجنة الأزمة، والخادم يرفض كل ما سواها.")),
    "inspect_app": ("التفقدات الدورية في تطبيق الأعوان", (
        "يدخل المتفقّد إلى «التفقدات الدورية» من تطبيق الأعوان. يطلب تسجيل هاتفه، فيفعّل المتفقّد العام حسابه من صفحة "
        "«التفقّدات الدورية» (تبويب حسابات المتفقّدين)، ويسلّمه رمز التفعيل. المتفقّد الخارجي يتسلّم حسابا مؤقتا ينتهي "
        "بانتهاء مدته. لا يرى المتفقّد إلا مهامه هو.")),
    "citizen_app": ("تطبيق المواطن «ء-حماية» (الهاتف)", (
        "التطبيق مجاني بالعربية والفرنسية والإنجليزية. بعد اختيار اللغة وقراءة التعريف وقبول ميثاق الاستخدام، يُدخل "
        "المواطن رقم هاتفه فيصله رمز من ستة أرقام في رسالة قصيرة؛ الزائر دون رقم تونسي يدخل بالبريد الإلكتروني. "
        "يمكن المواصلة دون حساب بحصة محدودة من البلاغات، لكن الحساب يسمح بمتابعة البلاغات وتلقي مكالمة القاعة. "
        "لا تشارك الرمز مع أحد: أعوان الحماية المدنية لا يطلبونه أبدا. في خطر داهم على الحياة اتصل بالرقم 198 أولا.")),
    "portal": ("بوابة المؤسسات (المتصفح)", (
        "البوابة على عنوان مستقل عن لوحة القيادة. الحساب شخصي ببريد إلكتروني مؤكد، ويمكن أن يكون الشخص عضوا في "
        "أكثر من مؤسسة. ينشئ المسؤول مؤسسته (خمس مراحل) فتصبح «بانتظار المراجعة» لدى مصلحة الوقاية، ثم يدعو الأعضاء "
        "بالبريد ويحدد دور كل منهم. الصفحة الأولى تسمح دون حساب بالتحقق من شهادة سلامة وبفتح رابط موقع مباشر.")),
}

# (role, title, subtitle, surfaces, app groups of apps_catalog) — the order is the guides' numbering.
ROLES: list[tuple[str, str, str, tuple[str, ...], tuple[str, ...]]] = [
    ("citizen", "المواطن", "التبليغ والنجدة والسلامة الشخصية من الهاتف", ("citizen_app",),
     ("citizen:start", "citizen:main", "citizen:report", "citizen:emergency", "citizen:safety", "citizen:alerts", "citizen:settings")),
    ("volunteer", "المتطوع", "التسجيل والجاهزية والرد على الاستنفار", ("citizen_app",), ("citizen:volunteer",)),
    ("org_admin", "مسؤول المؤسسة", "ملف سلامة المؤسسة وأعضاؤها وشهادتها", ("portal", "citizen_app"),
     ("portal:public", "portal:orgs", "portal:orgwin", "citizen:institution")),
    ("org_member", "عضو فريق السلامة", "فضاء المؤسسة حسب الدور الذي منحه المسؤول", ("portal", "citizen_app"),
     ("portal:orgs", "citizen:institution")),
    ("operator", "مشغّل البلاغات", "قاعة العمليات: من النداء إلى الإغلاق", ("dashboard",), ()),
    ("ops_manager", "مدير العمليات", "رئيس القاعة: الوسائل والفرق والمناوبات والاعتماد", ("dashboard",), ()),
    ("field_commander", "القائد الميداني", "قيادة التدخل من القاعة ومن الخريطة الميدانية", ("dashboard",), ()),
    ("team_leader", "قائد فريق التدخل", "النوبة والمهمة ومراحلها والتقارير من الهاتف", ("staff_app",),
     ("staff:start", "staff:mission", "staff:field")),
    ("field_agent", "العون الميداني", "مهمة النوبة ومناوباتي وتكويني من الهاتف", ("staff_app",),
     ("staff:start", "staff:mission")),
    ("local_committee", "اللجنة المحلية", "أعضاء اللجنة الجهوية: متابعة الولاية ومستوى الإنذار", ("dashboard",), ()),
    ("central_committee", "اللجنة المركزية", "أعضاء اللجنة الوطنية: متابعة كل الولايات", ("dashboard",), ()),
    ("governor", "الوالي: اللجنة الجهوية", "الكوارث والأزمات المعلنة في الولاية، التوصيات والقرارات", ("dashboard",), ()),
    ("minister", "الوزير: اللجنة الوطنية", "الكوارث والأزمات المعلنة في كل الولايات، التوصيات والقرارات", ("dashboard",), ()),
    ("inspector_general", "المتفقّد العام", "برمجة التفقدات الدورية وتفعيل المتفقّدين والكشف للقاعات", ("dashboard",), ()),
    ("inspector", "المتفقّد", "تنفيذ مهام التفقد الدوري من الهاتف", ("inspect_app",), ("staff:inspect",)),
    ("inspector_external", "المتفقّد الخارجي", "مهام تفقد بحساب مؤقت", ("inspect_app",), ("staff:inspect",)),
    ("org_auditor", "مدقق المؤسسات: مصلحة الوقاية", "المؤسسات والشهادات وزيارات الوقاية", ("dashboard", "staff_app"),
     ("staff:prevention",)),
    ("personnel_officer", "قسم التصرف في الأفراد", "الملف الإداري للأعوان والتكوين المستمر", ("dashboard",), ()),
    ("maintenance_officer", "إدارة الصيانة والوسائل", "سجل الوسائل والأعطاب والصيانة والتتبع", ("dashboard",), ()),
    ("medical_coordinator", "المنسّق الطبي الجهوي", "توثيق الأطباء المتطوعين في الولاية", ("dashboard",), ()),
    ("content_editor", "محرر المحتوى", "التنبيهات والنصائح ودليل الطوارئ", ("dashboard",), ()),
    ("sysadmin", "مدير النظام", "الصلاحيات والإعدادات واللوحة الأم", ("dashboard",), ()),
    ("security_admin", "مسؤول أمن المنصة", "الحسابات والتدقيق وسجلات المنظومة", ("dashboard",), ()),
    ("ai_admin", "مسؤول نماذج الذكاء الاصطناعي", "إعدادات الذكاء الاصطناعي وبطاقات النماذج ومركز التدريب", ("dashboard",), ()),
    ("regional_account_admin", "مسؤول الحسابات الجهوي", "حسابات الولاية وأجهزة الأعوان", ("dashboard",), ()),
    ("auditor", "المدقق", "متابعة المنظومة للقراءة فقط عبر النافذة الممنوحة", ("dashboard",), ()),
    ("partner_body", "عضو جهة شريكة", "تعليمات الجهة وطلباتها وتمثيليتها في لجنة الأزمة", ("partner_app",), ()),
]

# (slug, title, subtitle, roles, app groups)
PARTIES: list[tuple[str, str, str, tuple[str, ...], tuple[str, ...]]] = [
    ("citizen", "المواطن", "التطبيق للمواطن والمتطوع والطبيب المتطوع", ("citizen", "volunteer"),
     ("citizen:main", "citizen:report", "citizen:safety", "citizen:volunteer")),
    ("institution", "المؤسسة", "بوابة المؤسسات وفضاء المؤسسة في التطبيق", ("org_admin", "org_member"),
     ("portal:orgs", "citizen:institution")),
    ("inspector", "المتفقّد", "التفقدات الدورية للوحدات وزيارات الوقاية للمؤسسات",
     ("inspector_general", "inspector", "inspector_external", "org_auditor"), ("staff:inspect", "staff:prevention")),
    ("commander", "القائد وفريق التدخل", "من أمر المهمة إلى سجل الوحدة الموقّع",
     ("field_commander", "team_leader", "field_agent"), ("staff:mission", "staff:field")),
    ("committee", "اللجان", "اللجنة المحلية والمركزية، الوالي والوزير", ("local_committee", "central_committee", "governor", "minister"), ()),
    ("ops-room", "قاعة العمليات", "القاعة الجهوية والمركزية وشاشة المركز", ("operator", "ops_manager"), ()),
    ("partners", "الجهات الشريكة", "الجهات المتداخلة في إدارة الأزمة", ("partner_body",), ()),
    ("services", "المصالح الجهوية والمركزية", "الأفراد، الصيانة، الوقاية، الطب", ("personnel_officer", "maintenance_officer", "org_auditor", "medical_coordinator"), ()),
    ("administration", "إدارة المنظومة", "مدير النظام، الأمن، الذكاء الاصطناعي، الحسابات، المحتوى",
     ("sysadmin", "security_admin", "ai_admin", "regional_account_admin", "content_editor"), ()),
    ("oversight", "الرقابة والتدقيق", "المدقق ومتابعة المنظومة للقراءة فقط", ("auditor",), ()),
]

COMMON_RULES = """## قواعد مشتركة في كل الشاشات

* **الأزرار الأربعة:** كل صفحة فيها البحث والتحيين (التعديل) والإضافة والحذف (أو الأرشفة حيث يلزم حفظ السجل)، بنفس الاسم والأيقونة والترتيب والمكان في كل الصفحات. الزر الذي لا تراه إما أنه لا يخص دورك وإما أن مدير النظام حجبه.
* **التصدير بثلاث صيغ:** كل جدول أو قائمة أو تقرير يُصدَّر بالأزرار CSV · Excel · PDF، بهذا الترتيب. الوثيقة المطبوعة (أمر، شهادة، نشرة) تبقى PDF.
* **ما يكشفه مدير النظام وما يحجبه:** كل صفحة وتبويب وزر وطبقة خريطة يمكن أن يكشفها مدير النظام أو يحجبها للجميع أو لدور أو مجموعة أو حساب. الحجب لا يمحو أي معطى، والخادم يرفض ما حُجب حتى من رابط مباشر.
* **المعلومة الواحدة واحدة في كل مكان:** ما يُحيَّن في لوحة القيادة يظهر آليا في التطبيقات والبوابة وشاشة القاعة، والعكس.
* **السجل المغلق للقراءة فقط:** برنامج أو تأمين أو محور أو أي سجل أُغلق لا يُعدَّل، والشاشة تعرضه للقراءة.
* **الشارة الصفراء [SIM]:** معطى تجريبي أو مصدر محاكى، لا يُعتمد في قرار حقيقي.
* **كل عمل يُسجَّل:** الإضافة والتعديل والحذف والاطلاع على المعطيات الحساسة تُحفظ في سجل التدقيق مع صاحبها ووقتها.
"""


# ---------------------------------------------------------------- generated parts

def screens_data() -> dict:
    return json.loads((SRC / "screens.json").read_text(encoding="utf-8"))


def shot_name(nav: str) -> str:
    return "home" if nav == "/" else nav.strip("/").replace("/", "-").replace(":", "")


def img(path: Path | None, width: str) -> str:
    return f"\n\n![]({path.as_posix()}){{width={width}}}\n" if path else ""


def common_pages(data: dict) -> set[str]:
    """Pages every staff role holds (the decision window, the references...): told once, not in every guide."""
    staff = [r for r, *_ in ROLES if data["roles"].get(r)]
    sets = [{p["key"] for p in data["roles"][r]} for r in staff]
    return set.intersection(*sets) if sets else set()


def dashboard_md(role: str, data: dict, shots: Path | None) -> str:
    pages = data["roles"].get(role, [])
    common = common_pages(data)
    own = [p for p in pages if p["nav"] and p["key"] not in common]
    app = [p for p in pages if not p["nav"]]
    out: list[str] = []
    if own:
        out.append("## شاشاتك في لوحة القيادة\n")
        out.append(f"ما يفتحه حساب بهذا الدور دون أي قاعدة من مدير النظام: {len(own)} شاشة، مرتبة حسب أنظمة القائمة. "
                   "القائمة مولّدة من كتالوج الصلاحيات عند كل بناء، فكل شاشة جديدة تظهر هنا وحدها.\n")
        by_system: dict[str, list[dict]] = {}
        for p in own:
            by_system.setdefault(p["system"] or "", []).append(p)
        order = list(data["systems"]) + [""]
        for sys_key in sorted(by_system, key=order.index):
            out.append(f"### {data['systems'].get(sys_key, 'شاشات أخرى')}\n")
            for p in by_system[sys_key]:
                out.append(f"#### {p['name']}\n\nالمسار: `{p['nav']}`\n")
                if p["tabs"]:
                    out.append("التبويبات: " + "، ".join(p["tabs"]) + "\n")
                if p["buttons"]:
                    out.append("الأزرار: " + "، ".join(p["buttons"]) + "\n")
                if shots:
                    f = shots / f"{shot_name(p['nav'])}.jpg"
                    out.append(img(f if f.exists() else None, "92%"))
    if app:
        out.append("## ما يفتحه دورك في التطبيق\n")
        out.append("الصفحات والأزرار التي يحملها الدور في التطبيق، من كتالوج الصلاحيات:\n")
        out.append("| الصفحة | الأزرار |\n|---|---|")
        for p in app:
            out.append(f"| {p['name']} | {'، '.join(p['buttons'] + p['tabs']) or '—'} |")
        out.append("")
    return "\n".join(out) + "\n"


def app_md(groups: tuple[str, ...], shots: Path | None, heading: str = "## شاشاتك في التطبيق") -> str:
    if not groups:
        return ""
    out = [heading + "\n", "الشاشات كما يعرضها أطلس المنظومة، بعنوانها والغرض منها. النوافذ (ما يُفتح فوق شاشة) مذكورة تحت شاشتها.\n"]
    for g in groups:
        surface, key = g.split(":")
        title = apps_catalog.GROUPS[surface][key]
        out.append(f"### {title}\n")
        value = apps_catalog.VALUE.get(g)
        if value:
            out.append(f"> {value}\n")
        for sid, (grp, _parent, name, purpose) in apps_catalog.CATALOG.items():
            if grp != key or not sid.startswith({"citizen": ("c-", "w-"), "staff": ("s-", "sw-"), "portal": ("p-", "pw-")}[surface]):
                continue
            window = sid.startswith(("w-", "sw-", "pw-"))
            out.append(f"{'* ' if window else '#### '}{name}{':' if window else ''}\n\n{purpose}\n" if not window
                       else f"* **{name}:** {purpose}\n")
            if shots and not window:
                f = shots / f"{sid}.png"
                out.append(img(f if f.exists() else None, "34%"))
    return "\n".join(out) + "\n"


def access_md(surfaces: tuple[str, ...]) -> str:
    out = ["## الدخول\n"]
    for s in surfaces:
        name, text = SURFACES[s]
        out.append(f"**{name}.** {text}\n")
    return "\n".join(out) + "\n"


def role_meta(role: str) -> tuple[int, str, str, tuple[str, ...], tuple[str, ...]]:
    for i, (r, title, sub, surfaces, groups) in enumerate(ROLES, 1):
        if r == role:
            return i, title, sub, surfaces, groups
    raise KeyError(role)


def parties_of(role: str) -> list[str]:
    return [title for _, title, _, roles, _ in PARTIES if role in roles]


def role_source(role: str, data: dict, shots: Path | None) -> str:
    i, title, sub, surfaces, groups = role_meta(role)
    hand = (SRC / "roles" / f"{role}.md").read_text(encoding="utf-8")
    card = (
        "| | |\n|---|---|\n"
        f"| الدور | {title} (`{role}`) |\n"
        f"| الواجهة | {'، '.join(SURFACES[s][0] for s in surfaces)} |\n"
        f"| دليل الجهة | {'، '.join('دليل ' + p for p in parties_of(role))} |\n"
    )
    common = common_pages(data)
    shared = ""
    if data["roles"].get(role) and common:
        names = [p["name"] for p in data["roles"][role] if p["key"] in common]
        shared = ("\n**صفحات يفتحها كل الأعوان:** " + "، ".join(names) +
                  ". تظهر لكل حساب في فضاء الأعوان بما تسمح به صلاحياته داخلها، ولذلك لا تُكرَّر في قائمة شاشاتك.\n")
    return (card + "\n" + access_md(surfaces) + hand.strip() + "\n\n" + dashboard_md(role, data, shots) + shared + "\n"
            + app_md(groups, shots) + COMMON_RULES)


# The dashboard screens each party's guide shows (catalogue page keys); the full lists are in the role guides.
PARTY_SCREENS: dict[str, tuple[str, ...]] = {
    "inspector": ("inspections", "prevention", "certificates"),
    "commander": ("incidents", "field_drawing", "par", "crew"),
    "committee": ("command", "window", "axes", "disasters", "committee"),
    "ops-room": ("reports", "call_cards", "calls", "incidents", "map", "crew", "schedule_exchange", "resource_requests"),
    "partners": ("liaison", "axes"),
    "services": ("personnel", "training", "fleet", "tracking", "orgs", "doctors"),
    "administration": ("admin_board", "permissions", "settings", "accounts", "audit", "ai_settings", "notifications"),
    "oversight": ("dispatches",),
}


def key_screens_md(slug: str, data: dict, shots: Path | None) -> str:
    pages = {p["key"]: p for ps in data["roles"].values() for p in ps}
    keys = [k for k in PARTY_SCREENS.get(slug, ()) if k in pages and pages[k]["nav"]]
    if not keys:
        return ""
    out = ["## شاشات لوحة القيادة الأساسية\n",
           "أهم شاشات هذه الجهة في لوحة القيادة؛ القائمة الكاملة لكل دور، بتبويباتها وأزرارها، في دليل الدور.\n"]
    for k in keys:
        p = pages[k]
        out.append(f"### {p['name']}\n\nالمسار: `{p['nav']}`\n")
        if p["tabs"]:
            out.append("التبويبات: " + "، ".join(p["tabs"]) + "\n")
        if shots:
            f = shots / f"{shot_name(p['nav'])}.jpg"
            out.append(img(f if f.exists() else None, "92%"))
    return "\n".join(out) + "\n"


def party_source(slug: str, data: dict, shots: Path | None) -> str:
    _, title, sub, roles, groups = next(p for p in PARTIES if p[0] == slug)
    hand = (SRC / "parties" / f"{slug}.md").read_text(encoding="utf-8")
    rows = ["| الدور | ما يفعله | دليله |", "|---|---|---|"]
    surfaces: list[str] = []
    for r in roles:
        i, rt, rs, rsurf, _ = role_meta(r)
        rows.append(f"| {rt} | {rs} | دليل الدور {i}: {rt} |")
        surfaces += [s for s in rsurf if s not in surfaces]
    return ("## من يعمل في هذه الجهة\n\n" + "\n".join(rows) + "\n\n" + access_md(tuple(surfaces)) + hand.strip() + "\n\n"
            + key_screens_md(slug, data, shots) + app_md(groups, shots, "## الشاشات الأساسية في التطبيق") + COMMON_RULES)


# ---------------------------------------------------------------- HTML, PDF, Word

TEMPLATE = og.TEMPLATE.replace("دليل التشغيل $number$ من $total$", "$kicker$")
CSS = og.CSS + """
img { display: block; margin: 6px auto 14px; max-height: 125mm; object-fit: contain; page-break-before: avoid; border: 1px solid var(--line); border-radius: 8px; max-width: 100%; }
h4 { margin-bottom: 2px; }
"""


def build_one(text: str, out: Path, tmp: Path, ref: Path, kicker: str, title: str, subtitle: str, meta: str, pdf: bool) -> None:
    md = tmp / (out.name + ".md")
    md.write_text(text, encoding="utf-8")
    tpl = tmp / "tpl.html"
    logo = f'<img src="{og.LOGO.as_uri()}" alt="" style="border:0">' if og.LOGO.exists() else ""
    tpl.write_text(TEMPLATE.replace("$css$", CSS.replace("{fonts}", og.FONTS.as_uri())).replace("$logo$", logo)
                   .replace("$kicker$", kicker).replace("$subtitle$", subtitle).replace("$meta$", meta), encoding="utf-8")
    fmt = "markdown-implicit_figures"
    og.run(["pandoc", str(md), "-f", fmt, "-t", "html5", "-s", "--toc", "--toc-depth=2", "--template", str(tpl),
            "--metadata", f"title={title}", "-o", f"{out}.html"])
    og.run(["pandoc", str(md), "-f", fmt, "-t", "docx", "--toc", "--toc-depth=2", "--reference-doc", str(ref),
            "-M", "dir=rtl", "-M", "lang=ar-TN", "-M", f"title={title}", "-M", f"subtitle={subtitle}",
            "-M", f"date={meta}", "-o", f"{out}.docx"])
    og.fix_docx(Path(f"{out}.docx"))
    if pdf:
        og.run(["node", str(ROOT / "scripts/guide/pdf.mjs"), f"{out}.html", f"{out}.pdf"])


# ---------------------------------------------------------------- check (CI, «Quality»)

def code_roles() -> list[str]:
    text = (ROOT / "services/api/app/core/security.py").read_text(encoding="utf-8")
    body = re.search(r"^class Role\(.*?\):\n(.*?)(?=^\S)", text, re.M | re.S)
    return re.findall(r'^\s+[A-Z_]+ = "([a-z_]+)"', body[1] if body else "", re.M)


def check() -> list[str]:
    errors: list[str] = []
    guided = [r for r, *_ in ROLES]
    for r in code_roles():
        if r not in guided:
            errors.append(f"role {r}: no user guide (a line in ROLES of scripts/user_guides/build.py and docs/user-guides/roles/{r}.md)")
    for r in guided:
        if not (SRC / "roles" / f"{r}.md").exists():
            errors.append(f"docs/user-guides/roles/{r}.md: missing")
        if not parties_of(r):
            errors.append(f"role {r}: in no party guide (PARTIES)")
    for slug, *_ in PARTIES:
        if not (SRC / "parties" / f"{slug}.md").exists():
            errors.append(f"docs/user-guides/parties/{slug}.md: missing")
    for _, _, _, roles, groups in PARTIES:
        for r in roles:
            if r not in guided:
                errors.append(f"party guide names an unknown role {r}")
    for *_, groups in ROLES + [(None, None, None, None, g) for *_, g in PARTIES]:
        for g in groups:
            s, _, k = g.partition(":")
            if k not in apps_catalog.GROUPS.get(s, {}):
                errors.append(f"app group {g}: not in scripts/atlas/apps_catalog.py GROUPS")
    data = screens_data()
    known = {p["key"] for ps in data["roles"].values() for p in ps}
    for slug, keys in PARTY_SCREENS.items():
        for k in keys:
            if k not in known:
                errors.append(f"PARTY_SCREENS[{slug}]: {k} is no role's page in screens.json")
    if sorted(data["roles"]) != sorted(code_roles()):
        errors.append("docs/user-guides/screens.json: its roles differ from security.py; run scripts/user_guides/screens.py")
    return errors


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("--shots", type=Path, help="the atlas screenshots (<atlas>/shots), shown under each screen")
    ap.add_argument("--check", action="store_true", help="fail when a role or a party has no guide (CI)")
    ap.add_argument("--no-pdf", action="store_true", help="HTML and Word only")
    ap.add_argument("--only", help="build one guide: a role (operator) or a party (party:citizen)")
    args = ap.parse_args()
    if args.check:
        errors = check()
        for e in errors:
            print("✖", e)
        if errors:
            sys.exit(f"{len(errors)} gap(s): update docs/user-guides/ (docs/user-guides/README.md)")
        print(f"user guides: {len(ROLES)} roles and {len(PARTIES)} parties, every role of the code has its guide")
        return
    if args.out is None:
        ap.error("out is needed (or --check)")
    if not shutil.which("pandoc"):
        print("note: pandoc missing, the user guides are skipped (sudo apt install -y pandoc)")
        return
    shots = args.shots if args.shots and args.shots.is_dir() else None
    data = screens_data()
    out = args.out / "user-guides"
    (out / "أدوار").mkdir(parents=True, exist_ok=True)
    (out / "جهات").mkdir(parents=True, exist_ok=True)
    commit = og.git("rev-parse", "--short", "HEAD") or "?"
    meta = f"الإصدار {date.today().isoformat()} · المستودع {commit} · يُولَّد آليًا بـ scripts/user_guides/build.py"
    pdf = not args.no_pdf and bool(shutil.which("node"))
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        ref = og.reference_docx(tmp)
        for i, (role, title, sub, _s, _g) in enumerate(ROLES, 1):
            if args.only and args.only != role:
                continue
            name = f"{i:02d}-دليل-{title.split(':')[0].strip().replace(' ', '-')}"
            build_one(role_source(role, data, shots), out / "أدوار" / name, tmp, ref,
                      f"ء-حماية · دليل الاستعمال حسب الدور {i} من {len(ROLES)}", f"دليل {title}", sub, meta, pdf)
            print(f"  role {i:02d} {role}")
        for i, (slug, title, sub, _r, _g) in enumerate(PARTIES, 1):
            if args.only and args.only != f"party:{slug}":
                continue
            name = f"{i:02d}-دليل-{title.replace(' ', '-')}"
            build_one(party_source(slug, data, shots), out / "جهات" / name, tmp, ref,
                      f"ء-حماية · دليل الاستعمال حسب الجهة {i} من {len(PARTIES)}", f"دليل {title}", sub, meta, pdf)
            print(f"  party {i:02d} {slug}")
    print(f"user guides → {out}")


if __name__ == "__main__":
    main()
