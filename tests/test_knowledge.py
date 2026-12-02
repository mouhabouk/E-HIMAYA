"""The depth of the knowledge system through the web API, on SQLite and PostgreSQL: the national memory started from an
incident with its facts; the review by a second person; the versions; the readers' published copy and its access; the
governorate scope; the drafts' deletion; the library; and the update 1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import shutil
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.publish import publish
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import FIX, PG_ADMIN, TUNIS

_spec = importlib.util.spec_from_file_location("knowledge_models_pure", Path(__file__).parent.parent / "addons_src" / "knowledge" / "models.py")
M = importlib.util.module_from_spec(_spec)
_spec.loader.exec_module(M)

A = "/api/m/knowledge."
O = "/api/m/opscentres."


class KnowledgePureTest(unittest.TestCase):
    def test_sources_changes_and_durations(self):
        self.assertIsNone(M.sources_ok("تقرير اللجنة | https://pc.tn/r.pdf\nمحضر الاجتماع"))
        self.assertEqual(M.sources_ok("تقرير | http://x"), "رابط المصدر يبدأ بـ https://")
        self.assertEqual(M.sources_ok(" | https://x"), "كل مصدر بعنوانه")
        labels = {k: k for k in M.CONTENT}
        self.assertEqual(M.changed({"title": "a", "lessons": None}, {"title": "a", "lessons": "b"}, labels), "lessons")
        self.assertEqual(M.changed({"lessons": ""}, {"lessons": None}, labels), "")
        a = dt.datetime(2026, 1, 1, 10, 0)
        self.assertEqual((M.duration(a, a + dt.timedelta(minutes=95)), M.duration(a, a + dt.timedelta(minutes=7)), M.duration(a, None)),
                         ("1 س 35 د", "7 د", None))


class KnowledgeTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "knowledge"]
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

    def ok(self, model, rid, name, **params):
        r = self.do(model, rid, name, **params)
        self.assertEqual(r.status_code, 200, r.text)

    def records(self, model, **params):
        return self.c.get(f"{A}{model}", params={"limit": 200, **params}).json()["records"]

    def put(self, model, rid, **vals):
        return self.c.put(f"{A}{model}/{rid}", json=vals)

    # ------------------------------------------------------------------
    def test_memory_review_and_readers(self):
        self.as_("tunis@pc.tn")
        r = self.c.post(f"{O}incident", json={"name": "حريق مستودع بالشرقية", "category": "fire", "classification": "industrial_fire", "severity": 3,
                                              "lat": TUNIS[0], "lon": TUNIS[1]})
        self.assertEqual(r.status_code, 200, r.text)
        inc = r.json()["id"]
        # started from the incident: the facts, its governorate, its times
        e = self.make("entry", incident_id=inc)
        x = self.one("entry", e)
        self.assertEqual((x["title"], x["event_type"], x["governorate_id"][1], x["status"], x["version"]), ("حريق مستودع بالشرقية", "fire", "تونس", "draft", 1))
        self.assertIn("الحادث: حريق مستودع بالشرقية", x["summary"])
        self.assertIn("الوسائل المكلّفة: 0", x["summary"])
        self.assertEqual(self.new("entry", title="x", event_type="fire", started_at="2026-01-02T10:00:00", ended_at="2026-01-01T10:00:00").status_code, 400)
        self.assertEqual(self.new("entry", title="x", event_type="fire", started_at="2026-01-02T10:00:00", sources="تقرير | ftp://x").status_code, 400)
        self.assertEqual(self.new("entry", title="x", event_type="fire", started_at="2026-01-02T10:00:00", governorate_id=self.gov["TN-12"]).status_code, 403)
        # the review: lessons first; never published by its author
        self.assertEqual(self.do("entry", e, "submit").status_code, 400)
        self.assertEqual(self.put("entry", e, lessons="غلق صمامات الغاز أولا", strengths="سرعة الوصول").status_code, 200)
        self.assertEqual(self.one("entry", e)["version"], 2)
        self.ok("entry", e, "submit")
        self.assertEqual(self.put("entry", e, lessons="x").status_code, 409)  # in review
        self.assertEqual(self.do("entry", e, "publish").status_code, 403)  # its author
        self.assertEqual(self.records("memory"), [])
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("entry", e, "request_changes").status_code, 400)  # its note
        self.ok("entry", e, "publish", note="مكتمل")
        x = self.one("entry", e)
        self.assertEqual((x["status"], x["published_version"]), ("published", 4))
        self.assertIn("مدير النظام: موافقة على النسخة 3 (مكتمل)", x["reviews"])
        # the readers: the published copy, by its access
        self.as_("ariana@pc.tn")
        self.assertEqual([m["title"] for m in self.records("memory")], ["حريق مستودع بالشرقية"])
        self.assertEqual(self.c.get(f"{A}entry/{e}").status_code, 404)  # the working copy is Tunis's
        self.assertEqual(self.put("entry", e, lessons="x").status_code, 404)
        # an edit of the published entry does not hide it until the new version is published
        self.as_("tunis@pc.tn")
        self.assertEqual(self.put("entry", e, lessons="غلق صمامات الغاز ثم تبريد الخزانات", access="governorate").status_code, 200)
        self.assertEqual(self.one("entry", e)["status"], "published")
        mem = self.records("memory")[0]
        self.assertEqual((self.one("memory", mem["id"])["lessons"], mem["access"] if "access" in mem else "all"), ("غلق صمامات الغاز أولا", "all"))
        self.ok("entry", e, "submit")
        self.as_("admin@pc.tn")
        self.ok("entry", e, "request_changes", note="أضف التوصيات")
        self.assertEqual(self.one("entry", e)["status"], "draft")
        self.assertEqual(len(self.records("memory")), 1)  # still read
        self.as_("tunis@pc.tn")
        self.put("entry", e, recommendations="اقتناء خزانات تبريد متنقلة")
        self.ok("entry", e, "submit")
        self.as_("admin@pc.tn")
        self.ok("entry", e, "publish")
        mid = self.records("memory")[0]["id"]
        self.assertEqual(self.one("memory", mid)["lessons"], "غلق صمامات الغاز ثم تبريد الخزانات")
        self.assertEqual(self.put("memory", mid, title="x").status_code, 409)
        self.as_("ariana@pc.tn")
        self.assertEqual(self.records("memory"), [])  # now the central and Tunis rooms only
        self.as_("tunis@pc.tn")
        self.assertEqual(len(self.records("memory")), 1)
        # the versions: every save and every move, with what changed
        v = [(r["version"], r["change"]) for r in self.records("entry_version")]
        self.assertEqual(v[0], (10, "published"))
        self.assertIn((2, "edited"), v)
        self.assertIn((7, "changes_requested"), v)
        self.assertIn("الدروس المستخلصة، من يقرؤه بعد النشر", [r["changed"] for r in self.records("entry_version") if r["change"] == "edited"])
        # archived with a reason: the readers lose it; restored as a draft; published once: never deleted
        self.as_("admin@pc.tn")
        self.assertEqual(self.do("entry", e, "archive").status_code, 400)
        self.ok("entry", e, "archive", note="مكرر")
        self.assertEqual(self.records("memory"), [])
        self.ok("entry", e, "restore")
        self.assertEqual(self.do("entry", e, "delete_draft").status_code, 409)
        self.assertEqual(self.c.delete(f"{A}entry/{e}").status_code, 403)
        # a draft never published: deleted by its author only
        self.as_("tunis@pc.tn")
        d = self.make("entry", title="تمرين إخلاء", event_type="exercise", started_at="2026-03-01T09:00:00")
        self.as_("ariana@pc.tn")
        self.assertEqual(self.do("entry", d, "delete_draft").status_code, 404)
        self.as_("tunis@pc.tn")
        self.ok("entry", d, "delete_draft")
        self.assertEqual(self.raw(f"SELECT count(*) FROM knowledge_entry_version WHERE entry_id = {d}"), [(0,)])

    def test_library(self):
        self.as_("tunis@pc.tn")
        self.assertEqual(self.new("article", title="x").status_code, 403)
        self.as_("admin@pc.tn")
        self.assertEqual(self.new("article", title="x", link="javascript:alert(1)").status_code, 400)
        a1 = self.make("article", title="إجراء التدخل في حرائق الغابات", category="الإجراءات", body="المراحل الخمس", link="https://pc.tn/p.pdf")
        self.make("article", title="مذكرة داخلية للغرفة المركزية", category="المراجع", audience="central")
        self.as_("tunis@pc.tn")
        self.assertEqual([r["title"] for r in self.records("article")], ["إجراء التدخل في حرائق الغابات"])
        self.as_("admin@pc.tn")
        self.ok("article", a1, "archive")
        self.assertEqual(self.put("article", a1, body="x").status_code, 409)
        self.as_("tunis@pc.tn")
        self.assertEqual(self.records("article"), [])
        self.as_("admin@pc.tn")
        self.ok("article", a1, "restore")
        self.assertEqual(self.one("article", a1)["body"], "المراحل الخمس")

    def test_update_from_1_0_0_turns_lessons_into_memory(self):
        self.as_("admin@pc.tn")
        self.assertEqual(self.c.post("/api/store/uninstall", json={"key": "knowledge"}).status_code, 200)
        src = self.w.dev / "addons_src" / "knowledge"
        keep = self.w.tmp / "knowledge-2"
        shutil.move(src, keep)
        shutil.copytree(FIX / "knowledge-1.0.0", src)
        shutil.rmtree(self.w.dev / "store")
        publish(self.w.dev)
        P = self.srv.P
        P.install(["knowledge"], by="t")
        self.assertEqual(P.installed()["knowledge"], "1.0.0")
        with P.engine.begin() as c:
            c.execute(sa.insert(P.tables["knowledge.article"]).values(title="دليل الإسعافات", category="مراجع", body="..."))
            c.execute(sa.insert(P.tables["knowledge.lesson"]).values(title="فيضانات نابل 2018", incident_kind="flood", summary="إخلاء مبكر للأحياء المنخفضة"))
        shutil.rmtree(src)
        shutil.move(keep, src)
        publish(self.w.dev)
        P.approve("knowledge", "2.0.0", "Yamen")
        P.update("knowledge", "t")
        e = self.records("entry")
        self.assertEqual([(r["title"], r["status"], r["published_version"]) for r in e], [("فيضانات نابل 2018", "published", 1)])
        self.as_("ariana@pc.tn")
        self.assertEqual(self.one("memory", self.records("memory")[0]["id"])["lessons"], "إخلاء مبكر للأحياء المنخفضة")
        self.assertEqual([r["title"] for r in self.records("article")], ["دليل الإسعافات"])
        names = sa.inspect(P.engine).get_table_names()
        self.assertNotIn("knowledge_lesson", names)
        self.assertTrue(any(n.startswith("_archived_knowledge_lesson_") for n in names))


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class KnowledgeTestPostgres(KnowledgeTest):
    KIND = "postgresql"
