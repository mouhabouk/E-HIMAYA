#!/usr/bin/env python3
"""Builds the operator guides of the national platform in PDF and Word (Yamen, 2026-12-07):

  1. دليل الإجراءات        docs/operator-guides/01-procedures.md   the steps from day one to the platform in service
  2. دليل المنظومة          docs/operator-guides/02-system.md       what the platform is, its glossary, one card per component
  3. مرجع الأوامر           docs/operator-guides/03-commands.md     every command of every phase
  4. دليل استكشاف الأعطال   docs/install-guide.md §19               taken as it is on every run, with a numbered index
  5. دليل العرض على الحاسوب الشخصي docs/operator-guides/05-laptop-demo.md  the committee demonstration on a Windows laptop
  6. دليل التركيز في DMZ    docs/install-guide.md §20               taken as it is (Yamen, 2026-12-07: «دليلا فنيا لتركيزه واختيار dmz»)

Nothing is written twice: guide 4 is §19 of the install guide itself (kept by the troubleshooting thread), the services
table of guide 2 is read from infra/compose.yml and infra/compose.prod.yml, and the scripts table of guide 3 from the
header of every scripts/install/NN-*.sh. The three hand-written guides refer to the install guide (§) for the detail.

    python3 scripts/operator_guides/build.py <out-dir>            # <out-dir>/operator-guides/*.html, *.pdf, *.docx

Needs pandoc (HTML and Word) and node with Playwright's Chromium (PDF, through scripts/guide/pdf.mjs). Standard
library only on the Python side.
"""

from __future__ import annotations

import argparse
import posixpath
import re
import shutil
import subprocess
import sys
import tempfile
import zipfile
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
SRC = ROOT / "docs/operator-guides"
REPO = "https://github.com/mouhabouk/e-himaya/blob/main/"
FONTS = ROOT / "apps/mobile/assets/fonts"
LOGO = ROOT / "apps/dashboard/public/brand/logo.png"

GUIDES = [
    ("1-دليل-الإجراءات", "دليل الإجراءات", "من اليوم الأول إلى المنظومة في طور التشغيل", "01-procedures.md"),
    ("2-دليل-المنظومة", "دليل المنظومة", "المصطلحات والبطاقة الوصفية لكل مكوّن", "02-system.md"),
    ("3-مرجع-الأوامر", "مرجع الأوامر", "كل أمر في كل مرحلة", "03-commands.md"),
    ("4-دليل-استكشاف-الأعطال", "دليل استكشاف الأعطال", "من السؤال إلى القرار", None),
    ("5-دليل-العرض-على-الحاسوب-الشخصي", "دليل العرض على الحاسوب الشخصي",
     "العرض أمام اللجنة على حاسوب Windows، دون الخادم ودون إنترنت", "05-laptop-demo.md"),
    ("6-دليل-التركيز-في-DMZ", "دليل التركيز في منطقة DMZ", "محلي أم على الإنترنت، والجداران، وجدار التطبيقات، وكشف التسلل", "§20"),
]


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True).stdout.strip()


# ---------------------------------------------------------------- generated parts

def compose_services(path: Path) -> dict[str, dict]:
    """The services of a compose file: image, profiles, ports (the subset the project's files use)."""
    out: dict[str, dict] = {}
    cur = None
    key = None
    in_services = False
    for line in path.read_text(encoding="utf-8").splitlines():
        if re.match(r"^\S", line):
            in_services = line.startswith("services:")
            cur = None
            continue
        if not in_services or not line.strip() or line.lstrip().startswith("#"):
            continue
        m = re.match(r"^  ([a-z0-9-]+):\s*$", line)
        if m:
            cur = out.setdefault(m[1], {"image": "", "profiles": None, "ports": []})
            key = None
            continue
        if cur is None:
            continue
        m = re.match(r"^    ([a-z_]+):\s*(.*)$", line)
        if m:
            key, val = m[1], m[2].strip()
            if key == "image":
                cur["image"] = val.split("@")[0].strip("\"'")
            elif key == "profiles":
                cur["profiles"] = re.findall(r"[\w-]+", re.sub(r"!\w+", "", val))
            elif key == "ports":
                cur["ports"] = []
                cur["ports_mode"] = "reset" if "!reset" in val else ("override" if "!override" in val else "list")
                cur["ports"] += [p.strip("\"' ") for p in re.findall(r"\"([^\"]+)\"", val)]
            continue
        m = re.match(r"^      - (.+)$", line)
        if m and key == "ports":
            cur["ports"].append(m[1].strip("\"' "))
    return out


def short_port(p: str) -> str:
    p = re.sub(r"\$\{TELEPHONY_RTP_START:-(\d+)\}", r"\1", p)
    p = re.sub(r"\$\{TELEPHONY_RTP_END:-(\d+)\}", r"\1", p)
    p = p.replace("127.0.0.1:", "")
    host, _, rest = p.partition(":")
    proto = "/udp" if rest.endswith("/udp") else ""
    return host + proto if rest else p


def services_table() -> str:
    dev = compose_services(ROOT / "infra/compose.yml")
    prod = compose_services(ROOT / "infra/compose.prod.yml")
    rows = ["| الخدمة | الصورة | الملف (profile) | المنافذ في التطوير | المنافذ في الإنتاج |", "|---|---|---|---|---|"]
    for name in list(dev) + [n for n in prod if n not in dev]:
        d, p = dev.get(name, {}), prod.get(name, {})
        image = p.get("image") or d.get("image") or "(تُبنى من المستودع)"
        profiles = p["profiles"] if p.get("profiles") is not None else (d.get("profiles") or [])
        always_prod = ""
        if name in prod and not profiles:
            if d.get("profiles"):
                profiles, always_prod = d["profiles"], " (دائما في الإنتاج)"
            elif name not in dev:
                always_prod = "الإنتاج"
        dev_ports = ", ".join(short_port(x) for x in d.get("ports", [])) if name in dev else "—"
        mode = p.get("ports_mode")
        if mode == "reset":
            prod_ports = "لا منفذ"
        elif mode in ("override", "list"):
            prod_ports = ", ".join(short_port(x) for x in p["ports"]) or "لا منفذ"
        elif d.get("ports"):
            prod_ports = dev_ports + " (127.0.0.1)"
        else:
            prod_ports = "—"
        rows.append(f"| `{name}` | `{image}` | {(', '.join(f'`{x}`' for x in profiles) + always_prod) or 'دائما'} | {dev_ports or '—'} | {prod_ports} |")
    return "\n".join(rows)


def scripts_table() -> str:
    rows = ["| السكربت | الخطوة | الاستعمال |", "|---|---|---|"]
    for f in sorted((ROOT / "scripts/install").glob("[0-9][0-9]-*.sh")):
        if f.name.startswith("00-"):
            continue
        head = f.read_text(encoding="utf-8").splitlines()[1:40]
        title = re.sub(r"^#\s*ء-حماية / e-Himaya\s*[—-]\s*", "", head[0]).strip() if head else ""
        usage: list[str] = []
        for line in head:
            if not line.startswith("#"):
                break
            text = re.sub(r"^#\s*(الاستعمال:)?\s*", "", line).strip()
            if ".sh" in text and re.match(r"^([A-Z_]+=(<[^>]*>|\S*)\s+)*(scripts/install/|bash )", text):
                for cmd in re.split(r"\s{2,}أو\s{2,}", text):
                    cmd = re.split(r"\s{3,}|\s+#", cmd)[0].strip()
                    if cmd not in usage:
                        usage.append(cmd)
        cell = "<br>".join(f"`{u}`" for u in usage).replace("|", "\\|") or "—"
        rows.append(f"| `{f.name}` | {title.replace('|', '/')} | {cell} |")
    return "\n".join(rows)


def troubleshooting_md() -> str:
    """§19 of the install guide, its headings one level up, with a numbered index first."""
    text = (ROOT / "docs/install-guide.md").read_text(encoding="utf-8")
    m = re.search(r"^## 19\. .*$", text, re.M)
    if not m:
        sys.exit("docs/install-guide.md: §19 not found")
    body = text[m.start():]
    nxt = re.search(r"^## (?!19\.)", body[3:], re.M)
    if nxt:
        body = body[: nxt.start() + 3]
    lines = body.splitlines()
    title = re.sub(r"^## 19\.\s*", "", lines[0])
    body = "\n".join(lines[1:])
    body = re.sub(r"^(#{3,6}) ", lambda h: "#" * (len(h[1]) - 1) + " ", body, flags=re.M)
    index = ["| الرقم | الحالة |", "|---|---|"]
    cases = 0
    for h in re.finditer(r"^(#{2,5}) (19(?:\.\d+)+)\s+(.*)$", body, re.M):
        depth = h[2].count(".")
        label = h[3].strip().replace("|", "/")
        if depth >= 2:
            cases += 1
            index.append(f"| {h[2]} | {label} |")
        else:
            index.append(f"| **{h[2]}** | **{label}** |")
    intro = (
        f"# {title}\n\n"
        f"**الدليل الرابع من {len(GUIDES)}.** هو القسم 19 من `docs/install-guide.md` كما هو، يُؤخذ منه عند كل بناء للأدلة، فكل حالة "
        "تُضاف هناك تظهر هنا. الإشارات بالعلامة § إلى أقسام `install-guide.md`، وأرقام الحالات هي أرقامها هناك.\n\n"
        "**طريقة الاستعمال:** ابدأ دائما بالفحص بالطبقات (19.0) لتعرف الطبقة التي تفشل، ثم افتح الحالة التي تطابق ما تراه "
        "في الفهرس أسفله. في كل حالة: السؤال، ثم الأوامر، ثم جدول قرار «إذا كانت النتيجة كذا فافعل كذا».\n\n"
        "## فهرس الحالات\n\n"
        f"{cases} حالة بعنوان، وأقسام أخرى هي جداول «سؤال، فحص، نتيجة، فعل» تُقرأ سطرا سطرا.\n\n" + "\n".join(index) + "\n"
    )
    return intro + "\n" + body


def dmz_md() -> str:
    """§20 of the install guide (deployment in a DMZ), its headings one level up."""
    text = (ROOT / "docs/install-guide.md").read_text(encoding="utf-8")
    m = re.search(r"^## 20\. .*$", text, re.M)
    if not m:
        sys.exit("docs/install-guide.md: §20 not found")
    body = text[m.start():]
    nxt = re.search(r"^## (?!20\.)", body[3:], re.M)
    if nxt:
        body = body[: nxt.start() + 3]
    lines = body.splitlines()
    title = re.sub(r"^## 20\.\s*", "", lines[0])
    body = re.sub(r"^(#{3,6}) ", lambda h: "#" * (len(h[1]) - 1) + " ", "\n".join(lines[1:]), flags=re.M)
    intro = (
        f"# {title}\n\n"
        "**دليل التركيز في DMZ.** هو القسم 20 من `docs/install-guide.md` كما هو، يُؤخذ منه عند كل بناء للأدلة. الإشارات بالعلامة § "
        "إلى أقسام `install-guide.md`، وأرقام الفقرات (20.1، 20.2...) هي أرقامها هناك. الخطوات نفسها مختصرة في المرحلة 17 من "
        "دليل الإجراءات، وأوامرها في المرحلة 19 من مرجع الأوامر، وأعطالها في الحالة 19.12 من دليل استكشاف الأعطال.\n"
    )
    return intro + "\n" + body


def source(md_name: str | None) -> str:
    if md_name is None:
        text = troubleshooting_md()
    elif md_name == "§20":
        text = dmz_md()
    else:
        text = (SRC / md_name).read_text(encoding="utf-8")
        text = text.replace("<!-- generated:services -->", services_table())
        text = text.replace("<!-- generated:scripts -->", scripts_table())
    # Links to files of the repository point to GitHub, so they work in the PDF and in Word.
    def link(m: re.Match) -> str:
        url = m[2]
        if re.match(r"https?://|#|mailto:", url):
            return m[0]
        return f"[{m[1]}]({REPO}{posixpath.normpath('docs/' + url)})"
    return re.sub(r"\[([^\]]+)\]\(([^)\s]+)\)", link, text)


# ---------------------------------------------------------------- HTML and PDF

CSS = """
@font-face { font-family: Plex; src: url('{fonts}/IBMPlexSansArabic-Regular.ttf'); font-weight: 400; }
@font-face { font-family: Plex; src: url('{fonts}/IBMPlexSansArabic-Medium.ttf'); font-weight: 500; }
@font-face { font-family: Plex; src: url('{fonts}/IBMPlexSansArabic-SemiBold.ttf'); font-weight: 600; }
@font-face { font-family: Plex; src: url('{fonts}/IBMPlexSansArabic-Bold.ttf'); font-weight: 700; }
@font-face { font-family: Mono; src: local('DejaVu Sans Mono'), local('Liberation Mono'), local('Consolas'), local('Menlo');
             unicode-range: U+0000-024F, U+2000-22FF, U+2500-25FF; }
@page { size: A4; margin: 16mm 14mm 18mm; }
:root { --brand: #1F3FA0; --deep: #152D78; --tint: #E8EDFA; --gold: #C9A24A; --ink: #182038; --muted: #5B6478;
        --line: #E3E7EF; --amber: #F5B400; --red: #D7141A; }
html { direction: rtl; }
body { font-family: Plex, 'Noto Sans Arabic', Arial, sans-serif; color: var(--ink); font-size: 10.5pt; line-height: 1.65; margin: 0; }
.cover { height: 250mm; display: flex; flex-direction: column; justify-content: center; align-items: center; text-align: center;
         border: 6px solid var(--brand); outline: 1px solid var(--gold); outline-offset: -12px; border-radius: 14px; page-break-after: always; }
.cover img { width: 120px; margin-bottom: 18px; }
.cover .kicker { color: var(--muted); font-weight: 600; letter-spacing: .5px; }
.cover h1 { font-size: 30pt; color: var(--brand); margin: 10px 0 6px; border: 0; }
.cover .sub { font-size: 15pt; font-weight: 600; }
.cover .meta { margin-top: 36px; color: var(--muted); font-size: 9.5pt; }
nav#TOC { page-break-after: always; }
nav#TOC::before { content: 'المحتويات'; display: block; font-size: 18pt; font-weight: 700; color: var(--brand); margin-bottom: 8px; }
nav#TOC ul { list-style: none; padding-right: 0; }
nav#TOC ul ul { padding-right: 18px; font-size: 9.5pt; }
nav#TOC a { color: var(--ink); text-decoration: none; }
h1 { font-size: 20pt; color: var(--brand); border-bottom: 3px solid var(--brand); padding-bottom: 4px; page-break-before: always; }
h1:first-of-type { page-break-before: avoid; }
h2 { font-size: 15pt; color: var(--deep); border-right: 5px solid var(--brand); padding-right: 8px; margin-top: 22px; page-break-after: avoid; }
h3 { font-size: 12.5pt; color: var(--brand); margin-top: 16px; page-break-after: avoid; }
h4, h5 { font-size: 11pt; color: var(--ink); page-break-after: avoid; }
a { color: var(--brand); }
table { border-collapse: collapse; width: 100%; margin: 8px 0 12px; font-size: 9pt; page-break-inside: auto; }
tr { page-break-inside: avoid; }
th { background: var(--brand); color: #fff; font-weight: 600; padding: 5px 6px; text-align: right; }
td { border: 1px solid var(--line); padding: 4px 6px; vertical-align: top; }
tr:nth-child(even) td { background: #F6F8FC; }
code { font-family: Mono, Plex, monospace; font-size: 8.6pt; background: var(--tint); padding: 0 3px;
       border-radius: 3px; direction: ltr; unicode-bidi: isolate; }
pre { direction: ltr; text-align: left; background: #0E1426; color: #E8EDFA; padding: 8px 10px; border-radius: 8px;
      font-size: 8.3pt; line-height: 1.45; white-space: pre-wrap; word-break: break-word; page-break-inside: avoid; }
pre code { background: none; color: inherit; padding: 0; font-size: inherit; }
blockquote { border-right: 4px solid var(--amber); background: #FFF8E1; margin: 8px 0; padding: 6px 12px; border-radius: 6px; }
ul, ol { padding-right: 22px; }
"""

TEMPLATE = """<!DOCTYPE html>
<html lang="ar" dir="rtl"><head><meta charset="utf-8"><title>$title$</title><style>$css$</style></head><body>
<section class="cover">$logo$<div class="kicker">ء-حماية · المنصة الوطنية · دليل التشغيل $number$ من $total$</div>
<h1>$title$</h1><div class="sub">$subtitle$</div><div class="meta">$meta$</div></section>
$toc$
$body$
</body></html>
"""


def run(cmd: list[str], **kw) -> None:
    r = subprocess.run(cmd, capture_output=True, text=True, **kw)
    if r.returncode:
        sys.exit(f"{' '.join(cmd[:3])}…: {r.stderr.strip()[:800]}")


def build_html(md: Path, out: Path, number: int, title: str, subtitle: str, meta: str) -> None:
    tpl = md.with_suffix(".tpl.html")
    css = CSS.replace("{fonts}", FONTS.as_uri())
    logo = f'<img src="{LOGO.as_uri()}" alt="">' if LOGO.exists() else ""
    tpl.write_text(TEMPLATE.replace("$css$", css).replace("$logo$", logo).replace("$number$", str(number)).replace("$total$", str(len(GUIDES)))
                   .replace("$subtitle$", subtitle).replace("$meta$", meta), encoding="utf-8")
    run(["pandoc", str(md), "-f", "gfm", "-t", "html5", "-s", "--toc", "--toc-depth=2", "--template", str(tpl),
         "--metadata", f"title={title}", "-o", str(out)])


# ---------------------------------------------------------------- Word

def reference_docx(tmp: Path) -> Path:
    """pandoc's reference document with the design system's colours and the Arabic font."""
    ref = tmp / "reference.docx"
    run(["pandoc", "-o", str(ref), "--print-default-data-file", "reference.docx"])
    out = tmp / "reference-ehimaya.docx"
    with zipfile.ZipFile(ref) as zin, zipfile.ZipFile(out, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/styles.xml":
                s = data.decode()
                font = ('<w:rFonts w:ascii="IBM Plex Sans Arabic" w:hAnsi="IBM Plex Sans Arabic" '
                        'w:cs="IBM Plex Sans Arabic" w:eastAsia="IBM Plex Sans Arabic"/>')
                s = re.sub(r"<w:rFonts [^>]*/>", font, s, count=1)  # document defaults
                # Headings: brand colours; every heading and body style right to left.
                s = re.sub(r'(<w:style w:type="paragraph"[^>]*w:styleId="(Heading\d|Title|Subtitle)"[^>]*>.*?<w:rPr>)(.*?)(</w:rPr>)',
                           lambda m: m[1] + re.sub(r"<w:color [^>]*/>", "", m[3]) + '<w:color w:val="1F3FA0"/>' + m[4],
                           s, flags=re.S)
                s = s.replace('<w:style w:type="character" w:customStyle="1" w:styleId="VerbatimChar">',
                              '<w:style w:type="character" w:customStyle="1" w:styleId="VerbatimChar">', 1)
                # Tables: line borders, a brand header row with white bold text.
                borders = ('<w:tblBorders>' + ''.join(f'<w:{b} w:val="single" w:sz="4" w:space="0" w:color="E3E7EF"/>'
                           for b in ("top", "left", "bottom", "right", "insideH", "insideV")) + '</w:tblBorders>')
                s = re.sub(r'(w:styleId="Table">.*?<w:tblPr>)', lambda m: m[1] + borders, s, count=1, flags=re.S)
                s = re.sub(r'(w:styleId="Table">.*?<w:tblStylePr w:type="firstRow">.*?<w:tcPr>)',
                           lambda m: m[1] + '<w:shd w:val="clear" w:color="auto" w:fill="1F3FA0"/>', s, count=1, flags=re.S)
                s = re.sub(r'(w:styleId="Table">.*?<w:tblStylePr w:type="firstRow">.*?)(</w:tblStylePr>)',
                           lambda m: m[1] + '<w:rPr><w:b/><w:bCs/><w:color w:val="FFFFFF"/></w:rPr>' + m[2]
                           if "<w:rPr>" not in m[1].split('w:type="firstRow"')[1] else m[0], s, count=1, flags=re.S)
                data = s.encode()
            zout.writestr(item, data)
    return out


def fix_docx(path: Path) -> None:
    """Code stays left to right; tables read right to left; cells follow the paragraph direction."""
    tmp = path.with_suffix(".tmp.docx")
    with zipfile.ZipFile(path) as zin, zipfile.ZipFile(tmp, "w", zipfile.ZIP_DEFLATED) as zout:
        for item in zin.infolist():
            data = zin.read(item.filename)
            if item.filename == "word/document.xml":
                s = data.decode()
                s = re.sub(r'(<w:pPr><w:pStyle w:val="SourceCode" />)<w:bidi />', r"\1", s)
                s = s.replace("<w:tblPr>", "<w:tblPr><w:bidiVisual />")
                s = s.replace('<w:jc w:val="left" />', "")
                s = s.replace('<w:jc w:val="start" />', "")
                # Inline code inside Arabic text: kept as a left-to-right run.
                s = re.sub(r'(<w:rStyle w:val="VerbatimChar" />)<w:rtl />', r"\1", s)
                data = s.encode()
            zout.writestr(item, data)
    tmp.replace(path)


def build_docx(md: Path, out: Path, ref: Path, title: str, subtitle: str, meta: str) -> None:
    run(["pandoc", str(md), "-f", "gfm", "-t", "docx", "--toc", "--toc-depth=2", "--reference-doc", str(ref),
         "-M", "dir=rtl", "-M", "lang=ar-TN", "-M", f"title={title}", "-M", f"subtitle={subtitle}",
         "-M", f"date={meta}", "-o", str(out)])
    fix_docx(out)


# ---------------------------------------------------------------- check (CI, «Quality»)

# Services named only in the generated inventory of guide 2, with the reason they have no card of their own.
NO_CARD = {
    "maps-tiles": "one-shot preparation of the offline maps (card «maps»)",
    "maps-fonts": "one-shot preparation of the offline maps (card «maps»)",
    "maps-satellite": "one-shot preparation of the offline maps (card «maps»)",
    "maps-satellite-import": "one-shot preparation of the offline maps (card «maps»)",
    "maps-config": "one-shot configuration of the offline maps (card «maps»)",
    "routing-init": "one-shot step of «routing»",
    "routing-prepare": "one-shot step of «routing», named in the card",
}


def check() -> list[str]:
    """What makes the guides fall behind the repository: an install script, a service or a § the guides do not know."""
    errors: list[str] = []
    guides = {name: (SRC / name).read_text(encoding="utf-8") for _, _, _, name in GUIDES if name and not name.startswith("§")}
    hand = "\n".join(guides.values())
    install = (ROOT / "docs/install-guide.md").read_text(encoding="utf-8")
    try:
        if "| 19." not in troubleshooting_md():
            errors.append("install-guide §19: no numbered case found for the index of guide 4")
        dmz_md()
    except SystemExit as exc:
        errors.append(str(exc))
    for f in sorted((ROOT / "scripts/install").glob("[0-9][0-9]-*.sh")):
        if f.name != "00-common.sh" and f.name not in hand:
            errors.append(f"scripts/install/{f.name}: named in no operator guide (01-procedures.md or 03-commands.md)")
    services = set(compose_services(ROOT / "infra/compose.yml")) | set(compose_services(ROOT / "infra/compose.prod.yml"))
    for name in sorted(services - set(NO_CARD)):
        if f"`{name}`" not in guides["02-system.md"]:
            errors.append(f"service {name}: no card names it in 02-system.md (or a line in NO_CARD with the reason)")
    heads = set(re.findall(r"^#{2,6} (\d+(?:\.\d+)*)[.\s]", install, re.M))
    for name, text in guides.items():
        for ref in sorted(set(re.findall(r"§(\d+(?:\.\d+)*)", text))):
            if ref not in heads:
                errors.append(f"{name}: §{ref} is not a section of docs/install-guide.md")
    # Guide 5 follows the demonstration script: a new subcommand of scripts/demo.sh is named there (and in docs/demo.md).
    demo = (ROOT / "scripts/demo.sh").read_text(encoding="utf-8")
    for cmd in re.findall(r"^  ([a-z]+)\)$", demo, re.M):
        if f"demo.sh {cmd}" not in guides["05-laptop-demo.md"]:
            errors.append(f"scripts/demo.sh {cmd}: not named in 05-laptop-demo.md")
    for name, text in guides.items():
        for marker in re.findall(r"<!-- generated:(\w+) -->", text):
            if marker not in ("services", "scripts"):
                errors.append(f"{name}: unknown generated part «{marker}»")
    return errors


# ---------------------------------------------------------------- main

def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    ap.add_argument("out", type=Path, nargs="?")
    ap.add_argument("--check", action="store_true", help="fail when the guides fell behind the repository (CI)")
    ap.add_argument("--no-pdf", action="store_true", help="HTML and Word only")
    args = ap.parse_args()
    if args.check:
        errors = check()
        for e in errors:
            print("✖", e)
        if errors:
            sys.exit(f"{len(errors)} gap(s): update docs/operator-guides/ (docs/operator-guides/README.md)")
        print("operator guides: in step with the install scripts, the services and the install guide")
        return
    if args.out is None:
        ap.error("out is needed (or --check)")
    if not shutil.which("pandoc"):
        print("note: pandoc missing, the operator guides are skipped (sudo apt install -y pandoc)")
        return
    out = args.out / "operator-guides"
    out.mkdir(parents=True, exist_ok=True)
    commit = git("rev-parse", "--short", "HEAD") or "?"
    meta = f"الإصدار {date.today().isoformat()} · المستودع {commit} · يُولَّد آليًا بـ scripts/operator_guides/build.py"
    pdf = not args.no_pdf and shutil.which("node")
    with tempfile.TemporaryDirectory() as t:
        tmp = Path(t)
        ref = reference_docx(tmp)
        for slug, title, subtitle, md_name in GUIDES:
            i = int(slug.split("-")[0])  # the number of the guide is its file's (guide 5 comes from another pull request)
            md = tmp / f"{slug}.md"
            text = source(md_name)
            text = re.sub(r"^# .*\n", "", text, count=1)  # the title is on the cover
            md.write_text(text, encoding="utf-8")
            build_html(md, out / f"{slug}.html", i, title, subtitle, meta)
            build_docx(md, out / f"{slug}.docx", ref, title, subtitle, meta)
            if pdf:
                run(["node", str(ROOT / "scripts/guide/pdf.mjs"), str(out / f"{slug}.html"), str(out / f"{slug}.pdf")])
            print(f"  {slug}: html docx{' pdf' if pdf else ''}")
    print(f"operator guides → {out}")


if __name__ == "__main__":
    main()
