"""The depth of the two mother panels through the web API, on SQLite and PostgreSQL: the national thresholds (their
catalogue from the installed systems, their bounds, their history, their reach to the system that reads them, a value
changed elsewhere); the administrator's announcements and their acknowledgement; the periodic account review; and the
updates 1.0.0 -> 2.0.0.
"""

import datetime as dt
import importlib.util
import unittest
from pathlib import Path

import sqlalchemy as sa

from ehimaya.env import utcnow
from tests import test_hr as hr
from tests import test_opscentres as ops
from tests.test_opscentres import PG_ADMIN


def _load(name):
    spec = importlib.util.spec_from_file_location(f"{name}_models_pure", Path(__file__).parent.parent / "addons_src" / name / "models.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


S = _load("settings")
AD = _load("admin")


class MotherPureTest(unittest.TestCase):
    def test_rules(self):
        self.assertEqual(S.spec_of("alerts.max_days", 7), ("days", 1, 30))
        self.assertEqual(S.spec_of("x.y", 4), ("count", 0, 40))
        self.assertEqual([S.bounds_error(5, 1, 30), S.bounds_error(31, 1, 30) is not None, S.bounds_error(True, 0, 1) is not None], [None, True, True])
        man = {"alerts": {"setting": [{"key": "max_days", "kind": "int", "default": 7, "string": "مدة"}, {"key": "j", "kind": "json"}]}}
        self.assertEqual(S.catalogue(man), [("alerts.max_days", "alerts", "مدة", 7)])
        u = {"is_admin": False, "room": "TN-11", "apps": ["opscentres"]}
        self.assertEqual([AD.reaches("all", None, None, u), AD.reaches("central", None, None, u), AD.reaches("room", "TN-11", None, u),
                          AD.reaches("system", None, "opscentres", u), AD.reaches("system", None, "fleet", u)], [True, False, True, True, False])
        now = dt.datetime(2026, 6, 1)
        self.assertEqual([AD.in_window(None, None, now), AD.in_window(now, now, now), AD.in_window(None, now + dt.timedelta(1), now)], [True, False, True])
        self.assertEqual([AD.can_revoke({"login": "a", "is_admin": True}, "a", 3) is not None, AD.can_revoke({"login": "b", "is_admin": True}, "a", 1) is not None,
                          AD.can_revoke({"login": "b", "is_admin": False}, "a", 1)], [True, True, None])


class MotherTest(unittest.TestCase):
    KIND = "sqlite"
    KEYS = ["opscentres", "citizens", "alerts", "admin", "settings"]
    setUp = hr.HrTest.setUp
    tearDown = ops.OpsTest.tearDown
    as_ = ops.OpsTest.as_
    raw = ops.OpsTest.raw

    def records(self, model, **params):
        r = self.c.get(f"/api/m/{model}", params={"limit": 200, **params})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["records"]

    def one(self, model, rid):
        r = self.c.get(f"/api/m/{model}/{rid}")
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()

    def do(self, model, rid, name, **params):
        return self.c.post(f"/api/m/{model}/{rid}/do/{name}", json=params)

    def ok(self, model, rid, name, **params):
        r = self.do(model, rid, name, **params)
        self.assertEqual(r.status_code, 200, r.text)

    def setting(self, key):
        with self.P.engine.connect() as c:
            r = c.execute(sa.select(self.P.ir_setting.c.value).where(self.P.ir_setting.c.key == key)).first()
        return r.value if r else None

    # ------------------------------------------------------------------
    def test_thresholds(self):
        self.as_("admin@pc.tn")
        self.P.run_crons(now=utcnow(), force=True)  # the catalogue follows the systems installed after the platform's own
        p = {r["key"]: r for r in self.records("settings.parameter")}
        self.assertTrue({"alerts.max_days", "alerts.four_eyes", "citizens.committee_max", "opscentres.critical_severity"} <= set(p))
        x = p["alerts.max_days"]
        self.assertEqual((x["number"], x["default"], x["low"], x["high"], x["unit"], x["applies"]), (7, 7, 1, 30, "days", "yes"))
        rid = x["id"]
        self.assertEqual(self.c.post("/api/m/settings.parameter", json={"key": "x"}).status_code, 409)
        self.assertEqual(self.do("settings.parameter", rid, "change", value=40, reason="موسم الفيضانات").status_code, 400)
        self.assertEqual(self.do("settings.parameter", rid, "change", value=10, reason="x").status_code, 400)
        self.ok("settings.parameter", rid, "change", value=10, reason="موسم الفيضانات")
        self.assertEqual(self.setting("alerts.max_days"), "10")  # reaches the system at once
        self.assertEqual(self.do("settings.parameter", rid, "change", value=10, reason="مرة أخرى").status_code, 409)
        self.assertEqual(self.c.put(f"/api/m/settings.parameter/{rid}", json={"number": 2}).status_code, 200)
        self.assertEqual(self.one("settings.parameter", rid)["number"], 10)  # read only but through the button
        # a regional room reads nothing to change
        self.as_("tunis@pc.tn")
        self.assertEqual(self.do("settings.parameter", rid, "reset", reason="رجوع للأصل").status_code, 403)
        self.as_("admin@pc.tn")
        # changed elsewhere: adopted within bounds, set back outside
        self.assertEqual(self.c.put("/api/settings/alerts", json={"max_days": 12}).status_code, 200)
        self.assertEqual(self.P.run_crons(now=utcnow(), force=True)["settings.tick"]["adopted"], 1)
        self.assertEqual(self.one("settings.parameter", rid)["number"], 12)
        self.assertEqual(self.c.put("/api/settings/alerts", json={"max_days": 365}).status_code, 200)
        self.assertEqual(self.P.run_crons(now=utcnow(), force=True)["settings.tick"]["restored"], 1)
        self.assertEqual(self.setting("alerts.max_days"), "12")
        self.ok("settings.parameter", rid, "reset", reason="نهاية الموسم")
        h = [(r["kind"], r["before"], r["after"]) for r in self.records("settings.change", f_parameter_id=rid)]
        self.assertEqual(h, [("reset", 12, 7), ("restored", None, 12), ("outside", 10, 12), ("change", 7, 10)])
        self.assertEqual(self.c.put(f"/api/m/settings.change/{self.records('settings.change')[0]['id']}", json={"reason": "x"}).status_code, 409)

    def test_announcements_and_account_review(self):
        self.as_("admin@pc.tn")
        mk = lambda **v: self.c.post("/api/m/admin.notice", json=v)  # noqa: E731
        self.assertEqual(mk(title="x", body="y", audience="room").status_code, 400)
        self.assertEqual(mk(title="x", body="y", audience="system", app_key="nothing").status_code, 400)
        n1 = mk(title="صيانة المنصة ليلة السبت", body="انقطاع من 1 إلى 3 صباحا", audience="all", ack_required="yes").json()["id"]
        n2 = mk(title="تمرين إخلاء بتونس", body="الخميس 10:00", audience="room", governorate_id=self.gov["TN-11"]).json()["id"]
        n3 = mk(title="انتهى", body="—", audience="all", ends_at=(utcnow() + dt.timedelta(hours=1)).isoformat()).json()["id"]
        for n in (n1, n2, n3):
            self.ok("admin.notice", n, "publish")
        self.as_("ariana@pc.tn")
        self.assertEqual(sorted(r["id"] for r in self.records("admin.notice")), sorted([n1, n3]))
        self.assertEqual(self.do("admin.notice", n1, "publish").status_code, 403)
        self.as_("tunis@pc.tn")
        self.assertEqual(sorted(r["id"] for r in self.records("admin.notice")), sorted([n1, n2, n3]))
        self.ok("admin.notice", n1, "acknowledge")
        self.assertEqual(self.do("admin.notice", n1, "acknowledge").status_code, 409)
        self.assertEqual(self.do("admin.notice", n2, "acknowledge").status_code, 409)  # asks for none
        self.as_("admin@pc.tn")
        self.assertEqual(self.one("admin.notice", n1)["acks"], 1)
        self.assertEqual([r["login"] for r in self.records("admin.ack")], ["tunis@pc.tn"])
        self.assertEqual(self.c.put(f"/api/m/admin.notice/{n1}", json={"audience": "central"}).status_code, 409)
        self.assertEqual(self.P.run_crons(now=utcnow() + dt.timedelta(hours=2), force=True)["admin.tick"]["archived"], 1)
        self.assertEqual(self.one("admin.notice", n3)["status"], "archived")
        # the account review
        rv = self.c.post("/api/m/admin.review", json={"name": "مراجعة ديسمبر"}).json()["id"]
        self.assertEqual(self.c.post("/api/m/admin.review", json={"name": "ثانية"}).status_code, 409)
        lines = {r["login"]: r for r in self.records("admin.review_line", f_review_id=rv)}
        self.assertEqual(set(lines), {"admin@pc.tn", "tunis@pc.tn", "ariana@pc.tn"})
        self.assertEqual(lines["tunis@pc.tn"]["apps"], "، ".join(self.KEYS))
        self.assertEqual(self.do("admin.review_line", lines["admin@pc.tn"]["id"], "revoke", note="x").status_code, 409)  # himself
        self.assertEqual(self.do("admin.review", rv, "close").status_code, 409)
        self.ok("admin.review_line", lines["tunis@pc.tn"]["id"], "keep")
        self.ok("admin.review_line", lines["admin@pc.tn"]["id"], "keep")
        self.as_("ariana@pc.tn")  # signed in before it is disabled
        self.assertEqual(self.c.get("/api/m/admin.review").status_code, 200)
        self.assertEqual(self.c.get("/api/m/admin.review").json()["records"], [])
        self.as_("admin@pc.tn")
        self.ok("admin.review_line", lines["ariana@pc.tn"]["id"], "revoke", note="نُقل إلى إدارة أخرى")
        self.assertEqual(self.raw("SELECT active FROM ir_user WHERE login = 'ariana@pc.tn'")[0][0] in (False, 0), True)
        self.assertEqual(self.raw("SELECT count(*) FROM ir_history WHERE action = 'account_disabled'"), [(1,)])
        self.ok("admin.review", rv, "close")
        x = self.one("admin.review", rv)
        self.assertEqual((x["status"], x["lines"], x["revoked"], x["pending"]), ("closed", 3, 1, 0))
        self.c.post("/api/auth/logout")
        r = self.c.post("/api/auth/login", json={"login": "ariana@pc.tn", "password": "Room-2026-okay"})
        self.assertNotEqual(r.status_code, 200)

    def _migrate(self, key, sql):
        """admin and settings come with the platform and are never removed: their migration runs on rows written as the
        first version wrote them."""
        spec = importlib.util.spec_from_file_location(f"{key}_mig", self.w.dev / "addons_src" / key / "migrations" / "2.0.0.py")
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        with self.P.engine.begin() as c:
            for q in sql:
                c.execute(sa.text(q))
            mod.migrate(c)

    def test_update_settings_from_1_0_0(self):
        self.as_("admin@pc.tn")
        self._migrate("settings", ["ALTER TABLE settings_parameter ADD COLUMN value VARCHAR",
                                   "INSERT INTO settings_parameter (key, value, help) VALUES ('session.hours', '12', 'مدة الجلسة بالساعات')"])
        self.P.run_crons(now=utcnow(), force=True)
        p = {r["key"]: r for r in self.records("settings.parameter")}
        self.assertEqual((p["session.hours"]["number"], p["session.hours"]["applies"], p["session.hours"]["label"]), (12, "no", "مدة الجلسة بالساعات"))
        self.assertEqual(p["alerts.max_days"]["applies"], "yes")
        self.assertIn("legacy", [r["kind"] for r in self.records("settings.change")])

    def test_update_admin_from_1_0_0(self):
        self.as_("admin@pc.tn")
        self._migrate("admin", ["INSERT INTO admin_notice (title, audience, body) VALUES ('مرحبا', 'رؤساء الغرف', 'أهلا')"])
        n = self.records("admin.notice")[0]
        self.assertEqual((n["status"], n["audience"], self.one("admin.notice", n["id"])["body"]), ("published", "all", "إلى: رؤساء الغرف\nأهلا"))


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class MotherTestPostgres(MotherTest):
    KIND = "postgresql"
