"""The depth of human resources, and the bridge that puts their intervention staff in the crews of the assignments of
the operations rooms, through the web API, on SQLite and PostgreSQL: the agent and his encrypted personal data, the
administrative file (promotion, appointment, transfer, a decision recorded late, cancelling), absences and the state
of each agent today, the daily general strength of each unit, the crews, and the update 1.0.0 -> 2.0.0 with data.
"""

import datetime as dt
import shutil
import unittest

import sqlalchemy as sa

from ehimaya import crypto
from ehimaya.publish import publish
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

TODAY = dt.date.today()


def day(n=0):
    return (TODAY + dt.timedelta(days=n)).isoformat()


class HrTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["hr", "opscentres"]

    def setUp(self):
        import importlib
        import os

        from tests.test_platform import World
        self.w = World(self.KIND)
        env = dict(EH_HOME=str(self.w.home), EH_STORE=str(self.w.dev / "store"),
                   EH_STORE_PUBKEY=str(self.w.dev / "keys" / "store.pub"), EH_DEV="1")
        if self.w.db_url:
            env["EH_DATABASE_URL"] = self.w.db_url
        else:
            os.environ.pop("EH_DATABASE_URL", None)
        os.environ.update(env)
        from fastapi.testclient import TestClient

        import ehimaya.server as srv
        self.srv = importlib.reload(srv)
        self.P = self.srv.P
        self.c = TestClient(self.srv.app)
        self.c.headers["X-EH"] = "1"
        self.c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "phone": "+21698000000",
                                        "password": "Himaya-2026-ok"})
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/install", json={"keys": self.KEYS}).status_code, 200)
        for login, room in (("tunis@pc.tn", "TN-11"), ("ariana@pc.tn", "TN-12")):
            r = self.c.post("/api/users", json={"name": f"إدارة {room}", "login": login, "password": "Room-2026-okay",
                                                "apps": self.KEYS, "room": room})
            self.assertEqual(r.status_code, 200, r.text)
        self.c.post("/api/admin/reveal", json={})
        self.gov = {r[1]: r[0] for r in self.raw("SELECT id, code FROM base_governorate")}
        self.unit = {}
        for name, code, key in (("وحدة باب سعدون", "TN-11", "bs"), ("وحدة المنزه", "TN-11", "mz"),
                                ("وحدة أريانة المدينة", "TN-12", "ar")):
            r = self.c.post("/api/m/base.unit", json={"name": name, "kind": "unit", "governorate_id": self.gov[code]})
            self.assertEqual(r.status_code, 200, r.text)
            self.unit[key] = r.json()["id"]
        self.unit["TN-11"], self.unit["TN-12"] = self.unit["bs"], self.unit["ar"]

    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    mk = ops.OpsTest.mk
    get = ops.OpsTest.get
    rec = ops.OpsTest.rec
    move = ops.OpsTest.move
    timeline = ops.OpsTest.timeline
    raw = ops.OpsTest.raw

    def agent(self, mat="PC-1001", unit="bs", **vals):
        r = self.c.post("/api/m/hr.agent", json={"name": "محمد بن علي", "matricule": mat, "unit_id": self.unit[unit],
                                                 "phone": "+21698111222", **vals})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def ag(self, aid):
        r = self.c.get(f"/api/m/hr.agent/{aid}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def ev(self, aid, kind, when=None, **vals):
        return self.c.post("/api/m/hr.event", json={"agent_id": aid, "kind": kind, "effective_on": when or day(), **vals})

    def absence(self, aid, kind="sick", start=0, end=2):
        return self.c.post("/api/m/hr.absence", json={"agent_id": aid, "kind": kind, "starts_on": day(start), "ends_on": day(end)})

    # ------------------------------------------------------------------
    def test_agent_identity_encryption_and_scope(self):
        aid = self.agent()
        a = self.ag(aid)
        self.assertEqual((a["name"], a["governorate_id"][1], a["today"], a["category"]), ("محمد بن علي", "تونس", "present", "intervention"))
        stored = self.raw(f"SELECT name, phone FROM hr_agent WHERE id = {aid}")[0]
        self.assertTrue(all(str(v).startswith(crypto.PREFIX) for v in stored))  # no clear copy in the database
        self.assertEqual([r["id"] for r in self.c.get("/api/m/hr.agent", params={"q": "علي"}).json()["records"]], [aid])
        self.assertEqual(self.c.post("/api/m/hr.agent", json={"name": "x", "matricule": "PC-1001", "unit_id": self.unit["bs"]}).status_code, 409)
        self.assertEqual(self.c.post("/api/m/hr.agent", json={"name": "x", "matricule": "PC-9"}).status_code, 400)  # the unit
        self.assertEqual(self.c.post("/api/m/hr.agent", json={"name": "x", "unit_id": self.unit["bs"]}).status_code, 400)  # the matricule
        self.assertEqual(self.c.put(f"/api/m/hr.agent/{aid}", json={"unit_id": self.unit["mz"]}).status_code, 409)  # from the file
        self.c.put(f"/api/m/hr.agent/{aid}", json={"rank": "colonel"})
        self.assertIsNone(self.ag(aid)["rank"])  # readonly: only a promotion changes it
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"/api/m/hr.agent/{aid}").status_code, 404)
        self.assertEqual(self.c.post("/api/m/hr.agent", json={"name": "x", "matricule": "PC-2", "unit_id": self.unit["bs"]}).status_code, 403)
        self.assertEqual(self.c.delete(f"/api/m/hr.agent/{aid}").status_code, 403)  # the administrator only

    def test_administrative_file(self):
        aid = self.agent()
        self.as_("tunis@pc.tn")
        self.assertEqual(self.ev(aid, "rank", day(3), rank="sergeant").status_code, 400)  # never in the future
        self.assertEqual(self.ev(aid, "rank").status_code, 400)  # the new rank
        self.assertEqual(self.ev(aid, "appointment").status_code, 400)  # the title
        p = self.ev(aid, "rank", day(-10), rank="sergeant")
        self.assertEqual(p.status_code, 200, p.text)
        self.assertEqual(self.ag(aid)["rank"], "sergeant")
        late = self.ev(aid, "rank", day(-400), rank="corporal")  # an older decision recorded late
        self.assertEqual(late.status_code, 200)
        self.assertEqual((self.ag(aid)["rank"], self.c.get(f"/api/m/hr.event/{late.json()['id']}").json()["applied"]), ("sergeant", "late"))
        self.assertEqual(self.ev(aid, "appointment", title="رئيس فريق", unit_id=self.unit["ar"]).status_code, 400)  # another governorate
        self.assertEqual(self.ev(aid, "appointment", title="رئيس فريق", unit_id=self.unit["mz"]).status_code, 200)
        a = self.ag(aid)
        self.assertEqual((a["post"], a["unit_id"][0]), ("رئيس فريق", self.unit["mz"]))
        self.assertEqual(self.ev(aid, "transfer", unit_id=self.unit["ar"]).status_code, 403)  # between governorates: central
        eid = p.json()["id"]
        self.assertEqual(self.c.put(f"/api/m/hr.event/{eid}", json={"effective_on": day(-5)}).status_code, 409)
        self.assertEqual(self.c.put(f"/api/m/hr.event/{eid}", json={"reference": "مقرر 44/2026"}).status_code, 200)
        self.assertEqual(self.c.delete(f"/api/m/hr.event/{eid}").status_code, 403)
        self.assertEqual(self.c.post(f"/api/m/hr.event/{eid}/do/cancel", json={"reason": "خطأ في القرار"}).status_code, 200)
        self.assertIsNone(self.ag(aid)["rank"])  # what the promotion changed is given back
        self.assertEqual(self.absence(aid, "annual", 5, 9).status_code, 200)
        self.as_("admin@pc.tn")
        t = self.ev(aid, "transfer", unit_id=self.unit["ar"], reference="مقرر نقلة")
        self.assertEqual(t.status_code, 200, t.text)
        self.assertEqual(self.ag(aid)["governorate_id"][1], "أريانة")
        self.as_("ariana@pc.tn")  # the whole file followed the agent
        self.assertEqual(len(self.c.get("/api/m/hr.event", params={"f_agent_id": aid}).json()["records"]), 4)
        self.assertEqual(len(self.c.get("/api/m/hr.absence").json()["records"]), 1)
        self.assertEqual(self.c.post(f"/api/m/hr.event/{t.json()['id']}/do/cancel", json={"reason": "x"}).status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get(f"/api/m/hr.agent/{aid}").status_code, 404)
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post(f"/api/m/hr.event/{t.json()['id']}/do/cancel", json={"reason": "تراجع"}).status_code, 200)
        a = self.ag(aid)
        self.assertEqual((a["unit_id"][0], a["governorate_id"][1]), (self.unit["mz"], "تونس"))
        self.assertIn("dossier", [m["kind"] for m in self.c.get(f"/api/m/hr.agent/{aid}/timeline").json()])

    def test_absences_today_and_daily_strength(self):
        a1, a2 = self.agent("PC-1"), self.agent("PC-2")
        self.agent("PC-3", category="room")
        self.agent("PC-4", category="admin")
        self.agent("PC-5", unit="mz")
        self.assertEqual(self.absence(a1, "sick", 2, 1).status_code, 400)  # the end before the start
        self.assertEqual(self.absence(a1, "sick", 0, 400).status_code, 400)  # a year at most
        r = self.absence(a1, "sick", -1, 2)
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.ag(a1)["today"], "sick")
        self.assertEqual(self.absence(a1, "rest", 2, 3).status_code, 409)  # both days are included: overlap
        self.assertEqual(self.absence(a1, "rest", 3, 4).status_code, 200)
        self.assertEqual(self.absence(a2, "training", 1, 3).status_code, 200)
        self.assertEqual(self.ag(a2)["today"], "present")  # not yet
        self.assertEqual(self.c.post("/api/m/hr.strength", json={"unit_id": self.unit["bs"]}).status_code, 409)
        res = self.P.run_crons(force=True)["hr.daily"]
        self.assertEqual((res["agents"], res["units"]), (5, 2))
        s = {r[0]: r[1:] for r in self.raw(
            "SELECT unit_id, intervention_total, intervention_present, room_total, room_present, admin_total, admin_present "
            "FROM hr_strength")}
        self.assertEqual(s[self.unit["bs"]], (2, 1, 1, 1, 1, 1))  # room and administrative staff on their own lines
        self.assertEqual(s[self.unit["mz"]], (1, 1, 0, 0, 0, 0))
        self.P.run_crons(force=True)
        self.assertEqual(self.raw("SELECT count(*) FROM hr_strength")[0][0], 2)  # rebuilt, not added
        self.assertEqual(self.c.post(f"/api/m/hr.absence/{r.json()['id']}/do/cancel", json={"reason": "عاد"}).status_code, 200)
        self.assertEqual(self.ag(a1)["today"], "present")
        self.assertEqual(self.c.put(f"/api/m/hr.absence/{r.json()['id']}", json={"ends_on": day(5)}).status_code, 409)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get("/api/m/hr.strength").json()["records"], [])

    def test_bridge_crew_of_an_assignment(self):
        self.assertEqual(self.P.installed().get("opscentres_hr"), "1.0.0")  # the bridge came with both systems
        lead, drv, sick, clerk = self.agent("PC-1"), self.agent("PC-2", name="سامي الطرابلسي"), self.agent("PC-3"), \
            self.agent("PC-4", category="admin")
        self.absence(sick, "sick", 0, 1)
        inc = self.mk("incident", name="حريق بمستودع", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        self.as_("tunis@pc.tn")
        a = self.mk("assignment", incident_id=inc, unit_id=self.unit["bs"])
        crew = lambda aid, agent, role="member": self.c.post("/api/m/opscentres_hr.crew", json={"assignment_id": aid, "agent_id": agent, "role": role})
        r = crew(a, lead, "leader")
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(crew(a, drv, "leader").status_code, 409)  # one leader
        self.assertEqual(crew(a, drv, "driver").status_code, 200)
        self.assertEqual(crew(a, sick).status_code, 409)  # absent today
        self.assertEqual(crew(a, clerk).status_code, 409)  # not intervention staff
        asg = self.rec("assignment", a)
        self.assertEqual((asg["crew_count"], asg["contact_phone"]), (2, "+21698111222"))
        self.assertIn("crew", self.timeline("incident", inc))
        b = self.mk("assignment", incident_id=inc, unit_id=self.unit["mz"])
        self.assertEqual(crew(b, lead).status_code, 409)  # already on an assignment under way
        self.assertEqual(self.c.post(f"/api/m/opscentres_hr.crew/{r.json()['id'] + 1}/do/release", json={"reason": "تبديل"}).status_code, 200)
        self.assertEqual(self.rec("assignment", a)["crew_count"], 1)
        self.assertEqual(crew(b, drv).status_code, 200)  # free again
        self.move("assignment", a, "on_scene")
        self.assertEqual(self.move("assignment", a, "released").status_code, 200)
        self.assertTrue(self.c.get(f"/api/m/opscentres_hr.crew/{r.json()['id']}").json()["released_at"])
        self.assertEqual(crew(b, lead).status_code, 200)  # the crew is free with the assignment
        self.assertEqual(crew(a, lead).status_code, 409)  # a finished assignment
        self.assertEqual(self.c.delete(f"/api/m/opscentres_hr.crew/{r.json()['id']}").status_code, 403)

    def test_update_from_1_0_0_carries_the_agents_over(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "opscentres_hr"}).status_code, 200)
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "hr"}).status_code, 200)
        src = self.w.dev / "addons_src" / "hr"
        keep = self.w.tmp / "hr-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "hr-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["hr"], by="t")
        self.assertEqual(P.installed()["hr"], "1.0.0")
        with P.engine.begin() as c:
            for name, mat in (("علي التونسي", "PC-7"), ("سالم", "PC-7"), ("هند", None)):
                c.execute(sa.insert(P.tables["hr.agent"]).values(name=name, matricule=mat, phone="71000000", unit_id=self.unit["bs"]))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("hr", "2.0.0", "Yamen")
        P.update("hr", "t")
        rows = self.raw("SELECT matricule, governorate_id, category, today FROM hr_agent ORDER BY id")
        ids = [r[0] for r in self.raw("SELECT id FROM hr_agent ORDER BY id")]
        self.assertEqual(rows, [("PC-7", self.gov["TN-11"], "intervention", "present"),
                                (f"PC-7-{ids[1]}", self.gov["TN-11"], "intervention", "present"),
                                (f"M-{ids[2]}", self.gov["TN-11"], "intervention", "present")])
        self.assertTrue(str(self.raw("SELECT name FROM hr_agent ORDER BY id")[0][0]).startswith(crypto.PREFIX))
        self.assertEqual(self.ag(ids[0])["name"], "علي التونسي")
        self.assertEqual([r["id"] for r in self.c.get("/api/m/hr.agent", params={"q": "التونسي"}).json()["records"]], [ids[0]])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class HrTestPostgres(HrTest):
    KIND = "postgresql"
