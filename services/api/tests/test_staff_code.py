"""Second factor of the staff sign-in by a code (Yamen 2026-12-07): the Keycloak providers ehimaya-email-code and
ehimaya-sms-code ask POST /internal/auth/staff-code to send it. The API reads the address from the directory (never
from the caller), refuses a way the administrator withholds from the member, and keeps the authenticator app apart."""

import json
import time
import uuid
from collections.abc import Callable, Iterator

import httpx
import pytest

from app.modules.access import keycloak
from app.modules.identity import internal
from app.modules.notify.providers import Providers, Result, set_providers
from tests.conftest import FakeChannel
from tests.test_accounts import FakeDirectory
from tests.test_features import revoke, rule

Staff = Callable[..., dict[str, str]]
SECRET = "test-otp-sms-secret-0000000001"
URL = "/internal/auth/staff-code"


@pytest.fixture
def otp_secret(monkeypatch: pytest.MonkeyPatch) -> Iterator[str]:
    from app.core.config import get_settings

    get_settings.cache_clear()
    monkeypatch.setenv("OTP_SMS_SECRET", SECRET)
    yield SECRET
    get_settings.cache_clear()


@pytest.fixture
def directory() -> Iterator[FakeDirectory]:
    fake = FakeDirectory()
    keycloak.set_directory(fake)
    yield fake
    keycloak.set_directory(None)


@pytest.fixture
def channels() -> Iterator[tuple[FakeChannel, FakeChannel]]:
    email, sms = FakeChannel(), FakeChannel()
    set_providers(Providers(push=FakeChannel(), sms=sms, email=email))
    yield email, sms
    set_providers(None)


def _signed(body: dict[str, object], secret: str = SECRET) -> tuple[bytes, dict[str, str]]:
    raw = json.dumps(body).encode()
    timestamp = str(int(time.time()))
    return raw, {
        "X-Timestamp": timestamp,
        "X-Signature": internal.signature(secret, timestamp, raw),
        "Content-Type": "application/json",
    }


async def _post(client: httpx.AsyncClient, **body: object) -> httpx.Response:
    raw, headers = _signed(body)
    return await client.post(URL, content=raw, headers=headers)


def _member(directory: FakeDirectory, phone: str | None = "+21622333444", roles: set[str] | None = None) -> str:
    account_id = directory.add(f"agent.{uuid.uuid4().hex[:6]}", 61, roles or {"operator"})
    directory.accounts[account_id].phone_number = phone
    return account_id


async def test_404_without_secret(client: httpx.AsyncClient) -> None:
    r = await _post(client, user_id=str(uuid.uuid4()), channel="email", code="123456")
    assert r.status_code == 404


async def test_email_code_goes_to_the_account_address(
    client: httpx.AsyncClient, otp_secret: str, directory: FakeDirectory, channels: tuple[FakeChannel, FakeChannel]
) -> None:
    email, sms = channels
    account_id = _member(directory)
    address = directory.accounts[account_id].email
    for locale, word in (("ar", "رمز"), ("fr", "Code"), ("en", "code")):
        r = await _post(client, user_id=account_id, channel="email", code="482913", locale=locale)
        assert r.status_code == 200, r.text
        assert r.json() == {"sent": True, "simulated": False, "to": internal.mask_email(str(address))}
        to, subject, text = email.sent[-1]
        assert to == address and "482913" in text and word in subject
    assert not sms.sent
    assert internal.mask_email("agent.x@ehimaya.tn") == "a***@e***.tn"


async def test_sms_code_goes_to_the_account_number(
    client: httpx.AsyncClient, otp_secret: str, directory: FakeDirectory, channels: tuple[FakeChannel, FakeChannel]
) -> None:
    _, sms = channels
    account_id = _member(directory, phone="+21650111222")
    r = await _post(client, user_id=account_id, channel="sms", code="654321", locale="fr")
    assert r.status_code == 200, r.text
    assert r.json()["to"] == "+216 ** *** 222"
    to, text = sms.sent[-1]
    assert to == "+21650111222" and "654321" in text


async def test_no_address_unknown_or_disabled_account(
    client: httpx.AsyncClient, otp_secret: str, directory: FakeDirectory, channels: tuple[FakeChannel, FakeChannel]
) -> None:
    without_phone = _member(directory, phone=None)
    assert (await _post(client, user_id=without_phone, channel="sms", code="123456")).status_code == 409
    assert (await _post(client, user_id=str(uuid.uuid4()), channel="email", code="123456")).status_code == 409
    disabled = _member(directory)
    directory.accounts[disabled].enabled = False
    assert (await _post(client, user_id=disabled, channel="email", code="123456")).status_code == 409


async def test_body_and_signature(
    client: httpx.AsyncClient, otp_secret: str, directory: FakeDirectory, channels: tuple[FakeChannel, FakeChannel]
) -> None:
    account_id = _member(directory)
    for body in (
        {"user_id": account_id, "channel": "fax", "code": "123456"},
        {"user_id": account_id, "channel": "email", "code": "12345"},
        {"user_id": 'a"b', "channel": "email", "code": "123456"},
        # An address is never taken from the caller.
        {"user_id": account_id, "channel": "email", "code": "123456", "locale": "de"},
    ):
        raw, headers = _signed(body)
        r = await client.post(URL, content=raw, headers=headers)
        assert r.status_code == 422, body
    raw, headers = _signed({"user_id": account_id, "channel": "email", "code": "123456"}, secret="x" * 30)
    assert (await client.post(URL, content=raw, headers=headers)).status_code == 401


async def test_providers_down_and_rate_limit(
    client: httpx.AsyncClient, otp_secret: str, directory: FakeDirectory, channels: tuple[FakeChannel, FakeChannel]
) -> None:
    account_id = _member(directory)
    for i in range(internal.CODES_PER_NUMBER_PER_HOUR):
        assert (await _post(client, user_id=account_id, channel="email", code=f"{i:06d}")).status_code == 200
    assert (await _post(client, user_id=account_id, channel="email", code="999999")).status_code == 429
    # The other way keeps its own limit.
    assert (await _post(client, user_id=account_id, channel="sms", code="999999")).status_code == 200

    class Refusing(FakeChannel):
        async def send(self, *args: object) -> Result:
            return Result(ok=False, error="SMTPException")

    set_providers(Providers(push=FakeChannel(), sms=FakeChannel(configured=False), email=Refusing()))
    other = _member(directory)
    assert (await _post(client, user_id=other, channel="email", code="123456")).status_code == 502
    assert (await _post(client, user_id=other, channel="sms", code="123456")).status_code == 503
    directory.down = True
    assert (await _post(client, user_id=other, channel="email", code="123456")).status_code == 503
    keycloak.set_directory(None)
    assert (await _post(client, user_id=other, channel="email", code="123456")).status_code == 503


async def test_a_way_withheld_from_a_role_then_from_everyone(
    client: httpx.AsyncClient,
    staff: Staff,
    otp_secret: str,
    directory: FakeDirectory,
    channels: tuple[FakeChannel, FakeChannel],
) -> None:
    operator = _member(directory, roles={"operator"})
    dispatcher = _member(directory, roles={"dispatcher"})
    r = await rule(client, staff, feature_key="sign_in.sms_code", effect="hide", target_kind="role", target="operator")
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]
    try:
        r = await _post(client, user_id=operator, channel="sms", code="123456")
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        # The e-mail stays open to the operator, and the SMS to another role.
        assert (await _post(client, user_id=operator, channel="email", code="123456")).status_code == 200
        assert (await _post(client, user_id=dispatcher, channel="sms", code="123456")).status_code == 200
    finally:
        await revoke(client, staff, rule_id)
    r = await rule(
        client,
        staff,
        feature_key="idea.staff_second_factor_codes",
        effect="hide",
        target_kind="everyone",
        target="*",
    )
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]
    try:
        for channel in ("email", "sms"):
            assert (await _post(client, user_id=dispatcher, channel=channel, code="123456")).status_code == 403
    finally:
        await revoke(client, staff, rule_id)
