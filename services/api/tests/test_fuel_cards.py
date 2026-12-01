"""The Agilis cards (Yamen 2026-11-30): the main card of a directorate loaded at the start of the year, each vehicle's
card fed from it as needed whatever its fuel, each refuel paid with the vehicle's card; the balance of every card, the
vehicles' interventions and km, by month and by year; a movement cancelled with its reason, never deleted."""

import uuid
from datetime import datetime, timedelta
from zoneinfo import ZoneInfo

import httpx

from tests.test_crew import Staff, write
from tests.test_fleet import SFAX, _unit, _vehicle
from tests.test_fuel_month import _mission

# The days and months of the platform are those of Tunis, not of the machine that runs the tests.
TUNIS = ZoneInfo("Africa/Tunis")

URL = "/api/v1/staff/tracking/cards"


async def test_the_cards_of_a_directorate(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    engine = await _vehicle(client, staff, unit)
    leader, path = await _mission(client, staff, engine)
    r = await leader.post(f"{path}/record", write(odo_start_km=20_000, odo_end_km=20_080))
    assert r.status_code == 200, r.text
    room = staff(["ops_manager"], gouvernorat=SFAX)
    operator = staff(["operator"], gouvernorat=SFAX)
    today = datetime.now(TUNIS).date()
    month = {"year": today.year, "month": today.month}
    before = (await client.get(URL, params=month, headers=room)).json()
    assert next(x for x in before["rows"] if x["id"] == engine["id"])["followed"] is False

    # The main card is loaded, the vehicle's card fed from it; the operator reads but types nothing.
    load = {"on_date": str(today), "amount": 70_000, "note": "تزويد أول السنة [SIM]"}
    assert (await client.post(f"{URL}/loads", json=load, headers=operator)).status_code == 403
    r = await client.post(f"{URL}/loads", json=load, headers=room)
    assert r.status_code == 201, r.text
    assert (r.json()["kind"], r.json()["amount"]) == ("load", 70_000)
    topup = {"resource_id": engine["id"], "on_date": str(today), "amount": 500}
    r = await client.post(f"{URL}/topups", json=topup, headers=room)
    assert r.status_code == 201, r.text
    fed = r.json()
    assert fed["kind"] == "topup" and engine["label"] in fed["vehicle"]
    # A refuel is paid with the vehicle's card: its voucher, never typed again.
    fleet_url = "/api/v1/staff/tracking"
    v = (
        await client.post(f"{fleet_url}/vouchers", json={"resource_id": engine["id"], "litres": 40}, headers=room)
    ).json()
    r = await client.post(
        f"{fleet_url}/vouchers/{v['id']}/refuel", json={"resource_id": engine["id"], "litres_given": 40}, headers=room
    )
    assert r.status_code == 200, r.text
    cost = r.json()["cost"]

    b = (await client.get(URL, params=month, headers=operator)).json()
    row = next(x for x in b["rows"] if x["id"] == engine["id"])
    assert (row["opening"], row["topups"], row["spent"], row["litres"], row["refuels"]) == (0, 500, cost, 40, 1)
    assert row["closing"] == round(500 - cost, 3) and row["followed"] and row["interventions"] == 1
    assert row["state"] == ("ok" if 500 - cost >= b["low_dt"] else "low")
    assert row["km_written"] == 80 and row["km_gps"] is None  # no tracker on this vehicle
    assert round(b["main"]["closing"] - before["main"]["closing"], 3) == 70_000 - 500
    assert round(b["cards_balance"] - before["cards_balance"], 3) == round(500 - cost, 3)
    # Money sent back to the main card.
    r = await client.post(f"{URL}/topups", json=topup | {"kind": "return", "amount": 100}, headers=room)
    assert r.status_code == 201, r.text
    b = (await client.get(URL, params=month, headers=room)).json()
    assert next(x for x in b["rows"] if x["id"] == engine["id"])["closing"] == round(400 - cost, 3)
    assert round(b["main"]["closing"] - before["main"]["closing"], 3) == 70_000 - 400

    # The year: the same balances, month by month.
    y = (await client.get(URL, params={"year": today.year}, headers=room)).json()
    assert y["kind"] == "year" and y["start"] == f"{today.year}-01-01"
    this = next(m for m in y["months"] if m["month"] == str(today.replace(day=1)))
    assert this["loads"] >= 70_000 and this["spent"] >= cost
    assert y["main"]["closing"] == b["main"]["closing"]

    # A movement typed by mistake is cancelled with its reason, then closed for good.
    moves = (await client.get(f"{URL}/movements", params=month, headers=room)).json()
    assert {fed["id"], r.json()["id"]} <= {m["id"] for m in moves}
    cancel = f"{URL}/movements/{fed['id']}/cancel"
    assert (await client.post(cancel, json={"reason": "خطأ"}, headers=operator)).status_code == 403
    r = await client.post(cancel, json={"reason": "خطأ في المبلغ"}, headers=room)
    assert r.status_code == 200, r.text
    assert (r.json()["state"], r.json()["cancel_reason"]) == ("cancelled", "خطأ في المبلغ")
    r = await client.post(cancel, json={"reason": "مرة أخرى"}, headers=room)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    b = (await client.get(URL, params=month, headers=room)).json()
    assert next(x for x in b["rows"] if x["id"] == engine["id"])["closing"] == round(-100 - cost, 3)
    assert next(x for x in b["rows"] if x["id"] == engine["id"])["state"] == "negative"

    # What is refused: a future date or period, another gouvernorat's vehicle, a national account without its
    # gouvernorat.
    r = await client.post(f"{URL}/loads", json=load | {"on_date": str(today + timedelta(days=3))}, headers=room)
    assert r.json()["detail"] == "future_date"
    r = await client.get(URL, params={"year": today.year + 1}, headers=room)
    assert r.json()["detail"] == "future_period"
    other = staff(["ops_manager"], gouvernorat=72)
    assert (await client.post(f"{URL}/topups", json=topup, headers=other)).status_code == 404
    r = await client.get(URL, params=month, headers=staff(["ops_manager"], gouvernorat=None))
    assert r.json()["detail"] == "gouvernorat_required"
    # Every table in the three formats.
    for fmt in ("csv", "xlsx", "pdf"):
        for path_ in ("/export", "/movements/export"):
            r = await client.get(f"{URL}{path_}", params={"year": today.year, "format": fmt}, headers=room)
            assert r.status_code == 200, r.text

    # The general board of every directorate (Yamen 2026-11-30): balances, consumption, interventions, repairs, stops
    # by directorate and by unit, and the units and vehicles that consumed the most and the least.
    national = staff(["ops_manager"], gouvernorat=None)
    o = (await client.get(f"{URL}/overview", params=month, headers=national)).json()
    sfax = next(d for d in o["directorates"] if d["gouvernorat_code"] == SFAX)
    assert sfax["main"] == b["main"] and sfax["spent"] == b["spent"] and sfax["interventions"] == b["interventions"]
    assert sfax["total_cost"] >= sfax["spent"] and {"repairs", "oil_changes", "stops", "per_100km"} <= set(sfax)
    mine = next(u for u in o["units"] if u["unit_id"] == unit["id"])
    assert (mine["spent"], mine["interventions"], mine["vehicles"]) == (cost, 1, 1)
    assert o["total"]["spent"] >= sfax["spent"] and o["total"]["main"]["loads"] >= 70_000
    assert len(o["stats"]["units_most"]) <= 5 and all(v["spent"] > 0 for v in o["stats"]["vehicles_least"])
    spents = [u["spent"] for u in o["stats"]["units_most"]]
    assert spents == sorted(spents, reverse=True)
    regional = (await client.get(f"{URL}/overview", params=month, headers=room)).json()
    assert [d["gouvernorat_code"] for d in regional["directorates"]] == [SFAX]
    assert (await client.get(f"{URL}/overview", params={"year": today.year}, headers=national)).json()["months"]
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(f"{URL}/overview/export", params={"year": today.year, "format": fmt}, headers=national)
        assert r.status_code == 200, r.text
    # Only the directorates chosen; every vehicle of each unit, to open a unit in one click.
    chosen = (
        await client.get(f"{URL}/overview", params={**month, "gouvernorats": [SFAX, 72]}, headers=national)
    ).json()
    assert {d["gouvernorat_code"] for d in chosen["directorates"]} <= {SFAX, 72}
    assert all(v["gouvernorat_code"] in (SFAX, 72) for v in chosen["vehicles"])
    assert any(v["id"] == engine["id"] and v["unit_id"] == unit["id"] for v in chosen["vehicles"])


async def test_card_numbers_and_two_dates(client: httpx.AsyncClient, staff: Staff) -> None:
    """A card found by its number (Yamen 2026-11-30: «البحث بالوسيلة أو برقم بطاقة الرصيد أو الوحدة أو الاستهلاك
    بين فترتين»): the number of the main card and of each vehicle's card, and the consumption between two dates."""
    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    engine = await _vehicle(client, staff, unit)
    room = staff(["ops_manager"], gouvernorat=SFAX)
    operator = staff(["operator"], gouvernorat=SFAX)
    no = f"7000 {uuid.uuid4().int % 10**8:08d}"
    body = {"resource_id": engine["id"], "card_no": no}
    assert (await client.put(f"{URL}/numbers", json=body, headers=operator)).status_code == 403
    r = await client.put(f"{URL}/numbers", json=body, headers=room)
    assert r.status_code == 200, r.text
    assert r.json() == {"gouvernorat_code": SFAX, "resource_id": engine["id"], "card_no": no}
    # Another card cannot carry the same number; a number is digits and letters only.
    other = await _vehicle(client, staff, unit)
    r = await client.put(f"{URL}/numbers", json={"resource_id": other["id"], "card_no": no}, headers=room)
    assert (r.status_code, r.json()["detail"]) == (409, "card_number_taken")
    r = await client.put(f"{URL}/numbers", json={"resource_id": other["id"], "card_no": "12;34"}, headers=room)
    assert r.status_code == 422
    main_no = f"9{uuid.uuid4().int % 10**9:09d}"
    assert (await client.put(f"{URL}/numbers", json={"card_no": main_no}, headers=room)).status_code == 200

    today = datetime.now(TUNIS).date()
    start = today.replace(day=1) - timedelta(days=40)
    b = (await client.get(URL, params={"start": str(start), "end": str(today)}, headers=room)).json()
    assert (b["kind"], b["start"], b["end"]) == ("range", str(start), str(today))
    assert b["main"]["card_no"] == main_no and len(b["months"]) >= 2
    assert next(x for x in b["rows"] if x["id"] == engine["id"])["card_no"] == no
    o = (await client.get(f"{URL}/overview", params={"start": str(start), "end": str(today)}, headers=room)).json()
    assert next(v for v in o["vehicles"] if v["id"] == engine["id"])["card_no"] == no
    assert o["directorates"][0]["main"]["card_no"] == main_no
    r = await client.get(URL, params={"start": str(today), "end": str(start)}, headers=room)
    assert r.json()["detail"] == "period_order"
    r = await client.get(URL, params={"start": str(start)}, headers=room)
    assert r.json()["detail"] == "period_incomplete"
    for fmt in ("csv", "xlsx", "pdf"):
        r = await client.get(
            f"{URL}/export", params={"start": str(start), "end": str(today), "format": fmt}, headers=room
        )
        assert r.status_code == 200, r.text
    # Taken off: the number is free again.
    r = await client.put(f"{URL}/numbers", json={"resource_id": engine["id"], "card_no": None}, headers=room)
    assert r.json()["card_no"] is None
