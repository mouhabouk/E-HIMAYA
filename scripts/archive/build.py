#!/usr/bin/env python3
"""Builds the official archive of e-Himaya (Yamen, 2026-11-15): one folder, ordered by the stages of the work, that can be
kept on Google Drive (or any disk) and read without Claude or GitHub.

    python3 scripts/archive/build.py <out-dir> [--library <dir> [--exclude <name>]...] [--extra <path>]... [--pdf]

<out-dir> receives:

  00 - الفهرس/            index.html (and index.pdf with --pdf): every request of the project in the order of its stages,
                          what was asked, what it came to, its status and date, and links to its documents in the archive
  01 - <stage>/ ...       one folder per stage (the groups of the request tracker, ordered by their first date), and in
                          it one folder per request that has documents: its phase report and its docs/phase-* folder
  80 - مكتبة المشروع/      with --library: the files delivered in the project space (atlas, decks, video ...)
  90 - الوثائق المعتمدة/   the docs/ folder as it stands on this commit, and the approved guide (scripts/guide/build.py)
  95 - الخيوط والمتابعة/  whatever --extra directories hold (the status board, the thread list ...), copied as they are
  99 - المشروع كاملا/      the code without Git history (zip), the whole history with every branch (git bundle), and
                          how to restore both

The requests come from scripts/tracking/requests.py, the same rows as the request tracker, so the archive follows the
project on every run. Nothing is deleted outside <out-dir>; inside it, each numbered folder is rebuilt, except «80» when
--library is not given and «95», which are kept (and «95» receives the --extra paths). scripts/archive/sync-drive.ps1 runs
this on a Windows PC after every merge. Standard library
and git only (node and playwright for --pdf).
"""

from __future__ import annotations

import argparse
import html
import re
import shutil
import subprocess
import sys
from datetime import date
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
sys.path.insert(0, str(ROOT / "scripts/tracking"))
import requests as cur  # noqa: E402

STATUS = {"done": ("منجز", "ok"), "approved": ("معتمد، في الانتظار", "info"), "review": ("قيد المراجعة", "info"),
          "external": ("خارج المنظومة (الديوان)", "warn"), "deferred": ("مؤجَّل", "warn"),
          "superseded": ("عُوِّض بغيره", "muted"), "rejected": ("مرفوض", "muted")}
INDEX, LIB, DOCS, EXTRA, WHOLE = ("00 - الفهرس", "80 - مكتبة المشروع", "90 - الوثائق المعتمدة", "95 - الخيوط والمتابعة",
                                  "99 - المشروع كاملا")


def git(*args: str) -> str:
    return subprocess.run(["git", "-C", str(ROOT), *args], capture_output=True, text=True, check=True).stdout.strip()


def safe(name: str) -> str:
    """A folder name Windows and Google Drive accept."""
    name = re.sub(r'[\\/:*?"<>|]+', "-", name)
    return re.sub(r"\s+", " ", name).strip(" .")[:90]


def phase_code(ref: str) -> str | None:
    m = re.match(r"phase-([a-z0-9-]+)-report\.html", ref)
    return m[1] if m else None


def stages() -> list[tuple[str, str, list[dict]]]:
    """(group key, group title, rows) in the order of the request tracker, rows by date."""
    by: dict[str, list[dict]] = {}
    for r in cur.R:
        by.setdefault(r["g"], []).append(r)
    order = [g for g in cur.G if g in by]  # the tracker's order: the build first, the deferred and rejected last
    return [(g, cur.G[g], sorted(by[g], key=lambda r: r["date"] or "9999")) for g in order]


def phase_dirs(row: dict) -> list[Path]:
    """The docs/phase-* folders of a request: the one named like its report, else the shorter ones its report starts with,
    else the one named like its code."""
    dirs = [p for p in (ROOT / "docs").glob("phase-*") if p.is_dir()]
    code = phase_code(row["ref"])
    if code:
        exact = [p for p in dirs if p.name == f"phase-{code}"]
        if exact:
            return exact
        return [p for p in dirs if code.startswith(p.name[6:])]
    key = re.sub(r"[^a-z0-9]", "", row["code"].lower())
    return [p for p in dirs if p.name[6:].replace("-", "") == key] if key else []


def copy_tree(src: Path, dst: Path) -> None:
    shutil.copytree(src, dst, dirs_exist_ok=True)


def css() -> str:
    return """
:root{--page:#F4F6FA;--card:#FFFFFF;--line:#E3E7EF;--ink:#182038;--muted:#5B6478;--brand:#1F3FA0;--brand-tint:#E8EDFA;--gold:#C9A24A;
--ok:#166B2E;--ok-bg:#E6F4EA;--info:#1F3FA0;--info-bg:#E8EDFA;--warn:#7A4B00;--warn-bg:#FFF3D6;--mut:#3E4657;--mut-bg:#EEF0F4;
--f-body:"IBM Plex Sans Arabic","Noto Sans Arabic","Segoe UI",Tahoma,sans-serif;--f-mono:"IBM Plex Mono",ui-monospace,Menlo,Consolas,monospace}
@media (prefers-color-scheme: dark){:root:not([data-theme="light"]){--page:#0E1426;--card:#161E35;--line:#26304D;--ink:#E8ECF5;--muted:#A6AFC4;
--brand:#8FA8FF;--brand-tint:#1D2850;--ok:#4CC772;--ok-bg:#163223;--info:#8FA8FF;--info-bg:#1D2850;--warn:#FFC933;--warn-bg:#3A2E0E;
--mut:#A6AFC4;--mut-bg:#232B45;color-scheme:dark}}
:root[data-theme="dark"]{--page:#0E1426;--card:#161E35;--line:#26304D;--ink:#E8ECF5;--muted:#A6AFC4;--brand:#8FA8FF;--brand-tint:#1D2850;
--ok:#4CC772;--ok-bg:#163223;--info:#8FA8FF;--info-bg:#1D2850;--warn:#FFC933;--warn-bg:#3A2E0E;--mut:#A6AFC4;--mut-bg:#232B45;color-scheme:dark}
*{box-sizing:border-box}body{margin:0;background:var(--page);color:var(--ink);font-family:var(--f-body);font-size:15px;line-height:1.7}
.wrap{max-width:1100px;margin:0 auto;padding-inline:16px}
header{background:#0B1A3F;color:#F2F5FC;padding-block:28px 20px;border-bottom:3px solid var(--gold)}
header h1{margin:0;font-size:clamp(22px,3.4vw,32px)}header p{margin:8px 0 0;color:#C3CBE0;max-width:80ch}
header code{background:#12224D;border-color:#2A3A6B;color:#F2F5FC}
.kpis{display:grid;grid-template-columns:repeat(auto-fit,minmax(150px,1fr));gap:10px;margin:16px 0}
.kpi{background:var(--card);border:1px solid var(--line);border-radius:12px;padding:10px 14px}.kpi b{display:block;font-family:var(--f-mono);font-size:22px}
.kpi small{color:var(--muted)}
nav,section.stage,.box{background:var(--card);border:1px solid var(--line);border-radius:16px;padding:12px 20px;margin:18px 0}
h2{color:var(--brand);font-size:22px;margin:10px 0 4px}h2 small{color:var(--muted);font-size:14px;font-weight:400}
.req{border-top:1px solid var(--line);padding:10px 0}.req h3{margin:0;font-size:16.5px;display:flex;flex-wrap:wrap;gap:8px;align-items:center}
.req .code{font-family:var(--f-mono);color:var(--muted)}.req p{margin:4px 0}.req .docs{font-size:14px}
.pill{display:inline-block;border-radius:999px;padding:1px 10px;font-size:13px;font-weight:600;white-space:nowrap}
.ok{color:var(--ok);background:var(--ok-bg)}.info{color:var(--info);background:var(--info-bg)}.warn{color:var(--warn);background:var(--warn-bg)}
.muted{color:var(--mut);background:var(--mut-bg)}.meta{color:var(--muted);font-size:13px}
code{font-family:var(--f-mono);font-size:.88em;background:var(--page);border:1px solid var(--line);border-radius:5px;padding:0 4px;direction:ltr;unicode-bidi:isolate;overflow-wrap:anywhere}
a{color:var(--brand)}:focus-visible{outline:2px solid #F08C00;outline-offset:2px}
footer{color:var(--muted);font-size:13px;padding-block:24px}
@media print{body{background:#fff;font-size:10.5pt}section.stage{break-before:page;border:0}header{print-color-adjust:exact;-webkit-print-color-adjust:exact}}
@page{size:A4;margin:14mm 12mm}
"""


def rel(p: Path, out: Path) -> str:
    return "../" + p.relative_to(out).as_posix()


def build(out: Path, extras: list[Path], pdf: bool, library: Path | None = None, exclude: tuple[str, ...] = ()) -> None:
    out.mkdir(parents=True, exist_ok=True)
    keep = {EXTRA} | ({LIB} if library is None else set())  # rebuilt only when given; otherwise kept as they are
    for old in out.iterdir():
        if old.is_dir() and re.match(r"^\d\d - ", old.name) and old.name not in keep:
            shutil.rmtree(old)
    sha, when = git("rev-parse", "--short", "HEAD"), git("log", "-1", "--format=%ad", "--date=short")
    first, commits = git("log", "--reverse", "--format=%ad", "--date=short").split("\n")[0], git("rev-list", "--count", "HEAD")
    st = stages()

    # 90: the approved documents, and the approved guide
    docs = out / DOCS
    copy_tree(ROOT / "docs", docs / "docs")
    shutil.copy2(ROOT / "README.md", docs / "README.md")
    subprocess.run([sys.executable, str(ROOT / "scripts/guide/build.py"), str(docs), *(["--pdf"] if pdf else [])], check=True)

    # 01 ...: one folder per stage, one per request with documents
    body, nfiles = [], 0
    for k, (g, title, rows) in enumerate(st, 1):
        sdir = out / safe(f"{k:02d} - {title}")
        sdir.mkdir(parents=True)
        dates = [r["date"] for r in rows if r["date"]]
        body.append(f'<section class="stage" id="s{k}"><h2>المرحلة الكبرى {k}: {html.escape(title)} '
                    f"<small>{len(rows)} طلبا · {min(dates) if dates else '—'} إلى {max(dates) if dates else '—'}</small></h2>"
                    f'<p class="meta">المجلد: <code>{html.escape(sdir.name)}</code></p>')
        for j, r in enumerate(rows, 1):
            files: list[Path] = []
            rdir = sdir / safe(f"{j:02d} - {r['code']} - {r['title']}")
            ref = r["ref"]
            if phase_code(ref) and (ROOT / "docs" / ref).exists():
                rdir.mkdir(exist_ok=True)
                shutil.copy2(ROOT / "docs" / ref, rdir / ref)
                files.append(rdir / ref)
            for d in phase_dirs(r):
                rdir.mkdir(exist_ok=True)
                copy_tree(d, rdir / d.name)
                files.append(rdir / d.name)
            nfiles += sum(1 for f in files for _ in ([f] if f.is_file() else f.rglob("*")))
            label, cls = STATUS.get(r["status"], (r["status"], "muted"))
            pr = re.findall(r"#(\d+)", ref)
            links = [f'<a href="{html.escape(rel(f, out))}">{html.escape(f.name)}</a>' for f in files]
            links += [f'<a href="https://github.com/mouhabouk/E-HIMAYA/pull/{n}">طلب الدمج #{n}</a>' for n in pr]
            if ref and not files and not pr:
                links.append(html.escape(ref))
            body.append(f'<div class="req"><h3><span class="code">{html.escape(r["code"])}</span> {html.escape(r["title"])} '
                        f'<span class="pill {cls}">{label}</span></h3>'
                        f'<p>{html.escape(r["desc"])}</p><p class="meta">{html.escape(r["kind"])} · {r["date"] or "دون تاريخ"}</p>'
                        + (f'<p class="docs">الوثائق: {" · ".join(links)}</p>' if links else "") + "</div>")
        body.append("</section>")

    # 80: the project's library (the files delivered in the project space), as it is
    if library:
        shutil.copytree(library, out / LIB, ignore=lambda d, names: [n for n in names if Path(d) == library and n in exclude])

    # 95: the status board, threads ... as given
    if extras:
        for e in extras:
            copy_tree(e, out / EXTRA / e.name) if e.is_dir() else (out / EXTRA).mkdir(exist_ok=True) or shutil.copy2(e, out / EXTRA / e.name)

    # 99: the whole project
    whole = out / WHOLE
    whole.mkdir()
    subprocess.run(["git", "-C", str(ROOT), "archive", "--format=zip", f"--prefix=e-himaya-{sha}/", "-o",
                    str(whole / f"e-himaya-code-{sha}.zip"), "HEAD"], check=True)
    subprocess.run(["git", "-C", str(ROOT), "bundle", "create", str(whole / f"e-himaya-history-{sha}.bundle"), "--all"],
                   check=True, capture_output=True)
    (whole / "اقرأني - الاسترجاع.txt").write_text(
        "استرجاع المشروع دون GitHub\n\n"
        f"1. الشيفرة كما هي في الإيداع {sha} ({when}): فك ضغط e-himaya-code-{sha}.zip، ثم اتبع\n"
        "   docs/install-guide.md (أو «90 - الوثائق المعتمدة/approved-guide.pdf»).\n"
        f"2. السجل الكامل بكل الفروع: git clone e-himaya-history-{sha}.bundle e-himaya\n"
        "   ثم git branch -a لرؤية الفروع. يمكن دفعه إلى أي خادم Git جديد: git push --mirror <العنوان>.\n"
        "3. المعطيات (قاعدة البيانات والوسائط والنماذج) ليست في الشيفرة: انقلها كما في docs/install-guide.md §13.4.\n",
        encoding="utf-8")

    # 00: the index
    idx = out / INDEX
    idx.mkdir()
    n_done = sum(1 for r in cur.R if r["status"] == "done")
    page = ['<!doctype html><html lang="ar" dir="rtl"><head><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">',
            "<title>أرشيف ء-حماية</title>",
            '<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;600;700&family=IBM+Plex+Mono:wght@500;600&display=swap">',
            f"<style>{css()}</style></head><body>",
            '<header><div class="wrap"><h1>الأرشيف الرسمي لمشروع ء-حماية</h1>',
            f"<p>كل طلبات المشروع من أول جلسة، مرتبة حسب مراحله الكبرى: ما طُلب، وما انتهى إليه، ووثائقه المعتمدة منسوخة في هذا "
            f"الأرشيف. مولَّد في {date.today().isoformat()} من الإيداع <code>{sha}</code> ({when}) بـ <code>scripts/archive/build.py</code>، "
            "ويُقرأ دون Claude ودون GitHub.</p></div></header><main class=\"wrap\">",
            '<div class="kpis">',
            f'<div class="kpi"><b>{first}</b><small>أول يوم</small></div>',
            f'<div class="kpi"><b>{commits}</b><small>إيداعا</small></div>',
            f'<div class="kpi"><b>{len(cur.R)}</b><small>طلبا ومرحلة</small></div>',
            f'<div class="kpi"><b>{n_done}</b><small>منجزا</small></div>',
            f'<div class="kpi"><b>{len(st)}</b><small>مرحلة كبرى</small></div>',
            f'<div class="kpi"><b>{nfiles}</b><small>ملفا في مجلدات المراحل</small></div></div>',
            '<div class="box"><b>كيف يُقرأ الأرشيف</b><ul>',
            f"<li><b>{INDEX}</b>: هذا الفهرس.</li>",
            "<li><b>01 إلى " + f"{len(st):02d}</b>: مرحلة كبرى في كل مجلد، وفيه مجلد لكل طلب له وثائق: تقرير المرحلة ومجلد تصميمها.</li>",
            f'<li><b>{DOCS}</b>: الوثائق المعتمدة كما هي الآن (المجلد <code>docs</code> كاملا) و<a href="../{DOCS}/approved-guide.html">الدليل المعتمد للبناء والتشغيل</a>.</li>',
            f"<li><b>{LIB}</b>: ملفات فضاء المشروع كما سُلّمت: الأطلس والعروض والفيديو والمخططات والتصاميم واللقطات وغيرها.</li>",
            f"<li><b>{EXTRA}</b>: لوحة المتابعة وقائمة الخيوط في فضاء المشروع.</li>",
            f"<li><b>{WHOLE}</b>: المشروع كاملا، الشيفرة في ملف zip والسجل الكامل بكل الفروع، مع طريقة الاسترجاع.</li></ul></div>",
            '<nav><b>المراحل الكبرى</b><ol>']
    page += [f'<li><a href="#s{k}">{html.escape(t)}</a> ({len(rows)})</li>' for k, (_, t, rows) in enumerate(st, 1)]
    page += ["</ol></nav>", *body, f'</main><footer class="wrap">ء-حماية · الأرشيف الرسمي · الإيداع <code>{sha}</code></footer></body></html>']
    (idx / "index.html").write_text("\n".join(page), encoding="utf-8")
    if pdf:
        subprocess.run(["node", str(ROOT / "scripts/guide/pdf.mjs"), str(idx / "index.html"), str(idx / "index.pdf")], check=True)
    print(f"archive: {out} ({len(st)} stages, {len(cur.R)} requests, {nfiles} files in the stage folders)")


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("out")
    ap.add_argument("--extra", action="append", default=[], type=Path)
    ap.add_argument("--library", type=Path, help="the project space's files, copied to «80 - مكتبة المشروع»")
    ap.add_argument("--exclude", action="append", default=[], help="a top-level name of --library to leave out")
    ap.add_argument("--pdf", action="store_true")
    a = ap.parse_args()
    build(Path(a.out), a.extra, a.pdf, a.library, tuple(a.exclude))


if __name__ == "__main__":
    main()
