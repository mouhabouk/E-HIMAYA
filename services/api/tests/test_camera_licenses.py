# covers: early-warning cameras, trial, written request, activation codes (Yamen 2026-11-14)
"""Early-warning cameras of the institutions: one trial per identifier, the written request, the codes the system
generates and mails, activation and deactivation, the reminders, the inventory and its map layer."""

import re
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import date, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.modules.orgs import cameras
from app.modules.settings import service as settings_service
from tests.conftest import TokenFactory, bearer
from tests.test_orgs import add_member
from tests.test_phase_d import TUNIS, User, active_org, confirm_fire, pending
from tests.test_streams import go_live

Staff = Callable[..., dict[str, str]]
ISSUER = ["org_auditor"]
CODE = re.compile(r"EH-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}-[A-Z0-9]{4}")


@pytest.fixture
def user(make_token: TokenFactory) -> User:
    def _user(email: str | None = None) -> dict[str, str]:
        email = email or f"u{uuid.uuid4().hex[:10]}@example.tn"
        return bearer(make_token(roles=["citizen"], email=email, email_verified=True, name="User"))

    return _user


def serial() -> str:
    return f"DS2TD{uuid.uuid4().hex[:8].upper()}"


async def add_camera(client: httpx.AsyncClient, admin: dict[str, str], org_id: str, sn: str) -> httpx.Response:
    return await client.post(
        f"/api/v1/orgs/{org_id}/cameras", json={"serial_number": sn, "label": "حرارية · المخزن"}, headers=admin
    )


async def overview(client: httpx.AsyncClient, headers: dict[str, str], org_id: str) -> dict[str, Any]:
    r = await client.get(f"/api/v1/orgs/{org_id}/cameras", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def mailed_codes(session: AsyncSession) -> list[str]:
    await session.rollback()
    rows = (
        await session.execute(
            text(
                "SELECT payload->>'text' FROM notify.outbox WHERE channel = 'email' "
                "AND payload->>'subject' LIKE '%رموز تفعيل%' ORDER BY id DESC LIMIT 1"
            )
        )
    ).scalars()
    return [m for body in rows for m in CODE.findall(body or "")]


async def approved(
    client: httpx.AsyncClient, staff: Staff, admin: dict[str, str], org_id: str, lines: list[dict[str, Any]]
) -> dict[str, Any]:
    r = await client.post(
        f"/api/v1/orgs/{org_id}/camera-requests",
        json={"reference": "م/2026/114", "letter_date": date.today().isoformat(), "lines": lines},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    req = r.json()
    r = await client.post(
        f"/api/v1/staff/camera-licenses/requests/{req['id']}/approve",
        json={"payment_ref": "QT-2026-0042"},
        headers=staff(ISSUER, gouvernorat=11),
    )
    assert r.status_code == 200, r.text
    return req  # type: ignore[no-any-return]


async def test_first_camera_opens_the_one_trial(client: httpx.AsyncClient, staff: Staff, user: User) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    before = await overview(client, admin, org_id)
    assert before["trial_available"] and before["trial"] is None and before["trial_days"] == 30
    sn = serial()
    r = await add_camera(client, admin, org_id, sn.lower())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["camera"]["state"] == "trial" and body["camera"]["serial_number"] == sn
    # The bridge's whole file, shown once: its camera id, key and publish URL.
    cfg = body["bridge_config"]["cameras"][0]
    assert cfg["camera"] == body["bridge"]["id"] and len(cfg["key"]) == 64 and "token=" in cfg["publish_url"]
    after = await overview(client, admin, org_id)
    assert not after["trial_available"] and 29 <= after["trial"]["days_left"] <= 30
    # A second device needs a licence; the same device cannot be in two places; a plain member cannot add.
    r = await add_camera(client, admin, org_id, serial())
    assert r.status_code == 409 and r.json()["detail"] == "camera_not_licensed"
    other_admin = user()
    other = await active_org(client, staff, other_admin, location=TUNIS)
    r = await add_camera(client, other_admin, other, sn)
    assert r.status_code == 409 and r.json()["detail"] == "serial_in_use"
    member = await add_member(client, admin, org_id, user, "member")
    assert (await add_camera(client, member, org_id, serial())).status_code == 403
    assert (await overview(client, member, org_id))["cameras"][0]["state"] == "trial"


async def test_request_codes_activation_and_revocation(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    two, three = [serial(), serial()], [serial(), serial(), serial()]
    # Bad requests: a device twice, a letter dated tomorrow.
    url = f"/api/v1/orgs/{org_id}/camera-requests"
    dup = {
        "reference": "x",
        "letter_date": date.today().isoformat(),
        "lines": [{"serials": [two[0], two[0]], "months": 12}],
    }
    assert (await client.post(url, json=dup, headers=admin)).json()["detail"] == "duplicate_serial"
    late = {
        **dup,
        "letter_date": (date.today() + timedelta(days=1)).isoformat(),
        "lines": [{"serials": two, "months": 12}],
    }
    assert (await client.post(url, json=late, headers=admin)).status_code == 422
    r = await client.post(
        url,
        json={
            "reference": "م/2026/114",
            "letter_date": date.today().isoformat(),
            "lines": [{"serials": two, "months": 12}, {"serials": three, "months": 24}],
        },
        headers=admin,
    )
    assert r.status_code == 201 and r.json()["devices"] == 5 and r.json()["state"] == "pending"
    req = r.json()
    # The room reads it; only a role named issuer decides (the prevention service by default); scope applies.
    page = (
        await client.get("/api/v1/staff/camera-licenses/requests", headers=staff(["operator"], gouvernorat=11))
    ).json()
    assert req["id"] in [x["id"] for x in page["items"]] and page["can_issue"] is False
    approve = f"/api/v1/staff/camera-licenses/requests/{req['id']}/approve"
    r = await client.post(approve, json={"payment_ref": "Q1"}, headers=staff(["ops_manager"], gouvernorat=11))
    assert r.status_code == 403 and r.json()["detail"] == "not_license_issuer"
    assert (
        await client.post(approve, json={"payment_ref": "Q1"}, headers=staff(ISSUER, gouvernorat=12))
    ).status_code == 404
    r = await client.post(approve, json={"payment_ref": "QT-2026-0042"}, headers=staff(ISSUER, gouvernorat=11))
    assert r.status_code == 200, r.text
    lics = r.json()
    assert [(x["devices"], x["months"], x["state"]) for x in lics] == [(2, 12, "issued"), (3, 24, "issued")]
    assert (
        await client.post(approve, json={"payment_ref": "Q"}, headers=staff(ISSUER, gouvernorat=11))
    ).status_code == 409
    codes = await mailed_codes(session)
    assert len(codes) == 2 and {c[-4:] for c in codes} == {x["code_hint"] for x in lics}
    # Codes are never stored in clear.
    stored = (
        await session.execute(
            text("SELECT count(*) FROM org.camera_license WHERE code_hint = :h"), {"h": codes[0][-4:]}
        )
    ).scalar()
    assert (
        stored
        and codes[0].encode()
        not in str((await session.execute(text("SELECT code_hash FROM org.camera_license"))).scalars().all()).encode()
    )
    # Another institution cannot use them; a plain member cannot either.
    other_admin = user()
    other = await active_org(client, staff, other_admin, location=TUNIS)
    redeem = "/api/v1/orgs/{}/camera-licenses/redeem"
    r = await client.post(redeem.format(other), json={"code": codes[0]}, headers=other_admin)
    assert r.status_code == 404 and r.json()["detail"] == "code_not_found"
    member = await add_member(client, admin, org_id, user, "member")
    assert (await client.post(redeem.format(org_id), json={"code": codes[0]}, headers=member)).status_code == 403
    # Redeemed (typed loosely): active for its months from today, once only.
    loose = codes[0].lower().replace("-", " ")
    r = await client.post(redeem.format(org_id), json={"code": loose}, headers=admin)
    assert r.status_code == 200 and r.json()["state"] == "active", r.text
    lic = r.json()
    assert (await client.post(redeem.format(org_id), json={"code": codes[0]}, headers=admin)).json()[
        "detail"
    ] == "code_used"
    licensed = lic["serials"]
    for sn in licensed:
        r = await add_camera(client, admin, org_id, sn)
        assert r.status_code == 201 and r.json()["camera"]["state"] == "active", r.text
    # Inventory and map layer: the cameras in scope with their state and place.
    inv = (
        await client.get("/api/v1/staff/camera-licenses/cameras", headers=staff(["operator"], gouvernorat=11))
    ).json()
    mine = [c for c in inv["items"] if c["org_id"] == org_id]
    assert len(mine) == len(licensed) and all(c["state"] == "active" and c["lat"] for c in mine)
    far = (
        await client.get("/api/v1/staff/camera-licenses/cameras", headers=staff(["operator"], gouvernorat=12))
    ).json()
    assert not [c for c in far["items"] if c["org_id"] == org_id]
    # Revoked: the devices stop warning at once.
    r = await client.post(
        f"/api/v1/staff/camera-licenses/{lic['id']}/revoke",
        json={"reason": "عدم سداد"},
        headers=staff(ISSUER, gouvernorat=11),
    )
    assert r.status_code == 200 and r.json()["state"] == "revoked"
    states = {c["serial_number"]: c["state"] for c in (await overview(client, admin, org_id))["cameras"]}
    assert all(states[sn] == "inactive" for sn in licensed)


async def test_an_inactive_camera_keeps_quiet(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    r = await add_camera(client, admin, org_id, serial())
    cam = r.json()["bridge"]
    await go_live(client, cam["path"])
    # The trial ends: the worker turns the camera off and says so.
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "UPDATE org.camera_trial SET started_at = now() - interval '31 days', "
                "ends_at = now() - interval '1 minute' WHERE org_id = :o"
            ),
            {"o": org_id},
        )
    async with get_system_sessionmaker()() as s, s.begin():
        assert await cameras.sweep(s) >= 1
    assert (await overview(client, admin, org_id))["cameras"][0]["state"] == "inactive"
    await confirm_fire(client, cam["id"])
    assert await pending(client, admin, org_id) == []
    await session.rollback()
    kinds = (
        (
            await session.execute(
                text(
                    "SELECT payload->'data'->>'state' FROM notify.outbox "
                    "WHERE channel = 'push' AND payload->'data'->>'org_id' = :o"
                ),
                {"o": org_id},
            )
        )
        .scalars()
        .all()
    )
    assert "ended" in kinds


async def test_reminders_seven_days_and_one_day_before(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    await approved(client, staff, admin, org_id, [{"serials": [serial()], "months": 1}])
    (code,) = await mailed_codes(session)
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-licenses/redeem", json={"code": code}, headers=admin)
    assert r.status_code == 200, r.text
    lic = r.json()
    ends = datetime.fromisoformat(lic["ends_at"])

    async def sweep_at(at: datetime) -> list[str | None]:
        async with get_system_sessionmaker()() as s, s.begin():
            await cameras.sweep(s, at)
        await session.rollback()
        return list(
            (
                await session.execute(
                    text(
                        "SELECT payload->'data'->>'days' FROM notify.outbox WHERE channel = 'push' "
                        "AND payload->'data'->>'id' = :i ORDER BY id"
                    ),
                    {"i": lic["id"]},
                )
            ).scalars()
        )

    assert await sweep_at(ends - timedelta(days=10)) == []
    assert await sweep_at(ends - timedelta(days=6)) == ["7"]
    assert await sweep_at(ends - timedelta(days=5)) == ["7"]
    assert await sweep_at(ends - timedelta(hours=20)) == ["7", "1"]
    assert await sweep_at(ends + timedelta(minutes=1)) == ["7", "1", None]
    state = (
        await session.execute(text("SELECT state FROM org.camera_license WHERE id = :i"), {"i": lic["id"]})
    ).scalar()
    assert state == "ended"


async def test_an_unused_code_lapses(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    await approved(client, staff, admin, org_id, [{"serials": [serial()], "months": 12}])
    (code,) = await mailed_codes(session)
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE org.camera_license SET code_expires_at = now() - interval '1 second' WHERE org_id = :o"),
            {"o": org_id},
        )
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-licenses/redeem", json={"code": code}, headers=admin)
    assert r.status_code == 409 and r.json()["detail"] == "code_expired"
    lics = (await overview(client, admin, org_id))["licenses"]
    assert [x["state"] for x in lics] == ["lapsed"]


@pytest.fixture
async def restore_issuers() -> AsyncIterator[None]:
    yield
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM platform.setting WHERE key = 'orgs.license_issuers'"))
    settings_service.invalidate()


async def test_the_system_administrator_names_the_issuers(
    client: httpx.AsyncClient, staff: Staff, user: User, restore_issuers: None
) -> None:
    sysadmin = staff(["sysadmin"], gouvernorat=None)
    items = (await client.get("/api/v1/staff/settings", headers=sysadmin)).json()["items"]
    item = next(i for i in items if i["key"] == "orgs.license_issuers")
    assert item["value"] == ["org_auditor"]
    url = "/api/v1/staff/settings/orgs.license_issuers"
    bad = await client.put(
        url, json={"value": ["sysadmin"], "version": item["version"], "reason": "x y"}, headers=sysadmin
    )
    assert bad.status_code == 422
    r = await client.put(
        url, json={"value": ["ops_manager"], "version": item["version"], "reason": "قرار الإدارة"}, headers=sysadmin
    )
    assert r.status_code == 200, r.text
    settings_service.invalidate()
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    r = await client.post(
        f"/api/v1/orgs/{org_id}/camera-requests",
        json={
            "reference": "1",
            "letter_date": date.today().isoformat(),
            "lines": [{"serials": [serial()], "months": 6}],
        },
        headers=admin,
    )
    req = r.json()
    base = f"/api/v1/staff/camera-licenses/requests/{req['id']}"
    r = await client.post(f"{base}/reject", json={"reason": "وصل غير مطابق"}, headers=staff(ISSUER, gouvernorat=11))
    assert r.status_code == 403
    r = await client.post(
        f"{base}/reject", json={"reason": "وصل غير مطابق"}, headers=staff(["ops_manager"], gouvernorat=11)
    )
    assert r.status_code == 200 and r.json()["state"] == "rejected" and r.json()["reason"] == "وصل غير مطابق"
