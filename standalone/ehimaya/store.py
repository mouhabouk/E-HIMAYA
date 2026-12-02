"""The store: what the development team publishes, and what the platform trusts.

Publishing (``tools/publish.py``) zips every system of ``addons_src/`` into ``store/packages/<key>-<version>.zip`` and
writes ``store/catalogue.json``: each system, its versions, the SHA-256 of each package, its dependencies and notes.
The team signs the catalogue with its Ed25519 key (``catalogue.sig``); the platform holds only the public key and
checks, before showing anything and again before installing:

1. the signature over the canonical bytes of the catalogue;
2. that it has not expired (a stolen old catalogue cannot be replayed for ever);
3. that its sequence is not lower than the last one accepted (no rollback to an older, vulnerable catalogue);
4. that the channel is the one this platform follows (``test`` or ``stable``);
5. that each package it fetches has the SHA-256 written in the catalogue.

The store may be a folder (an offline mirror on a USB disk or a shared drive) or an HTTPS address.
"""

import base64
import datetime as dt
import hashlib
import io
import json
import urllib.request
import zipfile
from pathlib import Path

SCHEMA = 1


def canonical(doc: dict) -> bytes:
    return json.dumps(doc, ensure_ascii=False, sort_keys=True, separators=(",", ":")).encode()


def now() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(microsecond=0)


def keygen(out: Path) -> dict:
    from cryptography.hazmat.primitives import serialization
    from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey

    out.mkdir(parents=True, exist_ok=True)
    key = Ed25519PrivateKey.generate()
    (out / "store-signing.key").write_bytes(key.private_bytes(
        serialization.Encoding.PEM, serialization.PrivateFormat.PKCS8, serialization.NoEncryption()))
    (out / "store-signing.key").chmod(0o600)
    pub = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    (out / "store.pub").write_bytes(pub)
    return {"private": str(out / "store-signing.key"), "public": str(out / "store.pub"), "key_id": key_id(pub)}


def key_id(pub_pem: bytes) -> str:
    return hashlib.sha256(pub_pem).hexdigest()[:16]


def sign(doc: dict, key_pem: bytes) -> dict:
    from cryptography.hazmat.primitives import serialization

    key = serialization.load_pem_private_key(key_pem, password=None)
    pub = key.public_key().public_bytes(serialization.Encoding.PEM, serialization.PublicFormat.SubjectPublicKeyInfo)
    return {"key_id": key_id(pub), "alg": "ed25519", "sig": base64.b64encode(key.sign(canonical(doc))).decode()}


def verify(doc: dict, sig: dict, pub_pem: bytes, channel: str | None = None, last_sequence: int = 0) -> list[str]:
    from cryptography.exceptions import InvalidSignature
    from cryptography.hazmat.primitives import serialization

    errors = []
    if sig.get("key_id") != key_id(pub_pem):
        errors.append("signed by another key than the one this platform trusts")
    try:
        serialization.load_pem_public_key(pub_pem).verify(base64.b64decode(sig["sig"]), canonical(doc))
    except (InvalidSignature, KeyError, ValueError):
        errors.append("the signature does not match the catalogue")
    if doc.get("schema") != SCHEMA:
        errors.append(f"unknown catalogue schema {doc.get('schema')}")
    if dt.datetime.fromisoformat(doc["expires"]) < now():
        errors.append(f"the catalogue expired on {doc['expires']}")
    if doc.get("sequence", 0) < last_sequence:
        errors.append(f"older catalogue ({doc.get('sequence')}) than the last accepted ({last_sequence})")
    if channel and doc.get("channel") != channel:
        errors.append(f"channel {doc.get('channel')} is not the channel of this platform ({channel})")
    return errors


def zip_addon(src: Path) -> bytes:
    """A deterministic zip of one addon folder (same bytes for the same files)."""
    buf = io.BytesIO()
    with zipfile.ZipFile(buf, "w", zipfile.ZIP_DEFLATED) as z:
        for p in sorted(src.rglob("*")):
            if p.is_file() and "__pycache__" not in p.parts and not p.name.endswith(".pyc"):
                info = zipfile.ZipInfo(p.relative_to(src).as_posix(), date_time=(2026, 1, 1, 0, 0, 0))
                info.compress_type = zipfile.ZIP_DEFLATED
                z.writestr(info, p.read_bytes())
    return buf.getvalue()


class StoreError(Exception):
    pass


class Store:
    """The platform's view of the store: a folder or an HTTPS address, and the public key it trusts."""

    def __init__(self, source: str, pubkey: Path, channel: str = "stable"):
        self.source, self.pubkey, self.channel = source.rstrip("/"), pubkey, channel

    def _get(self, rel: str) -> bytes:
        if self.source.startswith(("https://", "http://")):
            with urllib.request.urlopen(f"{self.source}/{rel}", timeout=30) as r:  # noqa: S310 (address set by the admin)
                return r.read()
        return (Path(self.source) / rel).read_bytes()

    def catalogue(self, last_sequence: int = 0) -> dict:
        try:
            doc, sig = json.loads(self._get("catalogue.json")), json.loads(self._get("catalogue.sig"))
        except (OSError, ValueError) as e:
            raise StoreError(f"the store cannot be read at {self.source}: {e}") from e
        errors = verify(doc, sig, self.pubkey.read_bytes(), self.channel, last_sequence)
        if errors:
            raise StoreError("; ".join(errors))
        return doc

    def package(self, cat: dict, key: str, version: str | None = None) -> tuple[dict, bytes]:
        entry = next((a for a in cat["addons"] if a["key"] == key), None)
        if not entry:
            raise StoreError(f"{key} is not in the store")
        ver = next((v for v in entry["versions"] if v["version"] == (version or entry["version"])), None)
        if not ver:
            raise StoreError(f"{key} {version} is not in the store")
        data = self._get(ver["file"])
        if hashlib.sha256(data).hexdigest() != ver["sha256"]:
            raise StoreError(f"the package {ver['file']} does not match its SHA-256 in the signed catalogue")
        return ver, data
