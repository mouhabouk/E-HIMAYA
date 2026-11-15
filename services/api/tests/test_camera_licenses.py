# covers: early-warning cameras, paid bridge, trial, written request, activation codes (Yamen 2026-11-14, 2026-11-15)
"""Early-warning cameras of the institutions: the paid bridge of the first purchase, then one trial of three months per
identifier, the written request, the codes the system generates and mails, activation and deactivation, the reminders,
the inventory and its map layer."""

import io
import re
import uuid
from collections.abc import AsyncIterator, Callable
from datetime import UTC, date, datetime, timedelta
from typing import Any

import httpx
import pytest
from pydantic import SecretStr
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
BRIDGE = 250_000  # the default price of the bridge, in millimes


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
        json={"reference": "م/2026/114", "letter_date": date.today().isoformat(), "lines": lines, "accept_terms": True},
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
    assert before["trial_available"] and before["trial"] is None and before["trial_months"] == 3
    assert not before["bridge_paid"] and before["needs_bridge"] and before["prices"]["bridge_tnd"] == 250.0
    # No free months before the bridge is paid (Yamen 2026-11-15).
    sn = serial()
    r = await add_camera(client, admin, org_id, sn)
    assert r.status_code == 409 and r.json()["detail"] == "bridge_not_paid"
    # The form: the terms (the bridge's price, the free months) must be accepted; a later purchase needs a line.
    url = f"/api/v1/orgs/{org_id}/camera-orders"
    r = await client.post(url, json={"lines": []}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"] == "terms_not_accepted"
    placed = await pay_bridge(client, admin, org_id)
    assert placed["request"]["bridge"] and placed["request"]["amount_millimes"] == BRIDGE
    assert placed["request"]["lines"] == [] and placed["request"]["devices"] == 0
    paid = await overview(client, admin, org_id)
    assert paid["bridge_paid"] and not paid["needs_bridge"] and paid["licenses"] == []
    assert paid["requests"][0]["state"] == "approved"
    r = await client.post(url, json={"lines": [], "accept_terms": True}, headers=admin)
    assert r.status_code == 422 and r.json()["detail"] == "lines_required"
    r = await add_camera(client, admin, org_id, sn.lower())
    assert r.status_code == 201, r.text
    body = r.json()
    assert body["camera"]["state"] == "trial" and body["camera"]["serial_number"] == sn
    # The bridge's whole file, shown once: its camera id, key and publish URL.
    cfg = body["bridge_config"]["cameras"][0]
    assert cfg["camera"] == body["bridge"]["id"] and len(cfg["key"]) == 64 and "token=" in cfg["publish_url"]
    after = await overview(client, admin, org_id)
    assert not after["trial_available"] and 88 <= after["trial"]["days_left"] <= 92  # three months
    # A second device needs a licence; the same device cannot be in two places; a plain member cannot add.
    r = await add_camera(client, admin, org_id, serial())
    assert r.status_code == 409 and r.json()["detail"] == "camera_not_licensed"
    other_admin = user()
    other = await active_org(client, staff, other_admin, location=TUNIS)
    await pay_bridge(client, other_admin, other)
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
        "accept_terms": True,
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
            "accept_terms": True,
        },
        headers=admin,
    )
    assert r.status_code == 201 and r.json()["devices"] == 5 and r.json()["state"] == "pending"
    assert r.json()["bridge"]  # the institution's first purchase carries its bridge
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
    await pay_bridge(client, admin, org_id)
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
            "accept_terms": True,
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


# ---------------------------------------------------------------- the electronic form, paid online (Yamen 2026-11-15)


def test_the_price_list() -> None:
    grid = {"tiers": [{"devices": 1, "year_tnd": 50}, {"devices": 2, "year_tnd": 90}], "extra_device_year_tnd": 40}
    assert cameras.line_price(grid, 1, 12) == 50_000
    assert cameras.line_price(grid, 2, 12) == 90_000
    assert cameras.line_price(grid, 3, 12) == 130_000  # the largest tier, then 40 TND a device
    assert cameras.line_price(grid, 1, 6) == 25_000
    assert cameras.line_price(grid, 2, 24) == 180_000


async def order(
    client: httpx.AsyncClient, admin: dict[str, str], org_id: str, lines: list[dict[str, Any]]
) -> dict[str, Any]:
    r = await client.post(
        f"/api/v1/orgs/{org_id}/camera-orders", json={"lines": lines, "accept_terms": True}, headers=admin
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def sim_pay(client: httpx.AsyncClient, payment_id: str, outcome: str = "paid") -> None:
    page = await client.get(f"/api/v1/payments/sim/{payment_id}")
    assert page.status_code == 200 and "[SIM]" in page.text
    r = await client.post(f"/api/v1/payments/sim/{payment_id}/{outcome}")
    assert r.status_code == 303 and r.headers["location"].endswith(f"/api/v1/payments/return/{payment_id}")
    back = await client.get(f"/api/v1/payments/return/{payment_id}")
    assert back.status_code == 200


async def pay_bridge(client: httpx.AsyncClient, admin: dict[str, str], org_id: str) -> dict[str, Any]:
    """The institution's first purchase: the bridge alone, paid online (no codes, the first camera's free months)."""
    placed = await order(client, admin, org_id, [])
    await sim_pay(client, placed["payment"]["id"])
    return placed


async def test_online_order_pays_and_issues_codes_at_once(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    view = await overview(client, admin, org_id)
    assert view["online_payment"] and view["prices"]["tiers"][0] == {"devices": 1, "year_tnd": 50.0}
    # The bridge and the trial camera, then a form for two devices for a year, no serial numbers: 90 TND.
    await pay_bridge(client, admin, org_id)
    trial_sn = serial()
    assert (await add_camera(client, admin, org_id, trial_sn)).status_code == 201
    bad = await client.post(
        f"/api/v1/orgs/{org_id}/camera-orders",
        json={"lines": [{"count": 1, "serials": [serial(), serial()], "months": 12}], "accept_terms": True},
        headers=admin,
    )
    assert bad.status_code == 422 and bad.json()["detail"] == "count_below_serials"
    placed = await order(client, admin, org_id, [{"count": 2, "months": 12}])
    req, payment = placed["request"], placed["payment"]
    assert req["channel"] == "online" and req["state"] == "awaiting_payment" and req["reference"] is None
    assert req["amount_millimes"] == 90_000 and payment["amount_millimes"] == 90_000
    assert payment["provider"] == "sim" and payment["checkout_url"].endswith(f"/api/v1/payments/sim/{payment['id']}")
    # Paid at the (simulated) provider: the codes go out without an issuer.
    await sim_pay(client, payment["id"])
    r = await client.get(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}", headers=admin)
    assert r.status_code == 200, r.text
    done = r.json()
    assert done["state"] == "approved" and done["payment"]["state"] == "paid" and done["payment_ref"].startswith("sim:")
    codes = await mailed_codes(session)
    assert len(codes) == 1
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-licenses/redeem", json={"code": codes[0]}, headers=admin)
    assert r.status_code == 200 and r.json()["devices"] == 2 and r.json()["serials"] == []
    # Two seats: any one more device, the trial camera keeps its trial and holds the second seat after it.
    first = await add_camera(client, admin, org_id, serial())
    assert first.status_code == 201 and first.json()["camera"]["state"] == "active"
    states = sorted(c["state"] for c in (await overview(client, admin, org_id))["cameras"])
    assert states == ["active", "active"]
    r = await add_camera(client, admin, org_id, serial())
    assert r.status_code == 409 and r.json()["detail"] == "camera_not_licensed"


async def test_a_refused_card_can_be_retried_or_cancelled(client: httpx.AsyncClient, staff: Staff, user: User) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    placed = await order(client, admin, org_id, [{"count": 1, "months": 6}])
    req = placed["request"]
    assert req["amount_millimes"] == 25_000 + BRIDGE and req["bridge"]
    await sim_pay(client, placed["payment"]["id"], "failed")
    state = (await client.get(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}", headers=admin)).json()
    assert state["state"] == "awaiting_payment" and state["payment"]["state"] == "failed"
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}/pay", headers=admin)
    assert r.status_code == 200 and r.json()["state"] == "created" and r.json()["id"] != placed["payment"]["id"]
    retry = r.json()["id"]
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}/withdraw", headers=admin)
    assert r.status_code == 200 and r.json()["state"] == "cancelled"
    # Paid after the cancel (the payer was still on the provider's page): due back, never lost, no code goes out.
    await sim_pay(client, retry)
    state = (await client.get(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}", headers=admin)).json()
    assert state["state"] == "cancelled" and state["payment"]["id"] == retry
    assert state["payment"]["state"] == "refund_due"


@pytest.fixture
async def issuer_above_zero() -> AsyncIterator[None]:
    # Put the thresholds row back exactly as it was: a row this fixture created would otherwise stay behind empty and
    # hide every other threshold's default from the tests that follow.
    async with get_system_sessionmaker()() as s, s.begin():
        query = "SELECT value::text, version FROM platform.setting WHERE key = 'operations.thresholds'"
        saved = (await s.execute(text(query))).first()
        await s.execute(
            text(
                "INSERT INTO platform.setting (key, value) VALUES ('operations.thresholds', "
                "'{\"orgs.camera_auto_issue_max\": 0}') ON CONFLICT (key) DO UPDATE "
                "SET value = platform.setting.value || EXCLUDED.value"
            )
        )
    settings_service.invalidate()
    yield
    async with get_system_sessionmaker()() as s, s.begin():
        if saved is None:
            await s.execute(text("DELETE FROM platform.setting WHERE key = 'operations.thresholds'"))
        else:
            await s.execute(
                text(
                    "UPDATE platform.setting SET value = CAST(:v AS jsonb), version = :n "
                    "WHERE key = 'operations.thresholds'"
                ),
                {"v": saved[0], "n": saved[1]},
            )
    settings_service.invalidate()


async def test_above_the_limit_a_paid_request_waits_for_an_issuer(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession, issuer_above_zero: None
) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    placed = await order(client, admin, org_id, [{"count": 1, "serials": [serial()], "months": 12}])
    await sim_pay(client, placed["payment"]["id"])
    req = (await client.get(f"/api/v1/orgs/{org_id}/camera-requests/{placed['request']['id']}", headers=admin)).json()
    assert req["state"] == "pending" and req["payment"]["state"] == "paid"
    # A paid request is not withdrawn by the institution; the issuer approves it with its online receipt.
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-requests/{req['id']}/withdraw", headers=admin)
    assert r.status_code == 409
    r = await client.post(
        f"/api/v1/staff/camera-licenses/requests/{req['id']}/approve", json={}, headers=staff(ISSUER, gouvernorat=11)
    )
    assert r.status_code == 200, r.text
    assert len(await mailed_codes(session)) == 1


async def test_one_trial_per_device(client: httpx.AsyncClient, staff: Staff, user: User) -> None:
    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    await pay_bridge(client, admin, org_id)
    sn = serial()
    r = await add_camera(client, admin, org_id, sn)
    assert r.status_code == 201
    # The device leaves (its stream ends) and turns up in another institution: no second trial for it.
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE reports.live_stream SET status = 'ended' WHERE id = :id"), {"id": r.json()["camera"]["id"]}
        )
    other_admin = user()
    other = await active_org(client, staff, other_admin, location=TUNIS)
    await pay_bridge(client, other_admin, other)
    r = await add_camera(client, other_admin, other, sn)
    assert r.status_code == 409 and r.json()["detail"] == "camera_trial_used"
    assert (await add_camera(client, other_admin, other, serial())).status_code == 201


async def test_clictopay_is_asked_not_trusted() -> None:
    from app.core.config import get_settings
    from app.modules.orgs.models import CameraPayment
    from app.modules.orgs.payments import ClicToPayProvider

    calls: list[str] = []

    def answer(request: httpx.Request) -> httpx.Response:
        calls.append(request.url.path.rsplit("/", 1)[-1])
        form = dict(x.split("=", 1) for x in request.content.decode().split("&"))
        assert form["userName"] == "merchant" and form["password"] == "secret"
        if request.url.path.endswith("register.do"):
            assert form["amount"] == "90000" and form["currency"] == "788"
            return httpx.Response(200, json={"orderId": "ord-1", "formUrl": "https://pay.example/ord-1"})
        return httpx.Response(200, json={"orderStatus": 2, "amount": 90000})

    settings = get_settings().model_copy(
        update={"clictopay_user": "merchant", "clictopay_password": SecretStr("secret")}
    )
    gateway = ClicToPayProvider(settings, httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    payment = CameraPayment(id=uuid.uuid4(), amount_millimes=90_000)
    checkout = await gateway.start(payment, "e-Himaya", "https://api/return", "https://api/notify")
    assert checkout.provider_ref == "ord-1" and checkout.url == "https://pay.example/ord-1"
    payment.provider_ref = checkout.provider_ref
    gateway = ClicToPayProvider(settings, httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    assert await gateway.outcome(payment) == "paid"
    payment.amount_millimes = 1  # an amount that does not match is never paid
    gateway = ClicToPayProvider(settings, httpx.AsyncClient(transport=httpx.MockTransport(answer)))
    assert await gateway.outcome(payment) == "failed"
    assert calls == ["register.do", "getOrderStatusExtended.do", "getOrderStatusExtended.do"]


# ---------------------------------------------------------------- the auditor's panel (Yamen 2026-11-15)


@pytest.fixture
async def restore_auditors() -> AsyncIterator[None]:
    yield
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("DELETE FROM platform.setting WHERE key = 'orgs.payment_auditors'"))
    settings_service.invalidate()


async def test_the_auditor_reviews_payments_and_prices_and_exports_them(
    client: httpx.AsyncClient, staff: Staff, user: User, restore_auditors: None
) -> None:
    from openpyxl import load_workbook

    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    paid = await order(client, admin, org_id, [{"count": 2, "months": 12}])
    await sim_pay(client, paid["payment"]["id"])
    late = await order(client, admin, org_id, [{"count": 1, "months": 6}])
    r = await client.post(f"/api/v1/orgs/{org_id}/camera-requests/{late['request']['id']}/withdraw", headers=admin)
    assert r.status_code == 200
    await sim_pay(client, late["payment"]["id"])  # paid after the cancel: due back

    url = "/api/v1/staff/camera-licenses/payments"
    # Only the roles the system administrator named (the general inspectorate by default).
    assert (await client.get(url, headers=staff(["operator"], gouvernorat=11))).status_code == 403
    r = await client.get(url, headers=staff(ISSUER, gouvernorat=11))
    assert r.status_code == 403 and r.json()["detail"] == "not_payment_auditor"
    auditor = staff(["inspector_general"], gouvernorat=None)
    r = await client.get(url, headers=auditor)
    assert r.status_code == 200, r.text
    panel = r.json()
    mine = {i["id"]: i for i in panel["items"] if i["org_id"] == org_id}
    first, second = mine[paid["payment"]["id"]], mine[late["payment"]["id"]]
    assert first["state"] == "paid" and first["issued"] and first["amount_matches"] and first["devices"] == 2
    assert first["amount_millimes"] == 90_000 + BRIDGE and first["bridge"] and "simulation" in first["flags"]
    assert second["state"] == "refund_due" and "refund_due" in second["flags"] and not second["issued"]
    assert panel["totals"]["paid"]["millimes"] >= 90_000 and panel["prices"]["extra_device_year_tnd"] == 40.0
    # A regional auditor sees the payments of their gouvernorat only.
    regional = (await client.get(url, headers=staff(["inspector_general"], gouvernorat=12))).json()
    assert all(i["org_id"] != org_id for i in regional["items"])
    assert (
        await client.get(url, params={"date_from": "2026-01-01", "date_to": "2025-01-01"}, headers=auditor)
    ).status_code == 422

    # Excel: the payments, the totals, the prices; PDF: the printed page.
    r = await client.get(f"{url}/export", params={"format": "xlsx"}, headers=auditor)
    assert r.status_code == 200 and "spreadsheetml" in r.headers["content-type"]
    book = load_workbook(io.BytesIO(r.content))
    assert book.sheetnames == ["PAIEMENTS", "SYNTHESE", "TARIFS"]
    ids = [row[15] for row in book["PAIEMENTS"].iter_rows(min_row=2, values_only=True)]
    assert paid["payment"]["id"] in ids and late["payment"]["id"] in ids
    r = await client.get(f"{url}/export", params={"format": "pdf"}, headers=auditor)
    assert r.status_code == 200 and r.content.startswith(b"%PDF")

    # The refund done at the provider is recorded once, with its reference.
    refund = f"{url}/{late['payment']['id']}/refunded"
    r = await client.post(refund, json={"reason": "استرجاع ClicToPay رقم 5521"}, headers=auditor)
    assert r.status_code == 200 and r.json()["state"] == "refunded" and r.json()["flags"] == ["simulation"]
    assert (await client.post(refund, json={"reason": "مرة ثانية"}, headers=auditor)).status_code == 409

    # The system administrator names other auditors, among the administrative roles only.
    sysadmin = staff(["sysadmin"], gouvernorat=None)
    items = (await client.get("/api/v1/staff/settings", headers=sysadmin)).json()["items"]
    item = next(i for i in items if i["key"] == "orgs.payment_auditors")
    assert item["value"] == ["inspector_general"]
    put = "/api/v1/staff/settings/orgs.payment_auditors"
    bad = await client.put(
        put, json={"value": ["sysadmin"], "version": item["version"], "reason": "x y"}, headers=sysadmin
    )
    assert bad.status_code == 422
    r = await client.put(
        put, json={"value": ["org_auditor"], "version": item["version"], "reason": "قرار الإدارة"}, headers=sysadmin
    )
    assert r.status_code == 200, r.text
    settings_service.invalidate()
    assert (await client.get(url, headers=staff(ISSUER, gouvernorat=11))).status_code == 200
    assert (await client.get(url, headers=auditor)).status_code == 403


async def test_the_institution_alone_is_told_when_its_bridge_goes_silent(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    """Yamen 2026-11-15: the computer of the bridge may be switched off at the end of the day. The institution is told,
    once, and again when it is back; the room is not: the bridge is the institution's, Civil Protection a partner."""
    from app.modules.streams.camera_events import sign

    admin = user()
    org_id = await active_org(client, staff, admin, location=TUNIS)
    await pay_bridge(client, admin, org_id)
    added = (await add_camera(client, admin, org_id, serial())).json()
    cam, key = added["bridge"]["id"], added["bridge"]["event_key"]

    async def signed(path: str, word: str) -> int:
        at = datetime.now(UTC).isoformat()
        r = await client.post(
            f"/api/v1/camera-events{path}", json={"camera": cam, "at": at, "sig": sign(key, cam, at, word)}
        )
        return r.status_code

    async def told() -> list[tuple[str | None, str | None]]:
        await session.rollback()
        rows = await session.execute(
            text(
                "SELECT payload->'data'->>'state', payload->'data'->>'what' FROM notify.outbox "
                "WHERE channel = 'push' AND payload->'data'->>'org_id' = :o "
                "AND payload->'data'->>'state' IN ('offline', 'online') ORDER BY id"
            ),
            {"o": org_id},
        )
        return [(a, b) for a, b in rows.all()]

    async def watch(minutes: int) -> int:
        async with get_system_sessionmaker()() as s, s.begin():
            return await cameras.watch_bridges(s, datetime.now(UTC) + timedelta(minutes=minutes))

    assert await signed("/heartbeat", "heartbeat") == 204
    await watch(5)  # one heartbeat missed: nothing yet
    assert await told() == []
    assert await watch(16) >= 1  # (other tests' silent bridges count too)
    await watch(30)
    assert await told() == [("offline", "silent")]  # told once
    await session.rollback()
    body = (
        await session.execute(
            text(
                "SELECT payload->'body'->>'ar' FROM notify.outbox WHERE channel = 'push' "
                "AND payload->'data'->>'org_id' = :o AND payload->'data'->>'state' = 'offline'"
            ),
            {"o": org_id},
        )
    ).scalar()
    assert body is None or ("مسؤوليتها" in body and "شريك" in body)
    view = await overview(client, admin, org_id)
    assert view["cameras"][0]["bridge_offline"] == "silent"
    # The bridge answers again: told once more; then the computer is shut down: told at once.
    assert await signed("/heartbeat", "heartbeat") == 204
    assert await told() == [("offline", "silent"), ("online", None)]
    assert (await overview(client, admin, org_id))["cameras"][0]["bridge_offline"] is None
    assert await signed("/stopping", "stopping") == 204
    assert await told() == [("offline", "silent"), ("online", None), ("offline", "stopped")]
    assert (await overview(client, admin, org_id))["cameras"][0]["bridge_offline"] == "stopped"
    assert await signed("/stopping", "heartbeat") == 401  # signed for another word
    # The room hears nothing of it: no notice to any staff member.
    await session.rollback()
    staff_notes = (
        await session.execute(
            text("SELECT count(*) FROM notify.outbox WHERE channel = 'staff_push' AND payload::text LIKE :c"),
            {"c": f"%{cam}%"},
        )
    ).scalar()
    assert staff_notes == 0
