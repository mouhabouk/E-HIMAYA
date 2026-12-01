"""[SIM] Demonstration data for a test platform: reports spread over the country, with interventions.
Never on a production platform. Every record carries the ref prefix SIM-.

    EH_HOME=. .venv/bin/python tools/demo_data.py 400
"""

import datetime as dt
import gzip
import json
import random
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

import sqlalchemy as sa  # noqa: E402

from ehimaya import geo  # noqa: E402
from ehimaya.platform import from_env  # noqa: E402

KINDS = [("fire", 30), ("road", 28), ("medical", 22), ("drowning", 6), ("flood", 6), ("other", 8)]


def main(n=300, seed=7):
    rnd = random.Random(seed)
    P = from_env(ROOT)
    if "reports" not in P.installed():
        sys.exit("install the reports system first")
    with gzip.open(geo.geo_folder(P) / "delegations.geojson.gz") as f:
        dels = [f["properties"] for f in json.load(f)["features"]]
    weights = [int(d.get("population_2024") or 5000) for d in dels]
    rep, itv = P.tables["reports.report"], P.tables["reports.intervention"]
    made = 0
    while made < n:
        d = rnd.choices(dels, weights)[0]
        lat, lon = float(d["label_lat"]) + rnd.gauss(0, .025), float(d["label_lon"]) + rnd.gauss(0, .025)
        where = geo.locate(P, lat, lon)
        if not where:
            continue
        kind = rnd.choices([k for k, _ in KINDS], [w for _, w in KINDS])[0]
        at = dt.datetime(2026, 11, 1) + dt.timedelta(minutes=rnd.randrange(0, 30 * 24 * 60))
        with P.engine.begin() as c:
            rid = c.execute(sa.insert(rep).values(ref=f"SIM-{made + 1:04d}", kind=kind, lat=lat, lon=lon, reported_at=at,
                                                  state=rnd.choice(["closed", "closed", "on_scene", "dispatched"]),
                                                  priority=rnd.choice(["p1", "p2", "p3", "p3"]),
                                                  **{k: v[0] for k, v in where.items()})).inserted_primary_key[0]
            for _ in range(rnd.choice([1, 1, 1, 2, 3])):
                c.execute(sa.insert(itv).values(report_id=rid, started_at=at + dt.timedelta(minutes=4),
                                                injured=rnd.choice([0, 0, 0, 1, 2]), notes="[SIM]"))
        made += 1
    print(f"[SIM] {made} reports with their interventions")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
