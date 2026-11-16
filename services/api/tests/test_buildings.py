"""Rapid building damage assessment, OS15 (docs/phase-os15/design-os15.md): the grid of each kind of disaster, the
card from the team leader's phone (only for an intervention of an open disaster or crisis axis), kept once, the
re-assessment, the axis tab with its helpers (estimate, order of visit, quality, brief), the warning, the sectors,
the disasters map layer and the decision window line."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.modules.crisis import buildings as rules
from app.modules.features import registry
from tests.test_crew import Leader, _on_shift
from tests.test_operations import new_incident

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/crisis"
SFAX = 61


def commander(staff: Staff) -> dict[str, str]:
    return staff(["ops_manager"], gouvernorat=None)


def room(staff: Staff) -> dict[str, str]:
    return staff(["ops_manager"], gouvernorat=SFAX, name="رئيس القاعة")


def _place() -> dict[str, float]:
    return {"lat": 34.85 + uuid.uuid4().int % 1000 / 10_000, "lon": 10.30 + uuid.uuid4().int % 1000 / 10_000}


# --- Pure rules -----------------------------------------------------------------------------------------------------


def test_the_grid_follows_the_kind() -> None:
    assert rules.opens("flood") and rules.opens("forest_fire") and not rules.opens("health")
    flood = {c.key for c in rules.criteria_for("flood")}
    fire = {c.key for c in rules.criteria_for("forest_fire")}
    assert {"water_line", "scour"} <= flood and not {"soot", "embers"} & flood
    assert {"soot", "embers", "burnt_frame"} <= fire and "scour" not in fire
    assert rules.suggest("flood", ["water_line", "scour"]) == ("red", ["scour"])
    assert rules.suggest("flood", ["water_line"]) == ("yellow", ["water_line"])
    assert rules.suggest("flood", ["inside_unseen"]) == ("yellow", ["inside_unseen"])
    assert rules.suggest("flood", []) == ("green", [])
    # A criterion of another kind is not read.
    assert rules.suggest("flood", ["soot"]) == ("green", [])
    assert rules.unknown_criteria("flood", ["soot", "collapse"]) == ["soot"]


def test_what_keeps_a_card() -> None:
    ok = {"reason": None, "photos": 1, "accuracy_m": 8.0, "pinned": False, "restriction": "الطابق الأول فقط"}
    assert rules.card_errors(colour="yellow", suggested="yellow", **ok) == []
    assert rules.card_errors(colour="green", suggested="red", **{**ok, "photos": 0}) == ["lighter_needs_reason"]
    assert "photo_required" in rules.card_errors(colour="red", suggested="red", **{**ok, "photos": 0})
    assert "pin_on_map" in rules.card_errors(colour="green", suggested="green", **{**ok, "accuracy_m": 60.0})
    assert rules.card_errors(colour="green", suggested="green", **{**ok, "accuracy_m": None, "pinned": True}) == []
    assert "restriction_required" in rules.card_errors(
        colour="yellow", suggested="yellow", **{**ok, "restriction": " "}
    )


def test_a_dictated_note() -> None:
    assert rules.read_rules("flood", "الماء دخل للدار وفما شقوق كبار في الحيوط") == ["cracks_major", "water_line"] or (
        set(rules.read_rules("flood", "الماء دخل للدار وفما شقوق كبار في الحيوط")) >= {"water_line"}
    )
    # A fallen roof is not a collapse; accents do not matter.
    seen = rules.read_rules("forest_fire", "Toiture effondrée, suie partout")
    assert "roof_down" in seen and "collapse" not in seen and "roof_part" not in seen
    # «no gas» is not gas.
    assert "hazmat" not in rules.read_rules("flood", "ما فماش غاز")


def _row(n: int, colour: str, sector: str, dwellings: int = 1, use: str = "home") -> rules.Row:
    return rules.Row(n, use, colour, colour == "green", dwellings, sector, 36.0 + n / 1000, 10.0, f"نهج {n}")


def test_estimate_priorities_quality_and_brief() -> None:
    rows = [_row(i, "red" if i < 3 else "green", "الحي أ") for i in range(10)] + [_row(10, "yellow", "الحي ب")]
    sectors = rules.by_sector(rows, {"الحي أ": 40, "الحي ب": 30, "الحي ج": 20})
    est = rules.estimate(sectors)
    assert est.covered and est.seen_buildings == 11 and est.expected_buildings == 90
    # A range, never a count: the counted part is the floor.
    assert 3 <= est.red.low < est.red.high
    order = rules.priorities(sectors)
    assert [p.rank for p in order] == [1, 2, 3] and {p.sector for p in order} == {"الحي أ", "الحي ب", "الحي ج"}
    assert next(p for p in order if p.sector == "الحي ج").reason == "not_visited:20"
    # Two addresses within one building: asked, not merged; a leader often lighter than the grid.
    twin = [rules.Row(1, "home", "red", False, 2, "أ", 36.0, 10.0, "نهج 1"),
            rules.Row(2, "home", "red", False, 2, "أ", 36.00003, 10.0, "نهج 2")]  # fmt: skip
    facts = [rules.CardFacts(i, "s", "سامي", "x", 36.0, 10.0, "green", "red" if i < 2 else "green", i == 4)
             for i in range(5)]  # fmt: skip
    kinds = [f.kind for f in rules.quality(facts, twin)]
    assert kinds == ["near_other", "lighter_often", "pinned"]
    text = rules.brief("AX-1", {"green": 7, "yellow": 1, "red": 3}, sectors, 41, 20, [("مدرسة", "نهج 1", "red")], {})
    assert "11 مبنى" in text and "عجز بحوالي 21" in text and "مدرسة نهج 1: أحمر" in text
    assert "لم تصل بطاقة" in rules.brief("AX-1", {"green": 0, "yellow": 0, "red": 0}, [], 0, None, [], {})


# --- The catalogue ---------------------------------------------------------------------------------------------------


async def test_the_catalogue_names_the_cards(client: httpx.AsyncClient) -> None:
    reg = registry.get()
    keys = {"axes.buildings_view", "axes.buildings", "field_buildings", "field_buildings.card", "field_buildings.read"}
    assert keys <= set(reg.features)
    mine = [(m, p) for m, p in reg.routes if "buildings" in p]
    assert len(mine) >= 9
    for method, path in mine:
        chain = reg.match(method, path)
        assert chain, (method, path)
        assert method == "GET" or chain[0].kind in ("button", "page"), (method, path)


# --- The phone and the axis -----------------------------------------------------------------------------------------


async def _mission(client: httpx.AsyncClient, staff: Staff) -> tuple[str, Leader, str, dict[str, float]]:
    place = _place()
    incident_id, _ = await new_incident(client, staff, {**place, "accuracy_m": 10.0})
    leader, resource = await _on_shift(client, staff)
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "تقييم المباني"},
        headers=staff(["operator"], SFAX),
    )
    assert r.status_code == 201, r.text
    return incident_id, leader, f"/missions/{r.json()['id']}/buildings", place


async def _axis(client: httpx.AsyncClient, staff: Staff, kind: str = "flood") -> dict[str, Any]:
    r = await client.post(
        f"{URL}/axes",
        json={"name": f"فيضانات صفاقس {uuid.uuid4().hex[:4]}", "kind": kind, "level": 3, "gouvernorat_code": SFAX},
        headers=commander(staff),
    )
    assert r.status_code == 201, r.text
    return r.json()  # type: ignore[no-any-return]


def card(place: dict[str, float], **kw: Any) -> dict[str, Any]:
    body: dict[str, Any] = {
        "client_id": str(uuid.uuid4()),
        "device_at": datetime.now(UTC).isoformat(),
        "lat": place["lat"],
        "lon": place["lon"],
        "accuracy_m": 6.0,
        "address": "نهج الحرية 12",
        "sector": "حي النور",
        "use": "home",
        "storeys": 2,
        "dwellings": 3,
        "seen": [],
        "colour": "green",
    }
    body.update(kw)
    return body


async def test_cards_only_in_an_axis(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, path, place = await _mission(client, staff)

    # Daily work: the phone shows nothing and a card is refused.
    r = await leader.get(path)
    assert r.status_code == 200, r.text
    assert r.json()["axis"] is None and r.json()["grid"] is None
    assert (await leader.post(path, card(place))).json()["detail"] == "not_in_axis"
    assert (await leader.post(f"{path}/read", {"text": "الدار طاحت"})).json()["detail"] == "not_in_axis"

    # A health crisis does not open the cards.
    health = await _axis(client, staff, kind="health")
    r = await client.post(
        f"{URL}/axes/{health['id']}/incidents", json={"incident_id": incident_id}, headers=room(staff)
    )
    assert r.status_code == 204, r.text
    assert (await leader.get(path)).json()["axis"] is None
    assert (await client.get(f"{URL}/buildings/grid/health", headers=room(staff))).status_code == 404


async def test_a_flood_axis_from_the_phone_to_the_room(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, leader, path, place = await _mission(client, staff)
    axis = await _axis(client, staff)
    url = f"{URL}/axes/{axis['id']}/buildings"
    r = await client.post(f"{URL}/axes/{axis['id']}/incidents", json={"incident_id": incident_id}, headers=room(staff))
    assert r.status_code == 204, r.text

    got = (await leader.get(f"{path}?lat={place['lat']}&lon={place['lon']}")).json()
    assert got["axis"]["id"] == axis["id"] and got["grid"]["kind"] == "flood"
    assert "water_line" in [c["key"] for c in got["grid"]["criteria"]] and got["mine"] == []

    # The grid suggests red; a lighter colour needs a reason; red needs a photo; a poor fix needs a pin.
    red = card(place, seen=["scour", "water_line"], colour="red", photos=[str(uuid.uuid4())], trapped=True)
    lighter = {**red, "client_id": str(uuid.uuid4()), "colour": "yellow", "restriction": "الطابق العلوي فقط"}
    assert (await leader.post(path, lighter)).json()["detail"] == "lighter_needs_reason"
    assert (await leader.post(path, {**red, "photos": []})).json()["detail"] == "photo_required"
    assert (await leader.post(path, {**red, "accuracy_m": 80.0})).json()["detail"] == "pin_on_map"
    assert (await leader.post(path, {**red, "seen": ["soot"]})).json()["detail"] == "criterion_unknown"

    r = await leader.post(path, red)
    assert r.status_code == 200, r.text
    first = r.json()
    assert first["building"] == 1 and first["suggested"] == "red" and first["because"] == ["scour"]
    assert not first["reassessed"]
    # Sent twice (the queue after the network came back): kept once.
    again = await leader.post(path, red)
    assert again.status_code == 200 and again.json()["building"] == 1

    # The same address a few metres away is the same building: a re-assessment.
    later = (datetime.now(UTC) + timedelta(minutes=5)).isoformat()
    near = {**place, "lat": place["lat"] + 0.00003}
    r = await leader.post(path, card(near, device_at=later, address="نهج  الحرية 12", seen=["water_line"],
                                     colour="yellow", restriction="لا مبيت", habitable=False,
                                     photos=[str(uuid.uuid4())]))  # fmt: skip
    assert r.status_code == 200, r.text
    assert r.json()["building"] == 1 and r.json()["reassessed"]
    # An older card only joins the history.
    older = (datetime.now(UTC) - timedelta(hours=1)).isoformat()
    r = await leader.post(path, card(place, device_at=older, building=1))
    assert r.json()["reassessed"]

    # A school, pinned by hand; then green buildings of another neighbourhood.
    school = {**place, "lat": place["lat"] + 0.002}
    r = await leader.post(path, card(school, address="المدرسة الابتدائية", use="school", dwellings=0,
                                     seen=["collapse"], colour="red", photos=[str(uuid.uuid4())],
                                     accuracy_m=120.0, pinned=True))  # fmt: skip
    assert r.json()["building"] == 2
    for i in range(4):
        spot = {**place, "lat": place["lat"] - 0.001 * (i + 1)}
        assert (await leader.post(path, card(spot, address=f"نهج الزيتون {i}", sector="حي الزيتون"))).status_code == 200
    assert (await leader.post(path, card(place, building=99))).json()["detail"] == "building_not_found"

    mine = (await leader.get(f"{path}?lat={place['lat']}&lon={place['lon']}")).json()
    assert len(mine["mine"]) == 8 and mine["nearby"][0]["building"] == 1
    assert set(mine["sectors"]) >= {"حي النور", "حي الزيتون"}

    # The dictated note, read by the lexicon (no model in the tests).
    r = await leader.post(f"{path}/read", {"text": "الدار طاحت والماء دخل، ما فماش غاز"})
    assert r.status_code == 200, r.text
    assert "collapse" in r.json()["seen"] and "hazmat" not in r.json()["seen"] and r.json()["suggested"] == "red"

    # The room: the yellow card is the latest state of building 1.
    state = (await client.get(url, headers=room(staff))).json()
    assert state["opens"] and state["can_manage"]
    assert state["counts"] == {"green": 4, "yellow": 1, "red": 1} and state["cards"] == 8
    b1 = next(b for b in state["buildings"] if b["number"] == 1)
    assert b1["colour"] == "yellow" and not b1["habitable"] and b1["cards"] == 3
    assert state["out_dwellings"] == 3 and state["people_out"] == rules.people(3)
    assert state["sensitive"][0]["use"] == "school"
    assert {f["kind"] for f in state["flags"]} >= {"sensitive_open", "pinned"}
    assert "6 مبنى" in state["brief"]
    assert state["estimate"] is not None and state["priorities"] == []

    # The neighbourhoods the room expects: the order of visit follows.
    body = {"sectors": [{"name": "حي النور", "estimated": 40}, {"name": "حي الزيتون", "estimated": 10},
                        {"name": "حي البحر", "estimated": 25}]}  # fmt: skip
    gov = staff(["governor"], gouvernorat=SFAX)
    assert (await client.put(f"{url}/sectors", json=body, headers=gov)).status_code == 403
    twice = {"sectors": [{"name": "حي البحر", "estimated": 2}, {"name": "حي البحر", "estimated": 3}]}
    assert (await client.put(f"{url}/sectors", json=twice, headers=room(staff))).json()["detail"] == "sector_twice"
    r = await client.put(f"{url}/sectors", json=body, headers=room(staff))
    assert r.status_code == 200, r.text
    state = r.json()
    assert [p["sector"] for p in state["priorities"]][-1] == "حي الزيتون"
    assert state["estimate"]["expected_buildings"] == 75
    noor = next(s for s in state["sectors"] if s["name"] == "حي النور")
    assert (noor["estimated"], noor["done"]) == (40, 2)

    # The building file: the history, the photos (not arrived yet), the criteria behind each colour.
    f = (await client.get(f"{url}/1", headers=gov)).json()
    assert [c["colour"] for c in f["history"]] == ["green", "red", "yellow"]
    assert f["history"][1]["because"] == ["scour"] and f["history"][1]["trapped"]
    assert f["history"][1]["photos"][0]["url"] is None and not f["can_manage"]
    assert (await client.get(f"{url}/77", headers=gov)).status_code == 404

    # The warning: red buildings only, once, by the room.
    assert (await client.post(f"{url}/1/warning", headers=room(staff))).json()["detail"] == "building_not_red"
    assert (await client.post(f"{url}/2/warning", headers=gov)).status_code == 403
    r = await client.post(f"{url}/2/warning", headers=room(staff))
    assert r.status_code == 200, r.text
    warning = r.json()["warning_id"]
    assert (await client.post(f"{url}/2/warning", headers=room(staff))).json()["warning_id"] == warning
    assert (
        next(b for b in (await client.get(url, headers=room(staff))).json()["buildings"] if b["number"] == 2)[
            "warning_id"
        ]
        == warning
    )

    # The disasters map layer and the decision window line.
    layer = (await client.get(f"{URL}/buildings/map", headers=room(staff))).json()
    mine_axis = next(i for i in layer["items"] if i["axis"]["id"] == axis["id"])
    assert len(mine_axis["points"]) == 6 and mine_axis["counts"]["red"] == 1
    now = (await client.get("/api/v1/staff/window/now", headers=room(staff))).json()
    line = next(a for a in now["axes"] if a["id"] == axis["id"])["buildings"]
    assert (line["green"], line["yellow"], line["red"]) == (4, 1, 1) and line["people_out"] == rules.people(3)

    # Another gouvernorat's governor does not see the axis.
    other = staff(["governor"], gouvernorat=51)
    assert (await client.get(url, headers=other)).status_code in (403, 404)
