"""The large centre screen, OS17 (additions/35-centre-screen): a television paired by a code without an agent's
sign-in, its board built from the platform's own data, what the room writes for it, its revocation, and the axis in
the administrator's hands."""

from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text

from app.core.db import get_system_sessionmaker
from app.modules.features import ideas, registry
from app.modules.screens import domain
from tests.test_crew import _on_shift
from tests.test_features import revoke, rule
from tests.test_incident_sites import _incident

Staff = Any
STAFF = "/api/v1/staff/screens"
DEVICE = "/api/v1/screen"


def test_codes_names_and_settings_without_the_database() -> None:
    code = domain.new_code()
    assert len(code) == 6 and set(code) <= set(domain.ALPHABET)
    assert domain.normalise_code(f" {code[:3].lower()}-{code[3:]} ") == code
    assert domain.normalise_code("K7Q-4M0") is None  # 0 is not in the alphabet
    assert domain.shown_code("K7Q4M2") == "K7Q-4M2"
    assert domain.fingerprint("a") != domain.fingerprint("b") and len(domain.fingerprint("a")) == 64
    assert domain.shown_name("محمد  الطرابلسي", "initials") == "م. الطرابلسي"
    assert domain.shown_name("محمد علي الطرابلسي", "full") == "محمد علي الطرابلسي"
    assert domain.shown_name("محمد الطرابلسي", "hidden") is None
    s = domain.ScreenSettings()
    assert s.pages == ["board", "map"] and s.lang == "ar" and s.ticker_theme == "navy" and s.programme
    assert domain.ScreenSettings(pages=["map", "map"]).pages == ["map"]
    with pytest.raises(ValueError):
        domain.ScreenSettings(seconds=5)
    with pytest.raises(ValueError):
        domain.ScreenSettings.model_validate({"ticker_theme": "pink"})
    assert set(domain.TICKER_THEMES) == {"navy", "red", "green", "purple", "teal", "amber", "night", "light"}
    assert domain.step_of("on_scene", True, False) == "left_scene"
    assert domain.step_of("on_scene", True, True) == "at_hospital"
    assert domain.text_in({"ar": "خبر", "fr": "Nouvelle"}, "fr") == "Nouvelle"
    assert domain.text_in({"ar": "خبر"}, "en") == "خبر"


def test_the_catalogue_and_the_axis_hold_the_screens() -> None:
    import app.main  # noqa: F401 - installs the registry

    reg = registry.get()
    idea = next(i for i in ideas.IDEAS if i.key == "centre_screen")
    assert "OS17" in idea.codes
    for key in idea.features:
        assert reg.features[key].page == "fleet"
    assert "idea.centre_screen" in [f.key for f in reg.chain(domain.DISPLAY_KEY)]
    # The television's own routes stay out of the catalogue: the axis decides for them.
    assert registry.relative("/api/v1/screen/board") is None


async def _pair(client: httpx.AsyncClient, staff: Staff, unit_id: str, **settings: Any) -> tuple[str, dict[str, Any]]:
    tv = await client.post(f"{DEVICE}/pairings", headers={"User-Agent": "Mozilla/5.0 (Linux; Android TV) Chrome"})
    assert tv.status_code == 201, tv.text
    pairing = tv.json()
    assert len(pairing["code"]) == 7 and pairing["code"][3] == "-"
    secret = {"X-Pairing-Secret": pairing["secret"]}
    waiting = await client.get(f"{DEVICE}/pairings/{pairing['id']}", headers=secret)
    assert waiting.json() == {"status": "waiting"}
    # Only the television holding the secret learns anything about its pairing.
    other = await client.get(f"{DEVICE}/pairings/{pairing['id']}", headers={"X-Pairing-Secret": "x" * 40})
    assert other.status_code == 404

    chief = staff(["field_commander"], 61)
    body = {
        "code": pairing["code"].lower(),
        "name": "[SIM] قاعة الانتظار",
        "content": "centre",
        "unit_id": unit_id,
        "settings": {"names": "initials", **settings},
    }
    # A room of another gouvernorat cannot take it; an operator does not pair.
    # (Row level security hides the other gouvernorat's centre: not found.)
    assert (await client.post(STAFF, json=body, headers=staff(["field_commander"], 11))).status_code == 404
    assert (await client.post(STAFF, json=body, headers=staff(["operator"], 61))).status_code == 403
    r = await client.post(STAFF, json=body, headers=chief)
    assert r.status_code == 201, r.text
    screen = r.json()
    assert screen["device_label"] == "Android TV" and not screen["online"]
    assert (await client.post(STAFF, json=body, headers=chief)).json()["detail"] == "screen_code_used"

    paired = (await client.get(f"{DEVICE}/pairings/{pairing['id']}", headers=secret)).json()
    assert paired["status"] == "paired" and paired["name"] == "[SIM] قاعة الانتظار"
    # The token is handed over once.
    assert (await client.get(f"{DEVICE}/pairings/{pairing['id']}", headers=secret)).json() == {"status": "expired"}
    return paired["token"], screen


async def test_pair_read_write_and_revoke(client: httpx.AsyncClient, staff: Staff) -> None:
    _, resource = await _on_shift(client, staff)
    unit_id = resource["unit_id"]
    token, screen = await _pair(client, staff, unit_id, ticker_theme="amber", lang="ar")
    tv = {"X-Screen-Token": token}

    assert (await client.get(f"{DEVICE}/board", headers={"X-Screen-Token": "nope"})).status_code == 401
    r = await client.get(f"{DEVICE}/board", headers=tv)
    assert r.status_code == 200, r.text
    board = r.json()
    assert board["screen"]["settings"]["ticker_theme"] == "amber"
    assert board["centre"]["id"] == unit_id
    # The satellite of the map page comes with the board: the television has no sign-in for the staff basemap.
    assert board["basemap"]["source"] == "open" and board["basemap"]["satellite"]["tiles"]
    mine = next(v for v in board["vehicles"] if v["id"] == resource["id"])
    assert mine["state"] == "ready" and mine["crew"] == 4 and mine["leader"] == "س. الطرابلسي"
    assert set(board["duty"]["availability"]) >= {"on_duty", "rest", "leave"}
    assert board["states"]["ready"] >= 1 and "retired" not in board["states"]

    # The room orders the vehicle: the board shows the step and the «خروج» banner.
    iid = await _incident(client, staff, {"lat": 34.741, "lon": 10.761}, "fire")
    a = await client.post(
        f"/api/v1/staff/incidents/{iid}/assignments",
        json={"resource_id": resource["id"], "order": "[SIM] التوجه فورا"},
        headers=staff(["operator"], 61),
    )
    assert a.status_code == 201, a.text
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    mine = next(v for v in board["vehicles"] if v["id"] == resource["id"])
    assert mine["state"] == "assigned" and mine["step"] == "ordered" and mine["incident_id"] == iid
    assert any(resource["label"] in d["vehicles"] for d in board["dispatch"])
    incident = next(i for i in board["incidents"] if i["id"] == iid)
    assert incident["category"] == "fire" and incident["vehicles"][0]["label"] == resource["label"]
    # Never a reporter, a phone or the room's free text on a screen.
    assert set(incident) == {
        "id",
        "category",
        "classification",
        "severity",
        "level",
        "opened_at",
        "delegation",
        "vehicles",
        "position",
        "life",  # OS25: the report's stages, times only.
    }

    # What the room writes: a card and a handover line, in the screen's language; a withdrawn one leaves.
    operator = staff(["operator"], 61)
    card = await client.post(
        f"{STAFF}/items",
        json={"kind": "pinned", "text": {"ar": "[SIM] نقطة التزود بالماء بالميناء معطلة"}, "unit_id": unit_id},
        headers=operator,
    )
    assert card.status_code == 201, card.text
    line = await client.post(
        f"{STAFF}/items",
        json={
            "kind": "handover",
            "text": {"ar": "[SIM] تسليم: الصهريج يحتاج تعبئة", "fr": "[SIM] Relève : citerne à remplir"},
            "gouvernorat_code": 61,
            "ends_at": (datetime.now(UTC) + timedelta(hours=8)).isoformat(),
        },
        headers=operator,
    )
    assert line.status_code == 201, line.text
    assert (
        await client.post(
            f"{STAFF}/items", json={"kind": "news", "text": {"ar": "x"}, "gouvernorat_code": 11}, headers=operator
        )
    ).status_code == 403
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    assert any(p["id"] == card.json()["id"] for p in board["pinned"])
    assert any(t["id"] == line.json()["id"] and t["kind"] == "handover" for t in board["ticker"])

    # The room agent changes the settings (language, colours of the bar).
    r = await client.patch(
        f"{STAFF}/{screen['id']}",
        json={"version": screen["version"], "settings": {"lang": "fr", "ticker_theme": "night"}},
        headers=operator,
    )
    assert r.status_code == 200, r.text
    assert (
        await client.patch(
            f"{STAFF}/{screen['id']}", json={"version": screen["version"], "name": "x"}, headers=operator
        )
    ).json()["detail"] == "version_conflict"
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    assert board["screen"]["settings"]["ticker_theme"] == "night"
    assert next(t for t in board["ticker"] if t["id"] == line.json()["id"])["text"].startswith("[SIM] Relève")

    listed = (await client.get(STAFF, headers=operator)).json()
    assert any(s["id"] == screen["id"] and s["online"] for s in listed)
    assert all(s["gouvernorat_code"] == 61 for s in listed)
    preview = await client.get(f"{STAFF}/{screen['id']}/board", headers=operator)
    assert preview.status_code == 200 and preview.json()["screen"]["id"] == screen["id"]

    assert (await client.delete(f"{STAFF}/items/{card.json()['id']}", headers=operator)).status_code == 204
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    assert all(p["id"] != card.json()["id"] for p in board["pinned"])

    # «سحب الربط»: the token stops at once.
    assert (await client.delete(f"{STAFF}/{screen['id']}", headers=staff(["field_commander"], 61))).status_code == 204
    assert (await client.get(f"{DEVICE}/board", headers=tv)).json()["detail"] == "screen_unpaired"
    async with get_system_sessionmaker()() as s:
        row = (
            await s.execute(
                text("SELECT token_hash, revoked_at FROM ops.display_screen WHERE id = :i"), {"i": screen["id"]}
            )
        ).one()
    assert row.token_hash is None and row.revoked_at is not None


async def test_an_expired_code_is_refused(client: httpx.AsyncClient, staff: Staff) -> None:
    _, resource = await _on_shift(client, staff)
    tv = (await client.post(f"{DEVICE}/pairings")).json()
    async with get_system_sessionmaker()() as s, s.begin():
        await s.execute(
            text("UPDATE ops.display_pairing SET expires_at = now() - interval '1 minute' WHERE id = :i"),
            {"i": tv["id"]},
        )
    r = await client.post(
        STAFF,
        json={"code": tv["code"], "name": "[SIM] شاشة", "unit_id": resource["unit_id"]},
        headers=staff(["ops_manager"], 61),
    )
    assert r.json()["detail"] == "screen_code_unknown"
    state = await client.get(f"{DEVICE}/pairings/{tv['id']}", headers={"X-Pairing-Secret": tv["secret"]})
    assert state.json() == {"status": "expired"}
    bad = await client.post(
        STAFF,
        json={"code": "ABC-12", "name": "[SIM] شاشة", "unit_id": resource["unit_id"]},
        headers=staff(["ops_manager"], 61),
    )
    assert bad.status_code == 422


async def test_the_axis_stops_every_screen_and_keeps_them(client: httpx.AsyncClient, staff: Staff) -> None:
    _, resource = await _on_shift(client, staff)
    token, screen = await _pair(client, staff, resource["unit_id"])
    tv = {"X-Screen-Token": token}
    # Hidden for everyone in another gouvernorat: this one still shows.
    r = await rule(
        client,
        staff,
        feature_key="fleet.screens_display",
        effect="hide",
        target_kind="everyone",
        target="*",
        gouvernorat_code=11,
    )
    assert r.status_code == 201, r.text
    elsewhere = r.json()["id"]
    try:
        assert (await client.get(f"{DEVICE}/board", headers=tv)).status_code == 200
    finally:
        await revoke(client, staff, elsewhere)

    r = await rule(client, staff, feature_key="idea.centre_screen", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    stopped = r.json()["id"]
    try:
        assert (await client.get(f"{DEVICE}/board", headers=tv)).json()["detail"] == "screen_stopped"
        assert (await client.post(f"{DEVICE}/pairings")).json()["detail"] == "screen_stopped"
        assert (await client.get(STAFF, headers=staff(["operator"], 61))).json()["detail"] == "feature_hidden"
    finally:
        await revoke(client, staff, stopped)
    # Shown again: the same device reads again, nothing was lost.
    assert (await client.get(f"{DEVICE}/board", headers=tv)).status_code == 200
    await client.delete(f"{STAFF}/{screen['id']}", headers=staff(["ops_manager"], 61))


def test_the_builtin_kinds() -> None:
    keys = [k[0] for k in domain.BUILTIN_KINDS]
    assert keys[:5] == ["central_directive", "alert", "handover", "leader_instruction", "director_instruction"]
    assert {k[0]: k[2] for k in domain.BUILTIN_KINDS}["pinned"] == "pinned"
    assert all(k[3] in domain.TONES and k[4] in domain.ICONS for k in domain.BUILTIN_KINDS)


async def test_kinds_and_updating_a_line(client: httpx.AsyncClient, staff: Staff) -> None:
    """«المحور»: a manager adds a kind; the room writes a line under it, corrects it, and the screen shows its label."""
    _, resource = await _on_shift(client, staff)
    token, _ = await _pair(client, staff, resource["unit_id"])
    tv = {"X-Screen-Token": token}
    operator, manager = staff(["operator"], 61), staff(["ops_manager"], 61)

    listed = (await client.get(f"{STAFF}/kinds", headers=operator)).json()
    assert [k["key"] for k in listed][:5] == [
        "central_directive",
        "alert",
        "handover",
        "leader_instruction",
        "director_instruction",
    ]
    assert listed[0]["urgent"] and listed[0]["gouvernorat_code"] is None

    body = {"name": {"ar": "[SIM] حالة الطرقات", "fr": "État des routes"}, "tone": "amber", "icon": "map"}
    assert (await client.post(f"{STAFF}/kinds", json=body, headers=operator)).status_code == 403
    r = await client.post(f"{STAFF}/kinds", json=body, headers=manager)
    assert r.status_code == 201, r.text
    roads = r.json()
    assert roads["key"].startswith("k_") and roads["place"] == "ticker" and not roads["builtin"]
    assert roads["sort"] > max(k["sort"] for k in listed)

    line = await client.post(
        f"{STAFF}/items",
        json={"kind": "leader_instruction", "text": {"ar": "[SIM] تفقد المعدات قبل 18:00"}, "gouvernorat_code": 61},
        headers=operator,
    )
    assert line.status_code == 201, line.text
    item = line.json()
    assert (await client.post(f"{STAFF}/items", json={"kind": "nope_x", "text": {"ar": "x"}}, headers=operator)).json()[
        "detail"
    ] == "screen_kind_unknown"

    # «تحيين»: the text and the kind change, the version moves, a stale version is refused.
    r = await client.patch(
        f"{STAFF}/items/{item['id']}",
        json={"version": item["version"], "kind": roads["key"], "text": {"ar": "[SIM] الطريق الجهوية 13 مغلقة"}},
        headers=operator,
    )
    assert r.status_code == 200, r.text
    assert r.json()["version"] == item["version"] + 1 and r.json()["updated_at"]
    stale = await client.patch(f"{STAFF}/items/{item['id']}", json={"version": item["version"]}, headers=operator)
    assert stale.json()["detail"] == "version_conflict"

    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    shown = next(t for t in board["ticker"] if t["id"] == item["id"])
    assert shown["text"] == "[SIM] الطريق الجهوية 13 مغلقة"
    assert shown["label"] == "[SIM] حالة الطرقات" and shown["tone"] == "amber" and shown["icon"] == "map"

    # A kind set aside takes no new line; the lines already written under it stay.
    r = await client.patch(
        f"{STAFF}/kinds/{roads['key']}", json={"version": roads["version"], "active": False}, headers=manager
    )
    assert r.status_code == 200 and not r.json()["active"]
    again = await client.post(
        f"{STAFF}/items", json={"kind": roads["key"], "text": {"ar": "x"}, "gouvernorat_code": 61}, headers=operator
    )
    assert again.json()["detail"] == "screen_kind_unknown"


async def test_each_gouvernorat_keeps_its_axes_and_the_central_room_sends_to_some_or_all(
    client: httpx.AsyncClient, staff: Staff
) -> None:
    """Yamen 2026-11-17: each gouvernorat handles its own bar; the central room reads every bar and sends urgent
    directives to one gouvernorat, several, or all of them, shown so they draw the eye."""
    _, resource = await _on_shift(client, staff)
    token, _ = await _pair(client, staff, resource["unit_id"])
    tv = {"X-Screen-Token": token}
    sfax_manager, sfax_room = staff(["ops_manager"], 61), staff(["operator"], 61)
    tunis_manager, tunis_room = staff(["ops_manager"], 11), staff(["operator"], 11)
    central = staff(["ops_manager"], None)

    # A regional axis stays in its gouvernorat; another gouvernorat neither sees it nor writes under it.
    r = await client.post(
        f"{STAFF}/kinds",
        json={"name": {"ar": "[SIM] أشغال الميناء"}, "tone": "teal", "icon": "water"},
        headers=sfax_manager,
    )
    assert r.status_code == 201, r.text
    port = r.json()
    assert port["gouvernorat_code"] == 61 and not port["urgent"]
    assert port["key"] not in [k["key"] for k in (await client.get(f"{STAFF}/kinds", headers=tunis_room)).json()]
    assert port["key"] in [k["key"] for k in (await client.get(f"{STAFF}/kinds", headers=sfax_room)).json()]
    stranger = await client.post(
        f"{STAFF}/items", json={"kind": port["key"], "text": {"ar": "x"}, "gouvernorat_code": 11}, headers=tunis_room
    )
    assert stranger.json()["detail"] == "screen_kind_unknown"
    # Neither may a gouvernorat change the national axes, nor another gouvernorat's.
    alert = next(k for k in (await client.get(f"{STAFF}/kinds", headers=sfax_manager)).json() if k["key"] == "alert")
    r = await client.patch(
        f"{STAFF}/kinds/alert", json={"version": alert["version"], "tone": "navy"}, headers=sfax_manager
    )
    assert r.status_code == 403
    r = await client.patch(f"{STAFF}/kinds/{port['key']}", json={"version": 1, "tone": "red"}, headers=tunis_manager)
    assert r.status_code in (403, 404)
    # The urgent axis is the central room's.
    r = await client.post(
        f"{STAFF}/items",
        json={"kind": "central_directive", "text": {"ar": "x"}, "gouvernorat_code": 61},
        headers=sfax_room,
    )
    assert r.json()["detail"] == "screen_kind_central"
    r = await client.post(f"{STAFF}/kinds", json={"name": {"ar": "عاجل"}, "urgent": True}, headers=sfax_manager)
    assert r.json()["detail"] == "screen_kind_central"

    # The central room sends a directive to Sfax and Sousse; Tunis does not get it.
    r = await client.post(
        f"{STAFF}/items",
        json={
            "kind": "central_directive",
            "text": {"ar": "[SIM] رفع درجة التأهب في الولايات الساحلية"},
            "targets": [61, 51],
        },
        headers=central,
    )
    assert r.status_code == 201, r.text
    directive = r.json()
    assert directive["central"] and directive["gouvernorat_code"] is None and directive["targets"] == [51, 61]
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    assert board["ticker"][0]["id"] == directive["id"] and board["ticker"][0]["urgent"]
    assert board["directives"][0]["text"] == "[SIM] رفع درجة التأهب في الولايات الساحلية"
    assert any(i["id"] == directive["id"] for i in (await client.get(f"{STAFF}/items", headers=sfax_room)).json())
    assert all(i["id"] != directive["id"] for i in (await client.get(f"{STAFF}/items", headers=tunis_room)).json())
    # A gouvernorat reads it but cannot change or withdraw it.
    r = await client.patch(
        f"{STAFF}/items/{directive['id']}", json={"version": 1, "text": {"ar": "y"}}, headers=sfax_room
    )
    assert r.status_code == 403
    assert (await client.delete(f"{STAFF}/items/{directive['id']}", headers=sfax_room)).status_code == 403
    r = await client.patch(f"{STAFF}/items/{directive['id']}", json={"version": 1, "targets": [51]}, headers=sfax_room)
    assert r.status_code == 403

    # Yamen 2026-11-18: the central room takes Sfax off the line; Sousse keeps it, Sfax's screens drop it.
    r = await client.patch(f"{STAFF}/items/{directive['id']}", json={"version": 1, "targets": []}, headers=central)
    assert r.status_code == 422
    r = await client.patch(f"{STAFF}/items/{directive['id']}", json={"version": 1, "targets": [51]}, headers=central)
    assert r.status_code == 200, r.text
    assert r.json()["targets"] == [51] and r.json()["version"] == 2
    assert all(i["id"] != directive["id"] for i in (await client.get(f"{STAFF}/items", headers=sfax_room)).json())
    board = (await client.get(f"{DEVICE}/board", headers=tv)).json()
    assert all(line["id"] != directive["id"] for line in board["ticker"] + board["directives"])
    # Only a line of the central room has gouvernorats to go to.
    mine = await client.post(f"{STAFF}/items", json={"kind": "news", "text": {"ar": "[SIM] خبر"}}, headers=sfax_room)
    r = await client.patch(
        f"{STAFF}/items/{mine.json()['id']}", json={"version": 1, "targets": [11]}, headers=sfax_room
    )
    assert r.json()["detail"] == "screen_targets_central"

    # To all gouvernorats; and the central room reads every gouvernorat's lines.
    r = await client.post(
        f"{STAFF}/items",
        json={
            "kind": "central_directive",
            "text": {"ar": "[SIM] تعليمات من القاعة المركزية للجميع"},
            "everywhere": True,
        },
        headers=central,
    )
    assert r.status_code == 201 and r.json()["targets"] is None
    assert any(i["id"] == r.json()["id"] for i in (await client.get(f"{STAFF}/items", headers=tunis_room)).json())
    own = await client.post(
        f"{STAFF}/items", json={"kind": port["key"], "text": {"ar": "[SIM] رصيف 3 مغلق"}}, headers=sfax_room
    )
    assert own.status_code == 201, own.text
    assert any(i["id"] == own.json()["id"] for i in (await client.get(f"{STAFF}/items", headers=central)).json())
    # It reads them, and changes none of them: a gouvernorat's lines and axes are its own.
    r = await client.patch(
        f"{STAFF}/items/{own.json()['id']}", json={"version": 1, "text": {"ar": "y"}}, headers=central
    )
    assert r.json()["detail"] == "screen_regional"
    assert (await client.delete(f"{STAFF}/items/{own.json()['id']}", headers=central)).json()[
        "detail"
    ] == "screen_regional"
    assert (await client.delete(f"{STAFF}/items/{directive['id']}", headers=central)).status_code == 204

    # Yamen 2026-11-18: the central room adds an axis beside its directives; it is the central room's to write under.
    r = await client.post(
        f"{STAFF}/kinds",
        json={"name": {"ar": "[SIM] تعليمات من القاعة المركزية"}, "tone": "navy", "icon": "campaign"},
        headers=central,
    )
    assert r.status_code == 201, r.text
    extra = r.json()
    assert extra["gouvernorat_code"] is None and not extra["builtin"]
    assert extra["key"] in [k["key"] for k in (await client.get(f"{STAFF}/kinds", headers=sfax_room)).json()]
    r = await client.post(
        f"{STAFF}/items", json={"kind": extra["key"], "text": {"ar": "x"}, "everywhere": True}, headers=central
    )
    assert r.status_code == 201, r.text
    r = await client.post(f"{STAFF}/items", json={"kind": extra["key"], "text": {"ar": "x"}}, headers=sfax_room)
    assert r.json()["detail"] == "screen_kind_central"

    # Yamen 2026-11-18: a room removes an axis it added, in cascade: its own lines under it are withdrawn, no other
    # room's are touched; never a built-in axis, nor another room's.
    under = [i["id"] for i in (await client.get(f"{STAFF}/items", headers=central)).json() if i["kind"] == extra["key"]]
    assert under
    assert (await client.delete(f"{STAFF}/kinds/{extra['key']}", headers=sfax_manager)).status_code == 403
    assert (await client.delete(f"{STAFF}/kinds/{extra['key']}", headers=central)).status_code == 204
    left = {i["id"] for i in (await client.get(f"{STAFF}/items", headers=central)).json()}
    assert not left & set(under) and own.json()["id"] in left
    assert extra["key"] not in [k["key"] for k in (await client.get(f"{STAFF}/kinds", headers=central)).json()]
    r = await client.post(
        f"{STAFF}/items", json={"kind": extra["key"], "text": {"ar": "x"}, "everywhere": True}, headers=central
    )
    assert r.json()["detail"] == "screen_kind_unknown"
    assert (await client.delete(f"{STAFF}/kinds/news", headers=central)).json()["detail"] == "screen_kind_builtin"
    assert (await client.delete(f"{STAFF}/kinds/{port['key']}", headers=central)).status_code == 403

    # Yamen 2026-11-18: on shift, any agent of the room updates or withdraws a line, not only the one who wrote it.
    next_shift = staff(["operator"], 61)
    r = await client.patch(
        f"{STAFF}/items/{own.json()['id']}",
        json={"version": 1, "text": {"ar": "[SIM] رصيف 3 أعيد فتحه"}},
        headers=next_shift,
    )
    assert r.status_code == 200, r.text
    assert (await client.delete(f"{STAFF}/items/{own.json()['id']}", headers=next_shift)).status_code == 204

    # Yamen 2026-11-18: a room hides a built-in axis for itself (after a warning): its own lines under it go, the other
    # rooms keep the axis and their lines; it can take it back.
    sfax_alert = await client.post(
        f"{STAFF}/items", json={"kind": "alert", "text": {"ar": "[SIM] تنبيه صفاقس"}}, headers=sfax_room
    )
    tunis_alert = await client.post(
        f"{STAFF}/items", json={"kind": "alert", "text": {"ar": "[SIM] تنبيه تونس"}}, headers=tunis_room
    )
    assert sfax_alert.status_code == tunis_alert.status_code == 201
    assert (await client.post(f"{STAFF}/kinds/{port['key']}/hide", headers=sfax_manager)).status_code == 409
    assert (await client.post(f"{STAFF}/kinds/alert/hide", headers=sfax_room)).status_code == 403
    assert (await client.post(f"{STAFF}/kinds/alert/hide", headers=sfax_manager)).status_code == 204
    sfax_kinds = {k["key"]: k for k in (await client.get(f"{STAFF}/kinds", headers=sfax_room)).json()}
    assert sfax_kinds["alert"]["hidden"]
    assert not {k["key"]: k for k in (await client.get(f"{STAFF}/kinds", headers=tunis_room)).json()}["alert"]["hidden"]
    assert sfax_alert.json()["id"] not in {
        i["id"] for i in (await client.get(f"{STAFF}/items", headers=sfax_room)).json()
    }
    assert tunis_alert.json()["id"] in {
        i["id"] for i in (await client.get(f"{STAFF}/items", headers=tunis_room)).json()
    }
    r = await client.post(f"{STAFF}/items", json={"kind": "alert", "text": {"ar": "x"}}, headers=sfax_room)
    assert r.json()["detail"] == "screen_kind_unknown"
    assert (await client.delete(f"{STAFF}/kinds/alert/hide", headers=sfax_manager)).status_code == 204
    r = await client.post(f"{STAFF}/items", json={"kind": "alert", "text": {"ar": "[SIM] تنبيه"}}, headers=sfax_room)
    assert r.status_code == 201, r.text

    # Sfax removes its own axis: its line under it goes, the central room's lines stay.
    quay = await client.post(
        f"{STAFF}/items", json={"kind": port["key"], "text": {"ar": "[SIM] رصيف 4 مغلق"}}, headers=sfax_room
    )
    assert (await client.delete(f"{STAFF}/kinds/{port['key']}", headers=sfax_manager)).status_code == 204
    seen = {i["id"] for i in (await client.get(f"{STAFF}/items", headers=sfax_room)).json()}
    assert quay.json()["id"] not in seen and seen


async def test_the_central_room_has_its_own_screen(client: httpx.AsyncClient, staff: Staff) -> None:
    central = staff(["ops_manager"], None)
    pairing = (await client.post(f"{DEVICE}/pairings")).json()
    r = await client.post(
        STAFF, json={"code": pairing["code"], "name": "[SIM] القاعة المركزية", "content": "national"}, headers=central
    )
    assert r.status_code == 201, r.text
    screen = r.json()
    assert screen["gouvernorat_code"] is None
    regional = await client.post(
        STAFF,
        json={"code": pairing["code"], "name": "x", "content": "national"},
        headers=staff(["ops_manager"], 61),
    )
    assert regional.status_code == 403
    preview = await client.get(f"{STAFF}/{screen['id']}/board", headers=central)
    assert preview.status_code == 200, preview.text
    board = preview.json()
    assert len(board["regions"]) == 24 and {"code", "name", "states", "incidents"} <= set(board["regions"][0])
    assert board["vehicles"] == [] and board["centre"] is None
    assert all(s["id"] != screen["id"] for s in (await client.get(STAFF, headers=staff(["operator"], 61))).json())
