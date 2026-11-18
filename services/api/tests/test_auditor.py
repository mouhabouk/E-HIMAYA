"""The auditor's window, AU1 (Yamen 2026-11-17, additions/38-auditor): dormant until the system administrator grants
it, read-only, scoped to the auditor's gouvernorat, every read in the audit log; the notes and recommendations reach
their recipients in «المراسلات» and the first opening of each recipient is the receipt the auditor sees."""

import uuid
from collections.abc import Iterator

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Realm
from app.modules.access import keycloak
from tests.scopehelpers import Staff
from tests.test_accounts import FakeDirectory
from tests.test_features import revoke, rule

URL = "/api/v1/staff/auditor"
INBOX = "/api/v1/staff/auditor-notes"
SFAX, GABES = 61, 81


@pytest.fixture
def directory() -> Iterator[FakeDirectory]:
    fake = FakeDirectory()
    keycloak.set_directory(fake)
    yield fake
    keycloak.set_directory(None)


class Granted:
    """The window and its «send a note» button granted to the role «auditor» (a page grant opens its reads only)."""

    def __init__(self, ids: list[str]) -> None:
        self.ids = ids


async def grant_role(client: httpx.AsyncClient, staff: Staff) -> Granted:
    ids = []
    for key in ("auditor", "auditor.notes_send"):
        r = await rule(client, staff, feature_key=key, effect="grant", target_kind="role", target="auditor")
        assert r.status_code == 201, r.text
        ids.append(r.json()["id"])
    return Granted(ids)


async def revoke_all(client: httpx.AsyncClient, staff: Staff, granted: Granted) -> None:
    for rule_id in granted.ids:
        await revoke(client, staff, rule_id)


async def test_dormant_until_granted_then_read_only(client: httpx.AsyncClient, staff: Staff) -> None:
    auditor = staff(["auditor"], gouvernorat=None, sub=f"aud-{uuid.uuid4()}")
    # Dormant: even the role «auditor» holds nothing until the administrator grants the window.
    r = await client.get(f"{URL}/changes", headers=auditor)
    assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
    # Nobody else reaches it by role.
    assert (await client.get(f"{URL}/changes", headers=staff(["ops_manager"], gouvernorat=None))).status_code == 403
    rule_id = await grant_role(client, staff)
    try:
        for path in ("/summary", "/changes", "/permissions", "/readiness", "/log", "/notes"):
            r = await client.get(URL + path, headers=auditor)
            assert r.status_code == 200, (path, r.text)
        # A tab hidden for the auditors closes alone; the others stay open.
        hidden = await rule(
            client, staff, feature_key="auditor.log", effect="hide", target_kind="role", target="auditor"
        )
        assert (await client.get(f"{URL}/log", headers=auditor)).json()["detail"] == "feature_hidden"
        assert (await client.get(f"{URL}/changes", headers=auditor)).status_code == 200
        await revoke(client, staff, hidden.json()["id"])
    finally:
        await revoke_all(client, staff, rule_id)
    assert (await client.get(f"{URL}/changes", headers=auditor)).status_code == 403


async def test_a_grant_to_one_account_lends_the_auditor_role_there_only(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    sub = f"ops-{uuid.uuid4()}"
    manager = staff(["ops_manager"], gouvernorat=SFAX, sub=sub)
    r = await rule(client, staff, feature_key="auditor", effect="grant", target_kind="user", target=sub)
    assert r.status_code == 201, r.text
    try:
        assert (await client.get(f"{URL}/readiness", headers=manager)).status_code == 200
        # The grant opens the reads of the page, not its buttons.
        r = await client.post(
            f"{URL}/notes", json={"subject": "ملاحظة", "body": "نص", "recipients": ["x"]}, headers=manager
        )
        assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
        # A technical account never receives it (the fixed ceiling).
        admin_sub = f"sys-{uuid.uuid4()}"
        r = await rule(client, staff, feature_key="auditor", effect="grant", target_kind="user", target=admin_sub)
        assert r.status_code == 201
        sysadmin = staff(["sysadmin"], gouvernorat=None, sub=admin_sub)
        assert (await client.get(f"{URL}/changes", headers=sysadmin)).status_code == 403
        await revoke(client, staff, r.json()["id"])
    finally:
        rows = (await client.get("/api/v1/staff/features/rules", headers=staff(["sysadmin"], gouvernorat=None))).json()
        for row in rows:
            if row["target"] == sub:
                await revoke(client, staff, row["id"])


async def test_changes_are_the_journal_scoped_and_every_read_is_logged(
    client: httpx.AsyncClient, staff: Staff, directory: FakeDirectory, session: AsyncSession
) -> None:
    sfax_sub = f"aud-{uuid.uuid4()}"
    national = staff(["auditor"], gouvernorat=None, sub=f"aud-{uuid.uuid4()}")
    regional = staff(["auditor"], gouvernorat=SFAX, sub=sfax_sub)
    gabes = directory.add("gabes.room", GABES, {"ops_manager"}, account_id=f"gab-{uuid.uuid4()}")
    rule_id = await grant_role(client, staff)
    try:
        # A change of a journaled table (here a note's receipt, in Gabes) is in the window like in «سجل التغييرات».
        body = {"subject": "متابعة", "body": "نص", "recipients": [gabes]}
        assert (await client.post(f"{URL}/notes", json=body, headers=national)).status_code == 201
        params = {"table": "auditor_note_recipient", "row": gabes}
        r = await client.get(f"{URL}/changes", params=params, headers=national)
        assert [(c["op"], c["gouvernorat_code"]) for c in r.json()["items"]] == [("I", GABES)]
        # A regional auditor reads their gouvernorat only.
        r = await client.get(f"{URL}/changes", params=params, headers=regional)
        assert r.json()["items"] == []
        r = await client.get(f"{URL}/export", params={"table": "auditor_note_recipient"}, headers=national)
        assert r.status_code == 200 and gabes in r.text and r.headers["content-type"].startswith("text/csv")
        # Nothing to write: the window has no other write than the notes.
        assert (await client.delete(f"{URL}/changes", headers=national)).status_code in (403, 405)
        security = staff(["security_admin"], gouvernorat=None)
        log = (
            await client.get(
                "/api/v1/admin/audit", params={"actor": f"{Realm.STAFF.value}:{sfax_sub}"}, headers=security
            )
        ).json()
        assert [e["action"] for e in log] == ["auditor.changes"]
    finally:
        await revoke_all(client, staff, rule_id)


async def test_notes_reach_their_recipients_and_record_who_opened_them(
    client: httpx.AsyncClient, staff: Staff, directory: FakeDirectory, session: AsyncSession
) -> None:
    head = directory.add("head.room", SFAX, {"ops_manager"}, account_id=f"head-{uuid.uuid4()}")
    deputy = directory.add("deputy.room", SFAX, {"ops_manager"}, account_id=f"dep-{uuid.uuid4()}")
    gabes = directory.add("gabes.room", GABES, {"ops_manager"}, account_id=f"gab-{uuid.uuid4()}")
    off = directory.add("old.account", SFAX, {"operator"}, account_id=f"off-{uuid.uuid4()}")
    directory.accounts[off].enabled = False
    national = staff(["auditor"], gouvernorat=None, sub=f"aud-{uuid.uuid4()}")
    regional = staff(["auditor"], gouvernorat=SFAX, sub=f"aud-{uuid.uuid4()}")
    rule_id = await grant_role(client, staff)
    try:
        body = {
            "kind": "recommendation",
            "subject": "حذف بالجملة في المخزون",
            "body": "نوصي بمراجعة عمليات الحذف قبل الجرد.",
            "recipients": [head, deputy],
        }
        r = await client.post(f"{URL}/notes", json=body, headers=national)
        assert r.status_code == 201, r.text
        note = r.json()
        assert (note["opened"], note["total"]) == (0, 2)
        # A disabled account, an account outside a regional auditor's gouvernorat: refused.
        r = await client.post(f"{URL}/notes", json={**body, "recipients": [off]}, headers=national)
        assert r.status_code == 422
        r = await client.post(f"{URL}/notes", json={**body, "recipients": [gabes]}, headers=regional)
        assert (r.status_code, r.json()["detail"]) == (403, "out_of_scope")

        # The head of the room sees it unopened, without its text, then opens it.
        head_h = staff(["ops_manager"], gouvernorat=SFAX, sub=head)
        inbox = (await client.get(INBOX, headers=head_h)).json()
        mine = next(i for i in inbox["items"] if i["id"] == note["id"])
        assert mine["opened_at"] is None and mine["body"] == "" and inbox["unopened"] >= 1
        opened = (await client.post(f"{INBOX}/{note['id']}/open", headers=head_h)).json()
        assert opened["body"] == body["body"] and opened["opened_at"]
        again = (await client.post(f"{INBOX}/{note['id']}/open", headers=head_h)).json()
        assert again["opened_at"] == opened["opened_at"]
        # Someone else cannot open it, nor learn it exists.
        other = staff(["ops_manager"], gouvernorat=SFAX, sub=gabes)
        assert (await client.post(f"{INBOX}/{note['id']}/open", headers=other)).status_code == 404

        # The auditor sees who opened it and when, and who has not.
        seen = (await client.get(f"{URL}/notes/{note['id']}", headers=national)).json()
        assert (seen["opened"], seen["total"]) == (1, 2)
        receipts = {x["account_id"]: x for x in seen["recipients"]}
        assert receipts[head]["opened_at"] == opened["opened_at"] and receipts[head]["opens"] == 2
        assert receipts[deputy]["opened_at"] is None
        unopened = (await client.get(f"{URL}/notes", params={"unopened": True}, headers=national)).json()
        assert note["id"] in {n["id"] for n in unopened["items"]}
        # A regional auditor of another scope does not read the national note.
        assert (await client.get(f"{URL}/notes/{note['id']}", headers=regional)).status_code == 404
        security = staff(["security_admin"], gouvernorat=None)
        log = (
            await client.get("/api/v1/admin/audit", params={"target": f"auditor_note:{note['id']}"}, headers=security)
        ).json()
        assert sorted(e["action"] for e in log) == ["auditor.note_opened", "auditor.note_sent"]
    finally:
        await revoke_all(client, staff, rule_id)


async def test_accounts_and_their_history_without_contact_details(
    client: httpx.AsyncClient, staff: Staff, directory: FakeDirectory
) -> None:
    sfax = directory.add("sfax.agent", SFAX, {"operator"})
    directory.add("gabes.agent", GABES, {"operator"})
    regional = staff(["auditor"], gouvernorat=SFAX, sub=f"aud-{uuid.uuid4()}")
    admin_h = staff(["security_admin"], gouvernorat=None)
    r = await client.patch(f"/api/v1/staff/accounts/{sfax}", json={"enabled": False}, headers=admin_h)
    assert r.status_code == 200, r.text
    rule_id = await grant_role(client, staff)
    try:
        page = (await client.get(f"{URL}/accounts", headers=regional)).json()
        names = {a["username"] for a in page["items"]}
        assert "sfax.agent" in names and "gabes.agent" not in names
        row = next(a for a in page["items"] if a["id"] == sfax)
        assert "email" not in row and row["enabled"] is False and row["last_change"] == "account.update"
        history = (await client.get(f"{URL}/accounts/{sfax}/history", headers=regional)).json()
        assert history["events"][0]["details"] == {"enabled": False}
        r = await client.get(f"{URL}/accounts", params={"gouvernorat": GABES}, headers=regional)
        assert r.status_code == 403
    finally:
        await revoke_all(client, staff, rule_id)
