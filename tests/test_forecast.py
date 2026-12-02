"""The depth of forecasting: the FWI System against the published reference table, Rothermel against Anderson (1982),
then through the web API on SQLite and PostgreSQL: readings and their chained indices, alert rules and suggested
alerts, the daily readiness level and its decisions, bulletins, spread runs of an incident, and the update
1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import math
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.env import utcnow
from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("forecast_models_pure", Path(__file__).parent.parent / "addons_src" / "forecast" / "models.py")
F = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(F)

# Wang, Anderson and Suddaby (2015), NOR-X-424, Table 7 (Van Wagner and Pickett 1985): month day temp rh wind rain
# -> FFMC DMC DC ISI BUI FWI, start-up 85 / 6 / 15.
TABLE_7 = """
4 13 17.0 42 25 0.0 87.7 8.5 19.0 10.9 8.5 10.1
4 14 20.0 21 25 2.4 86.2 10.4 23.6 8.8 10.4 9.3
4 15 8.5 40 17 0.0 87.0 11.8 26.1 6.5 11.7 7.6
4 16 6.5 25 6 0.0 88.8 13.2 28.2 4.9 13.1 6.2
4 17 13.0 34 24 0.0 89.1 15.4 31.5 12.6 15.3 14.8
4 18 6.0 40 22 0.4 88.7 16.5 33.5 10.7 16.4 13.5
4 19 5.5 52 6 0.0 87.4 17.2 35.4 4.0 17.1 5.9
4 20 8.5 46 16 0.0 87.4 18.5 37.9 6.6 18.4 9.7
4 21 9.5 54 20 0.0 86.8 19.7 40.6 7.4 19.6 11.0
4 22 7.0 93 14 9.0 29.9 10.1 29.5 0.0 10.9 0.0
4 23 6.5 71 17 1.0 49.4 10.7 31.6 0.4 11.6 0.2
4 24 6.0 59 17 0.0 67.3 11.4 33.7 1.3 12.3 0.9
4 25 13.0 52 4 0.0 77.8 13.0 37.0 1.1 13.9 0.8
4 26 15.5 40 11 0.0 85.5 15.4 40.7 3.9 15.9 5.5
4 27 23.0 25 9 0.0 91.5 19.8 45.8 8.4 19.8 12.2
4 28 19.0 46 16 0.0 89.9 22.5 50.2 9.5 22.4 14.3
4 29 18.0 41 20 0.0 90.0 25.2 54.4 11.7 25.1 17.7
4 30 14.5 51 16 0.0 88.4 27.0 57.9 7.7 27.0 13.3
5 1 14.5 69 11 0.0 85.7 28.3 63.0 4.0 28.2 8.0
5 2 15.5 42 8 0.0 87.4 30.8 68.2 4.4 30.8 9.1
5 3 21.0 37 8 0.0 89.4 34.5 74.3 5.9 34.4 12.3
5 4 23.0 32 16 0.0 91.0 38.8 80.9 11.1 38.7 21.0
5 5 23.0 32 14 0.0 91.2 43.1 87.4 10.3 43.0 21.1
5 6 27.0 33 12 0.0 91.7 48.1 94.7 9.9 47.9 21.7
5 7 28.0 17 27 0.0 95.2 54.5 102.1 34.5 54.3 52.6
5 8 23.5 54 20 0.0 89.7 57.4 108.8 11.3 57.2 25.9
5 9 16.0 50 22 12.2 62.2 29.9 91.8 1.4 33.0 3.0
5 10 11.5 58 20 0.0 76.7 31.3 96.3 2.3 34.5 5.4
5 11 16.0 54 16 0.0 83.5 33.4 101.6 3.8 36.7 8.9
5 12 21.5 37 9 0.0 88.7 37.1 107.8 5.6 39.9 12.8
5 13 14.0 61 22 0.2 86.7 38.7 112.8 8.1 41.6 17.3
5 14 15.0 30 27 0.0 89.6 41.7 117.9 15.9 44.2 28.8
5 15 20.0 23 11 0.0 92.1 45.9 123.9 10.1 47.7 21.9
5 16 14.0 95 3 16.4 21.3 20.1 97.0 0.0 26.5 0.0
5 17 20.0 53 4 2.8 51.0 18.3 103.0 0.2 25.3 0.2
5 18 19.5 30 16 0.0 82.3 22.1 108.9 3.3 29.3 6.8
5 19 25.5 51 20 6.0 75.4 16.4 106.4 2.1 23.7 3.8
5 20 10.0 38 24 0.0 84.3 18.2 110.6 6.4 25.8 11.3
5 21 19.0 27 16 0.0 90.3 22.1 116.4 10.0 29.9 17.2
5 22 26.0 46 11 4.2 77.6 18.7 117.7 1.6 26.8 2.9
5 23 30.0 38 22 0.0 90.2 23.8 125.5 13.4 32.3 22.0
5 24 25.5 67 19 12.6 65.3 13.1 108.5 1.4 20.2 1.9
5 25 12.0 53 28 11.8 55.4 7.7 91.6 1.2 12.8 0.8
5 26 21.0 38 8 0.0 80.8 11.3 97.8 1.9 17.6 2.6
5 27 13.0 70 20 3.8 61.7 8.4 97.9 1.2 13.8 0.9
5 28 9.0 78 24 1.4 64.5 9.0 101.9 1.7 14.7 2.0
5 29 11.0 54 16 0.0 77.6 10.5 106.3 2.0 16.8 2.8
5 30 15.5 39 9 0.0 85.4 13.1 111.5 3.5 20.3 5.8
5 31 18.0 36 5 0.0 88.5 16.3 117.1 4.4 24.2 7.9
"""
# Anderson (1982): 8 % dead, 100 % live, 5 mi/h midflame, no slope -> rate of spread (chains/h).
ANDERSON_1982 = {1: 78.0, 2: 35.0, 3: 104.0, 4: 75.0, 5: 18.0, 6: 32.0, 7: 20.0, 8: 1.6, 9: 7.5, 10: 7.9, 11: 6.0, 12: 13.0, 13: 13.5}
ROS_TOLERANCE = {5: 0.25, 7: 0.35, 8: 0.15}
STANDARD = (0.08, 0.08, 0.08, 1.0, 1.0)


class ForecastModelsTest(unittest.TestCase):
    def test_fwi_reproduces_the_published_reference_table(self):
        codes = F.STARTUP
        for line in TABLE_7.strip().splitlines():
            row = line.split()
            temp, rh, wind, rain, *expected = map(float, row[2:])
            r = F.daily(codes, temp, rh, wind, rain, int(row[0]), lat=46.0)
            codes = (r["ffmc"], r["dmc"], r["dc"])
            self.assertEqual([round(r[k], 1) for k in ("ffmc", "dmc", "dc", "isi", "bui", "fwi")], expected, row[:2])

    def test_danger_classes_and_rain_levels(self):
        self.assertEqual([F.danger_class(x) for x in (0, 5.2, 11.2, 21.3, 38.0)], ["low", "moderate", "high", "very_high", "extreme"])
        self.assertEqual((F.heavy_rain_level(0, 29), F.heavy_rain_level(10, 0), F.heavy_rain_level(0, 50)), ("none", "watch", "warning"))
        pct = {50: 5.0, 75: 10.0, 90: 20.0, 97: 30.0}
        self.assertEqual(F.level_of(25.0, pct), (4, "percentile"))
        self.assertEqual(F.level_of(10.5, pct), (2, "low_cap"))  # a moderate day never above 2
        self.assertEqual(F.level_of(40.0, None), (5, "effis"))
        self.assertEqual(F.percentiles(list(range(1, 101))), {50: 50.5, 75: 75.25, 90: 90.1, 97: 97.03})

    def test_rothermel_matches_anderson_1982_and_its_geometry(self):
        for n, ros in ANDERSON_1982.items():
            s = F.spread(F.FUEL_MODELS[n], STANDARD, 5.0)
            self.assertAlmostEqual(s["ros_m_min"] / 0.3048 * 60 / 66, ros, delta=ros * ROS_TOLERANCE.get(n, 0.12), msg=n)
            self.assertFalse(s["wind_limited"])
        grass = F.FUEL_MODELS[1]
        flat = F.spread(grass, STANDARD, 0.0)
        self.assertEqual(flat["length_to_breadth"], 1.0)
        self.assertAlmostEqual(flat["backing_m_min"], flat["ros_m_min"])
        self.assertEqual(F.spread(grass, (0.15, 0.15, 0.15, 1.0, 1.0), 5.0)["ros_m_min"], 0.0)  # beyond extinction
        up = F.spread(grass, STANDARD, 0.0, slope_fraction=0.4)
        down = F.spread(grass, STANDARD, 5.0, wind_towards_deg=90.0)
        both = F.spread(grass, STANDARD, 5.0, wind_towards_deg=90.0, slope_fraction=0.4)
        self.assertTrue(up["ros_m_min"] > flat["ros_m_min"] and 0 < both["heading_deg"] < 90)
        self.assertTrue(down["ros_m_min"] < both["ros_m_min"] < down["ros_m_min"] + up["ros_m_min"])
        self.assertTrue(F.spread(F.FUEL_MODELS[8], STANDARD, 40.0)["wind_limited"])
        self.assertAlmostEqual(F.length_to_breadth(5.0), 3.19, delta=0.01)
        e = F.ellipse(down, 60)
        self.assertAlmostEqual(e["length_m"] / e["width_m"], down["length_to_breadth"])
        self.assertAlmostEqual(e["area_ha"], math.pi * e["length_m"] * e["width_m"] / 4 / 10_000)
        self.assertEqual((F.flood_level(120, 0), F.flood_level(10, 22), F.flood_level(25, 0), F.flood_level(5, 2)),
                         ("high", "moderate", "low", "minimal"))


A = "/api/m/forecast."
TODAY = utcnow().date()


class ForecastTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "forecast"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    mk = ops.OpsTest.mk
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

    def records(self, model, **params):
        return self.c.get(f"{A}{model}", params={"limit": 200, **params}).json()["records"]

    def station(self, name="محطة قرطاج", gov="TN-11", lat=36.85, lon=10.23):
        return self.make("station", name=name, governorate_id=self.gov[gov], lat=lat, lon=lon)

    def read(self, sid, day, temp=30.0, rh=25.0, wind=20.0, **kw):
        return self.new("observation", station_id=sid, day=day.isoformat(), temperature=temp, humidity=rh, wind=wind, **kw)

    # ------------------------------------------------------------------
    def test_readings_and_their_chained_indices(self):
        self.as_("tunis@pc.tn")
        sid = self.station()
        self.assertEqual(self.new("station", name="x", governorate_id=self.gov["TN-12"], lat=36.86, lon=10.19).status_code, 403)
        self.assertEqual(self.new("station", name="x", governorate_id=self.gov["TN-11"], lat=48.0, lon=10.0).status_code, 400)
        d0 = dt.date(2026, 7, 10)
        r0 = self.read(sid, d0, 32, 30, 18, rain_24h=0)
        self.assertEqual(r0.status_code, 200, r0.text)
        self.assertEqual(self.read(sid, d0).status_code, 409)
        self.assertEqual(self.read(sid, d0 + dt.timedelta(days=1), rh=120).status_code, 400)
        r1 = self.read(sid, d0 + dt.timedelta(days=1), 35, 20, 25, rain_24h=0).json()["id"]
        o0, o1 = self.one("observation", r0.json()["id"]), self.one("observation", r1)
        e0 = F.daily(F.STARTUP, 32, 30, 18, 0, 7, 36.85)
        e1 = F.daily((e0["ffmc"], e0["dmc"], e0["dc"]), 35, 20, 25, 0, 7, 36.85)
        self.assertEqual((o0["startup"], o1["startup"]), ("yes", "no"))
        self.assertAlmostEqual(o1["fwi"], e1["fwi"], delta=0.01)
        self.assertEqual(o1["danger"], F.danger_class(e1["fwi"]))
        # a changed reading recomputes the day after it
        self.assertEqual(self.c.put(f"{A}observation/{o0['id']}", json={"rain_24h": 15.0}).status_code, 200)
        w0 = F.daily(F.STARTUP, 32, 30, 18, 15.0, 7, 36.85)
        w1 = F.daily((w0["ffmc"], w0["dmc"], w0["dc"]), 35, 20, 25, 0, 7, 36.85)
        self.assertAlmostEqual(self.one("observation", r1)["fwi"], w1["fwi"], delta=0.01)
        self.assertEqual(self.c.put(f"{A}observation/{r1}", json={"day": "2026-07-20"}).status_code, 409)
        gap = self.read(sid, d0 + dt.timedelta(days=4)).json()["id"]
        self.assertEqual(self.one("observation", gap)["startup"], "yes")  # no reading the day before
        st = self.one("station", sid)
        self.assertEqual(st["last_day"], (d0 + dt.timedelta(days=4)).isoformat())
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"{A}station/{sid}").status_code, 404)
        self.assertEqual(self.records("observation"), [])

    def test_rules_and_suggested_alerts(self):
        rules = self.records("rule")
        self.assertEqual(sorted((r["metric"], r["threshold"]) for r in rules),
                         [("fire_danger", 3), ("rain_1h", 20), ("rain_24h", 50), ("wind_gust", 70)])
        self.as_("tunis@pc.tn")
        nat = next(r["id"] for r in rules if r["metric"] == "wind_gust")
        self.assertEqual(self.c.put(f"{A}rule/{nat}", json={"threshold": 50}).status_code, 403)
        self.assertEqual(self.new("rule", metric="fire_danger", threshold=5).status_code, 400)
        own = self.make("rule", metric="rain_24h", threshold=30, severity="high")
        self.assertEqual(self.one("rule", own)["governorate_id"][1], "تونس")
        self.assertEqual(self.new("rule", metric="rain_24h", threshold=40).status_code, 409)
        s1, s2 = self.station(), self.station("محطة المرسى", lat=36.88, lon=10.32)
        self.read(s1, TODAY, 22, 70, 30, gust=80)
        self.read(s2, TODAY, 22, 70, 30, gust=95, rain_24h=35)
        sg = {r["metric"]: r for r in self.records("suggestion")}
        self.assertEqual(set(sg), {"wind_gust", "rain_24h"})  # the governorate's own rain rule (30 mm)
        self.assertEqual((sg["wind_gust"]["value"], sg["rain_24h"]["severity"]), (95, "high"))  # one per metric and day
        self.assertIn("95 كم/س", sg["wind_gust"]["title"])
        self.assertEqual(self.new("suggestion", title="x", body="y").status_code, 409)
        g = sg["wind_gust"]["id"]
        self.assertEqual(self.c.put(f"{A}suggestion/{g}", json={"title": "رياح قوية على السواحل"}).status_code, 200)
        self.assertEqual(self.do("suggestion", g, "accept").status_code, 200)
        self.assertEqual(self.c.put(f"{A}suggestion/{g}", json={"title": "x"}).status_code, 409)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("suggestion"), [])
        self.assertEqual(self.do("suggestion", sg["rain_24h"]["id"], "dismiss", reason="x").status_code, 404)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.P.run_crons(now=utcnow() + dt.timedelta(days=2), force=True)["forecast.tick"], {"expired": 1})
        self.assertEqual(self.one("suggestion", sg["rain_24h"]["id"])["status"], "expired")
        d = TODAY + dt.timedelta(days=1)
        self.read(s1, d, 20, 60, 30, gust=75)
        tomorrow = next(r for r in self.records("suggestion") if r["day"] == d.isoformat())
        self.assertEqual(self.do("suggestion", tomorrow["id"], "dismiss", reason="هبّات محلية").status_code, 200)
        self.assertEqual(self.one("suggestion", tomorrow["id"])["dismiss_reason"], "هبّات محلية")

    def test_daily_readiness_and_its_decisions(self):
        self.as_("tunis@pc.tn")
        sid = self.station()
        day = dt.date(2026, 8, 3)
        ob = self.read(sid, day, 38, 15, 35).json()["id"]
        fwi = self.one("observation", ob)["fwi"]
        rd = self.records("readiness")
        self.assertEqual(len(rd), 1)
        self.assertEqual((rd[0]["level"], rd[0]["status"]), (str(F.level_of(fwi, None)[0]), "pending"))
        self.assertEqual(self.new("readiness", governorate_id=self.gov["TN-11"]).status_code, 409)
        # its own history in the month: the level now comes from the percentiles
        self.make("climate", station_id=sid, month=8, p50=fwi + 1, p75=fwi + 5, p90=fwi + 10, p97=fwi + 20)
        self.assertEqual(self.new("climate", station_id=sid, month=8, p50=1, p75=2, p90=3, p97=4).status_code, 409)
        self.assertEqual(self.new("climate", station_id=sid, month=9, p50=5, p75=4, p90=3, p97=2).status_code, 400)
        self.c.put(f"{A}observation/{ob}", json={"wind": 34})
        rd = sorted(self.records("readiness"), key=lambda r: r["id"])
        self.assertEqual([r["status"] for r in rd], ["superseded", "pending"])
        self.assertEqual((rd[1]["why"], rd[1]["replaces_id"][0]), ("percentile" if fwi >= F.LOW_FWI else "low_cap", rd[0]["id"]))
        cur = rd[1]["id"]
        self.assertEqual(self.do("readiness", cur, "edit", level=rd[1]["level"], reason="x").status_code, 400)
        self.assertEqual(self.do("readiness", cur, "edit", level="4", reason="ريح شهيلي متوقعة").status_code, 200)
        self.assertEqual(self.one("readiness", cur)["decided_level"], "4")
        self.assertEqual(self.do("readiness", cur, "accept").status_code, 409)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.do("readiness", cur, "refuse", reason="x").status_code, 404)
        self.as_("tunis@pc.tn")
        # a decided level reopens when the value changes
        self.c.put(f"{A}climate/{self.records('climate')[0]['id']}", json={"p50": 1, "p75": 2, "p90": 3, "p97": 4})
        self.c.put(f"{A}observation/{ob}", json={"wind": 36})
        last = max(self.records("readiness"), key=lambda r: r["id"])
        self.assertEqual((last["status"], last["level"], self.one("readiness", cur)["status"]), ("pending", "5", "superseded"))
        # the monthly reference computed from a month of readings
        s2 = self.station("محطة سيدي ثابت", lat=36.9, lon=10.1)
        for i in range(30):
            self.read(s2, dt.date(2025, 6, 1) + dt.timedelta(days=i), 25 + i % 7, 40, 10 + i % 5)
        self.assertEqual(self.do("station", s2, "compute_climate").status_code, 200)
        cl = [r for r in self.records("climate") if r["station_id"][0] == s2]
        self.assertEqual((len(cl), cl[0]["month"], cl[0]["days"]), (1, 6, 30))

    def test_bulletins(self):
        self.as_("tunis@pc.tn")
        sid = self.station()
        self.read(sid, TODAY, 41, 12, 40, gust=60)
        b = self.make("bulletin", date=TODAY.isoformat(), hazard="fire")
        self.assertEqual(self.one("bulletin", b)["governorate_id"][1], "تونس")
        self.assertEqual(self.do("bulletin", b, "publish").status_code, 400)  # level and text first
        self.assertEqual(self.do("bulletin", b, "prefill").status_code, 200)
        bb = self.one("bulletin", b)
        self.assertIn(bb["level"], ("orange", "red"))
        self.assertIn("أعلى FWI", bb["basis"])
        h = self.make("bulletin", date=TODAY.isoformat(), hazard="heat")
        self.do("bulletin", h, "prefill")
        self.assertEqual(self.one("bulletin", h)["level"], "orange")  # 41 °C
        self.assertEqual(self.do("bulletin", b, "publish").status_code, 200)
        self.assertEqual(self.one("bulletin", b)["number"], f"BM-{TODAY.year}-0001")
        self.assertEqual(self.c.put(f"{A}bulletin/{b}", json={"text": "x"}).status_code, 409)
        self.as_("admin@pc.tn")
        nat = self.make("bulletin", date=TODAY.isoformat(), hazard="wind", level="yellow", text="رياح نشيطة على السواحل")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get(f"{A}bulletin/{nat}").status_code, 200)  # a national bulletin is read by all
        self.assertEqual(self.do("bulletin", nat, "publish").status_code, 403)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"{A}bulletin/{b}").status_code, 404)
        e = self.make("bulletin", date=TODAY.isoformat(), hazard="flood")
        self.assertEqual(self.do("bulletin", e, "prefill").status_code, 409)  # no reading in Ariana

    def test_spread_runs_of_an_incident(self):
        self.as_("tunis@pc.tn")
        sid = self.station(lat=TUNIS[0] + 0.02, lon=TUNIS[1])
        self.read(sid, TODAY, 36, 18, 30, wind_from=270, rain_24h=40, rain_1h=12)
        inc = self.mk("incident", name="حريق غابة بوقرنين", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        self.assertEqual(self.new("run", incident_id=inc, kind="fire", horizons="3").status_code, 400)
        rid = self.make("run", incident_id=inc, kind="fire", slope_pct=20, upslope_deg=90)
        r = self.one("run", rid)
        self.assertGreater(r["ros_m_min"], 0)
        self.assertEqual((r["fuel"], r["station_id"][0], r["horizons"]), ("mixed", sid, "30,60,120"))
        self.assertEqual(len(r["result"].splitlines()), 4)
        for k in ("default_fuel", "wind_from_station", "dead_moisture_from_ffmc", "no_suppression"):
            self.assertIn(F.ASSUMPTIONS[k], r["assumptions"])
        self.assertAlmostEqual(r["heading_deg"], 90, delta=1)  # wind from the west, slope up to the east
        shrub = self.one("run", self.make("run", incident_id=inc, kind="fire", fuel="shrub", wind=10, wind_from=270, horizons="60"))
        self.assertGreater(shrub["flame_m"], 0)
        fl = self.one("run", self.make("run", incident_id=inc, kind="flood", rain_next_24h=70))
        self.assertEqual(fl["flood_level"], "high")  # 40 + 70 mm
        self.assertIn("forecast", self.timeline("incident", inc))
        self.assertEqual(self.c.put(f"{A}run/{rid}", json={"wind": 5}).status_code, 409)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.new("run", incident_id=inc, kind="fire").status_code, 404)
        self.assertEqual(self.records("run"), [])

    def test_update_from_1_0_0_keeps_stations_and_bulletins(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "forecast"}).status_code, 200)
        src = self.w.dev / "addons_src" / "forecast"
        keep = self.w.tmp / "forecast-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "forecast-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["forecast"], by="t")
        self.assertEqual(P.installed()["forecast"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["forecast.station"]).values(name="محطة بنزرت", governorate_id=self.gov["TN-11"], lat=37.27, lon=9.87))
            for d in (dt.date(2025, 7, 1), dt.date(2025, 8, 2)):
                c.execute(sa.insert(P.tables["forecast.bulletin"]).values(date=d, hazard="fire", level="orange", text="خطر حرائق"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("forecast", "2.0.0", "Yamen")
        P.update("forecast", "t")
        self.assertEqual(self.raw("SELECT name, source FROM forecast_station"), [("محطة بنزرت", "manual")])
        self.assertEqual(self.raw("SELECT number, status FROM forecast_bulletin ORDER BY id"),
                         [("BM-2025-0001", "published"), ("BM-2025-0002", "published")])
        self.assertEqual(self.raw("SELECT count(*) FROM forecast_rule")[0][0], 4)
        sid = self.raw("SELECT id FROM forecast_station")[0][0]
        self.assertEqual(self.read(sid, TODAY).status_code, 200)


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class ForecastTestPostgres(ForecastTest):
    KIND = "postgresql"
