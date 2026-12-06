"""The audit log of the changes (platform 1.6.0): every creation, change and deletion with its values before and
after, the encrypted fields masked, written as the kernel even inside a system's code, in the same transaction, and
held by a keyed chain that shows a line changed or removed."""
import datetime as dt
import json
import os
import unittest

import sqlalchemy as sa

from ehimaya import audit, guard
from ehimaya.env import Env
from tests.test_platform import PG_ADMIN, World

PW = "Himaya-2026-ok"


class AuditTest(unittest.TestCase):
    KIND = "sqlite"

    @classmethod
    def setUpClass(cls):
        cls.w = World(cls.KIND)
        cls.P = cls.w.P
        cls.P.install(["citizens"])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def volunteer(self, c, user=None, **vals):
        env = Env(self.P, c, user)
        gov = env.search("base.governorate", limit=1)[0]["id"]
        return env, env.create("citizens.volunteer", {"name": "سامي", "phone": "22123456", "governorate_id": gov,
                                                      "skills": "first_aid", "period_from": dt.date.today(), **vals})

    def lines(self, **kw):
        return audit.search(self.P, **kw)["lines"]

    def test_create_write_delete_with_before_and_after(self):
        from types import SimpleNamespace
        who = SimpleNamespace(id=7, login="tunis@pc.tn", name="غرفة تونس", is_admin=False, room="TN-11", apps="[]")
        token = audit.ip_var.set("10.1.2.3")
        try:
            with self.P.engine.begin() as c:
                env, rec = self.volunteer(c, who)
                env.write("citizens.volunteer", rec["id"], {"name": "سامي بن علي", "phone": "98000000"})
                env.write("citizens.volunteer", rec["id"], {"name": "سامي بن علي"})  # nothing changes: no line
                env.unlink("citizens.volunteer", rec["id"])
        finally:
            audit.ip_var.reset(token)
        mine = self.lines(model="citizens.volunteer", res_id=rec["id"])
        self.assertEqual([x["op"] for x in mine], ["delete", "write", "create"])
        create, write, delete = mine[2], mine[1], mine[0]
        self.assertEqual((create["login"], create["user_id"], create["ip"], create["addon"]), ("tunis@pc.tn", 7, "10.1.2.3", "citizens"))
        self.assertEqual(create["changes"]["name"], [None, "سامي"])
        self.assertEqual(write["changes"], {"name": ["سامي", "سامي بن علي"], "phone": ["•••", "•••"]})
        self.assertEqual(delete["changes"]["name"], ["سامي بن علي", None])
        # the encrypted values never reach the log
        with self.P.engine.connect() as c:
            raw = " ".join(r.changes for r in c.execute(sa.select(self.P.ir_audit.c.changes)))
        for secret in ("22123456", "98000000"):
            self.assertNotIn(secret, raw)

    def test_a_change_undone_is_not_in_the_log(self):
        n = audit.verify(self.P)["lines"]
        with self.assertRaises(RuntimeError):
            with self.P.engine.begin() as c:
                self.volunteer(c, name="يُلغى")
                raise RuntimeError("undo")
        self.assertEqual(audit.verify(self.P)["lines"], n)
        self.assertFalse([x for x in self.lines(model="citizens.volunteer") if x["changes"].get("name") == [None, "يُلغى"]])

    def test_written_as_the_kernel_inside_a_systems_code_which_cannot_read_it(self):
        with self.P.engine.begin() as c, guard.running(self.P, c, "citizens"):
            _, rec = self.volunteer(c, name="من داخل النظام")
            self.assertEqual(guard.current(c), "citizens")  # back to the system after the kernel wrote its line
        self.assertTrue(self.lines(model="citizens.volunteer", res_id=rec["id"]))
        self.assertFalse(guard.grants(self.P, "citizens").can_read("ir_audit"))
        self.assertFalse(guard.grants(self.P, "citizens").can_insert("ir_audit"))
        with self.assertRaises(guard.IsolationError):
            with self.P.engine.begin() as c, guard.running(self.P, c, "citizens"):
                c.execute(sa.select(self.P.ir_audit)).fetchall()
        with self.assertRaises(guard.IsolationError):
            with self.P.engine.begin() as c, guard.running(self.P, c, "citizens"):
                c.execute(sa.delete(self.P.ir_audit))

    def test_the_chain_shows_a_line_changed_or_removed(self):
        with self.P.engine.begin() as c:
            env, rec = self.volunteer(c, name="سلسلة")
            for i in range(3):
                env.write("citizens.volunteer", rec["id"], {"name": f"سلسلة {i}"})
        ok = audit.verify(self.P)
        self.assertTrue(ok["ok"], ok)
        mine = self.lines(model="citizens.volunteer", res_id=rec["id"])[::-1]
        first = next(i for i, x in enumerate(mine) if x["changes"].get("name", [None, None])[1] == "سلسلة 0")
        ids = [x["id"] for x in mine[first - 1:]]  # the line before, the three changes of the name
        t = self.P.ir_audit
        with self.P.engine.begin() as c:
            old = c.execute(sa.select(t.c.changes).where(t.c.id == ids[1])).scalar()
            c.execute(sa.update(t).where(t.c.id == ids[1]).values(changes=old.replace("سلسلة 0", "اسم آخر")))
        bad = audit.verify(self.P)
        self.assertEqual((bad["ok"], bad["broken_at"]), (False, ids[1]))
        with self.P.engine.begin() as c:
            c.execute(sa.update(t).where(t.c.id == ids[1]).values(changes=old))
        self.assertTrue(audit.verify(self.P)["ok"])
        with self.P.engine.begin() as c:  # a line removed: the next one no longer follows
            row = dict(c.execute(sa.select(t).where(t.c.id == ids[2])).first()._mapping)
            c.execute(sa.delete(t).where(t.c.id == ids[2]))
        bad = audit.verify(self.P)
        self.assertEqual((bad["ok"], bad["broken_at"]), (False, ids[3]))
        with self.P.engine.begin() as c:
            c.execute(sa.insert(t).values(**row))
        self.assertTrue(audit.verify(self.P)["ok"])


class AuditApiTest(unittest.TestCase):
    KIND = "sqlite"

    def setUp(self):
        self.w = World(self.KIND)
        os.environ.update(EH_HOME=str(self.w.home), EH_STORE=str(self.w.dev / "store"),
                          EH_STORE_PUBKEY=str(self.w.dev / "keys" / "store.pub"), EH_DEV="1")
        if self.w.db_url:
            os.environ["EH_DATABASE_URL"] = self.w.db_url
        import importlib

        from fastapi.testclient import TestClient

        import ehimaya.server as srv
        self.srv = importlib.reload(srv)
        self.P = self.srv.P
        self.c = TestClient(self.srv.app)
        self.c.headers["X-EH"] = "1"
        self.c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "password": PW})

    def tearDown(self):
        self.P.engine.dispose()
        self.w.close()
        os.environ.pop("EH_DATABASE_URL", None)

    def sign_in(self, login, pw=PW):
        self.c.post("/api/auth/logout")
        r = self.c.post("/api/auth/login", json={"login": login, "password": pw}).json()
        self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]}).status_code, 200)

    def test_accounts_and_records_through_the_api(self):
        self.sign_in("admin@pc.tn")
        uid = self.c.post("/api/users", json={"name": "غرفة", "login": "room@pc.tn", "password": "Room-2026-okay",
                                              "phone": "71000111", "apps": ["base"]}).json()["id"]
        self.assertEqual(self.c.put(f"/api/users/{uid}", json={"name": "غرفة تونس", "phone": "71999999"}).status_code, 200)
        self.c.put("/api/security", json={"max_failures": 7})
        gov = self.c.get("/api/m/base.governorate?limit=1").json()
        gid = gov["records"][0]["id"]
        r = self.c.put(f"/api/m/base.governorate/{gid}", json={"seat": "تونس الكبرى"})
        self.assertEqual(r.status_code, 200, r.text)
        res = self.c.get("/api/audit?op=account").json()
        acc = {(x["model"], x["res_id"]): x for x in res["lines"][::-1]}
        self.assertEqual(acc[("ir_user", uid)]["changes"]["name"], ["غرفة", "غرفة تونس"])
        self.assertEqual(acc[("ir_user", uid)]["changes"]["phone"], ["•••", "•••"])
        self.assertEqual(acc[("auth.policy", None)]["changes"]["max_failures"], [5, 7])
        self.assertTrue(all(x["login"] == "admin@pc.tn" and x["ip"] == "testclient" for x in res["lines"]
                            if x["model"] != "ir_user" or x["res_id"] != 1))
        line = self.c.get(f"/api/audit?model=base.governorate&res_id={gid}").json()["lines"][0]
        self.assertEqual((line["op"], line["changes"]["seat"][1]), ("write", "تونس الكبرى"))
        csv = self.c.get("/api/audit/export.csv?model=base.governorate")
        self.assertIn("تونس الكبرى", csv.text)
        self.assertTrue(self.c.get("/api/audit/verify").json()["ok"])
        self.assertEqual(self.c.get("/api/audit?since=yesterday").status_code, 400)
        raw = json.dumps(self.c.get("/api/audit?limit=5000").json(), ensure_ascii=False)
        for secret in ("71000111", "71999999", "Room-2026-okay"):
            self.assertNotIn(secret, raw)
        # for the administrator only
        self.sign_in("room@pc.tn", "Room-2026-okay")
        for path in ("/api/audit", "/api/audit/verify", "/api/audit/export.csv"):
            self.assertEqual(self.c.get(path).status_code, 403, path)


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class AuditPgTest(AuditTest):
    KIND = "pg"


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class AuditApiPgTest(AuditApiTest):
    KIND = "pg"
