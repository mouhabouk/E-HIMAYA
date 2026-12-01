"""Encryption at rest: sensitive fields and attached files are stored encrypted (AES-256-GCM).

* The data key: ``EH_DATA_KEY`` (32 bytes, base64) in the settings file of the server, or, when it is not set,
  ``var/keys/data.key`` created at the first start (readable by the platform's user only). Keep a copy of it with the
  database backups and apart from them: without it, the encrypted fields and files cannot be read back.
* A field declared ``encrypted=True`` is written as ``v1:<base64(nonce | ciphertext | tag)>``; the database, its
  backups and anyone who reads the tables see only that. The platform decrypts it only to serve a user allowed to
  open the record.
* Search over an encrypted text uses blind indexes (``search=True``): a keyed HMAC of each normalised word, kept
  next to the text. A whole word can be found; the text cannot be read from the indexes.
* Every value carries its field as associated data, so a value copied from one field or table to another does not
  decrypt.
"""

import base64
import hashlib
import hmac
import json
import os
import re
import secrets
import unicodedata
from pathlib import Path

import sqlalchemy as sa
from cryptography.hazmat.primitives.ciphers.aead import AESGCM

PREFIX = "v1:"
_KEY: bytes | None = None


def configure(var: Path) -> None:
    """Load the data key (from EH_DATA_KEY, else var/keys/data.key, created on first start)."""
    global _KEY
    env = os.environ.get("EH_DATA_KEY")
    if env:
        k = base64.b64decode(env)
    else:
        f = var / "keys" / "data.key"
        if not f.exists():
            f.parent.mkdir(parents=True, exist_ok=True)
            os.chmod(f.parent, 0o700)
            f.write_bytes(base64.b64encode(secrets.token_bytes(32)))
            os.chmod(f, 0o600)
        k = base64.b64decode(f.read_bytes())
    if len(k) != 32:
        raise ValueError("the data key must be 32 bytes (base64)")
    _KEY = k


def _key(purpose: bytes) -> bytes:
    if _KEY is None:
        raise RuntimeError("the data key is not loaded")
    return hmac.new(_KEY, purpose, hashlib.sha256).digest()


def encrypt(data: bytes, context: str) -> bytes:
    nonce = secrets.token_bytes(12)
    return nonce + AESGCM(_key(b"enc")).encrypt(nonce, data, context.encode())


def decrypt(blob: bytes, context: str) -> bytes:
    return AESGCM(_key(b"enc")).decrypt(blob[:12], blob[12:], context.encode())


def seal(value, context: str) -> str | None:
    if value is None:
        return None
    raw = json.dumps(value, ensure_ascii=False).encode()
    return PREFIX + base64.b64encode(encrypt(raw, context)).decode()


def open_(stored: str | None, context: str):
    if stored is None:
        return None
    if not stored.startswith(PREFIX):  # a value written before the field was encrypted
        return stored
    return json.loads(decrypt(base64.b64decode(stored[len(PREFIX):]), context))


_WORD = re.compile(r"\w+", re.UNICODE)


def normalise(text: str) -> list[str]:
    t = unicodedata.normalize("NFKC", text).lower()
    t = re.sub("[ً-ٰٟـ]", "", t)  # Arabic diacritics and tatweel
    t = t.translate(str.maketrans("أإآٱةى", "ااااهي"))
    return [w for w in _WORD.findall(t) if len(w) > 1]


def token(word: str, context: str) -> str:
    return hmac.new(_key(b"blind:" + context.encode()), word.encode(), hashlib.sha256).hexdigest()[:16]


def tokens(text, context: str) -> str | None:
    if text in (None, ""):
        return None
    return " ".join(sorted({token(w, context) for w in normalise(str(text))}))


class Encrypted(sa.types.TypeDecorator):
    """A column whose values are encrypted by the platform before they reach the database."""

    impl = sa.Text
    cache_ok = True

    def __init__(self, context: str, *a, **kw):
        super().__init__(*a, **kw)
        self.context = context

    def process_bind_param(self, value, dialect):
        return seal(value, self.context)

    def process_result_value(self, value, dialect):
        return open_(value, self.context)
