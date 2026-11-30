"""The Agilis cards (Yamen 2026-11-30): the main card of a directorate loaded at the start of the year, each vehicle's
card fed from it as needed whatever its fuel, each refuel paid with the vehicle's card; the balance of every card, the
vehicles' interventions and km, by month and by year; a movement cancelled with its reason, never deleted."""

from datetime import date, timedelta

import httpx

from tests.test_crew import Staff, write
from tests.test_fleet import SFAX, _unit, _vehicle
from tests.test_fuel_month import _mission

URL = "/api/v1/staff/tracking/cards"


async def test_the_cards_of_a_directorate(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    engine = await _vehicle(client, staff, unit)
    leader, path = await _mission(client, staff, engine)
    r = await leader.post(f"{path}/record", write(odo_start_km=20_000, odo_end_km=20_080))
    assert r.status_code == 200, r.text
    room = staff(["ops_manager"], gouvernorat=SFAX)
    operator = staff(["operator"], gouvernorat=SFAX)
    today = date.today()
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
