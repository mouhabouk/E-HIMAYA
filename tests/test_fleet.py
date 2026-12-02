"""The depth of the fleet, and the bridge that engages its vehicles on the assignments of the operations rooms,
through the web API, on SQLite and PostgreSQL. (Scaffolding shared with test_opscentres.)

Originally: the depth of the operations rooms through the web API, on SQLite and PostgreSQL: the operational level of each
governorate and who may change it, incidents (classification, severity, participating governorates, command level,
merging), assignments and their steps, support between governorates, directives and their acknowledgements, shifts,
and the update 1.0.0 -> 2.0.0 with data.
"""

import datetime as dt
import importlib
import os
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.publish import publish
from tests.test_platform import PG_ADMIN, World

FIX = Path(__file__).resolve().parent / "fixtures"
TUNIS = (36.8065, 10.1815)
ARIANA = (36.8625, 10.1956)
M = "opscentres"


class FleetTest(unittest.TestCase):
    KIND = "sqlite"

    def setUp(self):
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
        self.assertEqual(self.c.post("/api/store/install", json={"keys": ["fleet", M]}).status_code, 200)
        for login, room in (("tunis@pc.tn", "TN-11"), ("ariana@pc.tn", "TN-12")):
            r = self.c.post("/api/users", json={"name": f"غرفة {room}", "login": login, "password": "Room-2026-okay",
                                                "apps": ["fleet", M], "room": room})
            self.assertEqual(r.status_code, 200, r.text)
        self.c.post("/api/admin/reveal", json={})
        self.gov = {r[1]: r[0] for r in self.raw("SELECT id, code FROM base_governorate")}
        self.unit = {}
        for name, code in (("وحدة باب سعدون", "TN-11"), ("وحدة أريانة المدينة", "TN-12")):
            r = self.c.post("/api/m/base.unit", json={"name": name, "kind": "unit", "governorate_id": self.gov[code]})
            self.assertEqual(r.status_code, 200, r.text)
            self.unit[code] = r.json()["id"]

    def tearDown(self):
        self.P.engine.dispose()
        self.w.close()
        os.environ.pop("EH_DATABASE_URL", None)

    def as_(self, login, pw=None):
        self.c.post("/api/auth/logout")
        pw = pw or ("Himaya-2026-ok" if login.startswith("admin") else "Room-2026-okay")
        r = self.c.post("/api/auth/login", json={"login": login, "password": pw}).json()
        self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]}).status_code, 200)

    def mk(self, model, **vals):
        r = self.c.post(f"/api/m/{M}.{model}", json=vals)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def get(self, model, rid):
        return self.c.get(f"/api/m/{M}.{model}/{rid}")

    def rec(self, model, rid):
        r = self.get(model, rid)
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def incident(self, at=TUNIS, **vals):
        return self.mk("incident", **{"name": "حريق بمستودع", "category": "fire", "classification": "industrial_fire",
                                      "severity": 2, "lat": at[0], "lon": at[1], **vals})

    def do(self, model, rid, name, **params):
        return self.c.post(f"/api/m/{M}.{model}/{rid}/do/{name}", json=params)

    def move(self, model, rid, state, note=None):
        return self.c.post(f"/api/m/{M}.{model}/{rid}/state", json={"state": state, "note": note})

    def timeline(self, model, rid):
        return [m["kind"] for m in self.c.get(f"/api/m/{M}.{model}/{rid}/timeline").json()]

    def level_id(self, code):
        return self.raw(f"SELECT id FROM opscentres_level WHERE governorate_id = {self.gov[code]}")[0][0]

    def raw(self, sql):
        with self.P.engine.connect() as c:
            return c.execute(sa.text(sql)).all()

    def car(self, plate="123 تونس 4567", unit="TN-11", **vals):
        r = self.c.post("/api/m/fleet.vehicle", json={"plate": plate, "code": "FPT-12", "kind": "fpt", "km": 1000,
                                                      "unit_id": self.unit[unit], **vals})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def veh(self, vid):
        r = self.c.get(f"/api/m/fleet.vehicle/{vid}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def vdo(self, vid, name, **params):
        return self.c.post(f"/api/m/fleet.vehicle/{vid}/do/{name}", json=params)

    # ------------------------------------------------------------------
    def test_plate_scope_and_odometer(self):
        self.assertEqual(self.P.installed().get("opscentres_fleet"), "1.0.0")  # the bridge came with both systems
        vid = self.car(plate=" 123   تونس 4567 ")
        v = self.veh(vid)
        self.assertEqual((v["plate"], v["state"], v["governorate_id"][1]), ("123 تونس 4567", "ready", "تونس"))
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "123 تونس 4567", "unit_id": self.unit["TN-11"]}).status_code, 409)
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "ABC-1", "unit_id": self.unit["TN-11"]}).status_code, 400)
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "9 تونس 9"}).status_code, 400)  # the unit
        self.assertEqual(self.c.put(f"/api/m/fleet.vehicle/{vid}", json={"km": 900}).status_code, 409)
        self.assertEqual(self.c.post(f"/api/m/fleet.vehicle/{vid}/state", json={"state": "broken"}).status_code, 409)  # buttons only
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"/api/m/fleet.vehicle/{vid}").status_code, 404)
        self.assertEqual(self.c.post("/api/m/fleet.vehicle", json={"plate": "1 تونس 2", "unit_id": self.unit["TN-11"]}).status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.put(f"/api/m/fleet.vehicle/{vid}", json={"unit_id": self.unit["TN-12"]}).status_code, 403)
        f = self.c.post("/api/m/fleet.fuel", json={"vehicle_id": vid, "litres": 60, "km": 1200, "card": "AG-1"})
        self.assertEqual(f.status_code, 200, f.text)
        self.assertEqual(self.veh(vid)["km"], 1200)
        self.assertEqual(self.c.post("/api/m/fleet.fuel", json={"vehicle_id": vid, "litres": 10, "km": 1100}).status_code, 409)

    def test_operational_states_and_who_sets_them(self):
        vid = self.car()
        self.as_("tunis@pc.tn")
        self.assertEqual(self.vdo(vid, "report_broken", fault="x").status_code, 400)
        self.assertEqual(self.vdo(vid, "report_broken", fault="عطب في المضخة").status_code, 200)
        self.assertEqual((self.veh(vid)["state"], self.veh(vid)["fault"]), ("broken", "عطب في المضخة"))
        self.assertEqual(self.vdo(vid, "set_ready").status_code, 200)
        self.assertEqual(self.vdo(vid, "send_reinforcement", unit=self.unit["TN-12"]).status_code, 403)  # two governorates
        self.as_("admin@pc.tn")
        self.assertEqual(self.vdo(vid, "send_reinforcement", unit=self.unit["TN-11"]).status_code, 400)  # its own unit
        self.assertEqual(self.vdo(vid, "send_reinforcement", unit=self.unit["TN-12"], note="موسم الحرائق").status_code, 200)
        self.as_("ariana@pc.tn")
        v = self.veh(vid)  # the host room sees it and may send it back
        self.assertEqual((v["state"], v["host_unit_id"][1]), ("reinforcement", "وحدة أريانة المدينة"))
        self.assertEqual(self.vdo(vid, "set_ready").status_code, 200)
        self.assertEqual(self.c.get(f"/api/m/fleet.vehicle/{vid}").status_code, 404)  # back home, out of its sight
        self.as_("tunis@pc.tn")
        kinds = [m.get("data", {}).get("to") for m in self.c.get(f"/api/m/fleet.vehicle/{vid}/timeline").json() if m["kind"] == "state"]
        self.assertEqual(kinds, ["ready", "reinforcement", "ready", "broken"])

    def test_workshop_costs_and_decommissioning(self):
        vid = self.car()
        self.as_("tunis@pc.tn")
        past = (dt.date.today() - dt.timedelta(days=2)).isoformat()
        self.assertEqual(self.vdo(vid, "start_maintenance", workshop="ورشة المروج", reason="مراجعة", until=past).status_code, 400)
        self.assertEqual(self.vdo(vid, "start_maintenance", workshop="ورشة المروج", reason="مراجعة 50000 كم").status_code, 200)
        self.assertEqual(self.veh(vid)["state"], "maintenance")
        self.assertEqual(self.vdo(vid, "set_ready").status_code, 409)  # the workshop's button only
        self.assertEqual(self.vdo(vid, "end_maintenance", km=900).status_code, 409)
        self.assertEqual(self.vdo(vid, "end_maintenance", km=1050, cost_parts=300, cost_labour=120).status_code, 200)
        v = self.veh(vid)
        self.assertEqual((v["state"], v["km"], v["workshop"]), ("ready", 1050, None))
        m = self.c.get("/api/m/fleet.maintenance").json()["records"][0]
        self.assertEqual((m["workshop"], m["cost"], m["km_in"], m["km_out"], m["days"]), ("ورشة المروج", 420.0, 1000, 1050, 0))
        self.assertEqual(self.c.put(f"/api/m/fleet.maintenance/{m['id']}", json={"cost_external": 80}).status_code, 200)
        self.assertEqual(self.c.get(f"/api/m/fleet.maintenance/{m['id']}").json()["cost"], 500.0)
        today = dt.date.today().isoformat()
        self.assertEqual(self.vdo(vid, "retire", decision="مقرر 12/2026", retired_on=today, reason="تهالك").status_code, 403)
        self.as_("admin@pc.tn")
        future = (dt.date.today() + dt.timedelta(days=3)).isoformat()
        self.assertEqual(self.vdo(vid, "retire", decision="مقرر 12/2026", retired_on=future, reason="تهالك").status_code, 400)
        self.assertEqual(self.vdo(vid, "retire", decision="مقرر 12/2026", retired_on=today, reason="تهالك").status_code, 200)
        self.assertEqual(self.c.put(f"/api/m/fleet.vehicle/{vid}", json={"code": "x"}).status_code, 409)
        self.assertEqual(self.vdo(vid, "set_ready").status_code, 409)

    def test_bridge_engages_and_frees_the_vehicle(self):
        vid = self.car()
        inc = self.mk("incident", name="حريق بمستودع", category="fire", lat=TUNIS[0], lon=TUNIS[1])
        self.as_("tunis@pc.tn")
        a = self.mk("assignment", incident_id=inc, unit_id=self.unit["TN-11"])
        e = self.c.post("/api/m/opscentres_fleet.engagement", json={"assignment_id": a, "vehicle_id": vid})
        self.assertEqual(e.status_code, 200, e.text)
        self.assertEqual(self.veh(vid)["state"], "mission")
        self.assertEqual(self.rec("assignment", a)["resource"], "FPT-12")  # named after the vehicle
        self.assertIn("vehicle", self.timeline("incident", inc))
        b = self.mk("assignment", incident_id=inc, unit_id=self.unit["TN-11"], resource="other")
        self.assertEqual(self.c.post("/api/m/opscentres_fleet.engagement", json={"assignment_id": b, "vehicle_id": vid}).status_code, 409)
        self.assertEqual(self.vdo(vid, "report_broken", fault="عطب").status_code, 409)  # not while on a mission
        self.assertEqual(self.c.put(f"/api/m/opscentres_fleet.engagement/{e.json()['id']}", json={"km_back": 1042}).status_code, 200)
        self.move("assignment", a, "on_scene")
        self.assertEqual(self.move("assignment", a, "released").status_code, 200)
        v = self.veh(vid)
        self.assertEqual((v["state"], v["km"]), ("ready", 1042))  # back, the odometer read on return
        self.assertTrue(self.c.get(f"/api/m/opscentres_fleet.engagement/{e.json()['id']}").json()["released_at"])
        # a vehicle waiting as reinforcement goes back to its reinforcement
        self.as_("admin@pc.tn")
        self.vdo(vid, "send_reinforcement", unit=self.unit["TN-12"])
        c = self.mk("assignment", incident_id=inc, unit_id=self.unit["TN-12"])
        self.assertEqual(self.c.post("/api/m/opscentres_fleet.engagement", json={"assignment_id": c, "vehicle_id": vid}).status_code, 200)
        self.assertEqual(self.move("assignment", c, "cancelled", "لم تعد لازمة").status_code, 200)
        self.assertEqual(self.veh(vid)["state"], "reinforcement")
        self.assertEqual(self.c.post("/api/m/opscentres_fleet.engagement", json={"assignment_id": c, "vehicle_id": vid}).status_code, 409)
        self.assertEqual(self.c.delete(f"/api/m/opscentres_fleet.engagement/{e.json()['id']}").status_code, 403)

    def test_update_from_1_1_0_carries_the_vehicles_over(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "opscentres_fleet"}).status_code, 200)
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "fleet"}).status_code, 200)
        src = self.w.dev / "addons_src" / "fleet"
        keep = self.w.tmp / "fleet-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "fleet-1.1.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["fleet"], by="t")
        self.assertEqual(P.installed()["fleet"], "1.1.0")
        with P.engine.begin() as c:
            for plate, state in (("123تونس 45", "repair"), ("قديمة", "ready")):
                c.execute(sa.insert(P.tables["fleet.vehicle"]).values(plate=plate, state=state, km=10, unit_id=self.unit["TN-11"]))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("fleet", "2.0.0", "Yamen")
        P.update("fleet", "t")
        rows = self.raw("SELECT plate, state, governorate_id FROM fleet_vehicle ORDER BY id")
        self.assertEqual(rows, [("123 تونس 45", "maintenance", self.gov["TN-11"]), ("قديمة", "ready", self.gov["TN-11"])])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class FleetTestPostgres(FleetTest):
    KIND = "postgresql"
