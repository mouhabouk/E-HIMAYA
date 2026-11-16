"""Shift swaps, open shifts and attendance (OS4, Yamen 2026-11-16; docs/phase-os4/design-os4.md): the rules of who may
take a post, the swap asked by an agent, accepted by another and approved by the head of the room, the open shift and
its signups, the check-in at the start of a duty, «who was on the vehicle», the rules of each gouvernorat, and the
whole idea in the system administrator's hands."""

import secrets
import uuid
from collections.abc import Callable
from datetime import UTC, date, datetime, time, timedelta
from typing import Any

import httpx
import pytest

from app.core.db import get_system_sessionmaker
from app.modules.schedule import exchange as svc
from app.modules.schedule import roster
from app.modules.schedule.domain import TUNIS
from tests.test_features import revoke, rule
from tests.test_schedule import setting, step, week

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/schedule/exchange"
G = 34  # Siliana: the rules of a gouvernorat of its own.
SITE = {"lat": 36.08, "lon": 9.37}


# ---------------------------------------------------------------- the rules alone


def _duty(day: int, hour: int = 8, hours: int = 24) -> roster.Duty:
    start = datetime(2030, 3, day, hour, tzinfo=TUNIS)
    return roster.Duty(uuid.uuid4(), start, start + timedelta(hours=hours))


def test_who_may_take_a_post() -> None:
    rules = roster.Rules()
    duty = _duty(10)
    c = roster.Candidate("b", skills={"medic": None})
    assert roster.can_take(c, duty, "medic", rules) == []
    assert roster.can_take(c, duty, "diver", rules) == ["speciality_missing"]
    c.skills["diver"] = date(2030, 3, 9)
    assert roster.can_take(c, duty, "diver", rules) == ["certificate_expired"]
    # A duty the same day, then one ending twelve hours before: no rest.
    c.duties = [_duty(10, 20, 4)]
    assert roster.can_take(c, duty, None, rules) == ["same_time"]
    c.duties = [_duty(9, 8, 12)]
    assert roster.can_take(c, duty, None, rules) == ["rest_too_short"]
    assert roster.can_take(c, duty, None, roster.Rules(min_rest_h=12)) == []
    c.duties = []
    c.absences = [(date(2030, 3, 9), date(2030, 3, 11))]
    assert roster.can_take(c, duty, None, rules) == ["on_leave"]
    # Volunteers fill only an open shift, and only when the gouvernorat opened it to them.
    v = roster.Candidate("v", volunteer=True)
    assert roster.can_take(v, duty, None, rules, open_shift=True) == ["volunteers_closed"]
    assert roster.can_take(v, duty, None, roster.Rules(volunteers_fill=True), open_shift=True) == []
    assert roster.can_take(v, duty, None, roster.Rules(volunteers_fill=True)) == ["volunteers_closed"]


def test_who_may_ask_and_who_is_proposed() -> None:
    rules = roster.Rules()
    duty = _duty(10)
    assert roster.can_ask(duty, duty.start - timedelta(hours=13), 0, rules) == []
    assert roster.can_ask(duty, duty.start - timedelta(hours=11), 0, rules) == ["notice_too_short"]
    assert roster.can_ask(duty, duty.start, 2, rules) == ["duty_started", "monthly_cap"]
    at = datetime(2030, 3, 1, tzinfo=UTC)
    staff_late = roster.Candidate("s2")
    busy = roster.Candidate("s1", duties=[_duty(10, 9, 2)])
    vol = roster.Candidate("v", volunteer=True)
    signups = [("v", at, vol), ("s1", at + timedelta(minutes=1), busy), ("s2", at + timedelta(minutes=2), staff_late)]
    proposed, rows = roster.ranked(signups, duty, None, roster.Rules(volunteers_fill=True))
    # Staff before volunteers, then in order of arrival; the first without a reason is proposed.
    assert [r[0] for r in rows] == ["s1", "s2", "v"]
    assert proposed == "s2" and rows[0][2] == ["same_time"]


def test_the_state_of_a_post_at_the_start_and_the_station_code() -> None:
    rules = roster.Rules()
    start = datetime(2030, 3, 10, 7, tzinfo=UTC)
    m = lambda n: start + timedelta(minutes=n)  # noqa: E731
    assert roster.checkin_state(start, None, m(-5), rules) == "upcoming"
    assert roster.checkin_state(start, None, m(10), rules) == "pending"
    assert roster.checkin_state(start, None, m(20), rules) == "late"
    assert roster.checkin_state(start, None, m(61), rules) == "absent"
    assert roster.checkin_state(start, m(5), m(61), rules) == "present"
    assert roster.checkin_state(start, m(16), m(61), rules) == "late_in"
    assert roster.checkin_open(start, m(1440), m(-60)) and not roster.checkin_open(start, m(1440), m(-61))
    unit = uuid.uuid4()
    code = roster.station_code(b"secret", unit, date(2030, 3, 10))
    assert len(code) == 6 and code == roster.station_code(b"secret", unit, date(2030, 3, 10))
    assert code != roster.station_code(b"secret", unit, date(2030, 3, 11))
    assert not set(code) & set("0O1IS5B8Z2")
    assert roster.distance_m(36.0, 9.0, 36.0, 9.0) == 0
    assert 1000 < roster.distance_m(36.0, 9.0, 36.01, 9.0) < 1200
    assert roster.window(date(2030, 3, 10), time(8), None)[1] - roster.window(date(2030, 3, 10), time(8), None)[0] == (
        timedelta(hours=24)
    )


# ---------------------------------------------------------------- a station, its staff and an approved duty


class Phone:
    """An agent of the register signed in to the staff app with a registered phone."""

    def __init__(self, client: httpx.AsyncClient, staff: Staff, agent: dict[str, Any]) -> None:
        self.client = client
        self.agent = agent
        self.headers = staff(
            ["field_agent"], G, sub=str(uuid.uuid4()), name=agent["full_name"], matricule=agent["matricule"]
        )
        self.device: str | None = None

    async def register(self) -> "Phone":
        r = await self.client.post(
            "/api/v1/crew/devices",
            json={"platform": "android", "label": "A15", "app_build": 1, "push_token": None},
            headers=self.headers,
        )
        assert r.status_code == 201, r.text
        self.device = r.json()["id"]
        return self

    @property
    def h(self) -> dict[str, str]:
        assert self.device is not None
        return {**self.headers, "X-Staff-Device": self.device}

    async def post(self, path: str, body: dict[str, Any] | None = None) -> httpx.Response:
        return await self.client.post(f"/api/v1/crew{path}", json=body or {}, headers=self.h)

    async def get(self, path: str) -> httpx.Response:
        return await self.client.get(f"/api/v1/crew{path}", headers=self.h)


class Station:
    def __init__(self, client: httpx.AsyncClient, staff: Staff) -> None:
        self.client = client
        self.staff = staff
        self.room = staff(["operator"], gouvernorat=G, name="قاعة سليانة")
        self.head = staff(["ops_manager"], gouvernorat=G, name="رئيس القاعة")
        self.unit: dict[str, Any] = {}
        self.vehicle: dict[str, Any] = {}
        self.agents: dict[str, dict[str, Any]] = {}
        self.monday = date(2026, 1, 5)
        self.period: dict[str, Any] | None = None

    async def build(self, names: tuple[str, ...] = ("L", "A", "B", "C")) -> "Station":
        await setting(self.client, self.staff, G, "head")
        r = await self.client.post(
            "/api/v1/staff/units",
            json={"name_ar": f"مركز {secrets.token_hex(2)}", "name_fr": f"Centre {secrets.token_hex(2)}",
                  "kind": "unit", "gouvernorat_code": G, "location": SITE, "phone": "78 000 000"},
            headers=self.head,
        )  # fmt: skip
        assert r.status_code == 201, r.text
        self.unit = r.json()
        r = await self.client.post(
            "/api/v1/staff/resources",
            json={"unit_id": self.unit["id"], "kind": "ambulance", "label": f"AMB-{secrets.token_hex(3)}"},
            headers=self.staff(["maintenance_officer"], gouvernorat=G),
        )
        assert r.status_code == 201, r.text
        self.vehicle = r.json()
        for n in names:
            r = await self.client.post(
                "/api/v1/staff/inventory/agents",
                json={"unit_id": self.unit["id"], "matricule": f"OS4-{secrets.token_hex(4)}",
                      "full_name": f"[SIM] العون {n}"},
                headers=self.staff(["personnel_officer"], gouvernorat=G),
            )  # fmt: skip
            assert r.status_code == 201, r.text
            self.agents[n] = r.json()
        # A week of a year of its own, far ahead: the swaps are asked before the duty starts.
        day = date(secrets.choice(range(2200, 2900)), secrets.choice(range(1, 12)), 10)
        self.monday = day - timedelta(days=day.weekday())
        return self

    def id(self, n: str) -> str:
        return str(self.agents[n]["id"])

    async def duty(self, offset: int, crew: list[tuple[str, str | None]]) -> dict[str, Any]:
        """An approved duty of the station on ``monday + offset`` from 08:00 for a day, its crew named."""
        if self.period is None:
            self.period = await week(self.client, self.room, self.monday)
        p = self.period
        approved = p["period"]["status"] == "approved"
        body = {"activity": "duty", "title": f"[SIM] مناوبة 24 ساعة {secrets.token_hex(2)}",
                "on_date": (self.monday + timedelta(days=offset)).isoformat(), "starts_at": "08:00",
                "unit_id": self.unit["id"], "staff_count": len(crew)}  # fmt: skip
        r = await self.client.post(
            f"/api/v1/staff/schedule/periods/{p['period']['id']}/items",
            json=body,
            headers=self.head if approved else self.room,
        )
        assert r.status_code == 201, r.text
        p = r.json()
        item = next(i for i in p["items"] if i["title"] == body["title"])
        r = await self.client.put(
            f"{URL}/items/{item['id']}/slots",
            json={"slots": [{"post": post, "agent_id": self.id(n) if n else None, "resource_id": self.vehicle["id"]}
                            for post, n in [(c[0], c[1]) for c in crew]]},
            headers=self.head if approved else self.room,
        )  # fmt: skip
        assert r.status_code == 200, r.text
        if p["period"]["status"] != "approved":
            p = (await step(self.client, self.room, p, "submit")).json()
            r = await step(self.client, self.head, p, "approve")
            assert r.status_code == 200 and r.json()["period"]["status"] == "approved", r.text
            p = r.json()
        self.period = p
        r = await self.client.get(f"{URL}/items/{item['id']}/slots", headers=self.room)
        assert r.status_code == 200, r.text
        return r.json()  # type: ignore[no-any-return]

    def at(self, offset: int, hour: int, minute: int = 0) -> datetime:
        return datetime.combine(self.monday + timedelta(days=offset), time(hour, minute), TUNIS)

    async def phone(self, n: str) -> Phone:
        return await Phone(self.client, self.staff, self.agents[n]).register()


def clock(monkeypatch: pytest.MonkeyPatch, at: datetime) -> None:
    monkeypatch.setattr(svc, "now", lambda: at)


def slot_of(duty: dict[str, Any], post: str) -> dict[str, Any]:
    return next(s for s in duty["slots"] if s["post"] == post)


# ---------------------------------------------------------------- the swap


async def test_a_swap_asked_accepted_and_approved_updates_the_roster(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build()
    clock(monkeypatch, st.at(0, 8))
    duty = await st.duty(2, [("leader", "L"), ("driver", "A")])
    # C holds a duty the same day: never offered.
    await st.duty(2, [("medic", "C")])
    driver = slot_of(duty, "driver")
    assert driver["agent"]["id"] == st.id("A") and driver["resource_label"] == st.vehicle["label"]

    a, b, c = await st.phone("A"), await st.phone("B"), await st.phone("C")
    mine = (await a.get("/roster")).json()
    assert [d["slot"]["id"] for d in mine["duties"]] == [driver["id"]] and mine["duties"][0]["can_ask"]
    assert "موقعك" in mine["privacy_note"]
    pool = {x["agent"]["id"]: x for x in (await a.get(f"/roster/slots/{driver['id']}/candidates")).json()}
    assert pool[st.id("B")]["eligible"] and pool[st.id("C")]["reasons"] == ["same_time"]
    assert st.id("A") not in pool
    # Not the slot of another, nor a colleague who may not take it.
    assert (await b.post("/roster/swaps", {"slot_id": driver["id"]})).status_code == 404
    r = await a.post("/roster/swaps", {"slot_id": driver["id"], "to_agent_id": st.id("C")})
    assert (r.status_code, r.json()["detail"]) == (409, "not_eligible")

    r = await a.post("/roster/swaps", {"slot_id": driver["id"], "to_agent_id": st.id("B"), "reason": "ظرف عائلي"})
    assert r.status_code == 201, r.text
    ex = r.json()
    assert ex["status"] == "asked" and ex["to_agent"]["id"] == st.id("B") and ex["reasons"] == []
    r = await a.post("/roster/swaps", {"slot_id": driver["id"]})
    assert (r.status_code, r.json()["detail"]) == (409, "request_live")
    assert [x["id"] for x in (await b.get("/roster")).json()["incoming"]] == [ex["id"]]
    assert (await c.post(f"/roster/swaps/{ex['id']}/accept")).status_code == 409

    r = await b.post(f"/roster/swaps/{ex['id']}/accept")
    assert r.status_code == 200 and r.json()["status"] == "accepted", r.text
    o = (await client.get(URL, params={"gouvernorat_code": G, "on": st.monday.isoformat()}, headers=st.room)).json()
    assert o["counts"]["to_approve"] >= 1 and not o["can_approve"] and o["can_crew"]
    assert o["rules"]["simulated"] and o["rules"]["min_rest_h"] == 24
    # The room sees; the head of the room approves.
    assert (await client.post(f"{URL}/requests/{ex['id']}/approve", json={}, headers=st.room)).status_code == 403
    r = await client.post(f"{URL}/requests/{ex['id']}/approve", json={}, headers=st.head)
    assert r.status_code == 200 and r.json()["status"] == "approved", r.text
    assert r.json()["decided_by_name"] == "رئيس القاعة"

    after = slot_of((await client.get(f"{URL}/items/{duty['item_id']}/slots", headers=st.room)).json(), "driver")
    assert after["agent"]["id"] == st.id("B") and after["planned_agent"]["id"] == st.id("A")
    assert after["changed_kind"] == "swap"
    # The programme itself names the crew, even for a reader of the programme alone.
    r = await client.get(f"/api/v1/staff/schedule/periods/{duty['period_id']}", headers=st.room)
    assert r.status_code == 200, r.text
    crew = next(i for i in r.json()["items"] if i["id"] == duty["item_id"])["crew"]
    assert {(x["post"], x["agent_name"]) for x in crew} >= {("driver", st.agents["B"]["full_name"])}
    # A gave this duty away: no longer theirs; B holds it.
    assert (await a.get("/roster")).json()["duties"] == []
    assert [d["slot"]["id"] for d in (await b.get("/roster")).json()["duties"]] == [driver["id"]]

    # A refused swap changes nothing; a cancelled one neither.
    duty2 = await st.duty(5, [("driver", "B")])
    r = await b.post("/roster/swaps", {"slot_id": slot_of(duty2, "driver")["id"]})
    assert r.status_code == 201 and r.json()["any_agent"], r.text
    assert (
        await client.post(f"{URL}/requests/{r.json()['id']}/refuse", json={"reason": "لا"}, headers=st.head)
    ).status_code == 422
    r = await client.post(
        f"{URL}/requests/{r.json()['id']}/refuse", json={"reason": "النقص في الفريق"}, headers=st.head
    )
    assert r.json()["status"] == "refused" and r.json()["decision_reason"] == "النقص في الفريق"
    r = await b.post("/roster/swaps", {"slot_id": slot_of(duty2, "driver")["id"]})
    assert (await b.post(f"/roster/swaps/{r.json()['id']}/cancel")).json()["status"] == "cancelled"
    # The cap of the month: two given away, asked or approved (the refused and cancelled ones do not count).
    assert (await b.get("/roster")).json()["duties"][0]["can_ask"]


async def test_the_gouvernorat_may_approve_what_meets_every_rule_by_itself(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build(("A", "B"))
    clock(monkeypatch, st.at(0, 8))
    rules = {**roster.Rules().as_dict(), "approval": "auto", "notice_h": 72}
    assert (await client.put(f"{URL}/rules/{G}", json=rules, headers=st.room)).status_code == 403
    r = await client.put(f"{URL}/rules/{G}", json=rules, headers=st.head)
    assert r.status_code == 200 and r.json()["approval"] == "auto" and r.json()["updated_by_name"] == "رئيس القاعة"
    try:
        duty = await st.duty(2, [("driver", "A")])
        a, b = await st.phone("A"), await st.phone("B")
        r = await a.post("/roster/swaps", {"slot_id": slot_of(duty, "driver")["id"], "to_agent_id": st.id("B")})
        assert (r.status_code, r.json()["reasons"]) == (409, ["notice_too_short"])
        r = await client.put(f"{URL}/rules/{G}", json={**rules, "notice_h": 12}, headers=st.head)
        assert r.status_code == 200
        ex = (
            await a.post("/roster/swaps", {"slot_id": slot_of(duty, "driver")["id"], "to_agent_id": st.id("B")})
        ).json()
        r = await b.post(f"/roster/swaps/{ex['id']}/accept")
        assert r.json()["status"] == "approved" and r.json()["decided_by_name"] == "آليا: استوفى الشروط"
    finally:
        r = await client.put(f"{URL}/rules/{G}", json=roster.Rules().as_dict(), headers=st.head)
        assert r.status_code == 200


# ---------------------------------------------------------------- the open shift


async def test_an_open_shift_goes_to_the_first_eligible_signup(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build(("A", "B", "C", "D"))
    clock(monkeypatch, st.at(0, 8))
    duty = await st.duty(3, [("leader", "A"), ("medic", None)])
    await st.duty(3, [("driver", "B")])
    medic = slot_of(duty, "medic")
    assert (await client.post(f"{URL}/open", json={"slot_id": medic["id"]}, headers=st.room)).status_code == 403
    r = await client.post(f"{URL}/open", json={"slot_id": medic["id"], "reason": "عون في إجازة مرضية"}, headers=st.head)
    assert r.status_code == 201 and r.json()["status"] == "open", r.text
    ex = r.json()
    b, c, d = await st.phone("B"), await st.phone("C"), await st.phone("D")
    shown = {x["request"]["id"]: x for x in (await c.get("/roster")).json()["open_shifts"]}
    assert shown[ex["id"]]["eligible"] and not shown[ex["id"]]["signed"]
    # B already holds a duty that day.
    r = await b.post(f"/roster/open/{ex['id']}/signup")
    assert (r.status_code, r.json()["reasons"]) == (409, ["same_time"])
    assert (await c.post(f"/roster/open/{ex['id']}/signup")).json()["signed"]
    assert (await d.post(f"/roster/open/{ex['id']}/signup")).json()["signed"]
    o = (await client.get(URL, params={"gouvernorat_code": G, "on": st.monday.isoformat()}, headers=st.head)).json()
    req = next(x for x in o["requests"] if x["id"] == ex["id"])
    assert [s["agent"]["id"] for s in req["signups"]] == [st.id("C"), st.id("D")]
    assert req["proposed"] == st.id("C") and o["can_approve"] and o["can_post"]
    # Another than the one proposed: with a reason.
    r = await client.post(f"{URL}/requests/{ex['id']}/approve", json={"agent_id": st.id("D")}, headers=st.head)
    assert (r.status_code, r.json()["detail"]) == (422, "reason_required")
    r = await client.post(
        f"{URL}/requests/{ex['id']}/approve",
        json={"agent_id": st.id("D"), "reason": "أقرب إلى المركز"},
        headers=st.head,
    )
    assert r.status_code == 200 and r.json()["status"] == "filled" and r.json()["to_agent"]["id"] == st.id("D")
    after = slot_of((await client.get(f"{URL}/items/{duty['item_id']}/slots", headers=st.room)).json(), "medic")
    assert after["agent"]["id"] == st.id("D") and after["changed_kind"] == "open"
    assert (await c.post(f"/roster/open/{ex['id']}/withdraw")).status_code == 409

    # Withdrawn by the room; the worker widens a shift nobody took and expires one past its start.
    duty2 = await st.duty(4, [("medic", None)])
    ex2 = (await client.post(f"{URL}/open", json={"slot_id": slot_of(duty2, "medic")["id"]}, headers=st.head)).json()
    async with get_system_sessionmaker()() as s, s.begin():
        await svc.tick(s, st.at(0, 9))
    o = (await client.get(URL, params={"gouvernorat_code": G, "on": st.monday.isoformat()}, headers=st.head)).json()
    assert next(x for x in o["requests"] if x["id"] == ex2["id"])["widened_at"]
    r = await client.post(f"{URL}/requests/{ex2['id']}/withdraw", headers=st.head)
    assert r.json()["status"] == "withdrawn"


# ---------------------------------------------------------------- attendance


async def test_the_check_in_at_the_start_of_a_duty(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build(("L", "A", "B", "C"))
    clock(monkeypatch, st.at(0, 8))
    duty = await st.duty(1, [("leader", "L"), ("driver", "A"), ("medic", "B"), ("firefighter", "C")])
    lead, a, b = await st.phone("L"), await st.phone("A"), await st.phone("B")
    driver, medic, fire = slot_of(duty, "driver"), slot_of(duty, "medic"), slot_of(duty, "firefighter")
    r = await a.post("/attendance/checkin", {"slot_id": driver["id"], "code": "AAAAAA"})
    assert (r.status_code, r.json()["detail"]) == (409, "checkin_closed")

    clock(monkeypatch, st.at(1, 8, 5))
    r = await a.post("/attendance/checkin", {"slot_id": driver["id"], "code": "AAAAAA"})
    assert (r.status_code, r.json()["detail"]) == (422, "code_wrong")
    r = await client.get(
        f"{URL}/station-code/{st.unit['id']}",
        params={"on": (st.monday + timedelta(days=1)).isoformat()},
        headers=st.room,
    )
    assert r.status_code == 200 and r.json()["qr_svg"].startswith("data:image/svg+xml"), r.text
    code = r.json()["code"]
    r = await a.post("/attendance/checkin", {"slot_id": driver["id"], "code": code.lower()})
    assert r.status_code == 200 and r.json()["attendance"]["state"] == "present", r.text
    # By the place: too far, then at the door; only the distance is kept.
    r = await b.post("/attendance/checkin", {"slot_id": medic["id"], "lat": SITE["lat"] + 0.05, "lon": SITE["lon"]})
    assert (r.status_code, r.json()["detail"]) == (422, "too_far")
    clock(monkeypatch, st.at(1, 8, 20))
    r = await b.post("/attendance/checkin", {"slot_id": medic["id"], **SITE})
    assert r.status_code == 200 and r.json()["attendance"]["state"] == "late_in", r.text
    async with get_system_sessionmaker()() as s:
        from sqlalchemy import text

        row = (
            await s.execute(
                text("SELECT method, distance_m FROM sched.attendance WHERE slot_id = :s"), {"s": medic["id"]}
            )
        ).one()
    assert row == ("place", 0)

    # C forgot: the leader is alerted after the grace, the room sees them absent after the limit.
    async with get_system_sessionmaker()() as s, s.begin():
        done = await svc.tick(s, st.at(1, 8, 20))
    assert done["late"] >= 1
    clock(monkeypatch, st.at(1, 9, 30))
    async with get_system_sessionmaker()() as s, s.begin():
        await svc.tick(s, st.at(1, 9, 30))
    o = (
        await client.get(
            URL,
            params={"gouvernorat_code": G, "on": (st.monday + timedelta(days=1)).isoformat(), "days": 1},
            headers=st.room,
        )
    ).json()
    states = {
        x["post"]: x["attendance"]["state"] for d in o["duties"] if d["item_id"] == duty["item_id"] for x in d["slots"]
    }
    assert states == {"leader": "absent", "driver": "present", "medic": "late_in", "firefighter": "absent"}
    # The leader confirms for C (no phone); an agent who is not the leader may not.
    assert (await a.post(f"/attendance/{fire['id']}", {"state": "present"})).status_code == 403
    crew = (await lead.get("/attendance/crew")).json()["duty"]
    assert crew["item_id"] == duty["item_id"]
    r = await lead.post(f"/attendance/{fire['id']}", {"state": "present"})
    assert r.status_code == 200, r.text
    x = next(s for s in r.json()["duty"]["slots"] if s["id"] == fire["id"])
    assert x["attendance"]["method"] == "leader" and x["attendance"]["by_name"] == st.agents["L"]["full_name"]
    # The room marks too.
    r = await client.post(
        f"{URL}/attendance/{slot_of(duty, 'leader')['id']}", json={"state": "present"}, headers=st.room
    )
    assert r.status_code == 200
    stats = (
        await client.get(
            f"{URL}/stats", params={"gouvernorat_code": G, "month": st.monday.isoformat()}, headers=st.room
        )
    ).json()
    row = next(x for x in stats["rows"] if x["unit_id"] == st.unit["id"])
    assert row["posts_due"] >= 4 and row["confirmed"] == 4 and row["late"] >= 1


# ---------------------------------------------------------------- who was on the vehicle


async def test_who_was_on_the_vehicle_and_every_look_is_logged(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build(("A", "B"))
    clock(monkeypatch, st.at(0, 8))
    duty = await st.duty(2, [("driver", "A")])
    a = await st.phone("A")
    ex = (await a.post("/roster/swaps", {"slot_id": slot_of(duty, "driver")["id"], "to_agent_id": st.id("B")})).json()
    await (await st.phone("B")).post(f"/roster/swaps/{ex['id']}/accept")
    assert (await client.post(f"{URL}/requests/{ex['id']}/approve", json={}, headers=st.head)).status_code == 200
    day = (st.monday + timedelta(days=2)).isoformat()
    assert (await client.get(f"{URL}/crew-log", params={"on": day}, headers=st.room)).status_code == 422
    r = await client.get(f"{URL}/crew-log", params={"on": day, "resource_id": st.vehicle["id"]}, headers=st.room)
    assert r.status_code == 200, r.text
    log = r.json()
    slot = log["duties"][0]["slots"][0]
    assert slot["agent"]["id"] == st.id("B") and slot["planned_agent"]["id"] == st.id("A")
    assert [x["id"] for x in log["requests"]] == [ex["id"]]
    # The next day still shows a duty that ran past midnight.
    r = await client.get(
        f"{URL}/crew-log",
        params={"on": (st.monday + timedelta(days=3)).isoformat(), "agent_id": st.id("A")},
        headers=st.room,
    )
    assert r.status_code == 200 and len(r.json()["duties"]) == 1
    # Another gouvernorat does not look.
    other = staff(["operator"], gouvernorat=61)
    assert (
        await client.get(f"{URL}/crew-log", params={"on": day, "resource_id": st.vehicle["id"]}, headers=other)
    ).status_code == 404
    async with get_system_sessionmaker()() as s:
        from sqlalchemy import text

        n = await s.scalar(text("SELECT count(*) FROM sched.crew_lookup WHERE resource_id = :r OR agent_id = :a"),
                           {"r": st.vehicle["id"], "a": st.id("A")})  # fmt: skip
    assert n == 2


# ---------------------------------------------------------------- the axis


async def test_the_whole_idea_in_the_hands_of_the_system_administrator(
    client: httpx.AsyncClient, staff: Staff, monkeypatch: pytest.MonkeyPatch
) -> None:
    st = await Station(client, staff).build(("A",))
    clock(monkeypatch, st.at(0, 8))
    duty = await st.duty(2, [("driver", "A")])
    a = await st.phone("A")
    assert (await a.get("/roster")).status_code == 200
    # The «who was on the vehicle» look, hidden for the room only.
    r = await rule(
        client, staff, feature_key="schedule_exchange.crew_log", effect="hide", target_kind="role", target="operator"
    )
    assert r.status_code == 201, r.text
    try:
        day = (st.monday + timedelta(days=2)).isoformat()
        q = {"on": day, "resource_id": st.vehicle["id"]}
        assert (await client.get(f"{URL}/crew-log", params=q, headers=st.room)).status_code == 403
        assert (await client.get(f"{URL}/crew-log", params=q, headers=st.head)).status_code == 200
        assert (await client.get(URL, params={"gouvernorat_code": G}, headers=st.room)).status_code == 200
    finally:
        await revoke(client, staff, r.json()["id"])
    # Stopped for everyone: every screen closes, the programme still names the crew.
    r = await rule(client, staff, feature_key="idea.shift_exchange", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    try:
        r2 = await client.get(URL, params={"gouvernorat_code": G}, headers=st.head)
        assert (r2.status_code, r2.json()["detail"]) == (403, "feature_hidden")
        assert (await a.get("/roster")).status_code == 403
        assert (
            await a.post("/attendance/checkin", {"slot_id": slot_of(duty, "driver")["id"], "code": "AAAAAA"})
        ).status_code == 403
        r2 = await client.get(f"/api/v1/staff/schedule/periods/{duty['period_id']}", headers=st.room)
        assert r2.status_code == 200
        assert next(i for i in r2.json()["items"] if i["id"] == duty["item_id"])["crew"]
    finally:
        await revoke(client, staff, r.json()["id"])
    assert (await a.get("/roster")).status_code == 200
