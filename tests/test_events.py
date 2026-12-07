"""The queue of events between the systems (platform 1.12.0): written with the change, delivered after it, a failing
subscriber retried then set aside for the administrator, subscriptions held to the systems a system depends on."""
import datetime as dt
import unittest

import sqlalchemy as sa

from ehimaya import events, guard
from ehimaya.env import Env, UserError
from tests.test_platform import PG_ADMIN, World


class EventsTest(unittest.TestCase):
    KIND = "sqlite"

    def setUp(self):
        self.w = World(self.KIND)
        self.P = self.w.P
        self.P.install(["knowledge"])  # with opscentres, which it depends on

    def tearDown(self):
        self.w.close()

    def incident(self, severity=5, close=True):
        with self.P.engine.begin() as c:
            env = Env(self.P, c)
            gov = c.execute(sa.select(self.P.tables["base.governorate"].c.id).limit(1)).scalar()
            rec = env.create("opscentres.incident", {"name": "فيضانات [SIM]", "category": "flood", "severity": severity, "outcome": "resolved",
                                                     "governorate_id": gov})
            if close:
                env.set_state("opscentres.incident", rec["id"], "closed", "انتهى [SIM]")
        return rec["id"]

    def rows(self, table, where=None):
        t = getattr(self.P, table) if table.startswith("ir_") else self.P.tables[table]
        with self.P.engine.connect() as c:
            return c.execute(sa.select(t).where(where if where is not None else sa.true()).order_by(t.c.id)).fetchall()

    def test_written_with_the_change_and_delivered_after_it(self):
        iid = self.incident(5)
        ev = self.rows("ir_event")
        self.assertEqual([(e.topic, e.res_id) for e in ev], [("opscentres.incident.state", iid)])  # nobody follows the creation
        d = self.rows("ir_event_delivery")
        self.assertEqual([(x.addon, x.function, x.state) for x in d], [("knowledge", "incident_closed", "pending")])
        self.assertEqual(self.rows("knowledge.entry"), [])  # not yet: a moment after the change
        self.assertEqual(events.dispatch(self.P), {"done": 1, "retry": 0, "failed": 0})
        entry = self.rows("knowledge.entry")
        self.assertEqual((len(entry), entry[0].incident_id, entry[0].status, entry[0].event_type), (1, iid, "draft", "flood"))
        self.assertIn("فيضانات", entry[0].summary or "")  # prefilled with the incident's facts
        self.assertEqual(events.dispatch(self.P)["done"], 0)  # delivered once
        # reopened and closed again: a second event, but one draft per incident
        with self.P.engine.begin() as c:
            env = Env(self.P, c)
            env.set_state("opscentres.incident", iid, "open", "إعادة فتح [SIM]")
            env.write("opscentres.incident", iid, {"outcome": "resolved"})
            env.set_state("opscentres.incident", iid, "closed")
        events.dispatch(self.P)
        self.assertEqual(len(self.rows("knowledge.entry")), 1)
        # a small incident goes by without a draft
        self.incident(2)
        self.assertEqual(events.dispatch(self.P)["done"], 1)  # its closing is delivered, and nothing is made
        self.assertEqual(len(self.rows("knowledge.entry")), 1)

    def test_a_change_undone_leaves_no_event(self):
        with self.assertRaises(RuntimeError):
            with self.P.engine.begin() as c:
                env = Env(self.P, c)
                rec = env.create("opscentres.incident", {"name": "x", "category": "fire", "severity": 5, "outcome": "resolved"})
                env.set_state("opscentres.incident", rec["id"], "closed")
                raise RuntimeError("undone")
        self.assertEqual(self.rows("ir_event"), [])
        self.assertEqual(self.rows("ir_event_delivery"), [])

    def test_a_failing_subscriber_is_retried_then_set_aside(self):
        mod = self.P.modules["knowledge"]
        real = mod.incident_closed
        calls = []

        def broken(env, event):
            calls.append(event["id"])
            env.create("knowledge.article", {"title": "half done"})  # undone with the failure
            raise RuntimeError("the subscriber broke [SIM]")
        mod.incident_closed = broken
        try:
            iid = self.incident(5)
            now = dt.datetime(2030, 1, 1)
            self.assertEqual(events.dispatch(self.P, now=now), {"done": 0, "retry": 1, "failed": 0})
            self.assertEqual(events.dispatch(self.P, now=now)["retry"], 0)  # not before its next attempt
            for i in range(5):
                now += dt.timedelta(minutes=10)
                events.dispatch(self.P, now=now)
            d = self.rows("ir_event_delivery")[0]
            self.assertEqual((d.state, d.attempts, len(calls)), ("failed", 6, 6))
            self.assertIn("the subscriber broke", d.error)
            self.assertEqual(self.rows("knowledge.article"), [])  # nothing of the failed attempts is kept
            self.assertEqual(self.rows("opscentres.incident")[0].status, "closed")  # the change itself stands
            st = events.state(self.P)
            self.assertEqual((st["counts"], st["failing"][0]["topic"]), ({"failed": 1}, "opscentres.incident.state"))
        finally:
            mod.incident_closed = real
        events.retry(self.P, d.id, "admin@pc.tn")
        with self.assertRaises(ValueError):
            events.retry(self.P, d.id, "admin@pc.tn")  # only a failed delivery
        self.assertEqual(events.dispatch(self.P)["done"], 1)
        self.assertEqual([e.incident_id for e in self.rows("knowledge.entry")], [iid])
        audit = self.rows("ir_audit", self.P.ir_audit.c.model == "ir_event_delivery")
        self.assertEqual(len(audit), 1)  # the administrator's retry is in the audit log

    def test_subscriptions_stay_within_the_systems_depended_on(self):
        self.assertEqual(events.contract_errors(self.P, "knowledge"), [])
        self.P.install(["gis"])  # does not depend on opscentres
        self.P.manifests["gis"]["subscribe"] = [{"topic": "opscentres.incident.*", "function": "tick"}]
        try:
            self.assertEqual(events.contract_errors(self.P, "gis"),
                             ["subscription to opscentres.incident.* outside the systems gis depends on"])
            self.assertIn("subscription to opscentres.incident.*", "; ".join(self.P.contract_errors("gis")))
            self.incident(5)
            self.assertEqual({x.addon for x in self.rows("ir_event_delivery")}, {"knowledge"})  # never delivered to gis
        finally:
            self.P.manifests["gis"].pop("subscribe")

    def test_a_system_emits_its_own_events(self):
        self.P.manifests["knowledge"].setdefault("subscribe", []).append({"topic": "knowledge.lesson_*", "function": "incident_closed"})
        try:
            with self.P.engine.begin() as c:
                with self.assertRaises(UserError):
                    Env(self.P, c).emit("lesson_ready", {})  # the kernel emits no system's event
                with guard.running(self.P, c, "knowledge"):
                    Env(self.P, c).emit("lesson_ready", {"n": 1})
            self.assertEqual([(e.topic, e.addon) for e in self.rows("ir_event")], [("knowledge.lesson_ready", "knowledge")])
        finally:
            self.P.manifests["knowledge"]["subscribe"].pop()

    def test_old_events_are_pruned_once_delivered(self):
        self.incident(5)
        events.dispatch(self.P)
        self.assertEqual(events.prune(self.P), 0)  # young
        self.assertEqual(events.prune(self.P, now=dt.datetime.now() + dt.timedelta(days=31)), 1)
        self.assertEqual((self.rows("ir_event"), self.rows("ir_event_delivery")), ([], []))


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class EventsPgTest(EventsTest):
    KIND = "pg"
