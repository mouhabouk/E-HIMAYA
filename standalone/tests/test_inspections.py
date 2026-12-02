"""The depth of the inspections through the web API, on SQLite and PostgreSQL: the versioned calculation model; the
inspectors' accounts; the mission orders with their places and sections; the report of each place, its score as in the
existing system, its recommendations, signed and sealed; what the rooms read, by the policy and as the inspectorate
decides; the bin; the notices; and the update 1.0.0 -> 2.0.0.
"""

import copy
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
from tests.test_opscentres import FIX, PG_ADMIN

_spec = importlib.util.spec_from_file_location("inspections_models_pure", Path(__file__).parent.parent / "addons_src" / "inspections" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/inspections."


def today():
    return (utcnow() + dt.timedelta(hours=1)).date()


class InspectionsPureTest(unittest.TestCase):
    def test_model_score_and_verdict(self):
        cfg = M.DEFAULT_PROFILE
        self.assertIsNone(M.check_model(cfg))
        bad = copy.deepcopy(cfg)
        bad["items"][0]["weight"] = 4
        self.assertIn("الأفراد", M.check_model(bad))
        bad = copy.deepcopy(cfg)
        bad["weights"]["exit"] = 11
        self.assertEqual(M.check_model(bad), "البنود والحضور وتمرين الخروج لا تساوي 100")
        bad = copy.deepcopy(cfg)
        bad["levels"][-1]["min"] = 5
        self.assertEqual(M.check_model(bad), "المستويات من الأعلى إلى 0")
        self.assertEqual(M.check_model({"axes": []}), "النموذج ناقص")
        self.assertIsNone(M.score(cfg, {}, None, None, None))
        self.assertEqual(M.score(cfg, {k["key"]: "ok" for k in cfg["items"]}, None, None, None), 100)  # missing elements: the items' weight
        # items (3*100 + 8*20)/11 = 42; presence 8/10 = 80; exit 150 s = 75 -> (42*75 + 80*15 + 75*10)/100 = 51
        self.assertEqual(M.score(cfg, {"p0": "ok", "p1": "ko"}, 8, 10, 150), 51)
        self.assertEqual(M.verdict(cfg, 51), "غير جاهز")
        self.assertEqual((M.verdict(cfg, 85), M.verdict(cfg, 70)), ("جاهز", "جاهز بتحفّظ"))
        self.assertEqual(M.exit_value(cfg, 120), 100)
        self.assertEqual(M.exit_value(cfg, 181), 50)
        self.assertEqual(M.audience_flags("both"), (True, True))
        self.assertEqual(M.room_view({"regional_inspection": "no", "regional_score": "yes"}, "regional"), {"inspection": False, "verdict": False, "score": False})


class InspectionsTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["inspections"]
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def setUp(self):
        hr.HrTest.setUp(self)
        for login, room in (("insp@pc.tn", "central"), ("insp2@pc.tn", "central"), ("ops@pc.tn", "central")):
            r = self.c.post("/api/users", json={"name": login.split("@")[0], "login": login, "password": "Room-2026-okay", "apps": self.KEYS, "room": room})
            self.assertEqual(r.status_code, 200, r.text)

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
        return r.json()["result"]

    def records(self, model, **params):
        return self.c.get(f"{A}{model}", params={"limit": 200, **params}).json()["records"]

    def tick(self, hours=0):
        return self.P.run_crons(now=utcnow() + dt.timedelta(hours=hours), force=True)["inspections.tick"]

    def inspector(self, login="insp@pc.tn", **vals):
        iid = self.make("inspector", name="المتفقد سامي", matricule=login.split("@")[0], login=login, phone="+216 98 111 222", **vals)
        self.ok("inspector", iid, "activate")
        return iid

    def mission(self, inspector, *sites, on=None):
        mid = self.make("mission", on_date=(on or today()).isoformat(), at_time="09:00", inspector_id=inspector)
        ids = [self.make("mission_site", mission_id=mid, **s) for s in sites]
        return mid, ids

    # ------------------------------------------------------------------
    def test_settings_and_accounts(self):
        self.as_("admin@pc.tn")
        prof = self.records("profile")
        self.assertEqual([(p["version"], p["active"]) for p in prof], [(1, "yes")])
        self.assertEqual(len(self.records("order_note")), 5)
        pol = self.records("policy")
        self.assertEqual((len(pol), pol[0]["regional_score"], pol[0]["rec_low"]), (1, "no", "central"))
        self.assertEqual(self.new("policy", central_score="no").status_code, 409)  # one policy
        # the active model is never edited: a new version, edited, activated
        self.assertEqual(self.c.put(f"{A}profile/{prof[0]['id']}", json={"name": "x"}).status_code, 409)
        v2 = self.ok("profile", prof[0]["id"], "new_version")["profile"]
        cfg = json.loads(self.one("profile", v2)["config"])
        cfg["weights"] = {"items": 75, "presence": 5, "exit": 20}
        bad = dict(cfg, weights={"items": 75, "presence": 5, "exit": 25})
        self.assertEqual(self.c.put(f"{A}profile/{v2}", json={"config": json.dumps(bad)}).status_code, 400)
        self.assertEqual(self.c.put(f"{A}profile/{v2}", json={"config": "{"}).status_code, 400)
        self.assertEqual(self.c.put(f"{A}profile/{v2}", json={"config": json.dumps(cfg, ensure_ascii=False)}).status_code, 200)
        self.assertIn("الحضور 5 والخروج 20", self.one("profile", v2)["summary"])
        self.ok("profile", v2, "activate")
        self.assertEqual({p["version"]: p["active"] for p in self.records("profile")}, {1: "no", 2: "yes"})
        # accounts: activated with a login, an external one with its end, rejected, lost, closed
        self.assertEqual(self.new("inspector", name="x", matricule="m1", email="bad").status_code, 400)
        a = self.make("inspector", name="المتفقد سامي", matricule="m1", phone="+216 98 111 222")
        self.assertTrue(self.raw("SELECT phone FROM inspections_inspector")[0][0].startswith("v1:"))
        self.assertEqual(self.do("inspector", a, "activate").status_code, 400)  # a login first
        self.assertEqual(self.c.put(f"{A}inspector/{a}", json={"login": "insp@pc.tn"}).status_code, 200)
        self.ok("inspector", a, "activate")
        self.assertEqual(self.new("inspector", name="y", matricule="m1", login="z@pc.tn").status_code, 409)
        x = self.make("inspector", name="خبير خارجي", matricule="x1", kind="external", login="insp2@pc.tn")
        self.assertEqual(self.do("inspector", x, "activate").status_code, 400)  # its end
        self.ok("inspector", x, "activate", expires_on=(today() + dt.timedelta(days=10)).isoformat())
        self.assertEqual(self.new("mission", on_date=(today() + dt.timedelta(days=11)).isoformat(), at_time="09:00", inspector_id=x).status_code, 400)
        r = self.make("inspector", name="مرفوض", matricule="r1")
        self.ok("inspector", r, "reject", reason="الملف ناقص")
        self.assertEqual(self.new("mission", on_date=today().isoformat(), at_time="09:00", inspector_id=r).status_code, 400)
        self.ok("inspector", a, "report_lost")
        self.as_("insp@pc.tn")
        self.assertEqual(self.records("mission"), [])  # a lost phone: nothing
        self.as_("admin@pc.tn")
        self.ok("inspector", a, "reactivate")
        self.assertEqual(self.tick(24 * 12)["closed"], 1)  # the external account past its end
        self.assertEqual(self.one("inspector", x)["status"], "closed")
        # the rooms see none of the settings
        self.as_("tunis@pc.tn")
        self.assertEqual((self.records("profile"), self.records("policy"), self.records("inspector")), ([], [], []))
        self.assertEqual(self.new("inspector", name="z", matricule="z").status_code, 403)

    def test_mission_report_and_rooms(self):
        self.as_("admin@pc.tn")
        ins = self.inspector()
        self.assertEqual(self.new("mission", on_date=(today() - dt.timedelta(days=1)).isoformat(), at_time="09:00", inspector_id=ins).status_code, 400)
        self.assertEqual(self.new("mission", on_date=today().isoformat(), at_time="9h", inspector_id=ins).status_code, 400)
        mid, (s1, s2) = self.mission(ins, {"target": "room", "room": "regional", "governorate_id": self.gov["TN-11"], "sections": "الاتصالات والقاعة، العمليات والتدخّل"},
                                     {"target": "unit", "unit_id": self.unit["bs"]})
        m = self.one("mission", mid)
        self.assertRegex(m["ref"], r"^OM-\d{4}-0001$")
        self.assertEqual((m["status"], m["sites_count"]), ("planned", 2))
        self.assertIn("المقر 1: قاعة العمليات الجهوية بتونس — الأقسام: الاتصالات والقاعة، العمليات والتدخّل", m["order_text"])
        self.assertIn("توصية 1: الاستظهار بأمر المهمة", m["order_text"])
        self.assertEqual(self.new("mission_site", mission_id=mid, target="unit", unit_id=self.unit["bs"]).status_code, 409)  # twice
        self.assertEqual(self.new("mission_site", mission_id=mid, target="unit", unit_id=self.unit["mz"], sections="المطبخ").status_code, 400)
        self.assertEqual(self.do("mission_site", s1, "start").status_code, 403)  # the inspector only
        # the inspector: his mission only
        self.as_("insp@pc.tn")
        self.assertEqual([r["id"] for r in self.records("mission")], [mid])
        self.assertEqual(self.do("mission_site", s1, "leave").status_code, 409)  # arrive first
        self.ok("mission_site", s1, "arrive")
        rid = self.ok("mission_site", s1, "start")["inspection"]
        self.assertEqual(self.one("mission", mid)["status"], "live")
        self.assertEqual(self.new("inspection", mission_id=mid).status_code, 409)
        ans = {a["item_key"]: a["id"] for a in self.records("answer") if a["inspection_id"][0] == rid}
        self.assertEqual(len(ans), 11)
        self.c.put(f"{A}answer/{ans['p0']}", json={"text": "x"})
        self.assertEqual(self.one("answer", ans["p0"])["text"], "الهندام والانضباط")  # as in the model
        self.assertEqual(self.c.put(f"{A}answer/{ans['p0']}", json={"answer": "ok"}).status_code, 200)
        self.assertEqual(self.c.put(f"{A}answer/{ans['p1']}", json={"answer": "ko"}).status_code, 200)
        self.assertEqual(self.c.put(f"{A}inspection/{rid}", json={"present": 8, "expected": 10, "exit_seconds": 150}).status_code, 200)
        r = self.one("inspection", rid)
        self.assertEqual((r["answered"], r["score"], r["verdict"]), (2, 51, "غير جاهز"))  # as the pure rule
        self.assertEqual(self.c.put(f"{A}inspection/{rid}", json={"exit_seconds": 4000}).status_code, 400)
        self.c.put(f"{A}inspection/{rid}", json={"score": 99})
        self.assertEqual(self.one("inspection", rid)["score"], 51)  # computed
        for k in ans:
            if k not in ("p0", "p1"):
                self.c.put(f"{A}answer/{ans[k]}", json={"answer": "ok"})
        self.assertEqual(self.new("recommendation", inspection_id=rid, text="تجديد الشهادات").status_code, 400)  # its priority
        self.assertEqual(self.new("recommendation", inspection_id=rid, text="x", priority="high", item_key="zz").status_code, 400)
        r1 = self.make("recommendation", inspection_id=rid, text="تجديد معدات الحماية الفردية", priority="high", item_key="p1")
        self.make("recommendation", inspection_id=rid, text="تحيين سجل الصيانة", priority="low")
        self.make("recommendation", inspection_id=rid, text="شكر الفريق على الانضباط", kind="general")
        w = self.make("recommendation", inspection_id=rid, text="خطأ", priority="low")
        self.ok("recommendation", w, "withdraw")
        self.assertEqual(self.do("inspection", rid, "submit").status_code, 400)  # the head's name
        self.c.put(f"{A}inspection/{rid}", json={"head_name": "الرائد كمال", "summary": "قاعة جاهزة إلا معدات الحماية"})
        self.ok("inspection", rid, "submit")
        r = self.one("inspection", rid)
        self.assertEqual((r["state"], r["score"], r["verdict"]), ("submitted", 88, "جاهز"))
        self.assertRegex(r["receipt"], r"^T-\d{8}-01$")
        self.assertRegex(r["seal"], "^[0-9a-f]{64}$")
        self.assertEqual((r["central_score"], r["regional_score"]), ("yes", "no"))  # the policy
        self.assertEqual(self.c.put(f"{A}inspection/{rid}", json={"summary": "x"}).status_code, 409)  # sealed
        self.assertEqual(self.c.put(f"{A}answer/{ans['p0']}", json={"answer": "ko"}).status_code, 409)
        self.assertEqual(self.new("recommendation", inspection_id=rid, text="x", kind="general").status_code, 409)
        self.assertEqual(self.ok("inspection", rid, "verify"), None)
        self.assertEqual(self.one("mission", mid)["status"], "live")  # the unit is left
        # the unit's report: the rooms read nothing of it
        self.ok("mission_site", s2, "arrive")
        u = self.ok("mission_site", s2, "start")["inspection"]
        for a in self.records("answer"):
            if a["inspection_id"][0] == u:
                self.c.put(f"{A}answer/{a['id']}", json={"answer": "note"})
        self.make("recommendation", inspection_id=u, text="صيانة الشاحنة", priority="high")
        self.c.put(f"{A}inspection/{u}", json={"head_name": "النقيب هالة"})
        self.ok("inspection", u, "submit")
        self.assertEqual(self.one("inspection", u)["score"], 60)
        self.assertEqual(self.one("mission", mid)["status"], "done")
        self.assertEqual(self.records("room_result"), [])  # an inspector reads no room result
        # the rooms: the regional room of Tunis reads its room's inspection, without the score; the central room with it
        self.as_("tunis@pc.tn")
        rr = self.records("room_result")
        self.assertEqual([(x["place"], x["verdict"], x["score"]) for x in rr], [("قاعة العمليات الجهوية بتونس", "جاهز", None)])
        self.assertEqual(self.one("room_result", rr[0]["id"])["recommendations"], "[عالية] تجديد معدات الحماية الفردية")
        self.assertEqual((self.records("inspection"), self.records("mission"), self.records("recommendation")), ([], [], []))
        self.assertEqual(self.c.get(f"{A}inspection/{rid}").status_code, 404)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("room_result"), [])
        self.as_("ops@pc.tn")
        rr = self.records("room_result")
        self.assertEqual([(x["audience"], x["score"]) for x in rr], [("central", 88)])
        self.assertEqual(self.one("room_result", rr[0]["id"])["recommendations"], "[عالية] تجديد معدات الحماية الفردية؛ [منخفضة] تحيين سجل الصيانة")
        # the inspectorate decides after: the score to the regional room, a recommendation withheld
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("inspection", u, "set_disclosure", room="central", inspection="yes", verdict="yes", score="yes").status_code, 409)
        self.ok("inspection", rid, "set_disclosure", room="regional", inspection="yes", verdict="yes", score="yes")
        self.ok("recommendation", r1, "set_audience", central="yes", regional="no")
        self.as_("tunis@pc.tn")
        rr = self.records("room_result")
        self.assertEqual((rr[0]["score"], self.one("room_result", rr[0]["id"])["recommendations"]), (88, None))
        # the bin: the rooms lose it, restored as it was
        self.as_("admin@pc.tn")
        self.ok("inspection", rid, "to_bin", reason="تقرير مكرر")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.records("room_result"), [])
        self.as_("admin@pc.tn")
        self.ok("inspection", rid, "restore")
        self.assertEqual(self.one("inspection", rid)["state"], "submitted")
        self.ok("inspection", rid, "verify")
        # the seal finds a change made outside the platform
        with self.P.engine.begin() as c:
            c.execute(sa.text(f"UPDATE inspections_inspection SET summary = 'مغيّر' WHERE id = {rid}"))
        self.assertEqual(self.do("inspection", rid, "verify").status_code, 409)
        # the policy applied to every report
        pol = self.records("policy")[0]["id"]
        self.assertEqual(self.c.put(f"{A}policy/{pol}", json={"central_inspection": "no"}).status_code, 200)
        self.ok("policy", pol, "apply_all")
        self.as_("ops@pc.tn")
        self.assertEqual(self.records("room_result"), [])

    def test_cancel_notices_and_previous_score(self):
        self.as_("admin@pc.tn")
        ins = self.inspector()
        tomorrow = today() + dt.timedelta(days=1)
        m1, (s,) = self.mission(ins, {"target": "unit", "unit_id": self.unit["mz"]}, on=tomorrow)
        self.as_("insp@pc.tn")
        self.assertEqual(self.do("mission_site", s, "start").status_code, 409)  # not today
        self.as_("admin@pc.tn")
        out = self.tick()
        self.assertEqual((out["notices"], out["reminders"]), (1, 0))
        self.assertEqual(self.tick()["notices"], 0)  # once
        self.ok("mission", m1, "cancel", reason="تغيير البرنامج")
        self.assertEqual(self.one("mission", m1)["status"], "cancelled")
        self.assertEqual(self.c.put(f"{A}mission/{m1}", json={"at_time": "10:00"}).status_code, 409)
        # two reports of the same place: the second carries the first's score
        scores = []
        for answer in ("ko", "ok"):
            mid, (s,) = self.mission(ins, {"target": "unit", "unit_id": self.unit["ar"]})
            self.as_("insp@pc.tn")
            rid = self.ok("mission_site", s, "start")["inspection"]
            self.assertEqual(self.do("mission_site", s, "start").status_code, 409)  # one report per place
            for a in self.records("answer"):
                if a["inspection_id"][0] == rid:
                    self.c.put(f"{A}answer/{a['id']}", json={"answer": answer})
            self.c.put(f"{A}inspection/{rid}", json={"head_name": "رئيس الوحدة"})
            self.ok("inspection", rid, "submit")
            scores.append(self.one("inspection", rid))
            self.as_("admin@pc.tn")
            self.assertEqual(self.do("mission", mid, "cancel", reason="x").status_code, 409)  # done
        self.assertEqual([(r["score"], r["previous_score"]) for r in scores], [(20, None), (100, 20)])
        self.assertEqual(self.records("room_result"), [])  # units: nothing for the rooms
        self.assertEqual(self.c.delete(f"{A}inspection/{scores[0]['id']}").status_code, 403)

    def test_update_from_1_0_0_keeps_the_visits(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "inspections"}).status_code, 200)
        src = self.w.dev / "addons_src" / "inspections"
        keep = self.w.tmp / "inspections-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "inspections-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["inspections"], by="t")
        self.assertEqual(P.installed()["inspections"], "1.0.0")
        with P.engine.begin() as c:
            sid = c.execute(sa.insert(P.tables["inspections.site"]).values(name="مصنع النسيج", kind="صناعي")).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["inspections.visit"]).values(site_id=sid, date=dt.date(2025, 5, 4), result="reserve", notes="مخارج النجدة"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("inspections", "2.0.0", "Yamen")
        P.update("inspections", "t")
        self.assertEqual(self.raw("SELECT result, notes FROM inspections_visit"), [("reserve", "مخارج النجدة")])
        self.assertEqual(self.records("site")[0]["name"], "مصنع النسيج")
        self.assertEqual(self.new("site", name="x").status_code, 409)  # read only
        self.assertEqual([(p["version"], p["active"]) for p in self.records("profile")], [(1, "yes")])
        self.assertEqual(len(self.records("policy")), 1)
        ins = self.inspector()
        self.mission(ins, {"target": "room", "room": "central"})


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class InspectionsTestPostgres(InspectionsTest):
    KIND = "postgresql"
