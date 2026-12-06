"""The isolation of the systems in the database (ehimaya.guard) and the code check before loading (ehimaya.codecheck).

A system's code sees only its own tables, the reference tables of the core, the tables of the systems it depends on,
and what it declares under [access]. The environment refuses the rest with a clear message, and the database refuses
it too when the code builds its own queries: a role per system on PostgreSQL, an authorizer on SQLite.
"""
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya import codecheck, guard
from ehimaya.env import Env
from ehimaya.platform import PlatformError
from ehimaya.publish import publish
from tests.test_platform import PG_ADMIN, World

ROOT = Path(__file__).resolve().parents[1]


class IsolationTest(unittest.TestCase):
    KIND = "sqlite"

    @classmethod
    def setUpClass(cls):
        cls.w = World(cls.KIND)
        cls.P = cls.w.P
        cls.P.install(["citizens", "fleet", "alerts"])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def denied(self, fn):
        with self.assertRaises(guard.IsolationError) as e:
            fn()
        self.assertEqual(e.exception.status, 403)
        return str(e.exception)

    def test_mode(self):
        self.assertEqual(guard.mode(self.P), "authorizer" if self.KIND == "sqlite" else "roles")

    def test_what_each_system_may_touch(self):
        g = guard.grants(self.P, "citizens")
        t = lambda m: self.P.tables[m].name  # noqa: E731
        self.assertIn(t("citizens.volunteer"), g.own)
        self.assertTrue(g.can_read(t("opscentres.incident")))  # a system it depends on
        self.assertTrue(g.can_read(t("base.governorate")))  # the reference tables of the core
        self.assertFalse(g.can_read(t("fleet.vehicle")))  # neither its own nor declared
        self.assertFalse(g.can_write(t("opscentres.incident")))  # reading a dependency is not changing it
        self.assertTrue(g.can_read("ir_user", "login"))
        self.assertFalse(g.can_read("ir_user", "password"))
        self.assertFalse(g.can_read("ir_user", "phone"))
        self.assertFalse(g.can_read("ir_session"))
        self.assertTrue(g.can_insert("ir_message"))
        self.assertFalse(g.can_write("ir_message"))
        # a declared read: the alerts reach the citizens, without depending on that system
        self.assertTrue(guard.grants(self.P, "alerts").can_read(t("citizens.volunteer")))
        self.assertFalse(guard.grants(self.P, "alerts").can_write(t("citizens.volunteer")))
        # a declared write: the bridge between the operations rooms and the fleet
        self.assertTrue(guard.grants(self.P, "opscentres_fleet").can_write(t("fleet.vehicle")))
        # the systems of the platform: the review of the accounts reads and closes them
        self.assertTrue(guard.grants(self.P, "admin").can_read("ir_user", "phone"))
        self.assertTrue(guard.grants(self.P, "admin").can_write("ir_session"))
        rows = {r["addon"]: r for r in guard.report(self.P)}
        self.assertIn(t("citizens.volunteer"), rows["alerts"]["read"])

    def test_the_environment_refuses(self):
        with self.P.engine.begin() as c, guard.running(self.P, c, "citizens"):
            env = Env(self.P, c)
            env.table("opscentres.incident")
            msg = self.denied(lambda: env.table("fleet.vehicle"))
            self.assertIn("citizens", msg)
            self.assertIn("fleet.vehicle", msg)
            gov = env.search("base.governorate", limit=1)[0]
            self.denied(lambda: env.write("base.governorate", gov["id"], {"name_ar": "x"}))
            self.denied(lambda: env.create("fleet.vehicle", {}))
            self.denied(lambda: env.post("fleet.vehicle", 1, "note", "x"))

    def test_the_database_refuses_its_own_queries(self):
        """Code that builds its queries itself, past the environment, meets the database's refusal."""
        P = self.P
        cases = [
            sa.select(P.tables["fleet.vehicle"]),
            sa.update(P.tables["base.governorate"]).values(code="x"),
            sa.delete(P.tables["opscentres.incident"]),
            sa.select(P.ir_user.c.password),
            sa.select(P.ir_user.c.phone),
            sa.select(P.ir_session),
            sa.delete(P.ir_message),
            sa.update(P.ir_setting).values(value="1"),
        ]
        for stmt in cases:
            with self.subTest(stmt=str(stmt)[:60]):
                with P.engine.begin() as c, guard.running(P, c, "citizens"):
                    self.denied(lambda: c.execute(stmt).fetchall() if stmt.is_select else c.execute(stmt))
        with P.engine.begin() as c:
            with guard.running(P, c, "citizens"):
                c.execute(sa.select(P.ir_user.c.login, P.ir_user.c.name)).fetchall()
                c.execute(sa.select(P.tables["opscentres.incident"])).fetchall()
                c.execute(sa.select(P.tables["citizens.volunteer"])).fetchall()
                c.execute(sa.insert(P.ir_message).values(res_model="citizens.volunteer", res_id=1, kind="note"))
            # once the system's code returns, the kernel reads everything again
            c.execute(sa.select(P.tables["fleet.vehicle"])).fetchall()
            c.execute(sa.select(P.ir_user.c.password)).fetchall()

    def test_nested_systems_and_the_way_back(self):
        P = self.P
        # (a refusal ends the transaction on PostgreSQL, like any error: each refusal in its own transaction)
        with P.engine.begin() as c, guard.running(P, c, "citizens"):
            with guard.running(P, c, "fleet"):  # a listener or a hook of another system runs as that system
                c.execute(sa.select(P.tables["fleet.vehicle"])).fetchall()
            self.assertEqual(guard.current(c), "citizens")
            self.denied(lambda: c.execute(sa.select(P.tables["fleet.vehicle"])).fetchall())
        with P.engine.begin() as c, guard.running(P, c, "citizens"):
            with guard.running(P, c, "fleet"):
                self.denied(lambda: c.execute(sa.select(P.tables["citizens.volunteer"])).fetchall())
        with P.engine.connect() as c:
            self.assertIsNone(guard.current(c))

    def test_a_refusal_is_recorded(self):
        P = self.P
        with self.assertRaises(guard.IsolationError):
            with P.engine.begin() as c, guard.running(P, c, "citizens"):
                c.execute(sa.select(P.tables["fleet.vehicle"])).fetchall()
        with P.engine.connect() as c:
            rows = c.execute(sa.select(P.ir_history).where(P.ir_history.c.action == "isolation_denied")).fetchall()
        self.assertTrue(any(r.addon == "citizens" and "fleet_vehicle" in r.detail for r in rows))

    def test_periodic_jobs_and_buttons_run_as_their_system(self):
        res = self.P.run_crons(force=True)
        self.assertTrue(res)
        self.assertFalse([k for k, v in res.items() if isinstance(v, dict) and "error" in v], res)


class IsolationContractTest(unittest.TestCase):
    def test_declarations(self):
        w = World("sqlite")
        try:
            P = w.P
            P.install(["fleet"])
            P.manifests["fleet"]["access"] = {"kernel_write": ["ir_user"], "write": ["Bad Name"], "rite": []}
            errors = guard.access_errors(P, "fleet")
            self.assertEqual(len(errors), 3, errors)
            P.manifests["admin"] = {**P.manifests.get("admin", {}), "access": {"kernel_read": ["ir_cron"]}}
            self.assertEqual(len(guard.access_errors(P, "admin")), 1)
        finally:
            w.close()


class CodeCheckTest(unittest.TestCase):
    BAD = '''import os
import sqlalchemy as sa
from sqlalchemy import text
def f(env, name):
    env.c.execute(sa.text("RESET ROLE"))
    env.P.engine.connect()
    env.c.connection.dbapi_connection.set_authorizer(None)
    eval("1"); open("/etc/passwd")
    getattr(env, name); env.__class__.__init__.__globals__
    env.P.modules["fleet"]
'''

    def test_refusals(self):
        out = "\n".join(codecheck.check_source(self.BAD, "x.py", "mine"))
        for word in ("module os", "sqlalchemy.text", "sa.text", "SQL that changes the role", ".engine", ".connection",
                     ".dbapi_connection", ".set_authorizer", "eval", "open", "getattr only", ".__class__",
                     ".__globals__", ".modules"):
            self.assertIn(word, out)

    def test_what_stays_allowed(self):
        ok = '''import sqlalchemy as sa
from ehimaya.env import UserError
def f(env, rec, text=None):
    t = env.table("fleet.vehicle")
    rows = env.c.execute(sa.select(t.c.id, t.c.text).where(t.c.id == rec["id"])).fetchall()
    text = (text or "").split(",")
    mod = env.P.modules["mine"]
    return getattr(env, "_again", None), getattr(rec, f"to_{text}"), rows
'''
        self.assertEqual(codecheck.check_source(ok, "x.py", "mine"), [])

    def test_every_system_of_the_store_passes(self):
        for p in sorted((ROOT / "addons_src").iterdir()):
            if (p / "manifest.toml").exists():
                with self.subTest(addon=p.name):
                    self.assertEqual(codecheck.check_addon(p, p.name), [])

    def test_the_store_and_the_platform_refuse_it(self):
        w = World("sqlite")
        try:
            f = w.dev / "addons_src" / "fleet" / "models.py"
            f.write_text(f.read_text() + "\n\ndef _x(env):\n    return env.P.engine\n")
            with self.assertRaises(SystemExit) as e:
                publish(w.dev)
            self.assertIn("code check", str(e.exception))
            # a package that reached the platform folder anyway is not loaded
            dst = w.P.addons_dir / "fleet"
            shutil.copytree(w.dev / "addons_src" / "fleet", dst)
            with self.assertRaises(PlatformError):
                w.P._load("fleet")
        finally:
            w.close()


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class IsolationPgTest(IsolationTest):
    KIND = "pg"

    def test_roles(self):
        with self.P.engine.connect() as c:
            roles = {r[0] for r in c.execute(sa.text("SELECT rolname FROM pg_roles WHERE rolname LIKE 'ehs\\_%'"))}
        self.assertTrue({"ehs_citizens", "ehs_alerts", "ehs_fleet", "ehs_base"} <= roles)
