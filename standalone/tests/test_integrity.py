"""Integrity of the database, system by system and across systems (Yamen, 2026-12-02: "every test of the database
and every crossing").

For SQLite and, with EH_TEST_PG set, PostgreSQL:
1. every system installs alone on an empty platform, with exactly the systems it depends on, and its tables exist;
2. the full suite installs (21 systems and 5 bridges) and every reference field is a real foreign key in the database,
   pointing to the table of the declared model, inside the system or towards a system it depends on;
3. every reference refuses a record that does not exist (the database answers, not the code);
4. every reference does what it says when the record it points to is deleted (CASCADE or SET NULL);
5. every system can be removed in turn, its data archived, then the full suite installed again on the same database;
6. a crossing matrix of the whole suite is written to docs/ (tools/db_report.py) and must hold no undeclared crossing.
"""

import datetime as dt
import re
import unittest

import sqlalchemy as sa

from ehimaya.orm import Many2one
from tests.test_platform import PG_ADMIN, World

BRIDGES = {"reports_fleet", "reports_hr", "fleet_hr", "opscentres_fleet", "opscentres_hr"}


def dummy(f):
    return {"char": "T-1", "text": "نص", "integer": 1, "float": 1.5, "boolean": True, "date": dt.date(2026, 12, 2),
            "datetime": dt.datetime(2026, 12, 2, 10, 0), "selection": getattr(f, "options", [[None]])[0][0]}.get(f.kind)


def make_record(P, c, model, **over):
    """A minimal valid record of ``model``, with the records it requires made first."""
    vals = {}
    for f in P.models[model]._fields.values():
        if f.name in over:
            continue
        if isinstance(f, Many2one):
            if f.required:
                vals[f.name] = make_record(P, c, f.comodel)
        elif f.required:
            vals[f.name] = dummy(f)
    vals.update(over)
    return c.execute(sa.insert(P.tables[model]).values(**vals)).inserted_primary_key[0]


class Integrity(unittest.TestCase):
    KIND = "sqlite"

    def world(self):
        w = World(self.KIND)
        self.addCleanup(w.close)
        return w

    def test_1_each_system_alone(self):
        probe = self.world()
        cat = probe.P.catalogue()
        for a in cat["addons"]:
            if a["key"] in BRIDGES:
                continue
            with self.subTest(system=a["key"]):
                w = self.world()
                w.P.install([a["key"]])
                inst = set(w.P.installed())
                need = w.P.closure(a["key"]) | {a["key"]}
                self.assertEqual(inst - BRIDGES, need)
                for b in inst & BRIDGES:  # a bridge comes only when its two systems are there
                    self.assertTrue(set(w.P.manifests[b]["depends"]) <= need, b)
                tables = set(sa.inspect(w.P.engine).get_table_names())
                for m, ad in w.P.model_addon.items():
                    if ad == a["key"]:
                        self.assertIn(w.P.tables[m].name, tables)
                w.close()

    def full(self):
        w = self.world()
        w.P.install([a["key"] for a in w.P.catalogue()["addons"]])
        return w, w.P

    def test_2_every_reference_is_a_declared_foreign_key(self):
        w, P = self.full()
        self.assertEqual(len(P.installed()), 26)
        insp = sa.inspect(P.engine)
        checked = 0
        for model, cls in P.models.items():
            fks = {tuple(fk["constrained_columns"]): fk for fk in insp.get_foreign_keys(P.tables[model].name)}
            for f in cls._fields.values():
                if not isinstance(f, Many2one):
                    continue
                with self.subTest(field=f"{model}.{f.name}"):
                    fk = fks.get((f.name,))
                    self.assertIsNotNone(fk, "no foreign key in the database")
                    self.assertEqual(fk["referred_table"], P.tables[f.comodel].name)
                    self.assertEqual(fk["referred_columns"], ["id"])
                    owner, target = P.model_addon[model], P.model_addon[f.comodel]
                    self.assertIn(target, P.closure(owner), f"{owner} -> {target} is not declared")
                    checked += 1
        self.assertGreaterEqual(checked, 40)

    def test_3_every_reference_refuses_a_missing_record(self):
        w, P = self.full()
        for model, cls in P.models.items():
            for f in [f for f in cls._fields.values() if isinstance(f, Many2one)]:
                with self.subTest(field=f"{model}.{f.name}"):
                    with self.assertRaises(sa.exc.IntegrityError):
                        with P.engine.begin() as c:
                            make_record(P, c, model, **{f.name: 987654})

    def test_4_every_reference_follows_its_ondelete_rule(self):
        w, P = self.full()
        for model, cls in P.models.items():
            for f in [f for f in cls._fields.values() if isinstance(f, Many2one)]:
                with self.subTest(field=f"{model}.{f.name}", rule=f.ondelete):
                    with P.engine.begin() as c:
                        parent = make_record(P, c, f.comodel)
                        child = make_record(P, c, model, **{f.name: parent})
                    pt, ct = P.tables[f.comodel], P.tables[model]
                    if f.ondelete == "RESTRICT":  # a reference record in use cannot be deleted
                        with self.assertRaises(sa.exc.IntegrityError):
                            with P.engine.begin() as c:
                                c.execute(sa.delete(pt).where(pt.c.id == parent))
                        continue
                    with P.engine.begin() as c:
                        c.execute(sa.delete(pt).where(pt.c.id == parent))
                    with P.engine.connect() as c:
                        row = c.execute(sa.select(ct).where(ct.c.id == child)).first()
                    if f.ondelete == "CASCADE":
                        self.assertIsNone(row)
                    else:
                        self.assertIsNotNone(row)
                        self.assertIsNone(row._mapping[f.name])

    def test_5_remove_everything_then_install_again(self):
        w, P = self.full()
        counts = {}
        with P.engine.begin() as c:
            for model in P.models:
                make_record(P, c, model)
        with P.engine.connect() as c:
            for model, t in P.tables.items():
                counts[t.name] = c.execute(sa.select(sa.func.count()).select_from(t)).scalar()
        order = []
        while removable := [k for k in P.installed() if k not in ("base", "admin", "settings") and not P.dependents(k)]:
            k = sorted(removable)[0]
            P.uninstall(k, "test")
            order.append(k)
        self.assertEqual(set(P.installed()), {"base", "admin", "settings"})
        tables = sa.inspect(P.engine).get_table_names()
        with P.engine.connect() as c:
            for name, n in counts.items():
                if name.startswith(("base_", "admin_", "settings_")):
                    continue
                arch = [t for t in tables if re.fullmatch(rf"_archived_{name}_\d{{14}}", t)]
                self.assertEqual(len(arch), 1, name)
                self.assertEqual(c.execute(sa.text(f'SELECT count(*) FROM "{arch[0]}"')).scalar(), n, name)
        P.install([a["key"] for a in P.catalogue()["addons"]])
        self.assertEqual(len(P.installed()), 26)
        with P.engine.begin() as c:
            for model in P.models:
                make_record(P, c, model)


@unittest.skipUnless(PG_ADMIN, "set EH_TEST_PG to run the same tests on PostgreSQL")
class IntegrityPostgres(Integrity):
    KIND = "pg"


if __name__ == "__main__":
    unittest.main()
