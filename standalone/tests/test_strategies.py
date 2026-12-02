"""The depth of strategies, seasonal programmes and securings through the web API, on SQLite and PostgreSQL: the
strategies menu of the administrator, the programme's points with their checks and warnings, the totals against the
file's, the approval and the life cycle by the dates, the versions with what changed, the actions late by themselves,
the securings (level, log and cases, the report frozen with its digest), the governorate scope, and the update
1.0.0 -> 2.0.0.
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

_spec = importlib.util.spec_from_file_location("strategies_models_pure", Path(__file__).parent.parent / "addons_src" / "strategies" / "models.py")
S = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(S)

A = "/api/m/strategies."
TODAY = (utcnow() + dt.timedelta(hours=1)).date()


class StrategiesPureTest(unittest.TestCase):
    def test_checks_warnings_diff_and_digest(self):
        self.assertIsNone(S.position_check(None, None))
        self.assertEqual(S.position_check(36.8, None), "خط العرض وخط الطول معا")
        self.assertEqual(S.position_check(48.8, 2.3), "الموقع خارج البلاد التونسية")
        self.assertEqual(S.warnings_of({"lat": None, "lifeguards_planned": 2, "lifeguards_deployed": 3}), "دون موقع بعد؛ منقذون أكثر من المبرمج")
        self.assertIsNone(S.warnings_of({"lat": 36.8, "lon": 10.3, "lifeguards_planned": 2, "lifeguards_deployed": 2}))
        self.assertEqual(S.diff({"status": "open", "staff": 2}, {"status": "closed", "staff": 2}, {"status": "الحالة"},
                                {"status": {"open": "مفتوحة", "closed": "مغلقة"}}), ["الحالة: مفتوحة ← مغلقة"])
        self.assertEqual(S.digest(["a", None, 1]), S.digest(["a", "", "1"]))
        self.assertNotEqual(S.digest(["a", "b"]), S.digest(["ab"]))


class StrategiesTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["strategies"]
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
        return self.c.get(f"{A}{model}/{rid}/timeline").json()

    # ------------------------------------------------------------------
    def test_programme_points_versions_and_life_cycle(self):
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("programme", name="x").status_code, 403)
        self.as_("admin@pc.tn")
        start, end = TODAY + dt.timedelta(days=3), TODAY + dt.timedelta(days=60)
        self.assertEqual(self.new("programme", name="x", valid_from=end.isoformat(), valid_to=start.isoformat()).status_code, 400)
        pid = self.make("programme", name="برنامج الاصطياف", kind="summer_beaches", valid_from=start.isoformat(),
                        valid_to=end.isoformat(), stated_points=3, stated_lifeguards=10)
        self.assertEqual(self.one("programme", pid)["code"], f"PRG-{start.year}-01")
        self.assertEqual(self.do("programme", pid, "approve").status_code, 400)  # no points
        pt = dict(programme_id=pid, kind="beach_post", governorate_id=self.gov["TN-11"])
        p1 = self.make("point", ref="TN-01", name="شاطئ المرسى", lat=36.88, lon=10.33, staff=3, lifeguards_planned=4, phone="+21698111222", **pt)
        self.assertEqual(self.new("point", ref="TN-01", name="مكرر", **pt).status_code, 409)
        self.assertEqual(self.new("point", ref="TN-02", name="باريس", lat=48.8, lon=2.3, **pt).status_code, 400)
        p2 = self.make("point", ref="TN-02", name="شاطئ قمرت", staff=2, lifeguards_planned=4, lifeguards_deployed=5, **pt)
        self.assertEqual(self.one("point", p2)["warning"], "دون موقع بعد؛ منقذون أكثر من المبرمج")
        self.assertTrue(self.raw("SELECT phone FROM strategies_point WHERE ref = 'TN-01'")[0][0].startswith("v1:"))
        self.make("point", ref="AR-01", name="شاطئ رواد", programme_id=pid, governorate_id=self.gov["TN-12"], lat=36.95, lon=10.2,
                  lifeguards_planned=3, status="postponed")
        p = self.one("programme", pid)
        self.assertEqual((p["points_count"], p["no_position"], p["governorates_count"], p["staff_total"], p["lifeguards_total"]), (3, 1, 2, 5, 8))
        self.assertEqual(p["totals_note"], "المنقذون: الملف 10 والمجموع 8")  # the postponed point does not count
        # approved: runs at its first day, every change to a point is a version
        self.assertEqual(self.do("programme", pid, "approve").status_code, 200)
        self.assertEqual(self.one("programme", pid)["state"], "approved")
        self.assertEqual(self.c.put(f"{A}programme/{pid}", json={"valid_to": (end + dt.timedelta(days=5)).isoformat()}).status_code, 409)
        self.as_("tunis@pc.tn")
        self.assertEqual({r["ref"] for r in self.records("point")}, {"TN-01", "TN-02"})  # its own governorate's points
        self.assertEqual(self.c.put(f"{A}point/{p1}", json={"status": "closed"}).status_code, 200)
        self.assertEqual(self.c.put(f"{A}point/{p1}", json={"governorate_id": self.gov["TN-12"]}).status_code, 403)
        self.as_("admin@pc.tn")
        p = self.one("programme", pid)
        self.assertEqual((p["version"], p["open_points"]), (2, 1))
        rev = [m["body"] for m in self.timeline("programme", pid) if m["kind"] == "revision"]
        self.assertEqual(rev, ["النسخة 2 · النقطة TN-01: الحالة: مفتوحة ← مغلقة"])
        self.assertEqual(self.P.run_crons(now=utcnow() + dt.timedelta(days=4), force=True)["strategies.tick"]["running"], 1)
        self.assertEqual(self.one("programme", pid)["state"], "running")
        self.assertEqual(self.P.run_crons(now=utcnow() + dt.timedelta(days=61), force=True)["strategies.tick"]["ended"], 1)
        self.assertEqual(self.one("programme", pid)["state"], "ended")
        self.assertEqual(self.c.put(f"{A}point/{p2}", json={"staff": 9}).status_code, 409)  # an ended programme is frozen
        self.assertEqual(self.c.put(f"{A}programme/{pid}", json={"name": "y"}).status_code, 409)
        # actions: late by themselves
        late = self.make("action", programme_id=pid, name="تكوين المنقذين", owner="الإدارة الفرعية للتكوين",
                         deadline=(TODAY + dt.timedelta(days=1)).isoformat(), progress=40)
        self.assertEqual(self.one("action", late)["state"], "doing")
        self.assertEqual(self.new("action", programme_id=pid, name="x", progress=140).status_code, 400)
        self.assertEqual(self.P.run_crons(now=utcnow() + dt.timedelta(days=3), force=True)["strategies.tick"]["late"], 1)
        self.assertEqual(self.one("action", late)["state"], "late")
        self.assertEqual(self.c.put(f"{A}action/{late}", json={"progress": 100}).status_code, 200)
        self.assertEqual(self.one("action", late)["state"], "done")
        self.assertEqual(self.c.put(f"{A}action/{late}", json={"progress": 50}).status_code, 409)

    def test_securings_and_the_strategies_menu(self):
        self.as_("tunis@pc.tn")
        at = utcnow().replace(microsecond=0) + dt.timedelta(days=2)
        sec = dict(title="مباراة الدربي", kind="presence", place="ملعب رادس", starts_at=at.isoformat(),
                   ends_at=(at + dt.timedelta(hours=4)).isoformat())
        self.assertEqual(self.new("securing", **{**sec, "ends_at": at.isoformat()}).status_code, 400)
        sid = self.make("securing", **sec, governorate_id=self.gov["TN-12"], agents=40, vehicles=6, expected_people=45000)
        s = self.one("securing", sid)
        self.assertEqual((s["code"], s["governorate_id"][1], s["level"]), (f"SEC-{at.year}-0001", "تونس", "normal"))
        self.assertEqual(self.do("securing", sid, "raise_level").status_code, 400)
        self.assertEqual(self.do("securing", sid, "raise_level", reasons="أكثر من 40 ألف متفرج").status_code, 200)
        self.assertEqual(self.do("securing", sid, "raise_level", reasons="x").status_code, 409)
        self.assertEqual(self.new("securing_log", securing_id=sid, text="قبل البداية").status_code, 409)
        self.assertEqual(self.do("securing", sid, "start").status_code, 400)  # a commander first
        self.c.put(f"{A}securing/{sid}", json={"commander": "الرائد سامي"})
        self.assertEqual(self.do("securing", sid, "start").status_code, 200)
        self.make("securing_log", securing_id=sid, text="تمركز الوسائل عند البوابات")
        self.make("securing_log", securing_id=sid, kind="case", persons=1, text="إغماء في المدرج الشمالي، إسعاف في المكان")
        self.make("securing_log", securing_id=sid, kind="case", persons=2, text="جرح طفيف عند المخرج")
        self.assertEqual(self.one("securing", sid)["cases_count"], 2)
        # another governorate sees nothing
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("securing"), [])
        self.assertEqual(self.new("securing_log", securing_id=sid, text="x").status_code, 404)
        self.assertEqual(self.do("securing", sid, "close", report="x").status_code, 404)
        # the report frozen with its digest
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("securing", sid, "close", report="  ").status_code, 400)
        self.assertEqual(self.do("securing", sid, "close", report="مرّ التأمين دون حادث خطير؛ حالتان أُسعفتا", lessons="بوابة شمالية ضيقة").status_code, 200)
        s = self.one("securing", sid)
        self.assertRegex(s["report_sha256"], "^[0-9a-f]{64}$")
        self.assertEqual(self.c.put(f"{A}securing/{sid}", json={"agents": 10}).status_code, 409)
        self.assertEqual(self.new("securing_log", securing_id=sid, text="بعد الإغلاق").status_code, 409)
        self.assertEqual(self.do("securing", sid, "verify").status_code, 200)
        with self.P.engine.begin() as c:  # someone changes the stored report behind the platform's back
            c.execute(sa.text(f"UPDATE strategies_securing SET report = 'تقرير آخر' WHERE id = {sid}"))
        self.assertEqual(self.do("securing", sid, "verify").status_code, 409)
        self.assertEqual([m["body"] for m in self.timeline("securing", sid) if m["kind"] == "verify"],
                         ["البصمة مطابقة: التقرير لم يتغير"])  # the failed check rolled back with its refusal
        # the strategies menu: the administrator's, shown by audience
        self.assertEqual(self.new("item", key="national", name="x", body="y").status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.new("item", key="National", name="x", body="y").status_code, 400)
        self.assertEqual(self.new("item", key="national", name="x").status_code, 400)  # a page or a link
        self.assertEqual(self.new("item", key="national", name="x", link="javascript:alert(1)").status_code, 400)
        self.make("item", key="national_strategy", name="الاستراتيجية الوطنية للحد من مخاطر الكوارث", body="نص الاستراتيجية", position=1)
        self.make("item", key="sendai", name="إطار سنداي", link="https://www.undrr.org/sendai-framework", audience="central", position=2)
        self.make("item", key="hidden", name="مسودة", body="...", active="no")
        self.assertEqual(self.new("item", key="sendai", name="x", body="y").status_code, 409)
        self.assertEqual(len(self.records("item")), 3)
        self.as_("tunis@pc.tn")
        self.assertEqual([r["key"] for r in self.records("item")], ["national_strategy"])

    def test_update_from_1_0_0_keeps_programmes_and_actions(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "strategies"}).status_code, 200)
        src = self.w.dev / "addons_src" / "strategies"
        keep = self.w.tmp / "strategies-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "strategies-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["strategies"], by="t")
        self.assertEqual(P.installed()["strategies"], "1.0.0")
        with P.engine.begin() as c:
            pid = c.execute(sa.insert(P.tables["strategies.programme"]).values(name="البرنامج الوطني للتجهيز", year_start=2025, year_end=2030,
                                                                               budget=1.5e6, state="running")).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["strategies.action"]).values(programme_id=pid, name="اقتناء شاحنات إطفاء", owner="إدارة التجهيز", progress=35))
            c.execute(sa.insert(P.tables["strategies.action"]).values(programme_id=pid, name="بناء مركز تكوين", progress=100))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("strategies", "2.0.0", "Yamen")
        P.update("strategies", "t")
        self.assertEqual(self.raw("SELECT name, code, state, budget FROM strategies_programme"), [("البرنامج الوطني للتجهيز", "PRG-2025-01", "approved", 1.5e6)])
        p = self.one("programme", pid)
        self.assertEqual((p["valid_from"], p["valid_to"]), ("2025-01-01", "2030-12-31"))
        self.assertEqual(self.raw("SELECT name, state FROM strategies_action ORDER BY id"), [("اقتناء شاحنات إطفاء", "doing"), ("بناء مركز تكوين", "done")])
        self.assertEqual(self.P.run_crons(force=True)["strategies.tick"]["running"], 1)


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class StrategiesTestPostgres(StrategiesTest):
    KIND = "postgresql"
