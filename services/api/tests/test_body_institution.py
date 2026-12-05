"""Self-audit on duplication, item 9: a partner body of the contact system names the institution it is, and the
institution is the source of its place (address, position, phone)."""

import uuid

import httpx

from tests.test_liaison import SFAX, URL, Staff, _body, _tag
from tests.test_orgs import User, active_org, card, user  # noqa: F401  (fixture)


async def test_a_body_is_linked_to_its_institution(client: httpx.AsyncClient, staff: Staff, user: User) -> None:  # noqa: F811
    admin = user()
    name = f"Hôpital régional {_tag()}"
    org_id = await active_org(client, staff, admin, name=name, address="Route de l'aéroport km 1")
    room = staff(["operator"], SFAX)

    # Linked when made: the place comes from the institution, whatever the room typed.
    body = await _body(client, room, category="public", name=f"مستشفى {_tag()}", address="عنوان آخر", org_id=org_id)
    assert body["org_id"] == org_id and body["org_name"] == name
    card_now = (await client.get(f"/api/v1/orgs/{org_id}", headers=admin)).json()
    assert body["address"] == "Route de l'aéroport km 1" and body["public_phone"] == card_now["contact_phone"]

    # The institution changes its address and phone: the body follows.
    current = card_now
    moved = card(
        identifier=current["identifier"],
        name=name,
        address="Avenue Majida Boulila",
        contact_phone="0021674111111",
        version=current["version"],
    )
    r = await client.put(f"/api/v1/orgs/{org_id}", json=moved, headers=admin)
    assert r.status_code == 200, r.text
    again = (await client.get(f"{URL}/bodies/{body['id']}", headers=room)).json()
    assert again["address"] == "Avenue Majida Boulila" and again["public_phone"] == r.json()["contact_phone"]
    assert again["public_phone"] != body["public_phone"]

    # The room cannot write another place over the institution's; it may unlink the body.
    r = await client.patch(
        f"{URL}/bodies/{body['id']}", json={"address": "ailleurs", "version": again["version"]}, headers=room
    )
    assert r.status_code == 200 and r.json()["address"] == "Avenue Majida Boulila"
    r = await client.patch(
        f"{URL}/bodies/{body['id']}", json={"org_id": None, "version": r.json()["version"]}, headers=room
    )
    assert r.status_code == 200 and r.json()["org_id"] is None and r.json()["org_name"] is None

    # An unknown institution is refused.
    r = await client.patch(
        f"{URL}/bodies/{body['id']}", json={"org_id": str(uuid.uuid4()), "version": r.json()["version"]}, headers=room
    )
    assert r.status_code == 422 and r.json()["detail"] == "org_not_found"
