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


async def test_accounts_manager_keeps_its_body_list(
    client: httpx.AsyncClient,
    staff: Staff,
    directory: FakeDirectory,  # noqa: F811
    no_crisis: None,  # noqa: F811
) -> None:
    """Phase 3c (0152): the system administrator names a body's accounts manager, proposed by its head, with a cap;
    the manager submits and keeps its own body's members only, and the administrator still decides every account."""
    body_id = await new_body("[SIM] الحماية المدنية البحرية")
    other_id = await new_body("[SIM] الديوانة")
    accounts = f"{LIAISON}/bodies/{body_id}/accounts"
    manage = f"{LIAISON}/bodies/{body_id}/accounts-manager"
    tag = uuid.uuid4().hex[:6]
    inside = {"mode": "inside", "reason": "تفعيل الجهة داخل المنظومة"}
    for b in (body_id, other_id):
        assert (await client.put(f"{LIAISON}/bodies/{b}/mode", json=inside, headers=admin(staff))).status_code == 200

    async def accepted(target: str, name: str, username: str) -> tuple[str, str]:
        row = (await client.post(target, json={"full_name": name, "username": username}, headers=central(staff))).json()
        r = await client.post(f"{LIAISON}/body-accounts/{row['id']}/approve", headers=admin(staff))
        assert r.status_code == 200, r.text
        (sub,) = [a for a, acc in directory.accounts.items() if acc.username == username]
        return row["id"], sub

    head_id, head_sub = await accepted(accounts, "مدير الحسابات", f"head.{tag}")
    plain_id, plain_sub = await accepted(accounts, "عضو عادي", f"plain.{tag}")
    await accepted(f"{LIAISON}/bodies/{other_id}/accounts", "عضو جهة أخرى", f"far.{tag}")
    boss = member(staff, head_sub)

    # Not a manager yet: the window refuses the list.
    r = await client.get(f"{BODY}/members", headers=boss)
    assert (r.status_code, r.json()["detail"]) == (403, "not_accounts_manager")

    # The system administrator alone names the manager, with the cap and who proposed it.
    name = {"account_id": head_id, "cap": 3, "proposed_by": "رئيس الجهة"}
    assert (await client.put(manage, json=name, headers=central(staff))).status_code == 403
    r = await client.put(manage, json={**name, "cap": 1}, headers=admin(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "cap_below_used")
    r = await client.put(manage, json=name, headers=admin(staff))
    assert r.status_code == 200, r.text
    assert (r.json()["cap"], r.json()["used"]) == (3, 2)
    assert [a["manager"] for a in r.json()["items"] if a["id"] == head_id] == [True]
    me = (await client.get(f"{BODY}/me", headers=boss)).json()
    assert me["accounts_manager"] is True
    assert (await client.get(f"{BODY}/me", headers=member(staff, plain_sub))).json()["accounts_manager"] is False
    r = await client.get(f"{BODY}/members", headers=member(staff, plain_sub))
    assert (r.status_code, r.json()["detail"]) == (403, "not_accounts_manager")

    # The room no longer enters this body's list.
    r = await client.post(accounts, json={"full_name": "طلب القاعة", "username": f"room.{tag}"}, headers=central(staff))
    assert (r.status_code, r.json()["detail"]) == (409, "body_has_manager")

    # The manager submits a member; it waits for the administrator, and the cap holds.
    r = await client.post(f"{BODY}/members", json={"full_name": "عضو جديد", "username": f"new.{tag}"}, headers=boss)
    assert r.status_code == 201, r.text
    new = r.json()
    assert (new["status"], new["requested_via"]) == ("pending", "manager")
    r = await client.post(f"{BODY}/members", json={"full_name": "عضو زائد", "username": f"more.{tag}"}, headers=boss)
    assert (r.status_code, r.json()["detail"]) == (409, "accounts_cap_reached")
    queue = (await client.get(f"{LIAISON}/body-accounts", params={"q": f"new.{tag}"}, headers=admin(staff))).json()
    assert [a["id"] for a in queue] == [new["id"]]

    # Corrections: the username while waiting only; another body's member is out of reach.
    r = await client.patch(
        f"{BODY}/members/{new['id']}", json={"username": f"renamed.{tag}", "phone": "71 000 000"}, headers=boss
    )
    assert r.status_code == 200 and r.json()["username"] == f"renamed.{tag}"
    r = await client.patch(f"{BODY}/members/{plain_id}", json={"username": f"x.{tag}"}, headers=boss)
    assert (r.status_code, r.json()["detail"]) == (409, "username_fixed")
    r = await client.patch(f"{BODY}/members/{plain_id}", json={"title": "ضابط اتصال"}, headers=boss)
    assert r.status_code == 200 and r.json()["title"] == "ضابط اتصال"
    listed = (await client.get(f"{BODY}/members", headers=boss)).json()
    assert {a["body_id"] for a in listed["items"]} == {body_id} and listed["used"] == 3
    theirs = (await client.get(f"{LIAISON}/bodies/{other_id}/accounts", headers=central(staff))).json()[0]["id"]
    for call in (
        client.patch(f"{BODY}/members/{theirs}", json={"title": "x"}, headers=boss),
        client.post(f"{BODY}/members/{theirs}/archive", json={"reason": "ليس من جهتنا"}, headers=boss),
    ):
        assert (await call).status_code == 404

    # Off the list, never deleted: a waiting request withdrawn, an active member suspended; not the manager itself.
    r = await client.post(f"{BODY}/members/{head_id}/archive", json={"reason": "مغادرة الجهة"}, headers=boss)
    assert (r.status_code, r.json()["detail"]) == (409, "own_account")
    r = await client.post(f"{BODY}/members/{new['id']}/archive", json={"reason": "خطأ في الاسم"}, headers=boss)
    assert r.status_code == 200 and r.json()["status"] == "refused"
    r = await client.post(f"{BODY}/members/{plain_id}/archive", json={"reason": "مغادرة الجهة"}, headers=boss)
    assert r.status_code == 200 and r.json()["status"] == "suspended"
    assert directory.accounts[plain_sub].enabled is False
    r = await client.patch(f"{BODY}/members/{plain_id}", json={"title": "y"}, headers=boss)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    for fmt in ("csv", "xlsx", "pdf"):
        exported = await client.get(f"{BODY}/members/export", params={"format": fmt}, headers=boss)
        assert exported.status_code == 200, (fmt, exported.text)

    # Withdrawn, the room enters the list again; the cap stays on the body.
    r = await client.delete(manage, headers=admin(staff))
    assert r.status_code == 200 and r.json()["cap"] == 3
    assert (await client.get(f"{BODY}/members", headers=boss)).status_code == 403
    r = await client.post(accounts, json={"full_name": "طلب القاعة", "username": f"room.{tag}"}, headers=central(staff))
    assert r.status_code == 201, r.text
    body = (await client.get(f"{LIAISON}/bodies/{body_id}", headers=central(staff))).json()
    assert body["accounts_cap"] == 3
