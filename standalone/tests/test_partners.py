"""The depth of the partner bodies through the web API, on SQLite and PostgreSQL: the contact system kept by its room,
archived and restored; the rules' bodies for each new incident matched with the directory (governorate, national,
missing); confirming, adding, removing; the calls and their follow-up; the agreements and the signed automatic link with
its attempts; the governorate scope; and the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import json
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.env import utcnow
from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("partners_models_pure", Path(__file__).parent.parent / "addons_src" / "partners" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/partners."
O = "/api/m/opscentres."


class PartnersPureTest(unittest.TestCase):
    def test_rules_signature_and_payload(self):
        self.assertEqual(list(M.suggested_kinds("fire", "forest_fire")), ["police", "steg", "forests", "garde_nationale"])
        self.assertEqual(M.suggested_kinds("landslide", "building_collapse")["equipment"], ["الخبرة الجيوتقنية وحالة الطرقات", "تقييم الهيكل والتدعيم"])
        self.assertEqual(M.suggested_kinds("other", None), {})
        k = "ab" * 32
        self.assertEqual(M.sign(k, "1700000000", "{}"), M.sign(k, "1700000000", "{}"))
        self.assertNotEqual(M.sign(k, "1700000000", "{}"), M.sign(k, "1700000001", "{}"))
        inc = {"id": 4, "category": "fire", "lat": 36.8, "lon": 10.2, "severity": 3}
        self.assertNotIn("severity", M.payload(inc, {}))
        self.assertEqual(M.payload(inc, {"severity": True})["severity"], 3)
        with self.assertRaises(Exception):
            M.payload(inc, {"reporter": True})


class PartnersTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "partners"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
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

    def records(self, model, **params):
        return self.c.get(f"{A}{model}", params={"limit": 200, **params}).json()["records"]

    def incident(self, **vals):
        r = self.c.post(f"{O}incident", json={"name": "حريق غابة", "category": "fire", "classification": "forest_fire", "severity": 3,
                                              "lat": TUNIS[0], "lon": TUNIS[1], **vals})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def parties(self, incident):
        return {p["kind"]: p for p in self.records("party") if p["incident_id"][0] == incident}

    def tick(self, minutes=0):
        return self.P.run_crons(now=utcnow() + dt.timedelta(minutes=minutes), force=True)["partners.tick"]

    # ------------------------------------------------------------------
    def test_directory_suggestions_and_calls(self):
        self.as_("admin@pc.tn")
        nat_police = self.make("agency", name="الإدارة العامة للأمن الوطني", kind="police", phone="197")
        self.make("agency", name="الإدارة العامة للغابات", kind="forests", phone="71 891 141")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("agency", name="x", kind="steg", phone="abc").status_code, 400)
        steg = self.make("agency", name="الستاغ - إقليم تونس", kind="steg", phone="71 341 311")
        self.assertEqual(self.one("agency", steg)["governorate_id"][1], "تونس")  # its own governorate
        self.assertEqual(self.c.put(f"{A}agency/{nat_police}", json={"phone": "198"}).status_code, 403)  # the central room keeps it
        self.make("official", agency_id=steg, name="م. كريم", role="رئيس قسم الاستغلال", phone="+216 98 222 333", sequence=1)
        self.assertEqual(self.one("agency", steg)["officials_count"], 1)
        self.assertTrue(self.raw("SELECT phone FROM partners_official")[0][0].startswith("v1:"))
        # a new incident: the rules' bodies, matched with the directory
        rid = self.incident()
        p = self.parties(rid)
        self.assertEqual({k: (v["state"], v["agency_name"]) for k, v in p.items()}, {
            "police": ("suggested", "الإدارة العامة للأمن الوطني"), "steg": ("suggested", "الستاغ - إقليم تونس"),
            "forests": ("suggested", "الإدارة العامة للغابات"), "garde_nationale": ("missing", "الحرس الوطني")})
        self.assertEqual((p["garde_nationale"]["agency_phone"], p["steg"]["reasons"]), ("193", "قطع الغاز والكهرباء عن المباني المتضررة"))
        self.assertEqual(self.new("call", party_id=p["steg"]["id"], result="reached").status_code, 409)  # confirm first
        self.assertEqual(self.do("party", p["steg"]["id"], "confirm").status_code, 200)
        self.assertEqual(self.do("party", p["police"]["id"], "remove", reason="الطوق في مكانه").status_code, 200)
        self.assertEqual(self.new("party", incident_id=rid, agency_id=steg).status_code, 409)  # already informed
        self.assertEqual(self.c.put(f"{A}party/{p['steg']['id']}", json={"state": "informed"}).status_code, 409)
        # calls: the result, the promise, the expected arrival, a follow-up
        self.assertEqual(self.new("call", party_id=p["steg"]["id"], result="reached", follow_up_at=utcnow().isoformat()).status_code, 400)
        self.make("call", party_id=p["steg"]["id"], result="no_answer")
        self.assertEqual(self.one("party", p["steg"]["id"])["state"], "to_call")
        cid = self.make("call", party_id=p["steg"]["id"], result="reached", asked="قطع الكهرباء عن الحي", promised="فريق في الطريق",
                        eta_min=25, follow_up_at=(utcnow() + dt.timedelta(minutes=30)).isoformat())
        st = self.one("party", p["steg"]["id"])
        self.assertEqual((st["state"], st["calls_count"], st["last_result"], st["eta_min"]), ("informed", 2, "reached", 25))
        self.assertEqual(self.do("party", p["steg"]["id"], "remove").status_code, 409)  # called: stays in the history
        self.assertEqual(self.c.put(f"{A}call/{cid}", json={"promised": "x"}).status_code, 409)
        kinds = [m["body"] for m in self.c.get(f"{O}incident/{rid}/timeline").json() if m["kind"] == "liaison"]
        self.assertIn("مكالمة الستاغ - إقليم تونس: تم الاتصال — وُعد: فريق في الطريق — الوصول بعد 25 د", kinds)
        self.assertEqual(self.tick(10)["reminded"], 0)
        self.assertEqual(self.tick(31)["reminded"], 1)
        self.assertEqual(self.tick(32)["reminded"], 0)  # once
        self.assertEqual(self.c.put(f"{A}call/{cid}", json={"follow_up_done": "yes"}).status_code, 200)
        # another governorate sees none of it; national bodies are seen by all
        self.as_("ariana@pc.tn")
        self.assertEqual(self.parties(rid), {})
        self.assertEqual({r["name"] for r in self.records("agency")}, {"الإدارة العامة للأمن الوطني", "الإدارة العامة للغابات"})
        self.assertEqual(self.do("party", p["forests"]["id"], "confirm").status_code, 404)
        # archived, never deleted, restored as it was
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.delete(f"{A}agency/{steg}").status_code, 403)
        self.assertEqual(self.do("agency", steg, "archive", reason="تغيّر الإقليم").status_code, 200)
        self.assertEqual(self.new("party", incident_id=rid, agency_id=steg).status_code, 409)
        self.assertEqual(self.c.put(f"{A}agency/{steg}", json={"phone": "71000000"}).status_code, 409)
        self.assertEqual(self.do("agency", steg, "restore").status_code, 200)
        self.assertEqual(self.one("agency", steg)["officials_count"], 1)

    def test_agreements_and_the_signed_link(self):
        self.as_("admin@pc.tn")
        samu = self.make("agency", name="SAMU 01", kind="samu", phone="190")
        police = self.make("agency", name="الأمن الوطني", kind="police", phone="197")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("agreement", agency_id=samu, title="x").status_code, 403)
        self.assertEqual(self.records("agreement"), [])
        self.as_("admin@pc.tn")
        self.assertEqual(self.new("agreement", agency_id=samu, title="x", channel="two_way").status_code, 400)  # an endpoint
        g1 = self.make("agreement", agency_id=samu, title="اتفاقية الربط مع الإسعاف", channel="trial", share_reporter="yes",
                       expires_on=(dt.date.today() + dt.timedelta(days=365)).isoformat())
        g2 = self.make("agreement", agency_id=police, title="اتفاقية الربط مع الأمن", channel="notify", endpoint="https://link.police.example/cap",
                       ack_attempts=2)
        self.assertNotIn(self.one("agreement", g1)["key"], str(self.raw("SELECT key FROM partners_agreement")))  # encrypted at rest
        self.as_("tunis@pc.tn")
        rid = self.incident(category="chemical_leak", classification="industrial_leak")
        p = self.parties(rid)
        for k in ("samu", "police"):
            self.assertEqual(self.do("party", p[k]["id"], "confirm").status_code, 200)
        self.assertEqual(self.do("party", p["samu"]["id"], "share").status_code, 409)  # not signed yet: the phone only
        self.as_("admin@pc.tn")
        for g in (g1, g2):
            self.assertEqual(self.do("agreement", g, "sign_agreement", signed_on=dt.date.today().isoformat()).status_code, 200)
        key1 = self.one("agreement", g1)["key"]
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("party", p["samu"]["id"], "share", reason="تحديد مكان المصابين").status_code, 200)
        self.assertEqual(self.one("party", p["samu"]["id"])["share_state"], "acked")  # the trial partner answers [SIM]
        self.assertEqual(self.do("party", p["police"]["id"], "share").status_code, 200)
        self.as_("admin@pc.tn")
        x = {r["party_id"][0]: r for r in self.records("exchange")}
        msg = self.one("exchange", x[p["samu"]["id"]]["id"])
        self.assertEqual(msg["signature"], M.sign(key1, msg["timestamp"], msg["body"]))
        body = json.loads(msg["body"])["incident"]
        self.assertEqual((body["category"], body["reporter_reason"]), ("chemical_leak", "تحديد مكان المصابين"))
        self.assertNotIn("reporter_reason", json.loads(self.one("exchange", x[p["police"]["id"]]["id"])["body"])["incident"])
        self.assertEqual(self.new("exchange", party_id=p["samu"]["id"]).status_code, 409)
        # not acknowledged after the agreement's attempts: the room is asked to call
        self.assertEqual(self.tick(1)["call_now"], 0)
        self.assertEqual(self.tick(2)["call_now"], 1)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.one("party", p["police"]["id"])["share_state"], "call_now")
        self.assertIn("لم تُقرّ الأمن الوطني بالمشاركة: اتصل بها",
                      [m["body"] for m in self.c.get(f"{O}incident/{rid}/timeline").json()])
        self.assertEqual(self.records("exchange"), [])  # the messages are the central room's
        # an expired agreement falls back to the phone
        self.as_("admin@pc.tn")
        with self.P.engine.begin() as c:
            c.execute(sa.text(f"UPDATE partners_agreement SET expires_on = '2020-01-01' WHERE id = {g2}"))
        self.assertEqual(self.tick(5)["expired"], 1)
        self.assertEqual(self.one("agreement", g2)["state"], "expired")
        self.assertEqual(self.do("party", p["police"]["id"], "share").status_code, 409)

    def test_update_from_1_0_0_keeps_bodies_and_agreements(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "partners"}).status_code, 200)
        src = self.w.dev / "addons_src" / "partners"
        keep = self.w.tmp / "partners-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "partners-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["partners"], by="t")
        self.assertEqual(P.installed()["partners"], "1.0.0")
        with P.engine.begin() as c:
            aid = c.execute(sa.insert(P.tables["partners.agency"]).values(name="وزارة الداخلية", kind="security", phone="71333000")).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["partners.agreement"]).values(agency_id=aid, title="اتفاقية التنسيق", signed_on=dt.date(2024, 3, 1),
                                                                       expires_on=dt.date(2028, 3, 1)))
            c.execute(sa.insert(P.tables["partners.agreement"]).values(agency_id=aid, title="مشروع اتفاقية"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("partners", "2.0.0", "Yamen")
        P.update("partners", "t")
        self.assertEqual(self.raw("SELECT name, kind, active FROM partners_agency"), [("وزارة الداخلية", "police", "yes")])
        self.assertEqual(self.raw("SELECT title, state, channel FROM partners_agreement ORDER BY id"),
                         [("اتفاقية التنسيق", "signed", "phone"), ("مشروع اتفاقية", "draft", "phone")])
        self.assertRegex(self.records("agreement")[0]["key"], "^[0-9a-f]{64}$")
        rid = self.incident(category="sos", classification=None)
        self.assertEqual(self.parties(rid)["police"]["agency_name"], "وزارة الداخلية")


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class PartnersTestPostgres(PartnersTest):
    KIND = "postgresql"
