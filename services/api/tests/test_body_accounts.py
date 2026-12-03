"""Crisis management, phase 3 (0150): the accounts of a partner body inside the platform.

The room enters the list the body's manager sent; the system administrator alone accepts it, and only while the body
is inside: a staff account of the role partner_body with a temporary password (shown once) and the authenticator-app
code at the first sign-in. The member reads its own body's directives and records their receipt itself, and reaches
nothing else. A body brought back to "contacted" suspends its accounts at once; nothing is deleted."""

import uuid

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from tests.test_accounts import FakeDirectory, directory  # noqa: F401 - the fixture
from tests.test_crisis import URL, Staff, governor, open_regional, room
from tests.test_crisis_board import _directive, activate, committee, new_body, no_crisis  # noqa: F401

LIAISON = "/api/v1/staff/liaison"
BODY = "/api/v1/staff/body"


def admin(staff: Staff) -> dict[str, str]:
    return staff(["sysadmin"], gouvernorat=None, name="مدير النظام")


def central(staff: Staff) -> dict[str, str]:
    """The central room keeps the national bodies (a regional room keeps those of its gouvernorat)."""
    return staff(["ops_manager"], gouvernorat=None, name="القاعة المركزية")


def member(staff: Staff, account_id: str) -> dict[str, str]:
    return staff(["partner_body"], gouvernorat=None, sub=account_id, name="عضو الجهة")


async def test_body_accounts_from_request_to_suspension(
    client: httpx.AsyncClient,
    staff: Staff,
    session: AsyncSession,
    directory: FakeDirectory,  # noqa: F811
    no_crisis: None,  # noqa: F811
) -> None:
    body_id = await new_body("[SIM] الحرس البحري")
    other_id = await new_body("[SIM] الصحة")
    accounts = f"{LIAISON}/bodies/{body_id}/accounts"
    tag = uuid.uuid4().hex[:6]
    sami, other = f"sami.guard.{tag}", f"x.other.{tag}"
    ask = {
        "full_name": "سامي الحرس",
        "username": f"Sami.Guard.{tag}",
        "phone": "+216 70 000 000",
        "sub_unit": "الحرس البحري",
    }

    # A regional room does not keep a national body.
    r = await client.post(accounts, json=ask, headers=room(staff))
    assert (r.status_code, r.json()["detail"]) == (403, "not_owner")

    # The room enters the list; the system administrator alone decides.
    r = await client.post(accounts, json=ask, headers=central(staff))
    assert r.status_code == 201, r.text
    row = r.json()
    assert row["status"] == "pending" and row["username"] == sami
    again = await client.post(accounts, json=ask, headers=central(staff))
    assert (again.status_code, again.json()["detail"]) == (409, "username_taken")
    approve = f"{LIAISON}/body-accounts/{row['id']}/approve"
    assert (await client.post(approve, headers=central(staff))).status_code == 403

    # Not while the body is only contacted.
    r = await client.post(approve, headers=admin(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "body_not_inside")
    mode = f"{LIAISON}/bodies/{body_id}/mode"
    inside = {"mode": "inside", "reason": "تفعيل الجهة داخل المنظومة"}
    assert (await client.put(mode, json=inside, headers=admin(staff))).status_code == 200

    r = await client.post(approve, headers=admin(staff))
    assert r.status_code == 200, r.text
    approved = r.json()
    password = approved["temporary_password"]
    assert approved["account"]["status"] == "active" and len(password) == 12
    (account_id,) = [a for a, acc in directory.accounts.items() if acc.username == sami]
    assert directory.accounts[account_id].roles == {"partner_body"}
    assert directory.required_actions[account_id] == ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]
    assert directory.passwords[account_id] == password
    listed = (await client.get(accounts, headers=central(staff))).json()
    assert [a["status"] for a in listed] == ["active"] and "temporary_password" not in listed[0]

    # A refusal needs its reason; the queue and its three exports.
    refused = (
        await client.post(accounts, json={**ask, "username": other, "full_name": "آخر"}, headers=central(staff))
    ).json()
    refuse = f"{LIAISON}/body-accounts/{refused['id']}/refuse"
    assert (await client.post(refuse, json={"reason": "x"}, headers=admin(staff))).status_code == 422
    r = await client.post(refuse, json={"reason": "ليس من أعضاء الجهة"}, headers=admin(staff))
    assert r.status_code == 200 and r.json()["status"] == "refused"
    queue = (await client.get(f"{LIAISON}/body-accounts", params={"q": sami}, headers=admin(staff))).json()
    assert [a["id"] for a in queue] == [row["id"]]
    for fmt in ("csv", "xlsx", "pdf"):
        exported = await client.get(f"{LIAISON}/body-accounts/export", params={"format": fmt}, headers=admin(staff))
        assert exported.status_code == 200, (fmt, exported.text)

    # The member's window: its own body's directives only, and its receipt recorded by itself.
    axis = await open_regional(client, staff)
    await activate(session)
    issue = f"{URL}/axes/{axis['id']}/directives"
    own = (
        await client.post(
            issue, json=_directive(bodies_audience="listed", targets=[{"body_id": body_id}]), headers=committee(staff)
        )
    ).json()
    general = (
        await client.post(issue, json=_directive(kind="recommendation", bodies_audience="all"), headers=governor(staff))
    ).json()
    theirs = (
        await client.post(
            issue, json=_directive(bodies_audience="listed", targets=[{"body_id": other_id}]), headers=committee(staff)
        )
    ).json()
    rooms_only = (await client.post(issue, json=_directive(), headers=governor(staff))).json()

    me = await client.get(f"{BODY}/me", headers=member(staff, account_id))
    assert me.status_code == 200, me.text
    assert me.json()["body_id"] == body_id and me.json()["sub_unit"] == "الحرس البحري"
    seen = {
        d["id"] for d in (await client.get(f"{BODY}/directives", headers=member(staff, account_id))).json()["items"]
    }
    assert {own["id"], general["id"]} <= seen and not {theirs["id"], rooms_only["id"]} & seen
    r = await client.post(
        f"{BODY}/directives/{own['id']}/status",
        json={"status": "received", "channel": "phone"},
        headers=member(staff, account_id),
    )
    assert r.status_code == 200, r.text
    assert [(t["body_id"], t["status"], t["channel"]) for t in r.json()["targets"]] == [(body_id, "received", "system")]
    r = await client.post(
        f"{BODY}/directives/{theirs['id']}/status", json={"status": "received"}, headers=member(staff, account_id)
    )
    assert r.status_code == 404

    # Nothing else: the contact system, the crisis axes, another body's.
    for path in (f"{LIAISON}/bodies", f"{URL}/axes", f"{URL}/bodies/{other_id}/directives"):
        r = await client.get(path, headers=member(staff, account_id))
        assert (r.status_code, r.json()["detail"]) == (403, "partner_body_only"), path
    stranger = await client.get(f"{BODY}/me", headers=member(staff, "not-a-member"))
    assert (stranger.status_code, stranger.json()["detail"]) == (403, "body_account_inactive")

    # Back to "contacted": every account of the body suspended at once, kept, and refused at the next call.
    back = await client.put(mode, json={"mode": "contacted", "reason": "العودة إلى الهاتف"}, headers=admin(staff))
    assert back.status_code == 200, back.text
    assert directory.accounts[account_id].enabled is False
    after = (await client.get(accounts, headers=central(staff))).json()
    assert {(a["username"], a["status"], a["reason"]) for a in after} == {
        (sami, "suspended", "إعادة الجهة إلى «جهة اتصال»"),
        (other, "refused", "ليس من أعضاء الجهة"),
    }
    gone = await client.get(f"{BODY}/me", headers=member(staff, account_id))
    assert gone.status_code in (401, 403)

    # Activated again one by one by the administrator, once the body is inside again.
    reactivate = f"{LIAISON}/body-accounts/{row['id']}/reactivate"
    r = await client.post(reactivate, headers=admin(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "body_not_inside")
    assert (await client.put(mode, json=inside, headers=admin(staff))).status_code == 200
    r = await client.post(reactivate, headers=admin(staff))
    assert r.status_code == 200 and r.json()["status"] == "active"
    assert directory.accounts[account_id].enabled is True
    suspend = f"{LIAISON}/body-accounts/{row['id']}/suspend"
    r = await client.post(suspend, json={"reason": "غادر الجهة"}, headers=admin(staff))
    assert r.status_code == 200 and r.json()["status"] == "suspended"
