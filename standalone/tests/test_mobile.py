"""The phone app (platform 1.15.0): the manifest, the service worker and the administrator's page."""
import json
import os
import re
import unittest
from pathlib import Path

from tests.test_platform import World

ROOT = Path(__file__).resolve().parents[1]


class MobileTest(unittest.TestCase):
    def test_the_platform_installs_on_the_phone_and_keeps_only_the_field_records(self):
        from tests.test_auth import PW
        w = World()
        old = {k: os.environ.get(k) for k in ("EH_HOME", "EH_STORE", "EH_STORE_PUBKEY", "EH_DEV", "EH_PUBLIC_URL")}
        try:
            os.environ.update(EH_HOME=str(w.home), EH_STORE=str(w.dev / "store"),
                              EH_STORE_PUBKEY=str(w.dev / "keys" / "store.pub"), EH_DEV="1")
            os.environ.pop("EH_PUBLIC_URL", None)
            import importlib

            from fastapi.testclient import TestClient

            import ehimaya.server as srv
            from ehimaya import __version__, mobile
            srv = importlib.reload(srv)
            srv.P.install(["opscentres"])
            mobile._cache.clear()
            c = TestClient(srv.app)
            # the page links the manifest; the manifest names the platform and its icons, which exist
            self.assertIn('<link rel="manifest" href="/manifest.webmanifest">', c.get("/").text)
            r = c.get("/manifest.webmanifest", headers={"X-Lang": "fr"})
            self.assertEqual(r.headers["content-type"], "application/manifest+json")
            m = r.json()
            self.assertEqual((m["display"], m["start_url"], m["scope"], m["lang"], m["dir"]), ("standalone", "/#/", "/", "fr", "ltr"))
            self.assertIn("maskable", [i.get("purpose") for i in m["icons"]])
            for i in m["icons"]:
                self.assertEqual(c.get(i["src"]).status_code, 200, i["src"])
            # the worker: at the root, never cached by the browser, the platform's version, the installed field models only
            r = c.get("/sw.js")
            self.assertEqual((r.headers["service-worker-allowed"], r.headers["cache-control"]), ("/", "no-cache"))
            cfg = json.loads(re.match(r"const EH = (.*);\n", r.text).group(1))
            self.assertTrue(cfg["version"].startswith(__version__ + "-"))
            self.assertEqual(cfg["offline"], ["opscentres.incident"])  # partners is not installed
            self.assertEqual(cfg["keep_ms"], mobile.KEEP_HOURS * 3600 * 1000)
            for path in cfg["shell"]:  # every file the worker keeps answers
                self.assertEqual(c.get(path).status_code, 200, path)
            body = r.text
            self.assertIn("e.request.method !== 'GET'", body)  # writes always go to the server
            self.assertIn("caches.delete(DATA)", body)  # wiped on sign-out, sign-in and a refused session
            # the administrator's page: the address and its QR code, what is kept and for how long
            self.assertEqual(c.get("/api/mobile").status_code, 401)
            c.headers["X-EH"] = "1"
            c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "password": PW})
            a = c.post("/api/auth/login", json={"login": "admin@pc.tn", "password": PW}).json()
            c.post("/api/auth/verify", json={"challenge": a["challenge"], "code": a["dev_code"]})
            st = c.get("/api/mobile").json()
            self.assertEqual((st["url"], st["secure"], st["offline"], st["keep_hours"]), ("http://testserver/", False, ["opscentres.incident"], 24))
            self.assertTrue(st["qr"].startswith("<svg"))
            os.environ["EH_PUBLIC_URL"] = "https://ehimaya.example.tn"
            st = c.get("/api/mobile").json()
            self.assertEqual((st["url"], st["secure"]), ("https://ehimaya.example.tn/", True))
            srv.P.engine.dispose()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            w.close()

    def test_the_kept_paths_are_the_field_screens_only(self):
        """The worker's list of kept API paths, checked with the same regular expressions in Python."""
        src = (ROOT / "web" / "sw-body.js").read_text("utf-8")
        self.assertIn("/^\\/api\\/session$/", src)
        for never in ("/api/audit", "/api/users", "/api/security", "/api/bridge", "/api/store"):
            self.assertNotIn(never.replace("/", "\\/"), src)
