"""The depth of crew accountability in danger zones, through the web API, on SQLite and PostgreSQL: a team enters for
an assignment with its crew, the timer and its watch (in time, soon, late, alarm once), confirmations, temporary leave,
leaving only whole, the room's special time, pause and resume, the general check, missing resources, situation
reports, the end of the check (by hand, and by itself when the incident closes), the intervals of each governorate,
and the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import shutil
import unittest

import sqlalchemy as sa

from ehimaya.env import utcnow
from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

T = "/api/m/par.roll_call"


class ParTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["hr", "opscentres", "par"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    mk = ops.OpsTest.mk
    rec = ops.OpsTest.rec
    get = ops.OpsTest.get
    move = ops.OpsTest.move
    timeline = ops.OpsTest.timeline
    raw = ops.OpsTest.raw
    agent = hr.HrTest.agent

    def scene(self):
        """An open incident, an assignment of Bab Saadoun and its crew of three."""
        self.lead, self.a2, self.a3 = self.agent("PC-1"), self.agent("PC-2"), self.agent("PC-3")
        self.inc = self.mk("incident", name="حريق بمستودع", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        self.asg = self.mk("assignment", incident_id=self.inc, unit_id=self.unit["bs"], resource="FPT-12")
        for aid, role in ((self.lead, "leader"), (self.a2, "driver"), (self.a3, "member")):
            r = self.c.post("/api/m/opscentres_hr.crew", json={"assignment_id": self.asg, "agent_id": aid, "role": role})
            self.assertEqual(r.status_code, 200, r.text)

    def enter(self, zone="hot", asg=None, **vals):
        return self.c.post(T, json={"assignment_id": asg or self.asg, "zone": zone, **vals})

    def team(self, tid):
        r = self.c.get(f"{T}/{tid}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def do(self, tid, name, model="par.roll_call", **params):
        return self.c.post(f"/api/m/{model}/{tid}/do/{name}", json=params)

    def lines(self, tid):
        return {r["agent_id"][0]: r for r in self.c.get("/api/m/par.roll_line", params={"f_roll_call_id": tid}).json()["records"]}

    def tick(self, seconds):
        return self.P.run_crons(now=utcnow() + dt.timedelta(seconds=seconds), force=True)["par.tick"]

    # ------------------------------------------------------------------
    def test_enter_with_the_crew_and_the_timer(self):
        self.assertEqual(self.P.installed().get("opscentres_hr"), "1.0.0")
        self.assertEqual(self.raw("SELECT count(*), min(hot_s), min(warm_s) FROM par_setting")[0], (24, 600, 900))
        self.scene()
        r = self.enter()
        self.assertEqual(r.status_code, 200, r.text)
        tid = r.json()["id"]
        t = self.team(tid)
        self.assertEqual((t["label"], t["leader_id"][0], t["watch"], t["governorate_id"][1]), ("FPT-12", self.lead, "ok", "تونس"))
        ls = self.lines(tid)
        self.assertEqual((len(ls), ls[self.lead]["role"], ls[self.a2]["status"]), (3, "leader", "inside"))
        self.assertEqual(self.enter().status_code, 409)  # the team of this assignment is inside
        self.assertIn("par", self.timeline("incident", self.inc))  # the room follows it on the incident
        self.assertEqual(self.tick(560)["soon"], 1)
        self.assertEqual(self.team(tid)["watch"], "soon")
        self.assertEqual(self.tick(630)["late"], 1)  # within the grace
        self.assertEqual(self.tick(700)["alarm"], 1)
        self.tick(760)
        alarms = [m for m in self.c.get(f"/api/m/opscentres.incident/{self.inc}/timeline").json() if (m.get("data") or {}).get("par") == "alarm"]
        self.assertEqual(len(alarms), 1)  # logged once
        self.assertEqual(self.do(tid, "confirm").status_code, 200)
        t = self.team(tid)
        self.assertEqual((t["watch"], t["alarmed_at"]), ("ok", None))
        self.assertEqual(self.c.put(f"{T}/{tid}", json={"zone": "warm"}).status_code, 409)
        # without the crew bridge's crew, a leader is required
        b = self.mk("assignment", incident_id=self.inc, unit_id=self.unit["mz"], resource="VSAV-3")
        self.assertEqual(self.enter(asg=b).status_code, 400)
        self.assertEqual(self.enter(asg=b, zone="warm", leader_id=self.agent("PC-9", unit="mz")).status_code, 200)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"{T}/{tid}").status_code, 404)

    def test_away_exit_whole_and_the_room(self):
        self.scene()
        tid = self.enter().json()["id"]
        ls = self.lines(tid)
        self.assertEqual(self.do(ls[self.lead]["id"], "go_away", "par.roll_line", why="air").status_code, 400)  # the leader stays
        self.assertEqual(self.do(ls[self.a2]["id"], "go_away", "par.roll_line", why="air").status_code, 200)
        self.assertEqual(self.lines(tid)[self.a2]["status"], "away")
        self.assertEqual(self.do(tid, "exit_zone").status_code, 409)  # a member short: still under watch
        self.assertEqual(self.do(tid, "set_next", minutes=0).status_code, 400)
        self.assertEqual(self.do(tid, "set_next", minutes=13 * 60).status_code, 400)
        self.assertEqual(self.do(tid, "set_next", minutes=3).status_code, 200)
        self.assertEqual(self.tick(200)["late"], 1)  # the special time, not the usual ten minutes
        self.assertEqual(self.do(tid, "pause", reason="other").status_code, 400)  # the detail
        self.assertEqual(self.do(tid, "pause", reason="defensive").status_code, 200)
        self.assertEqual(self.tick(5000)["paused"], 1)  # frozen
        self.assertEqual(self.do(tid, "confirm").status_code, 409)
        self.assertEqual(self.do(tid, "resume").status_code, 200)
        self.assertEqual(self.do(tid, "radio_confirm").status_code, 200)
        self.assertEqual(self.do(tid, "check_all", reason="collapse").status_code, 200)
        self.assertEqual(self.team(tid)["watch"], "late")  # due now: every team confirms at once
        self.assertEqual(self.do(ls[self.a2]["id"], "come_back", "par.roll_line").status_code, 200)
        self.assertEqual(self.do(tid, "exit_zone").status_code, 200)
        t = self.team(tid)
        self.assertEqual((t["watch"], t["out_count"]), ("out", 3))
        self.assertEqual(self.do(tid, "confirm").status_code, 409)
        self.assertEqual(self.enter().status_code, 200)  # the same assignment may go in again

    def test_missing_sitrep_and_the_end_of_the_check(self):
        self.scene()
        tid = self.enter().json()["id"]
        self.assertEqual(self.c.post("/api/m/par.closure", json={"incident_id": self.inc}).status_code, 409)  # inside
        self.assertEqual(self.do(tid, "report_missing", resource="radio", agent=self.agent("PC-8")).status_code, 400)  # not of the team
        self.assertEqual(self.do(tid, "report_missing", resource="breathing", agent=self.a3, place="الطابق الثاني").status_code, 200)
        self.assertEqual(self.team(tid)["watch"], "missing")
        self.assertEqual(self.do(tid, "sitrep", situation="progress", reinforcement="yes", text="انتشار نحو المخزن").status_code, 200)
        self.assertTrue(self.c.get("/api/m/par.sitrep").json()["records"][0]["reinforcement"])
        self.assertEqual(self.do(tid, "exit_zone").status_code, 200)
        self.assertEqual(self.c.post("/api/m/par.closure", json={"incident_id": self.inc}).status_code, 409)  # missing
        mid = self.c.get("/api/m/par.missing").json()["records"][0]["id"]
        self.assertEqual(self.do(mid, "replacement", "par.missing").status_code, 200)
        self.assertEqual(self.do(mid, "recovered", "par.missing").status_code, 200)
        r = self.c.post("/api/m/par.closure", json={"incident_id": self.inc})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.get(f"/api/m/par.closure/{r.json()['id']}").json()["summary"],
                         {"teams": 1, "agents": 3, "sitreps": 1, "missing": 1})
        self.assertEqual(self.enter().status_code, 409)  # the check of this incident is over
        # closing an incident ends its check by itself, teams still inside included
        inc2 = self.mk("incident", name="حريق غابة", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        b = self.mk("assignment", incident_id=inc2, unit_id=self.unit["bs"], resource="CCF-7")
        t2 = self.enter(asg=b, zone="warm", leader_id=self.agent("PC-7")).json()["id"]
        self.move("assignment", b, "on_scene")
        self.move("assignment", b, "released")
        self.c.put(f"/api/m/opscentres.incident/{inc2}", json={"outcome": "resolved"})
        self.assertEqual(self.c.post(f"/api/m/opscentres.incident/{inc2}/state", json={"state": "closed", "note": "أُخمد"}).status_code, 200)
        c2 = self.raw(f"SELECT automatic FROM par_closure WHERE incident_id = {inc2}")
        self.assertEqual([bool(x[0]) for x in c2], [True])
        self.assertEqual(self.team(t2)["watch"], "out")

    def test_intervals_of_each_governorate(self):
        tn = self.raw(f"SELECT id FROM par_setting WHERE governorate_id = {self.gov['TN-11']}")[0][0]
        ar = self.raw(f"SELECT id FROM par_setting WHERE governorate_id = {self.gov['TN-12']}")[0][0]
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.put(f"/api/m/par.setting/{tn}", json={"hot_s": 60}).status_code, 400)
        self.assertEqual(self.c.put(f"/api/m/par.setting/{tn}", json={"hot_s": 1200}).status_code, 400)  # hot > warm
        self.assertEqual(self.c.put(f"/api/m/par.setting/{tn}", json={"hot_s": 300}).status_code, 200)
        self.assertEqual(self.c.put(f"/api/m/par.setting/{ar}", json={"hot_s": 300}).status_code, 404)
        self.assertEqual(self.c.post("/api/m/par.setting", json={"governorate_id": self.gov["TN-11"]}).status_code, 409)
        self.as_("admin@pc.tn")
        self.scene()
        tid = self.enter().json()["id"]
        self.assertEqual(self.tick(280)["soon"], 1)  # five minutes in Tunis now

    def test_update_from_1_0_0_keeps_the_old_calls(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "par"}).status_code, 200)
        src = self.w.dev / "addons_src" / "par"
        keep = self.w.tmp / "par-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "par-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["par"], by="t")
        self.assertEqual(P.installed()["par"], "1.0.0")
        aid = self.agent("PC-5")
        with P.engine.begin() as c:
            rid = c.execute(sa.insert(P.tables["par.roll_call"]).values(label="تمرين الإخلاء", state="done",
                                                                       started_at=dt.datetime(2026, 5, 1, 9))).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["par.roll_line"]).values(roll_call_id=rid, agent_id=aid, status="present"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("par", "2.0.0", "Yamen")
        P.update("par", "t")
        self.assertEqual(self.raw("SELECT label, watch FROM par_roll_call"), [("تمرين الإخلاء", "out")])
        self.assertEqual(self.raw("SELECT status FROM par_roll_line"), [("out",)])
        self.assertEqual(self.raw("SELECT count(*) FROM par_setting")[0][0], 24)
        self.assertEqual(self.P.run_crons(force=True)["par.tick"], {})  # never under a timer


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class ParTestPostgres(ParTest):
    KIND = "postgresql"
