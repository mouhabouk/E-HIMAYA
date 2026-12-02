"""The depth of AI image and video analysis through the web API, on SQLite and PostgreSQL: the cameras and their field
of view, the device key apart from the camera (administrator only, renewed), the signed events of a tower's edge
computer (signature, clock, 3 of 5), the plain frames confirmed by the server, one open detection per camera and
family (smoke raised to fire), the room's decision, the expiry, the governorate scope, and the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import hashlib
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

_spec = importlib.util.spec_from_file_location("vision_models_pure", Path(__file__).parent.parent / "addons_src" / "vision" / "models.py")
V = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(V)

A = "/api/m/vision."
SHA = hashlib.sha256(b"frame").hexdigest()


class VisionPureTest(unittest.TestCase):
    def test_signing_and_field_of_view(self):
        at = dt.datetime(2026, 7, 14, 14, 5, 0, 123, tzinfo=dt.timezone(dt.timedelta(hours=1)))
        self.assertEqual(V.canon_at(at), "2026-07-14T13:05:00Z")
        self.assertEqual((V.canon_conf(0.87), V.canon_conf(1), V.canon_conf("0.12345")), ("0.87", "1", "0.1235"))
        key = "ab" * 32
        s = V.sign(key, "TWR-0001", "2026-07-14T13:05:00Z", "fire", "0.87", "4", "5", SHA)
        self.assertEqual(len(s), 64)
        self.assertNotEqual(s, V.sign(key, "TWR-0001", "2026-07-14T13:05:00Z", "fire", "0.88", "4", "5", SHA))
        cam = {"lat": 36.8, "lon": 10.2, "bearing_deg": 90, "fov_deg": 60, "range_m": 5000}
        self.assertTrue(V.sees(cam, 36.8, 10.24))  # east, 3.6 km
        self.assertFalse(V.sees(cam, 36.83, 10.2))  # north: out of the opening
        self.assertFalse(V.sees(cam, 36.8, 10.3))  # east but 9 km
        self.assertTrue(V.sees({**cam, "fov_deg": 360}, 36.83, 10.2))
        ring = V.wedge(36.8, 10.2, 90, 60, 5000)
        self.assertEqual((ring[0], ring[-1]), ([10.2, 36.8], [10.2, 36.8]))


class VisionTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["vision"]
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

    def timeline(self, model, rid):
        return [m["kind"] for m in self.c.get(f"{A}{model}/{rid}/timeline").json()]

    def key_of(self, cam_id):
        return next(r["key"] for r in self.records("device_key") if r["camera_id"][0] == cam_id)

    def event(self, cam, key, label="smoke", conf=0.82, hits=4, frames=5, at=None, signature=None):
        at = (at or utcnow()).replace(microsecond=0)
        sig = signature or V.sign(key, cam["code"], V.canon_at(at), label, V.canon_conf(conf), str(hits), str(frames), SHA)
        return self.new("frame", camera_id=cam["id"], at=at.isoformat(), label=label, confidence=conf, hits=hits, frames=frames,
                        frame_sha256=SHA, signature=sig)

    def frame(self, cid, label, conf, at=None):
        return self.new("frame", camera_id=cid, at=(at or utcnow()).isoformat(), label=label, confidence=conf)

    # ------------------------------------------------------------------
    def test_towers_keys_and_signed_events(self):
        self.as_("tunis@pc.tn")
        fixed = self.make("camera", name="كاميرا الميناء", governorate_id=self.gov["TN-12"])
        c = self.one("camera", fixed)
        self.assertEqual((c["code"], c["governorate_id"][1], c["fov_deg"]), ("CAM-0001", "تونس", 360))  # its own governorate
        self.assertNotIn("device_key", c)
        self.assertEqual(self.new("camera", name="برج", kind="tower").status_code, 400)  # a tower needs its place
        self.assertEqual(self.new("camera", name="برج", kind="tower", lat=36.8, lon=10.2, fov_deg=400).status_code, 400)
        tid = self.make("camera", name="برج بوقرنين", kind="tower", lat=36.72, lon=10.33, bearing_deg=120, fov_deg=90, range_m=12000)
        tower = self.one("camera", tid)
        self.assertEqual(tower["code"], "TWR-0002")
        # the key: never to the room, read by the administrator only
        self.assertEqual(self.records("device_key"), [])
        menus = lambda: [m["model"] for a in self.c.get("/api/apps").json() if a["key"] == "vision" for m in a["menus"]]
        self.assertNotIn("vision.device_key", menus())
        self.as_("admin@pc.tn")
        self.assertIn("vision.device_key", menus())
        key = self.key_of(tid)
        self.assertRegex(key, "^[0-9a-f]{64}$")
        self.assertNotIn(key, str(self.raw("SELECT key FROM vision_device_key")))  # encrypted at rest
        self.as_("tunis@pc.tn")
        # a tower's events are signed by its computer
        self.assertEqual(self.new("frame", camera_id=tid, at=utcnow().isoformat(), label="smoke", confidence=0.9).status_code, 401)
        self.assertEqual(self.event(tower, key, signature="0" * 64).status_code, 401)
        self.assertEqual(self.event(tower, "cd" * 32).status_code, 401)
        self.assertEqual(self.event(tower, key, hits=2).status_code, 400)  # 3 of 5 at least
        self.assertEqual(self.event(tower, key, at=utcnow() - dt.timedelta(minutes=30)).status_code, 400)  # the clock
        self.assertEqual(self.event(tower, key, conf=0.3).status_code, 422)
        r = self.event(tower, key)
        self.assertEqual(r.status_code, 200, r.text)
        f = self.one("frame", r.json()["id"])
        self.assertEqual((f["origin"], f["confirmed"]), ("edge", "yes"))
        d = self.records("detection")
        self.assertEqual([(x["label"], x["family"], x["state"], x["frames_count"]) for x in d], [("smoke", "alert", "new", 1)])
        # smoke then fire raises the same detection, a second fire does not repeat it
        self.assertEqual(self.event(tower, key, label="fire", conf=0.91, hits=5).status_code, 200)
        self.assertEqual(self.event(tower, key, label="fire", conf=0.88).status_code, 200)
        d = self.records("detection")
        self.assertEqual([(x["label"], x["frames_count"], x["confidence"]) for x in d], [("fire", 3, 0.91)])
        self.assertIn("raised", self.timeline("detection", d[0]["id"]))
        self.assertEqual(d[0]["name"], "لهب · برج بوقرنين")
        self.assertEqual(self.one("camera", tid)["open_detections"], 1)
        # the key is renewed by the administrator: the old one stops
        self.assertEqual(self.do("camera", tid, "rotate_key").status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("camera", tid, "rotate_key").status_code, 200)
        new_key = self.key_of(tid)
        self.assertNotEqual(new_key, key)
        self.assertEqual(self.event(tower, key).status_code, 401)
        self.assertEqual(self.event(tower, new_key).status_code, 200)
        self.assertEqual(self.new("device_key", camera_id=tid).status_code, 409)
        # removed then installed again: the new records never show the timeline of the archived ones
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "vision"}).status_code, 200)
        self.P.install(["vision"], by="t")
        again = self.make("camera", name="برج جديد", kind="tower", lat=36.72, lon=10.33, governorate_id=self.gov["TN-11"])
        again = self.make("camera", name="برج ثان", kind="tower", lat=36.72, lon=10.33, governorate_id=self.gov["TN-11"])
        self.assertEqual(again, tid)  # the same id as the archived tower, with its keys and detections
        self.assertFalse({"detection", "key"} & set(self.timeline("camera", again)))
        self.assertEqual(self.raw("SELECT count(*) FROM ir_message WHERE res_model LIKE '~%~vision.%'")[0][0] > 0, True)

    def test_plain_frames_detections_and_the_room(self):
        self.as_("tunis@pc.tn")
        cid = self.make("camera", name="كاميرا الغابة", kind="drone", lat=36.9, lon=10.1)
        self.assertEqual(self.one("camera", cid)["code"], "DRN-0001")
        self.assertEqual(self.frame(cid, "fire", 0.3).status_code, 422)  # under the minimum, dropped
        self.assertEqual(self.frame(cid, "fire", 1.4).status_code, 400)
        for conf in (0.7, 0.5, 0.8):
            self.assertEqual(self.frame(cid, "fire", conf).status_code, 200)
        self.assertEqual(self.records("detection"), [])  # 2 of the last frames at the alert confidence
        fid = self.frame(cid, "fire", 0.9).json()["id"]
        self.assertEqual(self.one("frame", fid)["confirmed"], "yes")
        self.assertEqual(self.c.put(f"{A}frame/{fid}", json={"confidence": 0.1}).status_code, 409)
        for _ in range(3):
            self.frame(cid, "other", 0.95)
        for _ in range(3):
            self.frame(cid, "person_in_water", 0.9)
        d = {x["family"]: x for x in self.records("detection")}
        self.assertEqual((d["alert"]["label"], d["person"]["label"]), ("fire", "person_in_water"))  # "other" makes none
        self.assertEqual(self.one("camera", cid)["open_detections"], 2)
        self.assertEqual(self.new("detection", camera_id=cid, label="fire").status_code, 409)
        self.assertEqual(self.c.put(f"{A}detection/{d['alert']['id']}", json={"state": "confirmed"}).status_code, 409)
        # another governorate sees nothing and sends nothing
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("detection"), [])
        self.assertEqual(self.frame(cid, "fire", 0.9).status_code, 404)
        self.assertEqual(self.do("detection", d["person"]["id"], "confirm").status_code, 404)
        # the room decides
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("detection", d["person"]["id"], "dismiss").status_code, 400)  # a reason
        self.assertEqual(self.do("detection", d["person"]["id"], "dismiss", reason="عوّامة في الماء").status_code, 200)
        self.assertEqual(self.do("detection", d["person"]["id"], "confirm").status_code, 409)
        self.assertEqual(self.one("detection", d["person"]["id"])["state"], "false")
        self.assertEqual(self.one("camera", cid)["open_detections"], 1)
        # a new person after the false alarm opens a new suggestion; nobody decides: it expires
        for _ in range(3):
            self.frame(cid, "person", 0.85)
        self.assertEqual(self.one("camera", cid)["open_detections"], 2)
        self.assertEqual(self.do("detection", d["alert"]["id"], "confirm", note="أُرسلت وسيلة تدخل").status_code, 200)
        out = self.P.run_crons(now=utcnow() + dt.timedelta(hours=7), force=True)["vision.tick"]
        self.assertEqual(out, {"expired": 1})
        self.assertEqual(self.one("camera", cid)["open_detections"], 0)
        self.assertEqual(self.one("detection", d["alert"]["id"])["state"], "confirmed")

    def test_update_from_1_0_0_keeps_cameras_and_detections(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "vision"}).status_code, 200)
        src = self.w.dev / "addons_src" / "vision"
        keep = self.w.tmp / "vision-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "vision-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["vision"], by="t")
        self.assertEqual(P.installed()["vision"], "1.0.0")
        with P.engine.begin() as c:
            cam = c.execute(sa.insert(P.tables["vision.camera"]).values(name="برج زغوان", kind="tower",
                                                                         governorate_id=self.gov["TN-11"])).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["vision.detection"]).values(camera_id=cam, at=dt.datetime(2025, 8, 1, 15), label="crowd",
                                                                     confidence=0.7, state="new"))
            c.execute(sa.insert(P.tables["vision.detection"]).values(camera_id=cam, at=dt.datetime(2025, 8, 2, 9), label="smoke",
                                                                     confidence=0.9, state="confirmed"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("vision", "2.0.0", "Yamen")
        P.update("vision", "t")
        self.assertEqual(self.raw("SELECT code, kind, fov_deg, status, open_detections FROM vision_camera"), [("TWR-0001", "tower", 360, "active", 1)])
        self.assertEqual(self.raw("SELECT label, family, state, governorate_id, name FROM vision_detection ORDER BY id"),
                         [("person", "person", "new", self.gov["TN-11"], "شخص · برج زغوان"),
                          ("smoke", "alert", "confirmed", self.gov["TN-11"], "دخان · برج زغوان")])
        key = self.key_of(cam)
        self.assertRegex(key, "^[0-9a-f]{64}$")
        tower = self.one("camera", cam)
        self.assertEqual(self.event(tower, key, label="fire").status_code, 200)
        self.assertEqual(len([d for d in self.records("detection") if d["state"] == "new"]), 2)  # the person suggestion and the new fire


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class VisionTestPostgres(VisionTest):
    KIND = "postgresql"
