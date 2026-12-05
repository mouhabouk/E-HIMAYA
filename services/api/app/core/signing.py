"""The one signing and verification core of the platform's certificates (self-audit on duplication, item 7).

The institution's safety certificate (and its prevention variant, ``app/modules/orgs/certificate.py``) and the reward
certificate (``app/modules/rewards/certificates.py``) each kept their own copy of the same machinery: the platform's
Ed25519 key, the signature and its check, the QR code, the PDF and its fingerprint, and the revocation. They now share
this core and keep only what is theirs (what is signed, the page, the public view):

* one key, ``CERTIFICATE_SIGNING_KEY``, rotated with ``CERTIFICATE_PREVIOUS_PUBLIC_KEYS``: every signature records the
  ``key_id`` of the key that made it, and is checked against that key (a signature made before key ids existed is
  checked against every known key);
* one public verification page, the portal's ``/verify/<code>``, which every certificate's QR code opens;
* one revocation rule: an approved or issued certificate is revoked once, with its reason, and is invalid at once.

The evidence anchors (``app/modules/evidence``) and the inspection orders reuse the same key list and PDF renderer.
"""

import base64
import hashlib
from collections.abc import Sequence

import segno
from anyio import to_thread
from cryptography.exceptions import InvalidSignature
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey, Ed25519PublicKey
from cryptography.hazmat.primitives.serialization import Encoding, PublicFormat
from fastapi import HTTPException, status

from app.core import print_footer
from app.core.config import get_settings
from app.core.storage import get_store

PDF_TYPE = "application/pdf"
#: The platform's footer line of every certificate.
FOOTER = "منصة ء-حماية · الديوان الوطني للحماية المدنية"


# ---------------------------------------------------------------- the key


def private_key() -> Ed25519PrivateKey | None:
    secret = get_settings().certificate_signing_key
    if secret is None:
        return None
    return Ed25519PrivateKey.from_private_bytes(base64.b64decode(secret.get_secret_value()))


def _raw(public: Ed25519PublicKey) -> bytes:
    return public.public_bytes(Encoding.Raw, PublicFormat.Raw)


def key_id_of(public: Ed25519PublicKey) -> str:
    """First 16 hex characters of the SHA-256 of the raw public key."""
    return hashlib.sha256(_raw(public)).hexdigest()[:16]


def b64(public: Ed25519PublicKey) -> str:
    return base64.b64encode(_raw(public)).decode()


def current_key_id() -> str | None:
    key = private_key()
    return key_id_of(key.public_key()) if key is not None else None


def known_public_keys() -> dict[str, Ed25519PublicKey]:
    """Every key whose signatures are still accepted: the current one and the previous ones, by key id."""
    keys: dict[str, Ed25519PublicKey] = {}
    for raw in get_settings().certificate_previous_public_keys:
        public = Ed25519PublicKey.from_public_bytes(base64.b64decode(raw))
        keys[key_id_of(public)] = public
    current = private_key()
    if current is not None:
        keys[key_id_of(current.public_key())] = current.public_key()
    return keys


# ---------------------------------------------------------------- sign and verify


def sign(message: bytes) -> tuple[bytes, str]:
    """The signature of ``message`` with the current key, and that key's id; 503 when no key is set."""
    key = private_key()
    if key is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "signing_key_missing")
    return key.sign(message), key_id_of(key.public_key())


def require_key() -> None:
    """Refuses (503) before any work when the platform has no signing key."""
    if private_key() is None:
        raise HTTPException(status.HTTP_503_SERVICE_UNAVAILABLE, "signing_key_missing")


def verify(signature: bytes | None, message: bytes, key_id: str | None) -> bool:
    """The signature checks out with the key named by ``key_id`` (an unknown key id is not valid). A signature made
    before key ids existed (``key_id`` null) is checked against every known key."""
    if not signature:
        return False
    keys = known_public_keys()
    candidates: Sequence[Ed25519PublicKey] = [keys[key_id]] if key_id in keys else [] if key_id else list(keys.values())
    for public in candidates:
        try:
            public.verify(signature, message)
        except InvalidSignature:
            continue
        return True
    return False


# ---------------------------------------------------------------- verification page, QR, PDF


def verify_url(code: str) -> str:
    """The one public verification page of every certificate (the portal reads the code's kind)."""
    return f"{get_settings().portal_public_url}/verify/{code}"


def qr_data_uri(url: str) -> str:
    return str(segno.make(url, error="m").svg_data_uri(scale=4, border=1))


def _render_pdf_sync(document: str, label: str) -> bytes:
    from weasyprint import HTML

    pdf: bytes = HTML(string=print_footer.apply(document, [FOOTER, label])).write_pdf()
    return pdf


async def render_pdf(document: str, label: str) -> bytes:
    """A certificate's HTML rendered to PDF with the platform's footer (``label`` names the document)."""
    return await to_thread.run_sync(_render_pdf_sync, document, label)


async def store_pdf(key: str, data: bytes) -> str:
    """Stores a rendered certificate and returns its SHA-256 (printed on the public view to compare a copy)."""
    await get_store().put(key, data, PDF_TYPE)
    return hashlib.sha256(data).hexdigest()


# ---------------------------------------------------------------- revocation


def check_revocable(*, revoked: bool, reason: str | None, live: bool = True) -> str:
    """The one revocation rule: a reason, once, and only for a certificate in force. Returns the cleaned reason."""
    cleaned = reason.strip() if reason else ""
    if not cleaned:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
    if revoked:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_revoked")
    if not live:
        raise HTTPException(status.HTTP_409_CONFLICT, "invalid_transition")
    return cleaned
