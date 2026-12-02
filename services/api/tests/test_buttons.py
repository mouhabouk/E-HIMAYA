"""قاعدة الأزرار (Yamen 2026-11-19; app/modules/features/buttons.py): every page of the catalogue states its four
buttons, search, update, add and delete (or archive), each held by a catalogue key the administrator reveals or
withholds, or not applicable with its reason; the gaps left are counted and only go down."""

import importlib.util
from collections import Counter
from pathlib import Path

from app.modules.features import buttons, registry


def _reg() -> registry.Registry:
    import app.main  # noqa: F401  (installs the registry from the routes)

    return registry.get()


def test_every_page_of_the_catalogue_states_its_four_buttons() -> None:
    reg = _reg()
    pages = {k for k in reg.order if reg.features[k].kind == "page"}
    # A new page gives its row in buttons.py: its search, update, add and delete, or the reason one does not apply.
    assert sorted(pages - set(buttons.BUTTONS)) == []
    assert sorted(set(buttons.BUTTONS) - pages) == []


def test_every_button_is_a_key_the_administrator_holds() -> None:
    reg = _reg()
    wrong: list[tuple[str, str, str]] = []
    for page, slots in buttons.BUTTONS.items():
        assert len(slots) == len(buttons.SLOTS), page
        for name, slot in zip(buttons.SLOTS, slots, strict=True):
            kind, rest = buttons.parse(slot)
            if kind in ("k", "ui"):
                feature = reg.features.get(rest)
                if feature is None or feature.kind not in ("button", "tab"):
                    wrong.append((page, name, slot))
            elif kind == "na":
                if not rest.strip():
                    wrong.append((page, name, "na without a reason"))
            elif kind not in ("nokey", "miss"):
                wrong.append((page, name, slot))
    assert wrong == []


def test_the_gaps_only_go_down() -> None:
    left = buttons.gaps()
    # A fixed gap lowers GAPS in buttons.py; a new page cannot add one without a written reason.
    assert len(left) == buttons.GAPS, f"GAPS = {len(left)}"


def test_each_button_has_its_own_key() -> None:
    # Four keys per page (Yamen 2026-11-19): update, add and delete share a key only where one route does both.
    shared = sorted(
        (page, key)
        for page, slots in buttons.BUTTONS.items()
        for key, n in Counter(buttons.parse(s)[1] for s in slots[1:] if buttons.parse(s)[0] == "k").items()
        if n > 1 and key not in buttons.SHARED
    )
    assert shared == []


def test_the_screens_hide_the_buttons_the_administrator_withholds() -> None:
    # A button held by a key is hidden by its screen when the key is withheld (data-feature="<key>" on the dashboard,
    # shows('<key>') in the apps); the buttons left are counted in buttons.UNHIDDEN and only go down.
    path = Path(__file__).resolve().parents[3] / "scripts" / "buttons_audit.py"
    spec = importlib.util.spec_from_file_location("buttons_audit", path)
    assert spec is not None and spec.loader is not None
    audit = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(audit)
    left = sorted((r["key"], c["rest"]) for r in audit.rows() for c in r["cells"] if c["hides"] is False)
    assert len(left) == buttons.UNHIDDEN, left


def test_each_button_holds_its_own_routes() -> None:
    # Batch 5 (Yamen 2026-11-19): the administration pages' add, update and delete hold their own routes, so hiding a
    # key refuses its route on the server too (and not only the button on the screen).
    reg = _reg()
    owners = {
        ("POST", "/layers"): "layers.add",
        ("PATCH", "/layers/{key}/features/{feature_id}"): "layers.edit",
        ("DELETE", "/layers/{key}"): "layers.delete",
        ("POST", "/accounts"): "accounts.add",
        ("PATCH", "/accounts/{account_id}"): "accounts.edit",
        ("POST", "/break-glass"): "break_glass.add",
        ("POST", "/break-glass/{grant_id}/revoke"): "break_glass.delete",
        ("POST", "/features/rules"): "permissions.add",
        ("PATCH", "/features/profiles/{profile_id}"): "permissions.edit",
        ("POST", "/features/rules/{rule_id}/revoke"): "permissions.delete",
        ("POST", "/features/systems/{key}/grant"): "systems.edit",
        # Batch 6: the citizen app.
        ("PUT", "/@public/me/volunteer"): "citizen_volunteer.edit",
        ("DELETE", "/@public/me/volunteer"): "citizen_volunteer.delete",
        ("PUT", "/@public/me/doctor"): "citizen_doctor.edit",
        ("DELETE", "/@public/me/doctor"): "citizen_doctor.delete",
        ("POST", "/@public/coastal/beaches/{feature_id}/presence"): "citizen_beaches.add",
        ("POST", "/@public/contact"): "citizen_contact.add",
        # Batch 7: the portal of the institutions.
        ("PUT", "/@public/orgs/{org_id}"): "portal_org.edit",
        ("POST", "/@public/orgs"): "portal_org.add",
        ("PUT", "/@public/orgs/{org_id}/team/{item_id}"): "portal_team.edit",
        ("POST", "/@public/orgs/{org_id}/team"): "portal_team.add",
        ("DELETE", "/@public/orgs/{org_id}/team/{item_id}"): "portal_team.delete",
        ("PUT", "/@public/orgs/{org_id}/hazmat/{item_id}"): "portal_hazmat.edit",
        ("POST", "/@public/orgs/{org_id}/hazmat"): "portal_hazmat.add",
        ("DELETE", "/@public/orgs/{org_id}/hazmat/{item_id}"): "portal_hazmat.delete",
        ("PUT", "/@public/orgs/{org_id}/equipment/{item_id}"): "portal_equipment.edit",
        ("POST", "/@public/orgs/{org_id}/equipment"): "portal_equipment.add",
        ("DELETE", "/@public/orgs/{org_id}/equipment/{item_id}"): "portal_equipment.delete",
        ("PUT", "/@public/orgs/{org_id}/features/{item_id}"): "portal_map.edit",
        ("POST", "/@public/orgs/{org_id}/features"): "portal_map.add",
        ("DELETE", "/@public/orgs/{org_id}/features/{item_id}"): "portal_map.delete",
        ("PUT", "/@public/orgs/{org_id}/documents/{doc_id}"): "portal_documents.edit",
        ("POST", "/@public/orgs/{org_id}/documents"): "portal_documents.add",
        ("DELETE", "/@public/orgs/{org_id}/documents/{doc_id}"): "portal_documents.delete",
        ("PUT", "/@public/orgs/{org_id}/members/{user_id}"): "portal_members.edit",
        ("POST", "/@public/orgs/{org_id}/invitations"): "portal_members.add",
        ("DELETE", "/@public/orgs/{org_id}/invitations/{invitation_id}"): "portal_members.delete",
        ("POST", "/@public/orgs/{org_id}/activities"): "portal_activities.add",
        ("DELETE", "/@public/orgs/{org_id}/activities/{item_id}"): "portal_activities.delete",
        ("POST", "/@public/orgs/{org_id}/certificate"): "portal_certificate.add",
        ("PUT", "/@public/orgs/{org_id}/hospitals/{hospital_id}"): "portal_hospitals.edit",
        ("POST", "/@public/orgs/{org_id}/hospitals"): "portal_hospitals.add",
        ("POST", "/@public/orgs/{org_id}/hospitals/{hospital_id}/archive"): "portal_hospitals.delete",
        ("POST", "/@public/orgs/{org_id}/prevention/reservations/{reservation_id}/response"): "portal_prevention.edit",
        ("POST", "/@public/orgs/{org_id}/prevention/visits"): "portal_prevention.add",
        ("POST", "/@public/orgs/{org_id}/prevention/visits/{visit_id}/cancel"): "portal_prevention.delete",
        ("POST", "/@public/orgs/{org_id}/prealerts/{prealert_id}/decision"): "portal_prealerts.edit",
        ("POST", "/@public/orgs/{org_id}/camera-requests"): "portal_cameras.add",
        ("POST", "/@public/orgs/{org_id}/camera-requests/{request_id}/withdraw"): "portal_cameras.delete",
        # Leaving an institution stays open: removing another member is held in the handler.
        ("DELETE", "/@public/orgs/{org_id}/members/{user_id}"): "portal_members",
    }
    assert {route: reg.owner(*route) for route in owners} == owners
    # Every route a button names is a route of the API (a typo would guard nothing).
    known = set(reg.routes)
    for key in {k for k in owners.values() if "." in k}:
        for route in reg.features[key].routes:
            method, _, path = route.partition(" ")
            assert (method, path) in known, (key, route)
