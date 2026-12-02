"""Who sees what (Yamen 2026-11-17, additions/34-visibility-audiences): the finer elements of a page (a column, a card,
a list item), the groups of agents a rule reaches (a centre, a team, a named list), the ladder of precedence with its
exceptions, and the two questions of the permissions page (who sees this element, what does this agent see)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime

import httpx

from app.core.security import Principal, Realm, Role
from app.modules.features import registry, service
from tests.test_features import admin, revoke, rule

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/features"
PHONE = "reports.col_reporter_phone"
NOW = datetime.now(UTC)


def _r(
    key: str,
    effect: str,
    kind: str,
    target: str = "*",
    gouvernorat: int | None = None,
    members: frozenset[str] = frozenset(),
) -> service.Rule:
    return service.Rule(
        uuid.uuid4(),
        key,
        effect,  # type: ignore[arg-type]
        kind,  # type: ignore[arg-type]
        target,
        gouvernorat,
        None,
        None,
        None,
        members,
    )


def _who(
    subject: str = "karim", roles: frozenset[Role] = frozenset({Role.OPERATOR}), code: int | None = 11
) -> Principal:
    return Principal(subject, Realm.STAFF, roles, code)


def _hidden(who: Principal, key: str, rules: list[service.Rule]) -> bool:
    return service.decide(who, registry.get().chain(key), "GET", rules, NOW).hidden


def test_the_finer_elements_are_in_the_catalogue() -> None:
    reg = registry.get()
    phone = reg.features[PHONE]
    assert (phone.kind, phone.page, phone.value) == ("column", "reports", "reporter.phone")
    # A finer element inherits its page's flags: the reporter's phone is personal data.
    assert "personal" in phone.flags and phone.act_as is None
    assert reg.features["home.card_high_priority"].kind == "card"
    categories = {f.value for f in reg.items("report_category")}
    # SOS is never withheld (the safety ceiling); every other category is an item.
    assert "sos" not in categories and {"fire", "flood", "chemical_leak"} <= categories
    assert {f.value for f in reg.items("org_kind")} >= {"health", "industrial", "religious"}
    assert [f.key for f in reg.chain(PHONE)][:2] == [PHONE, "reports"]


def test_the_ladder_the_strongest_step_decides() -> None:
    karim = _who()
    hide_role = _r(PHONE, "hide", "role", "operator")
    show_list = _r(PHONE, "grant", "list", str(uuid.uuid4()), members=frozenset({"karim"}))
    hide_user = _r(PHONE, "hide", "user", "karim")
    assert _hidden(karim, PHONE, [hide_role])
    # Shown to one agent though hidden from their role (a list is stronger than a role)…
    assert not _hidden(karim, PHONE, [hide_role, show_list])
    assert _hidden(_who("sami"), PHONE, [hide_role, show_list])
    # …and the reverse: the account's own rule is stronger than its list.
    assert _hidden(karim, PHONE, [hide_role, show_list, hide_user])
    # A team is stronger than a centre, a centre than a role in the gouvernorat, which is stronger than the role.
    centre = _r(PHONE, "hide", "centre", str(uuid.uuid4()), members=frozenset({"karim"}))
    team = _r(PHONE, "grant", "team", str(uuid.uuid4()), members=frozenset({"karim"}))
    assert _hidden(karim, PHONE, [centre])
    assert not _hidden(karim, PHONE, [centre, team])
    role_here = _r(PHONE, "grant", "role", "operator", gouvernorat=11)
    assert not _hidden(karim, PHONE, [hide_role, role_here])
    assert _hidden(_who(code=21), PHONE, [hide_role, role_here])
    # On the same step a hiding wins over a showing.
    other_list = _r(PHONE, "hide", "list", str(uuid.uuid4()), members=frozenset({"karim"}))
    assert _hidden(karim, PHONE, [show_list, other_list])


def test_everyone_in_a_gouvernorat_and_the_exceptions() -> None:
    sfax = _r("reports.cat_drowning", "hide", "everyone", gouvernorat=61)
    assert _hidden(_who(code=61), "reports.cat_drowning", [sfax])
    assert not _hidden(_who(code=11), "reports.cat_drowning", [sfax])
    # A finer element hidden for everyone is a hiding the exceptions open (here a centre).
    everyone = _r("reports.cat_chemical_leak", "hide", "everyone")
    centre = _r("reports.cat_chemical_leak", "grant", "centre", str(uuid.uuid4()), members=frozenset({"chem"}))
    assert _hidden(_who(), "reports.cat_chemical_leak", [everyone, centre])
    assert not _hidden(_who("chem"), "reports.cat_chemical_leak", [everyone, centre])


def test_stopped_for_everyone_has_no_exception() -> None:
    stop = _r("reports", "hide", "everyone")
    mine = _r("reports", "grant", "user", "karim")
    assert _hidden(_who(), "reports", [stop, mine])
    # A hidden page hides its finer elements, whatever they are granted.
    assert _hidden(_who(), PHONE, [stop, _r(PHONE, "grant", "user", "karim")])
    why = service.explain(_who(), "reports", [stop, mine], NOW)
    assert (why.visible, why.cause, why.on) == (False, "stopped", "reports")


def test_explain_names_the_step_and_the_conflict() -> None:
    show = _r(PHONE, "grant", "list", "l1", members=frozenset({"karim"}))
    hide = _r(PHONE, "hide", "list", "l2", members=frozenset({"karim"}))
    why = service.explain(_who(), PHONE, [show, hide], NOW)
    assert (why.visible, why.cause, why.level, why.conflict, why.rule_id) == (False, "rule", "list", True, hide.id)
    why = service.explain(_who(), PHONE, [show, _r(PHONE, "hide", "role", "operator")], NOW)
    assert (why.visible, why.level, why.effect) == (True, "list", "grant")
    assert service.explain(_who(), PHONE, [], NOW).cause == "default"
    # The safety base is never hidden.
    assert service.explain(_who(), "field_missions.alerts", [_r("idea.field_app", "hide", "everyone")], NOW).visible


# ---------------------------------------------------------------- through the API (database)


async def test_a_list_shows_a_column_hidden_from_its_role(client: httpx.AsyncClient, staff: Staff) -> None:
    karim = f"karim-{uuid.uuid4()}"
    r = await client.post(
        f"{URL}/audiences",
        json={"kind": "list", "name": f"[SIM] متابعة {karim[-6:]}", "members": [{"subject": karim, "name": "كريم م."}]},
        headers=admin(staff),
    )
    assert r.status_code == 201, r.text
    group = r.json()
    assert group["members"] == [{"subject": karim, "name": "كريم م."}] and group["rules"] == 0

    hide = await rule(client, staff, feature_key=PHONE, effect="hide", target_kind="role", target="operator")
    assert hide.status_code == 201, hide.text
    show = await rule(client, staff, feature_key=PHONE, effect="grant", target_kind="list", target=group["id"])
    assert show.status_code == 201, show.text
    assert show.json()["target_name"] == group["name"]
    try:
        mine = (await client.get(f"{URL}/mine", headers=staff(["operator"], sub=karim))).json()
        assert PHONE not in mine["hidden"]
        other = (await client.get(f"{URL}/mine", headers=staff(["operator"]))).json()
        assert PHONE in other["hidden"]

        who = (await client.get(f"{URL}/explain", params={"key": PHONE}, headers=admin(staff))).json()
        rows = {(row["kind"], row["target"]): row for row in who["rows"]}
        assert rows[("role", "operator")]["why"]["visible"] is False
        assert rows[("list", group["id"])]["why"] | {"rule_id": None} == {
            "key": PHONE,
            "visible": True,
            "cause": "rule",
            "on": PHONE,
            "rule_id": None,
            "level": "list",
            "effect": "grant",
            "conflict": False,
        }
        sees = (
            await client.get(
                f"{URL}/sees", params={"roles": "operator", "gouvernorat": 61, "subject": karim}, headers=admin(staff)
            )
        ).json()
        row = next(s for s in sees if s["key"] == PHONE)
        assert (row["visible"], row["by_role"], row["differs"], row["level"]) == (True, False, True, "list")

        # Out of the list, out of its rules at once.
        r = await client.put(
            f"{URL}/audiences/{group['id']}",
            json={"kind": "list", "name": group["name"], "members": []},
            headers=admin(staff),
        )
        assert r.status_code == 200, r.text
        assert r.json()["rules"] == 1
        mine = (await client.get(f"{URL}/mine", headers=staff(["operator"], sub=karim))).json()
        assert PHONE in mine["hidden"]
    finally:
        await revoke(client, staff, show.json()["id"])
        await revoke(client, staff, hide.json()["id"])


async def test_the_refusals_of_a_rule_for_a_group(client: httpx.AsyncClient, staff: Staff) -> None:
    r = await rule(client, staff, feature_key=PHONE, effect="grant", target_kind="team", target=str(uuid.uuid4()))
    assert (r.status_code, r.json()["detail"]) == (422, "unknown_audience")
    r = await client.post(
        f"{URL}/audiences",
        json={"kind": "list", "name": "[SIM] قائمة", "team_label": "أ", "members": []},
        headers=admin(staff),
    )
    assert (r.status_code, r.json()["detail"]) == (422, "team_label_needs_team")
    # Personal data never reaches a governor, even as a finer element.
    r = await rule(client, staff, feature_key=PHONE, effect="grant", target_kind="role", target="governor")
    assert (r.status_code, r.json()["detail"]) == (422, "ceiling")
    # Everyone in one gouvernorat: a hiding only.
    r = await rule(
        client, staff, feature_key=PHONE, effect="grant", target_kind="everyone", target="*", gouvernorat_code=61
    )
    assert r.status_code == 422
    # Only the national system administrator manages the groups.
    r = await client.get(f"{URL}/audiences", headers=staff(["operator"]))
    assert r.status_code == 403


async def test_a_card_and_a_category_withheld_from_a_role(client: httpx.AsyncClient, staff: Staff) -> None:
    operator = staff(["operator"], gouvernorat=61)
    card = await rule(
        client, staff, feature_key="home.card_high_priority", effect="hide", target_kind="role", target="operator"
    )
    category = await rule(
        client,
        staff,
        feature_key="reports.cat_drowning",
        effect="hide",
        target_kind="everyone",
        target="*",
        gouvernorat_code=61,
    )
    assert card.status_code == 201 and category.status_code == 201, (card.text, category.text)
    try:
        kpis = await client.get("/api/v1/staff/kpis", headers=operator)
        assert kpis.status_code == 200, kpis.text
        assert kpis.json()["high_priority"] is None and "drowning" not in kpis.json()["by_category"]
        mine = (await client.get(f"{URL}/mine", headers=operator)).json()
        assert {"home.card_high_priority", "reports.cat_drowning"} <= set(mine["hidden"])
        manager = await client.get("/api/v1/staff/kpis", headers=staff(["ops_manager"], gouvernorat=11))
        assert manager.json()["high_priority"] is not None
    finally:
        await revoke(client, staff, category.json()["id"])
        await revoke(client, staff, card.json()["id"])
