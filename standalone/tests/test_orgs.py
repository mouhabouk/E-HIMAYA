"""The depth of the institutions through the web API, on SQLite and PostgreSQL: the registration and its review; the
classification, the requirements and the readiness from the registers; the safety certificate, its snapshot, its
comparison, its reminders; the prevention visit, its grid, its decision and reservations; the governorate scope; and
the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.env import utcnow
from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("orgs_models_pure", Path(__file__).parent.parent / "addons_src" / "orgs" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/orgs."


def today():
    return (utcnow() + dt.timedelta(hours=1)).date()


class OrgsPureTest(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(M.normalize_identifier("mf", "1234567 a/b/m/000"), "1234567A/B/M/000")
        self.assertIsNone(M.normalize_identifier("rne", "1234567A/B/M/000"))
        self.assertEqual((M.normalize_phone("71 123 456"), M.normalize_phone("0021698111222"), M.normalize_phone("123")),
                         ("+21671123456", "+21698111222", None))
        self.assertEqual(M.classify("education", 400, 12, True, 0)[:3], ("erp", 3, False))
        self.assertEqual(len(M.classify("education", 400, 12, True, 0)[3]), 6)
        self.assertEqual(M.classify("commercial", 40, None, True, 0)[:2], ("erp", 5))
        self.assertEqual(M.classify("commercial", 40, None, True, 0)[3], ["safety_file", "safety_team", "equipment"])
        self.assertEqual(M.classify("tourism", 2000, 30, True, 0)[0], "high_rise")
        self.assertIn("hazmat_sds", M.classify("other", None, None, False, 2)[3])
        d = dt.date(2026, 1, 31)
        self.assertEqual(M.add_months(d, 1), dt.date(2026, 2, 28))
        self.assertEqual(M.training_status(dt.date(2024, 1, 1), 24, dt.date(2026, 2, 1))[0], "expired")
        self.assertEqual(M.training_status(dt.date(2024, 3, 1), 24, dt.date(2026, 2, 1))[0], "expiring")
        self.assertEqual(M.maintenance_status(None, 12, d), ("unknown", None))
        facts = {"safety_file": True, "safety_plan": False, "representative": True, "members": 1, "trainings": ["valid", "valid"],
                 "hazmat_without_sds": 0, "equipment": ["ok"], "evacuation_points": 0}
        req = M.classify("education", 400, 12, True, 0)[3]
        self.assertEqual(M.missing(req, facts), ["safety_plan", "evacuation_points"])
        self.assertEqual(M.readiness(req, ["safety_plan", "evacuation_points"]), 67)
        self.assertEqual(M.sensitivity("workplace", None, "health", 0), (0.6, "عموم أو فئات هشة"))
        a = {"org": {"name": "x", "capacity": 400, "location": {"lat": 36.8, "lon": 10.18}}, "classification": {"family": "erp", "category": 3},
             "hazmat": [], "team": [{"full_name": "سامي", "team_role": "representative"}], "features": [{"kind": "evacuation_point"}]}
        b = {"org": {"name": "x", "capacity": 900, "location": {"lat": 36.8001, "lon": 10.18}}, "classification": {"family": "erp", "category": 2},
             "hazmat": [{"name": "غاز", "un_number": "1965", "quantity": 2.50, "unit": "t"}], "team": [{"full_name": "سامي", "team_role": "representative"}],
             "features": []}
        ch = M.certificate_changes(a, b)
        self.assertEqual([(s, f) for s, f, _, _ in ch], [("building", "capacity"), ("classification", "category"), ("hazmat", "items"), ("evacuation", "points")])
        self.assertIn("المواد الخطرة · المواد: — ← غاز (UN 1965): 2.5 t", M.changes_text(ch))
        keys = [k for k, _, _ in M.prevention_checklist(b)]
        self.assertEqual(keys[:4], ["building.capacity", "building.floors", "building.height_m", "building.address"])
        self.assertIn("hazmat.0", keys)
        self.assertEqual(keys[-6:], [f"site.{k}" for k, _ in M.SITE_CHECKS])
        self.assertEqual([M.reservation_state(d, False, False, d), M.reservation_state(d, True, False, d), M.reservation_state(d, True, False, d + dt.timedelta(1)),
                          M.reservation_state(d, False, True, d + dt.timedelta(9))], ["open", "responded", "overdue", "lifted"])


class OrgsTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["orgs"]
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def setUp(self):
        hr.HrTest.setUp(self)
        r = self.c.post("/api/users", json={"name": "ممثل المعهد", "login": "rep@pc.tn", "password": "Room-2026-okay", "apps": self.KEYS, "room": "central"})
        self.assertEqual(r.status_code, 200, r.text)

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

    def ok(self, model, rid, name, **params):
        r = self.do(model, rid, name, **params)
        self.assertEqual(r.status_code, 200, r.text)

    def records(self, model, **params):
        return self.c.get(f"{A}{model}", params={"limit": 300, **params}).json()["records"]

    def put(self, model, rid, **vals):
        return self.c.put(f"{A}{model}/{rid}", json=vals)

    def tick(self, days=0):
        return self.P.run_crons(now=utcnow() + dt.timedelta(days=days), force=True)["orgs.tick"]

    def school(self):
        self.as_("tunis@pc.tn")
        return self.make("org", name="المعهد النموذجي بتونس", kind="education", identifier="1234567 a", capacity=400, floors=3, height_m=12,
                         receives_public="yes", lat=TUNIS[0], lon=TUNIS[1], contact_phone="71 123 456", login="rep@pc.tn", manager_phone="98111222")

    def ready(self, oid):
        """The registers that meet the six requirements of a category-3 building open to the public."""
        y = (today() - dt.timedelta(days=100)).isoformat()
        self.make("team", org_id=oid, full_name="سامي الطرابلسي", team_role="representative", last_training_on=y, phone="98 222 333")
        self.make("team", org_id=oid, full_name="هالة بن سالم", last_training_on=y)
        self.make("equipment", org_id=oid, kind="extinguisher", count=24, last_maintenance_on=y)
        self.assertEqual(self.put("org", oid, safety_file="yes", safety_plan="yes", evacuation_points=2).status_code, 200)

    # ------------------------------------------------------------------
    def test_registration_classification_and_scope(self):
        oid = self.school()
        self.assertEqual(self.new("org", name="x", identifier="1234567A").status_code, 409)  # the same identifier
        self.assertEqual(self.new("org", name="x", identifier="12A").status_code, 400)
        self.assertEqual(self.new("org", name="x").status_code, 400)
        self.assertEqual(self.new("org", name="x", identifier="7654321B", lat=48.8, lon=2.3).status_code, 400)
        self.assertEqual(self.new("org", name="x", identifier="7654321B", governorate_id=self.gov["TN-12"]).status_code, 403)
        o = self.one("org", oid)
        self.assertEqual((o["identifier"], o["contact_phone"], o["status"], o["governorate_id"][1]), ("1234567A", "+21671123456", "pending_review", "تونس"))
        self.assertEqual((o["family"], o["category"], o["readiness"]), ("erp", 3, 0))
        self.assertEqual(o["sensitivity"], "0.6 · عموم أو فئات هشة")
        self.assertIn("مخطط السلامة", o["missing"])
        self.assertTrue(self.raw("SELECT manager_phone FROM orgs_org")[0][0].startswith("v1:"))
        # the representative sees his institution, and changes its registers once active; the room reviews
        self.as_("rep@pc.tn")
        self.assertEqual([r["id"] for r in self.records("org")], [oid])
        self.assertEqual(self.do("org", oid, "approve").status_code, 403)
        self.assertEqual(self.put("org", oid, login="x@pc.tn").status_code, 403)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("org"), [])
        self.as_("tunis@pc.tn")
        self.ok("org", oid, "approve")
        self.as_("rep@pc.tn")
        self.ready(oid)
        o = self.one("org", oid)
        self.assertEqual((o["readiness"], o["missing"]), (100, None))
        self.assertEqual(self.new("team", org_id=oid, full_name="ممثل ثانٍ", team_role="representative").status_code, 409)
        self.assertEqual(self.new("hazmat", org_id=oid, name="غاز", un_number="19", quantity=1).status_code, 400)
        self.assertEqual(self.new("hazmat", org_id=oid, name="غاز", quantity=0).status_code, 400)
        t = [r for r in self.records("team")]
        self.assertEqual({r["training_status"] for r in t}, {"valid"})
        self.assertTrue(self.raw("SELECT phone FROM orgs_team WHERE phone IS NOT NULL")[0][0].startswith("v1:"))
        # hazardous materials make it industrial, and a data sheet is required
        h = self.make("hazmat", org_id=oid, name="غاز البروبان", un_number="1978", quantity=2.5, unit="t")
        o = self.one("org", oid)
        self.assertEqual((o["family"], o["readiness"], o["missing"], o["sensitivity"]), ("industrial", 86, "بطاقات سلامة المواد الخطرة", "1.0 · مواد خطرة"))
        self.assertEqual(self.put("hazmat", h, sds="yes").status_code, 200)
        self.assertEqual(self.one("org", oid)["readiness"], 100)
        # maintenance overdue: the equipment is missing again
        e = self.records("equipment")[0]["id"]
        self.assertEqual(self.put("equipment", e, last_maintenance_on=(today() - dt.timedelta(days=400)).isoformat()).status_code, 200)
        self.assertEqual(self.one("equipment", e)["status"], "overdue")
        self.assertIn("معدات الإطفاء بصيانتها", self.one("org", oid)["missing"])
        # suspended: the representative changes nothing
        self.as_("tunis@pc.tn")
        self.ok("org", oid, "suspend", reason="مخالفات متكررة")
        self.as_("rep@pc.tn")
        self.assertEqual(self.put("org", oid, capacity=500).status_code, 409)
        self.as_("tunis@pc.tn")
        self.ok("org", oid, "reinstate")
        self.assertEqual(self.c.delete(f"{A}org/{oid}").status_code, 403)

    def test_certificate(self):
        oid = self.school()
        self.ok("org", oid, "approve")
        self.ready(oid)
        self.as_("rep@pc.tn")
        cid = self.make("certificate", org_id=oid)
        self.assertEqual(self.new("certificate", org_id=oid).status_code, 409)  # one in review
        c = self.one("certificate", cid)
        self.assertRegex(c["code"], r"^CS-\d{4}-0001$")
        self.assertRegex(c["fingerprint"], "^[0-9a-f]{64}$")
        self.assertIn("المعهد النموذجي بتونس (1234567A)", c["certified"])
        self.assertEqual(self.do("certificate", cid, "approve", valid_until=(today() + dt.timedelta(days=300)).isoformat()).status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("certificate", cid, "approve", valid_until=(today() + dt.timedelta(days=6 * 366)).isoformat()).status_code, 400)
        self.ok("certificate", cid, "approve", valid_until=(today() + dt.timedelta(days=3 * 365)).isoformat())
        self.assertEqual(self.one("org", oid)["certificate_state"], "valid")
        self.assertEqual(self.put("certificate", cid, valid_until="2040-01-01").status_code, 409)
        # what changed since it was certified
        self.as_("rep@pc.tn")
        self.assertEqual(self.put("org", oid, capacity=900).status_code, 200)
        self.ok("certificate", cid, "compare")
        c = self.one("certificate", cid)
        self.assertIn("البناية · طاقة الاستيعاب: 400 ← 900", c["changes"])
        self.assertIn("التصنيف · الصنف: 3 ← 2", c["changes"])
        self.assertEqual(self.one("org", oid)["certificate_state"], "changed")
        # a new request with something missing is not approved; a new approval supersedes the old one
        self.assertEqual(self.put("org", oid, safety_plan="no").status_code, 200)
        c2 = self.make("certificate", org_id=oid)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("certificate", c2, "approve", valid_until=(today() + dt.timedelta(days=365)).isoformat()).status_code, 409)
        self.ok("certificate", c2, "reject", reason="مخطط السلامة ناقص")
        self.as_("rep@pc.tn")
        self.put("org", oid, safety_plan="yes")
        c3 = self.make("certificate", org_id=oid)
        self.as_("tunis@pc.tn")
        self.ok("certificate", c3, "approve", valid_until=(today() + dt.timedelta(days=60)).isoformat())
        self.assertEqual(self.one("certificate", cid)["status"], "superseded")
        self.assertEqual(self.one("org", oid)["certificate_state"], "valid")
        # reminded once at 90 days and once at 30; expired after its end
        out = self.tick()
        self.assertEqual((out["reminded"], out["changed"]), (1, 0))
        self.assertEqual(self.tick()["reminded"], 0)
        self.assertEqual(self.tick(35)["reminded"], 1)
        self.assertEqual(self.tick(61)["expired"], 1)
        self.assertEqual(self.one("org", oid)["certificate_state"], "expired")
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("certificate"), [])

    def test_prevention_visit(self):
        oid = self.school()
        self.ok("org", oid, "approve")
        self.ready(oid)
        self.as_("rep@pc.tn")
        vid = self.make("visit", org_id=oid)
        self.assertEqual(self.new("visit", org_id=oid).status_code, 409)  # one open visit
        v = self.one("visit", vid)
        self.assertEqual((v["origin"], v["status"]), ("request", "requested"))
        self.assertEqual(self.do("visit", vid, "schedule", planned_on=today().isoformat()).status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("visit", vid, "schedule", planned_on=(today() - dt.timedelta(days=1)).isoformat()).status_code, 400)
        self.ok("visit", vid, "schedule", planned_on=today().isoformat(), inspector="النقيب كريم")
        self.assertEqual(self.do("visit", vid, "inspected").status_code, 409)  # start first
        self.ok("visit", vid, "start")
        f = {r["key"]: r for r in self.records("finding")}
        self.assertEqual(f["building.capacity"]["declared"], "400")
        self.assertEqual(f["safety_team.representative"]["declared"], "سامي الطرابلسي")
        self.assertEqual(f["site.exits"]["label"], "المخارج")
        self.assertEqual(self.do("visit", vid, "start").status_code, 409)
        self.assertEqual(self.put("finding", f["building.capacity"]["id"], result="conform").status_code, 200)
        self.assertEqual(self.put("finding", f["site.exits"]["id"], result="nonconform", observed="مخرج مغلق بالسلاسل").status_code, 200)
        self.as_("rep@pc.tn")
        self.assertEqual(self.records("finding"), [])  # read after the decision
        self.as_("tunis@pc.tn")
        self.ok("visit", vid, "inspected")
        v = self.one("visit", vid)
        self.assertEqual((v["conform"], v["nonconform"], v["suggested"]), (1, 1, "approved_with_reservations"))
        self.assertEqual(self.put("finding", f["site.signage"]["id"], result="conform").status_code, 409)
        self.assertEqual(self.do("visit", vid, "decide", decision="approved_with_reservations").status_code, 400)  # its reservations
        self.assertEqual(self.new("reservation", visit_id=vid, text="x", due_on=(today() + dt.timedelta(days=400)).isoformat()).status_code, 400)
        r = self.make("reservation", visit_id=vid, text="فتح المخرج الشمالي وإزالة السلاسل", due_on=(today() + dt.timedelta(days=15)).isoformat())
        r2 = self.make("reservation", visit_id=vid, text="تدريب على الإخلاء", due_on=(today() + dt.timedelta(days=30)).isoformat())
        self.assertEqual(self.do("visit", vid, "decide", decision="refused").status_code, 400)  # a reason, and no reservations
        self.ok("visit", vid, "decide", decision="approved_with_reservations", next_months=6)
        v = self.one("visit", vid)
        self.assertEqual((v["status"], v["next_visit_on"]), ("decided", M.add_months(today(), 6).isoformat()))
        # the institution answers, the room lifts; past its date, overdue
        self.as_("rep@pc.tn")
        self.assertEqual(len(self.records("finding")), len(f))
        self.ok("reservation", r, "respond", response="فُتح المخرج يوم المعاينة")
        self.assertEqual(self.do("reservation", r, "lift").status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("reservation", r, "respond", response="x").status_code, 403)
        self.ok("reservation", r, "lift")
        self.assertEqual(self.one("reservation", r)["state"], "lifted")
        self.assertEqual(self.tick(31)["overdue"], 1)
        self.assertEqual(self.one("reservation", r2)["state"], "overdue")
        # a visit scheduled by the room
        v2 = self.make("visit", org_id=oid, planned_on=(today() + dt.timedelta(days=5)).isoformat())
        self.assertEqual(self.one("visit", v2)["origin"], "scheduled")
        self.ok("visit", v2, "cancel", reason="تأجيل")

    def test_update_from_1_0_0_keeps_the_institutions(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "orgs"}).status_code, 200)
        src = self.w.dev / "addons_src" / "orgs"
        keep = self.w.tmp / "orgs-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "orgs-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["orgs"], by="t")
        self.assertEqual(P.installed()["orgs"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["orgs.org"]).values(name="مستشفى شارل نيكول", kind="hospital", governorate_id=self.gov["TN-11"],
                                                              phone="71 578 000", capacity=600))
            c.execute(sa.insert(P.tables["orgs.org"]).values(name="مصنع الحليب", kind="factory", phone="غير معروف"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("orgs", "2.0.0", "Yamen")
        P.update("orgs", "t")
        r = {x["name"]: x for x in self.records("org")}
        self.assertEqual((r["مستشفى شارل نيكول"]["kind"], r["مستشفى شارل نيكول"]["status"], r["مستشفى شارل نيكول"]["contact_phone"]), ("health", "active", "+21671578000"))
        self.assertEqual((r["مصنع الحليب"]["kind"], r["مصنع الحليب"]["contact_phone"], r["مصنع الحليب"]["family"]), ("industrial", None, "industrial"))
        self.assertEqual(r["مستشفى شارل نيكول"]["family"], "workplace")
        self.assertEqual(r["مستشفى شارل نيكول"]["readiness"], 0)
        self.as_("tunis@pc.tn")
        self.assertEqual([x["name"] for x in self.records("org")], ["مستشفى شارل نيكول"])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class OrgsTestPostgres(OrgsTest):
    KIND = "postgresql"
