"""OS6 (docs/phase-os6/design-os6.md): the consumables on the vehicles and their expiry. The standard kit of a vehicle
type, the lots on a vehicle, the state of its kit, the mission record that takes from it by difference, the restock
request under the minimum, the leader who records and removes what is on board, and the system administrator who
reveals or withdraws every part (Yamen 2026-11-16)."""

import io
import secrets
from datetime import timedelta
from typing import Any

import httpx

from app.modules.inventory import kit, kit_service
from tests.test_crew import Leader, Staff, new_incident, write
from tests.test_fleet import SFAX, _unit
from tests.test_operations import random_place

URL = "/api/v1/staff/consumables"
INV = "/api/v1/staff/inventory"
TODAY = kit_service.today()  # Tunisia time, as the server counts days
LATER = (TODAY + timedelta(days=400)).isoformat()


def test_rules() -> None:
    std = kit.Standard("foam", 4, 6, essential=True)
    lots = [
        kit.LotView(1, "foam", 2, "A", TODAY + timedelta(days=10)),
        kit.LotView(2, "foam", 3, "B", TODAY + timedelta(days=900)),
        kit.LotView(3, "foam", 4, "C", TODAY - timedelta(days=1)),
    ]
    v = kit.item_view(std, lots, TODAY, 30)
    # The expired lot does not count; a lot within the window makes the item «expiring».
    assert (v.qty, v.expired, v.state) == (5, 4, "expiring")
    assert kit.item_view(std, lots[:1], TODAY, 30).state == "short"
    assert kit.kit_state([kit.item_view(std, lots[:1], TODAY, 30)]) == "essential_short"
    # 40 l in the record = two 20 l jerrycans; 30 l = two (an opened jerrycan is used).
    assert kit.to_kit_units({"foam_l": 40}, {"foam": ("foam_l", 20)}) == {"foam": 2}
    assert kit.to_kit_units({"foam_l": 30, "water_m3": 6}, {"foam": ("foam_l", 20)}) == {"foam": 2}
    taken, gap = kit.take(lots, "foam", 4, TODAY)
    assert [(t.lot_id, t.qty) for t in taken] == [(1, 2), (2, 2)] and gap == 0
    assert kit.take(lots, "foam", 9, TODAY)[1] == 4
    assert kit.restock_needs([kit.item_view(std, lots[:1], TODAY, 30)]) == {"foam": 4}


async def _engine(client: httpx.AsyncClient, staff: Staff) -> dict[str, Any]:
    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    r = await client.post(
        f"{INV}/vehicles",
        json={"unit_id": unit["id"], "category_key": "fire_engine", "label": f"FPT-{secrets.token_hex(3)}"},
        headers=staff(["maintenance_officer"], gouvernorat=SFAX),
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


async def _fill(client: httpx.AsyncClient, staff: Staff, vehicle_id: str) -> dict[str, Any]:
    store = staff(["maintenance_officer"], gouvernorat=SFAX)
    body: dict[str, Any] = {}
    for item, qty in (("foam", 6), ("powder_ext", 2), ("co2_ext", 1), ("ba_cylinder", 4), ("first_aid_bag", 1)):
        r = await client.post(
            f"{URL}/vehicles/{vehicle_id}/lots",
            json={"item_key": item, "qty": qty, "batch": f"B-{item}", "expires_on": LATER},
            headers=store,
        )
        assert r.status_code == 201, r.text
    r = await client.post(f"{URL}/vehicles/{vehicle_id}/lots", json={"item_key": "absorbent", "qty": 3}, headers=store)
    body = r.json()
    return body


async def test_the_kit_of_a_vehicle(client: httpx.AsyncClient, staff: Staff) -> None:
    engine = await _engine(client, staff)
    room = staff(["operator"], gouvernorat=SFAX)
    store = staff(["maintenance_officer"], gouvernorat=SFAX)
    items = (await client.get(f"{URL}/items", headers=room)).json()
    assert {"foam", "oxygen_bottle"} <= {i["key"] for i in items["items"]}
    fire = next(s for s in items["standards"] if s["category_key"] == "fire_engine")
    assert fire["simulated"] and {"item_key": "foam", "min_qty": 4, "full_qty": 6, "essential": True} in fire["rows"]
    assert items["warn_days"] == 30 and items["can_edit_standard"] is False

    # Empty: every item under its minimum, an essential one among them.
    out = (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).json()
    assert out["state"] == "essential_short" and out["can_manage"] is False
    # The room reads, the maintenance department (or whoever is granted it) records.
    lot = {"item_key": "foam", "qty": 6, "batch": "AF-1", "expires_on": LATER}
    assert (await client.post(f"{URL}/vehicles/{engine['id']}/lots", json=lot, headers=room)).status_code == 403
    # An item with an expiry needs its date; an item outside the type's standard is refused.
    r = await client.post(f"{URL}/vehicles/{engine['id']}/lots", json={"item_key": "foam", "qty": 1}, headers=store)
    assert r.json()["detail"] == "expiry_required"
    r = await client.post(
        f"{URL}/vehicles/{engine['id']}/lots", json={"item_key": "saline", "qty": 1, "expires_on": LATER}, headers=store
    )
    assert r.json()["detail"] == "kit_item_not_in_standard"
    out = await _fill(client, staff, engine["id"])
    assert out["state"] == "complete" and out["request"] is None and out["can_manage"] is True
    states = (await client.get(f"{URL}/vehicles", headers=room)).json()["items"]
    mine = next(s for s in states if s["vehicle_id"] == engine["id"])
    assert (mine["state"], mine["short"], mine["families"], mine["ready"]) == ("complete", 0, ["fire"], True)
    # Another gouvernorat neither reads nor writes it.
    tunis = staff(["maintenance_officer"], gouvernorat=11)
    assert (await client.get(f"{URL}/vehicles/{engine['id']}", headers=tunis)).status_code in (403, 404)

    # A lot that ends within the window shows on the vehicle and in the regional view.
    soon = (TODAY + timedelta(days=10)).isoformat()
    r = await client.post(
        f"{URL}/vehicles/{engine['id']}/lots",
        json={"item_key": "co2_ext", "qty": 1, "batch": "CX-9", "expires_on": soon},
        headers=store,
    )
    co2 = next(i for i in r.json()["items"] if i["item_key"] == "co2_ext")
    assert co2["state"] == "expiring" and co2["qty"] == 2
    view = (await client.get(f"{URL}/overview", headers=room)).json()
    assert any(e["batch"] == "CX-9" and e["days"] == 10 for e in view["expiring"])
    # Withdrawing a lot (with a reason) and correcting one keep their movement in the log.
    soon_lot = next(x for x in co2["lots"] if x["batch"] == "CX-9")
    r = await client.request("DELETE", f"{URL}/lots/{soon_lot['id']}", json={"reason": "تاريخ قريب"}, headers=store)
    assert r.status_code == 200, r.text
    assert next(i for i in r.json()["items"] if i["item_key"] == "co2_ext")["state"] == "ok"
    kinds = [e["kind"] for e in r.json()["events"]]
    assert "withdrawn" in kinds and "restocked" in kinds


async def test_the_mission_takes_from_the_vehicle(client: httpx.AsyncClient, staff: Staff) -> None:
    engine = await _engine(client, staff)
    await _fill(client, staff, engine["id"])
    leader = Leader(client, staff)
    await leader.register()
    assert (await leader.post("/shifts", write(resource_id=engine["id"], crew_size=4))).status_code == 201
    incident_id, _ = await new_incident(client, staff, random_place())
    operator = staff(["operator"])
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments", json={"resource_id": engine["id"]}, headers=operator
    )
    assert r.status_code in (200, 201), r.text
    path = f"/missions/{r.json()['id']}"
    await leader.post(f"{path}/ack", write())
    await leader.post(f"{path}/status", write(status="en_route"))
    await leader.post(f"{path}/status", write(status="on_scene"))

    # 50 l of foam = 3 jerrycans, 9 kg of powder = 1 extinguisher, the first aid bag beyond the record's fields.
    r = await leader.post(
        f"{path}/record",
        write(consumables={"foam_l": 50, "powder_kg": 9, "water_m3": 6}, kit_used={"first_aid_bag": 1}),
    )
    assert r.status_code == 200, r.text
    assert r.json()["kit_used"] == {"first_aid_bag": 1}
    room = staff(["operator"], gouvernorat=SFAX)
    out = (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).json()
    qty = {i["item_key"]: i["qty"] for i in out["items"]}
    assert (qty["foam"], qty["powder_ext"], qty["first_aid_bag"]) == (3, 1, 0)
    assert out["state"] == "essential_short"
    assert out["request"]["items"] == {"foam": 3, "powder_ext": 1, "first_aid_bag": 1}
    # The same record sent again takes nothing more; a correction takes by difference.
    await leader.post(f"{path}/record", write(consumables={"foam_l": 50, "powder_kg": 9, "water_m3": 6}))
    await leader.post(f"{path}/record", write(consumables={"foam_l": 20, "powder_kg": 9, "water_m3": 6}))
    out = (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).json()
    qty = {i["item_key"]: i["qty"] for i in out["items"]}
    assert (qty["foam"], qty["powder_ext"]) == (5, 1)
    # More than the vehicle holds: the rest is a gap the store sees, never a negative stock.
    await leader.post(f"{path}/record", write(consumables={"foam_l": 200, "powder_kg": 9, "water_m3": 6}))
    out = (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).json()
    assert next(i for i in out["items"] if i["item_key"] == "foam")["qty"] == 0
    assert any(e["gap"] == 4 for e in out["events"])
    view = (await client.get(f"{URL}/overview", headers=room)).json()
    # The shared test database holds other runs: at least this mission's 10 jerrycans.
    assert any(u["item_key"] == "foam" and u["qty"] >= 10 for u in view["usage"]), view["usage"]
    assert any(q["vehicle_id"] == engine["id"] for q in view["requests"])

    # The odometer before and after the mission (Yamen 2026-11-16): the distance, the vehicle's card follows.
    r = await leader.post(f"{path}/record", write(odo_start_km=12_000, odo_end_km=11_990))
    assert r.json()["detail"] == "odometer_order"
    r = await leader.post(f"{path}/record", write(odo_start_km=12_000, odo_end_km=12_034))
    assert r.status_code == 200, r.text
    assert (r.json()["odo_start_km"], r.json()["odo_end_km"], r.json()["distance_km"]) == (12_000, 12_034, 34)
    cards = (await client.get(f"{INV}/vehicles", headers=room)).json()["items"]
    assert next(v for v in cards if v["id"] == engine["id"])["odometer_km"] == 12_034
    # The general inventory by unit for analytical accounting, and its workbook.
    acc = (await client.get(f"{URL}/accounting", headers=room)).json()
    mine = next(u for u in acc["units"] if u["unit_id"] == engine["unit_id"])
    assert (mine["missions"], mine["distance_km"], mine["record"]["foam_l"]) == (1, 34, 200)
    assert mine["kit_used"]["foam"] == 10 and mine["kit_gap"]["foam"] == 4
    r = await client.get(f"{URL}/accounting.xlsx", headers=room)
    assert r.status_code == 200 and r.content[:2] == b"PK"
    from openpyxl import load_workbook

    wb = load_workbook(io.BytesIO(r.content))
    # OS11 package B: the fuel and the costs of the vehicles follow the three sheets of the consumables.
    assert wb.sheetnames == [
        "حسب الوحدة", "حسب المهمة", "المحتوى حسب الوحدة", "الوقود حسب التدخل", "الوقود", "تكاليف الوسائل"
    ]  # fmt: skip
    # The fuel of the mission (Yamen 2026-11-30): the litres the crew typed, at the price of fuel, by unit and by
    # intervention.
    await leader.post(f"{path}/record", write(consumables={"foam_l": 200, "powder_kg": 9, "water_m3": 6, "fuel_l": 12}))
    acc = (await client.get(f"{URL}/accounting", headers=room)).json()
    mine = next(u for u in acc["units"] if u["unit_id"] == engine["unit_id"])
    assert mine["fuel_l"] == 12 and mine["fuel_norm_l"] == 0 and mine["without_fuel"] == 0
    assert mine["fuel_cost"] == round(12 * acc["fuel_price"], 3)
    one = next(i for i in acc["incidents"] if i["incident_id"] == incident_id)
    assert (one["vehicles"], one["distance_km"], one["fuel_l"]) == (1, 34, 12)

    # The store restocks: the request closes when every item is back over its minimum.
    store = staff(["maintenance_officer"], gouvernorat=SFAX)
    for item, n in (("foam", 6), ("powder_ext", 1), ("first_aid_bag", 1)):
        r = await client.post(
            f"{URL}/vehicles/{engine['id']}/lots",
            json={"item_key": item, "qty": n, "batch": "R-1", "expires_on": LATER},
            headers=store,
        )
    assert r.json()["state"] == "complete" and r.json()["request"] is None


async def test_the_leader_checks_records_and_removes(client: httpx.AsyncClient, staff: Staff) -> None:
    engine = await _engine(client, staff)
    leader = Leader(client, staff)
    await leader.register()
    # Before the shift, the vehicle about to be taken.
    r = await leader.get(f"/kit?resource_id={engine['id']}")
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "essential_short" and r.json()["can_manage"] is False
    assert (await leader.post("/shifts", write(resource_id=engine["id"], crew_size=4))).status_code == 201
    r = await leader.post("/kit/check", {"check": "different"})
    assert r.json()["detail"] == "note_required"
    r = await leader.post("/kit/check", {"check": "different", "note": "الحقيبة فارغة"})
    assert r.status_code == 200 and r.json()["check"] == "different" and r.json()["can_manage"] is True
    # The leader records what is on board and removes what is not.
    r = await leader.post("/kit/lots", {"item_key": "foam", "qty": 5, "batch": "F-1", "expires_on": LATER})
    assert r.status_code == 201, r.text
    foam = next(i for i in r.json()["items"] if i["item_key"] == "foam")
    assert foam["qty"] == 5 and r.json()["names"]["foam"]["ar"]
    lot_id = foam["lots"][0]["id"]
    r = await client.request(
        "DELETE", f"/api/v1/crew/kit/lots/{lot_id}", json={"reason": "غير موجود فعلا"}, headers=leader.h
    )
    assert r.status_code == 200, r.text
    assert next(i for i in r.json()["items"] if i["item_key"] == "foam")["qty"] == 0
    room = staff(["operator"], gouvernorat=SFAX)
    kinds = [e["kind"] for e in (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).json()["events"]]
    assert {"checked", "corrected", "withdrawn"} <= set(kinds)


async def test_the_administrator_reveals_and_withdraws(client: httpx.AsyncClient, staff: Staff) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    engine = await _engine(client, staff)
    room = staff(["operator"], gouvernorat=SFAX)
    leader = Leader(client, staff)
    await leader.register()
    assert (await leader.post("/shifts", write(resource_id=engine["id"], crew_size=4))).status_code == 201

    async def rule(key: str, effect: str, kind: str, target: str) -> str:
        r = await client.post(
            "/api/v1/staff/features/rules",
            json={"feature_key": key, "effect": effect, "target_kind": kind, "target": target, "reason": "[SIM] OS6"},
            headers=admin,
        )
        assert r.status_code == 201, r.text
        return r.json()["id"]  # type: ignore[no-any-return]

    async def revoke(rule_id: str) -> None:
        r = await client.post(
            f"/api/v1/staff/features/rules/{rule_id}/revoke", json={"reason": "[SIM] OS6"}, headers=admin
        )
        assert r.status_code == 200, r.text

    # The system administrator himself records lots and edits the standard kit.
    r = await client.post(
        f"{URL}/vehicles/{engine['id']}/lots",
        json={"item_key": "foam", "qty": 2, "batch": "A-1", "expires_on": LATER},
        headers=admin,
    )
    assert r.status_code == 201, r.text
    rows = [{"item_key": "foam", "min_qty": 2, "full_qty": 4, "essential": True}]
    assert (await client.put(f"{URL}/standard/water_tanker", json={"rows": rows}, headers=admin)).status_code == 200

    # Withdrawn for everyone: every route answers 403, the leader's phone too.
    hide = await rule("consumables", "hide", "everyone", "*")
    try:
        assert (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).status_code == 403
        assert (await leader.get("/kit")).status_code == 403
        # The whole idea is the administrator's: the phone hides the kit and the odometer too.
        assert "field_kit" in (await leader.get("/me")).json()["hidden_features"]
    finally:
        await revoke(hide)
    assert (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).status_code == 200

    # Withdrawn from the leaders only: the phone cannot record, the room still reads.
    # قاعدة الأزرار: adding, correcting and removing a lot are three keys, each withheld alone.
    hide = await rule("field_kit.add", "hide", "role", "team_leader")
    try:
        r = await leader.post("/kit/lots", {"item_key": "foam", "qty": 1, "batch": "X", "expires_on": LATER})
        assert r.status_code == 403
        assert (await leader.get("/kit")).json()["can_manage"] is True
    finally:
        await revoke(hide)
    hide = await rule("field_kit.edit", "hide", "role", "team_leader")
    try:
        assert (await leader.get("/kit")).json()["can_manage"] is False
    finally:
        await revoke(hide)

    # The general inventory and the odometer are withheld on their own (Yamen 2026-11-16).
    hide = await rule("consumables.accounting", "hide", "everyone", "*")
    try:
        assert (await client.get(f"{URL}/accounting", headers=room)).status_code == 403
        assert (await client.get(f"{URL}/accounting.xlsx", headers=room)).status_code == 403
        assert (await client.get(f"{URL}/vehicles/{engine['id']}", headers=room)).status_code == 200
    finally:
        await revoke(hide)
    assert (await client.get(f"{URL}/accounting", headers=room)).status_code == 200
    # The fuel of the missions is withheld on its own: its fields and its sheet go, the inventory stays.
    hide = await rule("consumables.fuel", "hide", "everyone", "*")
    try:
        acc = (await client.get(f"{URL}/accounting", headers=room)).json()
        assert acc["fuel_l"] is None and acc["incidents"] is None
        r = await client.get(f"{URL}/accounting.xlsx", headers=room)
        from openpyxl import load_workbook

        assert "الوقود حسب التدخل" not in load_workbook(io.BytesIO(r.content)).sheetnames
    finally:
        await revoke(hide)
    acc = (await client.get(f"{URL}/accounting", headers=room)).json()
    assert acc["fuel_price"] is not None and acc["incidents"] is not None
    incident_id, _ = await new_incident(client, staff, random_place())
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments", json={"resource_id": engine["id"]}, headers=room
    )
    assert r.status_code in (200, 201), r.text
    path = f"/missions/{r.json()['id']}"
    hide = await rule("field_kit.odometer", "hide", "role", "team_leader")
    try:
        r = await leader.post(f"{path}/record", write(odo_start_km=100, odo_end_km=120))
        assert r.status_code == 403, r.text
        me = (await leader.get("/me")).json()
        assert "field_kit.odometer" in me["hidden_features"]
    finally:
        await revoke(hide)
    r = await leader.post(f"{path}/record", write(odo_start_km=100, odo_end_km=120))
    assert r.status_code == 200 and r.json()["distance_km"] == 20, r.text

    # Revealed to the room: an operator granted the button records lots (as the maintenance department).
    grant = await rule("consumables.add", "grant", "role", "operator")
    try:
        r = await client.post(
            f"{URL}/vehicles/{engine['id']}/lots",
            json={"item_key": "foam", "qty": 1, "batch": "G-1", "expires_on": LATER},
            headers=room,
        )
        assert r.status_code == 201, r.text
    finally:
        await revoke(grant)
    r = await client.post(
        f"{URL}/vehicles/{engine['id']}/lots",
        json={"item_key": "foam", "qty": 1, "batch": "G-2", "expires_on": LATER},
        headers=room,
    )
    assert r.status_code == 403


def test_the_fuel_of_a_mission() -> None:
    """Typed litres win; else the distance at the norm of the vehicle's type; else no fuel, never guessed."""
    from app.modules.inventory.kit_accounting import FuelRates

    rates = FuelRates({"fpt": 40.0}, 2.205)
    assert rates.of("fpt", 34, 12.0) == (12.0, "record")
    assert rates.of("fpt", 50, None) == (20.0, "norm")
    assert rates.of("vsav", 50, None) == (None, None)
    assert rates.of("fpt", None, None) == (None, None)
    assert rates.of("fpt", 0, None) == (None, None)
