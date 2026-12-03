"""Crisis management, phase 3b (0151): a new directive rings the phones of the partner body members it reaches.

The member's window registers its phone's token; a directive for all the bodies rings every active member of a body
inside the platform, a listed directive rings its bodies only, and a sub-unit named on a body rings that sub-unit and
the members who hold none. The push carries the directive id only; a suspended member and a rooms-only directive ring
nothing, and a phone that changes hands rings for its newer member."""

import uuid

import httpx
from sqlalchemy import select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.modules.liaison.body_push import reaches
from app.modules.notify.models import Outbox
from tests.test_crisis import URL, Staff, governor, open_regional
from tests.test_crisis_board import _directive, activate, committee, new_body, no_crisis  # noqa: F401

BODY = "/api/v1/staff/body"


async def _inside(body_id: str) -> None:
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(text("UPDATE liaison.body SET mode = 'inside' WHERE id = :b"), {"b": body_id})


async def _member(body_id: str, sub_unit: str | None, status: str = "active") -> str:
    account_id = f"acc-{uuid.uuid4().hex[:12]}"
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text(
                "INSERT INTO liaison.body_account (body_id, full_name, username, sub_unit, status, account_id, "
                "requested_by, decided_at) VALUES (:b, '[SIM] عضو', :u, :s, :st, :a, 'test', now())"
            ),
            {"b": body_id, "u": f"m.{uuid.uuid4().hex[:10]}", "s": sub_unit, "st": status, "a": account_id},
        )
    return account_id


def _as(staff: Staff, account_id: str) -> dict[str, str]:
    return staff(["partner_body"], gouvernorat=None, sub=account_id, name="عضو الجهة")


async def _rung(session: AsyncSession, directive_id: str) -> dict[str, dict[str, object]]:
    rows = await session.scalars(
        select(Outbox).where(
            Outbox.channel == "staff_push",
            Outbox.payload["type"].astext == "body_directive",
            Outbox.payload["data"]["directive_id"].astext == directive_id,
        )
    )
    return {r.address: r.payload for r in rows}


def test_sub_unit_reach() -> None:
    assert reaches(None, "الحرس البحري") and reaches("الحرس البحري", None)
    assert reaches(" الحرس  البحري ", "الحرس البحري")
    assert not reaches("الحرس البحري", "الحرس الجوي")


async def test_new_directive_rings_the_members_it_reaches(
    client: httpx.AsyncClient,
    staff: Staff,
    session: AsyncSession,
    no_crisis: None,  # noqa: F811
) -> None:
    guard, health = await new_body("[SIM] الحرس"), await new_body("[SIM] الصحة")
    await _inside(guard)
    await _inside(health)
    sea, air, whole = (
        await _member(guard, "البحري"),
        await _member(guard, "الجوي"),
        await _member(guard, None),
    )
    doctor = await _member(health, None)
    away = await _member(guard, None, status="suspended")
    tokens = {a: f"tok-{a}-{uuid.uuid4().hex}" for a in (sea, air, whole, doctor)}
    for account, token in tokens.items():
        r = await client.put(f"{BODY}/device", json={"push_token": token}, headers=_as(staff, account))
        assert r.status_code == 204, r.text
    # A suspended member registers nothing.
    r = await client.put(f"{BODY}/device", json={"push_token": f"tok-{uuid.uuid4().hex}"}, headers=_as(staff, away))
    assert (r.status_code, r.json()["detail"]) == (403, "body_account_inactive")
    # A crew member's token reaches nothing here.
    r = await client.put(f"{BODY}/device", json={"push_token": "x" * 20}, headers=staff(["team_leader"]))
    assert r.status_code == 403

    axis = await open_regional(client, staff)
    await activate(session)
    issue = f"{URL}/axes/{axis['id']}/directives"

    # Listed, with a sub-unit: that sub-unit and the members of the whole body; never the other body.
    listed = (
        await client.post(
            issue,
            json=_directive(bodies_audience="listed", targets=[{"body_id": guard, "sub_unit": "البحري"}]),
            headers=committee(staff),
        )
    ).json()
    rung = await _rung(session, listed["id"])
    assert set(rung) == {tokens[sea], tokens[whole]}
    push = rung[tokens[sea]]
    assert push["data"] == {"directive_id": listed["id"], "redacted": "1"}
    assert "إخلاء" not in str(push)  # the text of the directive never travels in the push

    # For all the bodies: every active member inside.
    general = (
        await client.post(issue, json=_directive(kind="recommendation", bodies_audience="all"), headers=governor(staff))
    ).json()
    assert set(await _rung(session, general["id"])) >= set(tokens.values())

    # Rooms only: nobody's phone.
    rooms = (await client.post(issue, json=_directive(), headers=governor(staff))).json()
    assert await _rung(session, rooms["id"]) == {}

    # The phone changes hands: the newer member takes it; a forgotten phone rings no more.
    r = await client.put(f"{BODY}/device", json={"push_token": tokens[air]}, headers=_as(staff, doctor))
    assert r.status_code == 204
    r = await client.request(
        "DELETE", f"{BODY}/device", json={"push_token": tokens[doctor]}, headers=_as(staff, doctor)
    )
    assert r.status_code == 204
    again = (
        await client.post(
            issue,
            json=_directive(bodies_audience="listed", targets=[{"body_id": health}]),
            headers=committee(staff),
        )
    ).json()
    assert set(await _rung(session, again["id"])) == {tokens[air]}

    # The system administrator holds the idea: hidden from one member, that phone is not rung (and registers
    # nothing); stopped for everyone, no phone rings, and the window still lists the directive.
    admin = staff(["sysadmin"], gouvernorat=None)

    async def rule(target_kind: str, target: str) -> str:
        r = await client.post(
            "/api/v1/staff/features/rules",
            json={
                "feature_key": "partner_body_app.push",
                "effect": "hide",
                "target_kind": target_kind,
                "target": target,
                "reason": "[SIM] اختبار الإشعار",
            },
            headers=admin,
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]  # type: ignore[no-any-return]

    async def revoke(rule_id: str) -> None:
        r = await client.post(
            f"/api/v1/staff/features/rules/{rule_id}/revoke", json={"reason": "[SIM] نهاية"}, headers=admin
        )
        assert r.status_code == 200, r.text

    one = await rule("user", sea)
    r = await client.put(f"{BODY}/device", json={"push_token": tokens[sea]}, headers=_as(staff, sea))
    assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
    assert (
        "partner_body_app.push" in (await client.get(f"{BODY}/me", headers=_as(staff, sea))).json()["hidden_features"]
    )
    hidden = (
        await client.post(
            issue, json=_directive(bodies_audience="listed", targets=[{"body_id": guard}]), headers=committee(staff)
        )
    ).json()
    # (the phone of «الجوي» went to the health body above.)
    assert set(await _rung(session, hidden["id"])) == {tokens[whole]}
    await revoke(one)
    everyone = await rule("everyone", "*")
    stopped = (
        await client.post(
            issue, json=_directive(bodies_audience="listed", targets=[{"body_id": guard}]), headers=committee(staff)
        )
    ).json()
    assert await _rung(session, stopped["id"]) == {}
    listed_ids = {d["id"] for d in (await client.get(f"{BODY}/directives", headers=_as(staff, whole))).json()["items"]}
    assert stopped["id"] in listed_ids
    await revoke(everyone)
