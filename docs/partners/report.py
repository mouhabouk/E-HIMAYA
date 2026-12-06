"""The phase report of the partner concept (PTN-V): docs/partners/vision.md as a page, with every mockup.

    python3 -I docs/partners/report.py      # writes docs/phase-ptn-v-report.html

A small converter for the Markdown that vision.md uses (headings, paragraphs, tables, images, lists, `code`, **bold**),
then the gallery of the sixteen phone screens. The images are linked from docs/partners/shots/.
"""

from __future__ import annotations

import html
import re
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
from build import CAPTIONS, SCREENS  # noqa: E402

DOCS = HERE.parent
OUT = DOCS / "phase-ptn-v-report.html"


def inline(t: str) -> str:
    t = html.escape(t, quote=False)
    t = re.sub(r"`([^`]+)`", r"<code>\1</code>", t)
    t = re.sub(r"\*\*([^*]+)\*\*", r"<b>\1</b>", t)
    return t.replace("[SIM]", '<span class="sim">[SIM]</span>')


def convert(md: str) -> str:
    out, lines, i = [], md.splitlines(), 0
    while i < len(lines):
        ln = lines[i]
        if not ln.strip():
            i += 1
        elif ln.startswith("#"):
            n = len(ln) - len(ln.lstrip("#"))
            tag = {1: "h1", 2: "h2", 3: "h3"}[min(n, 3)]
            if tag == "h2" and out:
                out.append("</section><section>")
            out.append(f"<{tag}>{inline(ln[n:].strip())}</{tag}>")
            i += 1
        elif m := re.match(r"!\[([^\]]*)\]\(([^)]+)\)", ln):
            out.append(f'<figure><img src="partners/{m.group(2)}" alt="{html.escape(m.group(1))}" loading="lazy"></figure>')
            i += 1
        elif ln.startswith("|"):
            rows = []
            while i < len(lines) and lines[i].startswith("|"):
                if not re.match(r"^\|[-| ]+\|$", lines[i]):
                    rows.append([c.strip() for c in lines[i].strip("|").split("|")])
                i += 1
            head, *body = rows
            out.append('<div class="tbl"><table><tr>' + "".join(f"<th>{inline(c)}</th>" for c in head) + "</tr>"
                       + "".join("<tr>" + "".join(f"<td>{inline(c)}</td>" for c in r) + "</tr>" for r in body) + "</table></div>")
        elif re.match(r"^(\d+\.|-) ", ln):
            ordered = ln[0].isdigit()
            items = []
            while i < len(lines) and (re.match(r"^(\d+\.|-) ", lines[i]) or lines[i].startswith("   ")):
                if lines[i].startswith("   "):
                    items[-1] += " " + lines[i].strip()
                else:
                    items.append(re.sub(r"^(\d+\.|-) ", "", lines[i]))
                i += 1
            tag = "ol" if ordered else "ul"
            out.append(f"<{tag}>" + "".join(f"<li>{inline(x)}</li>" for x in items) + f"</{tag}>")
        else:
            para = []
            while i < len(lines) and lines[i].strip() and not re.match(r"^(#|\||!\[|\d+\. |- )", lines[i]):
                para.append(lines[i].strip())
                i += 1
            out.append(f"<p>{inline(' '.join(para))}</p>")
    return "\n".join(out)


CSS = """
:root{--bg:#f7f8fa;--paper:#fff;--ink:#182038;--muted:#5b6478;--line:#e3e7ef;--navy:#1f3fa0;--chip:#eef0f4}
*{box-sizing:border-box}
body{margin:0;background:var(--bg);color:var(--ink);font-family:"IBM Plex Sans Arabic","Noto Naskh Arabic",Tahoma,Arial,sans-serif;line-height:1.8;font-size:16px}
.wrap{max-width:1150px;margin:0 auto;padding:24px 16px 80px}
header.cover{background:var(--paper);border:1px solid var(--line);border-top:6px solid var(--navy);border-radius:12px;padding:26px 24px;margin-bottom:20px}
header.cover h1{margin:0 0 6px;font-size:30px}
.sub{color:var(--muted);margin:0}
.meta{display:grid;grid-template-columns:repeat(auto-fit,minmax(200px,1fr));gap:8px;margin-top:16px}
.meta div{background:var(--chip);border-radius:8px;padding:8px 12px;font-size:14px}
.meta b{display:block;color:var(--muted);font-size:12px}
section{background:var(--paper);border:1px solid var(--line);border-radius:12px;padding:20px 24px;margin-bottom:20px}
h1{font-size:26px;margin-top:0}
h2{margin-top:0;font-size:23px;border-bottom:2px solid var(--line);padding-bottom:8px}
.tbl{overflow-x:auto;margin:12px 0}
table{border-collapse:collapse;width:100%;font-size:14.5px}
th,td{border:1px solid var(--line);padding:7px 10px;text-align:start;vertical-align:top}
th{background:#f1f3f6}
code{direction:ltr;unicode-bidi:isolate;background:var(--chip);padding:1px 5px;border-radius:4px;font-size:13px}
figure{margin:14px 0;text-align:center}
figure img{max-width:100%;border-radius:10px;border:1px solid var(--line)}
.sim{display:inline-block;background:#F5B400;color:#182038;font-weight:700;font-size:12px;padding:0 8px;border-radius:999px}
.gallery{display:grid;grid-template-columns:repeat(auto-fill,minmax(200px,1fr));gap:16px}
.gallery figure{margin:0}.gallery img{border:0}
.gallery figcaption{font-weight:700;font-size:14px;margin-top:4px}
"""


def main() -> None:
    body = convert((HERE / "vision.md").read_text(encoding="utf-8"))
    gallery = "".join(
        f'<figure><img src="partners/shots/{sid}.png" alt="{html.escape(CAPTIONS[sid])}" loading="lazy">'
        f"<figcaption>{html.escape(CAPTIONS[sid])}</figcaption></figure>" for sid in SCREENS)
    page = f"""<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1"><title>ء-حماية | تقرير المرحلة PTN-V: «ء-حماية شريك» في التصور العام</title>
<style>{CSS}</style></head><body><div class="wrap">
<header class="cover"><h1>تقرير المرحلة PTN-V: «ء-حماية شريك» في التصور العام</h1>
<p class="sub">كل جهة شريك · اليوم بلا اتفاقية، وغدا بضغطة زر · تصوّر لا برمجة <span class="sim">[SIM]</span></p>
<div class="meta"><div><b>التاريخ</b>2026-12-05</div><div><b>الطلب</b>يامن، 2026-12-05</div>
<div><b>النوع</b>تصوّر ووثائق، لا شيفرة في التطبيقات</div><div><b>اللقطات</b>16 شاشة و5 مخططات</div></div></header>
<section>{body}</section>
<section><h2>معرض الشاشات <span class="sim">[SIM]</span></h2><div class="gallery">{gallery}</div></section>
</div></body></html>"""
    OUT.write_text(page, encoding="utf-8")
    print(OUT)


if __name__ == "__main__":
    main()
