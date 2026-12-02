"""The depth of the reports system through the web API, on SQLite and PostgreSQL: rooms and what each one sees,
the status workflow, claims, claim deadlines, escalation and referral, location verification, call cards, encrypted
fields and their whole-word search, checked and encrypted attachments, and the update 1.0.0 -> 2.0.0 with data.
"""

import datetime as dt
import importlib
import os
import re
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.publish import publish
from tests.test_platform import PG_ADMIN, World

FIX = Path(__file__).resolve().parent / "fixtures"
TUNIS = (36.8065, 10.1815)
PNG = b"\x89PNG\r\n\x1a\n" + b"\x00" * 60


class ReportsTest(unittest.TestCase):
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
        self.assertEqual(self.c.post("/api/store/install", json={"keys": ["reports"]}).status_code, 200)
        for login, room in (("tunis@pc.tn", "TN-11"), ("ariana@pc.tn", "TN-12")):
            r = self.c.post("/api/users", json={"name": f"غرفة {room}", "login": login, "password": "Room-2026-okay",
                                                "apps": ["reports"], "room": room})
            self.assertEqual(r.status_code, 200, r.text)
        self.c.post("/api/admin/reveal", json={})

    def tearDown(self):
        self.P.engine.dispose()
        self.w.close()
        os.environ.pop("EH_DATABASE_URL", None)

    def as_(self, login, pw=None):
        self.c.post("/api/auth/logout")
        pw = pw or ("Himaya-2026-ok" if login.startswith("admin") else "Room-2026-okay")
        r = self.c.post("/api/auth/login", json={"login": login, "password": pw}).json()
        self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]}).status_code, 200)

    def new(self, **vals):
        body = {"kind": "fire", "lat": TUNIS[0], "lon": TUNIS[1], "text_original": "حريق في عمارة بحي النصر",
                "caller_phone": "+21698111222", **vals}
        r = self.c.post("/api/m/reports.report", json=body)
        self.assertEqual(r.status_code, 200, r.text)
        return self.c.get(f"/api/m/reports.report/{r.json()['id']}").json()

    def do(self, rid, name, **params):
        return self.c.post(f"/api/m/reports.report/{rid}/do/{name}", json=params)

    def move(self, rid, state, note=None):
        return self.c.post(f"/api/m/reports.report/{rid}/state", json={"state": state, "note": note})

    def raw(self, sql):
        with self.P.engine.connect() as c:
            return c.execute(sa.text(sql)).all()

    # ------------------------------------------------------------------
    def test_encrypted_fields_and_whole_word_search(self):
        rec = self.new()
        self.assertRegex(rec["tracking_code"], r"^EH-\d\d-11-\d{7}$")
        self.assertEqual(rec["text_original"], "حريق في عمارة بحي النصر")  # decrypted for the user
        text, phone, bi = self.raw("SELECT text_original, caller_phone, text_original__bi FROM reports_report")[0]
        self.assertTrue(text.startswith("v1:") and phone.startswith("v1:"))
        self.assertNotIn("عمارة", text + phone + (bi or ""))
        self.assertNotIn("__bi", " ".join(rec))
        for q, n in (("عمارة", 1), ("عماره", 1), ("النصر حريق", 1), ("عما", 0), ("+21698111222", 1)):
            with self.subTest(q=q):
                self.assertEqual(self.c.get("/api/m/reports.report", params={"q": q}).json()["total"], n)

    def test_rooms_see_their_governorate_only(self):
        rid = self.new()["id"]
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get("/api/m/reports.report").json()["total"], 1)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get("/api/m/reports.report").json()["total"], 0)
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}").status_code, 404)
        self.assertEqual(self.do(rid, "claim").status_code, 404)
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}/timeline").status_code, 404)
        self.assertEqual(self.c.get("/api/kanban/reports.report").json()["columns"][0]["count"], 0)

    def test_workflow_claims_and_timeline(self):
        rid = self.new()["id"]
        self.as_("tunis@pc.tn")
        self.assertEqual(self.move(rid, "closed").status_code, 409)  # received -> closed is not a move
        self.assertEqual(self.c.put(f"/api/m/reports.report/{rid}", json={"status": "closed"}).status_code, 200)
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}").json()["status"], "received")  # readonly
        self.assertEqual(self.move(rid, "in_progress").status_code, 200)
        rec = self.c.get(f"/api/m/reports.report/{rid}").json()
        self.assertEqual((rec["claimed_room"], rec["status"]), ("TN-11", "in_progress"))  # claimed by its first move
        self.assertTrue(rec["first_response_at"])
        self.assertEqual(self.do(rid, "team_on_scene").status_code, 200)
        self.assertEqual(self.move(rid, "rejected").status_code, 400)  # a reason is required
        self.assertEqual(self.move(rid, "closed", "أُطفئ الحريق").status_code, 200)
        self.assertEqual(self.c.put(f"/api/m/reports.report/{rid}", json={"address": "x"}).status_code, 409)
        kinds = [m["kind"] for m in self.c.get(f"/api/m/reports.report/{rid}/timeline").json()]
        self.assertEqual(kinds, ["state", "action", "state", "create"])
        # another room cannot take a report already claimed
        rid2 = self.new()["id"]
        self.as_("admin@pc.tn")
        self.assertEqual(self.do(rid2, "claim").status_code, 200)
        self.as_("tunis@pc.tn")
        r = self.do(rid2, "claim")
        self.assertEqual(r.status_code, 409)
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid2}").json()["claimed_room_name"], "الغرفة المركزية")
        self.assertEqual(self.c.delete(f"/api/m/reports.report/{rid2}").status_code, 403)  # never deleted by a room
        self.assertEqual(self.c.delete("/api/m/reports.escalation/1").status_code, 403)

    def test_deadline_escalation_and_referral(self):
        rid = self.new(kind="sos")["id"]
        rec = self.c.get(f"/api/m/reports.report/{rid}").json()
        self.assertEqual(rec["sla_band"], "critical")  # SOS is always critical
        later = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(minutes=2)
        self.assertEqual(self.P.run_crons(now=later)["reports.sla"], {"late": 1})
        self.assertEqual(self.P.run_crons(now=later), {})  # not due again yet
        rec = self.c.get(f"/api/m/reports.report/{rid}").json()
        self.assertEqual(rec["escalation_state"], "late")
        self.assertEqual(self.do(rid, "refer", to=self.gov("TN-12"), reason="الولاية المجاورة أقرب").status_code, 200)
        self.assertEqual(self.do(rid, "refer", to=self.gov("TN-12"), reason="ثانية").status_code, 409)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do(rid, "accept_referral").status_code, 403)  # only the referred room answers
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get("/api/m/reports.report").json()["total"], 1)  # referred: Ariana sees it
        self.assertEqual(self.do(rid, "accept_referral", note="نتكفل").status_code, 200)
        rec = self.c.get(f"/api/m/reports.report/{rid}").json()
        self.assertEqual((rec["escalation_state"], rec["claimed_room"]), ("referral_accepted", "TN-12"))
        steps = [e["kind"] for e in self.c.get("/api/m/reports.escalation").json()["records"]]
        self.assertEqual(sorted(steps), ["late", "referral", "referral_accepted"])

    def gov(self, code):
        return self.raw(f"SELECT id FROM base_governorate WHERE code = '{code}'")[0][0]

    def test_unverified_location_waits_for_the_central_room(self):
        rid = self.new(lat=None, lon=None)["id"]
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}").json()["geo_state"], "pending")
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get("/api/m/reports.report").json()["total"], 0)
        self.as_("admin@pc.tn")
        self.assertEqual(self.do(rid, "verify_geo", governorate=self.gov("TN-11")).status_code, 200)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.c.get("/api/m/reports.report").json()["total"], 1)

    def test_call_card_raises_the_band_never_lowers_it(self):
        rid = self.new(kind="fire")["id"]
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}").json()["sla_band"], "normal")
        r = self.do(rid, "take_call", answers={"trapped": "yes"})
        self.assertEqual(r.status_code, 200, r.text)
        self.assertEqual(r.json()["result"]["band"], "critical")
        rec = self.c.get(f"/api/m/reports.report/{rid}").json()
        self.assertEqual((rec["call_card_floor"], rec["sla_band"]), ("critical", "critical"))
        self.do(rid, "take_call", answers={"trapped": "no"})  # answered again: never lower than before
        self.assertEqual(self.c.get(f"/api/m/reports.report/{rid}").json()["call_card_floor"], "critical")
        self.assertEqual(self.c.get("/api/m/reports.call_card_answer").json()["total"], 1)
        # a medical card is approved only after the medical staff validated it
        card = self.c.post("/api/m/reports.call_card", json={"title": "إسعاف 2", "kind": "medical", "content": {
            "title": "إسعاف", "questions": [{"id": "life", "text": "هل الحياة في خطر؟"}]}}).json()["id"]
        cc = lambda s, n=None: self.c.post(f"/api/m/reports.call_card/{card}/state", json={"state": s, "note": n})
        self.assertEqual(cc("submitted").status_code, 200)
        self.assertEqual(cc("approved").status_code, 409)
        self.c.post(f"/api/m/reports.call_card/{card}/do/validate_medical", json={"name": "د. سلمى"})
        self.assertEqual(cc("approved").status_code, 200)
        states = {r["version"]: r["status"] for r in self.c.get("/api/m/reports.call_card", params={"f_kind": "medical"}).json()["records"]}
        self.assertEqual(states, {1: "retired", 2: "approved"})  # one approved version per category
        bad = self.c.post("/api/m/reports.call_card", json={"title": "x", "kind": "fire", "content": {
            "title": "x", "questions": [{"id": "a", "text": "?", "when": {"question": "b", "answer": "yes"}}, {"id": "b", "text": "?"}]}})
        self.assertEqual(bad.status_code, 400)

    def test_attachments_are_checked_and_encrypted(self):
        rid = self.new()["id"]
        up = lambda data, ctype, name="photo.png": self.c.post(
            f"/api/m/reports.report/{rid}/attachments", content=data, headers={"Content-Type": ctype, "X-Filename": name})
        ok = up(PNG, "image/png").json()
        self.assertEqual(ok["status"], "ok")
        bad = up(b"<html><script>alert(1)</script></html>", "image/png", "x.png").json()
        self.assertEqual((bad["status"], bad["reason"]), ("quarantined", "disallowed_type"))
        lie = up(PNG, "image/jpeg", "y.jpg").json()
        self.assertEqual(lie["reason"], "type_mismatch")
        got = self.c.get(f"/api/attachments/{ok['id']}")
        self.assertEqual((got.content, got.headers["content-type"]), (PNG, "image/png"))
        self.assertIn("sandbox", got.headers["content-security-policy"])
        self.assertEqual(self.c.get(f"/api/attachments/{bad['id']}").status_code, 409)  # never served
        stored = next((self.w.home / "var" / "filestore").rglob(ok["sha256"])).read_bytes()
        self.assertNotIn(b"PNG", stored)  # encrypted at rest
        self.as_("ariana@pc.tn")
        self.assertEqual(self.c.get(f"/api/attachments/{ok['id']}").status_code, 404)  # outside its room

    def test_update_from_1_0_0_carries_the_data_over(self):
        self.as_("admin@pc.tn")
        self.c.post("/api/store/uninstall", json={"key": "reports"})
        src = self.w.dev / "addons_src" / "reports"
        keep = self.w.tmp / "reports-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "reports-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)  # a store that offers only 1.0.0
        P = self.srv.P
        P.install(["reports"], by="t")
        self.assertEqual(P.installed()["reports"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["reports.report"]).values(
                ref="R-1", kind="road", priority="p1", state="dispatched", lat=TUNIS[0], lon=TUNIS[1],
                description="اصطدام سيارتين قرب المحطة", caller_phone="+21697000000",
                reported_at=dt.datetime(2026, 11, 30, 10, 0)))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("reports", "2.0.0", "Yamen")
        P.update("reports", "t")
        r = self.raw("SELECT status, kind, priority_score, tracking_code, description, text_original, caller_phone, sla_band "
                     "FROM reports_report")[0]
        self.assertEqual(r[:3], ("in_progress", "traffic_accident", 90))
        self.assertRegex(r[3], r"^EH-26-00-\d{7}$")
        self.assertIsNone(r[4])  # no clear copy stays
        self.assertTrue(r[5].startswith("v1:") and r[6].startswith("v1:"))
        self.assertEqual(r[7], "critical")
        rec = self.c.get("/api/m/reports.report", params={"q": "سيارتين"}).json()["records"]
        self.assertEqual(rec[0]["text_original"], "اصطدام سيارتين قرب المحطة")


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class ReportsTestPostgres(ReportsTest):
    KIND = "postgresql"
