"""قاعدة الأزرار (Yamen 2026-11-19; app/modules/features/buttons.py): every page of the catalogue states its four
buttons, search, update, add and delete (or archive), each held by a catalogue key the administrator reveals or
withholds, or not applicable with its reason; the gaps left are counted and only go down."""

from collections import Counter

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
