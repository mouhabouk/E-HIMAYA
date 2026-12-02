"""The depth of crisis axes and exercises, through the web API, on SQLite and PostgreSQL: opening an axis and the
declaration requests of a region, levels, sub-axes, the incidents of the rooms attached and detached, shelters,
evacuations and needs with computed figures, signed directives (moves, override, a changed text that no longer
verifies), the periodic job (reminder, late directive, late situation report, once each), situation reports, closing
with the record, exercises (injects, responses, evaluation, report), and the update 1.0.0 -> 2.0.0.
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

A = "/api/m/disasters."


class DisastersTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "disasters"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    mk = ops.OpsTest.mk
    rec = ops.OpsTest.rec
    move = ops.OpsTest.move
    timeline = ops.OpsTest.timeline
    raw = ops.OpsTest.raw

    def new(self, model, **vals):
        return self.c.post(f"{A}{model}", json=vals)

    def make(self, model, **vals):
        r = self.new(model, **vals)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def one(self, model, rid):
        r = self.c.get(f"{A}{model}/{rid}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def do(self, model, rid, name, **params):
        return self.c.post(f"{A}{model}/{rid}/do/{name}", json=params)

    def state(self, model, rid, state):
        return self.c.post(f"{A}{model}/{rid}/state", json={"state": state})

    def tick(self, hours=0.0):
        return self.P.run_crons(now=utcnow() + dt.timedelta(hours=hours), force=True)["disasters.tick"]

    def regional(self):
        """Tunis asks for an axis, the central room approves it."""
        self.as_("tunis@pc.tn")
        rq = self.make("request", name="فيضانات تونس الكبرى", kind="flood", level="2", facts="ارتفاع منسوب وادي مليان وغمر الأحياء")
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("request", rq, "approve").status_code, 200)
        return self.one("request", rq)["axis_id"][0]

    # ------------------------------------------------------------------
    def test_opening_requests_levels_and_sub_axes(self):
        nat = self.make("crisis", name="موجة فيضانات", kind="flood", level="2")
        ax = self.one("crisis", nat)
        self.assertEqual((ax["number"], ax["scope_kind"], ax["level"], ax["status"]), (f"AX-{utcnow().year}-001", "national", "2", "open"))
        due = dt.datetime.fromisoformat(ax["next_sitrep_at"])
        self.assertAlmostEqual((due - utcnow()).total_seconds() / 3600, 12, delta=0.1)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("crisis", name="محور", kind="flood").status_code, 403)  # the region asks
        self.assertEqual(self.new("request", name="محور", kind="flood", facts="قصير").status_code, 400)
        self.assertEqual(self.c.get(f"{A}crisis/{nat}").status_code, 404)  # a national axis is the centre's
        rq = self.make("request", name="فيضانات تونس الكبرى", kind="flood", level="2", facts="ارتفاع منسوب وادي مليان")
        self.assertEqual(self.one("request", rq)["governorate_id"][1], "تونس")
        self.assertEqual(self.do("request", rq, "approve").status_code, 403)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"{A}request/{rq}").status_code, 404)
        self.as_("admin@pc.tn")
        self.assertEqual(self.new("request", name="x", kind="flood", facts="الغرفة المركزية تفتح").status_code, 409)
        self.assertEqual(self.do("request", rq, "approve").status_code, 200)
        aid = self.one("request", rq)["axis_id"][0]
        self.assertEqual(self.do("request", rq, "refuse", reason="x").status_code, 409)  # decided
        reg = self.one("crisis", aid)
        self.assertEqual((reg["number"][-3:], reg["scope_kind"], reg["governorate_id"][1]), ("002", "regional", "تونس"))
        # levels: 1 and 2 for the region, 3 and 4 for the centre
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("crisis", aid, "set_level", level="1", reason="انحسار").status_code, 200)
        self.assertEqual(self.do("crisis", aid, "set_level", level="3", reason="توسع").status_code, 403)
        self.assertEqual(self.c.put(f"{A}crisis/{aid}", json={"kind": "storm"}).status_code, 409)
        self.assertEqual(self.c.put(f"{A}crisis/{aid}", json={"plan": "خطة الإجلاء"}).status_code, 200)
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("crisis", aid, "set_level", level="4", reason="غمر واسع").status_code, 200)
        reg = self.one("crisis", aid)
        self.assertEqual(reg["level"], "4")
        self.assertLess((dt.datetime.fromisoformat(reg["next_sitrep_at"]) - utcnow()).total_seconds(), 2 * 3600 + 60)
        self.assertIn("level", self.timeline_of(aid))
        # a sub-axis of the national axis
        self.assertEqual(self.new("crisis", name="فرع", parent_id=nat).status_code, 400)  # needs a governorate
        self.assertEqual(self.new("crisis", name="فرع", parent_id=aid, governorate_id=self.gov["TN-12"]).status_code, 400)
        sub = self.make("crisis", name="فيضانات أريانة", parent_id=nat, governorate_id=self.gov["TN-12"])
        self.assertEqual(self.one("crisis", sub)["kind"], "flood")
        # a refused request
        self.as_("ariana@pc.tn")
        rq2 = self.make("request", name="حريق غابة", kind="forest_fire", facts="حريق في غابة سيدي عمر")
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("request", rq2, "refuse", reason="تكفي إمكانيات الولاية").status_code, 200)
        self.assertEqual(self.one("request", rq2)["status"], "refused")

    def timeline_of(self, aid):
        return [m["kind"] for m in self.c.get(f"{A}crisis/{aid}/timeline").json()]

    def test_incidents_shelters_needs_and_figures(self):
        aid = self.regional()
        self.as_("tunis@pc.tn")
        flood = self.mk("incident", name="غمر حي", category="flood", lat=TUNIS[0], lon=TUNIS[1])
        fire = self.mk("incident", name="حريق مستودع", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        a1 = self.make("axis_incident", axis_id=aid, incident_id=flood)
        a2 = self.make("axis_incident", axis_id=aid, incident_id=fire)
        self.assertEqual((self.one("axis_incident", a1)["usual"], self.one("axis_incident", a2)["usual"]), ("yes", "no"))
        self.assertEqual(self.new("axis_incident", axis_id=aid, incident_id=flood).status_code, 409)
        self.assertIn("axis", self.timeline("incident", flood))
        self.assertEqual(self.new("shelter", axis_id=aid, name="دار الشباب", capacity=50, occupants=60).status_code, 400)
        sh = self.make("shelter", axis_id=aid, name="دار الشباب", capacity=50, occupants=30)
        self.assertEqual(self.c.put(f"{A}shelter/{sh}", json={"occupants": 51}).status_code, 400)
        self.assertEqual(self.c.put(f"{A}shelter/{sh}", json={"occupants": 45}).status_code, 200)
        self.make("evacuation", axis_id=aid, name="حي التضامن", evacuated=120)
        nd = self.make("need", axis_id=aid, label="أغطية", quantity=200)
        self.make("need", axis_id=aid, label="مضخات", quantity=4)
        ax = self.one("crisis", aid)
        self.assertEqual((ax["incidents_count"], ax["occupants"], ax["evacuated"], ax["needs_open"]), (2, 45, 120, 2))
        self.assertEqual(self.do("need", nd, "meet").status_code, 200)
        self.assertEqual(self.do("axis_incident", a2, "detach", reason="ليس من المحور").status_code, 200)
        self.assertEqual(self.do("axis_incident", a2, "detach", reason="x").status_code, 409)
        ax = self.one("crisis", aid)
        self.assertEqual((ax["incidents_count"], ax["needs_open"]), (1, 1))
        self.assertEqual(self.new("axis_incident", axis_id=aid, incident_id=fire).status_code, 200)  # attached again
        # another region sees nothing of it
        self.as_("ariana@pc.tn")
        self.assertEqual(self.new("shelter", axis_id=aid, name="x", capacity=5).status_code, 404)
        self.assertEqual(self.c.get(f"{A}shelter", params={}).json()["records"], [])

    def test_directives_signed_moved_overridden_and_late(self):
        aid = self.regional()
        self.as_("tunis@pc.tn")
        soon = (utcnow() + dt.timedelta(minutes=30)).isoformat()
        self.assertEqual(self.new("directive", axis_id=aid, category="resources", body="دعم", executor="partner").status_code, 400)
        past = (utcnow() - dt.timedelta(hours=1)).isoformat()
        self.assertEqual(self.new("directive", axis_id=aid, category="closure", body="غلق", executor="regional", due_at=past).status_code, 400)
        d1 = self.make("directive", axis_id=aid, category="evacuation", body="إجلاء حي التضامن", executor="regional", due_at=soon)
        d2 = self.make("directive", axis_id=aid, category="resources", body="مضخات من الوحدة المركزية", executor="central")
        r1 = self.one("directive", d1)
        self.assertEqual((r1["number"], r1["status"], r1["verified"], len(r1["signature"])), (1, "issued", "yes", 64))
        self.assertEqual(self.c.put(f"{A}directive/{d1}", json={"body": "نص آخر"}).status_code, 409)
        self.assertEqual(self.new("directive", axis_id=aid, category="evacuation", body="تعويض", executor="regional",
                                  overrides_id=d1).status_code, 403)
        self.assertEqual(self.do("directive", d2, "receive").status_code, 403)  # the central room executes it
        self.assertEqual(self.do("directive", d1, "receive").status_code, 200)
        self.assertEqual(self.do("directive", d1, "receive").status_code, 409)
        # the periodic job: an hour before the deadline, then late, once each
        self.assertEqual(self.tick()["reminded"], 1)
        self.assertEqual(self.tick()["reminded"], 0)
        self.assertEqual(self.tick(1)["overdue"], 1)
        self.assertEqual(self.tick(1.1)["overdue"], 0)
        self.assertEqual(self.tick(13)["sitrep_late"], 1)  # level 2: twelve hours
        self.assertEqual(self.tick(13.5)["sitrep_late"], 0)
        self.assertTrue({"remind", "overdue", "sitrep_late", "directive"} <= set(self.timeline_of(aid)))
        self.assertEqual(self.do("directive", d1, "done").status_code, 200)
        self.assertEqual(self.do("directive", d1, "fail", reason="x").status_code, 409)
        # the central room overrides, and a changed text no longer verifies
        self.as_("admin@pc.tn")
        d3 = self.make("directive", axis_id=aid, category="resources", body="مضختان من نابل", executor="partner",
                       executor_name="الحماية المدنية بنابل", overrides_id=d2)
        self.assertEqual((self.one("directive", d2)["status"], self.one("directive", d3)["number"]), ("overridden", 3))
        self.assertEqual(self.new("directive", axis_id=aid, category="other", body="x", executor="central", overrides_id=d1).status_code, 409)
        self.assertEqual(self.do("directive", d3, "verify").status_code, 200)
        self.assertEqual(self.one("directive", d3)["verified"], "yes")
        with self.P.engine.begin() as c:
            c.execute(sa.text(f"UPDATE disasters_directive SET body = 'ثلاث مضخات' WHERE id = {d3}"))
        self.do("directive", d3, "verify")
        self.assertEqual(self.one("directive", d3)["verified"], "no")
        self.assertEqual(self.do("directive", d3, "fail", reason="الطريق مقطوعة").status_code, 200)
        self.assertEqual(self.one("directive", d3)["status_reason"], "الطريق مقطوعة")

    def test_situation_reports_and_closing(self):
        nat = self.make("crisis", name="موجة فيضانات", kind="flood", level="3")
        sub = self.make("crisis", name="فيضانات تونس", parent_id=nat, governorate_id=self.gov["TN-11"])
        self.make("shelter", axis_id=sub, name="معهد", capacity=80, occupants=70)
        self.make("evacuation", axis_id=nat, name="ضفاف مجردة", evacuated=300)
        self.assertEqual(self.one("crisis", nat)["occupants"], 70)  # the family of the national axis
        sp = self.make("sitrep", axis_id=nat)
        s = self.one("sitrep", sp)
        self.assertEqual((s["number"], s["occupants"], s["evacuated"]), (1, 70, 300))
        self.assertIn("المُجلَون 300", s["figures"])
        self.assertEqual(self.do("sitrep", sp, "send").status_code, 400)  # an assessment first
        self.assertEqual(self.c.put(f"{A}sitrep/{sp}", json={"assessment": "الوضع تحت السيطرة"}).status_code, 200)
        self.make("evacuation", axis_id=sub, name="المرسى", evacuated=20)
        self.assertEqual(self.do("sitrep", sp, "send").status_code, 200)
        s = self.one("sitrep", sp)
        self.assertEqual((s["status"], s["evacuated"]), ("sent", 320))
        self.assertEqual(self.c.put(f"{A}sitrep/{sp}", json={"assessment": "x"}).status_code, 409)
        due = dt.datetime.fromisoformat(self.one("crisis", nat)["next_sitrep_at"])
        self.assertAlmostEqual((due - utcnow()).total_seconds() / 3600, 6, delta=0.1)
        self.assertEqual(self.do("crisis", sub, "close", summary="x").status_code, 409)  # with its national axis
        self.assertEqual(self.do("crisis", nat, "close", summary="انحسار المياه وعودة المُجلَين").status_code, 200)
        ax, sb = self.one("crisis", nat), self.one("crisis", sub)
        self.assertEqual((ax["status"], sb["status"], ax["next_sitrep_at"]), ("closed", "closed", None))
        self.assertIn("المُجلَون 320", ax["closing"])
        self.assertTrue(ax["closing"].endswith("انحسار المياه وعودة المُجلَين"))
        self.assertIn(": 70 / 80", sb["closing"])
        self.assertEqual(self.new("shelter", axis_id=nat, name="x", capacity=5).status_code, 409)
        self.assertEqual(self.tick(10), {"sitrep_late": 0, "reminded": 0, "overdue": 0})

    def test_exercises_injects_responses_and_report(self):
        self.assertEqual(self.new("drill", name="x", duration_min=5).status_code, 400)
        did = self.make("drill", name="تمرين فيضان", kind="flood", duration_min=90, scenario="غمر الأحياء المنخفضة")
        self.assertEqual(self.state("drill", did, "ready").status_code, 409)  # no inject yet
        self.assertEqual(self.new("inject", drill_id=did, offset_min=120, title="x").status_code, 400)
        i0 = self.make("inject", drill_id=did, offset_min=0, title="بلاغ غمر", expected="إرسال وسيلة إنقاذ")
        i1 = self.make("inject", drill_id=did, offset_min=60, title="انقطاع الطريق")
        self.assertEqual(self.state("drill", did, "ready").status_code, 200)
        self.assertEqual(self.new("inject", drill_id=did, offset_min=10, title="x").status_code, 409)
        self.assertEqual(self.new("response", inject_id=i0, action="x").status_code, 409)  # not running
        self.assertEqual(self.do("drill", did, "start").status_code, 200)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get(f"{A}drill/{did}").status_code, 200)  # a national exercise is seen
        self.assertEqual(self.do("drill", did, "stop", reason="x").status_code, 403)
        self.assertEqual(self.new("response", inject_id=i1, action="x").status_code, 409)  # its time has not come
        rp = self.make("response", inject_id=i0, action="أُرسلت وسيلة الإنقاذ", text="شاحنة إنقاذ من باب سعدون")
        self.assertLess(self.one("response", rp)["delay_min"], 1)
        self.assertEqual(self.c.put(f"{A}response/{rp}", json={"score": 15}).status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.put(f"{A}response/{rp}", json={"score": 25}).status_code, 400)
        self.assertEqual(self.c.put(f"{A}response/{rp}", json={"action": "x"}).status_code, 409)
        self.assertEqual(self.c.put(f"{A}response/{rp}", json={"score": 16, "plan_followed": "yes"}).status_code, 200)
        self.assertEqual(self.do("drill", did, "end").status_code, 200)
        d = self.one("drill", did)
        self.assertEqual((d["status"], d["score"], d["answered"], d["unanswered"]), ("ended", 16, 1, 0))
        self.assertIn("بلاغ غمر: أول جواب", d["report"])
        self.assertEqual(self.c.put(f"{A}drill/{did}", json={"name": "y"}).status_code, 409)
        self.assertEqual(self.c.put(f"{A}drill/{did}", json={"conclusion": "استجابة سريعة"}).status_code, 200)
        # a regional exercise stays in its governorate
        self.as_("ariana@pc.tn")
        rd = self.make("drill", name="تمرين إخلاء", duration_min=30)
        self.assertEqual(self.one("drill", rd)["governorate_id"][1], "أريانة")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get(f"{A}drill/{rd}").status_code, 404)

    def test_update_from_1_0_0_keeps_crises_and_exercises(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "disasters"}).status_code, 200)
        src = self.w.dev / "addons_src" / "disasters"
        keep = self.w.tmp / "disasters-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "disasters-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["disasters"], by="t")
        self.assertEqual(P.installed()["disasters"], "1.0.0")
        with P.engine.begin() as c:
            t = P.tables["disasters.crisis"]
            c.execute(sa.insert(t).values(name="فيضانات نابل", kind="quake", level="orange", state="active",
                                          governorate_id=self.gov["TN-11"], started_at=dt.datetime(2025, 10, 3, 8)))
            c.execute(sa.insert(t).values(name="حرائق 2024", kind="fire", level="red", state="closed",
                                          started_at=dt.datetime(2024, 8, 1, 12)))
            c.execute(sa.insert(P.tables["disasters.drill"]).values(name="تمرين 2025", date=dt.date(2025, 4, 2), score=14.5))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("disasters", "2.0.0", "Yamen")
        P.update("disasters", "t")
        self.assertEqual(self.raw("SELECT number, kind, level, status, scope_kind FROM disasters_crisis ORDER BY id"),
                         [("AX-2025-001", "earthquake", "3", "open", "regional"), ("AX-2024-001", "forest_fire", "4", "closed", "national")])
        self.assertEqual(self.raw("SELECT name, status, duration_min, score FROM disasters_drill"), [("تمرين 2025", "ended", 120, 14.5)])
        aid = self.raw("SELECT id FROM disasters_crisis WHERE status = 'open'")[0][0]
        self.assertEqual(self.make("shelter", axis_id=aid, name="معهد", capacity=40), self.raw("SELECT max(id) FROM disasters_shelter")[0][0])
        new = self.make("crisis", name="عاصفة", kind="storm")
        self.assertEqual(self.one("crisis", new)["number"], f"AX-{utcnow().year}-001")


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class DisastersTestPostgres(DisastersTest):
    KIND = "postgresql"
