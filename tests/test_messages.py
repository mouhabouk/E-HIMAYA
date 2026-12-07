"""The refusals in French and English (platform 1.13.0): every message a system or the kernel raises has its French
and English beside it, the values inside it are kept (or translated where they are words of the table), and the
screens receive the refusal in their language."""
import json
import os
import re
import unittest
from pathlib import Path

from ehimaya import i18n
from tests.test_auth import PW
from tests.test_platform import World

ROOT = Path(__file__).resolve().parents[1]
HOLES = re.compile(r"\{\d+\}")


def raised(folder: Path) -> list[str]:
    out = []
    for f in sorted(folder.glob("*.py")):
        out += [m for m in i18n.messages_of(f.read_text("utf-8")) if m not in out]
    return out


class MessagesTest(unittest.TestCase):
    def test_every_refusal_has_its_french_and_english(self):
        missing = {}
        places = {"kernel": (ROOT / "ehimaya", ROOT / "ehimaya" / "i18n.json")}
        for d in sorted((ROOT / "addons_src").iterdir()):
            if (d / "manifest.toml").exists():
                places[d.name] = (d, d / "i18n.json")
        for key, (folder, table_file) in places.items():
            table = json.loads(table_file.read_text("utf-8")) if table_file.exists() else {}
            gap = []
            for m in raised(folder):
                t = table.get(m)
                if not (isinstance(t, dict) and t.get("fr") and t.get("en")):
                    gap.append(m)
                    continue
                with self.subTest(system=key, message=m):  # the same values in each language
                    self.assertEqual(sorted(HOLES.findall(t["fr"])), sorted(HOLES.findall(m)))
                    self.assertEqual(sorted(HOLES.findall(t["en"])), sorted(HOLES.findall(m)))
            if gap:
                missing[key] = gap
        self.assertEqual(missing, {}, "add these messages to the system's i18n.json (the kernel's: ehimaya/i18n.json)")

    def test_templates_of_the_source(self):
        src = 'raise UserError(f"لا يمكن الانتقال من «{a.b(c)}» إلى «{d}»", 409)\n' \
              'raise UserError("مطلوب: " + "، ".join(x))\nraise HTTPException(400, f"{f.string}: مطلوب")\n' \
              'raise UserError("not Arabic")\nraise UserError(msg)\n'
        self.assertEqual(i18n.messages_of(src), ["لا يمكن الانتقال من «{0}» إلى «{1}»", "مطلوب: {0}", "{0}: مطلوب"])

    def test_a_refusal_in_the_language_asked(self):
        w = World()
        try:
            w.P.install(["fleet"])
            lab = i18n.Labels(w.P)
            self.assertEqual(lab.message("السجل غير موجود", "en"), "Record not found")
            self.assertEqual(lab.message("السجل غير موجود", "ar"), "السجل غير موجود")
            self.assertEqual(lab.message("الرمز غير صحيح (2 محاولات متبقية)", "fr"), "Code incorrect (2 tentatives restantes)")
            # the values are words of the table (the states, the fields): they follow the language too
            self.assertEqual(lab.message("لا يمكن الانتقال من «معطّلة» إلى «جاهزة»", "en"),
                             "Cannot go from «%s» to «%s»" % (lab.word("معطّلة", "en"), lab.word("جاهزة", "en")))
            self.assertEqual(lab.message("الوسيلة 123 تونس 4567 مسجلة من قبل", "fr"), "Le moyen 123 تونس 4567 est déjà enregistré")
            self.assertEqual(lab.message("رسالة لا ترجمة لها", "fr"), "رسالة لا ترجمة لها")  # stays as written
        finally:
            w.close()


class MessagesApiTest(unittest.TestCase):
    def test_the_screens_receive_the_refusal_in_their_language(self):
        w = World()
        try:
            os.environ.update(EH_HOME=str(w.home), EH_STORE=str(w.dev / "store"),
                              EH_STORE_PUBKEY=str(w.dev / "keys" / "store.pub"), EH_DEV="1")
            import importlib

            from fastapi.testclient import TestClient

            import ehimaya.server as srv
            srv = importlib.reload(srv)
            c = TestClient(srv.app)
            c.headers["X-EH"] = "1"
            c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "password": PW})
            bad = {"login": "admin@pc.tn", "password": PW + "x"}
            self.assertEqual(c.post("/api/auth/login", json=bad).json()["error"], "البريد أو كلمة المرور غير صحيحة")
            self.assertEqual(c.post("/api/auth/login", json=bad, headers={"X-Lang": "en"}).json()["error"], "Incorrect email or password")
            r = c.post("/api/auth/login", json={"login": "admin@pc.tn", "password": PW}).json()
            c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
            srv.P.install(["fleet"])
            ar = c.post("/api/m/fleet.vehicle", json={}).json()["error"]
            fr = c.post("/api/m/fleet.vehicle", json={}, headers={"X-Lang": "fr"}).json()["error"]
            self.assertTrue(ar.startswith("مطلوب: "), ar)
            self.assertTrue(fr.startswith("Requis : "), fr)
            self.assertNotRegex(fr, "[؀-ۿ]")  # the fields named in it are in French too
            nf = c.get("/api/m/fleet.vehicle/999999", headers={"X-Lang": "en"})
            self.assertEqual(nf.status_code, 404)
            srv.P.engine.dispose()
        finally:
            w.close()
