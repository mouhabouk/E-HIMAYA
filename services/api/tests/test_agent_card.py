"""One card per agent (self-audit on duplication, item 1, 2026-12-04): the staff app's account points at the person's
card in the staff register. The account takes the card's name and phone, a change on either side reaches the other,
and an agent on leave in the personnel file is neither offered nor accepted on a crew."""

import uuid
from datetime import date, timedelta

import httpx
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.ops.models import FieldAgent
from tests.test_crew import Staff, write
from tests.test_field_agents import AGENTS, Agent
from tests.test_operations import make_resource
from tests.test_personnel import URL, _agent, _officer, _unit

SFAX = 61


async def test_account_joins_the_register_card(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX)
    card = await _agent(client, staff, unit)
    agent = Agent(client, staff, "driver")
    agent.matricule = card["matricule"]
    row = await agent.add()
    # Linked by the professional number: the register's name and phone, and its availability.
    assert row["agent_id"] == card["id"] and row["name"] == card["full_name"]
    assert row["phone"] == card["phone"] and row["availability"] == "on_duty"

    # The personnel department renames the agent: the account follows.
    r = await client.patch(
        f"{URL}/agents/{card['id']}",
        json={
            "version": card["version"],
            "matricule": card["matricule"],
            "full_name": "اسم جديد",
            "category": "intervention",
            "phone": "+21698765432",
        },
        headers=_officer(staff, SFAX),
    )
    assert r.status_code == 200, r.text
    listed = next(a for a in (await client.get(AGENTS, headers=agent.chief)).json() if a["id"] == row["id"])
    assert listed["name"] == "اسم جديد" and listed["phone"] == "+21698765432"

    # The room chief corrects the phone: the card takes it.
    r = await client.patch(f"{AGENTS}/{row['id']}", json={"phone": "+21697000111"}, headers=agent.chief)
    assert r.status_code == 200, r.text
    file = (await client.get(f"{URL}/agents/{card['id']}", headers=_officer(staff, SFAX))).json()["agent"]
    assert file["phone"] == "+21697000111"

    # A second live account for the same card is refused.
    r = await client.post(
        AGENTS,
        json={"matricule": "X" + card["matricule"], "name": "ثان", "function": "agent"},
        headers=agent.chief,
    )
    assert r.status_code == 201
    r = await client.patch(f"{AGENTS}/{r.json()['id']}", json={"agent_id": card["id"]}, headers=agent.chief)
    assert r.status_code == 409 and r.json()["detail"] == "card_taken"


async def test_new_card_with_the_account(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX)
    agent = Agent(client, staff, "agent")
    r = await client.post(
        AGENTS,
        json={"matricule": agent.matricule, "name": "عون جديد", "function": "agent", "unit_id": unit["id"]},
        headers=agent.chief,
    )
    assert r.status_code == 201, r.text
    card_id = r.json()["agent_id"]
    assert card_id
    file = (await client.get(f"{URL}/agents/{card_id}", headers=_officer(staff, SFAX))).json()["agent"]
    assert file["matricule"] == agent.matricule and file["full_name"] == "عون جديد"
    # Without a unit and outside the register, the account stays unlinked as before.
    plain = await Agent(client, staff, "agent").add()
    assert plain["agent_id"] is None and plain["availability"] is None


async def test_agent_on_leave_cannot_join_a_crew(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX)
    card = await _agent(client, staff, unit)
    crew = Agent(client, staff, "driver")
    crew.matricule = card["matricule"]
    await crew.ready()
    leader = await Agent(client, staff).ready()
    assert crew.row["id"] in [a["id"] for a in (await leader.get("/agents")).json()]

    today = date.today()
    r = await client.post(
        f"{URL}/absences",
        json={
            "agent_id": card["id"],
            "kind": "annual",
            "starts_on": (today - timedelta(days=1)).isoformat(),
            "ends_on": (today + timedelta(days=2)).isoformat(),
        },
        headers=_officer(staff, SFAX),
    )
    assert r.status_code == 201, r.text
    listed = next(a for a in (await client.get(AGENTS, headers=crew.chief)).json() if a["id"] == crew.row["id"])
    assert listed["availability"] == "absent"
    assert crew.row["id"] not in [a["id"] for a in (await leader.get("/agents")).json()]
    resource = await make_resource(client, staff)
    r = await leader.post("/shifts", write(resource_id=resource["id"], crew_size=2, crew_agent_ids=[crew.row["id"]]))
    assert r.status_code == 409 and r.json()["detail"] == "agent_unavailable"


async def test_register_import_reaches_the_account(
    client: httpx.AsyncClient, staff: Staff, session: AsyncSession
) -> None:
    """Audit 2026-12-05, item 3: the bulk import of the register renames the agent in the staff app too: the crews,
    the unit log, the securings and the shift exchange read the account's own name, not the card."""
    from tests.test_inventory import URL as INVENTORY
    from tests.test_inventory import _manager, _workbook

    unit = await _unit(client, staff, SFAX)
    card = await _agent(client, staff, unit)
    agent = Agent(client, staff, "driver")
    agent.matricule = card["matricule"]
    row = await agent.add()
    assert row["agent_id"] == card["id"]

    rows = [[card["matricule"], "اسم من الملف", None, unit["name_ar"], "في الخدمة", "+21690111222"]]
    r = await client.post(
        f"{INVENTORY}/imports",
        params={"file_name": "register.xlsx", "apply": "true", "reason": "تحيين السجل"},
        content=_workbook([], [], rows),
        headers=_manager(staff, SFAX),
    )
    assert r.status_code == 200 and r.json()["agents"]["changed"] == 1, r.text
    account = await session.get(FieldAgent, uuid.UUID(row["id"]), populate_existing=True)
    assert account is not None and account.name == "اسم من الملف" and account.phone == "+21690111222"
