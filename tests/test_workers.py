"""Several server processes on one database (uvicorn --workers N, platform 1.9.0): a system installed or removed by
one process reaches the others, found by the load test (tools/load_test.py), where the other workers answered
«unknown model» after an install."""
import unittest

from ehimaya.env import Env
from tests.test_platform import PG_ADMIN, World


class WorkersTest(unittest.TestCase):
    KIND = "sqlite"

    def test_an_install_and_a_removal_reach_the_other_process(self):
        w = World(self.KIND)
        other = w.platform()  # a second worker, started before the install
        try:
            self.assertNotIn("citizens.volunteer", other.models)
            w.P.install(["citizens"], by="admin@pc.tn")
            self.assertTrue(other.follow(every=0))
            self.assertIn("citizens.volunteer", other.models)
            with other.engine.begin() as c:  # and it works there
                gov = Env(other, c, None).search("base.governorate", limit=1)[0]["id"]
                self.assertTrue(Env(other, c, None).search("citizens.volunteer") == [] or gov)
            self.assertFalse(other.follow(every=0))  # nothing new: nothing done
            self.assertFalse(other.follow(every=60))  # and not asked again before its time
            w.P.uninstall("citizens", by="admin@pc.tn")
            self.assertTrue(other.follow(every=0))
            self.assertNotIn("citizens.volunteer", other.models)
            self.assertNotIn("citizens", other.manifests)
        finally:
            other.engine.dispose()
            w.close()


@unittest.skipUnless(PG_ADMIN, "EH_TEST_PG is not set")
class WorkersPgTest(WorkersTest):
    KIND = "pg"

    def test_one_process_runs_the_periodic_jobs_at_a_time(self):
        import sqlalchemy as sa
        w = World(self.KIND)
        try:
            w.P.install(["citizens"], by="admin@pc.tn")
            self.assertTrue(w.P.crons())
            with w.P.engine.connect() as other:  # another worker is running them now
                self.assertTrue(other.execute(sa.select(sa.func.pg_try_advisory_lock(727275))).scalar())
                self.assertEqual(w.P.run_crons(), {})
                self.assertTrue(w.P.run_crons(force=True))  # the administrator's button still runs them
                other.execute(sa.select(sa.func.pg_advisory_unlock(727275)))
            import datetime as dt
            self.assertTrue(w.P.run_crons(now=dt.datetime(2030, 1, 1)))  # free again: due jobs run
        finally:
            w.close()
