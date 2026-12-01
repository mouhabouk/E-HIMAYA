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
from ehimaya.env import Env
from ehimaya.platform import from_env  # noqa: E402

KINDS = [("fire", 30), ("traffic_accident", 28), ("medical", 22), ("drowning", 6), ("flood", 6), ("sos", 3), ("other", 8)]
TEXTS = {"fire": "دخان كثيف من منزل [SIM]", "traffic_accident": "اصطدام سيارتين على الطريق [SIM]", "medical": "شخص فاقد للوعي [SIM]",
         "drowning": "سباح في خطر قرب الشاطئ [SIM]", "flood": "مياه تغمر الطريق [SIM]", "sos": "نداء استغاثة [SIM]", "other": "بلاغ [SIM]"}


def main(n=300, seed=7):
    rnd = random.Random(seed)
    P = from_env()  # EH_HOME, or this folder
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
            env = Env(P, c, now=at)  # the same path as the screens: hooks, encryption, tracking code, deadline
            rec = env.create("reports.report", {"kind": kind, "lat": lat, "lon": lon, "received_at": at,
                                                "text_original": TEXTS[kind], "priority_score": rnd.randrange(20, 95),
                                                "source": rnd.choice(["app", "room", "room"])})
            target = rnd.choice(["closed", "closed", "intervened", "in_progress", "received"])
            path = {"received": [], "in_progress": ["in_progress"], "intervened": ["in_progress", "intervened"],
                    "closed": ["in_progress", "intervened", "closed"]}[target]
            for st in path:
                env.set_state("reports.report", rec["id"], st, "[SIM]")
            if target != "received":
                for _ in range(rnd.choice([1, 1, 1, 2, 3])):
                    env.create("reports.intervention", {"report_id": rec["id"], "started_at": at + dt.timedelta(minutes=4),
                                                        "injured": rnd.choice([0, 0, 0, 1, 2]), "notes": "[SIM]"})
        made += 1
    print(f"[SIM] {made} reports with their interventions")


if __name__ == "__main__":
    main(int(sys.argv[1]) if len(sys.argv) > 1 else 300)
