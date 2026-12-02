"""The depth of the citizens system through the web API, on SQLite and PostgreSQL: the volunteer's declaration and its
review; the location consent, the exact position kept to the volunteer and the readiness; the call-out around an
incident and its answers on the incident's timeline; the doctors, their review again and the medical committee; the
periodic ends; and the update 1.0.0 -> 2.0.0.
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

_spec = importlib.util.spec_from_file_location("citizens_models_pure", Path(__file__).parent.parent / "addons_src" / "citizens" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/citizens."
O = "/api/m/opscentres."


class CitizensPureTest(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(M.normalize_list(["search_rescue", "الإسعافات الأولية", "x"], M.SKILLS), ("الإسعافات الأولية، البحث والإنقاذ", ["x"]))
        self.assertEqual(M.normalize_list("الغوص، first_aid", M.SKILLS)[0], "الإسعافات الأولية، الغوص")
        self.assertEqual(M.keys_of("الإسعافات الأولية، أخرى", M.SKILLS), ["first_aid", "other"])
        d = dt.date(2026, 6, 1)
        self.assertEqual([M.period_error(d, None, d), M.period_error(d, d - dt.timedelta(1), d) is not None,
                          M.period_error(d + dt.timedelta(400), None, d) is not None, M.period_error(d, d + dt.timedelta(731), d) is not None],
                         [None, True, True, True])
        now = dt.datetime(2026, 6, 1, 20, 0)
        self.assertEqual(M.ready_until(now, 12, dt.date(2026, 6, 1)), dt.datetime(2026, 6, 1, 23, 0))  # midnight in Tunis
        self.assertEqual(M.ready_until(now, 2, None), dt.datetime(2026, 6, 1, 22, 0))
        self.assertEqual([M.coarse_distance(x) for x in (130, 480, 1234)], [150, 500, 1200])
        self.assertEqual(M.coarse_point(36.80654, 10.18153), (36.807, 10.182))
        self.assertTrue(M.in_tunisia(*TUNIS) and not M.in_tunisia(48.85, 2.35))
        self.assertAlmostEqual(M.distance_m(36.8, 10.18, 36.81, 10.18), 1112, delta=3)
        old = {"status": "approved", "kind": "volunteer", "licence_no": "A1", "cp_staff_no": None, "governorate_id": 1, "specialties": "طب عام"}
        self.assertEqual([M.doctor_needs_review(old, {**old, "workplace": "x"}), M.doctor_needs_review(old, {**old, "licence_no": "A2"}),
                          M.doctor_needs_review({**old, "status": "withdrawn"}, old)], [False, True, True])
        c = [{"id": i, "distance": 100 * (5 - i), "busy": i == 4} for i in range(5)]
        self.assertEqual([x["id"] for x in M.pick(c, 1)], [3, 2])
        self.assertEqual(M.normalize_phone("98 111 222"), "+21698111222")


class CitizensTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "citizens"]
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def setUp(self):
        hr.HrTest.setUp(self)
        for login in ("vol1@pc.tn", "vol2@pc.tn", "doc1@pc.tn", "doc2@pc.tn"):
            r = self.c.post("/api/users", json={"name": login.split("@")[0], "login": login, "password": "Room-2026-okay", "apps": ["citizens"]})
            self.assertEqual(r.status_code, 200, r.text)
        self.today = (utcnow() + dt.timedelta(hours=1)).date().isoformat()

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
        return self.c.get(f"{A}{model}", params={"limit": 200, **params}).json()["records"]

    def put(self, model, rid, **vals):
        return self.c.put(f"{A}{model}/{rid}", json=vals)

    def tick(self, hours=0):
        return self.P.run_crons(now=utcnow() + dt.timedelta(hours=hours), force=True)["citizens.tick"]

    def volunteer(self, login, lat, lon, skills=("first_aid",)):
        """A volunteer of Tunis, approved, consenting, at his position, ready for 3 hours."""
        self.as_(login)
        v = self.make("volunteer", name=f"متطوع {login[:4]}", governorate_id=self.gov["TN-11"], skills=list(skills), period_from=self.today,
                      phone="98 111 222")
        self.as_("tunis@pc.tn")
        self.ok("volunteer", v, "approve")
        self.as_(login)
        self.ok("volunteer", v, "give_consent")
        self.make("presence", lat=lat, lon=lon, accuracy_m=15)
        self.ok("volunteer", v, "ready", hours=3)
        return v

    # ------------------------------------------------------------------
    def test_volunteer_review_consent_and_readiness(self):
        self.as_("vol1@pc.tn")
        self.assertEqual(self.new("volunteer", name="x", governorate_id=self.gov["TN-11"], skills=["juggling"], period_from=self.today).status_code, 400)
        self.assertEqual(self.new("volunteer", name="x", governorate_id=self.gov["TN-11"], skills=["first_aid"], period_from="2020-01-01",
                                  period_to="2019-01-01").status_code, 400)
        v = self.make("volunteer", name="سامي", governorate_id=self.gov["TN-11"], skills=["search_rescue", "first_aid", "other"], other_skill="تسلق",
                      period_from=self.today, phone="98 111 222", notes="متوفر ليلا")
        x = self.one("volunteer", v)
        self.assertEqual((x["status"], x["login"], x["skills"], x["phone"]), ("pending", "vol1@pc.tn", "الإسعافات الأولية، البحث والإنقاذ، أخرى", "+21698111222"))
        self.assertTrue(self.raw("SELECT notes FROM citizens_volunteer")[0][0].startswith("v1:"))
        self.assertEqual(self.new("volunteer", name="y", governorate_id=self.gov["TN-11"], skills=["diving"], period_from=self.today).status_code, 409)
        self.assertEqual(self.do("volunteer", v, "approve").status_code, 403)
        self.as_("vol2@pc.tn")
        self.assertEqual(self.records("volunteer"), [])
        self.assertEqual(self.c.get(f"{A}volunteer/{v}").status_code, 404)
        # the room of his governorate reviews; another room never sees him
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("volunteer"), [])
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("volunteer", v, "reject").status_code, 400)
        self.ok("volunteer", v, "approve")
        # readiness: the consent, then the position, then the hours
        self.as_("vol1@pc.tn")
        self.assertEqual(self.do("volunteer", v, "ready", hours=3).status_code, 409)
        self.assertEqual(self.new("presence", lat=TUNIS[0], lon=TUNIS[1]).status_code, 409)
        self.ok("volunteer", v, "give_consent")
        self.assertEqual(self.do("volunteer", v, "ready", hours=3).status_code, 409)  # no position yet
        self.assertEqual(self.new("presence", lat=48.85, lon=2.35).status_code, 400)
        p = self.make("presence", lat=36.80654, lon=10.18153, accuracy_m=10)
        self.assertEqual(self.new("presence", lat=TUNIS[0], lon=TUNIS[1]).status_code, 409)
        self.assertEqual(self.put("presence", p, lat=36.81).status_code, 429)
        self.assertEqual(self.do("volunteer", v, "ready", hours=99).status_code, 400)
        self.ok("volunteer", v, "ready", hours=3)
        x = self.one("volunteer", v)
        self.assertEqual((x["lat"], x["lon"]), (36.807, 10.182))
        self.assertIsNotNone(x["ready_until"])
        # the exact position: the volunteer only, never the rooms nor the administrator
        for login in ("tunis@pc.tn", "admin@pc.tn"):
            self.as_(login)
            self.assertEqual(self.records("presence"), [])
            self.assertEqual(self.c.get(f"{A}presence/{p}").status_code, 404)
        # withdrawing the consent drops the position and ends the readiness
        self.as_("vol1@pc.tn")
        self.ok("volunteer", v, "withdraw_consent")
        x = self.one("volunteer", v)
        self.assertEqual((x["ready_until"], x["lat"], x["location_consent"]), (None, None, "no"))
        self.assertEqual(self.raw("SELECT count(*) FROM citizens_presence"), [(0,)])
        # new skills once approved: reviewed again
        self.assertEqual(self.put("volunteer", v, skills=["diving"]).status_code, 200)
        self.assertEqual((self.one("volunteer", v)["status"], self.one("volunteer", v)["other_skill"]), ("pending", None))
        self.as_("tunis@pc.tn")
        self.ok("volunteer", v, "approve")
        self.ok("volunteer", v, "suspend", reason="غياب متكرر")
        self.as_("vol1@pc.tn")
        self.assertEqual(self.put("volunteer", v, notes="x").status_code, 409)
        self.as_("tunis@pc.tn")
        self.ok("volunteer", v, "reinstate")
        self.assertEqual([r["decision"] for r in self.records("review")], ["reinstate", "suspend", "approve", "review_again", "approve"])
        self.assertEqual(self.c.delete(f"{A}volunteer/{v}").status_code, 403)
        self.as_("vol1@pc.tn")
        self.ok("volunteer", v, "withdraw")
        self.assertEqual(len(self.records("review")), 6)  # his own decisions
        # a room registers a volunteer of its governorate only
        self.as_("ariana@pc.tn")
        self.assertEqual(self.new("volunteer", name="z", governorate_id=self.gov["TN-11"], skills=["diving"], period_from=self.today).status_code, 403)
        self.assertEqual(self.new("volunteer", name="z", governorate_id=self.gov["TN-12"], skills=["diving"], period_from=self.today).status_code, 200)

    def test_callout_around_an_incident(self):
        v1 = self.volunteer("vol1@pc.tn", TUNIS[0] + 0.01, TUNIS[1])       # ~1.1 km
        v2 = self.volunteer("vol2@pc.tn", TUNIS[0] + 0.3, TUNIS[1])        # ~33 km
        self.as_("tunis@pc.tn")
        r = self.c.post(f"{O}incident", json={"name": "انهيار بناية بباب سويقة", "category": "sos", "severity": 3, "lat": TUNIS[0], "lon": TUNIS[1]})
        self.assertEqual(r.status_code, 200, r.text)
        inc = r.json()["id"]
        self.assertEqual(self.new("callout", incident_id=inc, skill="diving", requested=1, radius_km=5).status_code, 409)
        co = self.make("callout", incident_id=inc, skill="first_aid", requested=1, radius_km=5, message="الالتحاق بنقطة التجمع أمام الجامع")
        x = self.one("callout", co)
        self.assertEqual((x["status"], x["sent"], x["governorate_id"][1]), ("open", 1, "تونس"))
        self.assertRegex(x["ref"], r"^CO-\d{4}-0001$")
        t = self.records("target", f_callout_id=co)
        self.assertEqual([(r["volunteer_id"][0], r["distance_m"], r["status"]) for r in t], [(v1, 1100, "sent")])
        tid = t[0]["id"]
        for login in ("admin@pc.tn", "ariana@pc.tn"):
            self.as_(login)
            self.assertIn(self.new("callout", incident_id=inc, skill="first_aid", requested=1, radius_km=5).status_code, (403, 404))
        # the volunteer answers: accepts with his minutes; the call-out is filled
        self.as_("vol2@pc.tn")
        self.assertEqual(self.records("callout"), [])
        self.assertEqual(self.do("target", tid, "accept", eta_minutes=5).status_code, 404)
        self.as_("vol1@pc.tn")
        self.assertEqual([r["ref"] for r in self.records("callout")], [x["ref"]])
        self.assertEqual(self.do("target", tid, "accept").status_code, 400)
        self.ok("target", tid, "accept", eta_minutes=12)
        self.as_("tunis@pc.tn")
        self.assertEqual((self.one("callout", co)["status"], self.one("callout", co)["accepted"]), ("filled", 1))
        # busy elsewhere: not called again while engaged
        self.assertEqual(self.new("callout", incident_id=inc, skill="first_aid", requested=1, radius_km=50).json().get("id") is not None, True)
        co2 = self.records("callout")[0]["id"]
        self.assertEqual([r["volunteer_id"][0] for r in self.records("target", f_callout_id=co2)], [v2])
        self.ok("callout", co2, "cancel", reason="اكتمل العدد")
        self.assertEqual(self.records("target", f_callout_id=co2)[0]["status"], "expired")
        self.assertEqual(self.put("callout", co2, message="x").status_code, 409)
        # he withdraws: open again; accepts again; the room marks the arrival
        self.as_("vol1@pc.tn")
        self.ok("target", tid, "decline")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.one("callout", co)["status"], "open")
        self.assertEqual(self.do("target", tid, "arrived").status_code, 409)
        self.as_("vol1@pc.tn")
        self.ok("target", tid, "accept", eta_minutes=8)
        self.assertEqual(self.do("target", tid, "arrived").status_code, 403)
        self.as_("tunis@pc.tn")
        self.ok("target", tid, "arrived")
        self.ok("callout", co, "close")
        tl = [e["body"] for e in self.c.get(f"{O}incident/{inc}/timeline").json() if e.get("kind") == "callout"]
        self.assertTrue(any("نداء متطوعين CO-" in b for b in tl))
        self.assertTrue(any("قبل نداء" in b and "12 د" in b for b in tl))
        self.assertTrue(any("وصل إلى المكان" in b for b in tl))
        self.assertTrue(any("أُغلق" in b for b in tl))
        # the readiness ends by itself
        self.assertEqual(self.tick(hours=4)["ready"], 2)
        self.assertIsNone(self.one("volunteer", v1)["ready_until"])

    def test_doctors_and_committee(self):
        self.as_("doc1@pc.tn")
        base = {"name": "د. ليلى", "workplace": "مستشفى الرابطة", "governorate_id": self.gov["TN-11"], "terms": "yes", "licence_no": "CNOM-1234"}
        self.assertEqual(self.new("doctor", **base, kind="civil_protection", specialties=["emergency_medicine"]).status_code, 400)
        self.assertEqual(self.new("doctor", **{**base, "terms": "no"}, specialties=["emergency_medicine"]).status_code, 400)
        d1 = self.make("doctor", **base, kind="civil_protection", specialties=["emergency_medicine", "طب عام"], cp_unit="الإدارة الجهوية بتونس",
                       cp_staff_no="PC-778")
        self.assertEqual(self.one("doctor", d1)["specialties"], "طب عام، طب الاستعجالي")
        self.assertTrue(self.raw("SELECT licence_no FROM citizens_doctor")[0][0].startswith("v1:"))
        self.assertEqual(self.do("doctor", d1, "available", hours=4).status_code, 409)
        self.as_("tunis@pc.tn")
        self.ok("doctor", d1, "approve")
        self.as_("doc1@pc.tn")
        self.ok("doctor", d1, "available", hours=4)
        self.assertEqual(self.put("doctor", d1, workplace="مستشفى شارل نيكول").status_code, 200)
        self.assertEqual(self.one("doctor", d1)["status"], "approved")  # the workplace was not checked
        self.assertEqual(self.put("doctor", d1, specialties=["anesthesia_icu"]).status_code, 200)
        x = self.one("doctor", d1)
        self.assertEqual((x["status"], x["available_until"]), ("pending", None))
        self.as_("tunis@pc.tn")
        self.ok("doctor", d1, "approve")
        self.assertEqual(self.do("doctor", d1, "appoint", months=6).status_code, 403)  # the administrator's
        # the committee: the administrator appoints, never himself, within the seats
        self.as_("doc2@pc.tn")
        d2 = self.make("doctor", **{**base, "name": "د. كريم", "licence_no": "CNOM-99"}, kind="volunteer", specialties=["pediatrics"])
        self.as_("admin@pc.tn")
        self.ok("doctor", d2, "approve")
        self.assertEqual(self.do("doctor", d2, "appoint", months=6).status_code, 409)  # not Civil Protection
        self.ok("doctor", d1, "appoint", months=6)
        x = self.one("doctor", d1)
        self.assertIsNotNone(x["committee_since"])
        self.ok("doctor", d1, "appoint", months=12)  # a renewal
        me = self.make("doctor", **{**base, "name": "المدير", "login": "admin@pc.tn"}, kind="civil_protection", specialties=["toxicology"],
                       cp_unit="الإدارة العامة", cp_staff_no="PC-1")
        self.ok("doctor", me, "approve")
        self.assertEqual(self.do("doctor", me, "appoint", months=6).status_code, 403)
        self.assertEqual(self.c.put("/api/settings/citizens", json={"committee_max": 1}).status_code, 200)
        self.as_("tunis@pc.tn")
        d3 = self.make("doctor", **{**base, "name": "د. هالة", "login": None, "licence_no": "CNOM-7"}, kind="civil_protection",
                       specialties=["toxicology"], cp_unit="وحدة باردو", cp_staff_no="PC-9")
        self.ok("doctor", d3, "approve")
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("doctor", d3, "appoint", months=6).status_code, 409)  # full
        self.assertEqual(self.do("doctor", d1, "revoke").status_code, 400)
        self.ok("doctor", d1, "revoke", reason="طلب الإعفاء")
        self.ok("doctor", d3, "appoint", months=1)
        self.assertEqual([r["decision"] for r in self.records("review", f_doctor_id=d3)], ["appoint", "approve"])
        # the terms end by themselves
        self.assertEqual(self.tick(hours=24 * 31)["committee"], 1)
        self.assertIsNone(self.one("doctor", d3)["committee_until"])
        # withdrawing clears his numbers, the decisions stay
        self.as_("doc1@pc.tn")
        self.ok("doctor", d1, "withdraw")
        self.assertEqual(self.raw(f"SELECT licence_no, cp_staff_no, status FROM citizens_doctor WHERE id = {d1}"), [(None, None, "withdrawn")])
        self.assertEqual(len(self.records("review")), 7)

    def test_update_from_1_0_0(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "citizens"}).status_code, 200)
        src = self.w.dev / "addons_src" / "citizens"
        keep = self.w.tmp / "citizens-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "citizens-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["citizens"], by="t")
        self.assertEqual(P.installed()["citizens"], "1.0.0")
        tn = self.gov["TN-11"]
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["citizens.volunteer"]).values(name="منير", phone="22 333 444", governorate_id=tn, skills="إسعاف وإنقاذ", available=True))
            c.execute(sa.insert(P.tables["citizens.volunteer"]).values(name="ريم", governorate_id=tn, skills="رسم"))
            c.execute(sa.insert(P.tables["citizens.doctor"]).values(name="د. سلمى", specialty="طب الأطفال", governorate_id=tn))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("citizens", "2.0.0", "Yamen")
        P.update("citizens", "t")
        v = {r["name"]: r for r in self.records("volunteer")}
        self.assertEqual((v["منير"]["status"], v["منير"]["skills"], v["منير"]["phone"]), ("approved", "الإسعافات الأولية، البحث والإنقاذ", "+21622333444"))
        self.assertEqual((v["ريم"]["skills"], self.one("volunteer", v["ريم"]["id"])["other_skill"]), ("أخرى", "رسم"))
        d = self.records("doctor")[0]
        self.assertEqual((d["status"], d["specialties"], d["kind"]), ("pending", "طب الأطفال", "volunteer"))
        self.as_("tunis@pc.tn")
        self.ok("doctor", d["id"], "approve")


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class CitizensTestPostgres(CitizensTest):
    KIND = "postgresql"
