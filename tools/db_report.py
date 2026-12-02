"""Write the crossing report of the database (docs/db-crossings.md): every system, its tables, every foreign key,
and the matrix of crossings between systems. Run after any change to a model:

    .venv/bin/python tools/db_report.py
"""

import shutil
import sys
import tempfile
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa  # noqa: E402

from ehimaya.orm import Many2one  # noqa: E402
from ehimaya.platform import Platform  # noqa: E402
from ehimaya.store import Store  # noqa: E402


def main():
    tmp = Path(tempfile.mkdtemp())
    try:
        P = Platform(tmp, store=Store(str(ROOT / "store"), ROOT / "keys" / "store.pub"))
        P.install([a["key"] for a in P.catalogue()["addons"]])
        insp = sa.inspect(P.engine)
        names = {k: m["name"]["ar"] for k, m in P.manifests.items()}
        order = sorted(P.manifests, key=lambda k: (P.manifests[k].get("sequence", 99), k))
        cross, rows, intra = Counter(), [], 0
        for model, cls in sorted(P.models.items()):
            src = P.model_addon[model]
            fks = {tuple(f["constrained_columns"]): f for f in insp.get_foreign_keys(P.tables[model].name)}
            for f in cls._fields.values():
                if isinstance(f, Many2one):
                    dst = P.model_addon[f.comodel]
                    fk = fks.get((f.name,), {})
                    rows.append((src, P.tables[model].name, f.name, fk.get("referred_table", "—"), f.ondelete, dst))
                    if dst == src:
                        intra += 1
                    else:
                        cross[(src, dst)] += 1
        L = ["# تقرير قاعدة البيانات: الجداول والمفاتيح الأجنبية والتقاطعات", "",
             "يولّده `tools/db_report.py` من الأنظمة كما هي في المتجر (المنظومة الشاملة مثبتة على قاعدة فارغة). لا يُعدَّل باليد.", "",
             f"- الأنظمة المثبتة: **{len(P.installed())}** ({sum(1 for m in P.manifests.values() if m.get('block') != 'bridge')} نظاما و{sum(1 for m in P.manifests.values() if m.get('block') == 'bridge')} جسور)",
             f"- الجداول: **{len(P.tables)}** جدولا للأنظمة، و{len([t for t in insp.get_table_names() if t.startswith('ir_')])} جداول للنواة الداخلية (`ir_*`)",
             f"- المفاتيح الأجنبية: **{len(rows)}**، منها {intra} داخل النظام نفسه و{sum(cross.values())} عابرة نحو نظام آخر",
             f"- العابرة نحو النواة: {sum(v for (s, d), v in cross.items() if d == 'base')}، ونحو نظام آخر غير النواة: {sum(v for (s, d), v in cross.items() if d != 'base')} (كلها مصرّح بها في `depends`)", "",
             "## مصفوفة التقاطعات (من ← إلى)", "", "| النظام | يشير إلى | عدد المفاتيح | مصرّح به |", "|---|---|---|---|"]
        for (s, d), n in sorted(cross.items(), key=lambda kv: (order.index(kv[0][0]), kv[0][1])):
            L.append(f"| {names[s]} (`{s}`) | {names[d]} (`{d}`) | {n} | {'نعم' if d in P.closure(s) else '**لا**'} |")
        L += ["", "## كل نظام وجداوله", "", "| النظام | يعتمد على | الجداول |", "|---|---|---|"]
        for k in order:
            tabs = [P.tables[m].name for m, a in P.model_addon.items() if a == k]
            L.append(f"| {names[k]} (`{k}`) | {', '.join(P.manifests[k].get('depends', [])) or '—'} | {', '.join(f'`{t}`' for t in tabs) or '—'} |")
        L += ["", "## كل المفاتيح الأجنبية", "", "| النظام | الجدول.العمود | يشير إلى | عند حذف الأصل |", "|---|---|---|---|"]
        for s, t, c, ref, od, d in sorted(rows, key=lambda r: (order.index(r[0]), r[1], r[2])):
            L.append(f"| `{s}` | `{t}.{c}` | `{ref}.id` ({'داخلي' if d == s else d}) | {'حذف تبعي' if od == 'CASCADE' else 'يصبح فارغا'} |")
        out = ROOT / "docs" / "db-crossings.md"
        out.parent.mkdir(exist_ok=True)
        out.write_text("\n".join(L) + "\n")
        print(f"{out}: {len(rows)} foreign keys, {sum(cross.values())} crossings")
        P.engine.dispose()
    finally:
        shutil.rmtree(tmp, ignore_errors=True)


if __name__ == "__main__":
    main()
