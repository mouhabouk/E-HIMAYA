"""Idle timeout of the staff sessions (Yamen 2026-12-07): set by the administrator, read by the dashboard, written to
the staff realm of Keycloak, its card withheld from the permissions page while the timeout keeps applying."""

from collections.abc import AsyncIterator, Callable

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.access import keycloak
from app.modules.settings import service as settings_service
from tests.test_features import revoke, rule

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/settings"
KEY = "security.staff_idle_minutes"


@pytest.fixture
async def restore_settings() -> AsyncIterator[None]:
    """The default again after the test: the row this test creates is removed."""
    yield
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM platform.setting WHERE key = :k"), {"k": KEY})
    settings_service.invalidate()


class FakeRealm:
    def __init__(self) -> None:
        self.idle: list[int] = []

    async def set_session_idle(self, seconds: int) -> None:
        self.idle.append(seconds)


async def _version(client: httpx.AsyncClient, headers: dict[str, str]) -> int:
    items = (await client.get(URL, headers=headers)).json()["items"]
    return next(int(i["version"]) for i in items if i["key"] == KEY)


async def test_default_reaches_every_staff_member(client: httpx.AsyncClient, staff: Staff) -> None:
    mine = await client.get("/api/v1/staff/features/mine", headers=staff(["operator"], gouvernorat=61))
    assert mine.status_code == 200, mine.text
    assert mine.json()["idle_minutes"] == 20


async def test_change_written_to_keycloak(
    client: httpx.AsyncClient,
    staff: Staff,
    restore_settings: None,
) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    fake = FakeRealm()
    keycloak.set_directory(fake)  # type: ignore[arg-type]
    try:
        body = {"value": 30, "version": await _version(client, admin), "reason": "[SIM] مهلة أطول"}
        r = await client.put(f"{URL}/{KEY}", json=body, headers=admin)
        assert r.status_code == 200, r.text
        assert r.json()["value"] == 30 and r.json()["warning"] is None
        assert fake.idle == [1800]
    finally:
        keycloak.set_directory(None)
    mine = await client.get("/api/v1/staff/features/mine", headers=staff(["operator"], gouvernorat=61))
    assert mine.json()["idle_minutes"] == 30

    # Without the admin client the value is kept and the dashboard applies it; the card says Keycloak was not changed.
    body = {"value": 15, "version": await _version(client, admin), "reason": "[SIM] مهلة أقصر"}
    r = await client.put(f"{URL}/{KEY}", json=body, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["warning"] == "keycloak_not_applied"

    for bad in (1, 481, "20", True):
        body = {"value": bad, "version": await _version(client, admin), "reason": "[SIM] قيمة خاطئة"}
        assert (await client.put(f"{URL}/{KEY}", json=body, headers=admin)).status_code == 422


async def test_only_the_administrators_change_it(client: httpx.AsyncClient, staff: Staff) -> None:
    body = {"value": 25, "version": 0, "reason": "[SIM] محاولة"}
    for roles in (["central_committee"], ["operator"]):
        r = await client.put(f"{URL}/{KEY}", json=body, headers=staff(roles, gouvernorat=None))
        assert r.status_code == 403, r.text


async def test_withheld_card_is_refused_but_timeout_applies(
    client: httpx.AsyncClient,
    staff: Staff,
    restore_settings: None,
) -> None:
    security = staff(["security_admin"], gouvernorat=None)
    r = await rule(
        client, staff, feature_key="idea.staff_idle_timeout", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    rule_id = r.json()["id"]
    try:
        body = {"value": 25, "version": await _version(client, security), "reason": "[SIM] محاولة"}
        r = await client.put(f"{URL}/{KEY}", json=body, headers=security)
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        mine = (await client.get("/api/v1/staff/features/mine", headers=security)).json()
        assert mine["idle_minutes"] == 20 and "settings.idle_timeout" in mine["hidden"]
    finally:
        await revoke(client, staff, rule_id)
