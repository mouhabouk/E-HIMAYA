"""One queue of the account requests (self-audit on duplication, item 8, Yamen 2026-12-05): the system administrator
reads every account waiting for a decision, sorted by type, each row opening the screen of its flow."""

import uuid
from collections.abc import Callable
from typing import Any

import httpx
import pytest

from tests.conftest import TokenFactory, bearer
from tests.test_orgs import active_org, register

Staff = Callable[..., dict[str, str]]
User = Callable[..., dict[str, str]]
QUEUE = "/api/v1/staff/admin-board/account-requests"


@pytest.fixture
def user(make_token: TokenFactory) -> User:
    def _user(**claims: Any) -> dict[str, str]:
        email = f"q{uuid.uuid4().hex[:10]}@example.tn"
        return bearer(
            make_token(roles=["citizen"], email=email, email_verified=True, name=f"User {email[:6]}", **claims)
        )

    return _user


async def test_one_queue_of_account_requests(client: httpx.AsyncClient, staff: Staff, user: User) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    tag = uuid.uuid4().hex[:6]
    pending = await register(client, user(), name=f"مؤسسة تنتظر {tag}")
    hospital = await active_org(client, staff, user(), kind="health", name=f"مستشفى {tag}")
    request = {"full_name": f"سنية {tag}", "phone": "+216 98 765 214", "title": "رئيسة قسم", "org_id": hospital}
    r = await client.post("/api/v1/hospital-accounts", json={**request, "source": "app"}, headers=user())
    assert r.status_code == 201, r.text

    r = await client.get(QUEUE, headers=admin)
    assert r.status_code == 200, r.text
    queue = r.json()
    rows = {(i["kind"], i["id"]): i for i in queue["items"]}
    institution = rows[("institution", pending["id"])]
    assert institution["link"] == f"/orgs/{pending['id']}" and tag in institution["name"]
    asked = next(i for i in queue["items"] if i["kind"] == "hospital" and tag in i["name"])
    assert asked["detail"] and tag in asked["detail"]
    # Sorted by type: every hospital request before every institution.
    kinds = [i["kind"] for i in queue["items"]]
    order = ["doctor", "volunteer", "hospital", "body_member", "institution"]
    assert kinds == sorted(kinds, key=order.index)
    counts = {c["kind"]: c["count"] for c in queue["counts"]}
    assert set(counts) == set(order) and counts["institution"] >= 1 and counts["hospital"] >= 1

    only = (await client.get(QUEUE, params={"kind": "institution", "q": tag}, headers=admin)).json()
    assert [i["id"] for i in only["items"]] == [pending["id"]]

    for fmt, mime in (("csv", "text/csv"), ("xlsx", "spreadsheetml"), ("pdf", "application/pdf")):
        r = await client.get(f"{QUEUE}/export", params={"format": fmt}, headers=admin)
        assert r.status_code == 200, r.text
        assert mime in r.headers["content-type"]

    # The system administrator's queue: a regional administrator or another role is refused.
    assert (await client.get(QUEUE, headers=staff(["sysadmin"], gouvernorat=61))).status_code == 403
    assert (await client.get(QUEUE, headers=staff(["ops_manager"], gouvernorat=None))).status_code == 403
