# covers: FR-B-005, FR-B-006, FR-C-17, FR-C-19
"""Institution space, phase P2b: Office messages with acknowledgement, awareness by kind, drills and events,
maintenance log with a photo (docs/phase-p2/design-institutions-app.md §5)."""

import hashlib
import os
import random
import uuid
from collections.abc import Callable
from datetime import date, timedelta
from typing import Any

import httpx
import pytest

from app.core.db import get_system_sessionmaker
from app.modules.orgs import documents
from tests.conftest import HOOK_AUTH, FakeStore, TokenFactory, bearer
from tests.test_notifications import SFAX_SQUARE, alert_body, info_body, tip_content
from tests.test_orgs import HOOK, TUNIS, _hook, _upload, active_org, add_member, register
from tests.test_orgs import SFAX as SFAX_ORG

Staff = Callable[..., dict[str, str]]
User = Callable[..., dict[str, str]]
JPEG = b"\xff\xd8\xff\xe0" + os.urandom(4096)


@pytest.fixture
def user(make_token: TokenFactory) -> User:
    def _user(email: str | None = None) -> dict[str, str]:
        email = email or f"u{uuid.uuid4().hex[:10]}@example.tn"
        token = make_token(roles=["citizen"], email=email, email_verified=True, name=f"User {email.split('@')[0]}")
        return bearer(token)

    return _user


async def publish(client: httpx.AsyncClient, staff: Staff, **overrides: Any) -> str:
    editor = staff(["content_editor"], gouvernorat=None)
    r = await client.post("/api/v1/staff/notifications", json=info_body(**overrides), headers=editor)
    assert r.status_code == 201, r.text
    message_id = r.json()["id"]
    assert (await client.post(f"/api/v1/staff/notifications/{message_id}/publish", headers=editor)).status_code == 200
    return str(message_id)


async def summary(client: httpx.AsyncClient, headers: dict[str, str], org_id: str) -> dict[str, Any]:
    r = await client.get(f"/api/v1/orgs/{org_id}/summary", headers=headers)
    assert r.status_code == 200, r.text
    return r.json()  # type: ignore[no-any-return]


async def test_office_message_to_some_kinds_with_acknowledgement(
    client: httpx.AsyncClient, user: User, staff: Staff
) -> None:
    hospital_admin, shop_admin = user(), user()
    hospital = await active_org(client, staff, hospital_admin, kind="health", name="Clinique des Oliviers")
    shop = await active_org(client, staff, shop_admin)
    member = await add_member(client, hospital_admin, hospital, user, "member")
    editor = staff(["content_editor"], gouvernorat=None)

    # Kinds and acknowledgement only make sense for institutions.
    for body in (info_body(org_kinds=["health"]), info_body(ack_required=True)):
        r = await client.post("/api/v1/staff/notifications", json=body, headers=editor)
        assert (r.status_code, r.json()["detail"]) == (422, "org_target_requires_organizations")

    asked = await publish(client, staff, audience="organizations", org_kinds=["health"], ack_required=True)
    plain = await publish(client, staff, audience="organizations", topic="training")
    detail = (await client.get(f"/api/v1/staff/notifications/{asked}", headers=editor)).json()
    assert detail["org_kinds"] == ["health"] and detail["ack_required"] is True

    listed = {m["id"]: m for m in (await client.get(f"/api/v1/orgs/{hospital}/messages", headers=member)).json()}
    assert listed[asked]["ack_required"] and listed[asked]["acked_at"] is None
    assert listed[plain]["ack_required"] is False
    shop_messages = (await client.get(f"/api/v1/orgs/{shop}/messages", headers=shop_admin)).json()
    assert asked not in {m["id"] for m in shop_messages} and plain in {m["id"] for m in shop_messages}
    assert (await summary(client, member, hospital))["messages_pending"] >= 1

    # A plain member reads; an editor or the admin confirms, once.
    ack = f"/api/v1/orgs/{hospital}/messages/{asked}/ack"
    r = await client.post(ack, headers=member)
    assert (r.status_code, r.json()["detail"]) == (403, "org_role_required")
    r = await client.post(ack, headers=hospital_admin)
    assert r.status_code == 200, r.text
    first = r.json()
    assert first["acked_at"] and first["acked_by"].startswith("User ")
    assert (await client.post(ack, headers=hospital_admin)).json()["acked_at"] == first["acked_at"]
    r = await client.post(f"/api/v1/orgs/{hospital}/messages/{plain}/ack", headers=hospital_admin)
    assert (r.status_code, r.json()["detail"]) == (409, "ack_not_required")
    r = await client.post(f"/api/v1/orgs/{shop}/messages/{asked}/ack", headers=shop_admin)
    assert (r.status_code, r.json()["detail"]) == (404, "message_not_found")
    pending = await client.get(f"/api/v1/orgs/{hospital}/messages", headers=member)
    assert not any(m["ack_required"] and not m["acked_at"] and m["id"] == asked for m in pending.json())

    # The dashboard sees who confirmed among the institutions reached.
    acks = (await client.get(f"/api/v1/staff/notifications/{asked}/acks", headers=editor)).json()
    rows = {row["org_id"]: row for row in acks["items"]}
    assert hospital in rows and shop not in rows
    assert rows[hospital]["acked_at"] == first["acked_at"] and rows[hospital]["kind"] == "health"
    assert acks["acked"] >= 1 and acks["targeted"] >= acks["acked"]


async def test_geographic_alert_in_the_institution_space(client: httpx.AsyncClient, user: User, staff: Staff) -> None:
    """Report 18 (م3): a geographic alert reaches the space of the institutions inside its area; the kinds it names
    (here the hospitals) are asked to acknowledge it, the others read it only."""
    hospital_admin, shop_admin, tunis_admin = user(), user(), user()
    hospital = await active_org(client, staff, hospital_admin, kind="health", name="Clinique du Port [SIM]")
    shop = await active_org(client, staff, shop_admin)
    tunis = (await register(client, tunis_admin, location=TUNIS, address="Avenue de Paris"))["id"]
    review = {"decision": "approve"}
    auditor = staff(["org_auditor"], gouvernorat=11)
    assert (await client.post(f"/api/v1/staff/orgs/{tunis}/review", json=review, headers=auditor)).status_code == 200
    manager, local = staff(["ops_manager"], gouvernorat=61), staff(["local_committee"], gouvernorat=61)

    kinds_alone = alert_body(org_kinds=["health"])
    r = await client.post("/api/v1/staff/notifications", json=kinds_alone, headers=manager)
    assert (r.status_code, r.json()["detail"]) == (422, "org_kinds_need_ack")

    ids = []
    for area in ({"gouvernorat_codes": [61]}, {"polygon": SFAX_SQUARE}):
        body = alert_body(hazard="flood", area=area, org_kinds=["health"], ack_required=True)
        r = await client.post("/api/v1/staff/notifications", json=body, headers=manager)
        assert r.status_code == 201, r.text
        assert (await client.post(f"/api/v1/staff/notifications/{r.json()['id']}/publish", headers=local)).status_code
        ids.append(r.json()["id"])

    for alert_id in ids:
        seen = {
            m["id"]: m for m in (await client.get(f"/api/v1/orgs/{hospital}/messages", headers=hospital_admin)).json()
        }
        assert seen[alert_id]["kind"] == "alert" and seen[alert_id]["ack_required"] is True
        assert seen[alert_id]["severity"] == "high" and seen[alert_id]["hazard"] == "flood"
        shop_seen = {m["id"]: m for m in (await client.get(f"/api/v1/orgs/{shop}/messages", headers=shop_admin)).json()}
        assert shop_seen[alert_id]["ack_required"] is False
        far = (await client.get(f"/api/v1/orgs/{tunis}/messages", headers=tunis_admin)).json()
        assert alert_id not in {m["id"] for m in far}

    first = ids[0]
    assert (
        await client.post(f"/api/v1/orgs/{hospital}/messages/{first}/ack", headers=hospital_admin)
    ).status_code == 200
    r = await client.post(f"/api/v1/orgs/{shop}/messages/{first}/ack", headers=shop_admin)
    assert (r.status_code, r.json()["detail"]) == (409, "ack_not_required")
    acks = (await client.get(f"/api/v1/staff/notifications/{first}/acks", headers=local)).json()
    assert {i["kind"] for i in acks["items"]} == {"health"} and hospital in {i["org_id"] for i in acks["items"]}
    assert shop not in {i["org_id"] for i in acks["items"]}


async def test_neighbours_of_an_institution_on_fire(client: httpx.AsyncClient, user: User, staff: Staff) -> None:
    """Report 18 (م5): the room sees the institutions around a factory on fire and opens the alert form prefilled
    (the circle, a ready text, the acknowledgement asked of the sensitive kinds); nothing is sent."""
    spot = {
        "lat": SFAX_ORG["lat"] - 0.03 + random.random() / 100,
        "lon": SFAX_ORG["lon"] - 0.02 + random.random() / 100,
    }
    near = {"lat": spot["lat"] + 0.004, "lon": spot["lon"]}  # about 450 m north
    factory = await active_org(client, staff, user(), kind="industrial", name="Usine chimique [SIM]", location=spot)
    school = await active_org(client, staff, user(), kind="education", name="Lycée voisin [SIM]", location=near)
    manager = staff(["ops_manager"], gouvernorat=61)
    path = f"/api/v1/staff/notifications/neighbours/{factory}"
    assert (await client.get(path, params={"radius_m": 123}, headers=manager)).status_code == 422
    assert (await client.get(path, headers=staff(["operator"]))).status_code == 403
    r = await client.get(path, params={"radius_m": 1000}, headers=manager)
    assert r.status_code == 200, r.text
    out = r.json()
    found = {n["id"]: n for n in out["neighbours"]}
    assert school in found and factory not in found and 400 <= found[school]["distance_m"] <= 500
    form = out["alert_form"]
    assert form["kind"] == "alert" and form["ack_required"] is True and "education" in form["org_kinds"]
    assert form["area"]["polygon"]["type"] == "Polygon" and "Usine chimique [SIM]" in form["title"]["fr"]
    # The form is a real alert body: the editor creates it as it is, the school will see it in its space.
    r = await client.post("/api/v1/staff/notifications", json=form, headers=manager)
    assert r.status_code == 201, r.text
    assert (await client.get(path, params={"radius_m": 500}, headers=manager)).json()["radius_m"] == 500


async def test_awareness_by_kind(client: httpx.AsyncClient, user: User, staff: Staff) -> None:
    hospital_admin, shop_admin = user(), user()
    hospital = await active_org(client, staff, hospital_admin, kind="health")
    shop = await active_org(client, staff, shop_admin)
    editor = staff(["content_editor"], gouvernorat=None)
    r = await client.post(
        "/api/v1/staff/safety-tips",
        json={"hazard": "fire", "position": 5, "content": tip_content(), "org_kinds": ["health", "health"]},
        headers=editor,
    )
    assert r.status_code == 201, r.text
    tip = r.json()
    assert tip["org_kinds"] == ["health"]
    assert (await client.post(f"/api/v1/staff/safety-tips/{tip['id']}/publish", headers=editor)).status_code == 200

    # Awareness for institutions stays out of the citizens' tips.
    assert tip["id"] not in {t["id"] for t in (await client.get("/api/v1/safety-tips")).json()["items"]}
    hospital_tips = (await client.get(f"/api/v1/orgs/{hospital}/awareness", headers=hospital_admin)).json()
    assert tip["id"] in {t["id"] for t in hospital_tips}
    assert hospital_tips[0]["content"]["fr"]["title"]
    shop_tips = (await client.get(f"/api/v1/orgs/{shop}/awareness", headers=shop_admin)).json()
    assert tip["id"] not in {t["id"] for t in shop_tips}
    assert (await client.get(f"/api/v1/orgs/{hospital}/awareness", headers=shop_admin)).status_code == 404


async def test_drills_and_events(client: httpx.AsyncClient, user: User, staff: Staff) -> None:
    admin = user()
    org = await active_org(client, staff, admin)
    member = await add_member(client, admin, org, user, "member")
    base = f"/api/v1/orgs/{org}/activities"
    today = date.today()

    for body, code in (
        (
            {"kind": "drill", "title": "Évacuation", "starts_on": (today + timedelta(days=3)).isoformat()},
            "drill_in_future",
        ),
        (
            {"kind": "drill", "title": "Évacuation", "starts_on": today.isoformat(), "ends_on": today.isoformat()},
            "invalid_dates",
        ),
        (
            {
                "kind": "event",
                "title": "Salon",
                "starts_on": today.isoformat(),
                "ends_on": (today - timedelta(days=1)).isoformat(),
            },
            "invalid_dates",
        ),
    ):
        r = await client.post(base, json=body, headers=admin)
        assert (r.status_code, r.json()["detail"]) == (422, code)

    drill = {"kind": "drill", "title": "Évacuation générale", "starts_on": today.isoformat(), "participants": 38}
    r = await client.post(base, json=drill, headers=member)
    assert (r.status_code, r.json()["detail"]) == (403, "org_role_required")
    r = await client.post(base, json=drill, headers=admin)
    assert r.status_code == 201, r.text
    assert r.json()["created_by"].startswith("User ")
    event = {
        "kind": "event",
        "title": "Journée portes ouvertes",
        "starts_on": (today + timedelta(days=10)).isoformat(),
        "ends_on": (today + timedelta(days=11)).isoformat(),
        "participants": 1200,
        "notes": "Parking réservé aux secours",
    }
    created = (await client.post(base, json=event, headers=admin)).json()
    listed = (await client.get(base, headers=member)).json()
    assert [a["kind"] for a in listed] == ["event", "drill"]

    # The dashboard sees the events to come in its scope, and the drills on the institution's page.
    reader = staff(["org_auditor"])
    events = (await client.get("/api/v1/staff/org-events?limit=200", headers=reader)).json()
    mine = next(e for e in events if e["id"] == created["id"])
    assert mine["org_id"] == org and mine["participants"] == 1200
    away = (await client.get("/api/v1/staff/org-events", headers=staff(["org_auditor"], gouvernorat=11))).json()
    assert created["id"] not in {e["id"] for e in away}
    detail = (await client.get(f"/api/v1/staff/orgs/{org}", headers=reader)).json()
    assert {a["kind"] for a in detail["activities"]} == {"drill", "event"}

    # قاعدة الأزرار: the page's update corrects an activity in place, under the same rules.
    changed = {**event, "participants": 1500}
    r = await client.put(f"{base}/{created['id']}", json=changed, headers=admin)
    assert r.status_code == 200 and r.json()["participants"] == 1500 and r.json()["id"] == created["id"]
    wrong = {**event, "ends_on": (today - timedelta(days=1)).isoformat()}
    r = await client.put(f"{base}/{created['id']}", json=wrong, headers=admin)
    assert (r.status_code, r.json()["detail"]) == (422, "invalid_dates")
    r = await client.put(f"{base}/{created['id']}", json=changed, headers=member)
    assert (r.status_code, r.json()["detail"]) == (403, "org_role_required")

    assert (await client.delete(f"{base}/{created['id']}", headers=admin)).status_code == 204
    assert (await client.delete(f"{base}/{created['id']}", headers=admin)).status_code == 404


async def upload_photo(
    client: httpx.AsyncClient, headers: dict[str, str], store: FakeStore, document_id: str, data: bytes = JPEG
) -> dict[str, Any]:
    upload = _upload(document_id, data, filetype="image/jpeg", filename="photo.jpg", note="")
    answer = (await client.post(HOOK, headers=HOOK_AUTH, json=_hook("pre-create", headers, upload))).json()
    if "RejectUpload" in answer:
        return answer  # type: ignore[no-any-return]
    upload_id = answer["ChangeFileInfo"]["ID"]
    key = f"uploads/{upload_id}"
    store.objects[key] = data
    finished = {**upload, "ID": f"{upload_id}+mp", "Storage": {"Key": key}}
    assert (await client.post(HOOK, headers=HOOK_AUTH, json=_hook("post-finish", headers, finished))).status_code == 200
    assert await documents.verify_one(get_system_sessionmaker(), store) is True
    return answer  # type: ignore[no-any-return]


async def test_maintenance_with_a_photo(
    client: httpx.AsyncClient, user: User, staff: Staff, fake_store: FakeStore
) -> None:
    admin = user()
    org = await active_org(client, staff, admin)
    base = f"/api/v1/orgs/{org}"
    old = (date.today() - timedelta(days=400)).isoformat()
    item = (
        await client.post(
            f"{base}/equipment", json={"kind": "extinguisher", "count": 6, "last_maintenance_on": old}, headers=admin
        )
    ).json()
    assert item["maintenance_status"] == "overdue"
    log = f"{base}/equipment/{item['id']}/maintenance"

    photo = (
        await client.post(
            f"{base}/documents", json={"kind": "maintenance_photo", "title": "Extincteurs"}, headers=admin
        )
    ).json()
    # Only JPEG or PNG, at most 10 MB.
    pdf = _upload(photo["id"], b"%PDF-1.7", filetype="application/pdf")
    answer = (await client.post(HOOK, headers=HOOK_AUTH, json=_hook("pre-create", admin, pdf))).json()
    assert answer["HTTPResponse"]["StatusCode"] == 415
    big = {**_upload(photo["id"], JPEG, filetype="image/jpeg"), "Size": 11 * 1024 * 1024}
    answer = (await client.post(HOOK, headers=HOOK_AUTH, json=_hook("pre-create", admin, big))).json()
    assert answer["HTTPResponse"]["StatusCode"] == 413
    await upload_photo(client, admin, fake_store, photo["id"])

    today = date.today().isoformat()
    future = (date.today() + timedelta(days=1)).isoformat()
    r = await client.post(log, json={"done_on": future}, headers=admin)
    assert (r.status_code, r.json()["detail"]) == (422, "maintenance_in_future")
    r = await client.post(log, json={"done_on": today, "note": " Recharge ", "document_id": photo["id"]}, headers=admin)
    assert r.status_code == 201, r.text
    entry = r.json()
    assert entry["photo_version"] == 1 and entry["note"] == "Recharge" and entry["recorded_by"].startswith("User ")
    r = await client.post(log, json={"done_on": today, "document_id": photo["id"]}, headers=admin)
    assert (r.status_code, r.json()["detail"]) == (422, "invalid_document")
    safety = (await client.post(f"{base}/documents", json={"kind": "safety_file", "title": "D"}, headers=admin)).json()
    r = await client.post(log, json={"done_on": today, "document_id": safety["id"]}, headers=admin)
    assert (r.status_code, r.json()["detail"]) == (422, "invalid_document")

    # An older record does not move the last maintenance back.
    assert (await client.post(log, json={"done_on": old}, headers=admin)).status_code == 201
    equipment = (await client.get(f"{base}/equipment", headers=admin)).json()
    assert equipment[0]["last_maintenance_on"] == today and equipment[0]["maintenance_status"] == "ok"
    entries = (await client.get(log, headers=admin)).json()
    assert [e["done_on"] for e in entries] == [today, old]

    # The photo is shown with the equipment, not among the documents; the dashboard can open it.
    assert photo["id"] not in {d["id"] for d in (await client.get(f"{base}/documents", headers=admin)).json()}
    reader = staff(["org_auditor"])
    detail = (await client.get(f"/api/v1/staff/orgs/{org}", headers=reader)).json()
    assert detail["maintenance"][0]["document_id"] == photo["id"]
    r = await client.get(f"/api/v1/staff/orgs/{org}/documents/{photo['id']}/versions/1/download", headers=reader)
    assert r.status_code == 200 and r.json()["url"]
    digest = hashlib.sha256(JPEG).hexdigest()
    versions = (await client.get(f"{base}/documents/{photo['id']}/versions", headers=admin)).json()
    assert versions[0]["sha256"] == digest and versions[0]["content_type"] == "image/jpeg"


async def test_remind_those_who_have_not_confirmed_and_export_the_confirmations(
    client: httpx.AsyncClient, user: User, staff: Staff
) -> None:
    """Report 18 (م1, م2): the institutions still waiting are reminded (once per gap), and the confirmations export."""
    admin = user()
    hospital = await active_org(client, staff, admin, kind="health", name="Clinique du Rappel [SIM]")
    editor = staff(["content_editor"], gouvernorat=None)
    asked = await publish(client, staff, audience="organizations", org_kinds=["health"], ack_required=True)
    plain = await publish(client, staff, audience="organizations", topic="training")
    remind = f"/api/v1/staff/notifications/{asked}/acks/remind"
    r = await client.post(remind, json={"org_ids": [hospital]}, headers=editor)
    assert r.status_code == 200, r.text
    assert r.json() == {"reminded": 1, "recent": 0}
    # A second press a moment later does not ring it again.
    assert (await client.post(remind, json={"org_ids": [hospital]}, headers=editor)).json() == {
        "reminded": 0,
        "recent": 1,
    }
    rows = {
        x["org_id"]: x
        for x in (await client.get(f"/api/v1/staff/notifications/{asked}/acks", headers=editor)).json()["items"]
    }
    assert rows[hospital]["reminders"] == 1 and rows[hospital]["reminded_at"]
    r = await client.post(f"/api/v1/staff/notifications/{plain}/acks/remind", headers=editor)
    assert (r.status_code, r.json()["detail"]) == (409, "nothing_to_remind")
    # Once it confirmed, it is no longer reminded.
    assert (await client.post(f"/api/v1/orgs/{hospital}/messages/{asked}/ack", headers=admin)).status_code == 200
    r = await client.post(remind, json={"org_ids": [hospital]}, headers=editor)
    assert r.json() == {"reminded": 0, "recent": 0}
    # The export rule: CSV, Excel and PDF of the same table.
    export = f"/api/v1/staff/notifications/{asked}/acks/export"
    csv = await client.get(export, params={"format": "csv"}, headers=editor)
    assert csv.status_code == 200 and "Clinique du Rappel [SIM]" in csv.text and "أكّدت الاطلاع" in csv.text
    for fmt, magic in (("xlsx", b"PK"), ("pdf", b"%PDF-")):
        r = await client.get(export, params={"format": fmt}, headers=editor)
        assert r.status_code == 200 and r.content.startswith(magic)
