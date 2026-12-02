"""The depth of decision support through the web API, on SQLite and PostgreSQL: the declared rules, one proposal per
missing resource kind that follows the incident and its assignments, the ready vehicles proposed, the commander's
decision written to the incident's timeline, the outcome at closing (the lesson), the commanders' memory, the computed
indicators and the boards, the governorate scope, and the update 1.0.0 -> 2.0.0.
"""

import importlib.util
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("decision_models_pure", Path(__file__).parent.parent / "addons_src" / "decision" / "models.py")
D = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(D)

A = "/api/m/decision."
O = "/api/m/opscentres."
RULES = [dict(zip(("category", "classification", "min_severity", "resource_kind", "count", "reason"), r)) for r in D.DEFAULT_RULES]


class DecisionRulesTest(unittest.TestCase):
    def test_needs_from_the_declared_rules(self):
        n = D.needs(RULES, "fire", "industrial_fire", 4)
        self.assertEqual({k: v[0] for k, v in n.items()}, {"fire_engine": 2, "water_tanker": 1, "large_extinguisher": 1, "command_vehicle": 2})
        self.assertEqual(n["command_vehicle"][1], ["موقع صناعي أو مواد خطرة", "خطورة عالية"])
        self.assertEqual({k: v[0] for k, v in D.needs(RULES, "fire", "forest_fire", 2).items()},
                         {"fire_engine": 2, "water_tanker": 2, "heavy_equipment": 1, "drone": 1})
        self.assertEqual(D.needs(RULES, "medical", None, 1), {"ambulance": [1, ["استجابة أولى لحالة صحية"]]})
        self.assertEqual(D.median([4, None, 10, 6]), 6)
        self.assertIsNone(D.median([None]))


class DecisionTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "fleet", "decision"]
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

    def ops(self, model, **vals):
        r = self.c.post(f"{O}{model}", json=vals)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def move(self, model, rid, state, note=None):
        r = self.c.post(f"{O}{model}/{rid}/state", json={"state": state, "note": note})
        self.assertEqual(r.status_code, 200, r.text)

    def board(self, incident):
        return {p["resource_kind"]: p for p in self.records("proposal") if p["incident_id"][0] == incident}

    plates = []

    def vehicle(self, code, kind, unit, **vals):
        self.plates.append(code)
        r = self.c.post("/api/m/fleet.vehicle", json={"plate": f"{100 + len(self.plates)} تونس {4000 + len(self.plates)}", "code": code,
                                                      "kind": kind, "unit_id": self.unit[unit], **vals})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    # ------------------------------------------------------------------
    def test_proposals_follow_the_incident_and_the_commander_decides(self):
        self.as_("admin@pc.tn")
        self.vehicle("FPT-12", "fpt", "bs")
        self.vehicle("FPT-31", "fpt", "ar")
        tank = self.vehicle("CCF-4", "tanker", "mz")
        r = self.c.post(f"/api/m/fleet.vehicle/{tank}/do/start_maintenance", json={"workshop": "ورشة الجهة", "reason": "مراجعة"})
        self.assertEqual(r.status_code, 200, r.text)  # in the workshop: never proposed
        self.as_("tunis@pc.tn")
        rid = self.ops("incident", name="حريق بمستودع", category="fire", classification="industrial_fire", severity=2, lat=TUNIS[0], lon=TUNIS[1])
        b = self.board(rid)
        self.assertEqual({k: (p["needed"], p["missing"], p["state"]) for k, p in b.items()},
                         {"fire_engine": (1, 1, "proposed"), "water_tanker": (1, 1, "proposed"),
                          "large_extinguisher": (1, 1, "proposed"), "command_vehicle": (1, 1, "proposed")})
        fe = self.one("proposal", b["fire_engine"]["id"])
        self.assertEqual(fe["name"], "1 × شاحنة إطفاء · حريق بمستودع")
        lines = fe["vehicles"].split("؛ ")
        self.assertTrue(lines[0].startswith("FPT-12 · وحدة باب سعدون"), lines)  # the incident's governorate first
        self.assertIn("طلب دعم", lines[1])
        self.assertEqual((fe["reasons"], fe["memory"]), ("استجابة أولى لحريق", "لا قرارات سابقة"))
        self.assertEqual(self.new("proposal", incident_id=rid, resource_kind="boat").status_code, 409)
        self.assertEqual(self.c.put(f"{A}proposal/{fe['id']}", json={"missing": 0}).status_code, 409)
        # an assignment covers the proposal; a higher severity asks for more
        a1 = self.ops("assignment", incident_id=rid, unit_id=self.unit["bs"], resource="FPT-12", resource_kind="fire_engine")
        self.assertEqual(self.one("proposal", fe["id"])["state"], "expired")
        self.assertEqual(self.c.put(f"{O}incident/{rid}", json={"severity": 4}).status_code, 200)
        b = self.board(rid)
        self.assertEqual((b["fire_engine"]["state"], b["fire_engine"]["needed"], b["fire_engine"]["engaged"], b["fire_engine"]["missing"]),
                         ("proposed", 2, 1, 1))
        self.assertEqual(b["command_vehicle"]["missing"], 2)
        # the commander decides; nothing is executed, the incident's timeline says it
        self.assertEqual(self.do("proposal", b["command_vehicle"]["id"], "adopt", note="من الإدارة الجهوية").status_code, 200)
        self.assertEqual(self.do("proposal", b["command_vehicle"]["id"], "adopt").status_code, 409)
        cv = self.one("proposal", b["command_vehicle"]["id"])
        self.assertEqual((cv["state"], cv["adopted_count"], cv["decided_by"]), ("adopted", 2, "إدارة TN-11"))
        self.assertEqual(self.do("proposal", b["large_extinguisher"]["id"], "modify", count=1).status_code, 400)  # the same count
        self.assertEqual(self.do("proposal", b["large_extinguisher"]["id"], "modify", count=0, note="لا مواد خطرة").status_code, 200)
        self.assertEqual(self.do("proposal", b["water_tanker"]["id"], "reject", reason_code="other").status_code, 400)
        self.assertEqual(self.do("proposal", b["water_tanker"]["id"], "reject", reason_code="no_resource").status_code, 200)
        kinds = [m["kind"] for m in self.c.get(f"{O}incident/{rid}/timeline").json()]
        self.assertEqual(kinds.count("decision"), 3)
        # another governorate sees none of it
        self.as_("ariana@pc.tn")
        self.assertEqual(self.board(rid), {})
        self.assertEqual(self.do("proposal", b["fire_engine"]["id"], "adopt").status_code, 404)
        # the tanker comes after all; at closing each decision is linked to what followed
        self.as_("tunis@pc.tn")
        a2 = self.ops("assignment", incident_id=rid, unit_id=self.unit["mz"], resource="CCF-4", resource_kind="water_tanker")
        self.assertEqual(self.one("proposal", b["water_tanker"]["id"])["state"], "rejected")  # a decision stays
        for a in (a1, a2):
            self.move("assignment", a, "on_scene")
            self.move("assignment", a, "released")
        self.c.put(f"{O}incident/{rid}", json={"outcome": "resolved"})
        self.move("incident", rid, "closed")
        wt = self.one("proposal", b["water_tanker"]["id"])
        self.assertEqual((wt["lesson"], wt["ordered_after"]), ("yes", 1))
        self.assertIsNotNone(wt["first_on_scene_min"])
        self.assertIsNotNone(wt["closed_after_min"])
        self.assertEqual((self.one("proposal", cv["id"])["lesson"], self.one("proposal", b["fire_engine"]["id"])["state"]), ("no", "expired"))
        # the commanders' memory on the next fire
        rid2 = self.ops("incident", name="حريق مخزن", category="fire", classification="industrial_fire", severity=1, lat=TUNIS[0], lon=TUNIS[1])
        b2 = self.board(rid2)
        self.assertEqual(self.one("proposal", b2["water_tanker"]["id"])["memory"], "اعتُمد 0، معدَّلا 0، رُفض 1 من 1 في حوادث الصنف نفسه")
        self.assertEqual(self.one("proposal", b2["water_tanker"]["id"])["vehicles"], "لا وسيلة جاهزة من هذا النوع")

    def test_rules_indicators_and_boards(self):
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("rule", category="flood", resource_kind="boat", count=1, reason="x").status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(len(self.records("rule")), len(D.DEFAULT_RULES))
        self.assertEqual(self.new("rule", category="flood", resource_kind="boat", count=20, reason="x").status_code, 400)
        self.make("rule", category="flood", classification="flash_flood", resource_kind="heavy_equipment", count=2, reason="سيل جارف: حطام")
        self.vehicle("VSAV-2", "vsav", "bs")
        self.vehicle("VSAV-7", "vsav", "ar", )
        self.as_("tunis@pc.tn")
        rid = self.ops("incident", name="سيل بوادي", category="flood", classification="flash_flood", severity=2, lat=TUNIS[0], lon=TUNIS[1])
        self.assertEqual(self.board(rid)["heavy_equipment"]["needed"], 2)
        a = self.ops("assignment", incident_id=rid, unit_id=self.unit["bs"], resource="VSAV-2", resource_kind="ambulance")
        self.move("assignment", a, "on_scene")
        # the indicators: computed every hour, never written by hand
        out = self.P.run_crons(force=True)["decision.tick"]
        self.assertEqual(out["indicators"], len(D.INDICATORS) * (1 + len(self.gov)))
        self.as_("admin@pc.tn")
        nat = {r["code"]: r for r in self.records("indicator") if not r["governorate_id"]}
        self.assertEqual((nat["open_incidents"]["value"], nat["ready_vehicles_pct"]["value"]), (1, 100.0))
        self.assertIsNotNone(nat["median_dispatch_min"]["value"])
        self.assertEqual(self.P.run_crons(force=True)["decision.tick"], out)  # the same rows, updated
        self.assertEqual(len(self.records("indicator")), out["indicators"])
        self.assertEqual(self.c.put(f"{A}indicator/{nat['open_incidents']['id']}", json={"value": 9}).status_code, 409)
        self.assertEqual(self.new("indicator", name="x", code="open_incidents", value=1).status_code, 409)
        man = self.make("indicator", name="تمارين الإخلاء المنجزة", value=12, unit="تمرين", period="2026")
        self.assertEqual(self.one("indicator", man)["source"], "manual")
        # boards
        self.assertEqual(self.new("board", name="x", codes="open_incidents, nothing").status_code, 400)
        bid = self.make("board", name="لوحة الوزير", audience="الوزير", codes="open_incidents, adoption_pct")
        self.assertEqual(self.do("board", bid, "refresh").status_code, 200)
        self.assertEqual(self.one("board", bid)["summary"], "حوادث مفتوحة: 1 حادث؛ المقترحات المعتمدة من المقرَّرة (90 يوما): — %")
        # a room sees its governorate and the country, not a neighbour
        self.as_("ariana@pc.tn")
        govs = {r["governorate_id"][1] if r["governorate_id"] else None for r in self.records("indicator")}
        self.assertEqual(govs, {None, "أريانة"})
        self.assertEqual(self.new("indicator", name="x", value=1).status_code, 403)
        mine = self.make("board", name="لوحة الجهة", codes="open_incidents", governorate_id=self.gov["TN-11"])
        self.assertEqual(self.one("board", mine)["governorate_id"][1], "أريانة")
        self.assertEqual(self.c.put(f"{A}board/{bid}", json={"name": "y"}).status_code, 403)

    def test_update_from_1_0_0_keeps_indicators_and_boards(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "decision"}).status_code, 200)
        src = self.w.dev / "addons_src" / "decision"
        keep = self.w.tmp / "decision-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "decision-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["decision"], by="t")
        self.assertEqual(P.installed()["decision"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["decision.indicator"]).values(name="نسبة التغطية", code="COV", value=87.5, unit="%", period="2025",
                                                                       governorate_id=self.gov["TN-11"]))
            c.execute(sa.insert(P.tables["decision.board"]).values(name="لوحة الإدارة العامة", audience="المدير العام"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("decision", "2.0.0", "Yamen")
        P.update("decision", "t")
        self.assertEqual(self.raw("SELECT name, code, source, value FROM decision_indicator"), [("نسبة التغطية", "manual", "manual", 87.5)])
        self.assertEqual(self.raw("SELECT name, audience FROM decision_board"), [("لوحة الإدارة العامة", "المدير العام")])
        self.assertEqual(self.raw("SELECT count(*) FROM decision_rule")[0][0], len(D.DEFAULT_RULES))
        rid = self.ops("incident", name="غرق بشاطئ", category="drowning", severity=1, lat=TUNIS[0], lon=TUNIS[1])
        self.assertEqual(set(self.board(rid)), {"boat", "ambulance"})


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class DecisionTestPostgres(DecisionTest):
    KIND = "postgresql"
