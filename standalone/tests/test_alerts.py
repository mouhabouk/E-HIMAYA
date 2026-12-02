"""The depth of the alerts system through the web API, on SQLite and PostgreSQL: the informational notice and the
geographic alert, their area and the room's scope; four eyes and the emergency override; the disaster level; the
delivery to the citizens' inbox; the CAP 1.2 export; the cancellation and the expiry; and the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import shutil
import unittest
import xml.etree.ElementTree as ET
from pathlib import Path

import sqlalchemy as sa

from ehimaya.env import utcnow
from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("alerts_models_pure", Path(__file__).parent.parent / "addons_src" / "alerts" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/alerts."
C = "/api/m/citizens."
NS = {"c": "urn:oasis:names:tc:emergency:cap:1.2"}


class AlertsPureTest(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(M.normalize_channels(["sms", "التطبيق", "fax"]), ("التطبيق، رسائل قصيرة", ["fax"]))
        self.assertEqual(M.channel_keys("التطبيق، البريد"), ["push", "email"])
        self.assertEqual(M.proposed("flood"), ("Expected", "Likely", "Prepare"))
        self.assertEqual(M.proposed("wind", None, "Observed"), ("Expected", "Observed", "Monitor"))
        now = dt.datetime(2026, 6, 1, 10)
        self.assertEqual([M.expiry_error(now, now + dt.timedelta(days=2), 7), M.expiry_error(now, now, 7) is not None,
                          M.expiry_error(now, now + dt.timedelta(days=8), 7) is not None], [None, True, True])
        self.assertEqual([M.four_eyes("b", ("a", "a"), None), M.four_eyes("a", ("a", "c"), None), M.four_eyes("a", ("a", "a"), "عاجل"),
                          M.four_eyes("a", ("a", "a"), "فيضان يداهم الحي الآن")], ["second", "need_second", "short_reason", "alone"])
        self.assertEqual(M.cap_time(now), "2026-06-01T11:00:00+01:00")
        xml = M.render_cap({"identifier": "TN-ONPC-A-1-alert", "msg_type": "Alert", "status": "Test", "sent": now, "expires": now + dt.timedelta(hours=6),
                            "severity": "high", "hazard": "flood", "kind_category": "weather", "urgency": "Expected", "certainty": "Likely",
                            "response": "Prepare", "headline": {"ar": "فيضان", "fr": "Inondation"}, "description": {"ar": "ارتفاع الوادي", "fr": ""},
                            "instruction": {"ar": "ابتعدوا عن الأودية", "fr": None}, "area_desc": "ولاية نابل", "circle": (36.4, 10.7, 5),
                            "geocodes": [("ISO3166-2", "TN-21")]})
        root = ET.fromstring(xml.split("\n", 1)[1])
        self.assertEqual([i.find("c:language", NS).text for i in root.findall("c:info", NS)], ["ar-TN", "fr-TN"])
        self.assertEqual((root.find("c:info/c:severity", NS).text, root.find("c:info/c:category", NS).text,
                          root.find("c:info/c:area/c:circle", NS).text), ("Severe", "Met", "36.40000,10.70000 5"))
        self.assertIsNotNone(root.find("c:note", NS))


class AlertsTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "citizens", "alerts"]
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def setUp(self):
        hr.HrTest.setUp(self)
        for login, room in (("tunis2@pc.tn", "TN-11"), ("vol1@pc.tn", None), ("vol2@pc.tn", None)):
            apps = ["citizens", "alerts"] if room is None else self.KEYS
            r = self.c.post("/api/users", json={"name": login.split("@")[0], "login": login, "password": "Room-2026-okay", "apps": apps,
                                                **({"room": room} if room else {})})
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
        return self.P.run_crons(now=utcnow() + dt.timedelta(hours=hours), force=True)["alerts.tick"]

    def citizens(self):
        """Two approved volunteers: one of Tunis, one of Ariana."""
        ids = []
        for login, code in (("vol1@pc.tn", "TN-11"), ("vol2@pc.tn", "TN-12")):
            self.as_(login)
            r = self.c.post(f"{C}volunteer", json={"name": login[:4], "governorate_id": self.gov[code], "skills": ["first_aid"],
                                                   "period_from": self.today, "phone": "98 111 222"})
            self.assertEqual(r.status_code, 200, r.text)
            ids.append(r.json()["id"])
        self.as_("admin@pc.tn")
        for v in ids:
            self.assertEqual(self.c.post(f"{C}volunteer/{v}/do/approve", json={}).status_code, 200)
        return ids

    def alert(self, **kw):
        exp = (utcnow() + dt.timedelta(hours=12)).isoformat()
        return {"kind": "alert", "title": "فيضان وادي مجردة", "body": "ارتفاع منسوب الوادي", "instruction": "ابتعدوا عن ضفاف الوادي",
                "title_fr": "Crue de la Medjerda", "channels": ["push", "sms"], "severity": "high", "category": "weather", "hazard": "flood",
                "area": "governorate", "governorate_id": self.gov["TN-11"], "expires_at": exp, **kw}

    # ------------------------------------------------------------------
    def test_alert_four_eyes_delivery_and_cap(self):
        self.citizens()
        self.as_("vol1@pc.tn")
        self.assertEqual(self.new("message", **self.alert()).status_code, 403)
        self.assertEqual(self.records("message"), [])
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("message", **self.alert(governorate_id=self.gov["TN-12"])).status_code, 403)  # not its governorate
        self.assertEqual(self.new("message", **self.alert(area="national")).status_code, 403)
        self.assertEqual(self.new("message", **self.alert(expires_at=(utcnow() + dt.timedelta(days=9)).isoformat())).status_code, 400)
        self.assertEqual(self.new("message", **self.alert(channels=["fax"])).status_code, 400)
        self.assertEqual(self.new("message", **self.alert(area="circle", lat=48.85, lon=2.35, radius_km=5)).status_code, 400)
        m = self.make("message", **self.alert())
        self.assertEqual(self.put("message", m, body="ارتفاع منسوب الوادي وفيضان الضفاف").status_code, 200)
        x = self.one("message", m)
        self.assertEqual((x["status"], x["version"], x["channels"], x["audience"]), ("draft", 2, "التطبيق، رسائل قصيرة", "all"))
        # four eyes: its author does not publish it alone without an emergency reason
        self.assertEqual(self.do("message", m, "publish").status_code, 403)
        self.assertEqual(self.do("message", m, "publish", emergency_reason="عاجل").status_code, 400)
        self.as_("tunis2@pc.tn")
        self.ok("message", m, "publish")
        x = self.one("message", m)
        self.assertEqual((x["status"], x["single_reviewer"], x["cap_urgency"], x["cap_response"]), ("published", "no", "Expected", "Prepare"))
        self.assertEqual(self.put("message", m, body="x").status_code, 409)
        self.assertEqual(self.do("message", m, "acknowledge").status_code, 409)
        # the room of Ariana sees nothing of Tunis's alert; the central room sees it
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("message"), [])
        # delivery: the citizens of Tunis only, in their inbox and by SMS
        self.assertEqual(self.tick()["delivered"], 2)
        self.as_("tunis@pc.tn")
        self.assertEqual(sorted((d["channel"], d["status"], d["recipients"]) for d in self.records("dispatch")), [("push", "done", 1), ("sms", "done", 1)])
        self.assertEqual(self.one("message", m)["recipients"], 1)
        self.as_("vol2@pc.tn")
        self.assertEqual(self.records("receipt"), [])
        self.as_("vol1@pc.tn")
        rc = self.records("receipt")
        self.assertEqual([r["message_id"][1] for r in rc], ["فيضان وادي مجردة"])
        self.ok("receipt", rc[0]["id"], "mark_read")
        self.assertEqual(self.do("receipt", rc[0]["id"], "mark_read").status_code, 409)
        # the CAP message, kept as built
        self.as_("tunis@pc.tn")
        cap = self.records("cap")
        self.assertEqual([(c["msg_type"], c["status"]) for c in cap], [("Alert", "Test")])
        xml = self.one("cap", cap[0]["id"])["xml"]
        root = ET.fromstring(xml.split("\n", 1)[1])
        self.assertEqual((root.find("c:identifier", NS).text, root.find("c:info/c:area/c:geocode/c:value", NS).text),
                         (f"TN-ONPC-A-{m}-alert", "TN-11"))
        self.assertEqual(self.put("cap", cap[0]["id"], headline="x").status_code, 409)
        # cancelled: the phones are told it is lifted, and a CAP Cancel referencing the alert
        self.ok("message", m, "cancel")
        self.tick()
        self.assertIsNotNone(self.raw(f"SELECT lifted_at FROM alerts_receipt WHERE message_id = {m}")[0][0])
        c2 = [c for c in self.records("cap") if c["msg_type"] == "Cancel"][0]
        root = ET.fromstring(self.one("cap", c2["id"])["xml"].split("\n", 1)[1])
        self.assertIn(f"TN-ONPC-A-{m}-alert", root.find("c:references", NS).text)
        self.assertEqual(root.find("c:info/c:responseType", NS).text, "AllClear")

    def test_emergency_override_disaster_and_expiry(self):
        self.as_("admin@pc.tn")
        m = self.make("message", **self.alert(area="national", hazard="forest_fire", category="hazard"))
        self.ok("message", m, "publish", emergency_reason="حريق يقترب من المساكن الآن")
        x = self.one("message", m)
        self.assertEqual((x["single_reviewer"], x["cap_urgency"], x["cap_response"]), ("yes", "Immediate", "Avoid"))
        self.assertEqual(self.do("message", m, "acknowledge").status_code, 403)  # its author
        self.as_("tunis@pc.tn")
        self.assertEqual([r["id"] for r in self.records("message")], [m])  # a national alert reaches every room
        self.assertEqual(self.do("message", m, "acknowledge").status_code, 403)  # out of a regional room's scope
        self.as_("tunis2@pc.tn")
        self.assertEqual(self.do("message", m, "acknowledge").status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.put("/api/settings/alerts", json={"four_eyes": 0}).status_code, 200)
        # an informational notice is suspended where the level is «disaster»; an alert is not
        lv = self.c.get("/api/m/opscentres.level", params={"f_governorate_id": self.gov["TN-11"]}).json()["records"][0]["id"]
        self.assertEqual(self.c.post(f"/api/m/opscentres.level/{lv}/state", json={"state": "disaster", "note": "فيضانات"}).status_code, 200)
        info = self.make("message", kind="info", title="يوم الحماية المدنية", body="أبواب مفتوحة", topic="world_day", audience="all",
                         area="governorate", governorate_id=self.gov["TN-11"], channels=["push"])
        self.assertEqual(self.do("message", info, "publish").status_code, 409)
        self.assertEqual(self.new("message", kind="info", title="x", body="y", topic="other", area="governorate", governorate_id=self.gov["TN-11"],
                                  audience="user").status_code, 400)
        a2 = self.make("message", **self.alert())
        self.ok("message", a2, "publish")
        # a draft is deleted; a published message is kept
        self.ok("message", info, "delete_draft")
        self.assertEqual(self.do("message", a2, "delete_draft").status_code, 409)
        self.assertEqual(self.c.delete(f"{A}message/{a2}").status_code, 403)
        # the alerts end by themselves
        self.assertEqual(self.tick(hours=13)["expired"], 2)
        self.assertEqual(self.one("message", a2)["status"], "expired")

    def test_update_from_1_0_0(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "alerts"}).status_code, 200)
        src = self.w.dev / "addons_src" / "alerts"
        keep = self.w.tmp / "alerts-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "alerts-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["alerts"], by="t")
        self.assertEqual(P.installed()["alerts"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["alerts.campaign"]).values(title="حملة الوقاية من الحرائق", channel="radio", governorate_id=self.gov["TN-11"],
                                                                     state="sent", sent_at=dt.datetime(2026, 7, 1, 9), text="لا تشعلوا النار في الغابات"))
            c.execute(sa.insert(P.tables["alerts.campaign"]).values(title="مسودة", channel="sms", state="draft"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("alerts", "2.0.0", "Yamen")
        P.update("alerts", "t")
        r = {x["title"]: x for x in self.records("message")}
        self.assertEqual((r["حملة الوقاية من الحرائق"]["status"], r["حملة الوقاية من الحرائق"]["channels"], r["حملة الوقاية من الحرائق"]["area"]),
                         ("published", "التطبيق", "governorate"))
        self.assertEqual((r["مسودة"]["status"], r["مسودة"]["area"], r["مسودة"]["channels"]), ("draft", "national", "رسائل قصيرة"))
        self.assertEqual(self.records("dispatch"), [])  # nothing sent again
        names = sa.inspect(P.engine).get_table_names()
        self.assertNotIn("alerts_campaign", names)
        self.assertTrue(any(n.startswith("_archived_alerts_campaign_") for n in names))


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class AlertsTestPostgres(AlertsTest):
    KIND = "postgresql"
