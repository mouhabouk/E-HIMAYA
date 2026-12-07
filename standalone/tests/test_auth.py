"""The hardening of the sign-in (platform 1.5.0): the authenticator app and its policy, recovery codes, the lock after
wrong attempts, the sign-in log, and the sign-in through an external identity provider (OpenID Connect)."""
import base64
import json
import os
import time
import unittest
import urllib.parse

import sqlalchemy as sa
from cryptography.hazmat.primitives import hashes, serialization  # noqa: F401
from cryptography.hazmat.primitives.asymmetric import padding, rsa

from ehimaya import guard, oidc, totp
from tests.test_platform import PG_ADMIN, World

PW = "Himaya-2026-ok"


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


class FakeProvider:
    """An identity provider in memory: discovery, keys, token endpoint, ID tokens signed with its RSA key."""
    ISSUER = "https://idp.test/realms/pc"

    def __init__(self):
        self.key = rsa.generate_private_key(public_exponent=65537, key_size=2048)
        n = self.key.public_key().public_numbers()
        self.jwk = {"kty": "RSA", "kid": "k1", "alg": "RS256", "n": b64u(n.n.to_bytes(256, "big")), "e": b64u(n.e.to_bytes(3, "big"))}
        self.codes = {}

    def sign(self, claims: dict, kid="k1", key=None) -> str:
        h = b64u(json.dumps({"alg": "RS256", "kid": kid, "typ": "JWT"}).encode())
        p = b64u(json.dumps(claims).encode())
        sig = (key or self.key).sign(f"{h}.{p}".encode(), padding.PKCS1v15(), hashes.SHA256())
        return f"{h}.{p}.{b64u(sig)}"

    def http_json(self, url, data=None, auth=None):
        if url.endswith("/.well-known/openid-configuration"):
            return {"issuer": self.ISSUER, "authorization_endpoint": self.ISSUER + "/auth",
                    "token_endpoint": self.ISSUER + "/token", "jwks_uri": self.ISSUER + "/certs"}
        if url.endswith("/certs"):
            return {"keys": [self.jwk]}
        if url.endswith("/token"):
            assert auth == ("ehimaya", "s3cret"), auth
            return {"id_token": self.codes.pop(data["code"])}
        raise AssertionError(url)


class AuthBase(unittest.TestCase):
    """The platform and the sign-in helpers, shared with tests/test_webauthn.py."""
    KIND = "sqlite"

    def setUp(self):
        self.w = World(self.KIND)
        os.environ.update(EH_HOME=str(self.w.home), EH_STORE=str(self.w.dev / "store"),
                          EH_STORE_PUBKEY=str(self.w.dev / "keys" / "store.pub"), EH_DEV="1")
        if self.w.db_url:
            os.environ["EH_DATABASE_URL"] = self.w.db_url
        import importlib

        from fastapi.testclient import TestClient

        import ehimaya.server as srv
        self.srv = importlib.reload(srv)
        self.P = self.srv.P
        self.c = TestClient(self.srv.app)
        self.c.headers["X-EH"] = "1"
        self.c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "password": PW})
        # the policy of a real platform: the administrators and the operations rooms must use the app
        self.P.set_setting("auth.totp_required", "staff")

    def tearDown(self):
        self.P.engine.dispose()
        self.w.close()
        os.environ.pop("EH_DATABASE_URL", None)
        os.environ.pop("EH_OIDC_CLIENT_SECRET", None)
        oidc._CACHE.clear()

    # ------------------------------------------------------------------ helpers
    def login(self, login, pw=PW):
        self.c.post("/api/auth/logout")
        return self.c.post("/api/auth/login", json={"login": login, "password": pw})

    def code_session(self, login, pw=PW):
        r = self.login(login, pw).json()
        v = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
        self.assertEqual(v.status_code, 200, v.text)
        return v.json()

    def enroll(self, login, pw=PW):
        """Sign in with the e-mail code, enroll the app; returns its secret and recovery codes."""
        self.assertTrue(self.code_session(login, pw)["enroll"])
        st = self.c.post("/api/auth/totp/start").json()
        secret = st["secret"].replace(" ", "")
        code = totp.code_at(secret, totp.now_step())
        r = self.c.post("/api/auth/totp/confirm", json={"code": code}).json()
        return secret, r["recovery"]

    def app_session(self, login, secret, step_offset=0, pw=PW):
        """Sign in with the app. A code is never accepted twice, and the tests sign in several times within one
        30-second step: the last step used is forgotten first, as if the next step had come."""
        with self.P.engine.begin() as c:
            c.execute(sa.update(self.P.ir_user).where(self.P.ir_user.c.login == login).values(totp_step=None))
        r = self.login(login, pw).json()
        self.assertEqual(r["channel"], "totp")
        self.assertNotIn("dev_code", r)
        return self.c.post("/api/auth/verify", json={"challenge": r["challenge"],
                                                      "code": totp.code_at(secret, totp.now_step() + step_offset)})

    def add_user(self, login, apps, is_admin=False):
        r = self.c.post("/api/users", json={"name": login, "login": login, "password": "Room-2026-okay", "apps": apps,
                                            "is_admin": is_admin})
        self.assertEqual(r.status_code, 200, r.text)
        return r.json()["id"]


class AuthTest(AuthBase):
    # ------------------------------------------------------------------ tests
    def test_totp_codes(self):
        secret = "GEZDGNBVGY3TQOJQGEZDGNBVGY3TQOJQ"  # RFC 6238, appendix B (SHA-1, 8 digits there: the last 6 here)
        for t, expect in ((59, "287082"), (1111111109, "081804"), (1234567890, "005924"), (2000000000, "279037")):
            self.assertEqual(totp.code_at(secret, int(t // 30)), expect)
            self.assertEqual(totp.check(secret, expect, None, at=t), int(t // 30))
            self.assertIsNone(totp.check(secret, expect, int(t // 30), at=t))  # never twice
        self.assertIsNone(totp.check(secret, "28708", None, at=59))
        self.assertTrue(totp.qr_svg(totp.uri(totp.new_secret(), "a@pc.tn")).lstrip().startswith("<svg"))

    def test_enrollment_is_required_for_the_staff_and_opens_nothing_else(self):
        r = self.code_session("admin@pc.tn")
        self.assertTrue(r["enroll"])
        s = self.c.get("/api/session").json()
        self.assertTrue(s["enroll"])
        self.assertFalse(s["user"])
        self.assertEqual(self.c.get("/api/apps").status_code, 401)  # an enrollment session opens nothing else
        st = self.c.post("/api/auth/totp/start").json()
        self.assertIn("<svg", st["svg"])
        self.assertTrue(st["uri"].startswith("otpauth://totp/e-Himaya:admin@pc.tn?secret="))
        self.assertEqual(self.c.post("/api/auth/totp/confirm", json={"code": "000000"}).status_code, 400)
        secret = st["secret"].replace(" ", "")
        rec = self.c.post("/api/auth/totp/confirm", json={"code": totp.code_at(secret, totp.now_step())}).json()["recovery"]
        self.assertEqual(len(rec), 10)
        self.assertEqual(self.c.get("/api/apps").status_code, 200)
        self.assertEqual(self.c.get("/api/session").json()["user"]["second_factor"], "app")
        with self.P.engine.connect() as c:
            u = c.execute(sa.select(self.P.ir_user).where(self.P.ir_user.c.login == "admin@pc.tn")).first()
        self.assertNotIn(secret, u.totp_secret)  # kept encrypted
        self.assertEqual(u.channel, "totp")

    def test_the_app_replaces_the_code_and_a_code_is_never_used_twice(self):
        secret, rec = self.enroll("admin@pc.tn")
        with self.P.engine.connect() as c:
            used = c.execute(sa.select(self.P.ir_user.c.totp_step).where(self.P.ir_user.c.login == "admin@pc.tn")).scalar()
        r = self.login("admin@pc.tn").json()
        # the code used at enrollment is refused: never twice
        same = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": totp.code_at(secret, used)})
        nxt = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": totp.code_at(secret, max(used, totp.now_step()) + 1)})
        self.assertEqual(same.status_code, 400)
        self.assertEqual(nxt.status_code, 200, nxt.text)  # the next step: a phone a little ahead
        self.assertEqual(self.c.get("/api/apps").status_code, 200)
        # a recovery code, once
        for expect in (200, 400):
            r = self.login("admin@pc.tn").json()
            self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": rec[0].lower()}).status_code, expect)
        self.app_session("admin@pc.tn", secret)
        r = self.c.get("/api/security").json()
        self.assertEqual(r["accounts"][0]["recovery_left"], 9)

    def test_who_must_enroll(self):
        self.enroll("admin@pc.tn")
        self.add_user("room@pc.tn", ["opscentres"])
        self.add_user("citizen@pc.tn", ["citizens"])
        self.assertTrue(self.code_session("room@pc.tn", "Room-2026-okay")["enroll"])
        self.assertFalse(self.code_session("citizen@pc.tn", "Room-2026-okay")["enroll"])  # not staff
        self.assertEqual(self.c.get("/api/session").json()["user"]["login"], "citizen@pc.tn")
        self.P.set_setting("auth.totp_required", "off")
        self.assertFalse(self.code_session("room@pc.tn", "Room-2026-okay")["enroll"])
        self.P.set_setting("auth.totp_required", "all")
        self.assertTrue(self.code_session("citizen@pc.tn", "Room-2026-okay")["enroll"])

    def test_lock_after_wrong_attempts_and_unlock(self):
        secret, _ = self.enroll("admin@pc.tn")
        self.app_session("admin@pc.tn", secret)
        self.add_user("admin2@pc.tn", [], is_admin=True)
        for _ in range(4):
            self.assertIn("غير صحيحة", self.login("admin2@pc.tn", "wrong-pass-1").json()["error"])
        self.assertIn("موقوف", self.login("admin2@pc.tn", "wrong-pass-1").json()["error"])  # the fifth locks
        self.assertIn("موقوف", self.login("admin2@pc.tn", "Room-2026-okay").json()["error"])  # even the right one
        # the codes count too: wrong app codes lock as well
        self.P.set_setting("auth.max_failures", 3)
        r = self.login("admin@pc.tn").json()
        for _ in range(2):
            self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": "000000"}).status_code, 400)
        e = self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": "000000"}).json()["error"]
        self.assertIn("موقوف", e)
        # another administrator unlocks it (here: the lock is lifted in the database for the test, then through the API)
        with self.P.engine.begin() as c:
            c.execute(sa.update(self.P.ir_user).where(self.P.ir_user.c.login == "admin@pc.tn").values(locked_until=None))
        self.app_session("admin@pc.tn", secret)
        uid = self.c.get("/api/security").json()["accounts"][1]["id"]
        self.assertTrue(self.c.get("/api/security").json()["accounts"][1]["locked"])
        self.assertEqual(self.c.post(f"/api/security/accounts/{uid}/unlock").status_code, 200)
        self.assertTrue(self.code_session("admin2@pc.tn", "Room-2026-okay")["enroll"])

    def test_the_sign_in_log(self):
        self.login("admin@pc.tn", "wrong-pass-1")
        self.login("nobody@pc.tn", "wrong-pass-1")
        secret, _ = self.enroll("admin@pc.tn")
        rows = self.c.get("/api/security/logins").json()
        seen = {(r["login"], r["step"], r["result"]) for r in rows}
        for x in (("admin@pc.tn", "password", "fail"), ("nobody@pc.tn", "password", "fail"), ("admin@pc.tn", "password", "ok"),
                  ("admin@pc.tn", "code", "ok"), ("admin@pc.tn", "enroll", "ok")):
            self.assertIn(x, seen)
        self.assertTrue(all(r["ip"] for r in rows))
        self.assertTrue(any(r["agent"] for r in rows))
        # no system reads the log, the sessions or the secrets of the accounts
        g = guard.grants(self.P, "admin")
        self.assertFalse(guard.grants(self.P, "settings").can_read("ir_login"))
        self.assertFalse(guard.grants(self.P, "settings").can_read("ir_user", "totp_secret"))
        self.assertFalse(g.can_read("ir_login"))

    def test_reset_of_a_lost_phone(self):
        secret, _ = self.enroll("admin@pc.tn")
        self.app_session("admin@pc.tn", secret)
        me = self.c.get("/api/session").json()["user"]["id"]
        self.assertEqual(self.c.post(f"/api/security/accounts/{me}/reset").status_code, 400)  # never one's own
        uid = self.add_user("room@pc.tn", ["opscentres"])
        self.c.post("/api/auth/logout")
        s2, _ = self.enroll("room@pc.tn", "Room-2026-okay")
        self.app_session("admin@pc.tn", secret)
        self.assertEqual(self.c.post(f"/api/security/accounts/{uid}/reset").status_code, 200)
        r = self.login("room@pc.tn", "Room-2026-okay").json()
        self.assertEqual(r["channel"], "email")  # back to the code by e-mail, then a new enrollment
        self.assertTrue(r["enroll"])

    def test_policy(self):
        secret, _ = self.enroll("admin@pc.tn")
        for bad in ({"totp_required": "sometimes"}, {"max_failures": 1}, {"lock_minutes": 0}, {"oidc_enabled": True}, {"x": 1}):
            self.assertEqual(self.c.put("/api/security", json=bad).status_code, 400, bad)
        self.assertEqual(self.c.put("/api/security", json={"max_failures": 6}).json()["policy"]["max_failures"], 6)
        hist = self.c.get("/api/admin/state").json()["history"]
        self.assertTrue(any(h["action"] == "auth_policy" for h in hist))

    def test_identity_provider(self):
        secret, _ = self.enroll("admin@pc.tn")
        uid = self.add_user("room@pc.tn", ["opscentres"])  # noqa: F841
        idp = FakeProvider()
        oidc.http_json = idp.http_json
        try:
            os.environ["EH_OIDC_CLIENT_SECRET"] = "s3cret"
            r = self.c.put("/api/security", json={"oidc_enabled": True, "oidc_issuer": idp.ISSUER, "oidc_client_id": "ehimaya",
                                                  "oidc_label": "هوية الدولة"})
            self.assertEqual(r.status_code, 200, r.text)
            self.c.post("/api/auth/logout")
            self.assertEqual(self.c.get("/api/session").json()["sso"], "هوية الدولة")
            # the password of the other accounts is refused; the administrators keep theirs (the provider may be down)
            self.assertIn("هوية الدولة", self.login("room@pc.tn", "Room-2026-okay").json()["error"])
            self.assertEqual(self.app_session("admin@pc.tn", secret).status_code, 200)
            self.c.post("/api/auth/logout")

            def go(claims=None, tamper=None, email="room@pc.tn"):
                s = self.c.get("/api/auth/oidc/start", follow_redirects=False)
                self.assertEqual(s.status_code, 302)
                q = dict(urllib.parse.parse_qsl(urllib.parse.urlsplit(s.headers["location"]).query))
                self.assertEqual((q["code_challenge_method"], q["client_id"]), ("S256", "ehimaya"))
                now = int(time.time())
                cl = {"iss": idp.ISSUER, "aud": "ehimaya", "exp": now + 300, "iat": now, "nonce": q["nonce"], "email": email,
                      "email_verified": True, **(claims or {})}
                code = "c" + q["state"][:8]
                idp.codes[code] = (tamper or idp.sign)(cl)
                return self.c.get(f"/api/auth/oidc/callback?code={code}&state={q['state']}", follow_redirects=False), q

            # the provider asked its second factor: the session opens
            r, q = go({"amr": ["pwd", "otp"]})
            self.assertEqual(r.headers["location"], "/#/home")
            self.assertEqual(self.c.get("/api/session").json()["user"]["login"], "room@pc.tn")
            self.c.post("/api/auth/logout")
            # the same state twice: refused
            again = self.c.get(f"/api/auth/oidc/callback?code=x&state={q['state']}", follow_redirects=False)
            self.assertIn("sso=", again.headers["location"])
            # no second factor at the provider: the platform asks its own (here the e-mail code, then the enrollment)
            r, _ = go({"amr": ["pwd"]})
            loc = r.headers["location"]
            self.assertIn("challenge=", loc)
            lq = dict(urllib.parse.parse_qsl(loc.split("?", 1)[1]))
            v = self.c.post("/api/auth/verify", json={"challenge": lq["challenge"], "code": lq["dev_code"]})
            self.assertTrue(v.json()["enroll"])
            self.c.post("/api/auth/logout")
            # a forged signature, another nonce, an expired token, an unknown account: refused
            other = rsa.generate_private_key(public_exponent=65537, key_size=2048)
            for claims, tamper, email in (({}, lambda cl: idp.sign(cl, key=other), "room@pc.tn"), ({"nonce": "x"}, None, "room@pc.tn"),
                                          ({"exp": int(time.time()) - 3600}, None, "room@pc.tn"), ({"amr": ["otp"]}, None, "nobody@pc.tn"),
                                          ({"aud": "other"}, None, "room@pc.tn")):
                r, _ = go({"amr": ["otp"], **claims}, tamper, email)
                self.assertIn("/#/login?sso=", r.headers["location"], claims)
                self.assertFalse(self.c.get("/api/session").json()["user"])
            self.app_session("admin@pc.tn", secret)
            rows = self.c.get("/api/security/logins").json()
            self.assertTrue(any(r["method"] == "oidc" and r["result"] == "ok" for r in rows))
            self.assertTrue(any(r["method"] == "oidc" and r["result"] in ("fail", "refused") for r in rows))
        finally:
            import importlib
            importlib.reload(oidc)


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class AuthPgTest(AuthTest):
    KIND = "pg"
