"""The labels of the systems in French and English (platform 1.11.0): every string a system shows has its French and
English in the system's own i18n.json, and the screens receive them in the language of the interface."""
import json
import os
import tomllib
import unittest
from pathlib import Path

from ehimaya import i18n
from tests.test_auth import PW
from tests.test_platform import World

ROOT = Path(__file__).resolve().parents[1]


def strings_of(desc: dict) -> list[str]:
    out = [desc.get("string")]
    for f in desc["fields"]:
        out += [f.get("string"), f.get("help")] + [o[1] for o in f.get("options") or []]
    for a in desc["actions"]:
        out += [a.get("string"), a.get("confirm")]
        for p in a.get("params") or []:
            out += [p.get("string")] + [o[1] for o in p.get("options") or [] if isinstance(o, (list, tuple))]
    return [s for s in out if isinstance(s, str) and s.strip()]


def manifest_strings(man) -> list[str]:
    """The Arabic of the manifest that has no French and English beside it (the menus, the summary)."""
    out = []

    def walk(x):
        if isinstance(x, dict):
            if isinstance(x.get("ar"), str) and not ("fr" in x and "en" in x):
                out.append(x["ar"])
            for v in x.values():
                walk(v)
        elif isinstance(x, list):
            for v in x:
                walk(v)
    walk(man)
    return out


class LabelsTest(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.w = World()
        cls.P = cls.w.P
        cls.P.install([a["key"] for a in cls.P.catalogue()["addons"]])

    @classmethod
    def tearDownClass(cls):
        cls.w.close()

    def test_every_string_of_every_system_has_its_french_and_english(self):
        missing = {}
        for key in sorted(self.P.installed()):
            src = ROOT / "addons_src" / key
            table = json.loads((src / "i18n.json").read_text("utf-8")) if (src / "i18n.json").exists() else {}
            for s, t in table.items():
                with self.subTest(system=key, string=s):
                    self.assertTrue(isinstance(t, dict) and t.get("fr") and t.get("en"), t)
            own = [s for name, a in self.P.model_addon.items() if a == key for s in strings_of(self.P.models[name].describe())]
            man = tomllib.loads((src / "manifest.toml").read_text("utf-8"))
            own += manifest_strings(man)
            own += [x["string"] for sec in ("setting", "cron") for x in man.get(sec, []) if x.get("string")]  # 1.13.0
            gap = sorted({s for s in own if s not in table})
            if gap:
                missing[key] = gap
        self.assertEqual(missing, {}, "add these strings to the system's i18n.json, with their French and English")

    def test_a_model_in_the_language_asked(self):
        lab = i18n.Labels(self.P)
        desc = self.P.models["fleet.vehicle"].describe()
        fr, en = lab.model(desc, "fr"), lab.model(desc, "en")
        self.assertEqual(lab.model(desc, "ar"), desc)  # Arabic as written
        self.assertEqual((fr["string"], en["string"]), ("Moyen", "Vehicle"))
        state = {f["name"]: f for f in fr["fields"]}["state"]
        self.assertIn(["broken", "En panne"], state["options"])
        self.assertIn("Signaler une panne", [a["string"] for a in fr["actions"]])
        self.assertEqual(desc["string"], "وسيلة")  # the description itself is never changed
        self.assertEqual(lab.word("نص لا ترجمة له", "fr"), "نص لا ترجمة له")  # a missing word stays in Arabic


class LabelsApiTest(unittest.TestCase):
    def test_the_screens_receive_the_labels_of_their_language(self):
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
            r = c.post("/api/auth/login", json={"login": "admin@pc.tn", "password": PW}).json()
            c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
            srv.P.install(["fleet"])
            self.assertEqual(c.get("/api/m/fleet.vehicle/fields").json()["string"], "وسيلة")
            self.assertEqual(c.get("/api/m/fleet.vehicle/fields", headers={"X-Lang": "fr"}).json()["string"], "Moyen")
            self.assertEqual(c.get("/api/m/fleet.vehicle/fields", headers={"X-Lang": "en"}).json()["string"], "Vehicle")
            fleet = next(a for a in c.get("/api/apps", headers={"X-Lang": "en"}).json() if a["key"] == "fleet")
            self.assertEqual(fleet["menus"][0]["name"]["en"], "Vehicle")
            self.assertEqual(fleet["summary"]["fr"][:15], "Les moyens et l")
            col = c.get("/api/kanban/fleet.vehicle", headers={"X-Lang": "fr"}).json()["columns"]
            self.assertIn("En panne", [x["label"] for x in col])
            srv.P.engine.dispose()
        finally:
            w.close()
