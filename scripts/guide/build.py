#!/usr/bin/env python3
"""Builds the approved guide to build and run e-Himaya from zero (Yamen, 2026-11-15): from the Ubuntu download to the
system in service, with every tool, its version, use, licence, whether it is free and where to download it.

Nothing in the guide is written twice: it is assembled from the sources the project already keeps, so it follows the
work on every run of scripts/refresh-all.sh.

- the path in steps: the header of every scripts/install/NN-*.sh (the order of installation);
- the phases: the installation priority of docs/versions.md (what each phase added, in order) and every
  docs/*-report.html with the date it was added;
- the tools: the tables of docs/versions.md (names, versions, uses, licences), plus the machine's own tools (links.BASE)
  and the download links (links.LINKS, or the PyPI / npm / pub.dev page of a package);
- the commands: docs/install-guide.md in full, then docs/install-guide-wsl.md and docs/deploy-production.md.

    python3 scripts/guide/build.py <out-dir>           # writes <out-dir>/approved-guide.html
    python3 scripts/guide/build.py <out-dir> --pdf     # and <out-dir>/approved-guide.pdf (Playwright's Chromium)

Standard library only (node and playwright for --pdf).
"""

from __future__ import annotations

import argparse
import html
import re
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(HERE))
from links import BASE, LINKS  # noqa: E402

REPO = "https://github.com/mouhabouk/E-HIMAYA/blob/main/"
SKIP = re.compile(r"^(ترحيل|واجهات|الإعداد|إعدادات|مدة|`?(GET|POST)|تطبيق الهاتف$|دوران|التوقيع|العامل|تخزين|التخزين$|البحث$|"
                  r"نكهات|أمر |نموذج البرامج|مجموعتا|ترتيب اقتراحات|استيراد صور|نسخ صور|بناء البلاطات|الخطوط$|خادم الخرائط|"
                  r"قراءة رمز|فحوص النفاذ|`scripts/|واجهات أندرويد|PostgreSQL \(موجودة\)|Keycloak \(|"
                  r"تحويل الصوت إلى نص|الترجمة|التضمين|القراءة المهيكلة)")
PUBSPEC = (ROOT / "apps/mobile/pubspec.yaml").read_text(encoding="utf-8")
NPM = "".join(p.read_text(encoding="utf-8") for p in (ROOT / "apps").glob("*/package.json"))
# Rows "(موجودة)" repeat a tool listed earlier: kept out of the inventory, which lists each tool once.


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


# ---------------------------------------------------------------- Markdown (the subset the project's guides use)

def inline(s: str, base: str = "docs/") -> str:
    m = re.search(r"\[([^\]]+)\]\(([^)\s]+)\)", s)
    if m:  # a link first, so code inside its text stays inside it
        url = m[2]
        if not re.match(r"https?://|#", url):
            url = REPO + str(Path(base) / url.split("#")[0]).replace("\\", "/")
        return (inline(s[:m.start()], base) + f'<a href="{html.escape(url)}">{inline(m[1], base)}</a>'
                + inline(s[m.end():], base))
    out = []
    for p in re.split(r"(`[^`]+`)", s):
        if p.startswith("`") and p.endswith("`") and len(p) > 1:
            out.append(f"<code>{html.escape(p[1:-1])}</code>")
            continue
        p = html.escape(p, quote=False)
        p = re.sub(r"&lt;(https?://[^&\s]+)&gt;", lambda m: f'<a href="{m[1]}">{m[1]}</a>', p)
        p = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", p)
        p = p.replace("[SIM]", '<span class="sim">[SIM]</span>')
        out.append(p)
    return "".join(out)


def md(text: str, prefix: str, shift: int = 1, base: str = "docs/") -> tuple[str, list[tuple[int, str, str]]]:
    """Markdown → HTML. Headings are shifted down by `shift` levels and get ids `prefix-N`; returns (html, toc)."""
    lines = text.split("\n")
    out: list[str] = []
    toc: list[tuple[int, str, str]] = []
    i, n = 0, 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("```"):
            j = i + 1
            while j < len(lines) and not lines[j].startswith("```"):
                j += 1
            out.append(f'<pre dir="ltr"><code>{html.escape(chr(10).join(lines[i + 1:j]))}</code></pre>')
            i = j + 1
            continue
        m = re.match(r"^(#{1,6}) (.+)$", ln)
        if m:
            n += 1
            lvl = min(len(m[1]) + shift, 6)
            hid = f"{prefix}-{n}"
            toc.append((lvl, hid, re.sub(r"`", "", m[2])))
            out.append(f'<h{lvl} id="{hid}">{inline(m[2], base)}</h{lvl}>')
            i += 1
            continue
        if ln.startswith("|") and i + 1 < len(lines) and re.match(r"^\|[-:| ]+\|$", lines[i + 1].strip()):
            head = [c.strip() for c in ln.strip().strip("|").split("|")]
            rows = []
            j = i + 2
            while j < len(lines) and lines[j].startswith("|"):
                rows.append([c.strip() for c in lines[j].strip().strip("|").split("|")])
                j += 1
            t = ['<div class="tw"><table><thead><tr>'] + [f"<th>{inline(c, base)}</th>" for c in head] + ["</tr></thead><tbody>"]
            for r in rows:
                t.append("<tr>" + "".join(f"<td>{inline(c, base)}</td>" for c in r) + "</tr>")
            out.append("".join(t) + "</tbody></table></div>")
            i = j
            continue
        if ln.startswith(">"):
            buf = []
            while i < len(lines) and lines[i].startswith(">"):
                buf.append(lines[i].lstrip(">").strip())
                i += 1
            out.append("<blockquote>" + "".join(f"<p>{inline(b, base)}</p>" for b in " \n".join(buf).split("\n \n") if b.strip()) + "</blockquote>")
            continue
        lm = re.match(r"^(\s*)([-*]|\d+\.) (.+)$", ln)
        if lm:
            ordered = lm[2][0].isdigit()
            tag = "ol" if ordered else "ul"
            start = f' start="{lm[2][:-1]}"' if ordered and lm[2] != "1." else ""
            items: list[str] = []
            while i < len(lines):
                cm = re.match(r"^(\s*)([-*]|\d+\.) (.+)$", lines[i])
                if cm and len(cm[1]) <= len(lm[1]):
                    items.append(cm[3])
                elif lines[i].strip() and (lines[i].startswith(" ") or lines[i].startswith("\t")):
                    sub = re.match(r"^\s*([-*]|\d+\.) (.+)$", lines[i])
                    items[-1] += ("<br>• " + sub[2]) if sub else (" " + lines[i].strip())
                else:
                    break
                i += 1
            out.append(f"<{tag}{start}>" + "".join(f"<li>{inline(x, base) if '<br>' not in x else '<br>• '.join(inline(y, base) for y in x.split('<br>• '))}</li>" for x in items) + f"</{tag}>")
            continue
        if ln.strip():
            buf = [ln.strip()]
            i += 1
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|```|\||>|\s*([-*]|\d+\.) )", lines[i]):
                buf.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(buf), base)}</p>")
            continue
        i += 1
    return "\n".join(out), toc


# ---------------------------------------------------------------- the parts

def install_steps() -> list[dict]:
    steps = [dict(file="docs/install-guide.md §2", title="الأولوية 0: تنزيل Ubuntu Server 24.04 LTS والتحقق من بصمته وتثبيته (يدويا)، الدليل التقني §1 و §2.",
                  when="أول يوم، على الخادم الفعلي أو الافتراضي، أو WSL2 على حاسوب Windows (الملحق أ).")]
    for f in sorted((ROOT / "scripts/install").glob("[0-9][0-9]-*.sh")):
        if f.name.startswith("00-"):
            continue
        head = []
        for ln in f.read_text(encoding="utf-8").split("\n")[1:]:
            if not ln.startswith("#"):
                break
            head.append(ln[1:].strip())
        title = head[0].split("—", 1)[-1].strip() if head else f.stem
        when = next((h.split(":", 1)[1].strip() for h in head if h.startswith("متى")), "")
        steps.append(dict(file=f"scripts/install/{f.name}", title=title, when=when))
    return steps


def reports() -> list[tuple[str, str, str]]:
    rows = []
    for f in (ROOT / "docs").glob("*report*.html"):
        t = re.search(r"<title>([^<]*)", f.read_text(encoding="utf-8", errors="replace"))
        title = (t[1] if t else f.stem).split("|")[-1].strip()
        d = git("log", "--diff-filter=A", "--format=%ai", "--", f"docs/{f.name}").split("\n")[-1]
        rows.append((d, title, f"docs/{f.name}"))
    def natural(r: tuple[str, str, str]) -> tuple:
        return (r[0][:10], [int(x) if x.isdigit() else x for x in re.split(r"(\d+)", r[2].replace("-report.html", ""))])
    return [(d[:10], t, f) for d, t, f in sorted(rows, key=natural)]


def free_of(lic: str, name: str) -> tuple[str, str]:
    s = f"{lic} {name}"
    if "حسب العقد" in s or "مدفوع" in name:
        return "مدفوع", "paid"
    if re.search(r"NC|غير التجاري|غير تجاري", s):
        return "مجاني لغير التجاري", "cond"
    return "مجاني", "free"


def registry(section: str, name: str) -> str:
    """The registry page of a package: PyPI in a Python section, pub.dev when the app's pubspec names it, npm when a package.json of apps/ does,
    PyPI otherwise."""
    first = re.sub(r"^[^:]*فقط: ", "", name.split(" / ")[0])
    pkg = re.match(r"`?(@?[A-Za-z0-9_.\-]+(?:/[A-Za-z0-9_.\-]+)?)", first)
    if not pkg:
        return ""
    p = pkg[1]
    if "Python" in section or "`services/" in section:
        return f"https://pypi.org/project/{p}/"
    if re.search(rf"^\s+{re.escape(p)}:", PUBSPEC, re.M):
        return f"https://pub.dev/packages/{p}"
    if f'"{p}"' in NPM:
        return f"https://www.npmjs.com/package/{p}"
    return f"https://pypi.org/project/{p}/"


def inventory() -> list[tuple[str, list[dict]]]:
    text = (ROOT / "docs/versions.md").read_text(encoding="utf-8").split("\n")
    groups: list[tuple[str, list[dict]]] = []
    seen: set[str] = set()
    section = ""
    i = 0
    while i < len(text):
        ln = text[i]
        if ln.startswith("## ") or ln.startswith("### "):
            section = ln.lstrip("# ").strip()
        if ln.startswith("|") and i + 1 < len(text) and text[i + 1].startswith("|---"):
            head = [c.strip() for c in ln.strip().strip("|").split("|")]
            j = i + 2
            rows = []
            while j < len(text) and text[j].startswith("|"):
                c = [x.strip() for x in text[j].strip().strip("|").split("|")]
                c += [""] * (len(head) - len(c))
                j += 1
                name = c[0]
                if SKIP.search(name) or "(موجود" in name:
                    continue
                col = {h: v for h, v in zip(head, c)}
                ver = col.get("الإصدار") or col.get("الصورة") or col.get("النموذج") or ""
                use = col.get("الاستعمال") or col.get("الدور") or col.get("القدرة") or ""
                lic = col.get("الرخصة", "")
                src = col.get("المصدر", "")
                if head[:2] == ["المصدر", "الاستعمال"]:  # weather and data sources: name | use | licence
                    ver, use = "", col.get("الاستعمال", "")
                key = re.sub(r"\s*\(.*", "", name).strip("` ").lower()
                if key in seen:
                    continue
                seen.add(key)
                url = next((u for pat, u in LINKS if re.search(pat, name)), "")
                m = re.search(r"<(https?://[^>]+)>", src)
                if m:
                    url = m[1]
                url = url or registry(section, name)
                f, cls = free_of(lic, name)
                rows.append(dict(name=name, ver=ver, use=use, lic=lic or "مفتوحة المصدر ¹", free=f, cls=cls, url=url))
            if rows:
                if groups and groups[-1][0] == section:
                    groups[-1][1].extend(rows)
                else:
                    groups.append((section, rows))
            i = j
            continue
        i += 1
    return groups


def base_tools() -> list[dict]:
    src = (ROOT / "scripts/install/14-dev-tools.sh").read_text(encoding="utf-8")
    v = dict(re.findall(r"^([A-Z_]+_VERSION)=(\S+)$", src, re.M))
    return [{**t, "ver": t["ver"].format(**v)} for t in BASE]


def tool_table(rows: list[dict]) -> str:
    t = ['<div class="tw"><table class="tools"><thead><tr><th>الأداة</th><th>الإصدار</th><th>الدور</th><th>الرخصة</th>'
         "<th>مجانية؟</th><th>المصدر والتحميل</th></tr></thead><tbody>"]
    for r in rows:
        cls = r.get("cls", "free" if r["free"] == "مجاني" else "cond")
        a = f'<a href="{html.escape(r["url"])}" dir="ltr">{html.escape(re.sub(r"^https?://", "", r["url"]).rstrip("/"))}</a>' if r["url"] else "—"
        t.append(f"<tr><td>{inline(r['name'])}</td><td>{inline(r['ver'])}</td><td>{inline(r['use']) or '—'}</td><td>{inline(r['lic'])}</td>"
                 f'<td><span class="pill {cls}">{html.escape(r["free"])}</span></td><td>{a}</td></tr>')
    return "".join(t) + "</tbody></table></div>"


CSS = """
:root{--page:#F4F6FA;--card:#FFFFFF;--line:#E3E7EF;--ink:#182038;--muted:#5B6478;--brand:#1F3FA0;--brand-tint:#E8EDFA;
--gold:#C9A24A;--ok:#166B2E;--ok-bg:#E6F4EA;--cond:#7A4B00;--cond-bg:#FFF3D6;--paid:#B3121A;--paid-bg:#FDE8E8;--orange:#F08C00;
--f-body:"IBM Plex Sans Arabic","Noto Sans Arabic","Segoe UI",Tahoma,sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--page:#0E1426;--card:#161E35;--line:#26304D;--ink:#E8ECF5;
--muted:#A6AFC4;--brand:#8FA8FF;--brand-tint:#1D2850;--ok:#4CC772;--ok-bg:#163223;--cond:#FFC933;--cond-bg:#3A2E0E;--paid:#FF6B6B;--paid-bg:#3D1A1F;color-scheme:dark}}
:root[data-theme="dark"]{--page:#0E1426;--card:#161E35;--line:#26304D;--ink:#E8ECF5;--muted:#A6AFC4;--brand:#8FA8FF;--brand-tint:#1D2850;
--ok:#4CC772;--ok-bg:#163223;--cond:#FFC933;--cond-bg:#3A2E0E;--paid:#FF6B6B;--paid-bg:#3D1A1F;color-scheme:dark}
*{box-sizing:border-box}
body{margin:0;background:var(--page);color:var(--ink);font-family:var(--f-body);font-size:15px;line-height:1.7}
.wrap{max-width:1180px;margin:0 auto;padding-inline:16px}
header{background:#0B1A3F;color:#F2F5FC;padding-block:30px 22px;border-bottom:3px solid var(--gold)}
header h1{margin:0;font-size:clamp(22px,3.4vw,32px);text-wrap:balance}
header p{margin:8px 0 0;color:#C3CBE0;max-width:80ch}
header code{background:#12224D;border-color:#2A3A6B;color:#F2F5FC}
nav.toc{background:var(--card);border:1px solid var(--line);border-radius:14px;padding:14px 18px;margin:20px 0}
nav.toc ol{margin:0;padding-inline-start:22px}nav.toc li{margin:3px 0}nav.toc ol ol{font-size:14px;color:var(--muted)}
section.part{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:6px 22px 18px;margin:22px 0}
h2{font-size:23px;margin:18px 0 8px;color:var(--brand);border-bottom:2px solid var(--line);padding-bottom:6px}
h3{font-size:19px;margin:22px 0 6px}h4{font-size:16.5px;margin:18px 0 4px}h5,h6{font-size:15px;margin:14px 0 4px}
a{color:var(--brand)}
.tw{overflow-x:auto;margin:10px 0}
table{border-collapse:collapse;width:100%;font-size:14px}
th,td{border:1px solid var(--line);padding:6px 9px;text-align:start;vertical-align:top}
th{background:var(--brand-tint);font-weight:700}
table.tools{table-layout:fixed}table.tools th:nth-child(1){width:17%}table.tools th:nth-child(2){width:19%}
table.tools th:nth-child(3){width:22%}table.tools th:nth-child(4){width:15%}table.tools th:nth-child(5){width:9%}table.tools th:nth-child(6){width:18%}
td,th{overflow-wrap:anywhere}
pre{background:#0E1426;color:#E8ECF5;border-radius:10px;padding:12px 14px;overflow-x:auto;font-size:13px;line-height:1.55;text-align:left}
pre code{background:none;border:0;color:inherit;padding:0}
code{font-family:var(--f-mono);font-size:.88em;background:var(--page);border:1px solid var(--line);border-radius:5px;padding:0 4px;overflow-wrap:anywhere;direction:ltr;unicode-bidi:isolate}
blockquote{margin:10px 0;border-inline-start:4px solid var(--gold);background:var(--page);border-radius:8px;padding:4px 14px}
.pill{display:inline-block;border-radius:999px;padding:1px 10px;font-size:13px;font-weight:600;white-space:nowrap}
.pill.free{color:var(--ok);background:var(--ok-bg)}.pill.cond{color:var(--cond);background:var(--cond-bg)}.pill.paid{color:var(--paid);background:var(--paid-bg)}
.sim{display:inline-block;background:#F5B400;color:#182038;font-weight:700;border-radius:6px;padding:0 6px;font-size:.85em}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(160px,1fr));gap:10px;margin:14px 0}
.kpi{background:var(--page);border:1px solid var(--line);border-radius:12px;padding:10px 14px}
.kpi b{display:block;font-family:var(--f-mono);font-size:24px}.kpi small{color:var(--muted)}
.steps{counter-reset:s;list-style:none;padding:0}
.steps li{background:var(--page);border:1px solid var(--line);border-radius:12px;padding:10px 14px;margin:8px 0}
.steps li b{color:var(--brand)}.steps li small{display:block;color:var(--muted)}
footer{color:var(--muted);font-size:13px;padding-block:24px}
:focus-visible{outline:2px solid var(--orange);outline-offset:2px}
@media print{body{background:#fff;font-size:11pt}section.part{border:0;padding:0;break-before:page}nav.toc{break-after:page}
pre{white-space:pre-wrap;font-size:9pt}.tw{overflow:visible}a{color:inherit}header{-webkit-print-color-adjust:exact;print-color-adjust:exact}}
@page{size:A4;margin:14mm 12mm}
"""


def build() -> str:
    sha = git("rev-parse", "--short", "HEAD")
    when = git("log", "-1", "--format=%ad", "--date=short")
    first = git("log", "--reverse", "--format=%ad", "--date=short").split("\n")[0]
    commits = git("rev-list", "--count", "HEAD")
    steps = install_steps()
    reps = reports()
    groups = inventory()
    base = base_tools()
    ntools = len(base) + sum(len(r) for _, r in groups)
    paid = sum(1 for _, r in groups for x in r if x["cls"] == "paid")
    versions = (ROOT / "docs/versions.md").read_text(encoding="utf-8")
    prio = versions.split("## أولوية التنصيب", 1)[1] if "## أولوية التنصيب" in versions else ""
    prio_html, _ = md(prio, "prio")
    guide_html, guide_toc = md((ROOT / "docs/install-guide.md").read_text(encoding="utf-8").split("\n", 1)[1], "g")
    wsl_html, _ = md((ROOT / "docs/install-guide-wsl.md").read_text(encoding="utf-8").split("\n", 1)[1], "w", 2)
    prod_html, _ = md((ROOT / "docs/deploy-production.md").read_text(encoding="utf-8").split("\n", 1)[1], "p", 2)

    o = ['<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">',
         '<meta name="viewport" content="width=device-width,initial-scale=1">',
         "<title>الدليل المعتمد لبناء ء-حماية</title>",
         '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;600;700&family=IBM+Plex+Mono:wght@500;600&display=swap">',
         f"<style>{CSS}</style></head><body>",
         '<header><div class="wrap"><h1>الدليل المعتمد لبناء منظومة ء-حماية وتجربتها وتشغيلها</h1>',
         f"<p>من تنزيل Ubuntu إلى التشغيل الفعلي، خطوة بخطوة: كل الأدوات بإصداراتها ورخصها ومصادر تحميلها، ثم أوامر التثبيت. "
         f"مولَّد آليا من المستودع في {date.today().isoformat()} على الإيداع <code>{sha}</code> ({when}). "
         "لا يُعدَّل باليد: يُعاد بناؤه بـ <code>scripts/refresh-all.sh</code>، والمرجع الأعلى للإصدارات <code>docs/versions.md</code>.</p>",
         "</div></header><main class=\"wrap\">",
         '<div class="kpis">',
         f'<div class="kpi"><b>{first}</b><small>أول يوم في المشروع</small></div>',
         f'<div class="kpi"><b>{commits}</b><small>إيداعا في السجل</small></div>',
         f'<div class="kpi"><b>{len(reps)}</b><small>تقرير مرحلة</small></div>',
         f'<div class="kpi"><b>{len(steps)}</b><small>سكريبت تثبيت مرتّب</small></div>',
         f'<div class="kpi"><b>{ntools}</b><small>أداة ومكتبة ومصدرا في الجرد</small></div>',
         f'<div class="kpi"><b>{paid}</b><small>منها مدفوع (اختياري)</small></div>',
         "</div>",
         '<nav class="toc" aria-label="المحتويات"><b>المحتويات</b><ol>',
         f'<li><a href="#path">المسار كاملا في {len(steps)} خطوة</a></li>',
         '<li><a href="#phases">مراحل بناء المنظومة</a></li>',
         '<li><a href="#tools">جرد الأدوات: الإصدار، الرخصة، المجانية، رابط التحميل</a></li>',
         '<li><a href="#guide">الدليل التقني خطوة بخطوة (الأوامر)</a><ol>']
    for lvl, hid, t in guide_toc:
        if lvl == 3:
            o.append(f'<li><a href="#{hid}">{html.escape(t)}</a></li>')
    o += ['</ol></li><li><a href="#wsl">ملحق أ: التنصيب على Windows عبر WSL2</a></li>',
          '<li><a href="#prod">ملحق ب: النشر في الإنتاج</a></li></ol></nav>']

    o.append('<section class="part" id="path"><h2>1. المسار كاملا في خطوات</h2>'
             "<p>كل خطوة سكريبت جاهز في <code>scripts/install/</code> يتحقق مما هو مثبت قبل أن يثبّت، ويقابله قسم في الدليل التقني "
             "(الجزء 4) لمن يريد تنفيذ الأوامر بيده.</p><ol class=\"steps\">")
    for s in steps:
        o.append(f"<li><b>{html.escape(s['title'])}</b><small><code>{s['file']}</code>"
                 + (f" · متى: {html.escape(s['when'])}" if s["when"] else "") + "</small></li>")
    o.append("</ol></section>")

    o.append('<section class="part" id="phases"><h2>2. مراحل بناء المنظومة</h2>'
             "<h3>2.1 ما أضافته كل مرحلة للتنصيب، بالترتيب</h3>" + prio_html +
             "<h3>2.2 تقارير المراحل حسب تاريخها</h3><div class=\"tw\"><table><thead><tr><th>التاريخ</th><th>التقرير</th><th>الملف</th></tr></thead><tbody>")
    for d, t, f in reps:
        o.append(f'<tr><td>{d}</td><td>{html.escape(t)}</td><td><a href="{REPO}{f}" dir="ltr">{f}</a></td></tr>')
    o.append("</tbody></table></div></section>")

    o.append('<section class="part" id="tools"><h2>3. جرد الأدوات</h2>'
             "<p>كل أداة مرة واحدة، حيث ظهرت أول مرة. المنظومة كلها مبنية على برمجيات مجانية مفتوحة المصدر، ويرفض "
             "<code>services/ai/models/fetch_models.py</code> أي نموذج رخصته غير متساهلة. المدفوع الوحيد اختياري: "
             "مزوّد صور القمر الصناعي التجاري، ويعمل القمر الصناعي دونه بالمصدر المفتوح.</p>"
             "<h3>3.1 أدوات الجهاز (قبل المشروع)</h3>" + tool_table(base))
    for k, (sec, rows) in enumerate(groups, 2):
        o.append(f"<h3>3.{k} {inline(sec)}</h3>" + tool_table(rows))
    o.append("<p><small>¹ رخصة الحزمة في سجلها (PyPI أو npm أو pub.dev). حزم Python و npm المشحونة يفحصها CI في كل طلب دمج "
             "بـ <code>scripts/licences.py</code>، ويفشل عند أي رخصة غير مفتوحة أو مجهولة؛ حزم Dart رخصها في صفحتها على pub.dev.</small></p></section>")

    o.append('<section class="part" id="guide"><h2>4. الدليل التقني خطوة بخطوة</h2>' + guide_html + "</section>")
    o.append('<section class="part" id="wsl"><h2>ملحق أ: التنصيب على Windows عبر WSL2</h2>' + wsl_html + "</section>")
    o.append('<section class="part" id="prod"><h2>ملحق ب: النشر في الإنتاج</h2>' + prod_html + "</section>")
    o.append(f"</main><footer class=\"wrap\">ء-حماية · الديوان الوطني للحماية المدنية · مولَّد من <code>scripts/guide/build.py</code> على الإيداع <code>{sha}</code>.</footer></body></html>")
    return "\n".join(o)


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--pdf", action="store_true")
    a = ap.parse_args()
    out = Path(a.out)
    out.mkdir(parents=True, exist_ok=True)
    page = out / "approved-guide.html"
    page.write_text(build(), encoding="utf-8")
    print(f"guide: {page}")
    if a.pdf:
        subprocess.run(["node", str(HERE / "pdf.mjs"), str(page), str(out / "approved-guide.pdf")], check=True)
        print(f"guide: {out / 'approved-guide.pdf'}")


if __name__ == "__main__":
    main()
