"""One register of the directives from above (self-audit on duplication, item 3, 2026-12-04): the committee page's
directives, the crisis axes' directives and the instructions a room writes down are read together; an instruction
written down from a directive of the register is that directive (shown once, with its recordings), and one written
down alone is a directive of its own."""

import secrets

import httpx

from tests.test_crew import new_incident
from tests.test_crisis_command import Staff, _instruction
from tests.test_operations import random_place

URL = "/api/v1/staff"
REGISTER = f"{URL}/directives/register"


async def test_one_register(client: httpx.AsyncClient, staff: Staff) -> None:
    central = staff(["central_committee"], gouvernorat=None)
    words = f"غلق الطريق المحاذي للوادي {secrets.token_hex(3)}"
    room = staff(["operator"], 61)
    chief = staff(["ops_manager"], 61)
    r = await client.post(
        f"{URL}/directives",
        json={"title": "سجل موحد", "body": words, "gouvernorat_codes": [61]},
        headers=central,
    )
    assert r.status_code == 201, r.text
    directive = r.json()
    assert directive["axis_id"] is None

    incident, _ = await new_incident(client, staff, random_place())
    # The room writes it down from the call: the same directive, not a second one.
    r = await client.post(
        f"{URL}/incidents/{incident}/instructions",
        json=_instruction(committee_directive_id=directive["id"], body=words),
        headers=room,
    )
    assert r.status_code == 201, r.text
    assert r.json()["committee_directive_id"] == directive["id"]
    # A call with nothing behind it is a directive of the register of its own.
    alone = await client.post(
        f"{URL}/incidents/{incident}/instructions",
        json=_instruction(body=f"تعليمة هاتفية منفردة {words}"),
        headers=room,
    )
    assert alone.status_code == 201, alone.text
    # Naming two directives at once, or one that does not exist, is refused.
    bad = _instruction(committee_directive_id=directive["id"], directive_id=directive["id"])
    assert (await client.post(f"{URL}/incidents/{incident}/instructions", json=bad, headers=room)).status_code == 422

    rows = (await client.get(REGISTER, headers=chief)).json()
    mine = [e for e in rows if e["id"] in (directive["id"], alone.json()["id"])]
    by_source = {e["source"]: e for e in mine}
    assert set(by_source) == {"committee", "recorded"}
    assert by_source["committee"]["recordings"] == 1 and by_source["committee"]["status"] == "issued"
    assert by_source["committee"]["progress"] == "0/1"
    assert by_source["recorded"]["recorded_from"] == "regional_committee"
    assert sum(1 for e in rows if e["body"] == words) == 1

    # Acknowledged by the gouvernorat: received, still standing; archived alone: no longer standing.
    sfax = staff(["local_committee"], gouvernorat=61)
    assert (await client.post(f"{URL}/directives/{directive['id']}/ack", json={}, headers=sfax)).status_code == 200
    r = await client.post(f"{URL}/instructions/{alone.json()['id']}/archive", json={"reason": "نُفّذت"}, headers=room)
    assert r.status_code == 200, r.text
    rows = (await client.get(REGISTER, params={"q": words}, headers=chief)).json()
    assert [(e["id"], e["status"]) for e in rows if e["id"] == directive["id"]] == [(directive["id"], "received")]
    standing = [e["id"] for e in (await client.get(REGISTER, headers=chief)).json()]
    assert alone.json()["id"] not in standing
    every = [e["id"] for e in (await client.get(REGISTER, params={"state": "all"}, headers=chief)).json()]
    assert alone.json()["id"] in every

    # Exported in the three formats; not for an operator.
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{REGISTER}/export", params={"format": fmt}, headers=chief)
        assert r.status_code == 200, r.text
    assert (await client.get(REGISTER, headers=room)).status_code == 403
