# covers: OS5
"""Hospital capacity (OS5, Yamen 2026-11-17; docs/phase-os5/design-os5.md): the kinds of the portal in the
administrator's hands and no crossing between them, accounts activated from the nominative list only, the hospital
card picked from the field survey's base, the live capacity opened by a crisis axis only, the crews' «الأنسب», and the
health crisis (oxygen, occupancy, transport requests)."""

import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx
import pytest
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.capacity import domain
from tests.conftest import TokenFactory, bearer
from tests.test_crew import Leader, new_incident, write
from tests.test_incident_hospitals import _layer
from tests.test_operations import make_resource, random_place
from tests.test_orgs import active_org, card

Staff = Callable[..., dict[str, str]]
User = Callable[..., dict[str, str]]
SFAX = 61
KINDS = "/api/v1/staff/features/org-kinds"
ACCOUNTS = "/api/v1/staff/hospital-accounts"


@pytest.fixture
def user(make_token: TokenFactory) -> User:
    def _user(**claims: Any) -> dict[str, str]:
        email = f"h{uuid.uuid4().hex[:10]}@example.tn"
        return bearer(
            make_token(roles=["citizen"], email=email, email_verified=True, name=f"User {email[:6]}", **claims)
        )

    return _user


# ---------------------------------------------------------------- pure rules


def test_rules() -> None:
    now = datetime(2026, 11, 17, 12, tzinfo=UTC)
    assert domain.is_stale(now - timedelta(hours=7), now) and not domain.is_stale(now - timedelta(hours=5), now)
    assert not domain.is_stale(now - timedelta(hours=12), now, health=True)
    assert domain.due_reminder(now - timedelta(hours=5), now) and not domain.due_reminder(now - timedelta(hours=3), now)
    # The nominative list: the phone's last eight digits or the folded name.
    entries = [{"name": "سنية العرفاوي", "title": "رئيسة قسم", "phone": "+216 98 765 214"}]
    assert domain.on_list(entries, "سنيه  العرفاوى", "00000000") is not None
    assert domain.on_list(entries, "x y", "98765214") is not None
    assert domain.on_list(entries, "كريم بن علي", "22111222") is None
    assert domain.mask_phone("+216 98 765 214") == "•• ••• 214"
    # Occupancy and the health crisis' suggestions.
    assert domain.occupancy({"icu": 10, "emergency": 10}, {"icu": 1, "emergency": 2}) == 0.85
    assert domain.occupancy_level(0.9) == "saturated" and domain.occupancy_level(0.72) == "warning"
    assert domain.oxygen_days(1000, 500) == 2.0
    [t] = domain.transfer_suggestions({61: 0.9, 23: 0.5, 72: 0.75})
    assert (t.source, t.target) == (61, 23)
    # «الأنسب»: closed out, saturated or stale down, the bed needed up, then the road.
    c = domain.Candidate
    ranked = domain.rank(
        [
            c("near_closed", 100, "closed", False, True),
            c("near_saturated", 200, "saturated", False, True),
            c("far_bed", 5000, "normal", False, True),
            c("mid_no_bed", 1000, "normal", False, False),
        ],
        in_axis=True,
    )
    assert [x.key for x in ranked] == ["far_bed", "mid_no_bed", "near_saturated"]
    assert [x.key for x in domain.rank([c("b", 2, None, True, None), c("a", 1, "closed", True, None)], False)] == [
        "a",
        "b",
    ]


# ---------------------------------------------------------------- kinds: the drop-down and no crossing


async def test_kinds_drop_down_and_no_crossing(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    menu = (await client.get("/api/v1/public/portal-kinds")).json()
    assert menu["shown"] is True and menu["kinds"][0]["kind"] == "health"
    assert (await client.get(KINDS, headers=staff(["operator"]))).status_code == 403

    r = await client.patch(f"{KINDS}/religious", json={"shown": False, "label_ar": "دينية"}, headers=admin)
    assert r.status_code == 200, r.text
    try:
        kinds = {k["kind"]: k for k in (await client.get("/api/v1/public/portal-kinds")).json()["kinds"]}
        assert "religious" not in kinds and "health" in kinds
        # A hidden kind takes no new institution.
        r = await client.post("/api/v1/orgs", json=card(kind="religious"), headers=user())
        assert r.status_code == 403 and r.json()["detail"] == "kind_hidden"
    finally:
        await client.patch(f"{KINDS}/religious", json={"shown": True, "label_ar": ""}, headers=admin)

    # A kind singled out in the dashboard's main menu (Yamen 2026-11-17): readers of the institutions see it.
    r = await client.patch(f"{KINDS}/health", json={"in_menu": True}, headers=admin)
    assert r.status_code == 200, r.text
    try:
        menu_kinds = (await client.get("/api/v1/staff/org-kinds/menu", headers=staff(["operator"]))).json()
        assert [k["kind"] for k in menu_kinds] == ["health"] and menu_kinds[0]["in_menu"] is True
    finally:
        await client.patch(f"{KINDS}/health", json={"in_menu": False}, headers=admin)

    factory = user()
    await active_org(client, staff, factory, kind="industrial")
    # The factory's manager chose «مؤسسة استشفائية»: refused by the server, and recorded.
    r = await client.post("/api/v1/orgs/kind-check", json={"kind": "health"}, headers=factory)
    assert r.json() == {"allowed": False, "kinds": ["industrial"], "reason": "kind_crossing"}
    assert (await client.post("/api/v1/orgs/kind-check", json={"kind": "industrial"}, headers=factory)).json()[
        "allowed"
    ]
    refused = await session.scalar(text("SELECT count(*) FROM audit.log WHERE action = 'org.kind_refused'"))
    assert refused and refused >= 1
    # Nor a hospital of their own, nor a hospital account, nor the hospitals' space.
    r = await client.post("/api/v1/orgs", json=card(kind="health"), headers=factory)
    assert r.status_code == 409 and r.json()["detail"] == "kind_crossing"
    request = {"full_name": "مدير المصنع", "phone": "98111222", "title": "مدير", "org_name": "مستشفى"}
    r = await client.post("/api/v1/hospital-accounts", json=request, headers=factory)
    assert r.status_code == 409 and r.json()["detail"] == "kind_crossing"
    assert (await client.get("/api/v1/hospitals/map", headers=factory)).status_code == 403


# ---------------------------------------------------------------- accounts, the card, the live capacity, the crews


async def test_accounts_card_capacity_and_crews(
    client: httpx.AsyncClient, staff: Staff, user: User, session: AsyncSession
) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    director = user()
    org_id = await active_org(client, staff, director, kind="health", name="المستشفى الجهوي بصفاقس (اختبار)")
    tag = uuid.uuid4().hex[:6]
    place = random_place()
    name = f"مستشفى الاختبار {tag}"
    await _layer(client, admin, ["room", "command"], [(name, place["lat"] + 0.002, place["lon"])])

    # «أمثّل مؤسسة استشفائية» from the app: pending until the administrator activates it.
    applicant = user()
    body = {"full_name": "سنية العرفاوي", "phone": "+216 98 765 214", "title": "رئيسة قسم الاستعجالي"}
    r = await client.post(
        "/api/v1/hospital-accounts", json={**body, "org_id": org_id, "source": "app"}, headers=applicant
    )
    assert r.status_code == 201, r.text
    request_id = r.json()["id"]
    assert (
        await client.post("/api/v1/hospital-accounts", json={**body, "org_name": "x"}, headers=applicant)
    ).status_code == 409
    pending = (await client.get(ACCOUNTS, headers=admin)).json()
    assert any(p["id"] == request_id and p["on_list"] is False for p in pending)
    activate = {"org_id": org_id, "role": "editor", "can_card": True, "can_capacity": True, "can_delete": False}
    assert (
        await client.post(f"{ACCOUNTS}/{request_id}/activate", json=activate, headers=staff(["ops_manager"]))
    ).status_code == 403
    r = await client.post(f"{ACCOUNTS}/{request_id}/activate", json=activate, headers=admin)
    assert r.status_code == 409 and r.json()["detail"] == "not_on_nominal_list"

    # The general manager sends the nominative list from the portal; then only those named are activated.
    nominal = {
        "director_name": "د. فتحي الغربي",
        "sent_on": "2026-11-14",
        "entries": [{"name": "سنية العرفاوي", "title": "رئيسة قسم الاستعجالي", "phone": "98765214"}],
    }
    assert (
        await client.post(f"/api/v1/orgs/{org_id}/nominal-list", json=nominal, headers=applicant)
    ).status_code == 404
    r = await client.post(f"/api/v1/orgs/{org_id}/nominal-list", json=nominal, headers=director)
    assert r.status_code == 201, r.text
    assert r.json()["entries"][0]["account"] == "pending"
    r = await client.post(f"{ACCOUNTS}/{request_id}/activate", json=activate, headers=admin)
    assert r.status_code == 200, r.text
    assert r.json()["status"] == "active" and r.json()["role"] == "editor"
    official = applicant
    mine = (await client.get("/api/v1/hospital-accounts/mine", headers=official)).json()
    assert mine["kinds"] == ["health"]

    # Pick the hospital from the field survey's base (no copy): once.
    base = (await client.get("/api/v1/hospitals/base", params={"q": tag}, headers=official)).json()
    assert [b["name"] for b in base] == [name] and base[0]["claimed"] is False
    feature_id = base[0]["feature_id"]
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals", json={"feature_id": feature_id}, headers=official)
    assert r.status_code == 201, r.text
    hospital = r.json()
    assert hospital["name"] == name and hospital["gouvernorat_code"] == SFAX and hospital["live"] is None
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals", json={"feature_id": feature_id}, headers=director)
    assert r.status_code == 409
    hid = hospital["id"]

    # The card: a specialty and a bed type added by the official, joined to the shared lists.
    r = await client.post(f"/api/v1/orgs/{org_id}/specialties", json={"name": f"طب الحروق {tag}"}, headers=official)
    assert r.status_code == 201, r.text
    specialty = r.json()["id"]
    bed = f"dialysis_{tag}"
    r = await client.post(
        f"/api/v1/orgs/{org_id}/bed-types", json={"key": bed, "name_ar": "غسيل الكلى"}, headers=official
    )
    assert r.status_code == 201, r.text
    card_body = {
        "version": hospital["version"],
        "category": "regional",
        "reception_phone": "74 000 111",
        "er_phone": "74 000 112",
        "beds_total": {"icu": 10, "emergency": 20, bed: 4},
        "specialties": [specialty],
        "er_entrance": {"lat": place["lat"] + 0.0021, "lon": place["lon"]},
    }
    r = await client.put(f"/api/v1/orgs/{org_id}/hospitals/{hid}", json=card_body, headers=official)
    assert r.status_code == 200, r.text
    assert r.json()["complete"] == 100 and r.json()["specialties"][0]["name"] == f"طب الحروق {tag}"
    assert (
        await client.put(f"/api/v1/orgs/{org_id}/hospitals/{hid}", json=card_body, headers=official)
    ).status_code == 409
    # No delete grant: archiving is refused; the location goes to the survey as a report.
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/archive", json={"reason": "مغلق"}, headers=official)
    assert r.status_code == 403
    r = await client.post(
        f"/api/v1/orgs/{org_id}/hospitals/{hid}/location-report",
        json={"note": "المدخل من الجهة الأخرى"},
        headers=official,
    )
    assert r.status_code == 201, r.text
    proposals = (await client.get(f"{ACCOUNTS}/proposals", headers=admin)).json()
    mine_open = [p for p in proposals if p["hospital_id"] == hid]
    assert {p["kind"] for p in mine_open} == {"card", "location"}
    card_proposal = next(p for p in mine_open if p["kind"] == "card")
    r = await client.post(f"{ACCOUNTS}/proposals/{card_proposal['id']}/decide", json={"accept": True}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "accepted"

    # Outside a crisis axis, the live capacity is closed; the card stays shown everywhere.
    status_body = {"er_status": "saturated", "beds_free": {"icu": 2, "emergency": 3}, "note": "ضغط كبير"}
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=status_body, headers=official)
    assert r.status_code == 409 and r.json()["detail"] == "capacity_closed"

    # The commander opens an axis and activates «طاقة المستشفيات»: the official is told.
    commander = staff(["ops_manager"], gouvernorat=None)
    r = await client.post(
        "/api/v1/staff/crisis/axes",
        json={"name": f"فيضانات صفاقس {tag}", "kind": "flood", "level": 3, "gouvernorat_code": SFAX},
        headers=commander,
    )
    assert r.status_code == 201, r.text
    axis_id = r.json()["id"]
    r = await client.post(f"/api/v1/staff/crisis/axes/{axis_id}/capacity/activate", json={}, headers=commander)
    assert r.status_code == 200, r.text
    assert r.json()["activation"]["gouvernorats"] == [SFAX] and r.json()["health"] is False
    pushed = await session.scalar(
        text(
            "SELECT count(*) FROM notify.outbox "
            "WHERE payload->>'type' = 'hospital_capacity' AND payload->'data'->>'axis_id' = :a"
        ),
        {"a": axis_id},
    )
    assert pushed and pushed >= 1

    over = {**status_body, "beds_free": {"icu": 11}}
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=over, headers=official)
    assert r.status_code == 422 and r.json()["detail"] == "free_over_total"
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=status_body, headers=official)
    assert r.status_code == 201, r.text
    entered = r.json()
    assert entered["open"] is True and entered["axis_id"] == axis_id
    assert entered["hospital"]["live"]["er_status"] == "saturated" and entered["history"][0]["stale"] is False

    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    assert tab["can_manage"] is True and any(h["id"] == hid for h in tab["hospitals"])
    assert any(a["hospital_id"] == hid and a["kind"] == "saturated" for a in tab["alerts"])
    layer = (await client.get("/api/v1/staff/hospital-capacity/map", headers=staff(["operator"]))).json()
    assert any(p["id"] == hid and p["er_status"] == "saturated" and p["in_axis"] for p in layer)

    # The crew's transport screen: the card, the status and «الأنسب» for the bed needed; the choice keeps the ranking.
    leader = Leader(client, staff)
    await leader.register()
    resource = await make_resource(client, staff)
    assert (await leader.post("/shifts", write(resource_id=resource["id"], crew_size=4))).status_code == 201
    incident_id, _ = await new_incident(client, staff, place)
    r = await client.post(
        f"/api/v1/staff/incidents/{incident_id}/assignments",
        json={"resource_id": resource["id"], "order": "نقل مصاب"},
        headers=staff(["operator"]),
    )
    assert r.status_code == 201, r.text
    assignment = r.json()["id"]
    r = await leader.get(f"/missions/{assignment}/hospitals/ranked?bed=icu")
    assert r.status_code == 200, r.text
    ours = next(h for h in r.json() if h["id"] == feature_id)
    assert ours["in_axis"] and ours["er_status"] == "saturated" and ours["er_phone"]
    assert ours["has_bed"] is True and ours["rank"] >= 1
    ranking = [h["id"] for h in r.json()]
    r = await leader.post(
        f"/missions/{assignment}/hospitals/choice", {"feature_id": feature_id, "bed": "icu", "ranking": ranking}
    )
    assert r.status_code == 201, r.text
    assert r.json()["in_axis"] is True and r.json()["rank"] == ranking.index(feature_id) + 1

    # Report 16 (ز2, ز4): the casualties the crew records as taken there reach the hospital tab of the axis (by triage,
    # the choice counted once), the hospital's own page (without a name) and the axis figures.
    r = await client.post(
        f"/api/v1/staff/crisis/axes/{axis_id}/incidents", json={"incident_id": incident_id}, headers=commander
    )
    assert r.status_code == 204, r.text
    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    assert [(c["count"], c["transported"]) for c in tab["casualties"] if c["feature_id"] == feature_id] == [(1, 0)]
    for step in ("en_route", "on_scene"):
        assert (await leader.post(f"/missions/{assignment}/status", write(status=step))).status_code == 200
    for triage in ("red", "red", "yellow"):
        r = await leader.post(
            f"/missions/{assignment}/transports",
            write(triage=triage, age_band="30_44", sex="male", hospital_ref=feature_id),
        )
        assert r.status_code == 200, r.text
    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    [line] = [c for c in tab["casualties"] if c["feature_id"] == feature_id]
    assert (line["count"], line["transported"], line["by_triage"]) == (3, 3, {"red": 2, "yellow": 1})
    mine = (await client.get(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", headers=official)).json()
    assert sorted(c["triage"] for c in mine["incoming"]) == ["red", "red", "yellow"]
    assert "hospital" not in mine["incoming"][0] and "incident_id" not in mine["incoming"][0]
    figures = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}", headers=commander)).json()["axis"]["figures"]
    assert figures["transported"] == 3

    # Stopped: closed again, the entries stay readable in the axis.
    r = await client.post(f"/api/v1/staff/crisis/axes/{axis_id}/capacity/stop", headers=commander)
    assert r.status_code == 200 and r.json()["activation"]["stopped_at"]
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=status_body, headers=official)
    assert r.status_code == 409
    closing = {"summary": "انتهت الفيضانات وعادت الوحدات"}
    assert (
        await client.post(f"/api/v1/staff/crisis/axes/{axis_id}/close", json=closing, headers=commander)
    ).status_code == 200

    # Suspended: the official leaves the institution.
    r = await client.post(f"{ACCOUNTS}/{request_id}/suspend", json={"reason": "نهاية التكليف"}, headers=admin)
    assert r.status_code == 200 and r.json()["status"] == "suspended"
    assert (await client.get(f"/api/v1/orgs/{org_id}/hospitals", headers=official)).status_code == 404


# ---------------------------------------------------------------- the health crisis


async def test_health_crisis(client: httpx.AsyncClient, staff: Staff, user: User) -> None:
    admin = staff(["sysadmin"], gouvernorat=None)
    director = user()
    org_id = await active_org(client, staff, director, kind="health", name="مستشفى الأزمة الصحية (اختبار)")
    tag = uuid.uuid4().hex[:6]
    place = random_place()
    await _layer(client, admin, ["room", "command"], [(f"مستشفى الوباء {tag}", place["lat"], place["lon"])])
    base = (await client.get("/api/v1/hospitals/base", params={"q": tag}, headers=director)).json()
    r = await client.post(
        f"/api/v1/orgs/{org_id}/hospitals", json={"feature_id": base[0]["feature_id"]}, headers=director
    )
    assert r.status_code == 201, r.text
    hospital = r.json()
    hid = hospital["id"]
    card_body = {"version": hospital["version"], "category": "university", "beds_total": {"epidemic": 40, "oxygen": 20}}
    assert (
        await client.put(f"/api/v1/orgs/{org_id}/hospitals/{hid}", json=card_body, headers=director)
    ).status_code == 200

    commander = staff(["ops_manager"], gouvernorat=None)
    r = await client.post(
        "/api/v1/staff/crisis/axes",
        json={"name": f"جائحة {tag}", "kind": "health", "level": 4, "national": True, "gouvernorats": [SFAX, 11]},
        headers=commander,
    )
    assert r.status_code == 201, r.text
    axis_id = r.json()["id"]
    r = await client.post(f"/api/v1/staff/crisis/axes/{axis_id}/capacity/activate", json={}, headers=commander)
    assert r.status_code == 200, r.text
    assert r.json()["health"] is True and len(r.json()["activation"]["gouvernorats"]) == 24

    entry = {
        "er_status": "normal",
        "beds_free": {"epidemic": 2, "oxygen": 1},
        "oxygen_stock_l": 1000,
        "oxygen_daily_l": 500,
        "admissions": 12,
        "discharges": 4,
        "transfers": 1,
        "staff_absent": 3,
    }
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=entry, headers=director)
    assert r.status_code == 201, r.text
    assert r.json()["health"] is True and r.json()["hospital"]["live"]["oxygen_days"] == 2.0
    assert r.json()["next_entry_at"] is not None

    r = await client.post(
        f"/api/v1/orgs/{org_id}/hospitals/{hid}/transport",
        json={"kind": "oxygen_escort", "detail": "قافلة أكسجين من صفاقس"},
        headers=director,
    )
    assert r.status_code == 201, r.text
    transport = r.json()["id"]

    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    assert tab["health"] is True
    assert any(a["kind"] == "oxygen" and a["hospital_id"] == hid for a in tab["alerts"])
    assert any(h["id"] == hid for h in tab["oxygen_priority"])
    sfax = next(g for g in tab["gouvernorats"] if g["code"] == SFAX)
    assert sfax["level"] in ("warning", "saturated") and sfax["reported"] >= 1
    assert tab["days"] and tab["days"][-1]["admissions"] >= 12
    r = await client.post(
        f"/api/v1/staff/crisis/axes/{axis_id}/capacity/transports/{transport}",
        json={"status": "accepted"},
        headers=commander,
    )
    assert r.status_code == 200 and r.json()["status"] == "accepted"

    # An isolation centre, kept by the Civil Protection like a shelter, shown in the same tab.
    r = await client.post(
        f"/api/v1/staff/crisis/axes/{axis_id}/shelters",
        json={"name": "مركز العزل بصفاقس", "capacity": 80, "occupants": 20, "kind": "isolation"},
        headers=commander,
    )
    assert r.status_code == 201, r.text
    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    assert any(s["kind"] == "isolation" for s in tab["shelters"])

    # The axis closes: the capacity closes with it, its entries stay in the archived tab.
    closing = {"summary": "انتهت الجائحة وعادت المستشفيات إلى عملها العادي"}
    assert (
        await client.post(f"/api/v1/staff/crisis/axes/{axis_id}/close", json=closing, headers=commander)
    ).status_code == 200
    r = await client.post(f"/api/v1/orgs/{org_id}/hospitals/{hid}/capacity", json=entry, headers=director)
    assert r.status_code == 409 and r.json()["detail"] == "capacity_closed"
    tab = (await client.get(f"/api/v1/staff/crisis/axes/{axis_id}/capacity", headers=commander)).json()
    assert tab["can_manage"] is False and any(h["id"] == hid and h["live"] for h in tab["hospitals"])
