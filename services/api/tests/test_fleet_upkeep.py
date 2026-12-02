"""OS11 package B (Yamen 2026-11-19): the odometer and its correction, the oil changes and their reminders, the fuel
vouchers and refuels, the costs of the vehicles and their settings, every table as CSV, Excel and PDF.

Each test makes its own unit and vehicles (random internal numbers), so the tests stay independent of each other."""

import secrets
from datetime import UTC, datetime, timedelta
from decimal import Decimal
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.inventory import kit_accounting
from app.modules.ops.models import VehicleEvent
from app.modules.tracking import fleet, fleet_router, service
from tests.test_fleet import _unit, _vehicle
from tests.test_tracking import FakeTraccar, Staff, _link, _position, traccar  # noqa: F401

URL = "/api/v1/staff/tracking"
JENDOUBA, SFAX = 32, 61
FORMATS = {"csv": "text/csv", "xlsx": "spreadsheetml", "pdf": "application/pdf"}


async def _tracked(client: httpx.AsyncClient, staff: Staff, kind: str = "fire_engine") -> tuple[dict[str, Any], int]:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    vehicle = await _vehicle(client, staff, unit, kind)
    did = secrets.randbelow(10**8) + 10**6
    async with get_system_sessionmaker()() as s:
        await s.execute(
            text(
                "INSERT INTO tracking.device (traccar_id, unique_id, name, resource_id, matched_by, gouvernorat_code) "
                "VALUES (:d, :u, 'x', :r, 'admin', :g)"
            ),
            {"d": did, "u": f"35{did}", "r": vehicle["id"], "g": JENDOUBA},
        )
        await s.commit()
    return vehicle, did


async def _poll(fake: FakeTraccar, did: int, at: datetime, io87: int) -> None:
    fake.positions = [_position(did, 36.51, 8.79, at, io87=io87)]
    async with get_system_sessionmaker()() as s:
        await service.poll(s, service.client_of(await service.link(s)), service.now())  # type: ignore[arg-type]
        await s.commit()


def test_oil_states_and_reminders() -> None:
    s = fleet.Settings(oil_first_km=500, oil_step_km=100)
    assert fleet.oil_state(600, s) == "ok" and fleet.oil_state(500, s) == "due" and fleet.oil_state(-1, s) == "over"
    assert fleet.profile("ambulance") == "car" and fleet.profile("fire_engine") == "truck"


async def test_the_correction_is_kept_for_every_later_reading(
    client: httpx.AsyncClient,
    staff: Staff,
    traccar: FakeTraccar,  # noqa: F811
) -> None:
    vehicle, did = await _tracked(client, staff)
    vid = vehicle["id"]
    admin = staff(["sysadmin"], gouvernorat=None)
    # Without a tracker's odometer there is nothing to correct.
    r = await client.post(f"{URL}/vehicles/{vid}/odometer-fix", json={"correct_km": 1, "reason": "لوحة"}, headers=admin)
    assert r.status_code == 409 and r.json()["detail"] == "no_tracker_odometer"

    await _link(client, staff)
    first = datetime.now(UTC) - timedelta(minutes=10)
    await _poll(traccar, did, first, 254_040_000)
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    assert (await client.get(f"{URL}/vehicles/{vid}", headers=head)).json()["odometer_km"] == 254040

    body = {"correct_km": 254_100, "reason": "قراءة لوحة القيادة يوم الفحص"}
    # The maintenance department holds the button only when the administrator grants it to an account.
    maint = staff(["maintenance_officer"], gouvernorat=None)
    assert (await client.post(f"{URL}/vehicles/{vid}/odometer-fix", json=body, headers=maint)).status_code == 403
    # Another directorate's vehicle is not found; the reason is required.
    sfax = staff(["sysadmin"], gouvernorat=SFAX)
    assert (await client.post(f"{URL}/vehicles/{vid}/odometer-fix", json=body, headers=sfax)).status_code == 404
    short = {"correct_km": 1, "reason": ""}
    assert (await client.post(f"{URL}/vehicles/{vid}/odometer-fix", json=short, headers=admin)).status_code == 422

    r = await client.post(f"{URL}/vehicles/{vid}/odometer-fix", json=body, headers=admin)
    assert r.status_code == 201, r.text
    fix = r.json()
    assert (fix["tracker_km"], fix["offset_km"], fix["correct_km"]) == (254040.0, 60, 254100)
    card = (await client.get(f"{URL}/vehicles/{vid}", headers=head)).json()
    assert card["odometer_km"] == 254100 and card["upkeep"]["corrected"] is True

    # A later reading of the tracker carries the gap.
    await _poll(traccar, did, datetime.now(UTC) + timedelta(seconds=2), 254_050_000)
    assert (await client.get(f"{URL}/vehicles/{vid}", headers=head)).json()["odometer_km"] == 254110
    board = {b["id"]: b for b in (await client.get(f"{URL}/odometer", headers=head)).json()}
    assert board[vid]["corrected"] and board[vid]["tracked"] and board[vid]["odometer_end"] == 254110
    fixes = (await client.get(f"{URL}/odometer/fixes", params={"resource_id": vid}, headers=head)).json()
    assert [f["offset_km"] for f in fixes] == [60]
    # The other directorates do not see it; the correction is never changed (another one undoes it).
    other = staff(["ops_manager"], gouvernorat=SFAX)
    assert vid not in {b["id"] for b in (await client.get(f"{URL}/odometer", headers=other)).json()}
    from sqlalchemy.exc import DBAPIError

    async with get_system_sessionmaker()() as s:
        await s.execute(text("SELECT set_config('ehimaya.scope', 'national', true)"))
        with pytest.raises(DBAPIError, match="record_closed"):
            await s.execute(text("UPDATE tracking.odo_fix SET offset_km = 0 WHERE id = :i"), {"i": fix["id"]})
    for fmt, media in FORMATS.items():
        r = await client.get(f"{URL}/odometer/export", params={"format": fmt}, headers=head)
        assert r.status_code == 200 and media in r.headers["content-type"], (fmt, r.text[:200])
        r = await client.get(f"{URL}/odometer/fixes/export", params={"format": fmt}, headers=head)
        assert r.status_code == 200 and media in r.headers["content-type"]


async def test_oil_changes_start_the_count_and_remind(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    amb = await _vehicle(client, staff, unit, "ambulance")  # 12 000 km, plan 8 000 km
    truck = await _vehicle(client, staff, unit, "fire_engine")
    room = staff(["operator"], gouvernorat=JENDOUBA)
    rows = {r["id"]: r for r in (await client.get(f"{URL}/oil", headers=room)).json()}
    assert rows[amb["id"]]["state"] == "unregistered" and rows[amb["id"]]["plan_km"] == 8000
    assert rows[truck["id"]]["plan_km"] == 10000

    today = datetime.now(fleet.TUNIS).date().isoformat()
    path = f"{URL}/vehicles/{amb['id']}/oil"
    ahead = {"done_on": today, "odometer_km": 13_000}
    assert (await client.post(path, json=ahead, headers=room)).json()["detail"] == "odometer_ahead"
    future = {"done_on": (datetime.now(fleet.TUNIS).date() + timedelta(days=2)).isoformat(), "odometer_km": 4500}
    assert (await client.post(path, json=future, headers=room)).json()["detail"] == "date_in_future"
    sfax = staff(["operator"], gouvernorat=SFAX)
    assert (await client.post(path, json={"done_on": today, "odometer_km": 4500}, headers=sfax)).status_code == 404

    r = await client.post(path, json={"done_on": today, "odometer_km": 4500, "litres": 7}, headers=room)
    assert r.status_code == 201, r.text
    change = r.json()
    r = await client.post(
        f"{URL}/vehicles/{truck['id']}/oil", json={"done_on": today, "odometer_km": 1_900}, headers=room
    )
    assert r.status_code == 201
    rows = {r["id"]: r for r in (await client.get(f"{URL}/oil", headers=room)).json()}
    # 7 500 km since the change: 500 left, the first reminder, the next one at 400.
    a = rows[amb["id"]]
    assert (a["since_km"], a["left_km"], a["state"], a["next_reminder_km"]) == (7500, 500, "due", 400)
    assert rows[truck["id"]]["state"] == "over" and rows[truck["id"]]["left_km"] == -100
    card = await client.get(f"{URL}/vehicles/{amb['id']}", headers=staff(["ops_manager"], gouvernorat=JENDOUBA))
    assert card.json()["upkeep"]["oil_left_km"] == 500

    # A change entered with a mistake is corrected, or deleted (the previous one counts again).
    r = await client.patch(f"{URL}/oil/{change['id']}", json={"odometer_km": 6000}, headers=room)
    assert r.status_code == 200 and r.json()["odometer_km"] == 6000
    assert (await client.delete(f"{URL}/oil/{change['id']}", headers=sfax)).status_code == 404
    assert (await client.delete(f"{URL}/oil/{change['id']}", headers=room)).status_code == 204
    rows = {r["id"]: r for r in (await client.get(f"{URL}/oil", headers=room)).json()}
    assert rows[amb["id"]]["state"] == "unregistered"
    # The inspector general reads, never writes.
    ig = staff(["inspector_general"], gouvernorat=None)
    assert (await client.post(path, json={"done_on": today}, headers=ig)).status_code == 403

    national = staff(["maintenance_officer"], gouvernorat=None)
    summary = {g["gouvernorat_code"]: g for g in (await client.get(f"{URL}/oil/summary", headers=national)).json()}
    assert summary[JENDOUBA]["over"] >= 1 and summary[JENDOUBA]["truck_l"] >= 22
    for fmt, media in FORMATS.items():
        for p in ("oil/export", "oil/summary/export"):
            r = await client.get(f"{URL}/{p}", params={"format": fmt}, headers=national)
            assert r.status_code == 200 and media in r.headers["content-type"], (p, fmt)


async def test_a_refuel_needs_its_voucher(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    amb = await _vehicle(client, staff, unit, "ambulance")  # tank 80 l
    other = await _vehicle(client, staff, unit, "ambulance")
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    r = await client.post(f"{URL}/vouchers", json={"resource_id": amb["id"], "litres": 120}, headers=head)
    assert r.status_code == 422 and r.json()["detail"] == "over_tank"
    # Another directorate cannot issue a voucher for a vehicle of Jendouba.
    sfax = staff(["ops_manager"], gouvernorat=SFAX)
    assert (
        await client.post(f"{URL}/vouchers", json={"resource_id": amb["id"], "litres": 40}, headers=sfax)
    ).status_code == 404
    room = staff(["operator"], gouvernorat=JENDOUBA)
    assert (
        await client.post(f"{URL}/vouchers", json={"resource_id": amb["id"], "litres": 40}, headers=room)
    ).status_code == 403

    r = await client.post(f"{URL}/vouchers", json={"resource_id": amb["id"], "litres": 40}, headers=head)
    assert r.status_code == 201, r.text
    v = r.json()
    year = datetime.now(fleet.TUNIS).date().year
    assert v["number"].startswith(f"J-{year}-") and v["state"] == "issued" and v["litres"] == 40
    pdf = await client.get(f"{URL}/vouchers/{v['id']}/pdf", headers=head)
    assert pdf.status_code == 200 and pdf.content.startswith(b"%PDF")

    refuel = f"{URL}/vouchers/{v['id']}/refuel"
    no_voucher = f"{URL}/vouchers/{amb['id']}/refuel"
    good = {"resource_id": amb["id"], "litres_given": 38.5, "odometer_km": 12_050}
    assert (await client.post(no_voucher, json=good, headers=head)).status_code == 404
    wrong = {**good, "resource_id": other["id"]}
    assert (await client.post(refuel, json=wrong, headers=head)).json()["detail"] == "wrong_vehicle"
    over = {**good, "litres_given": 41}
    assert (await client.post(refuel, json=over, headers=head)).json()["detail"] == "over_authorised"
    assert (await client.post(refuel, json=good, headers=sfax)).status_code == 404
    r = await client.post(refuel, json=good, headers=head)
    assert r.status_code == 200, r.text
    used = r.json()
    assert (
        used["state"] == "used"
        and used["litres_given"] == 38.5
        and used["cost"] == pytest.approx(38.5 * 2.205, abs=0.001)
    )
    # Used once: never twice, never cancelled, never changed in the database.
    assert (await client.post(refuel, json=good, headers=head)).json()["detail"] == "voucher_used"
    r = await client.post(f"{URL}/vouchers/{v['id']}/cancel", json={"reason": "خطأ"}, headers=head)
    assert r.status_code == 409
    from sqlalchemy.exc import DBAPIError

    async with get_system_sessionmaker()() as s:
        await s.execute(text("SELECT set_config('ehimaya.scope', 'national', true)"))
        with pytest.raises(DBAPIError, match="record_closed"):
            await s.execute(text("UPDATE tracking.voucher SET litres_given = 1 WHERE id = :i"), {"i": v["id"]})

    # An old voucher not used is late; a cancelled one keeps its reason.
    old = (datetime.now(fleet.TUNIS).date() - timedelta(days=10)).isoformat()
    r = await client.post(
        f"{URL}/vouchers", json={"resource_id": other["id"], "litres": 30, "issued_on": old}, headers=head
    )
    late = r.json()
    states = {x["id"]: x["state"] for x in (await client.get(f"{URL}/vouchers", headers=head)).json()}
    assert states[late["id"]] == "late" and states[v["id"]] == "used"
    fuel = (await client.get(f"{URL}/fuel", headers=head)).json()
    assert {"late_voucher"} <= {a["kind"] for a in fuel["anomalies"] if a["resource_id"] == other["id"]}
    r = await client.post(f"{URL}/vouchers/{late['id']}/cancel", json={"reason": "لم تعد لازمة"}, headers=head)
    assert r.status_code == 200 and r.json()["state"] == "cancelled" and r.json()["cancel_reason"] == "لم تعد لازمة"
    assert (await client.post(f"{URL}/vouchers/{late['id']}/refuel", json={**good, "resource_id": other["id"]},
                              headers=head)).json()["detail"] == "voucher_cancelled"  # fmt: skip
    assert v["id"] not in {x["id"] for x in (await client.get(f"{URL}/vouchers", headers=sfax)).json()}
    for fmt, media in FORMATS.items():
        for p in ("vouchers/export", "fuel/export"):
            r = await client.get(f"{URL}/{p}", params={"format": fmt}, headers=head)
            assert r.status_code == 200 and media in r.headers["content-type"], (p, fmt)


async def test_costs_count_fuel_oil_and_the_workshop(client: httpx.AsyncClient, staff: Staff) -> None:
    unit = await _unit(client, staff, JENDOUBA, 36.50, 8.78)
    truck = await _vehicle(client, staff, unit, "fire_engine")
    head = staff(["ops_manager"], gouvernorat=JENDOUBA)
    v = (await client.post(f"{URL}/vouchers", json={"resource_id": truck["id"], "litres": 100}, headers=head)).json()
    r = await client.post(
        f"{URL}/vouchers/{v['id']}/refuel", json={"resource_id": truck["id"], "litres_given": 100}, headers=head
    )
    assert r.status_code == 200
    today = datetime.now(fleet.TUNIS).date().isoformat()
    r = await client.post(
        f"{URL}/vehicles/{truck['id']}/oil", json={"done_on": today, "odometer_km": 12_000, "cost": 180}, headers=head
    )
    assert r.status_code == 201
    async with get_system_sessionmaker()() as s:
        s.add(
            VehicleEvent(
                resource_id=truck["id"], gouvernorat_code=JENDOUBA, kind="maintenance_end", from_state="maintenance",
                to_state="available", details={}, created_by="test", cost_parts=Decimal("400"),
                cost_labour=Decimal("150"), cost_external=Decimal("50"), cost_at=datetime.now(UTC),
                parts=[{"name": "مضخة ماء", "ref": "P-220", "qty": "1", "unit_price": "400"}],
            )
        )  # fmt: skip
        await s.commit()
    out = (await client.get(f"{URL}/costs", headers=head)).json()
    row = next(r for r in out["rows"] if r["id"] == truck["id"])
    assert row["fuel"] == pytest.approx(220.5) and row["oil"] == 180
    assert (row["maintenance"], row["parts"]) == (200, 400) and row["total"] == pytest.approx(1000.5)
    assert row["previous"] == 0 and row["change_pct"] is None
    # What the vehicle did (Yamen 2026-11-30): its repair of the period and the parts it took, by name.
    assert row["repairs"] == 1 and row["interventions"] == row["missions"] == 0 and row["consumables"] == {}
    assert row["spare_parts"] == [{"name": "مضخة ماء", "ref": "P-220", "unit": None, "qty": 1}]
    assert out["totals"]["repairs"] >= 1
    assert fleet_router.spare_parts_text(row["spare_parts"] + [{"name": "خرطوم", "qty": 2.5, "unit": "م"}]) == (
        "مضخة ماء (P-220) × 1، خرطوم × 2.5 م"
    )
    # The other directorates do not see it.
    sfax = staff(["ops_manager"], gouvernorat=SFAX)
    assert truck["id"] not in {r["id"] for r in (await client.get(f"{URL}/costs", headers=sfax)).json()["rows"]}
    for fmt, media in FORMATS.items():
        r = await client.get(f"{URL}/costs/export", params={"format": fmt}, headers=head)
        assert r.status_code == 200 and media in r.headers["content-type"], fmt

    # The accounting workbook (OS6) gains the fuel and the costs of the vehicles.
    month = datetime.now(fleet.TUNIS).date().strftime("%Y-%m")
    r = await client.get(
        "/api/v1/staff/consumables/accounting/export", params={"month": month, "format": "xlsx"}, headers=head
    )
    assert r.status_code == 200, r.text
    from io import BytesIO

    from openpyxl import load_workbook

    book = load_workbook(BytesIO(r.content))
    assert {"الوقود", "تكاليف الوسائل"} <= set(book.sheetnames)
    fuel_sheet = book["الوقود"]
    assert v["number"] in {c.value for row in fuel_sheet.iter_rows() for c in row}
    sheets = kit_accounting.render_xlsx(
        kit_accounting.Inventory(datetime.now(UTC), datetime.now(UTC), [], []), {}, {}, month,
        [("الوقود", ["أ"], [[1]])],
    )  # fmt: skip
    assert sheets[:2] == b"PK"


async def test_the_settings_are_national(client: httpx.AsyncClient, staff: Staff) -> None:
    regional = staff(["maintenance_officer"], gouvernorat=JENDOUBA)
    r = await client.put(f"{URL}/settings", json={"fuel_price": 2.3}, headers=regional)
    assert r.status_code == 403
    room = staff(["ops_manager"], gouvernorat=None)
    assert (await client.put(f"{URL}/settings", json={"fuel_price": 2.3}, headers=room)).status_code == 403
    national = staff(["maintenance_officer"], gouvernorat=None)
    before = (await client.get(f"{URL}/settings", headers=national)).json()
    assert {r["kind"]: r["oil_km"] for r in before["rules"]}["ambulance"] == 8000
    bad = {"rules": [{"kind": "spaceship", "oil_km": 5000}]}
    assert (await client.put(f"{URL}/settings", json=bad, headers=national)).json()["detail"] == "unknown_kind"
    r = await client.put(
        f"{URL}/settings",
        json={"fuel_price": 2.3, "rules": [{"kind": "boat", "oil_km": 5000, "fuel_l100": 30, "tank_l": 200}]},
        headers=national,
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["fuel_price"] == 2.3 and {x["kind"] for x in out["rules"]} >= {"boat", "ambulance"}
    r = await client.put(f"{URL}/settings", json={"fuel_price": before["fuel_price"], "rules": []}, headers=national)
    assert r.status_code == 200
    async with get_system_sessionmaker()() as s:
        await s.execute(text("DELETE FROM tracking.kind_rule WHERE kind = 'boat'"))
        await s.commit()
