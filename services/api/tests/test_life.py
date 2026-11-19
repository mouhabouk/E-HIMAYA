"""The life of a report («حياة البلاغ», OS25, Yamen 2026-11-19): the stages of an intervention read from the times the
platform already keeps, on the incident page, the incidents list, the large screen and the staff app.

Read only, the same line everywhere, frozen once the incident is closed, exported in three formats, and in the system
administrator's hands (hidden for some, stopped for everyone)."""

import io
from collections.abc import Callable
from datetime import UTC, datetime, timedelta

import httpx
from openpyxl import load_workbook

from app.modules.features import ideas, registry
from app.modules.life import domain
from app.modules.life.service import _chain, stage_of
from tests.test_crew import _on_shift
from tests.test_features import revoke, rule
from tests.test_operations import new_incident

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/life"
SFAX = 61
T0 = datetime(2026, 11, 19, 21, 36, tzinfo=UTC)


def _place() -> dict[str, float]:
    import uuid

    return {"lat": 34.85 + uuid.uuid4().int % 1000 / 10_000, "lon": 10.30 + uuid.uuid4().int % 1000 / 10_000}


def _at(minutes: int) -> datetime:
    return T0 + timedelta(minutes=minutes)


# ---------------------------------------------------------------- the chain of stages


def test_the_next_stage_waits_since_the_one_before() -> None:
    steps = _chain(domain.LIFE, {"received": _at(0), "dispatched": _at(2)}, finished=False)
    assert [s.state for s in steps] == ["done", "done", "current", "todo", "todo", "todo"]
    assert steps[2].since == _at(2) and steps[2].late_after_min == 2
    assert stage_of(steps) == "dispatched"


def test_a_stage_jumped_over_is_skipped_and_a_closed_line_waits_no_more() -> None:
    # On scene without an «en route» time (the team pressed one button): en route was skipped.
    steps = _chain(domain.LIFE, {"received": _at(0), "dispatched": _at(1), "on_scene": _at(9)}, finished=False)
    assert [s.state for s in steps] == ["done", "done", "skipped", "done", "current", "todo"]
    # Closed without a team report: «under control» was never reached, nothing is awaited.
    closed = _chain(domain.LIFE, {"received": _at(0), "dispatched": _at(1), "closed": _at(60)}, finished=True)
    assert [s.state for s in closed] == ["done", "done", "skipped", "skipped", "skipped", "done"]
    assert stage_of(closed) == "closed"


def test_the_step_a_team_does_not_need_carries_its_reason() -> None:
    keys = ("ordered", "en_route", "on_scene", "left_scene", "at_hospital", "available", "back_at_unit")
    times = {"ordered": _at(0), "en_route": _at(1), "on_scene": _at(9), "left_scene": _at(30)}
    steps = _chain(keys, times, finished=False, skipped={"at_hospital": "no_transport"}, sources={"en_route": "app"})
    assert [s.state for s in steps] == ["done", "done", "done", "done", "skipped", "current", "todo"]
    assert steps[4].note == "no_transport" and steps[1].source == "app"


# ---------------------------------------------------------------- the catalogue


def test_the_catalogue_holds_the_whole_idea() -> None:
    import app.main  # noqa: F401 - installs the registry

    reg = registry.get()
    held = ("incidents.life", "incidents.life_screen", "incidents.life_export", "field_missions.report_life")
    assert {*held, "incidents.life_units", "incidents.life_partners"} <= set(reg.features)
    idea = next(i for i in ideas.IDEAS if i.key == "report_life")
    assert idea.features == held and idea.codes == ("OS25",)
    for method, path in (
        ("GET", "/life/incidents"),
        ("GET", "/life/incidents/{incident_id}"),
        ("GET", "/life/incidents/{incident_id}/export"),
        ("GET", "/@crew/missions/{assignment_id}/life"),
    ):
        chain = reg.match(method, path)
        assert chain and any(
            f.key in ("incidents.life", "incidents.life_export", "field_missions.report_life") for f in chain
        ), path
    # Read only: no route of the idea writes.
    assert not [r for r in reg.routes if r[1].startswith("/life") and r[0] != "GET"]


# ---------------------------------------------------------------- the API


async def _intervention(client: httpx.AsyncClient, staff: Staff) -> tuple[str, str, dict[str, str]]:
    incident_id, _ = await new_incident(client, staff, {**_place(), "accuracy_m": 10.0})
    _, resource = await _on_shift(client, staff)
    operator = staff(["operator"], SFAX)
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "إطفاء"},
        headers=operator,
    )
    assert r.status_code == 201, r.text
    return incident_id, r.json()["id"], operator


async def test_the_life_of_an_intervention_moves_with_its_units(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, assignment_id, operator = await _intervention(client, staff)
    r = await client.get(f"{URL}/incidents/{incident_id}", headers=operator)
    assert r.status_code == 200, r.text
    life = r.json()
    assert [s["key"] for s in life["steps"]] == list(domain.LIFE)
    assert [s["state"] for s in life["steps"]][:3] == ["done", "done", "current"]
    assert life["stage"] == "dispatched" and not life["closed"]
    (unit,) = life["units"]
    assert unit["assignment_id"] == assignment_id and unit["steps"][0]["key"] == "ordered"
    assert life["partners"] == []

    status = f"/api/v1/staff/assignments/{assignment_id}/status"
    assert (await client.post(status, json={"status": "en_route"}, headers=operator)).status_code == 200
    assert (await client.post(status, json={"status": "on_scene"}, headers=operator)).status_code == 200
    life = (await client.get(f"{URL}/incidents/{incident_id}", headers=operator)).json()
    assert life["stage"] == "on_scene"
    assert next(s for s in life["steps"] if s["key"] == "controlled")["state"] == "current"
    unit_states = {s["key"]: s["state"] for s in life["units"][0]["steps"]}
    assert unit_states["on_scene"] == "done" and unit_states["left_scene"] == "current"

    # The incidents list: the same line, those out of scope left out.
    lines = await client.get(f"{URL}/incidents", params={"ids": incident_id}, headers=operator)
    assert lines.status_code == 200 and lines.json()[0]["steps"] == life["steps"]
    other = await client.get(f"{URL}/incidents", params={"ids": incident_id}, headers=staff(["operator"], 11))
    assert other.status_code == 200 and other.json() == []
    bad = await client.get(f"{URL}/incidents", params={"ids": "nope"}, headers=operator)
    assert bad.status_code == 422

    # The stages log in the three formats.
    csv = await client.get(f"{URL}/incidents/{incident_id}/export", params={"format": "csv"}, headers=operator)
    assert csv.status_code == 200 and "على المكان" in csv.content.decode("utf-8")
    xlsx = await client.get(f"{URL}/incidents/{incident_id}/export", params={"format": "xlsx"}, headers=operator)
    ws = load_workbook(io.BytesIO(xlsx.content)).active
    assert ws is not None and [c.value for c in ws[1]][:3] == ["الوقت", "المعني", "المرحلة"]
    pdf = await client.get(f"{URL}/incidents/{incident_id}/export", params={"format": "pdf"}, headers=operator)
    assert pdf.content.startswith(b"%PDF-")

    # Closed: the line is frozen, nothing awaited any more.
    assert (await client.post(status, json={"status": "released"}, headers=operator)).status_code == 200
    close = {"outcome": "resolved", "summary": "أُخمد الحريق دون إصابات"}
    r = await client.post(f"/api/v1/staff/incidents/{incident_id}/close", json=close, headers=staff(["ops_manager"]))
    assert r.status_code == 200, r.text
    life = (await client.get(f"{URL}/incidents/{incident_id}", headers=operator)).json()
    assert life["closed"] and life["stage"] == "closed"
    assert not [s for s in life["steps"] if s["state"] == "current"]
    assert not [s for u in life["units"] for s in u["steps"] if s["state"] == "current"]


async def test_the_team_leader_sees_the_report_and_the_team(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, _ = await new_incident(client, staff, {**_place(), "accuracy_m": 10.0})
    leader, resource = await _on_shift(client, staff)
    operator = staff(["operator"], SFAX)
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "إسعاف"},
        headers=operator,
    )
    mine = r.json()["id"]
    r = await leader.get(f"/missions/{mine}/life")
    assert r.status_code == 200, r.text
    assert r.json()["partners"] is None and [u["assignment_id"] for u in r.json()["units"]] == [mine]
    stranger, _ = await _on_shift(client, staff)
    assert (await stranger.get(f"/missions/{mine}/life")).status_code == 404


async def test_the_administrator_hides_a_part_or_the_whole_idea(client: httpx.AsyncClient, staff: Staff) -> None:
    incident_id, _, operator = await _intervention(client, staff)
    path = f"{URL}/incidents/{incident_id}"
    r = await rule(
        client, staff, feature_key="incidents.life_units", effect="hide", target_kind="role", target="operator"
    )
    assert r.status_code == 201, r.text
    try:
        life = (await client.get(path, headers=operator)).json()
        assert life["units"] == [] and life["steps"]
        # Another role still sees them.
        assert (await client.get(path, headers=staff(["ops_manager"], SFAX))).json()["units"]
    finally:
        await revoke(client, staff, r.json()["id"])
    r = await rule(client, staff, feature_key="idea.report_life", effect="hide", target_kind="role", target="operator")
    assert r.status_code == 201, r.text
    try:
        assert (await client.get(path, headers=operator)).status_code == 403
        # The incident itself, and its times, stay as they were.
        incident = await client.get(f"/api/v1/staff/incidents/{incident_id}", headers=operator)
        assert incident.status_code == 200 and incident.json()["assignments"]
    finally:
        await revoke(client, staff, r.json()["id"])
    assert (await client.get(path, headers=operator)).status_code == 200


async def test_the_large_screen_draws_the_line_unless_stopped(client: httpx.AsyncClient, staff: Staff) -> None:
    from app.core.db import get_system_sessionmaker
    from app.modules.screens import service as screens

    incident_id, _, _ = await _intervention(client, staff)
    board = [{"id": incident_id}]
    async with get_system_sessionmaker()() as s:
        await screens._life(s, board)
    assert [st["key"] for st in board[0]["life"]] == list(domain.LIFE)
    r = await rule(
        client, staff, feature_key="incidents.life_screen", effect="hide", target_kind="everyone", target="*"
    )
    assert r.status_code == 201, r.text
    try:
        board = [{"id": incident_id}]
        async with get_system_sessionmaker()() as s:
            await screens._life(s, board)
        assert "life" not in board[0]
    finally:
        await revoke(client, staff, r.json()["id"])
