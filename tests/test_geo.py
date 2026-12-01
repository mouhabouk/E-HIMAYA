"""Position to governorate, delegation and sector (imada): the core's boundaries and the automatic filling of a report."""

import gzip
import json
import unittest

import sqlalchemy as sa

from ehimaya import geo
from tests.test_platform import World

KNOWN = [  # (lat, lon, governorate code, delegation name contains)
    (36.7992, 10.1706, "TN-11", None),   # the Kasbah, Tunis
    (34.7389, 10.7603, "TN-61", None),   # Sfax medina
    (37.2744, 9.8739, "TN-23", None),    # Bizerte
    (33.9197, 8.1335, "TN-72", None),    # Tozeur
    (35.8256, 10.6411, "TN-51", None),   # Sousse
]


class GeoTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()
        cls.P = cls.w.P
        cls.P.install(["reports", "gis"])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def count(self, model):
        with self.P.engine.connect() as c:
            return c.execute(sa.select(sa.func.count()).select_from(self.P.tables[model])).scalar()

    def test_core_holds_the_three_levels(self):
        self.assertEqual(self.count("base.governorate"), 24)
        self.assertEqual(self.count("base.delegation"), 279)
        self.assertEqual(self.count("base.sector"), 2083)

    def test_known_places(self):
        for lat, lon, gov, _ in KNOWN:
            with self.subTest(lat=lat, lon=lon):
                where = geo.locate(self.P, lat, lon)
                self.assertTrue(where, "no sector found")
                g = self.P.tables["base.governorate"]
                with self.P.engine.connect() as c:
                    code = c.execute(sa.select(g.c.code).where(g.c.id == where["governorate_id"][0])).scalar()
                self.assertEqual(code, gov)

    def test_every_delegation_label_falls_in_its_delegation(self):
        with gzip.open(geo.geo_folder(self.P) / "delegations.geojson.gz") as f:
            feats = json.load(f)["features"]
        d = self.P.tables["base.delegation"]
        with self.P.engine.connect() as c:
            ins = {r.id: r.ins_code for r in c.execute(sa.select(d.c.id, d.c.ins_code))}
        miss = []
        for f in feats:
            p = f["properties"]
            where = geo.locate(self.P, float(p["label_lat"]), float(p["label_lon"]))
            if not where or ins[where["delegation_id"][0]] != p["ins_code"]:
                miss.append(p["name_fr"])
        self.assertLessEqual(len(miss), 3, f"labels outside their delegation: {miss}")

    def test_sea_is_nowhere(self):
        self.assertEqual(geo.locate(self.P, 37.5, 11.5), {})

    def test_shapes_by_level(self):
        self.assertEqual(len(geo.shapes(self.P, "governorate")), 24)
        self.assertEqual(len(geo.shapes(self.P, "delegation", "TN-11")), 21)
        self.assertGreater(len(geo.shapes(self.P, "sector", "1151")), 2)


class PivotTest(unittest.TestCase):
    """Interventions by kind of incident, per governorate, delegation and sector, through the web API."""

    def test_pivot(self):
        import importlib
        import os

        from fastapi.testclient import TestClient
        w = World()
        self.addCleanup(w.close)
        os.environ.update(EH_HOME=str(w.home), EH_STORE=str(w.dev / "store"), EH_STORE_PUBKEY=str(w.dev / "keys" / "store.pub"), EH_DEV="1")
        import ehimaya.server as srv
        srv = importlib.reload(srv)
        self.addCleanup(srv.P.engine.dispose)
        c = TestClient(srv.app)
        c.headers["X-EH"] = "1"
        c.post("/api/setup", json={"name": "م", "login": "a@pc.tn", "password": "Himaya-2026-ok"})
        r = c.post("/api/auth/login", json={"login": "a@pc.tn", "password": "Himaya-2026-ok"}).json()
        c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
        c.post("/api/store/install", json={"keys": ["reports"]})
        pts = [(36.7992, 10.1706, "fire", 2), (36.8001, 10.1712, "traffic_accident", 1), (34.7389, 10.7603, "fire", 3)]
        for i, (lat, lon, kind, n) in enumerate(pts):
            rid = c.post("/api/m/reports.report", json={"kind": kind, "lat": lat, "lon": lon}).json()["id"]
            rec = c.get(f"/api/m/reports.report/{rid}").json()
            self.assertTrue(rec["sector_id"] and rec["delegation_id"] and rec["governorate_id"])
            for _ in range(n):
                c.post("/api/m/reports.intervention", json={"report_id": rid})
        g = c.get("/api/pivot/reports.intervention", params={"via": "report_id", "col": "kind"}).json()
        by = {r["code"]: r for r in g["rows"]}
        self.assertEqual(by["TN-11"]["cells"], {"fire": 2, "traffic_accident": 1})
        self.assertEqual(by["TN-61"]["cells"], {"fire": 3})
        self.assertEqual(g["total"], 6)
        d = c.get("/api/pivot/reports.intervention", params={"via": "report_id", "level": "delegation", "parent": "TN-11"}).json()
        self.assertEqual(d["total"], 3)
        dcode = d["rows"][0]["code"]
        s = c.get("/api/pivot/reports.intervention", params={"via": "report_id", "level": "sector", "parent": dcode}).json()
        self.assertEqual(s["total"], d["rows"][0]["total"])
        m = c.get("/api/map/reports.report", params={"level": "governorate"}).json()
        self.assertEqual(m["counts"], {"TN-11": 2, "TN-61": 1})
        self.assertEqual(len(m["points"]), 3)
