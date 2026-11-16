"""Field survey (FS1, Yamen 2026-11-16; additions/29-field-survey, docs/phase-fs/design-fs.md): the rules without the
database (merge, conflicts, values), then the whole path: the administrator creates a layer from a kind of the
settings and assigns agents; the phones send captures as they are; the server refuses the unassigned, sets aside a
weak accuracy, merges, draws the conflicts and duplicates; the administrator or the mapping team settles, splits,
merges and approves; the integrity check; registering on the interactive map, shown or hidden; an existing layer
called up; points added from a file only while the layer is hidden; the agent's withdrawal; the axis stopped."""

import math
import secrets
import uuid
from collections.abc import Callable
from datetime import UTC, datetime, timedelta
from typing import Any

import httpx

from app.modules.survey import domain
from tests.test_features import revoke, rule

Staff = Callable[..., dict[str, str]]
URL = "/api/v1/staff/survey"
G = 32  # Jendouba


def off(lat: float, lon: float, north: float, east: float) -> tuple[float, float]:
    return lat + north / 111_320, lon + east / (111_320 * math.cos(math.radians(lat)))


# ---------------------------------------------------------------- the rules alone


def test_merge_weighted_and_borderline() -> None:
    a, b, c = (
        domain.Cap(uuid.uuid4(), *off(36.6, 8.9, n, 0), acc, ag)  # type: ignore[call-arg]
        for n, acc, ag in ((0, 5, "x"), (20, 10, "y"), (120, 5, "x"))
    )
    pts = domain.merge([], [a, b, c], 50)
    assert [len(p.caps) for p in pts] == [2, 1]
    # Weighted by 1/accuracy²: four times closer to the 5 m capture.
    assert abs(domain.distance_m(pts[0].lat, pts[0].lon, a.lat, a.lon) - 4) < 0.5
    # A rejected point takes no new capture; a fixed point does not move.
    fixed = domain.Pt("p", a.lat, a.lon, fixed=True)
    rejected = domain.Pt("r", c.lat, c.lon, target=False)
    out = domain.merge([fixed, rejected], [b, c], 50)
    assert (out[0].lat, out[0].lon) == (a.lat, a.lon) and [x.id for x in out[0].caps] == [b.id]
    assert out[2].key == f"seed:{c.id}"

    L1, L2 = uuid.uuid4(), uuid.uuid4()
    p = lambda i, layer, n, e, state="proposed", locked=False: domain.P(  # noqa: E731
        uuid.UUID(int=i), layer, *off(36.6, 8.9, n, e), 50, state, locked, i
    )
    found = {f.kind: f for f in domain.pair_conflicts([p(1, L1, 0, 0), p(2, L1, 52, 0), p(3, L2, 0, 15)])}
    assert set(found) == {"cross", "border"} and round(found["border"].distance_m) == 52
    # The point to settle first is the newer one, and two approved points raise nothing.
    assert found["cross"].point == uuid.UUID(int=3)
    assert domain.pair_conflicts([p(1, L1, 0, 0, "approved"), p(3, L2, 0, 15, "approved")]) == []
    # Two points a decision kept apart (both locked) are not borderline any more.
    assert domain.pair_conflicts([p(1, L1, 0, 0, locked=True), p(2, L1, 48, 0, locked=True)]) == []


def test_values_and_proposal() -> None:
    fields = [{"key": "name", "type": "text"}, {"key": "photo", "type": "photo"}]
    values, differ = domain.merged_values(
        [{"name": "بئر  الحي", "photo": "a"}, {"name": "بئر الحي", "photo": "b"}, {"name": "بئر السوق"}], fields
    )
    assert values["name"] == "بئر الحي" and differ == ["name"]
    assert domain.missing_required([{"key": "name", "required": True}], {"name": " "}) == []
    assert domain.missing_required([{"key": "name", "required": True}], {}) == ["name"]
    assert domain.proposal("proposed", 2, False) == "confirmed"
    assert domain.proposal("proposed", 1, False) == "proposed"
    assert domain.proposal("proposed", 3, True) == "conflict"
    assert [domain.TEMPLATES[k]["radius_m"] for k in ("hotels", "schools", "hospitals", "blue_points")] == [
        20,
        30,
        40,
        50,
    ]


# ---------------------------------------------------------------- the path


class Phone:
    def __init__(self, client: httpx.AsyncClient, staff: Staff, agent: dict[str, Any], mine: set[str]) -> None:
        self.client = client
        self.agent = agent
        # The layers of this test only: other tests' open layers of the same gouvernorat stay in the database.
        self.mine = mine
        self.headers = staff(
            ["field_agent"], G, sub=str(uuid.uuid4()), name=agent["full_name"], matricule=agent["matricule"]
        )
        self.h: dict[str, str] = {}

    async def register(self) -> "Phone":
        r = await self.client.post(
            "/api/v1/crew/devices",
            headers=self.headers,
            json={"platform": "android", "label": "A15", "app_build": 1, "push_token": None},
        )
        assert r.status_code == 201, r.text
        self.h = {**self.headers, "X-Staff-Device": r.json()["id"]}
        return self

    async def screen(self) -> dict[str, Any]:
        r = await self.client.get("/api/v1/crew/survey", headers=self.h)
        assert r.status_code == 200, r.text
        body: dict[str, Any] = r.json()
        body["layers"] = [x for x in body["layers"] if x["id"] in self.mine]
        return body

    async def capture(self, layer: str, at: tuple[float, float], acc: float = 6, **values: Any) -> dict[str, Any]:
        cid = str(uuid.uuid4())
        r = await self.client.post(
            "/api/v1/crew/survey/captures",
            headers=self.h,
            json={
                "captures": [
                    {
                        "client_id": cid,
                        "layer_id": layer,
                        "lat": at[0],
                        "lon": at[1],
                        "accuracy_m": acc,
                        "captured_at": datetime.now(UTC).isoformat(),
                        "values": values,
                    }
                ]
            },
        )
        assert r.status_code == 200, r.text
        return {"client_id": cid, **r.json()["results"][0]}


class Survey:
    def __init__(self, client: httpx.AsyncClient, staff: Staff) -> None:
        self.client = client
        self.staff = staff
        self.admin = staff(["sysadmin"], gouvernorat=None, sub=f"admin-{secrets.token_hex(3)}", name="مدير النظام")
        # A place of its own in Jendouba for every test (conflicts are drawn across every layer).
        self.base = (36.45 + secrets.randbelow(1500) / 10_000, 8.55 + secrets.randbelow(3000) / 10_000)
        self.mine: set[str] = set()
        self.agents: list[dict[str, Any]] = []
        self.unit: dict[str, Any] = {}

    def at(self, north: float, east: float) -> tuple[float, float]:
        return off(*self.base, north, east)

    async def build(self, n: int = 3) -> "Survey":
        r = await self.client.post(
            "/api/v1/staff/units",
            json={
                "name_ar": f"مركز {secrets.token_hex(2)}",
                "name_fr": f"Centre {secrets.token_hex(2)}",
                "kind": "unit",
                "gouvernorat_code": G,
                "location": {"lat": self.base[0], "lon": self.base[1]},
                "phone": "78 000 000",
            },
            headers=self.staff(["ops_manager"], gouvernorat=G),
        )
        assert r.status_code == 201, r.text
        self.unit = r.json()
        for i in range(n):
            r = await self.client.post(
                "/api/v1/staff/inventory/agents",
                json={
                    "unit_id": self.unit["id"],
                    "matricule": f"FS1-{secrets.token_hex(4)}",
                    "full_name": f"[SIM] عون المسح {i}",
                },
                headers=self.staff(["personnel_officer"], gouvernorat=G),
            )
            assert r.status_code == 201, r.text
            self.agents.append(r.json())
        return self

    async def layer(self, template: str = "blue_points", **body: Any) -> dict[str, Any]:
        key = f"fs_{secrets.token_hex(4)}"
        r = await self.client.post(
            f"{URL}/layers",
            headers=self.admin,
            json={"key": key, "name": f"[SIM] {key}", "one": "نقطة", "template": template, "area": [G], **body},
        )
        assert r.status_code == 201, r.text
        self.mine.add(r.json()["id"])
        return r.json()  # type: ignore[no-any-return]

    async def assign(self, layer: dict[str, Any], *rows: dict[str, Any]) -> None:
        r = await self.client.put(
            f"{URL}/layers/{layer['id']}/assignees", headers=self.admin, json={"assignees": list(rows)}
        )
        assert r.status_code == 200, r.text

    async def phone(self, i: int) -> Phone:
        return await Phone(self.client, self.staff, self.agents[i], self.mine).register()

    async def map(self, layer: dict[str, Any], h: dict[str, str] | None = None) -> dict[str, Any]:
        r = await self.client.get(f"{URL}/layers/{layer['id']}/map", headers=h or self.admin)
        assert r.status_code == 200, r.text
        return r.json()  # type: ignore[no-any-return]

    async def conflicts(self, layer: dict[str, Any]) -> dict[str, Any]:
        r = await self.client.get(f"{URL}/conflicts", params={"layer_id": layer["id"]}, headers=self.admin)
        assert r.status_code == 200, r.text
        return r.json()  # type: ignore[no-any-return]

    async def resolve(self, conflict: dict[str, Any], action: str, **body: Any) -> httpx.Response:
        return await self.client.post(
            f"{URL}/conflicts/{conflict['id']}/resolve", headers=self.admin, json={"action": action, **body}
        )


async def test_admin_only_layers_kinds_and_fields(client: httpx.AsyncClient, staff: Staff) -> None:
    sv = Survey(client, staff)
    # The screen is the system administrator's: a room or a national operator is refused.
    for h in (staff(["ops_manager"], gouvernorat=None), staff(["operator"], gouvernorat=G)):
        assert (await client.get(URL, headers=h)).status_code == 403
        r = await client.post(f"{URL}/layers", headers=h, json={"key": "fs_x", "name": "x", "one": "x"})
        assert r.status_code == 403
    # The kinds of the settings: the built-in distances, and a kind added with its own distance.
    r = await client.get(URL, headers=sv.admin)
    assert r.status_code == 200
    kinds = {p["key"]: p["radius_m"] for p in r.json()["presets"]}
    assert {k: kinds[k] for k in ("hotels", "schools", "hospitals", "blue_points")} == {
        "hotels": 20,
        "schools": 30,
        "hospitals": 40,
        "blue_points": 50,
    }
    key = f"fuel_{secrets.token_hex(3)}"
    r = await client.put(f"{URL}/presets/{key}", headers=sv.admin, json={"name": "[SIM] محطات الوقود", "radius_m": 25})
    assert r.status_code == 200 and any(p["key"] == key and p["radius_m"] == 25 for p in r.json())
    assert (await sv.layer(key))["radius_m"] == 25
    hotels = await sv.layer("hotels")
    assert hotels["radius_m"] == 20 and [f["key"] for f in hotels["fields"]][:3] == ["name", "stars", "capacity"]
    # The administrator changes the distance and the fields of a layer.
    r = await client.patch(
        f"{URL}/layers/{hotels['id']}",
        headers=sv.admin,
        json={
            "radius_m": 35,
            "fields": [
                {"key": "name", "label": "الاسم", "type": "text", "required": True},
                {"key": "stars", "label": "النجوم", "type": "stars", "min": 1, "max": 5},
            ],
        },
    )
    assert r.status_code == 200 and r.json()["radius_m"] == 35 and len(r.json()["fields"]) == 2
    r = await client.patch(
        f"{URL}/layers/{hotels['id']}",
        headers=sv.admin,
        json={"fields": [{"key": "a", "label": "a"}, {"key": "a", "label": "b"}]},
    )
    assert r.status_code == 422
    r = await client.delete(f"{URL}/presets/{key}", headers=sv.admin)
    assert r.status_code == 200 and all(p["key"] != key for p in r.json())


async def test_captures_merge_conflicts_decisions_and_publishing(client: httpx.AsyncClient, staff: Staff) -> None:
    sv = await Survey(client, staff).build(4)
    blue = await sv.layer("blue_points")
    school = await sv.layer("schools")
    await sv.assign(
        blue, {"kind": "agent", "agent_id": sv.agents[0]["id"]}, {"kind": "agent", "agent_id": sv.agents[1]["id"]}
    )
    r = await client.post(
        f"{URL}/groups",
        headers=sv.admin,
        json={"name": f"[SIM] فريق {secrets.token_hex(3)}", "agent_ids": [sv.agents[2]["id"]]},
    )
    assert r.status_code == 201
    await sv.assign(school, {"kind": "group", "group_id": r.json()["id"]})
    a0, a1, a2, a3 = [await sv.phone(i) for i in range(4)]

    # The screen shows to the assigned agents only, with the fields the agent fills in.
    assert [x["id"] for x in (await a0.screen())["layers"]] == [blue["id"]]
    assert (await a2.screen())["layers"][0]["via"] == ["المجموعة"]
    assert (await a3.screen())["layers"] == []

    # Captures as they are: two agents at one water point, a third capture 52 m away, a weak one, an unassigned one.
    c1 = await a0.capture(blue["id"], sv.at(0, 0), 5, name="فوهة 1", state="صالحة")
    c2 = await a1.capture(blue["id"], sv.at(8, 0), 10, name="فوهة 1", state="معطّبة")
    c3 = await a0.capture(blue["id"], sv.at(54, 0), 5, name="فوهة 2", state="صالحة")
    weak = await a1.capture(blue["id"], sv.at(400, 0), 45, name="فوهة 3", state="صالحة")
    assert [c["result"] for c in (c1, c2, c3, weak)] == ["received", "received", "received", "weak"]
    assert (await a3.capture(blue["id"], sv.at(0, 0)))["result"] == "refused"
    assert (await a3.capture(school["id"], sv.at(0, 0)))["result"] == "refused"
    # The same capture sent twice (the offline queue retried) is kept once.
    r = await client.post(
        "/api/v1/crew/survey/captures",
        headers=a0.h,
        json={
            "captures": [
                {
                    "client_id": c1["client_id"],
                    "layer_id": blue["id"],
                    "lat": 1,
                    "lon": 1,
                    "accuracy_m": 5,
                    "captured_at": datetime.now(UTC).isoformat(),
                }
            ]
        },
    )
    assert r.json()["results"][0]["result"] == "duplicate"
    # A school where the first water point stands.
    await a2.capture(school["id"], sv.at(3, 10), 6, name="مدرسة النور")

    m = await sv.map(blue)
    pts = sorted(m["points"], key=lambda p: p["number"])
    assert len(pts) == 2 and pts[0]["agents"] == 2 and pts[0]["captures"] == 2
    # Weighted by accuracy: nearer to the 5 m capture.
    assert domain.distance_m(pts[0]["lat"], pts[0]["lon"], *sv.at(0, 0)) < 3
    conf = await sv.conflicts(blue)
    kinds = sorted(c["kind"] for c in conf["conflicts"])
    assert kinds == ["border", "cross", "diff", "weak"], kinds
    assert [d["number"] for d in conf["duplicates"]] == [pts[0]["number"]]
    by = {c["kind"]: c for c in conf["conflicts"]}
    # The newer point is settled first: the school, against the water point.
    assert by["cross"]["point"]["layer_id"] == school["id"] and by["cross"]["other"]["id"] == pts[0]["id"]
    assert by["diff"]["detail"]["fields"] == ["state"]

    # A mapping team member works on the layer lent to them, and on that one only.
    team = staff(["content_editor"], gouvernorat=None, sub=f"gis-{secrets.token_hex(3)}", name="فريق الخرائط")
    assert (await client.get(f"{URL}/layers/{blue['id']}/map", headers=team)).status_code == 404
    r = await client.put(
        f"{URL}/layers/{blue['id']}/team",
        headers=sv.admin,
        json={"members": [{"subject": _sub(team), "name": "فريق الخرائط"}]},
    )
    assert r.status_code == 200
    assert (await sv.map(blue, team))["layer"]["can_manage"] is False
    assert [x["id"] for x in (await client.get(URL, headers=team)).json()["layers"]] == [blue["id"]]
    assert (await client.get(f"{URL}/layers/{school['id']}/map", headers=team)).status_code == 404

    # Settling: the school stays where it is and both are right; the borderline pair are two points; the weak
    # accuracy is accepted; the values of the merged captures are kept.
    r = await sv.resolve(by["cross"], "move")
    assert r.status_code == 422
    assert (await sv.resolve(by["cross"], "adjacent")).status_code == 200
    assert (await sv.resolve(by["diff"], "keep")).status_code == 200
    assert (await sv.resolve(by["diff"], "keep")).status_code == 409
    r = await client.post(f"{URL}/conflicts/{by['border']['id']}/resolve", headers=team, json={"action": "separate"})
    assert r.status_code == 200, r.text
    assert (await sv.resolve(by["weak"], "accept")).status_code == 200
    conf = await sv.conflicts(blue)
    assert conf["conflicts"] == [], conf["conflicts"]
    m = await sv.map(blue)
    assert len(m["points"]) == 3  # the weak capture, accepted, is a point of its own

    # Not ready: points not decided. The team approves the confirmed ones, the administrator the rest.
    r = await client.get(f"{URL}/layers/{blue['id']}/check", headers=sv.admin)
    assert r.json()["ready"] is False and not next(c for c in r.json()["checks"] if c["key"] == "decided")["ok"]
    r = await client.post(f"{URL}/layers/{blue['id']}/approve-confirmed", headers=team)
    assert r.status_code == 200 and r.json()["counts"]["approved"] == 1
    rest = [p["id"] for p in (await sv.map(blue))["points"] if p["state"] == "proposed"]
    r = await client.post(
        f"{URL}/layers/{blue['id']}/decide", headers=sv.admin, json={"point_ids": rest, "state": "approved"}
    )
    assert r.status_code == 200
    r = await client.get(f"{URL}/layers/{blue['id']}/check", headers=sv.admin)
    assert r.json()["ready"] is True, r.json()

    # Publishing is the administrator's alone: registered and kept hidden, then shown.
    r = await client.post(f"{URL}/layers/{blue['id']}/publish", headers=team, json={})
    assert r.status_code == 403
    r = await client.post(f"{URL}/layers/{blue['id']}/publish", headers=sv.admin, json={"show": False})
    assert r.status_code == 200, r.text
    pub = r.json()
    assert pub["version"] == 1 and pub["features"] == 3 and pub["layer"]["map_status"] == "paused"
    feats = await client.get(f"/api/v1/staff/layers/{pub['map_layer_key']}/features", headers=sv.admin)
    assert feats.status_code == 200 and len(feats.json()["items"]) == 3
    # Points are added only while the layer is hidden from the rooms.
    r = await client.post(f"{URL}/layers/{blue['id']}/visibility", params={"show": True}, headers=sv.admin)
    assert r.status_code == 200 and r.json()["map_status"] == "published"
    lat, lon = sv.at(900, 0)
    r = await client.post(
        f"{URL}/layers/{blue['id']}/points/bulk",
        headers=sv.admin,
        json={"points": [{"lat": lat, "lon": lon, "values": {"name": "x"}}]},
    )
    assert r.status_code == 409 and r.json()["detail"] == "hide_the_layer_first"

    # The agent withdraws an approved capture: the point stays, a row of the conflicts table says so.
    r = await client.post(f"/api/v1/crew/survey/captures/{c3['client_id']}/withdraw", headers=a1.h)
    assert r.status_code == 404  # not theirs
    r = await client.post(f"/api/v1/crew/survey/captures/{c3['client_id']}/withdraw", headers=a0.h)
    assert r.status_code == 200 and r.json()["status"] == "withdrawn"
    conf = await sv.conflicts(blue)
    assert [c["kind"] for c in conf["conflicts"]] == ["withdrawn"]
    assert len((await sv.map(blue))["points"]) == 3

    # Exports carry the coordinates (five decimals).
    r = await client.get(f"{URL}/layers/{blue['id']}/export", params={"fmt": "csv"}, headers=team)
    assert r.status_code == 200 and f"{pts[0]['lat']:.5f}" in r.text
    r = await client.get(f"{URL}/layers/{blue['id']}/export", params={"fmt": "geojson"}, headers=sv.admin)
    assert len(r.json()["features"]) == 3


def _sub(headers: dict[str, str]) -> str:
    import jwt

    claims: dict[str, Any] = jwt.decode(headers["Authorization"].split()[1], options={"verify_signature": False})
    return str(claims["sub"])


async def test_split_merge_bulk_and_existing_layer(client: httpx.AsyncClient, staff: Staff) -> None:
    sv = await Survey(client, staff).build(2)
    blue = await sv.layer("blue_points")
    await sv.assign(blue, {"kind": "unit", "unit_id": sv.unit["id"]})
    a0, a1 = await sv.phone(0), await sv.phone(1)
    assert (await a1.screen())["layers"][0]["via"] == ["المركز"]
    # Two real water points 30 m apart are merged by the server: the administrator splits them.
    x = await a0.capture(blue["id"], sv.at(0, 0), 5, name="أ")
    y = await a1.capture(blue["id"], sv.at(0, 30), 5, name="ب")
    pts = (await sv.map(blue))["points"]
    assert len(pts) == 1 and pts[0]["captures"] == 2
    caps = {c["client_id"]: c["id"] for c in (await sv.map(blue))["captures"]}
    r = await client.post(
        f"{URL}/points/{pts[0]['id']}/split",
        headers=sv.admin,
        json={"groups": [[caps[x["client_id"]]], [caps[y["client_id"]]]]},
    )
    assert r.status_code == 200, r.text
    assert len(r.json()) == 2 and all(p["locked"] for p in r.json())
    # A new capture beside them joins the nearest, they never merge again, and no conflict is raised.
    await a0.capture(blue["id"], sv.at(0, 28), 5, name="ب")
    pts = sorted((await sv.map(blue))["points"], key=lambda p: p["number"])
    assert [p["captures"] for p in pts] == [1, 2]
    assert (await sv.conflicts(blue))["conflicts"] == []
    # Merging the selected points, even beyond the radius, at the place of one of them.
    far = await a0.capture(blue["id"], sv.at(300, 0), 5, name="أ")
    pts = (await sv.map(blue))["points"]
    first = min(pts, key=lambda p: p["number"])
    other = next(p for p in pts if p["captures"] == 1 and p["id"] != first["id"])
    r = await client.post(
        f"{URL}/points/merge", headers=sv.admin, json={"point_ids": [first["id"], other["id"]], "at": first["id"]}
    )
    assert r.status_code == 200 and r.json()["captures"] == 2 and r.json()["lat"] == first["lat"]
    assert far["result"] == "received"

    # Points from a file go through the same table: one merges into a point, one is new.
    lat, lon = sv.at(2, 30)
    lat2, lon2 = sv.at(700, 0)
    r = await client.post(
        f"{URL}/layers/{blue['id']}/points/bulk",
        headers=sv.admin,
        json={
            "source": "points.csv",
            "points": [
                {"lat": lat, "lon": lon, "values": {"name": "ب"}},
                {"lat": lat2, "lon": lon2, "values": {"name": "د"}},
            ],
        },
    )
    assert r.status_code == 201, r.text
    assert r.json()["added"] == 2 and r.json()["merged_into_existing"] == 1 and r.json()["new_points"] == 1
    # One point placed by hand is approved at once.
    lat3, lon3 = sv.at(-500, 0)
    r = await client.post(
        f"{URL}/layers/{blue['id']}/points", headers=sv.admin, json={"lat": lat3, "lon": lon3, "values": {"name": "هـ"}}
    )
    assert r.status_code == 201 and r.json()["state"] == "approved" and r.json()["gouvernorat_code"] == G
    # The card of a point is updated by hand.
    r = await client.patch(f"{URL}/points/{r.json()['id']}", headers=sv.admin, json={"values": {"state": "مغلقة"}})
    assert r.status_code == 200 and r.json()["values"] == {"name": "هـ", "state": "مغلقة"}

    # An existing layer of the map called up: its places are approved points; publishing updates the same layer.
    key = f"fs_src_{secrets.token_hex(3)}"
    r = await client.post(
        "/api/v1/staff/layers",
        headers=sv.admin,
        json={
            "key": key,
            "name": {"ar": "[SIM] شواطئ", "fr": "Plages", "en": "Beaches"},
            "icon": "pin",
            "colour": "#00695C",
            "source": "SIM",
            "licence": "SIM",
            "status": "published",
            "reason": "[SIM] اختبار المسح الميداني",
        },
    )
    assert r.status_code == 201, r.text
    blat, blon = sv.at(0, 2000)
    r = await client.post(
        f"/api/v1/staff/layers/{key}/features",
        headers=sv.admin,
        json={
            "name": "شاطئ الزان",
            "lat": blat,
            "lon": blon,
            "props": {"guarded": "نعم"},
            "reason": "[SIM] اختبار المسح الميداني",
        },
    )
    assert r.status_code == 201, r.text
    r = await client.post(
        f"{URL}/layers/from-existing",
        headers=sv.admin,
        json={"layer_key": key, "key": f"fs_{secrets.token_hex(4)}", "one": "شاطئ"},
    )
    assert r.status_code == 201, r.text
    beaches = r.json()
    assert beaches["target_layer_key"] == key and beaches["counts"]["approved"] == 1
    assert "guarded" in [f["key"] for f in beaches["fields"]]
    r = await client.post(
        f"{URL}/layers/from-existing",
        headers=sv.admin,
        json={"layer_key": key, "key": f"fs_{secrets.token_hex(4)}", "one": "شاطئ"},
    )
    assert r.status_code == 409
    # The layer is shown in the rooms: hide it first, add, then register the new version and show it.
    lat4, lon4 = sv.at(300, 2000)
    r = await client.post(f"{URL}/layers/{beaches['id']}/points", headers=sv.admin, json={"lat": lat4, "lon": lon4})
    assert r.status_code == 409
    r = await client.post(f"{URL}/layers/{beaches['id']}/visibility", params={"show": False}, headers=sv.admin)
    assert r.status_code == 200 and r.json()["map_status"] == "paused"
    r = await client.post(
        f"{URL}/layers/{beaches['id']}/points",
        headers=sv.admin,
        json={"lat": lat4, "lon": lon4, "values": {"name": "شاطئ جديد"}},
    )
    assert r.status_code == 201
    r = await client.post(f"{URL}/layers/{beaches['id']}/publish", headers=sv.admin, json={"show": True})
    assert r.status_code == 200, r.text
    assert (
        r.json()["map_layer_key"] == key
        and r.json()["features"] == 2
        and r.json()["layer"]["map_status"] == ("published")
    )
    feats = (await client.get(f"/api/v1/staff/layers/{key}/features", headers=sv.admin)).json()["items"]
    assert sorted(f["name"] for f in feats) == ["شاطئ الزان", "شاطئ جديد"]


async def test_the_axis_in_the_administrators_hands(client: httpx.AsyncClient, staff: Staff) -> None:
    sv = await Survey(client, staff).build(1)
    blue = await sv.layer("blue_points")
    await sv.assign(blue, {"kind": "gouvernorat", "gouvernorat_code": G})
    phone = await sv.phone(0)
    assert blue["id"] in [x["id"] for x in (await phone.screen())["layers"]]
    r = await rule(client, staff, feature_key="idea.field_survey", effect="hide", target_kind="everyone", target="*")
    assert r.status_code == 201, r.text
    try:
        assert (await client.get("/api/v1/crew/survey", headers=phone.h)).status_code == 403
        assert (await client.get(f"{URL}/layers/{blue['id']}/map", headers=sv.admin)).status_code == 403
    finally:
        await revoke(client, staff, r.json()["id"])
    assert (await client.get("/api/v1/crew/survey", headers=phone.h)).status_code == 200
    _ = timedelta
