"""The table of قاعدة الأزرار (Yamen 2026-11-19): every page of the platform with its four buttons (search, update,
add, delete or archive), the catalogue key that puts each in the administrator's hands, whether the screen hides the
button when the key is hidden, or the reason it does not apply. Read from services/api/app/modules/features/buttons.py
and catalogue.py, so it follows them.

    cd services/api && PYTHONPATH=. uv run python ../../scripts/buttons_audit.py <out.html> [<out.csv>]
"""

import csv
import html
import sys
from collections import Counter
from pathlib import Path

from app.modules.features import buttons
from app.modules.features.catalogue import CATALOGUE, Spec

ROOT = Path(__file__).resolve().parents[1]
SURFACES = {
    "dashboard": ("لوحة القيادة", ROOT / "apps/dashboard/src", (".ts", ".tsx")),
    "field": ("تطبيق التدخل الميداني", ROOT / "apps/mobile/lib", (".dart",)),
    "citizen": ("تطبيق المواطن", ROOT / "apps/mobile/lib", (".dart",)),
    # The institution's space is the portal and the institution's part of the app (one account, Yamen 2026-11-14).
    "portal": ("بوابة المؤسسات", (ROOT / "apps/portal/src", ROOT / "apps/mobile/lib"), (".ts", ".tsx", ".dart")),
    "base": ("خدمات مشتركة", None, ()),
}
SLOT_NAMES = {"search": "بحث", "edit": "تحيين", "add": "إضافة", "delete": "حذف / أرشفة"}
STATUS = {
    "k": ("موجود", "ok"),
    "ui": ("المفتاح دون زر", "gap"),
    "nokey": ("زر دون مفتاح", "gap"),
    "miss": ("ناقص", "miss"),
    "na": ("لا ينطبق", "na"),
}


def surface(spec: Spec) -> str:
    if spec.nav:
        return "dashboard"
    if spec.key.startswith(("data_sync_", "app_map")):
        return "base" if spec.key.startswith("data_sync_") else "citizen"
    if spec.key.startswith(("field_", "partner_body_", "partner_app")):
        # The partner body's window («ء-حماية شريك») lives in the field app (catalogue surface field_app).
        return "field"
    if spec.key.startswith("portal_"):
        return "portal"
    return "citizen"


_sources: dict[str, str] = {}


def source(kind: str) -> str:
    if kind not in _sources:
        _, folder, exts = SURFACES[kind]
        _sources[kind] = (
            ""
            if folder is None
            else "\n".join(
                p.read_text(errors="ignore")
                for f in (folder if isinstance(folder, tuple) else (folder,))
                for p in f.rglob("*")
                if p.suffix in exts and ".test." not in p.name and "_test" not in p.name
            )
        )
    return _sources[kind]


def _all(specs):
    for s in specs:
        yield s
        yield from _all(getattr(s, "children", ()) or ())


def rows() -> list[dict[str, object]]:
    out: list[dict[str, object]] = []
    flags = {s.key: s.flags for s in _all(CATALOGUE)}
    for spec in CATALOGUE:
        if spec.kind != "page":
            continue
        kind = surface(spec)
        slots = buttons.BUTTONS[spec.key]
        keys = [buttons.parse(s)[1] for s in slots if buttons.parse(s)[0] in ("k", "ui")]
        shared = {k for k, n in Counter(keys).items() if n > 1}
        cells = []
        for name, slot in zip(buttons.SLOTS, slots, strict=True):
            st, rest = buttons.parse(slot)
            hides = None
            if st == "k" and "safety" not in flags.get(rest, ""):
                # A safety button (the distress call, the stop of a dry run) is never hidden, so no screen hides it.
                hides = f'"{rest}"' in source(kind) or f"'{rest}'" in source(kind)
            cells.append({"slot": name, "status": st, "rest": rest, "shared": rest in shared, "hides": hides})
        out.append({"key": spec.key, "name": spec.names[0], "nav": spec.nav or "", "surface": kind, "cells": cells})
    return out


def write_csv(data: list[dict[str, object]], path: Path) -> None:
    with path.open("w", newline="", encoding="utf-8-sig") as f:
        w = csv.writer(f)
        w.writerow(
            ["الواجهة", "الصفحة", "مفتاح الصفحة", "المسار"]
            + [f"{SLOT_NAMES[s]} ({x})" for s in buttons.SLOTS for x in ("الحالة", "المفتاح أو السبب", "تحجبه الواجهة")]
        )
        for r in data:
            line = [SURFACES[str(r["surface"])][0], r["name"], r["key"], r["nav"]]
            for c in r["cells"]:  # type: ignore[attr-defined]
                line += [
                    STATUS[c["status"]][0],
                    c["rest"],
                    "" if c["hides"] is None else ("نعم" if c["hides"] else "لا"),
                ]
            w.writerow(line)


def cell_html(c: dict[str, object]) -> str:
    label, cls = STATUS[str(c["status"])]
    rest = html.escape(str(c["rest"]))
    bits = [f'<span class="pill {cls}">{label}</span>']
    if c["status"] in ("k", "ui"):
        bits.append(f"<code>{rest}</code>")
        if c["shared"]:
            bits.append('<span class="tag">مفتاح مشترك</span>')
        if c["hides"] is False:
            bits.append('<span class="tag warn">الواجهة لا تحجبه</span>')
    elif c["status"] == "na":
        bits.append(f'<span class="why">{rest}</span>')
    return f'<td data-s="{c["status"]}">{"".join(bits)}</td>'


def write_html(data: list[dict[str, object]], path: Path) -> None:
    cells = [c for r in data for c in r["cells"]]  # type: ignore[attr-defined]
    count = Counter(str(c["status"]) for c in cells)
    present = [c for c in cells if c["status"] == "k"]
    not_hidden = sum(1 for c in present if c["hides"] is False)
    shared = sum(1 for c in present if c["shared"])
    by_surface = Counter(str(r["surface"]) for r in data)
    body = []
    for kind, (label, _, _) in SURFACES.items():
        group = [r for r in data if r["surface"] == kind]
        if not group:
            continue
        body.append(f'<tr class="grp"><th colspan="5">{label} · {len(group)} صفحة</th></tr>')
        for r in group:
            nav = f'<span class="nav">{html.escape(str(r["nav"]))}</span>' if r["nav"] else ""
            body.append(
                f'<tr data-surface="{kind}"><th scope="row"><b>{html.escape(str(r["name"]))}</b>'
                f"<code>{r['key']}</code>{nav}</th>" + "".join(cell_html(c) for c in r["cells"]) + "</tr>"  # type: ignore[attr-defined]
            )
    tiles = [
        ("صفحة في الكتالوج", len(data), ""),
        ("زر موجود بمفتاحه", count["k"], "ok"),
        ("زر دون مفتاح خاص", count["nokey"], "gap"),
        ("زر ناقص", count["miss"], "miss"),
        ("لا ينطبق بسبب مكتوب", count["na"], "na"),
        ("موجود لكن الواجهة لا تحجبه", not_hidden, "gap"),
        ("موجود بمفتاح مشترك", shared, "gap"),
    ]
    tiles_html = "".join(f'<div class="tile {c}"><b>{n}</b><span>{t}</span></div>' for t, n, c in tiles)
    surfaces = " · ".join(f"{SURFACES[k][0]} {n}" for k, n in by_surface.items())
    path.write_text(TEMPLATE.format(tiles=tiles_html, rows="\n".join(body), surfaces=surfaces), encoding="utf-8")


TEMPLATE = """<title>جدول أزرار المنظومة</title>
<meta name="claude:viewport-fit-sides" content="cover">
<link rel="stylesheet" href="https://fonts.googleapis.com/css2?family=IBM+Plex+Sans+Arabic:wght@400;500;600;700&display=swap">
<style>
/* layout: a summary strip, then one wide table per surface; RTL, docs/design-system.md tokens */
:root {{ --bg:#F5F7FB; --surface:#FFFFFF; --fg:#182038; --muted:#5B6478; --line:#DDE2EC; --brand:#1F3FA0;
  --ok:#188038; --ok-bg:#E6F4EA; --gap:#9A5B00; --gap-bg:#FFF1DC; --miss:#B3261E; --miss-bg:#FCE8E6; --na:#5B6478; --na-bg:#EEF0F4;
  --font:"IBM Plex Sans Arabic", "Segoe UI", Tahoma, sans-serif; }}
@media (prefers-color-scheme: dark) {{ :root:not([data-theme="light"]) {{ --bg:#10141F; --surface:#181D2B; --fg:#E7EAF2; --muted:#A3AABB; --line:#2C3346; --brand:#9DB2FF;
  --ok:#7DD39A; --ok-bg:#163223; --gap:#F2B661; --gap-bg:#3A2A10; --miss:#F2A39D; --miss-bg:#3D1A18; --na:#A3AABB; --na-bg:#232938; color-scheme:dark; }} }}
:root[data-theme="dark"] {{ --bg:#10141F; --surface:#181D2B; --fg:#E7EAF2; --muted:#A3AABB; --line:#2C3346; --brand:#9DB2FF;
  --ok:#7DD39A; --ok-bg:#163223; --gap:#F2B661; --gap-bg:#3A2A10; --miss:#F2A39D; --miss-bg:#3D1A18; --na:#A3AABB; --na-bg:#232938; color-scheme:dark; }}
body {{ background:var(--bg); color:var(--fg); font-family:var(--font); font-size:14px; line-height:1.55; direction:rtl;
  padding-block:24px 48px; padding-left:max(16px, env(safe-area-inset-left, 0px)); padding-right:max(16px, env(safe-area-inset-right, 0px)); }}
main {{ max-width:1400px; margin:0 auto; display:grid; gap:20px; }}
h1 {{ font-size:24px; margin:0; color:var(--brand); text-wrap:balance; }}
p {{ margin:0; color:var(--muted); max-width:75ch; }}
.tiles {{ display:grid; grid-template-columns:repeat(auto-fit, minmax(150px, 1fr)); gap:12px; }}
.tile {{ background:var(--surface); border:1px solid var(--line); border-radius:12px; padding:12px 14px; display:grid; gap:2px; }}
.tile b {{ font-size:26px; font-variant-numeric:tabular-nums; }}
.tile span {{ color:var(--muted); font-size:13px; }}
.tile.ok b {{ color:var(--ok); }} .tile.gap b {{ color:var(--gap); }} .tile.miss b {{ color:var(--miss); }} .tile.na b {{ color:var(--na); }}
.controls {{ display:flex; flex-wrap:wrap; gap:8px; align-items:center; }}
.controls input {{ font:inherit; padding:8px 12px; border:1px solid var(--line); border-radius:10px; background:var(--surface); color:var(--fg); min-width:0; flex:1 1 220px; }}
.controls button {{ font:inherit; padding:7px 12px; border:1px solid var(--line); border-radius:999px; background:var(--surface); color:var(--fg); cursor:pointer; }}
.controls button[aria-pressed="true"] {{ background:var(--brand); border-color:var(--brand); color:var(--surface); }}
.controls button:focus-visible, .controls input:focus-visible {{ outline:2px solid var(--brand); outline-offset:2px; }}
.wrap {{ overflow-x:auto; background:var(--surface); border:1px solid var(--line); border-radius:14px; }}
table {{ border-collapse:collapse; width:100%; min-width:980px; }}
th, td {{ border-bottom:1px solid var(--line); padding:8px 10px; text-align:right; vertical-align:top; }}
thead th {{ position:sticky; top:0; background:var(--surface); font-size:13px; color:var(--muted); z-index:1; }}
tr.grp th {{ background:var(--na-bg); color:var(--brand); font-size:14px; }}
th[scope=row] {{ width:22%; font-weight:400; }}
th[scope=row] b {{ display:block; }}
code {{ font-family:ui-monospace, Consolas, monospace; font-size:12px; color:var(--muted); direction:ltr; unicode-bidi:isolate; display:inline-block; }}
th[scope=row] code {{ display:block; }}
.nav {{ font-size:12px; color:var(--muted); direction:ltr; unicode-bidi:isolate; }}
td {{ display:table-cell; }}
td > * {{ margin-left:6px; }}
.pill {{ display:inline-block; border-radius:999px; padding:1px 9px; font-size:12px; font-weight:600; }}
.pill.ok {{ background:var(--ok-bg); color:var(--ok); }} .pill.gap {{ background:var(--gap-bg); color:var(--gap); }}
.pill.miss {{ background:var(--miss-bg); color:var(--miss); }} .pill.na {{ background:var(--na-bg); color:var(--na); }}
.tag {{ display:inline-block; font-size:11px; border:1px solid var(--line); border-radius:6px; padding:0 6px; color:var(--muted); }}
.tag.warn {{ border-color:var(--gap); color:var(--gap); }}
.why {{ display:block; font-size:12px; color:var(--muted); }}
@media (prefers-reduced-motion: reduce) {{ * {{ transition:none !important; }} }}
</style>
<main>
  <header style="display:grid;gap:6px">
    <h1>جدول أزرار المنظومة</h1>
    <p>كل صفحة في الكتالوج بأزرارها الأربعة: البحث، والتحيين، والإضافة، والحذف أو الأرشفة. لكل زر مفتاحه في catalogue.py حتى يكشفه مدير النظام أو يحجبه، أو سبب مكتوب لعدم انطباقه. الصفحات: {surfaces}.</p>
  </header>
  <section class="tiles">{tiles}</section>
  <div class="controls" role="group" aria-label="تصفية">
    <input id="q" type="search" placeholder="ابحث عن صفحة أو مفتاح" aria-label="بحث">
    <button type="button" data-f="all" aria-pressed="true">الكل</button>
    <button type="button" data-f="gap" aria-pressed="false">الصفحات التي فيها نقص</button>
    <button type="button" data-f="warn" aria-pressed="false">زر لا تحجبه الواجهة</button>
  </div>
  <div class="wrap"><table>
    <thead><tr><th>الصفحة</th><th>بحث</th><th>تحيين</th><th>إضافة</th><th>حذف / أرشفة</th></tr></thead>
    <tbody>
{rows}
    </tbody>
  </table></div>
</main>
<script>
(function () {{
  var q = document.getElementById("q"), mode = "all";
  var rows = Array.prototype.slice.call(document.querySelectorAll("tbody tr[data-surface]"));
  function apply() {{
    var t = q.value.trim().toLowerCase();
    rows.forEach(function (r) {{
      var text = r.textContent.toLowerCase();
      var gap = r.querySelector('td[data-s="miss"],td[data-s="nokey"],td[data-s="ui"]');
      var warn = r.querySelector(".tag.warn");
      var ok = (!t || text.indexOf(t) >= 0) && (mode === "all" || (mode === "gap" && gap) || (mode === "warn" && warn));
      r.hidden = !ok;
    }});
  }}
  q.addEventListener("input", apply);
  document.querySelectorAll("[data-f]").forEach(function (b) {{
    b.addEventListener("click", function () {{
      mode = b.getAttribute("data-f");
      document.querySelectorAll("[data-f]").forEach(function (x) {{ x.setAttribute("aria-pressed", String(x === b)); }});
      apply();
    }});
  }});
}})();
</script>
"""


if __name__ == "__main__":
    data = rows()
    write_html(data, Path(sys.argv[1]))
    if len(sys.argv) > 2:
        write_csv(data, Path(sys.argv[2]))
