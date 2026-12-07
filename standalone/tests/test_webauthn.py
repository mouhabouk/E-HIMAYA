"""Security keys (WebAuthn, platform 1.10.0), with a simulated key [SIM] that does what a real one does: makes a key
pair for the site, signs the challenge with the site's origin, and counts its signatures."""
import base64
import hashlib
import json
import secrets
import unittest

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, ed25519

from ehimaya import webauthn as wa
import sqlalchemy as sa

from tests.test_auth import PW, AuthBase
from tests.test_platform import PG_ADMIN

ORIGIN, RP = "http://testserver", "testserver"


def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).rstrip(b"=").decode()


class SimKey:
    """A security key [SIM]: ES256 (P-256) or EdDSA (Ed25519)."""

    def __init__(self, alg=-7):
        self.alg, self.count = alg, 0
        self.key = ec.generate_private_key(ec.SECP256R1()) if alg == -7 else ed25519.Ed25519PrivateKey.generate()
        self.cred_id = secrets.token_bytes(32)

    def cose(self) -> bytes:
        pub = self.key.public_key()
        if self.alg == -7:
            n = pub.public_numbers()
            return wa.cbor_encode({1: 2, 3: -7, -1: 1, -2: n.x.to_bytes(32, "big"), -3: n.y.to_bytes(32, "big")})
        from cryptography.hazmat.primitives import serialization
        raw = pub.public_bytes(serialization.Encoding.Raw, serialization.PublicFormat.Raw)
        return wa.cbor_encode({1: 1, 3: -8, -1: 6, -2: raw})

    def _client(self, kind, challenge, origin):
        return json.dumps({"type": kind, "challenge": challenge, "origin": origin, "crossOrigin": False}).encode()

    def create(self, options, origin=ORIGIN, rp=None):
        rp = rp or options["rp"]["id"]
        cd = self._client("webauthn.create", options["challenge"], origin)
        ad = (hashlib.sha256(rp.encode()).digest() + bytes([0x45]) + self.count.to_bytes(4, "big") + bytes(16)
              + len(self.cred_id).to_bytes(2, "big") + self.cred_id + self.cose())
        att = wa.cbor_encode({"fmt": "none", "attStmt": {}, "authData": ad})
        return {"id": b64u(self.cred_id), "rawId": b64u(self.cred_id), "type": "public-key",
                "response": {"clientDataJSON": b64u(cd), "attestationObject": b64u(att)}}

    def get(self, options, origin=ORIGIN, rp=None, count=None, touch=True):
        self.count = self.count + 1 if count is None else count
        rp = rp or options["rpId"]
        cd = self._client("webauthn.get", options["challenge"], origin)
        ad = hashlib.sha256(rp.encode()).digest() + bytes([0x05 if touch else 0x04]) + self.count.to_bytes(4, "big")
        signed = ad + hashlib.sha256(cd).digest()
        sig = self.key.sign(signed, ec.ECDSA(hashes.SHA256())) if self.alg == -7 else self.key.sign(signed)
        return {"id": b64u(self.cred_id), "type": "public-key",
                "response": {"clientDataJSON": b64u(cd), "authenticatorData": b64u(ad), "signature": b64u(sig)}}


class CborTest(unittest.TestCase):
    def test_round_trip_and_refusals(self):
        x = {1: 2, 3: -7, -1: 1, -2: b"\x01" * 32, "fmt": "none", "l": [1, -300, True, None], "big": 2**40}
        self.assertEqual(wa.cbor_decode(wa.cbor_encode(x))[0], x)
        for bad in (b"", b"\x5f", b"\x9f\xff", b"\xfb" + bytes(8), b"\x42\x00"):
            with self.assertRaises(wa.WebAuthnError):
                wa.cbor_decode(bad)


class WebAuthnTest(AuthBase):
    """On the same platform and helpers as the sign-in tests (tests/test_auth.py)."""

    def register(self, key, name="مفتاح المكتب"):
        st = self.c.post("/api/auth/key/register/start")
        self.assertEqual(st.status_code, 200, st.text)
        st = st.json()
        self.assertEqual((st["options"]["rp"]["id"], st["options"]["attestation"]), (RP, "none"))
        return self.c.post("/api/auth/key/register/finish", json={"token": st["token"], "credential": key.create(st["options"]), "name": name})

    def key_step(self, login, key, pw=PW, **kw):
        r = self.login(login, pw).json()
        self.assertEqual(r["channel"], "key")
        opts = self.c.post("/api/auth/key/options", json={"challenge": r["challenge"]}).json()
        return r, self.c.post("/api/auth/key/verify", json={"challenge": r["challenge"], "credential": key.get(opts, **kw)})

    def test_enrol_with_a_key_then_sign_in_with_it(self):
        # an administrator who must enroll may enroll a key instead of the app: the session becomes full
        self.assertTrue(self.code_session("admin@pc.tn")["enroll"])
        self.assertEqual(self.c.get("/api/apps").status_code, 401)
        key = SimKey()
        r = self.register(key)
        self.assertEqual(r.status_code, 200, r.text)
        rec = r.json()["recovery"]
        self.assertEqual(len(rec), 10)  # no recovery codes yet: given once now
        self.assertEqual(self.c.get("/api/apps").status_code, 200)
        self.assertEqual(self.c.get("/api/session").json()["user"]["second_factor"], "key")
        # the next sign-in asks for the key, and opens with it; the counter is kept
        _, v = self.key_step("admin@pc.tn", key)
        self.assertEqual(v.status_code, 200, v.text)
        self.assertEqual(self.c.get("/api/apps").status_code, 200)
        keys = self.c.get("/api/auth/keys").json()
        self.assertEqual((len(keys), keys[0]["name"]), (1, "مفتاح المكتب"))
        self.assertTrue(keys[0]["last_used"])
        # a second key (Ed25519): no new recovery codes; the same key twice is refused
        k2 = SimKey(-8)
        r2 = self.register(k2, "مفتاح احتياطي")
        self.assertEqual((r2.status_code, r2.json()["recovery"]), (200, []))
        _, v = self.key_step("admin@pc.tn", k2)
        self.assertEqual(v.status_code, 200, v.text)
        # the key's challenge also takes a recovery code (a lost key)
        r = self.login("admin@pc.tn").json()
        self.assertEqual(self.c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": rec[0]}).status_code, 200)
        # the audit log has the keys, under the account
        lines = self.c.get("/api/audit?model=ir_webauthn").json()["lines"]
        self.assertEqual(sorted(x["changes"]["key"][1] for x in lines), sorted(["مفتاح المكتب", "مفتاح احتياطي"]))

    def test_what_a_key_refuses(self):
        self.code_session("admin@pc.tn")
        key = SimKey()
        self.assertEqual(self.register(key).status_code, 200)
        # a phishing page: the key answers its own origin and site, which the platform refuses
        _, v = self.key_step("admin@pc.tn", key, origin="https://himaya-login.example")
        self.assertEqual(v.status_code, 400)
        _, v = self.key_step("admin@pc.tn", key, rp="himaya-login.example")
        self.assertEqual(v.status_code, 400)
        # nobody touched the key
        _, v = self.key_step("admin@pc.tn", key, touch=False)
        self.assertEqual(v.status_code, 400)
        # a copied key: its counter goes back
        _, v = self.key_step("admin@pc.tn", key, count=100)
        self.assertEqual(v.status_code, 200, v.text)
        _, v = self.key_step("admin@pc.tn", key, count=50)
        self.assertEqual(v.status_code, 400)
        self.assertNotIn("copied", v.text)  # the answer says nothing; the sign-in log tells the administrator
        # another key than the account's
        _, v = self.key_step("admin@pc.tn", SimKey())
        self.assertEqual(v.status_code, 400)
        # a replayed answer: its challenge is gone
        r, v = self.key_step("admin@pc.tn", key, count=200)
        self.assertEqual(v.status_code, 200)
        self.assertEqual(self.c.post("/api/auth/key/verify", json={"challenge": r["challenge"], "credential": {}}).status_code, 400)
        # the refusals count toward the lock, as wrong codes do; the copied key is named in the sign-in log
        logins = self.c.get("/api/security/logins?limit=50").json()
        self.assertTrue(any("منسوخا" in (x.get("detail") or "") for x in logins), logins)
        self.assertGreaterEqual(len([x for x in logins if x["step"] == "key" and x["result"] == "fail"]), 4)

    def test_keys_are_removed_by_their_owner_or_the_administrator(self):
        self.code_session("admin@pc.tn")
        ak = SimKey()
        self.assertEqual(self.register(ak).status_code, 200)
        uid = self.add_user("room@pc.tn", ["base"])
        self.code_session("room@pc.tn", "Room-2026-okay")
        rk = SimKey()
        self.assertEqual(self.register(rk).status_code, 200)
        mine = self.c.get("/api/auth/keys").json()[0]["id"]
        with self.P.engine.connect() as c:
            admin_key = c.execute(sa.select(self.P.ir_webauthn.c.id).where(self.P.ir_webauthn.c.user_id != uid)).scalar()
        self.assertIn(self.c.delete(f"/api/auth/keys/{admin_key}").status_code, (400, 404))  # not its own
        self.assertEqual(self.c.get(f"/api/security/accounts/{uid}/keys").status_code, 403)
        self.assertEqual(self.c.delete(f"/api/auth/keys/{mine}").status_code, 200)
        self.assertEqual(self.c.get("/api/auth/keys").json(), [])
        self.assertEqual(self.c.get("/api/session").json()["user"]["second_factor"], "none")
        self.assertEqual(self.register(rk).status_code, 200)
        # the administrator's reset (a lost key) removes every key of the account
        _, v = self.key_step("admin@pc.tn", ak)
        self.assertEqual(v.status_code, 200, v.text)
        sec = {a["login"]: a for a in self.c.get("/api/security").json()["accounts"]}
        self.assertEqual((sec["room@pc.tn"]["second_factor"], sec["room@pc.tn"]["keys"]), ("key", 1))
        self.assertEqual(len(self.c.get(f"/api/security/accounts/{uid}/keys").json()), 1)
        self.assertEqual(self.c.post(f"/api/security/accounts/{uid}/reset").status_code, 200)
        self.assertEqual(self.c.get(f"/api/security/accounts/{uid}/keys").json(), [])


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class WebAuthnPgTest(WebAuthnTest):
    KIND = "pg"

