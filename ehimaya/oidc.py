"""Sign-in through an external identity provider (OpenID Connect: Keycloak, or any provider of the State).

Off by default; the system administrator turns it on from the security page once the provider is set:

* ``auth.oidc_issuer`` and ``auth.oidc_client_id`` in the settings, the client secret only in the environment of the
  server (``EH_OIDC_CLIENT_SECRET``), never in the database;
* the flow is the authorization code with PKCE (S256), a ``state`` and a ``nonce`` kept 10 minutes server-side;
* the ID token is checked here: its signature with the provider's published keys (RS256 or ES256), the issuer, the
  audience, the expiry and the nonce. The account is found by its verified e-mail; the provider never creates an
  account, the administrator does (and grants its systems).

The provider proves who the person is; the platform still asks its own second factor when the policy wants one and
the provider does not say it asked one (``amr``).
"""

from __future__ import annotations

import base64
import hashlib
import json
import os
import secrets
import time
import urllib.parse
import urllib.request

from cryptography.hazmat.primitives import hashes
from cryptography.hazmat.primitives.asymmetric import ec, padding, rsa
from cryptography.hazmat.primitives.asymmetric.utils import encode_dss_signature

STATE_TTL = 600
LEEWAY = 60
_CACHE: dict[str, tuple[float, dict]] = {}


class OidcError(Exception):
    pass


# ------------------------------------------------------------------ HTTP (replaced by the tests)
def http_json(url: str, data: dict | None = None, auth: tuple[str, str] | None = None) -> dict:
    headers = {"Accept": "application/json"}
    body = None
    if data is not None:
        body = urllib.parse.urlencode(data).encode()
        headers["Content-Type"] = "application/x-www-form-urlencoded"
    if auth:
        headers["Authorization"] = "Basic " + base64.b64encode(
            f"{urllib.parse.quote(auth[0])}:{urllib.parse.quote(auth[1])}".encode()).decode()
    req = urllib.request.Request(url, data=body, headers=headers, method="POST" if body is not None else "GET")
    if not url.startswith("https://") and not os.environ.get("EH_DEV"):
        raise OidcError("the identity provider must be reached over HTTPS")
    with urllib.request.urlopen(req, timeout=15) as r:  # noqa: S310 (address set by the administrator)
        return json.loads(r.read())


def _cached(url: str, ttl: int = 3600) -> dict:
    hit = _CACHE.get(url)
    if hit and hit[0] > time.time():
        return hit[1]
    doc = http_json(url)
    _CACHE[url] = (time.time() + ttl, doc)
    return doc


def discovery(issuer: str) -> dict:
    doc = _cached(issuer.rstrip("/") + "/.well-known/openid-configuration")
    if doc.get("issuer", "").rstrip("/") != issuer.rstrip("/"):
        raise OidcError("the provider announces another issuer")
    return doc


# ------------------------------------------------------------------ the flow
def b64u(b: bytes) -> str:
    return base64.urlsafe_b64encode(b).decode().rstrip("=")


def _unb64u(s: str) -> bytes:
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


def start(issuer: str, client_id: str, redirect_uri: str) -> tuple[str, dict]:
    """The address to send the browser to, and what to keep until it comes back (state, nonce, verifier)."""
    d = discovery(issuer)
    state, nonce, verifier = secrets.token_urlsafe(24), secrets.token_urlsafe(24), secrets.token_urlsafe(48)
    challenge = b64u(hashlib.sha256(verifier.encode()).digest())
    q = {"response_type": "code", "client_id": client_id, "redirect_uri": redirect_uri, "scope": "openid email profile",
         "state": state, "nonce": nonce, "code_challenge": challenge, "code_challenge_method": "S256"}
    return d["authorization_endpoint"] + "?" + urllib.parse.urlencode(q), {"state": state, "nonce": nonce, "verifier": verifier}


def finish(issuer: str, client_id: str, secret: str, redirect_uri: str, code: str, kept: dict) -> dict:
    """Exchange the code, check the ID token, return its claims."""
    d = discovery(issuer)
    tok = http_json(d["token_endpoint"], {"grant_type": "authorization_code", "code": code, "redirect_uri": redirect_uri,
                                          "code_verifier": kept["verifier"], "client_id": client_id}, auth=(client_id, secret))
    if "id_token" not in tok:
        raise OidcError("the provider returned no ID token")
    return verify_id_token(tok["id_token"], issuer, client_id, kept["nonce"], d["jwks_uri"])


def verify_id_token(token: str, issuer: str, client_id: str, nonce: str, jwks_uri: str, now: float | None = None) -> dict:
    try:
        h64, p64, s64 = token.split(".")
        header, claims, sig = json.loads(_unb64u(h64)), json.loads(_unb64u(p64)), _unb64u(s64)
    except (ValueError, json.JSONDecodeError) as e:
        raise OidcError("malformed ID token") from e
    alg = header.get("alg")
    if alg not in ("RS256", "ES256"):
        raise OidcError(f"signature algorithm {alg} refused")
    keys = _cached(jwks_uri).get("keys", [])
    cands = [k for k in keys if k.get("kid") == header.get("kid")] or [k for k in keys if "kid" not in header]
    if not cands:
        _CACHE.pop(jwks_uri, None)  # a rotated key: fetch the keys once more
        keys = _cached(jwks_uri).get("keys", [])
        cands = [k for k in keys if k.get("kid") == header.get("kid")]
    signed = f"{h64}.{p64}".encode()
    if not any(_verify(k, alg, signed, sig) for k in cands):
        raise OidcError("the signature of the ID token does not match the provider's keys")
    now = time.time() if now is None else now
    aud = claims.get("aud")
    if claims.get("iss", "").rstrip("/") != issuer.rstrip("/"):
        raise OidcError("ID token of another issuer")
    if client_id not in (aud if isinstance(aud, list) else [aud]):
        raise OidcError("ID token for another client")
    if float(claims.get("exp", 0)) < now - LEEWAY:
        raise OidcError("expired ID token")
    if float(claims.get("iat", now)) > now + LEEWAY:
        raise OidcError("ID token from the future")
    if claims.get("nonce") != nonce:
        raise OidcError("ID token of another sign-in (nonce)")
    return claims


def _verify(jwk: dict, alg: str, signed: bytes, sig: bytes) -> bool:
    try:
        if alg == "RS256" and jwk.get("kty") == "RSA":
            pub = rsa.RSAPublicNumbers(int.from_bytes(_unb64u(jwk["e"]), "big"), int.from_bytes(_unb64u(jwk["n"]), "big")).public_key()
            pub.verify(sig, signed, padding.PKCS1v15(), hashes.SHA256())
            return True
        if alg == "ES256" and jwk.get("kty") == "EC" and jwk.get("crv") == "P-256" and len(sig) == 64:
            pub = ec.EllipticCurvePublicNumbers(int.from_bytes(_unb64u(jwk["x"]), "big"), int.from_bytes(_unb64u(jwk["y"]), "big"),
                                                ec.SECP256R1()).public_key()
            der = encode_dss_signature(int.from_bytes(sig[:32], "big"), int.from_bytes(sig[32:], "big"))
            pub.verify(der, signed, ec.ECDSA(hashes.SHA256()))
            return True
    except Exception:  # noqa: BLE001 (any failure is a refused signature)
        return False
    return False


def asked_second_factor(claims: dict) -> bool:
    """Whether the provider says it asked a second factor (``amr`` of RFC 8176)."""
    amr = claims.get("amr") or []
    return bool({"mfa", "otp", "hwk", "swk", "sms", "fpt", "face"} & set(amr if isinstance(amr, list) else [amr]))
