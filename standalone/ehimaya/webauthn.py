"""Security keys (WebAuthn, FIDO2): a physical key (USB, NFC) or the phone's or computer's own authenticator, as the
second factor; the strongest one, since a key answers only the real address of the platform (no phishing page can
use it) and its secret never leaves it.

Written here with ``cryptography`` alone (as the authenticator app, ``ehimaya.totp``), to keep the platform's
dependencies few for its offline servers. What it checks, after the W3C WebAuthn Level 2 recommendation:

* registration: the type ``webauthn.create``, the challenge given, the origin of the platform, the hash of the
  relying party (the platform's host name), the user's presence, the credential and its public key (COSE: ES256,
  EdDSA or RS256). Attestation is not asked (``none``): the platform trusts the account that registers the key, after
  its own second factor, not the key's maker;
* sign-in: the type ``webauthn.get``, the challenge, the origin, the relying party, the user's presence, the signature
  over the authenticator data and the hash of the client data, and a signature counter that never goes back (a
  cloned key shows itself so).

Only the public key is kept (``ir_webauthn``): nothing in the database lets anyone sign in with the key.
"""

from __future__ import annotations

import base64
import hashlib
import json
import secrets
import struct

ALGS = (-7, -8, -257)  # ES256, EdDSA, RS256: what the platform accepts, in its order of preference
TIMEOUT_MS = 120_000


class WebAuthnError(Exception):
    pass


def b64u(data: bytes) -> str:
    return base64.urlsafe_b64encode(data).rstrip(b"=").decode()


def unb64u(s: str) -> bytes:
    s = s or ""
    return base64.urlsafe_b64decode(s + "=" * (-len(s) % 4))


# ------------------------------------------------------------------ the little CBOR WebAuthn needs (RFC 8949)
def cbor_decode(data: bytes, i: int = 0):
    """Decode one item at ``i``; returns (item, next index). Integers, byte and text strings, arrays, maps, simple
    values: what authenticators send. No floats or tags."""
    if i >= len(data):
        raise WebAuthnError("CBOR: truncated")
    ib = data[i]
    major, info = ib >> 5, ib & 0x1F
    i += 1
    if info < 24:
        val = info
    elif info in (24, 25, 26, 27):
        n = 1 << (info - 24)
        if i + n > len(data):
            raise WebAuthnError("CBOR: truncated")
        val = int.from_bytes(data[i:i + n], "big")
        i += n
    else:
        raise WebAuthnError("CBOR: indefinite lengths are not accepted")
    if major == 0:
        return val, i
    if major == 1:
        return -1 - val, i
    if major in (2, 3):
        if i + val > len(data):
            raise WebAuthnError("CBOR: truncated")
        raw = data[i:i + val]
        return (raw if major == 2 else raw.decode()), i + val
    if major == 4:
        out = []
        for _ in range(val):
            item, i = cbor_decode(data, i)
            out.append(item)
        return out, i
    if major == 5:
        out = {}
        for _ in range(val):
            k, i = cbor_decode(data, i)
            v, i = cbor_decode(data, i)
            out[k] = v
        return out, i
    if major == 7 and info in (20, 21, 22):
        return {20: False, 21: True, 22: None}[info], i
    raise WebAuthnError(f"CBOR: type {major}/{info} not accepted")


def cbor_encode(obj) -> bytes:
    """The encoder of the same subset (for the tests' simulated key [SIM], and COSE keys)."""
    def head(major, n):
        if n < 24:
            return bytes([major << 5 | n])
        for info, size in ((24, 1), (25, 2), (26, 4), (27, 8)):
            if n < 1 << (8 * size):
                return bytes([major << 5 | info]) + n.to_bytes(size, "big")
        raise ValueError(n)
    if isinstance(obj, bool):
        return bytes([0xF5 if obj else 0xF4])
    if obj is None:
        return bytes([0xF6])
    if isinstance(obj, int):
        return head(0, obj) if obj >= 0 else head(1, -1 - obj)
    if isinstance(obj, bytes):
        return head(2, len(obj)) + obj
    if isinstance(obj, str):
        b = obj.encode()
        return head(3, len(b)) + b
    if isinstance(obj, list):
        return head(4, len(obj)) + b"".join(cbor_encode(x) for x in obj)
    if isinstance(obj, dict):
        return head(5, len(obj)) + b"".join(cbor_encode(k) + cbor_encode(v) for k, v in obj.items())
    raise TypeError(type(obj))


# ------------------------------------------------------------------ COSE public keys (RFC 9053)
def cose_key(cose: dict):
    """(public key, algorithm) from a COSE key map."""
    from cryptography.hazmat.primitives.asymmetric import ec, ed25519, rsa
    kty, alg = cose.get(1), cose.get(3)
    if alg not in ALGS:
        raise WebAuthnError(f"algorithm {alg} not accepted")
    if kty == 2 and alg == -7 and cose.get(-1) == 1:  # EC2, P-256
        x, y = cose.get(-2), cose.get(-3)
        if not (isinstance(x, bytes) and isinstance(y, bytes) and len(x) == len(y) == 32):
            raise WebAuthnError("EC key: bad coordinates")
        return ec.EllipticCurvePublicNumbers(int.from_bytes(x, "big"), int.from_bytes(y, "big"), ec.SECP256R1()).public_key(), alg
    if kty == 1 and alg == -8 and cose.get(-1) == 6:  # OKP, Ed25519
        return ed25519.Ed25519PublicKey.from_public_bytes(cose.get(-2)), alg
    if kty == 3 and alg == -257:  # RSA
        n, e = int.from_bytes(cose.get(-1), "big"), int.from_bytes(cose.get(-2), "big")
        if n.bit_length() < 2048:
            raise WebAuthnError("RSA key shorter than 2048 bits")
        return rsa.RSAPublicNumbers(e, n).public_key(), alg
    raise WebAuthnError("key type not accepted")


def check_signature(cose_bytes: bytes, signature: bytes, signed: bytes) -> None:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import hashes
    from cryptography.hazmat.primitives.asymmetric import ec, padding
    key, alg = cose_key(cbor_decode(cose_bytes)[0])
    try:
        if alg == -7:
            key.verify(signature, signed, ec.ECDSA(hashes.SHA256()))
        elif alg == -8:
            key.verify(signature, signed)
        else:
            key.verify(signature, signed, padding.PKCS1v15(), hashes.SHA256())
    except InvalidSignature:
        raise WebAuthnError("the signature of the key does not match") from None


# ------------------------------------------------------------------ authenticator data (WebAuthn §6.1)
def parse_auth_data(ad: bytes) -> dict:
    if len(ad) < 37:
        raise WebAuthnError("authenticator data too short")
    flags = ad[32]
    out = {"rp_hash": ad[:32], "up": bool(flags & 0x01), "uv": bool(flags & 0x04), "at": bool(flags & 0x40),
           "count": struct.unpack(">I", ad[33:37])[0]}
    if out["at"]:
        if len(ad) < 55:
            raise WebAuthnError("attested credential data too short")
        n = struct.unpack(">H", ad[53:55])[0]
        out["aaguid"] = ad[37:53]
        out["cred_id"] = ad[55:55 + n]
        cose, end = cbor_decode(ad, 55 + n)
        out["cose"] = ad[55 + n:end]
        cose_key(cose)  # an algorithm and key the platform accepts
    return out


def _client(client_b64: str, kind: str, challenge: str, origin: str) -> bytes:
    raw = unb64u(client_b64)
    try:
        cd = json.loads(raw)
    except ValueError:
        raise WebAuthnError("client data is not JSON") from None
    if cd.get("type") != kind:
        raise WebAuthnError(f"client data of type {cd.get('type')}, not {kind}")
    if not secrets.compare_digest(str(cd.get("challenge", "")), challenge):
        raise WebAuthnError("the challenge does not match")
    if cd.get("origin") != origin:
        raise WebAuthnError(f"the key answered {cd.get('origin')}, not {origin}")
    if cd.get("crossOrigin"):
        raise WebAuthnError("a request from another site")
    return raw


def _rp(ad: dict, rp_id: str) -> None:
    if ad["rp_hash"] != hashlib.sha256(rp_id.encode()).digest():
        raise WebAuthnError("the key was made for another site")
    if not ad["up"]:
        raise WebAuthnError("the user did not touch the key")


# ------------------------------------------------------------------ the two ceremonies
def new_challenge() -> str:
    return b64u(secrets.token_bytes(32))


def creation_options(rp_id: str, rp_name: str, user_id: int, login: str, name: str, challenge: str,
                     exclude: list[str]) -> dict:
    """``navigator.credentials.create({publicKey: ...})``, with the binary fields in base64url (the page decodes them)."""
    return {"rp": {"id": rp_id, "name": rp_name}, "user": {"id": b64u(f"eh-{user_id}".encode()), "name": login, "displayName": name},
            "challenge": challenge, "pubKeyCredParams": [{"type": "public-key", "alg": a} for a in ALGS],
            "timeout": TIMEOUT_MS, "attestation": "none",
            "authenticatorSelection": {"userVerification": "preferred", "residentKey": "discouraged"},
            "excludeCredentials": [{"type": "public-key", "id": x} for x in exclude]}


def verify_creation(cred: dict, challenge: str, origin: str, rp_id: str) -> dict:
    """The answer of ``create``: {id, rawId, response: {clientDataJSON, attestationObject}} (base64url). Returns the
    credential to keep: {cred_id, public_key, sign_count, aaguid}."""
    resp = cred.get("response") or {}
    _client(resp.get("clientDataJSON", ""), "webauthn.create", challenge, origin)
    att, _ = cbor_decode(unb64u(resp.get("attestationObject", "")))
    if not isinstance(att, dict) or not isinstance(att.get("authData"), bytes):
        raise WebAuthnError("attestation object without authenticator data")
    if att.get("fmt") not in ("none", "packed", "fido-u2f", "tpm", "apple", "android-key", "android-safetynet"):
        raise WebAuthnError(f"attestation format {att.get('fmt')} unknown")
    ad = parse_auth_data(att["authData"])
    _rp(ad, rp_id)
    if not ad["at"]:
        raise WebAuthnError("no credential in the answer")
    if b64u(ad["cred_id"]) != cred.get("id", b64u(ad["cred_id"])):
        raise WebAuthnError("the credential id does not match")
    return {"cred_id": b64u(ad["cred_id"]), "public_key": b64u(ad["cose"]), "sign_count": ad["count"],
            "aaguid": ad["aaguid"].hex()}


def request_options(rp_id: str, challenge: str, allow: list[str]) -> dict:
    """``navigator.credentials.get({publicKey: ...})``."""
    return {"rpId": rp_id, "challenge": challenge, "timeout": TIMEOUT_MS, "userVerification": "preferred",
            "allowCredentials": [{"type": "public-key", "id": x} for x in allow]}


def verify_assertion(cred: dict, challenge: str, origin: str, rp_id: str, public_key: str, sign_count: int) -> int:
    """The answer of ``get``: {id, response: {clientDataJSON, authenticatorData, signature}}. Returns the new counter."""
    resp = cred.get("response") or {}
    raw = _client(resp.get("clientDataJSON", ""), "webauthn.get", challenge, origin)
    ad_bytes = unb64u(resp.get("authenticatorData", ""))
    ad = parse_auth_data(ad_bytes)
    _rp(ad, rp_id)
    check_signature(unb64u(public_key), unb64u(resp.get("signature", "")), ad_bytes + hashlib.sha256(raw).digest())
    if (ad["count"] or sign_count) and ad["count"] <= sign_count:
        raise WebAuthnError("the key's counter went back: it may have been copied")
    return ad["count"]
