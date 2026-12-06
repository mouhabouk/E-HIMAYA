"""Exceptional access (platform 1.8.0): the administrator gives an account systems (and a room) for a few hours with
a written reason; it opens them at once, ends by itself or when revoked, and every step is in the audit log."""
import datetime as dt
import unittest

import sqlalchemy as sa

from ehimaya import guard
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_platform import PG_ADMIN


class GrantTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "partners"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def uid(self, login):
        return self.raw(f"SELECT id FROM ir_user WHERE login = '{login}'")[0][0]

    def give(self, **b):
        return self.c.post("/api/security/grants", json=b)

    def test_given_used_ended_and_audited(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/users", json={"name": "غرفة", "login": "room@pc.tn", "password": "Room-2026-okay",
                                                         "apps": ["opscentres"], "room": "TN-11"}).status_code, 200)
        uid = self.uid("room@pc.tn")
        # refused: no reason, too long, unknown system or room, the administrator
        for bad in ({"apps": ["partners"], "hours": 4, "reason": "قصير"},
                    {"apps": ["partners"], "hours": 100, "reason": "فيضانات نابل: دعم الغرفة المركزية"},
                    {"apps": ["nothing"], "hours": 4, "reason": "فيضانات نابل: دعم الغرفة المركزية"},
                    {"room": "XX-99", "hours": 4, "reason": "فيضانات نابل: دعم الغرفة المركزية"},
                    {"hours": 4, "reason": "فيضانات نابل: دعم الغرفة المركزية"}):
            self.assertEqual(self.give(user_id=uid, **bad).status_code, 400, bad)
        self.assertEqual(self.give(user_id=self.uid("admin@pc.tn"), apps=["partners"], hours=1,
                                   reason="فيضانات نابل: دعم الغرفة المركزية").status_code, 400)
        # before: the system is closed to the account
        self.as_("room@pc.tn")
        self.assertEqual(self.c.get("/api/m/partners.agency").status_code, 403)
        self.as_("admin@pc.tn")
        r = self.give(user_id=uid, apps=["partners"], room="central", hours=6, reason="فيضانات نابل: دعم الغرفة المركزية")
        self.assertEqual(r.status_code, 200, r.text)
        gid = r.json()["id"]
        # at once, in the same session: the system opens and the room is the central one; the session says until when
        self.as_("room@pc.tn")
        self.assertEqual(self.c.get("/api/m/partners.agency").status_code, 200)
        me = self.c.get("/api/session").json()["user"]
        self.assertEqual((me["room"], me["grants"][0]["apps"]), ("central", ["partners"]))
        # the account's own systems and room are not changed
        self.assertEqual(self.raw(f"SELECT apps, room FROM ir_user WHERE id = {uid}")[0], ('["opscentres"]', "TN-11"))
        # revoked: closed at once, and cannot be revoked twice
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post(f"/api/security/grants/{gid}/revoke").status_code, 200)
        self.assertEqual(self.c.post(f"/api/security/grants/{gid}/revoke").status_code, 400)
        self.as_("room@pc.tn")
        self.assertEqual(self.c.get("/api/m/partners.agency").status_code, 403)
        self.assertEqual(self.c.get("/api/session").json()["user"]["room"], "TN-11")
        # ends by itself
        self.as_("admin@pc.tn")
        g2 = self.give(user_id=uid, apps=["partners"], hours=0.5, reason="حريق غابة: متابعة الجهات المتدخلة").json()["id"]
        self.as_("room@pc.tn")
        self.assertEqual(self.c.get("/api/m/partners.agency").status_code, 200)
        with self.P.engine.begin() as c:
            c.execute(sa.update(self.P.ir_grant).where(self.P.ir_grant.c.id == g2).values(
                until=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) - dt.timedelta(minutes=1)))
        self.assertEqual(self.c.get("/api/m/partners.agency").status_code, 403)
        # the administrator's list and the audit log
        self.as_("admin@pc.tn")
        states = {g["id"]: g["state"] for g in self.c.get("/api/security/grants").json()}
        self.assertEqual((states[gid], states[g2]), ("revoked", "ended"))
        lines = self.c.get("/api/audit?model=ir_grant&limit=50").json()["lines"]
        self.assertEqual(sorted((x["res_id"], next(iter(x["changes"]))) for x in lines),
                         sorted([(gid, "apps"), (gid, "revoked"), (g2, "apps")]))
        mine = next(x for x in lines if x["res_id"] == gid and "user" in x["changes"])
        self.assertEqual((mine["changes"]["user"][1], mine["login"]), ("room@pc.tn", "admin@pc.tn"))
        # for the administrator only; no system reads the table
        self.as_("room@pc.tn")
        self.assertEqual(self.c.get("/api/security/grants").status_code, 403)
        self.assertEqual(self.give(user_id=uid, apps=["partners"], hours=1, reason="أريد الدخول إلى الجهات").status_code, 403)
        with self.assertRaises(guard.IsolationError):
            with self.P.engine.begin() as c, guard.running(self.P, c, "partners"):
                c.execute(sa.select(self.P.ir_grant)).fetchall()


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class GrantPgTest(GrantTest):
    KIND = "pg"
