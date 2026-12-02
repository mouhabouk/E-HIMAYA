"""The depth of GIS through the web API, on SQLite and PostgreSQL: survey layers and their cards, captures checked,
set aside when weak, merged into points by a weighted mean, points proposed, confirmed, approved and rejected, the
conflicts and their settlement (never raised twice), publishing, the rooms' saved places and hazard zones within their
governorate, and the update 1.0.0 -> 2.0.0.
"""

import shutil
import unittest

import sqlalchemy as sa

from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import ARIANA, FIX, PG_ADMIN, TUNIS

M = 1 / 111_000  # one metre of latitude, in degrees


class GisTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["gis"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def layer(self, **vals):
        r = self.c.post("/api/m/gis.survey_campaign", json={"name": "النقاط الزرقاء بتونس", "template": "blue_points", **vals})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]

    def cap(self, lid, dm=0.0, acc=5, at=TUNIS, **values):
        v = {"name": "فوهة نهج روما", "state": "صالحة", **values}
        return self.c.post("/api/m/gis.capture", json={"campaign_id": lid, "lat": at[0] + dm * M, "lon": at[1], "accuracy_m": acc, "values": v})

    def points(self, lid):
        return self.c.get("/api/m/gis.survey_point", params={"f_campaign_id": lid}).json()["records"]

    def do(self, model, rid, name, **params):
        return self.c.post(f"/api/m/{model}/{rid}/do/{name}", json=params)

    # ------------------------------------------------------------------
    def test_captures_merge_into_points(self):
        lid = self.layer()
        lay = self.c.get(f"/api/m/gis.survey_campaign/{lid}").json()
        self.assertEqual((lay["radius_m"], lay["state"], len(lay["fields"])), (50, "open", 6))  # from the template
        self.assertEqual(self.cap(lid, state="مكسورة").status_code, 400)  # not in the list
        self.assertEqual(self.cap(lid, pressure=40).status_code, 400)  # out of bounds
        self.assertEqual(self.cap(lid, name="").status_code, 400)  # required
        self.assertEqual(self.c.post("/api/m/gis.capture", json={"campaign_id": lid, "lat": 48.85, "lon": 2.35, "accuracy_m": 5,
                                                                 "values": {"name": "x", "state": "صالحة"}}).status_code, 400)  # abroad
        self.assertEqual(self.cap(lid, 0, 4).status_code, 200)
        p = self.points(lid)
        self.assertEqual((len(p), p[0]["state"], p[0]["confirmations"], p[0]["governorate_id"][1]), (1, "proposed", 1, "تونس"))
        self.as_("tunis@pc.tn")  # a second agent, 20 m away, less accurate: the same point, confirmed
        self.assertEqual(self.cap(lid, 20, 8, pressure=3).status_code, 200)
        p = self.points(lid)
        self.assertEqual((len(p), p[0]["state"], p[0]["confirmations"]), (1, "confirmed", 2))
        self.assertAlmostEqual((p[0]["lat"] - TUNIS[0]) / M, 20 * (1 / 64) / (1 / 16 + 1 / 64), delta=0.5)  # weighted by 1/acc²
        weak = self.cap(lid, 300, 80)  # weaker than the layer's 30 m: set aside
        w = self.c.get(f"/api/m/gis.capture/{weak.json()['id']}").json()
        self.assertEqual((w["status"], w["point_id"]), ("weak", None))
        self.assertEqual(len(self.points(lid)), 1)
        self.assertEqual(self.do("gis.capture", w["id"], "accept").status_code, 200)
        self.assertEqual(len(self.points(lid)), 2)  # 300 m away: a point of its own
        self.assertEqual(self.c.put(f"/api/m/gis.capture/{w['id']}", json={"accuracy_m": 1}).status_code, 409)
        self.assertEqual(self.do("gis.capture", w["id"], "withdraw").status_code, 200)
        self.assertEqual(sorted(x["state"] for x in self.points(lid)), ["confirmed", "rejected"])  # its last capture left
        self.as_("admin@pc.tn")
        pid = self.points(lid)[0]["id"]
        self.assertEqual(self.c.post("/api/m/gis.survey_point", json={"campaign_id": lid, "number": 9}).status_code, 409)
        self.assertEqual(self.do("gis.survey_campaign", lid, "publish").status_code, 409)  # nothing approved
        self.assertEqual(self.do("gis.survey_point", pid, "approve").status_code, 200)
        self.assertEqual(self.do("gis.survey_campaign", lid, "publish").status_code, 200)
        lay = self.c.get(f"/api/m/gis.survey_campaign/{lid}").json()
        self.assertEqual((lay["state"], lay["published_version"]), ("published", 1))
        self.assertEqual(self.cap(lid).status_code, 409)  # not open for the survey

    def test_conflicts_raised_once_and_settled(self):
        lid = self.layer()
        self.assertEqual(self.cap(lid, 0).status_code, 200)
        self.assertEqual(self.cap(lid, 52).status_code, 200)  # 52 m: a second point, at the borderline distance
        cs = self.c.get("/api/m/gis.conflict").json()["records"]
        self.assertEqual([c["kind"] for c in cs], ["border"])
        self.assertEqual(self.do("gis.conflict", cs[0]["id"], "both").status_code, 200)
        self.assertEqual(self.cap(lid, 52, name="فوهة نهج روما").status_code, 200)  # joins, raises nothing again
        self.assertEqual(len(self.c.get("/api/m/gis.conflict").json()["records"]), 1)
        # another layer at the same place
        hid = self.layer(name="المستشفيات", template="hospitals")
        r = self.c.post("/api/m/gis.capture", json={"campaign_id": hid, "lat": TUNIS[0] + 10 * M, "lon": TUNIS[1], "accuracy_m": 5,
                                                    "values": {"name": "مستشفى شارل نيكول"}})
        self.assertEqual(r.status_code, 200, r.text)
        kinds = sorted(c["kind"] for c in self.c.get("/api/m/gis.conflict", params={"f_state": "open"}).json()["records"])
        self.assertEqual(kinds, ["cross", "cross"])  # 10 m from one point, 42 m from the other
        # values that differ between merged captures, then «same place» merges two points
        self.assertEqual(self.cap(lid, 2, state="معطّبة").status_code, 200)
        vals = [c for c in self.c.get("/api/m/gis.conflict").json()["records"] if c["kind"] == "values"]
        self.assertEqual((len(vals), vals[0]["detail"]), (1, "قيم مختلفة: الحالة"))
        self.assertEqual(self.do("gis.conflict", vals[0]["id"], "keep").status_code, 200)
        a = self.layer(name="طبقة ثانية")
        self.cap(a, 0, at=ARIANA)
        self.cap(a, 53, at=ARIANA)
        b = [c for c in self.c.get("/api/m/gis.conflict", params={"f_campaign_id": a}).json()["records"]][0]
        self.assertEqual(self.do("gis.conflict", b["id"], "same").status_code, 200)
        p = sorted((x["state"], x["confirmations"]) for x in self.points(a))
        self.assertEqual(p, [("proposed", 1), ("rejected", 0)])  # one agent, two captures, one point
        self.assertEqual(self.c.post("/api/m/gis.conflict", json={"kind": "values"}).status_code, 409)

    def test_layers_places_and_zones_by_governorate(self):
        nat = self.layer(name="وطنية")
        self.as_("tunis@pc.tn")
        own = self.layer(name="الفنادق بتونس", template="hotels")
        self.assertEqual(self.c.get(f"/api/m/gis.survey_campaign/{own}").json()["governorate_id"][1], "تونس")
        self.assertEqual(self.c.put(f"/api/m/gis.survey_campaign/{nat}", json={"radius_m": 80}).status_code, 403)
        self.assertEqual(self.c.put(f"/api/m/gis.survey_campaign/{own}", json={"radius_m": 1000}).status_code, 400)
        self.assertEqual(self.c.put(f"/api/m/gis.survey_campaign/{own}", json={"fields": [{"key": "x", "label": "x"}]}).status_code, 400)
        self.assertEqual(self.c.post("/api/m/gis.capture", json={"campaign_id": own, "lat": ARIANA[0], "lon": ARIANA[1], "accuracy_m": 5,
                                                                 "values": {"name": "نزل"}}).status_code, 400)  # outside the layer's governorate
        r = self.c.post("/api/m/gis.place", json={"name": "مأخذ ماء الميناء", "kind": "critical", "lat": TUNIS[0], "lon": TUNIS[1]})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(self.c.get(f"/api/m/gis.place/{r.json()['id']}").json()["delegation_id"] is not None, True)
        self.assertEqual(self.c.post("/api/m/gis.place", json={"name": "x", "lat": ARIANA[0], "lon": ARIANA[1]}).status_code, 403)
        self.assertEqual(self.c.post("/api/m/gis.hazard_zone", json={"name": "وادي مليان", "kind": "flood", "level": "orange"}).status_code, 200)
        self.assertEqual(self.c.post("/api/m/gis.hazard_zone", json={"name": "x", "governorate_id": self.gov["TN-12"]}).status_code, 403)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"/api/m/gis.survey_campaign/{own}").status_code, 404)
        self.assertEqual(self.c.get(f"/api/m/gis.survey_campaign/{nat}").status_code, 200)  # a national layer
        self.assertEqual(self.c.get("/api/m/gis.place").json()["records"], [])

    def test_update_from_1_0_0_carries_the_campaigns_over(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "gis"}).status_code, 200)
        src = self.w.dev / "addons_src" / "gis"
        keep = self.w.tmp / "gis-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "gis-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["gis"], by="t")
        self.assertEqual(P.installed()["gis"], "1.0.0")
        with P.engine.begin() as c:
            cid = c.execute(sa.insert(P.tables["gis.survey_campaign"]).values(name="مسح المآخذ 2025", state="done")).inserted_primary_key[0]
            for name in ("مأخذ 1", "مأخذ 2"):
                c.execute(sa.insert(P.tables["gis.survey_point"]).values(campaign_id=cid, name=name, kind="hydrant", lat=TUNIS[0], lon=TUNIS[1]))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("gis", "2.0.0", "Yamen")
        P.update("gis", "t")
        lay = self.c.get(f"/api/m/gis.survey_campaign/{cid}").json()
        self.assertEqual((lay["state"], lay["radius_m"], lay["points_count"]), ("closed", 50, 2))
        pts = self.points(cid)
        self.assertEqual([(p["number"], p["state"], p["values"]["name"]) for p in sorted(pts, key=lambda p: p["number"])],
                         [(1, "approved", "مأخذ 1"), (2, "approved", "مأخذ 2")])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class GisTestPostgres(GisTest):
    KIND = "postgresql"
