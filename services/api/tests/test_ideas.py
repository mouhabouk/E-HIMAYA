"""Every axis in the administrator's hands (Yamen 2026-11-15/16, docs/phase-ax/design-ax.md): every delivered idea of
the request tracker, every page of the catalogue and every background loop belongs to an axis or to the base of the
platform; an axis hidden for some closes their screens only, stopped for everyone it stops everywhere, its loops too."""

import asyncio
import importlib.util
import re
import uuid
from collections.abc import Callable
from pathlib import Path
from typing import Any

import httpx
import pytest
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.modules.features import ideas, registry, service
from app.modules.features.loops import gated
from tests.test_features import admin, revoke, rule

Staff = Callable[..., dict[str, str]]
ROOT = Path(__file__).resolve().parents[3]
URL = "/api/v1/staff/features"
DELIVERED = {"done", "approved", "review"}


def _tracker() -> list[dict[str, Any]]:
    spec = importlib.util.spec_from_file_location("tracker_requests", ROOT / "scripts/tracking/requests.py")
    assert spec is not None and spec.loader is not None
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    rows: list[dict[str, Any]] = module.R
    return rows


def test_every_delivered_idea_of_the_tracker_is_an_axis_or_the_base() -> None:
    placed = {c for i in ideas.IDEAS for c in i.codes} | set(ideas.CORE_CODES) | set(ideas.NOT_FEATURE)
    missing = [
        (r["code"], r["title"])
        for r in _tracker()
        if r["status"] in DELIVERED and r["g"] != "deliv" and r["code"] not in placed
    ]
    # A new idea joins features/ideas.py (its pages, tabs, buttons, loops and layers) before it is merged.
    assert missing == []


def test_every_page_and_loop_belongs_to_one_axis_or_the_base() -> None:
    import app.main

    reg = registry.get()
    owner: dict[str, str] = {}
    for idea in ideas.IDEAS:
        assert idea.key == idea.key.lower() and re.fullmatch(r"[a-z_]+", idea.key), idea.key
        for key in idea.features:
            assert key in reg.features and reg.features[key].kind in ("page", "tab", "button"), key
            assert key not in owner, (key, owner.get(key), idea.key)
            owner[key] = idea.key
    pages = [k for k in reg.order if reg.features[k].kind == "page"]
    for page in pages:
        assert (page in owner) != (page in ideas.CORE_PAGES), page
    # The permissions themselves are never an axis (no lock-out).
    assert "permissions" not in owner and "systems" not in owner

    loops = {name for name, _ in app.main.WORKER_LOOPS}
    in_ideas = {loop for i in ideas.IDEAS for loop in i.loops}
    assert in_ideas <= loops and set(ideas.CORE_LOOPS) <= loops
    assert loops == in_ideas | set(ideas.CORE_LOOPS) and not in_ideas & set(ideas.CORE_LOOPS)


def test_every_layer_of_an_axis_is_a_layer_of_the_interactive_map() -> None:
    page = (ROOT / "apps/dashboard/src/pages/MapPage.tsx").read_text(encoding="utf-8")
    drawn = set(re.findall(r'extra\(\s*"([A-Za-z-]+)"', page))
    assert len(drawn) >= 20
    for idea in ideas.IDEAS:
        assert set(idea.layers) <= drawn, (idea.key, set(idea.layers) - drawn)


def test_the_chain_of_a_feature_reaches_its_axis() -> None:
    reg = registry.get()
    keys = [f.key for f in reg.chain("field_missions.address_warnings")]
    assert keys[:2] == ["field_missions.address_warnings", "field_missions"]
    assert "idea.address_warnings" in keys and "idea.field_app" in keys
    assert [f.key for f in reg.chain("idea.exposure")] == ["idea.exposure"]
    # The safety buttons stay outside every decision to hide (the SOS, the report, the crew's alerts).
    assert not service.decide(
        service.Principal("x", service.Realm.STAFF, frozenset()),
        reg.chain("field_missions.alerts"),
        "POST",
        [_rule("idea.field_app")],
        service.datetime.now(service.UTC),
    ).hidden


def _rule(key: str, kind: str = "everyone") -> service.Rule:
    return service.Rule(uuid.uuid4(), key, "hide", kind, "*", None, None, None)  # type: ignore[arg-type]


def test_off_needs_everyone_in_every_gouvernorat() -> None:
    now = service.datetime.now(service.UTC)
    assert service.off_in("par", [_rule("idea.par")], now)
    assert service.off_in("field_par.check", [_rule("idea.par")], now)
    assert not service.off_in("par", [_rule("idea.par", "role")], now)
    assert not service.off_in("coastal", [_rule("idea.par")], now)


async def test_an_axis_hidden_for_a_role_then_stopped_for_everyone(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = staff(["operator"], gouvernorat=61)
    manager = staff(["ops_manager"], gouvernorat=61)
    assert (await client.get("/api/v1/staff/liaison/bodies", headers=operator)).status_code == 200
    r = await rule(client, staff, feature_key="idea.liaison", effect="hide", target_kind="role", target="operator")
    assert r.status_code == 201, r.text
    for_role = r.json()
    r = await client.get("/api/v1/staff/liaison/bodies", headers=operator)
    assert (r.status_code, r.json()["detail"]) == (403, "feature_hidden")
    assert (await client.get("/api/v1/staff/liaison/bodies", headers=manager)).status_code == 200
    assert not await service.off("idea.liaison")
    listed = {i["key"]: i for i in (await client.get(f"{URL}/ideas", headers=admin(staff))).json()["ideas"]}
    assert listed["liaison"]["state"] == "hidden" and listed["liaison"]["rule_ids"] == [for_role["id"]]
    mine = (await client.get(f"{URL}/mine", headers=operator)).json()
    assert "liaison" in mine["hidden"]

    r = await rule(client, staff, feature_key="idea.liaison", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    for_all = r.json()
    try:
        assert (await client.get("/api/v1/staff/liaison/bodies", headers=manager)).status_code == 403
        assert await service.off("idea.liaison") and await service.off("liaison")
        listed = {i["key"]: i for i in (await client.get(f"{URL}/ideas", headers=admin(staff))).json()["ideas"]}
        assert listed["liaison"]["state"] == "off"
    finally:
        await revoke(client, staff, for_all["id"])
        await revoke(client, staff, for_role["id"])
    assert (await client.get("/api/v1/staff/liaison/bodies", headers=operator)).status_code == 200
    assert not await service.off("idea.liaison")


async def test_the_axes_list_names_the_base(client: httpx.AsyncClient, staff: Staff) -> None:
    r = await client.get(f"{URL}/ideas", headers=admin(staff))
    assert r.status_code == 200, r.text
    body = r.json()
    assert len(body["ideas"]) == len(ideas.IDEAS)
    assert {"permissions", "citizen_reports"} <= {c["key"] for c in body["core_pages"]}
    exposure = next(i for i in body["ideas"] if i["key"] == "exposure")
    assert {p["key"] for p in exposure["parts"]} == {"axes.exposure_view", "axes.exposure"}
    assert exposure["layers"] == ["exposure"]
    operator = staff(["operator"], gouvernorat=61)
    assert (await client.get(f"{URL}/ideas", headers=operator)).status_code == 403


async def test_a_loop_stops_and_starts_again_with_its_axis(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    runs: list[str] = []

    async def loop(_: async_sessionmaker[AsyncSession]) -> None:
        runs.append("start")
        try:
            await asyncio.Event().wait()
        finally:
            runs.append("stop")

    sm: Any = None
    assert gated("outbox-relay", loop) is loop
    runner = asyncio.create_task(gated("programmes", loop, check_s=0.05)(sm))
    try:
        await asyncio.sleep(0.2)
        assert runs == ["start"]
        r = await rule(client, staff, feature_key="idea.programmes", effect="hide", target_kind="everyone", target="*")
        assert r.status_code == 201, r.text
        await asyncio.sleep(0.3)
        assert runs == ["start", "stop"]
        await revoke(client, staff, r.json()["id"])
        await asyncio.sleep(0.3)
        assert runs == ["start", "stop", "start"]
    finally:
        runner.cancel()
        with pytest.raises(asyncio.CancelledError):
            await runner
    assert runs[-1] == "stop"
