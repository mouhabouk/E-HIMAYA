"""The depth of beaches through the web API, on SQLite and PostgreSQL: the declared drowning risk rules and their
factors, the onshore wind, the guard season, the beach alert of the day (once, raised again by red), the flag and its
reason, rescues counting as past drownings, the settings and their recomputation, and the update 1.0.0 -> 2.0.0.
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
from tests.test_opscentres import FIX, PG_ADMIN

_spec = importlib.util.spec_from_file_location("coastal_models_pure", Path(__file__).parent.parent / "addons_src" / "coastal" / "models.py")
C = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(C)

A = "/api/m/coastal."
TODAY = utcnow().date()
RULES = {"wave_bands": "0.5:0, 1:10, 1.5:25, 2.5:40, *:55", "onshore_angle_deg": 60, "onshore_kmh": 25, "onshore_points": 10,
         "strong_onshore_kmh": 40, "strong_onshore_points": 15, "current_kmh": 1.8, "current_points": 10, "season_months": "6,7,8,9",
         "hot_c": 30, "season_points": 10, "crowd_high_points": 5, "unguarded_points": 10, "incident_years": 5, "incident_points": 5,
         "incident_max": 15, "yellow": 35, "red": 60}


class CoastalRulesTest(unittest.TestCase):
    def test_declared_rules(self):
        day = dt.date(2026, 7, 15)
        score, level, f = C.assess({"day": day, "waves": 1.8, "wind": 45, "wind_from": 20, "seaward": 0, "current": 2.2,
                                    "max_temp": 34, "crowd": "high", "guarded": False, "incidents": 4}, RULES)
        self.assertEqual({c: p for c, p, _ in f}, {"waves": 40, "onshore_wind": 15, "current": 10, "season": 10, "crowd": 5,
                                                   "unguarded": 10, "past_drownings": 15})
        self.assertEqual((score, level), (100, "red"))
        # the same wind from the land gives nothing; out of season and guarded, a calm day is green
        score, level, f = C.assess({"day": dt.date(2026, 11, 3), "waves": 0.3, "wind": 45, "wind_from": 180, "seaward": 0, "guarded": True}, RULES)
        self.assertEqual((score, level, f), (0, "green", []))
        self.assertEqual(C.assess({"day": day, "waves": 1.2, "guarded": True}, RULES)[:2], (35, "yellow"))
        self.assertEqual(C.angle_between(350, 20), 30)
        for bad in ("1:10, 0.5:0, *:20", "0.5:0, 1:10", ""):
            with self.assertRaises(Exception):
                C.wave_bands(bad)


class CoastalTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["coastal"]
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

    def beach(self, **kw):
        return self.make("beach", **{"name": "شاطئ المرسى", "lat": 36.88, "lon": 10.33, "seaward_deg": 45, "crowd": "high",
                                     "guarded": True, "lifeguards": 4, **kw})

    def setting_id(self):
        return self.records("setting")[0]["id"]

    # ------------------------------------------------------------------
    def test_conditions_risk_and_the_alert_of_the_day(self):
        self.as_("tunis@pc.tn")
        bid = self.beach()
        self.assertEqual(self.one("beach", bid)["governorate_id"][1], "تونس")
        self.assertEqual(self.new("beach", name="x", lat=50, lon=10).status_code, 400)
        calm = self.make("conditions", beach_id=bid, day=TODAY.isoformat(), waves=0.3, wind_kmh=10, wind_from=200)
        self.assertEqual(self.new("conditions", beach_id=bid, day=TODAY.isoformat()).status_code, 409)
        self.assertEqual(self.records("alert"), [])
        # waves and an onshore wind: yellow, one alert
        self.c.put(f"{A}conditions/{calm}", json={"waves": 1.2, "wind_kmh": 30, "wind_from": 60})
        cd = self.one("conditions", calm)
        self.assertIn("رياح من البحر", cd["factors"])
        self.assertEqual(cd["level"], "yellow" if cd["score"] >= 35 else "green")
        b = self.one("beach", bid)
        self.assertEqual((b["level_today"], b["score_today"]), (cd["level"], cd["score"]))
        self.c.put(f"{A}conditions/{calm}", json={"waves": 1.2, "wind_kmh": 30, "wind_from": 60, "current_kmh": 2.5})
        al = self.records("alert")
        self.assertEqual((len(al), al[0]["level"]), (1, "yellow"))
        self.assertEqual(self.do("alert", al[0]["id"], "ack").status_code, 200)
        self.c.put(f"{A}conditions/{calm}", json={"waves": 1.2, "wind_kmh": 30, "wind_from": 60, "current_kmh": 2.6})
        self.assertEqual(len(self.records("alert")), 1)  # once a day
        self.c.put(f"{A}conditions/{calm}", json={"waves": 3.0, "wind_kmh": 50})
        a = self.one("alert", al[0]["id"])
        self.assertEqual((a["level"], a["previous_level"], a["status"]), ("red", "yellow", "open"))  # raised again
        self.assertEqual(self.new("alert", beach_id=bid).status_code, 409)
        # the flag: lower than today's risk needs a reason
        self.assertEqual(self.do("beach", bid, "set_flag", flag="green").status_code, 400)
        self.assertEqual(self.do("beach", bid, "set_flag", flag="yellow", reason="الأمواج تهدأ بعد الظهر").status_code, 200)
        self.assertEqual(self.do("beach", bid, "set_flag", flag="red").status_code, 200)
        self.assertEqual(self.one("beach", bid)["flag"], "red")
        # another governorate sees nothing
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"{A}beach/{bid}").status_code, 404)
        self.assertEqual(self.records("alert"), [])
        self.assertEqual(self.new("conditions", beach_id=bid, day=TODAY.isoformat()).status_code, 404)

    def test_guard_season_rescues_and_settings(self):
        self.as_("tunis@pc.tn")
        summer = dt.date(TODAY.year + 1, 7, 20)
        bid = self.beach(crowd="low", guard_from=f"{summer.year}-07-01", guard_to=f"{summer.year}-07-31")
        self.assertEqual(self.new("beach", name="x", guard_from="2026-08-01", guard_to="2026-07-01").status_code, 400)
        d1 = self.make("conditions", beach_id=bid, day=summer.isoformat(), waves=0.4)
        d2 = self.make("conditions", beach_id=bid, day=(summer + dt.timedelta(days=15)).isoformat(), waves=0.4)
        self.assertNotIn("غير محروس", self.one("conditions", d1)["factors"])
        self.assertIn("شاطئ غير محروس", self.one("conditions", d2)["factors"])  # August: out of the guard dates
        self.c.put(f"{A}beach/{bid}", json={"guard_to": f"{summer.year}-08-31"})
        self.assertNotIn("غير محروس", self.one("conditions", d2)["factors"])  # recomputed
        # rescues: a drowning counts in the past drownings
        self.assertEqual(self.new("rescue", beach_id=bid, at=(utcnow() + dt.timedelta(days=1)).isoformat(), outcome="saved").status_code, 400)
        self.make("rescue", beach_id=bid, at=utcnow().isoformat(), persons=2, outcome="saved", cause="current", age=14)
        self.assertNotIn("حالات غرق", self.one("conditions", d1)["factors"])
        self.make("rescue", beach_id=bid, at=utcnow().isoformat(), outcome="death", cause="unguarded", lifeguard_present="no")
        self.assertIn("حالات غرق سابقة (1): +5", self.one("conditions", d1)["factors"])
        self.assertIn("rescue", [m["kind"] for m in self.c.get(f"{A}beach/{bid}/timeline").json()])
        # the settings: the central room only, checked, recomputed
        sid = self.setting_id()
        self.assertEqual(self.c.put(f"{A}setting/{sid}", json={"yellow": 10}).status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.new("setting", yellow=20).status_code, 409)
        self.assertEqual(self.c.put(f"{A}setting/{sid}", json={"yellow": 70}).status_code, 400)  # above red
        self.assertEqual(self.c.put(f"{A}setting/{sid}", json={"wave_bands": "1:5, 0.5:0, *:9"}).status_code, 400)
        self.assertEqual(self.c.put(f"{A}setting/{sid}", json={"season_months": "6,13"}).status_code, 400)
        before = self.one("conditions", d1)["score"]
        self.assertEqual(self.c.put(f"{A}setting/{sid}", json={"incident_points": 15}).status_code, 200)
        self.assertEqual(self.one("conditions", d1)["score"], before + 10)

    def test_update_from_1_0_0_keeps_beaches_and_rescues(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "coastal"}).status_code, 200)
        src = self.w.dev / "addons_src" / "coastal"
        keep = self.w.tmp / "coastal-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "coastal-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["coastal"], by="t")
        self.assertEqual(P.installed()["coastal"], "1.0.0")
        with P.engine.begin() as c:
            bid = c.execute(sa.insert(P.tables["coastal.beach"]).values(name="شاطئ حمام الأنف", governorate_id=self.gov["TN-11"],
                                                                        guarded=True, flag="yellow")).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["coastal.rescue"]).values(beach_id=bid, at=dt.datetime(2025, 8, 1, 15), persons=3, outcome="hospital"))
            c.execute(sa.insert(P.tables["coastal.rescue"]).values(beach_id=bid, create_date=dt.datetime(2025, 7, 2, 9)))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("coastal", "2.0.0", "Yamen")
        P.update("coastal", "t")
        self.assertEqual(self.raw("SELECT name, flag FROM coastal_beach"), [("شاطئ حمام الأنف", "yellow")])
        self.assertEqual(self.raw("SELECT persons, outcome FROM coastal_rescue ORDER BY id"), [(3, "hospital"), (1, "saved")])
        self.assertEqual(self.raw("SELECT count(*), max(red) FROM coastal_setting")[0], (1, 60))
        cid = self.make("conditions", beach_id=bid, day=TODAY.isoformat(), waves=0.2)
        self.assertIn("حالات غرق سابقة (1)", self.one("conditions", cid)["factors"])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class CoastalTestPostgres(CoastalTest):
    KIND = "postgresql"
