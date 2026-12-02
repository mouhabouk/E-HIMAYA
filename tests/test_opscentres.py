"""The depth of the operations rooms through the web API, on SQLite and PostgreSQL: the operational level of each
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


class OpsTest(unittest.TestCase):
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
        self.assertEqual(self.c.post("/api/store/install", json={"keys": [M]}).status_code, 200)
        for login, room in (("tunis@pc.tn", "TN-11"), ("ariana@pc.tn", "TN-12")):
            r = self.c.post("/api/users", json={"name": f"غرفة {room}", "login": login, "password": "Room-2026-okay",
                                                "apps": [M], "room": room})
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

    # ------------------------------------------------------------------
    def test_levels_and_who_may_change_them(self):
        self.assertEqual(self.raw("SELECT count(*), min(level) FROM opscentres_level")[0], (24, "normal"))  # one per governorate
        rid = self.incident()
        self.assertEqual(self.rec("incident", rid)["command_level"], "regional")
        tn, ar = self.level_id("TN-11"), self.level_id("TN-12")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.move("level", tn, "crisis").status_code, 400)  # a reason is required
        self.assertEqual(self.move("level", tn, "disaster", "x").status_code, 403)  # a disaster is central
        self.assertEqual(self.move("level", ar, "crisis", "x").status_code, 403)  # not its governorate
        self.assertEqual(self.move("level", tn, "crisis", "أمطار طوفانية").status_code, 200)
        inc = self.rec("incident", rid)
        self.assertEqual((inc["op_level"], inc["command_level"], inc["command_level_reason"]), ("crisis", "central", "مستوى الولاية"))
        self.assertIn("level", self.timeline("incident", rid))
        self.as_("admin@pc.tn")
        self.assertEqual(self.move("level", tn, "disaster", "فيضانات").status_code, 200)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.move("level", tn, "normal", "x").status_code, 403)  # nor lifted by the region
        self.as_("admin@pc.tn")
        self.assertEqual(self.move("level", tn, "normal", "انحسرت المياه").status_code, 200)
        inc = self.rec("incident", rid)
        self.assertEqual((inc["op_level"], inc["command_level"]), ("normal", "regional"))
        self.assertEqual(self.c.delete(f"/api/m/{M}.level/{tn}").status_code, 403)
        self.assertEqual(self.c.post(f"/api/m/{M}.level", json={"governorate_id": self.gov["TN-11"]}).status_code, 409)

    def test_incident_classification_scope_and_command_level(self):
        r = self.c.post(f"/api/m/{M}.incident", json={"name": "x", "category": "fire", "classification": "beach"})
        self.assertEqual(r.status_code, 400)  # not a classification of fires
        self.assertEqual(self.c.post(f"/api/m/{M}.incident", json={"name": "x", "category": "fire", "severity": 9}).status_code, 400)
        self.assertEqual(self.rec("incident", self.incident(severity=5))["command_level_reason"], "الخطورة")
        nowhere = self.mk("incident", name="بلاغ دون موقع", category="other")
        self.assertEqual(self.rec("incident", nowhere)["command_level"], "central")  # no lead governorate
        rid = self.incident()
        inc = self.rec("incident", rid)
        self.assertEqual((inc["governorate_id"][1], inc["command_level"], inc["op_level"]), ("تونس", "regional", "normal"))
        self.as_("ariana@pc.tn")
        self.assertEqual(self.get("incident", rid).status_code, 404)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.put(f"/api/m/{M}.incident/{rid}", json={"severity": 4}).status_code, 200)
        self.assertEqual(self.rec("incident", rid)["command_level"], "central")  # the critical severity
        self.assertEqual(self.c.put(f"/api/m/{M}.incident/{rid}", json={"severity": 2}).status_code, 200)
        self.assertEqual(self.do("incident", rid, "add_governorate", governorate=self.gov["TN-12"], reason="امتد الحريق").status_code, 200)
        self.assertEqual(self.do("incident", rid, "add_governorate", governorate=self.gov["TN-12"], reason="x").status_code, 409)
        self.assertEqual(self.rec("incident", rid)["command_level_reason"], "عدة ولايات")
        self.assertEqual(self.do("incident", rid, "set_command_level", level="regional", reason="x").status_code, 403)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.get("incident", rid).status_code, 200)  # a participant sees it
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("incident", rid, "set_command_level", level="regional", reason="تكفي الجهة").status_code, 200)
        inc = self.rec("incident", rid)
        self.assertEqual((inc["command_level"], inc["command_level_manual"]), ("regional", True))
        self.assertEqual(self.do("incident", rid, "set_command_level", level="auto", reason="x").status_code, 200)
        self.assertEqual(self.rec("incident", rid)["command_level"], "central")
        self.assertEqual(self.move("incident", rid, "closed").status_code, 400)  # the outcome first
        self.c.put(f"/api/m/{M}.incident/{rid}", json={"outcome": "resolved"})
        self.assertEqual(self.move("incident", rid, "closed").status_code, 200)
        self.assertEqual(self.c.put(f"/api/m/{M}.incident/{rid}", json={"name": "y"}).status_code, 409)
        self.assertEqual(self.move("incident", rid, "open").status_code, 400)
        self.assertEqual(self.move("incident", rid, "open", "عودة الاشتعال").status_code, 200)
        self.assertIsNone(self.rec("incident", rid)["outcome"])

    def test_assignments_and_their_steps(self):
        rid = self.incident()
        self.as_("tunis@pc.tn")
        a = self.mk("assignment", incident_id=rid, unit_id=self.unit["TN-11"], resource="FPT-12", resource_kind="fire_engine",
                    contact_phone="+21698333444")
        r = self.c.post(f"/api/m/{M}.assignment", json={"incident_id": rid, "unit_id": self.unit["TN-11"], "resource": "FPT-12"})
        self.assertEqual(r.status_code, 409)  # the same means is not engaged twice
        self.assertTrue(self.raw("SELECT contact_phone FROM opscentres_assignment")[0][0].startswith("v1:"))
        self.assertEqual(self.move("assignment", a, "released").status_code, 409)  # ordered -> released is not a move
        self.assertEqual(self.move("assignment", a, "on_scene").status_code, 200)
        rec = self.rec("assignment", a)
        self.assertTrue(rec["en_route_at"] and rec["on_scene_at"])  # going straight on scene fills the departure
        self.c.put(f"/api/m/{M}.incident/{rid}", json={"outcome": "resolved"})
        self.assertEqual(self.move("incident", rid, "closed").status_code, 409)  # means still engaged
        self.assertEqual(self.move("assignment", a, "released").status_code, 200)
        self.assertEqual(self.c.put(f"/api/m/{M}.assignment/{a}", json={"crew_count": 4}).status_code, 409)
        b = self.mk("assignment", incident_id=rid, unit_id=self.unit["TN-11"], resource="FPT-12")  # free again
        self.assertEqual(self.move("assignment", b, "cancelled").status_code, 400)
        self.assertEqual(self.move("assignment", b, "cancelled", "لم تعد لازمة").status_code, 200)
        self.assertEqual(self.move("incident", rid, "closed").status_code, 200)
        self.assertEqual(self.timeline("incident", rid).count("assignment"), 5)
        self.assertEqual(self.c.delete(f"/api/m/{M}.assignment/{a}").status_code, 403)
        self.assertEqual(self.c.post(f"/api/m/{M}.assignment", json={"incident_id": rid, "unit_id": self.unit["TN-11"]}).status_code, 409)

    def test_support_between_governorates(self):
        rid = self.incident()
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.post(f"/api/m/{M}.request", json={"incident_id": rid, "to_governorate_id": self.gov["TN-11"],
                                                                  "resource_kind": "boat", "reason": "x"}).status_code, 409)
        q = self.mk("request", incident_id=rid, to_governorate_id=self.gov["TN-12"], resource_kind="water_tanker", quantity=1,
                    reason="نفاد الماء")
        self.assertEqual(self.rec("request", q)["from_room_name"], "الغرفة الجهوية تونس")
        self.assertEqual(self.move("request", q, "approved").status_code, 403)  # not the asked governorate
        self.as_("ariana@pc.tn")
        self.assertEqual(self.get("request", q).status_code, 200)
        self.assertEqual(self.get("incident", rid).status_code, 404)  # not yet part of it
        self.assertEqual(self.do("request", q, "approve_and_assign", unit=self.unit["TN-11"]).status_code, 403)
        self.assertEqual(self.do("request", q, "approve_and_assign", unit=self.unit["TN-12"], resource="CCF-3").status_code, 200)
        self.assertEqual(self.rec("request", q)["status"], "approved")
        inc = self.rec("incident", rid)  # the supporting governorate joined
        self.assertEqual(inc["command_level_reason"], "عدة ولايات")
        a = self.c.get(f"/api/m/{M}.assignment").json()["records"]
        self.assertEqual((len(a), a[0]["resource"], a[0]["request_id"][0]), (1, "CCF-3", q))
        self.assertEqual(self.move("request", q, "cancelled").status_code, 409)  # already answered
        self.as_("tunis@pc.tn")
        q2 = self.mk("request", incident_id=rid, to_governorate_id=self.gov["TN-12"], resource_kind="drone", reason="استطلاع")
        self.as_("ariana@pc.tn")
        self.assertEqual(self.move("request", q2, "refused").status_code, 400)
        self.assertEqual(self.move("request", q2, "cancelled", "x").status_code, 403)  # only the asking room
        self.assertEqual(self.move("request", q2, "refused", "لا مسيّرة متاحة").status_code, 200)
        self.assertIn("request", self.timeline("incident", rid))

    def test_directives_and_acknowledgements(self):
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.post(f"/api/m/{M}.directive", json={"title": "x", "body": "y"}).status_code, 403)
        self.as_("admin@pc.tn")
        d = self.mk("directive", title="رفع الجاهزية", body="رفع جاهزية الوحدات تحسبا للأمطار", urgency="urgent")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.get("directive", d).status_code, 404)  # a draft stays central
        self.as_("admin@pc.tn")
        self.assertEqual(self.move("directive", d, "issued").status_code, 200)
        self.assertEqual(self.rec("directive", d)["target_count"], 24)
        self.assertEqual(self.do("directive", d, "acknowledge").status_code, 409)  # the central room does not acknowledge
        self.assertEqual(self.c.put(f"/api/m/{M}.directive/{d}", json={"title": "z"}).status_code, 409)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("directive", d, "acknowledge", note="تم").status_code, 200)
        self.assertEqual(self.do("directive", d, "acknowledge").status_code, 409)
        self.assertEqual(self.c.get(f"/api/m/{M}.directive_ack").json()["total"], 1)  # its own line only
        self.as_("ariana@pc.tn")
        self.assertEqual(self.do("directive", d, "acknowledge").status_code, 200)
        self.assertEqual(self.rec("directive", d)["ack_count"], 2)
        one = self.raw(f"SELECT acked_by FROM opscentres_directive_ack WHERE governorate_id = {self.gov['TN-11']}")[0][0]
        self.assertEqual(one, "غرفة TN-11")
        self.as_("admin@pc.tn")
        d2 = self.mk("directive", title="خاصة بتونس", body="...", governorate_id=self.gov["TN-11"])
        self.move("directive", d2, "issued")
        self.as_("ariana@pc.tn")
        self.assertEqual(self.get("directive", d2).status_code, 404)

    def test_shifts_one_open_per_centre(self):
        cid = self.mk("centre", name="قاعة عمليات تونس", level="regional", governorate_id=self.gov["TN-11"])
        self.as_("tunis@pc.tn")
        s = self.mk("shift", centre_id=cid, team="الفريق أ", chief="الرائد علي", ready_units=6)
        self.assertEqual(self.rec("shift", s)["date"], dt.datetime.now(dt.timezone.utc).date().isoformat())
        self.assertEqual(self.c.post(f"/api/m/{M}.shift", json={"centre_id": cid, "team": "ب"}).status_code, 409)
        self.assertEqual(self.move("shift", s, "closed").status_code, 400)
        self.assertEqual(self.move("shift", s, "closed", "سُلمت المناوبة دون إشكال").status_code, 200)
        self.assertEqual(self.rec("shift", s)["handover"], "سُلمت المناوبة دون إشكال")
        self.mk("shift", centre_id=cid, team="الفريق ب")
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"/api/m/{M}.shift").json()["total"], 0)
        self.assertEqual(self.c.post(f"/api/m/{M}.shift", json={"centre_id": cid}).status_code, 404)

    def test_merge_moves_the_means(self):
        a, b = self.incident(name="دخان كثيف"), self.incident(name="حريق المستودع")
        x = self.mk("assignment", incident_id=a, unit_id=self.unit["TN-11"], resource="VSAV-1")
        self.assertEqual(self.do("incident", a, "merge", target=a).status_code, 409)
        self.assertEqual(self.move("incident", a, "merged").status_code, 409)  # only through the button
        self.assertEqual(self.do("incident", a, "merge", target=b).status_code, 200)
        inc = self.rec("incident", a)
        self.assertEqual((inc["status"], inc["merged_into"][0]), ("merged", b))
        self.assertEqual(self.rec("assignment", x)["incident_id"][0], b)
        self.assertIn("merge", self.timeline("incident", b))

    def test_update_from_1_0_0_carries_the_data_over(self):
        self.as_("admin@pc.tn")
        self.c.post("/api/store/uninstall", json={"key": M})
        src = self.w.dev / "addons_src" / M
        keep = self.w.tmp / "ops-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "opscentres-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)  # a store that offers only 1.0.0
        P = self.srv.P
        P.install([M], by="t")
        self.assertEqual(P.installed()[M], "1.0.0")
        with P.engine.begin() as c:
            cid = c.execute(sa.insert(P.tables["opscentres.centre"]).values(name="قاعة تونس", level="regional")).inserted_primary_key[0]
            c.execute(sa.insert(P.tables["opscentres.shift"]).values(centre_id=cid, date=dt.date(2026, 11, 30), team="أ",
                                                                      chief="علي", ready_units=5))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve(M, "2.0.1", "Yamen")
        P.update(M, "t")
        r = self.raw("SELECT state, team, handover, started_at FROM opscentres_shift")[0]
        self.assertEqual(r[:2], ("closed", "أ"))
        self.assertTrue(r[2] and r[3])
        self.assertEqual(self.raw("SELECT count(*) FROM opscentres_level")[0][0], 24)  # the hook ran on update
        self.assertEqual(self.c.post(f"/api/m/{M}.shift", json={"centre_id": cid, "team": "ب"}).status_code, 200)


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class OpsTestPostgres(OpsTest):
    KIND = "postgresql"
