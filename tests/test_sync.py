"""The sync with the partner app «ء-حماية شريك» and the integrated platform (platform 1.7.0, the contract of
docs/partners/vision.md §6ب): one ordered feed built on the audit log, given only for what the account may read, and
the copies of the integrated platform's records, changed only by the bridge."""
import unittest

import sqlalchemy as sa

from ehimaya import guard, links
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_platform import PG_ADMIN

A = "/api/m/partners."


class SyncTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "partners"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def make(self, model, **vals):
        r = self.c.post(f"{A}{model}", json=vals)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def feed(self, since=0, **kw):
        r = self.c.get("/api/sync/feed", params={"since": since, **kw})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def mine(self, res, model="partners.agency"):
        return [(x["op"], x["res_id"]) for x in res["changes"] if x["model"] == model]

    def test_the_feed_in_order_and_in_scope(self):
        self.as_("admin@pc.tn")
        start = self.feed(limit=2000)
        while start["more"]:
            start = self.feed(start["next"], limit=2000)
        cur = start["next"]
        self.as_("tunis@pc.tn")
        tunis = self.make("agency", name="الستاغ - إقليم تونس", kind="steg", phone="71 341 311")
        self.assertEqual(self.c.put(f"{A}agency/{tunis}", json={"phone": "71 341 312"}).status_code, 200)
        self.as_("ariana@pc.tn")
        ariana = self.make("agency", name="الصوناد - أريانة", kind="sonede", phone="71 700 700")
        # each room sees its own body, never the other's
        self.assertEqual(self.mine(self.feed(cur)), [("create", ariana)])
        self.as_("tunis@pc.tn")
        res = self.feed(cur)
        self.assertEqual(self.mine(res), [("create", tunis), ("write", tunis)])
        self.assertTrue(all(set(x) == {"seq", "at", "op", "addon", "model", "res_id"} for x in res["changes"]))
        # the cursor moves past what was filtered out, and nothing comes twice
        self.assertGreater(res["next"], cur)
        self.assertEqual(self.feed(res["next"])["changes"], [])
        # the administrator sees both; the accounts' lines are not in the feed
        self.as_("admin@pc.tn")
        self.assertEqual(self.mine(self.feed(cur)), [("create", tunis), ("write", tunis), ("create", ariana)])
        self.assertFalse([x for x in self.feed(0, limit=2000)["changes"] if x["op"] == "account"])
        self.c.post("/api/auth/logout")
        self.assertEqual(self.c.get("/api/sync/feed").status_code, 401)

    def test_a_copy_of_the_integrated_platform_changes_only_by_the_bridge(self):
        self.as_("admin@pc.tn")
        r = self.c.put("/api/sync/link/partners.agency/integrated/body-17",
                       json={"name": "الحماية المدنية - تونس", "kind": "other", "phone": "198"})
        self.assertEqual(r.status_code, 200, r.text)
        rid, created = r.json()["id"], r.json()["created"]
        self.assertTrue(created)
        again = self.c.put("/api/sync/link/partners.agency/integrated/body-17", json={"phone": "71 000 198"}).json()
        self.assertEqual(again, {"id": rid, "created": False})
        rec = self.c.get(f"{A}agency/{rid}").json()
        self.assertEqual((rec["phone"], rec["_link"]), ("71000198", {"source": "integrated", "ext_id": "body-17"}))
        # not from the screens or the API, not even for the administrator; a note stays possible
        self.assertEqual(self.c.put(f"{A}agency/{rid}", json={"phone": "1"}).status_code, 409)
        self.assertEqual(self.c.post(f"{A}agency/{rid}/do/archive", json={"reason": "x"}).status_code, 409)
        self.assertEqual(self.c.post(f"{A}agency/{rid}/timeline", json={"body": "ملاحظة محلية"}).status_code, 200)
        local = self.make("agency", name="جهة محلية", kind="other", phone="71 111 111")
        self.assertIsNone(self.c.get(f"{A}agency/{local}").json()["_link"])
        # the bridge's changes are in the audit log under its own name, and reach the feed
        lines = self.c.get(f"/api/audit?model=partners.agency&res_id={rid}").json()["lines"]
        self.assertEqual([(x["op"], x["login"]) for x in lines], [("write", "bridge@integrated"), ("create", "bridge@integrated")])
        self.assertIn(("write", rid), [(x["op"], x["res_id"]) for x in self.feed(0, limit=2000)["changes"]])
        self.assertEqual(self.c.put("/api/sync/link/partners.agency/elsewhere/1", json={"name": "x"}).status_code, 400)
        # for the administrator only, and no system's code reads the links
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.put("/api/sync/link/partners.agency/integrated/body-18", json={"name": "x"}).status_code, 403)
        self.assertFalse(guard.grants(self.P, "partners").can_read("ir_link"))
        with self.assertRaises(guard.IsolationError):
            with self.P.engine.begin() as c, guard.running(self.P, c, "partners"):
                c.execute(sa.select(self.P.ir_link)).fetchall()
        with self.P.engine.connect() as c:
            self.assertEqual(links.of(self.P, c, "partners.agency", rid)["ext_id"], "body-17")


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class SyncPgTest(SyncTest):
    KIND = "pg"
