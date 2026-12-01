"""Tests of the kernel: store, install order, integrity, updates without data loss, removal, access.

    .venv/bin/python -m pytest -q tests        (or: python -m unittest discover tests)
"""

import json
import os
import re
import shutil
import tempfile
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya import auth
from ehimaya.platform import Platform, PlatformError
from ehimaya.publish import publish
from ehimaya.store import Store, StoreError, keygen

ROOT = Path(__file__).resolve().parents[1]


PG_ADMIN = os.environ.get("EH_TEST_PG")  # e.g. postgresql+psycopg://ehtest:...@127.0.0.1/postgres


def new_database(kind: str):
    """None for SQLite (a file in the platform folder), or the URL of a new empty PostgreSQL database."""
    if kind == "sqlite":
        return None, lambda: None
    import uuid
    name = f"eh_{uuid.uuid4().hex[:10]}"
    admin = sa.create_engine(PG_ADMIN, isolation_level="AUTOCOMMIT")
    with admin.connect() as c:
        c.execute(sa.text(f'CREATE DATABASE "{name}"'))

    def drop():
        with admin.connect() as c:
            c.execute(sa.text(f'DROP DATABASE IF EXISTS "{name}" WITH (FORCE)'))
        admin.dispose()
    return str(sa.engine.make_url(PG_ADMIN).set(database=name).render_as_string(hide_password=False)), drop


def bump(addon_dir, version):
    import re
    m = addon_dir / "manifest.toml"
    m.write_text(re.sub(r'^version = ".*"$', f'version = "{version}"', m.read_text(), count=1, flags=re.M))


class World:
    """A publishing machine and a platform, in a temporary folder, on SQLite or PostgreSQL."""

    def __init__(self, kind: str = "sqlite"):
        self.db_url, self._drop = new_database(kind)
        self.tmp = Path(tempfile.mkdtemp())
        self.dev = self.tmp / "dev"
        shutil.copytree(ROOT / "addons_src", self.dev / "addons_src")
        keygen(self.dev / "keys")
        publish(self.dev)
        self.home = self.tmp / "platform"
        self.P = self.platform()

    def platform(self):
        return Platform(self.home, self.db_url, store=Store(str(self.dev / "store"), self.dev / "keys" / "store.pub"))

    def close(self):
        self.P.engine.dispose()
        self._drop()
        shutil.rmtree(self.tmp, ignore_errors=True)


class KernelTest(unittest.TestCase):
    KIND = "sqlite"

    def setUp(self):
        self.w = World(self.KIND)
        self.P = self.w.P

    def tearDown(self):
        self.w.close()

    def count(self, model):
        with self.P.engine.connect() as c:
            return c.execute(sa.select(sa.func.count()).select_from(self.P.tables[model])).scalar()

    def test_platform_comes_with_core_and_mother_panels(self):
        order = self.P.install(["admin", "settings"])
        self.assertEqual(order[0], "base")
        self.assertEqual(set(self.P.installed()), {"base", "admin", "settings"})
        self.assertEqual(self.count("base.governorate"), 24)
        for k in ("base", "admin", "settings"):
            with self.assertRaises(PlatformError):
                self.P.uninstall(k, "t")

    def test_dependencies_are_installed_first_and_protect_removal(self):
        self.assertEqual(self.P.plan(["par"]), ["base", "hr", "par"])
        self.P.install(["par"])
        self.assertIn("hr", self.P.installed())
        with self.assertRaisesRegex(PlatformError, "par"):
            self.P.uninstall("hr", "t")
        res = self.P.uninstall("par", "t")
        self.assertTrue(all(a.startswith("_archived_par_") for a in res["archived"]))
        tables = sa.inspect(self.P.engine).get_table_names()
        self.assertNotIn("par_roll_call", tables)
        self.assertTrue(any(t.startswith("_archived_par_roll_call_") for t in tables))
        self.P.uninstall("hr", "t")
        self.P.install(["par"])  # installs again, with empty new tables; the archive stays
        self.assertEqual(self.count("par.roll_call"), 0)

    def test_foreign_keys_are_enforced_by_the_database(self):
        self.P.install(["reports"])
        with self.assertRaises(sa.exc.IntegrityError):
            with self.P.engine.begin() as c:
                c.execute(sa.insert(self.P.tables["reports.intervention"]).values(report_id=999))

    def test_independence_contract(self):
        bad = self.w.dev / "addons_src" / "fleet"
        (bad / "models.py").write_text((bad / "models.py").read_text() + '\n\nclass Driver(Model):\n'
                                       '    _name = "fleet.driver"\n    agent_id = Many2one("hr.agent", "العون")\n')
        bump(bad, "8.0.1")
        publish(self.w.dev)
        self.P.install(["hr"])
        with self.assertRaisesRegex(PlatformError, "not in the depends of fleet"):
            self.P.install(["fleet"])
        self.assertNotIn("fleet", self.P.installed())

    def test_update_needs_approval_keeps_data_and_rolls_back(self):
        self.P.install(["fleet"])
        self.installed_first = self.P.installed()["fleet"]
        with self.P.engine.begin() as c:
            c.execute(sa.insert(self.P.tables["fleet.vehicle"]).values(plate="123 تونس 4567", km=1000))
        src = self.w.dev / "addons_src" / "fleet"
        bump(src, "9.0.0")
        (src / "models.py").write_text((src / "models.py").read_text().replace(
            '    km = Integer("العداد كم")', '    km = Integer("العداد كم")\n    seats = Integer("المقاعد")'))
        (src / "CHANGES.toml").write_text('["9.0.0"]\nar = "حقل عدد المقاعد"\n')
        publish(self.w.dev)
        view = {s["key"]: s for s in self.P.store_view()}
        self.assertTrue(view["fleet"]["update"])
        self.assertEqual(view["fleet"]["notes"]["ar"], "حقل عدد المقاعد")
        with self.assertRaisesRegex(PlatformError, "approved"):
            self.P.update("fleet", "t")
        self.P.approve("fleet", "9.0.0", "Yamen")
        res = self.P.update("fleet", "t")
        self.assertIn("fleet_vehicle.seats", res["added"])
        self.assertTrue(Path(res["backup"]).exists())
        with self.P.engine.connect() as c:
            row = c.execute(sa.select(self.P.tables["fleet.vehicle"])).one()
        self.assertEqual((row.plate, row.km, row.seats), ("123 تونس 4567", 1000, None))
        self.P.rollback("fleet", "t")
        self.assertEqual(self.P.installed()["fleet"], self.installed_first)
        self.assertEqual(self.count("fleet.vehicle"), 1)
        P2 = self.w.platform()  # a restart loads the installed code again
        self.assertEqual(P2.installed()["fleet"], self.installed_first)
        P2.engine.dispose()

    def test_tampered_store_is_refused(self):
        cat = self.w.dev / "store" / "catalogue.json"
        doc = json.loads(cat.read_text())
        doc["addons"][0]["version"] = "9.9.9"
        cat.write_text(json.dumps(doc))
        with self.assertRaisesRegex(StoreError, "signature"):
            self.P.catalogue()

    def test_tampered_package_is_refused(self):
        pkg = sorted((self.w.dev / "store" / "packages").glob("fleet-*.zip"))[-1]
        pkg.write_bytes(pkg.read_bytes() + b"x")
        with self.assertRaisesRegex(StoreError, "SHA-256"):
            self.P.install(["fleet"])

    def test_older_catalogue_is_refused(self):
        old = (self.w.dev / "store" / "catalogue.json").read_text(), (self.w.dev / "store" / "catalogue.sig").read_text()
        publish(self.w.dev)
        self.P.catalogue()
        (self.w.dev / "store" / "catalogue.json").write_text(old[0])
        (self.w.dev / "store" / "catalogue.sig").write_text(old[1])
        with self.assertRaisesRegex(StoreError, "older catalogue"):
            self.P.catalogue()

    def test_full_suite(self):
        keys = [a["key"] for a in self.P.catalogue()["addons"]]
        self.P.install(keys)
        self.assertEqual(len(self.P.installed()), 24)  # 21 systems and the 3 bridges between them

    def test_bridges_come_and_go_with_their_two_systems(self):
        self.P.install(["reports"])
        self.assertNotIn("reports_fleet", self.P.installed())
        order = self.P.install(["fleet"])
        self.assertEqual(order[-1], "reports_fleet")
        with self.P.engine.begin() as c:
            rid = c.execute(sa.insert(self.P.tables["reports.report"]).values(ref="B-1", kind="fire")).inserted_primary_key[0]
            iid = c.execute(sa.insert(self.P.tables["reports.intervention"]).values(report_id=rid)).inserted_primary_key[0]
            vid = c.execute(sa.insert(self.P.tables["fleet.vehicle"]).values(plate="1 تونس 1")).inserted_primary_key[0]
            c.execute(sa.insert(self.P.tables["reports_fleet.engagement"]).values(intervention_id=iid, vehicle_id=vid))
        self.P.uninstall("fleet", "t")  # the bridge is archived first, then the fleet
        inst = self.P.installed()
        self.assertNotIn("reports_fleet", inst)
        self.assertIn("reports", inst)
        tables = sa.inspect(self.P.engine).get_table_names()
        self.assertTrue(any(t.startswith("_archived_reports_fleet_engagement_") for t in tables))
        self.assertEqual(self.count("reports.report"), 1)

    def test_reveal_needs_the_chosen_systems(self):
        self.P.install(["admin", "settings"])
        self.assertFalse(self.P.reveal(["fleet"], "t")["ok"])
        self.P.install(["fleet"])
        self.assertTrue(self.P.reveal(["fleet"], "t")["ok"])


@unittest.skipUnless(PG_ADMIN, "set EH_TEST_PG to run the same tests on PostgreSQL")
class KernelTestPostgres(KernelTest):
    KIND = "pg"


class AccessTest(unittest.TestCase):
    """The web API: first administrator, password then code, granted systems only."""

    def setUp(self):
        self.w = World()
        os.environ.update(EH_HOME=str(self.w.home), EH_STORE=str(self.w.dev / "store"),
                          EH_STORE_PUBKEY=str(self.w.dev / "keys" / "store.pub"), EH_DEV="1")
        import importlib

        from fastapi.testclient import TestClient

        import ehimaya.server as srv
        self.srv = importlib.reload(srv)
        self.c = TestClient(self.srv.app)
        self.c.headers["X-EH"] = "1"

    def tearDown(self):
        self.srv.P.engine.dispose()
        self.w.close()

    def sign_in(self, login, pw):
        r = self.c.post("/api/auth/login", json={"login": login, "password": pw}).json()
        self.assertIn("challenge", r)
        bad = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": "000000" if r["dev_code"] != "000000" else "111111"})
        self.assertEqual(bad.status_code, 400)
        ok = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
        self.assertEqual(ok.status_code, 200)

    def test_flow(self):
        self.assertTrue(self.c.get("/api/session").json()["setup"])
        self.assertEqual(self.c.post("/api/setup", json={"name": "مدير", "login": "admin@pc.tn", "password": "short"}).status_code, 400)
        self.c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "phone": "+21698000000",
                                        "password": "Himaya-2026-ok", "channel": "phone"})
        self.assertEqual(self.c.post("/api/auth/login", json={"login": "admin@pc.tn", "password": "wrong"}).status_code, 400)
        self.assertEqual(self.c.get("/api/apps").status_code, 401)
        self.sign_in("admin@pc.tn", "Himaya-2026-ok")
        outbox = (self.w.home / "var" / "outbox.log").read_text()
        self.assertRegex(outbox, r"\[SIM\] to \+21698000000: رمز النفاذ")
        self.assertEqual({a["key"] for a in self.c.get("/api/apps").json()}, {"admin", "settings"})
        self.assertEqual(self.c.post("/api/store/install", json={"keys": ["fleet"]}).status_code, 200)
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "1 تونس 1", "state": "ready"}).status_code, 200)
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "x", "state": "flying"}).status_code, 400)
        recs = self.c.get("/api/m/fleet.vehicle").json()
        self.assertEqual(recs["total"], 1)
        # a user granted fleet only, before and after the reveal
        self.c.post("/api/users", json={"name": "عون", "login": "agent@pc.tn", "password": "Agent-2026-ok", "apps": ["fleet"]})
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", headers={"X-EH": ""}, json={"plate": "y"}).status_code, 403)
        self.c.post("/api/auth/logout")
        self.sign_in("agent@pc.tn", "Agent-2026-ok")
        self.assertEqual(self.c.get("/api/apps").json(), [])
        self.assertEqual(self.c.get("/api/m/fleet.vehicle").status_code, 403)
        self.assertEqual(self.c.get("/api/store").status_code, 403)
        self.c.post("/api/auth/logout")
        self.sign_in("admin@pc.tn", "Himaya-2026-ok")
        self.assertTrue(self.c.post("/api/admin/reveal", json={}).json()["ok"])
        self.c.post("/api/auth/logout")
        self.sign_in("agent@pc.tn", "Agent-2026-ok")
        self.assertEqual([a["key"] for a in self.c.get("/api/apps").json()], ["fleet"])
        self.assertEqual(self.c.get("/api/m/fleet.vehicle").json()["total"], 1)
        self.assertEqual(self.c.get("/api/m/settings.parameter").status_code, 403)


if __name__ == "__main__":
    unittest.main()
