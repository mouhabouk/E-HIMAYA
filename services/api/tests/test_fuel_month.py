"""The fuel month (Yamen 2026-11-30, the ideas of the Sfax «Gazoil» application): which km are kept, the litres from
the refuels and the tanks, the budget against the Agilis card, the closing that freezes the month, the share of each
mission, the engine and pump hours, and the unit prices set by the maintenance department only."""

import uuid
from datetime import UTC, datetime
from typing import Any
from zoneinfo import ZoneInfo

import httpx

from app.modules.inventory import kit_accounting
from app.modules.tracking import fuel_month as fm
from tests.test_crew import Leader, Staff, new_incident, write
from tests.test_fleet import SFAX, _unit, _vehicle
from tests.test_operations import random_place

# The days and months of the platform are those of Tunis, not of the machine that runs the tests.
TUNIS = ZoneInfo("Africa/Tunis")

URL = "/api/v1/staff/tracking/fuel-month"
TOZEUR = 72


def _line(**kw: Any) -> fm.Line:
    base: dict[str, Any] = {
        "resource_id": uuid.uuid4(), "label": "FPT", "code": None, "kind": "fire_engine", "unit_id": uuid.uuid4(),
        "unit_name": "وحدة", "gouvernorat_code": SFAX, "tracked": True,
    }  # fmt: skip
    return fm.Line(**(base | kw))


def test_which_km_are_kept() -> None:
    # The GPS covers the month and agrees with what was written: the GPS.
    a = _line(km_declared=1050, km_gps=1000, coverage=95, refuel_l=200, tank_start_l=60, tank_end_l=40)
    fm.judge(a, 20, 90, 2.0)
    assert (a.status, a.km_kept, a.gap_pct, a.litres, a.cost, a.issues) == ("match", 1000, 5, 220, 440, [])
    # A larger gap waits for the maintenance department; its decision is kept.
    b = _line(km_declared=1500, km_gps=1000, coverage=95, refuel_l=100, tank_start_l=50, tank_end_l=50)
    fm.judge(b, 20, 90, 2.0)
    assert (b.status, b.km_kept, b.issues) == ("dispute", None, ["dispute"])
    b.decided_km, b.decided_reason = 1200, "عداد معطّل"
    fm.judge(b, 20, 90, 2.0)
    assert (b.status, b.km_kept, b.issues) == ("decided", 1200, [])
    # A tracker that did not cover the month, or no tracker: what was written.
    c = _line(km_declared=800, km_gps=300, coverage=40, refuel_l=50, tank_start_l=20, tank_end_l=10)
    fm.judge(c, 20, 90, 2.0)
    assert (c.status, c.km_kept) == ("no_gps", 800)
    d = _line(tracked=False, km_declared=300, refuel_l=0, tank_start_l=None, tank_end_l=None, missions=1)
    fm.judge(d, 20, 90, 2.0)
    assert d.status == "no_gps" and d.issues == ["tank_start", "tank_end"] and d.litres is None
    # A tank that rises more than the refuels: refused until corrected.
    e = _line(tracked=False, km_declared=100, refuel_l=10, tank_start_l=10, tank_end_l=50)
    fm.judge(e, 20, 90, 2.0)
    assert "tank_negative" in e.issues and not e.complete
    # A vehicle that did nothing keeps its tank; a vehicle out of service too.
    idle = _line(tracked=False)
    fm.judge(idle, 20, 90, 2.0)
    assert (idle.status, idle.litres, idle.issues) == ("idle", 0.0, [])
    out = _line(tracked=False, out_reason="في الورشة")
    fm.judge(out, 20, 90, 2.0)
    assert out.status == "out" and out.complete


def test_the_missions_share_the_litres_kept() -> None:
    t = datetime(2026, 10, 3, tzinfo=UTC)
    rid, inc = uuid.uuid4(), uuid.uuid4()
    m1 = fm.MissionUse(uuid.uuid4(), inc, rid, t, 100, None, None)
    m2 = fm.MissionUse(uuid.uuid4(), inc, rid, t, 50, 2.0, None)
    # 300 km and 2 h at 40 l/100 km and 12 l/h: 144 l expected; 180 l kept, every mission scaled by 1.25.
    out = fm.share(180, 300, 2.0, 40, 12, [m1, m2])
    assert out == {m1.assignment_id: 50.0, m2.assignment_id: 55.0}
    # Without norms, by the share of the month's km; never more than the vehicle's litres.
    assert fm.share(90, 150, None, None, None, [m1, m2]) == {m1.assignment_id: 60.0, m2.assignment_id: 30.0}
    assert sum(fm.share(10, 50, None, None, None, [m1, m2]).values()) <= 10


def test_the_price_of_what_a_mission_used() -> None:
    prices = kit_accounting.Prices({"foam": 30.0, "first_aid_bag": 45.0}, {"water_m3": 1.5}, frozenset({"foam_l"}))
    # Foam counts once, through its jerrycans; water by the m³; the fuel apart; sandbags without a price.
    cost, unpriced = prices.of(
        {"foam_l": 50, "water_m3": 6, "fuel_l": 12, "sandbags": 4}, {"foam": 3, "first_aid_bag": 1}
    )
    assert cost == 3 * 30 + 45 + 6 * 1.5 and unpriced == ["sandbags"]


async def _mission(client: httpx.AsyncClient, staff: Staff, engine: dict[str, Any]) -> tuple[Leader, str]:
    leader = Leader(client, staff)
    await leader.register()
    assert (await leader.post("/shifts", write(resource_id=engine["id"], crew_size=4))).status_code == 201
    incident_id, _ = await new_incident(client, staff, random_place())
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments",
        json={"resource_id": engine["id"]},
        headers=staff(["operator"]),
    )
    assert r.status_code in (200, 201), r.text
    path = f"/missions/{r.json()['id']}"
    for step in (f"{path}/ack",):
        await leader.post(step, write())
    await leader.post(f"{path}/status", write(status="en_route"))
    await leader.post(f"{path}/status", write(status="on_scene"))
    return leader, path


async def test_the_month_of_a_vehicle(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    engine = await _vehicle(client, staff, unit)
    leader, path = await _mission(client, staff, engine)
    # The engine or pump hour meter before and after the mission: in order, its hours beside the km.
    r = await leader.post(f"{path}/record", write(hours_start=120, hours_end=118))
    assert r.json()["detail"] == "hours_order"
    r = await leader.post(
        f"{path}/record", write(odo_start_km=12_000, odo_end_km=12_100, hours_start=120, hours_end=122.5)
    )
    assert r.status_code == 200, r.text
    assert (r.json()["hours_start"], r.json()["hours_end"], r.json()["hours"]) == (120, 122.5, 2.5)

    month = datetime.now(TUNIS).date().strftime("%Y-%m")
    room = staff(["ops_manager"], gouvernorat=SFAX)
    m = (await client.get(URL, params={"month": month}, headers=room)).json()
    line = next(x for x in m["lines"] if x["resource_id"] == engine["id"])
    assert line["status"] == "no_gps" and line["hours"] == 2.5 and line["missions"] == 1
    assert {"tank_start", "tank_end"} <= set(line["issues"]) and not line["complete"]
    assert "agilis" in m["blockers"]
    # A national account names the gouvernorat it reads.
    assert (await client.get(URL, params={"month": month}, headers=staff(["ops_manager"], gouvernorat=None))).json()[
        "detail"
    ] == "gouvernorat_required"
    # The operator reads, the directorate types the tanks; only a disagreement takes a decision.
    operator = staff(["operator"], gouvernorat=SFAX)
    body = {"month": month, "tank_start_l": 50, "tank_end_l": 40}
    assert (await client.put(f"{URL}/vehicles/{engine['id']}", json=body, headers=operator)).status_code == 403
    r = await client.put(f"{URL}/vehicles/{engine['id']}", json=body, headers=room)
    assert r.status_code == 200, r.text
    line = next(x for x in r.json()["lines"] if x["resource_id"] == engine["id"])
    assert (line["tank_start_l"], line["tank_end_l"], line["litres"]) == (50, 40, 10)
    assert line["cost"] == round(10 * r.json()["price"], 3)
    workshop = staff(["maintenance_officer"], gouvernorat=SFAX)
    decision = {"month": month, "decided_km": 100, "reason": "قرار للاختبار"}
    r = await client.post(f"{URL}/vehicles/{engine['id']}/decision", json=decision, headers=workshop)
    assert r.json()["detail"] == "no_dispute"
    assert (
        await client.post(f"{URL}/vehicles/{engine['id']}/decision", json=decision, headers=room)
    ).status_code == 403
    # The month is not over: it does not close.
    r = await client.post(f"{URL}/close", json={"month": month}, headers=workshop)
    assert r.json()["detail"] == "month_not_over"
    # Exports in the three formats, and the consumption by unit and by intervention.
    for fmt in ("csv", "xlsx", "pdf"):
        assert (
            await client.get(f"{URL}/export", params={"month": month, "format": fmt}, headers=room)
        ).status_code == 200
    c = (await client.get(f"{URL}/consumption", params={"month": month}, headers=room)).json()
    assert any(u["unit_id"] == unit["id"] for u in c["units"])
    for by in ("unit", "intervention"):
        r = await client.get(f"{URL}/consumption/export", params={"month": month, "by": by}, headers=room)
        assert r.status_code == 200, r.text
    # One fuel number: an open month gives the mission its km and hours at the norms, in the general inventory too.
    acc = (await client.get("/api/v1/staff/consumables/accounting", headers=room)).json()
    mine = next(u for u in acc["units"] if u["unit_id"] == unit["id"])
    assert mine["fuel_norm_l"] == mine["fuel_l"] and mine["fuel_l"] > 0


async def test_closing_freezes_the_month(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, TOZEUR, 33.92, 8.13)
    await _vehicle(client, staff, unit)
    today = datetime.now(TUNIS).date()
    last = fm.previous_month(today.replace(day=1)).strftime("%Y-%m")
    room = staff(["ops_manager"], gouvernorat=TOZEUR)
    workshop = staff(["maintenance_officer"], gouvernorat=TOZEUR)
    m = (await client.get(URL, params={"month": last}, headers=room)).json()
    if m["state"] == "closed":  # a database kept from an earlier run
        return
    r = await client.post(f"{URL}/close", json={"month": last}, headers=room)
    assert r.status_code == 403
    r = await client.post(f"{URL}/close", json={"month": last}, headers=workshop)
    assert r.json()["detail"]["code"] == "month_incomplete" and "agilis" in r.json()["detail"]["blockers"]
    # The budget: the first month's carry-over, the allocation, then the Agilis balance with the reason of a gap.
    r = await client.put(f"{URL}/budget", json={"month": last, "carry_in": 1000, "allocation": 500}, headers=room)
    assert r.status_code == 200, r.text
    remaining = r.json()["remaining"]
    r = await client.put(f"{URL}/budget", json={"month": last, "agilis_balance": remaining - 20}, headers=room)
    assert r.json()["agilis_gap"] == 20 and "gap_reason" in r.json()["blockers"]
    for x in r.json()["lines"]:
        if not x["complete"]:
            await client.put(
                f"{URL}/vehicles/{x['resource_id']}", json={"month": last, "out_reason": "للاختبار"}, headers=room
            )
    r = await client.put(f"{URL}/budget", json={"month": last, "gap_reason": "عمولة البطاقة"}, headers=room)
    assert r.json()["blockers"] == [], r.json()["blockers"]
    r = await client.post(f"{URL}/close", json={"month": last}, headers=workshop)
    assert r.status_code == 200, r.text
    assert r.json()["state"] == "closed" and r.json()["closed_at"]
    # Closed for every surface: the API refuses any change.
    r = await client.put(f"{URL}/budget", json={"month": last, "extra": 5}, headers=room)
    assert (r.status_code, r.json()["detail"]) == (409, "closed_record")
    # The next month starts from its remainder, never typed again.
    this = today.strftime("%Y-%m")
    nxt = (await client.get(URL, params={"month": this}, headers=room)).json()
    assert nxt["carry_in"] == remaining and not nxt["carry_in_typed"]
    r = await client.put(f"{URL}/budget", json={"month": this, "carry_in": 1}, headers=room)
    assert r.json()["detail"] == "carry_in_from_previous"


async def test_the_unit_prices_are_the_maintenance_departments(client: httpx.AsyncClient, staff: Staff) -> None:
    prices = "/api/v1/staff/consumables/prices"
    agent = staff(["operator"], gouvernorat=SFAX)
    r = await client.get(prices, headers=agent)
    assert r.status_code == 200, r.text
    assert r.json()["can_edit"] is False and any(x["key"] == "foam" for x in r.json()["rows"])
    # Water has no kit item: it carries its own price; foam is priced through its jerrycans.
    keys = {(x["kind"], x["key"]) for x in r.json()["rows"]}
    assert ("record", "water_m3") in keys and ("record", "foam_l") not in keys
    body = {"items": {"foam": 32.5}, "records": {"water_m3": 1.2}}
    assert (await client.put(prices, json=body, headers=agent)).status_code == 403
    regional = staff(["maintenance_officer"], gouvernorat=SFAX)
    assert (await client.put(prices, json=body, headers=regional)).status_code == 403
    national = staff(["maintenance_officer"], gouvernorat=None)
    r = await client.put(prices, json=body, headers=national)
    assert r.status_code == 200, r.text
    got = {x["key"]: x["unit_price"] for x in r.json()["rows"]}
    assert (got["foam"], got["water_m3"], r.json()["can_edit"]) == (32.5, 1.2, True)
    assert (await client.put(prices, json={"items": {"nothing": 1}}, headers=national)).status_code == 422
    for fmt in ("csv", "xlsx", "pdf"):
        assert (await client.get(f"{prices}/export", params={"format": fmt}, headers=agent)).status_code == 200
    acc = (await client.get("/api/v1/staff/consumables/accounting", headers=agent)).json()
    assert acc["cost"] is not None and acc["consumables_cost"] is not None


async def test_each_vehicle_takes_its_fuel(client: httpx.AsyncClient, staff: Staff) -> None:
    """Gasoil, gasoil 50, petrol and others (Yamen 2026-11-30): each with its price, set by the maintenance
    department; a vehicle takes its type's fuel unless its card names another, and is costed at that fuel's price."""
    fleet_url = "/api/v1/staff/tracking"
    national = staff(["maintenance_officer"], gouvernorat=None)
    s = (await client.get(f"{fleet_url}/settings", headers=national)).json()
    fuels = {f["key"]: f for f in s["fuel_types"]}
    assert {"gasoil", "gasoil_50", "unleaded"} <= set(fuels) and fuels["gasoil"]["builtin"]
    assert s["fuel_price"] == fuels["gasoil"]["price"]
    # A new fuel, and the price of petrol; gasoil is never retired; an unknown fuel is refused on a type.
    petrol = {**fuels["unleaded"], "price": 2.6}
    lpg = {"key": "lpg", "name": {"ar": "غاز البترول المسيل", "fr": "GPL"}, "price": 1.2, "sort": 40}
    r = await client.put(f"{fleet_url}/settings", json={"fuel_types": [petrol, lpg]}, headers=national)
    assert r.status_code == 200, r.text
    got = {f["key"]: f["price"] for f in r.json()["fuel_types"]}
    assert (got["unleaded"], got["lpg"]) == (2.6, 1.2)
    retire = {**fuels["gasoil"], "active": False}
    r = await client.put(f"{fleet_url}/settings", json={"fuel_types": [retire]}, headers=national)
    assert r.json()["detail"] == "builtin_fuel"
    regional = staff(["maintenance_officer"], gouvernorat=SFAX)
    assert (
        await client.put(f"{fleet_url}/settings", json={"fuel_types": [petrol]}, headers=regional)
    ).status_code == 403

    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    car = await _vehicle(client, staff, unit, "ambulance", fuel_type="unleaded")
    assert car["fuel_type"] == "unleaded"
    r = await client.post(
        "/api/v1/staff/inventory/vehicles",
        json={"unit_id": unit["id"], "category_key": "ambulance", "label": "x-fuel", "fuel_type": "kerosene"},
        headers=regional,
    )
    assert r.json()["detail"] == "unknown_fuel"
    # Its voucher gives petrol; the refuel is costed at petrol's price.
    head = staff(["ops_manager"], gouvernorat=SFAX)
    v = (await client.post(f"{fleet_url}/vouchers", json={"resource_id": car["id"], "litres": 40}, headers=head)).json()
    assert v["fuel_type"] == "unleaded"
    r = await client.post(
        f"{fleet_url}/vouchers/{v['id']}/refuel", json={"resource_id": car["id"], "litres_given": 10}, headers=head
    )
    assert r.status_code == 200, r.text
    assert r.json()["cost"] == 26.0
    board = (await client.get(f"{fleet_url}/fuel", headers=head)).json()
    row = next(x for x in board["rows"] if x["id"] == car["id"])
    assert row["fuel_type"] == "unleaded" and any(f["fuel_type"] == "unleaded" for f in board["fuels"])
    # The fuel month: the line carries its fuel and price, the totals are by fuel.
    month = datetime.now(TUNIS).date().strftime("%Y-%m")
    m = (await client.get(URL, params={"month": month}, headers=head)).json()
    line = next(x for x in m["lines"] if x["resource_id"] == car["id"])
    assert (line["fuel_type"], line["price"]) == ("unleaded", 2.6)
    assert any(f["fuel_type"] == "unleaded" for f in m["fuels"])
    # The consumables page reads every fuel's price.
    prices = (await client.get("/api/v1/staff/consumables/prices", headers=head)).json()
    assert {f["key"]: f["price"] for f in prices["fuels"]}["unleaded"] == 2.6
    # Back to the prices before the test.
    r = await client.put(f"{fleet_url}/settings", json={"fuel_types": [fuels["unleaded"]]}, headers=national)
    assert r.status_code == 200


async def test_the_official_report(client: httpx.AsyncClient, staff: Staff) -> None:
    """The official report of a fuel (Yamen 2026-11-30, «تقرير استهلاك غازوال 50 مارس.xlsx»): each vehicle of that fuel
    by its unit, its refuels in litres and dinars, its tanks, odometers, km, hours and ratio (50 km an hour of work),
    the vouchers day by day, the notes and the signatures carried to the next month."""
    import io

    from openpyxl import load_workbook

    unit = await _unit(client, staff, SFAX, 34.74, 10.76)
    engine = await _vehicle(client, staff, unit, fuel_type="gasoil_50")
    leader, path = await _mission(client, staff, engine)
    r = await leader.post(
        f"{path}/record", write(odo_start_km=12_000, odo_end_km=12_100, hours_start=120, hours_end=122.5)
    )
    assert r.status_code == 200, r.text
    room = staff(["ops_manager"], gouvernorat=SFAX)
    fleet_url = "/api/v1/staff/tracking"
    v = (
        await client.post(f"{fleet_url}/vouchers", json={"resource_id": engine["id"], "litres": 40}, headers=room)
    ).json()
    r = await client.post(
        f"{fleet_url}/vouchers/{v['id']}/refuel",
        json={"resource_id": engine["id"], "litres_given": 40, "odometer_km": 12_050},
        headers=room,
    )
    assert r.status_code == 200, r.text
    cost = r.json()["cost"]
    month = datetime.now(TUNIS).date().strftime("%Y-%m")
    r = await client.put(
        f"{URL}/vehicles/{engine['id']}", json={"month": month, "tank_start_l": 50, "tank_end_l": 40}, headers=room
    )
    assert r.status_code == 200, r.text
    # The four signatures of the workbook by default; the directorate types the number, the notes and the names.
    m = r.json()
    assert [s["title"] for s in m["signatories"]][-1] == "المدير الجهوي"
    signs = [{"title": "رئيس مكتب المحروقات", "name": "الوكيل أول [SIM]"}, {"title": "المدير الجهوي", "name": "[SIM]"}]
    body = {"month": month, "report_no": "33", "notes": "مهمة لتونس [SIM]", "signatories": signs}
    r = await client.put(f"{URL}/budget", json=body, headers=room)
    assert r.status_code == 200, r.text
    assert (r.json()["report_no"], r.json()["signatories"]) == ("33", signs)

    r = await client.get(f"{URL}/report", params={"month": month, "fuel": "gasoil_50", "format": "xlsx"}, headers=room)
    assert r.status_code == 200, r.text
    book = load_workbook(io.BytesIO(r.content))
    sheet, days = book.worksheets
    cells = [[c.value for c in row] for row in sheet.iter_rows()]
    mine = next(row for row in cells if row[2] == engine["code"])
    # refuel l, dinars, tank start, end, litres, odometer start, end, km, hours, ratio, interventions
    assert mine[3:14] == [40, cost, 50, 40, 50, 12_000, 12_100, 100, 2.5, round(50 / (100 + 50 * 2.5), 4), 1]
    flat = [str(v) for row in cells for v in row if v is not None]
    assert "عدد/33" in flat and "مهمة لتونس [SIM]" in flat and "الوكيل أول [SIM]" in flat
    assert any("50 كيلومترًا" in x for x in flat)
    day_cells = [[c.value for c in row] for row in days.iter_rows()]
    column = day_cells[2].index(engine["code"])
    assert day_cells[3 + datetime.now(TUNIS).date().day - 1][column] == cost
    # A gasoil vehicle is not on the gasoil 50 paper; the PDF prints; an unknown fuel is refused.
    pdf = await client.get(f"{URL}/report", params={"month": month, "fuel": "gasoil_50"}, headers=room)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")
    gasoil = await client.get(f"{URL}/report", params={"month": month, "format": "xlsx"}, headers=room)
    rows = [[c.value for c in row] for row in load_workbook(io.BytesIO(gasoil.content)).worksheets[0].iter_rows()]
    assert not any(row[2] == engine["code"] for row in rows)
    r = await client.get(f"{URL}/report", params={"month": month, "fuel": "kerosene"}, headers=room)
    assert r.json()["detail"] == "unknown_fuel"
    assert (
        await client.get(f"{URL}/report", params={"month": month}, headers=staff(["field_agent"]))
    ).status_code == 403
