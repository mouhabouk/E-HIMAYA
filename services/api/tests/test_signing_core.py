"""Self-audit on duplication, item 7: one signing and verification core (app/core/signing.py) for the institution's
safety certificate and the reward certificate. A rotated key keeps both kinds valid, an unknown key id is refused, and
both kinds open the same public verification page."""

import base64
import os
from datetime import UTC, date, datetime
from types import SimpleNamespace

import pytest
from cryptography.hazmat.primitives.asymmetric.ed25519 import Ed25519PrivateKey
from fastapi import HTTPException
from pydantic import SecretStr

from app.core import signing
from app.core.config import get_settings
from app.modules.orgs import certificate
from app.modules.rewards import certificates


def _secret() -> SecretStr:
    return SecretStr(base64.b64encode(os.urandom(32)).decode())


def test_both_certificates_survive_a_key_rotation(monkeypatch: pytest.MonkeyPatch) -> None:
    settings = get_settings()
    monkeypatch.setattr(settings, "certificate_signing_key", _secret())
    monkeypatch.setattr(settings, "certificate_previous_public_keys", [])
    old_public = signing.b64(signing.private_key().public_key())  # type: ignore[union-attr]

    reward = SimpleNamespace(
        code="EHR-26-000001-ABCD", distinction="gold", initials="A. B.", issued_at=datetime(2026, 12, 5, tzinfo=UTC)
    )
    reward.signature, reward.key_id = signing.sign(
        certificates.signed_message(reward.code, reward.distinction, reward.initials, certificates.issued_on(reward))  # type: ignore[arg-type]
    )
    safety = SimpleNamespace(code="EHC-26-61-000001", fingerprint="f" * 64, valid_until=date(2027, 12, 5))
    safety.signature, safety.key_id = signing.sign(
        certificate.signed_message(safety.code, safety.fingerprint, safety.valid_until)
    )
    assert reward.key_id == safety.key_id == signing.current_key_id()
    assert certificates.signature_valid(reward) and certificate.signature_valid(safety)  # type: ignore[arg-type]

    # A new key: the old one is kept as a previous public key, and both certificates still check out.
    monkeypatch.setattr(settings, "certificate_signing_key", _secret())
    monkeypatch.setattr(settings, "certificate_previous_public_keys", [old_public])
    assert signing.current_key_id() != reward.key_id
    assert certificates.signature_valid(reward) and certificate.signature_valid(safety)  # type: ignore[arg-type]

    # A reward certificate signed before key ids existed is checked against every known key.
    reward.key_id = None
    assert certificates.signature_valid(reward)  # type: ignore[arg-type]
    # The old key dropped: neither kind is valid any more; a key id nobody knows is never valid.
    monkeypatch.setattr(settings, "certificate_previous_public_keys", [])
    assert not certificates.signature_valid(reward) and not certificate.signature_valid(safety)  # type: ignore[arg-type]
    other = Ed25519PrivateKey.generate()
    reward.key_id = signing.key_id_of(other.public_key())
    assert not certificates.signature_valid(reward)  # type: ignore[arg-type]


def test_one_verification_page_and_one_revocation_rule() -> None:
    assert certificates.verify_url("EHR-26-000001-ABCD") == signing.verify_url("EHR-26-000001-ABCD")
    assert certificate.verify_url("EHC-26-61-000001").endswith("/verify/EHC-26-61-000001")
    assert signing.check_revocable(revoked=False, reason="  منح خطأ ") == "منح خطأ"
    for kwargs, detail in (
        ({"revoked": False, "reason": " "}, "reason_required"),
        ({"revoked": True, "reason": "سبب"}, "already_revoked"),
        ({"revoked": False, "reason": "سبب", "live": False}, "invalid_transition"),
    ):
        with pytest.raises(HTTPException) as caught:
            signing.check_revocable(**kwargs)  # type: ignore[arg-type]
        assert caught.value.detail == detail


def test_no_key_no_signature(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(get_settings(), "certificate_signing_key", None)
    with pytest.raises(HTTPException) as caught:
        signing.sign(b"x")
    assert caught.value.status_code == 503 and caught.value.detail == "signing_key_missing"
