"""The bridge client with the integrated platform (platform 1.14.0, OS20-1 from the body's side): the integrated
platform's signed calls are checked and answered by the system that declares them; the body's answers wait with the
change and go out signed, retried, refused for good on a 4xx; PTN-01 (a body asks another body) and PTN-03 (our teams'
positions inside a request only, gone when it closes)."""
import datetime as dt
import json
import os
import unittest

import sqlalchemy as sa

from ehimaya import bridge, guard
from ehimaya.env import Env, UserError
from tests.test_platform import PG_ADMIN, World

SECRET = "ab" * 32
CFG = {"EH_BRIDGE_URL": "https://integrated.example/api/v1/partners/liaison/events", "EH_BRIDGE_KEY_ID": "eh_body_1",
       "EH_BRIDGE_SECRET": SECRET}


def shared(share="s-1", ref="inc-1", priority=85, event="incident.shared"):
    return {"distribution": {"id": "k"}, "event": event, "share": share, "ref": ref, "title": "حريق بمستودع [SIM]",
            "status": "in_progress", "kind": {"category": "fire", "classification": None, "priority": priority, "level": "1"},
            "location": {"lat": 36.8, "lon": 10.18, "gouvernorat_code": 11, "delegation_id": None},
            "opened_at": "2026-12-07T08:00:00", "cap": "<alert/>"}


class Receipt:
    """A fake integrated platform: records what it receives and answers a signed receipt (or a status)."""

    def __init__(self):
        self.calls, self.status, self.bad_receipt = [], 200, False

    def __call__(self, url, raw, headers, cfg):
        self.calls.append((url, json.loads(raw), headers))
        assert bridge.signature_valid(SECRET, headers["X-Ehimaya-Timestamp"], raw, headers["X-Ehimaya-Signature"])
        if self.status != 200:
            return self.status, json.dumps({"detail": "unknown_share"}).encode(), {}
        body = b'{"received":true}'
        st = headers["X-Ehimaya-Timestamp"]
        sig = bridge.sign(SECRET if not self.bad_receipt else "cd" * 32, st, body)
        return 200, body, {"x-ehimaya-timestamp": st, "x-ehimaya-signature": sig}


class BridgeTest(unittest.TestCase):
    KIND = "sqlite"

    def setUp(self):
        self.old = {k: os.environ.get(k) for k in CFG}
        os.environ.update(CFG)
        self.w = World(self.KIND)
        self.P = self.w.P
        self.P.install(["partners"])  # with opscentres
        self.fake = Receipt()
        self._post, bridge.post = bridge.post, self.fake

    def tearDown(self):
        bridge.post = self._post
        for k, v in self.old.items():
            if v is None:
                os.environ.pop(k, None)
            else:
                os.environ[k] = v
        self.w.close()

    def call(self, payload, idem="idem-1", secret=SECRET, key_id="eh_body_1", at=None):
        raw = json.dumps(payload).encode()
        st = str(int((at or dt.datetime.now(dt.timezone.utc)).timestamp()))
        h = {"x-ehimaya-key-id": key_id, "x-ehimaya-timestamp": st, "x-ehimaya-signature": bridge.sign(secret, st, raw),
             "idempotency-key": idem}
        return bridge.receive(self.P, raw, h.get)

    def rows(self, model, where=None):
        t = self.P.ir_bridge if model == "ir_bridge" else self.P.tables[model]
        with self.P.engine.connect() as c:
            return c.execute(sa.select(t).where(where if where is not None else sa.true()).order_by(t.c.id)).fetchall()

    def env_do(self, fn):
        with self.P.engine.begin() as c:
            return fn(Env(self.P, c))

    def act(self, rid, name, **params):
        cls = self.P.models["partners.request"]
        with self.P.engine.begin() as c:
            env = Env(self.P, c)
            with guard.running(self.P, c, "partners"):  # as the server runs a button
                return cls._actions[name](cls, env, env.get("partners.request", rid), **params)

    def test_the_request_moves_by_its_buttons_only(self):
        """A frozen form, and no hand move that would skip the event its button sends (only closing an answered request)."""
        from ehimaya.env import UserError
        self.assertTrue(self.P.models["partners.request"].describe()["frozen"])
        self.assertFalse(self.P.models["partners.team"].describe()["frozen"])
        self.call(shared())
        rid = self.rows("partners.request")[0].id
        with self.assertRaises(UserError):
            self.env_do(lambda env: env.set_state("partners.request", rid, "accepted"))
        self.act(rid, "accept", means="شاحنة [SIM]")
        self.assertEqual(self.rows("partners.request")[0].state, "accepted")

    def test_a_share_arrives_as_a_linked_copy_and_is_acknowledged(self):
        body, headers = self.call(shared())
        self.assertTrue(bridge.signature_valid(SECRET, headers["X-Ehimaya-Timestamp"], body, headers["X-Ehimaya-Signature"]))
        req = self.rows("partners.request")
        self.assertEqual([(r.direction, r.kind, r.state, r.ext_ref) for r in req], [("in", "share", "received", "s-1")])
        inc = self.rows("opscentres.incident")
        self.assertEqual((inc[0].name, inc[0].category, inc[0].severity), ("حريق بمستودع [SIM]", "fire", 5))
        self.assertEqual(req[0].incident_id, inc[0].id)
        with self.P.engine.connect() as c:
            self.assertEqual(Env(self.P, c).ext_id("opscentres.incident", inc[0].id), "inc-1")
        out = self.rows("ir_bridge", self.P.ir_bridge.c.direction == "out")
        self.assertEqual([(o.event, o.state) for o in out], [("share.received", "pending")])
        self.assertEqual(bridge.deliver(self.P), {"sent": 1, "retry": 0, "failed": 0, "off": 0})
        url, sent, h = self.fake.calls[0]
        self.assertEqual((sent["event"], sent["share"], h["Idempotency-Key"]), ("share.received", "s-1", "partners:s-1:received"))
        # the same call twice is one call; a second share of the same report keeps one incident
        body, _ = self.call(shared())
        self.assertTrue(json.loads(body)["duplicate"])
        self.call(shared(share="s-2"), idem="idem-2")
        self.assertEqual(len(self.rows("opscentres.incident")), 1)
        self.assertEqual(len(self.rows("partners.request")), 2)

    def test_the_calls_that_are_refused(self):
        cases = [({"secret": "cd" * 32}, 401, "bad_signature"), ({"key_id": "other"}, 401, "unknown_key"),
                 ({"at": dt.datetime.now(dt.timezone.utc) - dt.timedelta(minutes=9)}, 401, "clock_skew"),
                 ({"idem": "x"}, 400, "idempotency_key")]
        for kw, status, reason in cases:
            with self.subTest(reason=reason), self.assertRaises(bridge.Refused) as e:
                self.call(shared(), **{"idem": "idem-9", **kw})
            self.assertEqual((e.exception.status, e.exception.reason), (status, reason))
        with self.assertRaises(bridge.Refused) as e:
            self.call({"event": "nobody.listens", "share": "s"}, idem="idem-10")
        self.assertEqual(e.exception.reason, "unknown_event")
        with self.assertRaises(bridge.Refused) as e:  # a known event on an unknown share: the system's refusal
            self.call({"event": "message.sent", "share": "nope", "data": {"text": "x"}}, idem="idem-11")
        self.assertEqual(e.exception.status, 404)
        self.assertEqual(self.rows("partners.request"), [])  # nothing entered
        self.assertEqual(len(self.rows("ir_bridge", self.P.ir_bridge.c.state == "refused")), 6)  # every call is written
        os.environ.pop("EH_BRIDGE_SECRET")
        with self.assertRaises(bridge.Refused) as e:
            self.call(shared(), idem="idem-12")
        self.assertEqual(e.exception.status, 503)

    def test_the_body_answers_and_the_steps_go_out_signed(self):
        self.call(shared())
        rid = self.rows("partners.request")[0].id
        with self.assertRaises(UserError):
            self.act(rid, "en_route")  # not before accepting
        self.act(rid, "accept", means="شاحنة إسعاف [SIM]", eta_min="12")
        self.act(rid, "message", text="نصل من الجهة الشمالية")
        self.act(rid, "en_route")
        self.act(rid, "on_scene")
        bridge.deliver(self.P)
        sent = [(x[1]["event"], x[1].get("data")) for x in self.fake.calls]
        self.assertEqual(sent, [("share.received", {}), ("share.accepted", {"means": "شاحنة إسعاف [SIM]", "eta_min": 12}),
                                ("message.sent", {"text": "نصل من الجهة الشمالية"}), ("share.en_route", {}),
                                ("share.on_scene", {})])
        self.assertEqual(self.rows("partners.request")[0].state, "on_scene")
        # the room writes back, then closes the report: the request is closed for every screen
        self.call({"event": "message.sent", "share": "s-1", "data": {"text": "شكرا"}}, idem="idem-m")
        self.call({"event": "incident.closed", "share": "s-1", "ref": "inc-1"}, idem="idem-c")
        self.assertEqual(self.rows("partners.request")[0].state, "closed")
        with self.assertRaises(UserError):
            self.env_do(lambda env: env.write("partners.request", rid, {"title": "x"}))
        self.assertEqual(len(self.rows("partners.exchange", self.P.tables["partners.exchange"].c.event == "message.sent")), 2)

    def test_a_refusal_is_final_and_a_network_failure_is_retried(self):
        self.call(shared())
        self.fake.status = 404
        self.assertEqual(bridge.deliver(self.P)["failed"], 1)  # refused for good: no retry
        row = self.rows("ir_bridge", self.P.ir_bridge.c.direction == "out")[0]
        self.assertEqual((row.state, row.error), ("failed", "404 unknown_share"))
        self.fake.status = 200
        bridge.retry(self.P, row.id, "admin@pc.tn")  # the administrator sends it again, written to the audit log
        self.fake.bad_receipt = True
        self.assertEqual(bridge.deliver(self.P)["retry"], 1)  # a receipt not signed with our key is not a receipt
        self.fake.bad_receipt = False

        def boom(*a):
            raise OSError("connection refused")
        bridge.post = boom
        later = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None) + dt.timedelta(minutes=5)
        self.assertEqual(bridge.deliver(self.P, now=later)["retry"], 1)
        bridge.post = self.fake
        self.assertEqual(bridge.deliver(self.P, now=later + dt.timedelta(minutes=5))["sent"], 1)
        os.environ.pop("EH_BRIDGE_URL")
        self.env_do(lambda env: None)
        self.assertEqual(bridge.deliver(self.P)["off"], 0)  # off: nothing goes, nothing is lost

    def test_ptn01_a_body_asks_the_room_or_another_body(self):
        def make(env):
            ag = env.create("partners.agency", {"name": "الحرس الوطني [SIM]", "kind": "garde_nationale"})
            local = env.create("partners.agency", {"name": "جهة محلية [SIM]"})
            return ag["id"], local["id"]
        ag, local = self.env_do(make)
        from ehimaya import links
        links.upsert(self.P, "partners.agency", "integrated", "body-77", {"name": "الحرس الوطني [SIM]"})
        ag = self.rows("partners.agency", self.P.tables["partners.agency"].c.name == "الحرس الوطني [SIM]")[-1].id
        with self.assertRaises(UserError):  # a body the integrated platform does not know cannot be asked
            self.env_do(lambda env: env.create("partners.request", {"kind": "support", "title": "طلب [SIM]", "to_agency_id": local}))
        rec = self.env_do(lambda env: env.create("partners.request", {"kind": "support", "title": "مضخة [SIM]", "to_agency_id": ag,
                                                                      "lat": 36.8, "lon": 10.1, "description": "غمر قبو"}))
        bridge.deliver(self.P)
        sent = self.fake.calls[-1][1]
        self.assertEqual((sent["event"], sent["data"]["to_body"], sent["data"]["ref"]), ("support.requested", "body-77", f"req-{rec['id']}"))
        self.call({"event": "offer.taken", "offer": "x", "their_ref": f"req-{rec['id']}", "report": "TRK-1"}, idem="idem-o")
        r = self.rows("partners.request")[0]
        self.assertEqual((r.state, r.answer), ("taken", "TRK-1"))
        with self.assertRaises(UserError):  # a request sent is not changed
            self.env_do(lambda env: env.write("partners.request", rec["id"], {"title": "x"}))

    def test_ptn03_positions_inside_the_request_only_and_gone_when_it_closes(self):
        self.call(shared())
        rid = self.rows("partners.request")[0].id
        teams = [{"label": "شاحنة إطفاء 12 [SIM]", "kind": "fire_engine", "status": "on_scene", "lat": 36.81, "lon": 10.17,
                  "at": "2026-12-07T08:10:00"}]
        self.call({"event": "teams.positions", "share": "s-1", "teams": teams}, idem="idem-t1")
        self.call({"event": "teams.positions", "share": "s-1", "teams": teams * 2}, idem="idem-t2")  # replaced
        self.assertEqual(len(self.rows("partners.team")), 2)
        self.assertEqual(self.rows("partners.request")[0].teams_count, 2)
        with self.assertRaises(UserError):  # nobody writes them here
            self.env_do(lambda env: env.create("partners.team", {"request_id": rid, "label": "x"}))
        self.act(rid, "decline", reason="لا وسائل متاحة [SIM]")
        self.assertEqual(self.rows("partners.team"), [])
        out = self.call({"event": "teams.positions", "share": "s-1", "teams": teams}, idem="idem-t3")
        self.assertTrue(json.loads(out[0])["stale"])  # a closed request takes no position
        self.assertEqual(self.rows("partners.team"), [])

    def test_one_system_answers_each_event(self):
        self.assertEqual(bridge.handlers(self.P)["incident.shared"], ("partners", "bridge_shared"))
        self.P.manifests["opscentres"].setdefault("bridge", []).append({"event": "incident.shared", "function": "x"})
        try:
            self.assertIn("the bridge event incident.shared is already answered by partners",
                          bridge.contract_errors(self.P, "opscentres"))
        finally:
            self.P.manifests["opscentres"]["bridge"].pop()


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class BridgePgTest(BridgeTest):
    KIND = "pg"


class BridgeApiTest(unittest.TestCase):
    def test_the_endpoint_needs_no_session_and_the_admin_sees_the_link(self):
        from tests.test_auth import PW
        old = {k: os.environ.get(k) for k in CFG}
        os.environ.update(CFG)
        w = World()
        try:
            os.environ.update(EH_HOME=str(w.home), EH_STORE=str(w.dev / "store"),
                              EH_STORE_PUBKEY=str(w.dev / "keys" / "store.pub"), EH_DEV="1")
            import importlib

            from fastapi.testclient import TestClient

            import ehimaya.server as srv
            srv = importlib.reload(srv)
            srv.P.install(["partners"])
            c = TestClient(srv.app)
            raw = json.dumps(shared()).encode()
            st = str(int(dt.datetime.now(dt.timezone.utc).timestamp()))
            h = {"X-Ehimaya-Key-Id": "eh_body_1", "X-Ehimaya-Timestamp": st, "X-Ehimaya-Signature": bridge.sign(SECRET, st, raw),
                 "Idempotency-Key": "idem-api", "Content-Type": "application/json"}
            r = c.post("/api/bridge/events", content=raw, headers=h)
            self.assertEqual(r.status_code, 200, r.text)
            self.assertTrue(bridge.signature_valid(SECRET, r.headers["x-ehimaya-timestamp"], r.content, r.headers["x-ehimaya-signature"]))
            self.assertEqual(c.post("/api/bridge/events", content=raw, headers={**h, "X-Ehimaya-Signature": "sha256=0"}).status_code, 401)
            self.assertEqual(c.get("/api/bridge").status_code, 401)  # the administrator's view needs a session
            c.headers["X-EH"] = "1"
            c.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "password": PW})
            a = c.post("/api/auth/login", json={"login": "admin@pc.tn", "password": PW}).json()
            c.post("/api/auth/verify", json={"challenge": a["challenge"], "code": a["dev_code"]})
            st_ = c.get("/api/bridge").json()
            self.assertTrue(st_["enabled"])
            self.assertNotIn(SECRET, json.dumps(st_))  # the secret never leaves the server
            self.assertEqual(st_["handlers"]["teams.positions"], "partners.bridge_teams")
            self.assertEqual(st_["counts"], {"in:received": 1, "in:refused": 1, "out:pending": 1})
            srv.P.engine.dispose()
        finally:
            for k, v in old.items():
                if v is None:
                    os.environ.pop(k, None)
                else:
                    os.environ[k] = v
            w.close()
