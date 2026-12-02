"""After the core is installed: the 279 delegations and the 2083 sectors (imadas), from the boundary files of
static/geo/ (OpenStreetMap, Map Tunisia, ODbL). Idempotent: an existing INS code is never inserted twice."""

import gzip
import json
from pathlib import Path

import sqlalchemy as sa

GEO = Path(__file__).parent / "static" / "geo"


def _features(name):
    with gzip.open(GEO / name) as f:
        return json.load(f)["features"]


def post_install(P, c):
    gov, dele, sec = P.tables["base.governorate"], P.tables["base.delegation"], P.tables["base.sector"]
    gov_id = {r.code: r.id for r in c.execute(sa.select(gov.c.id, gov.c.code))}
    pops = {f["properties"]["iso_3166_2"]: f["properties"].get("population_2024") for f in _features("governorates.geojson.gz")}
    for code, gid in gov_id.items():
        if pops.get(code):
            c.execute(sa.update(gov).where(gov.c.id == gid).values(population=int(pops[code])))
    have = {r.ins_code for r in c.execute(sa.select(dele.c.ins_code))}
    rows = [{"name": p.get("name_ar") or p["name_fr"], "name_fr": p.get("name_fr"), "ins_code": p["ins_code"],
             "governorate_id": gov_id[p["governorate"]], "population": int(p["population_2024"]) if p.get("population_2024") else None}
            for p in (f["properties"] for f in _features("delegations.geojson.gz")) if p["ins_code"] not in have]
    if rows:
        c.execute(sa.insert(dele), rows)
    del_id = {r.ins_code: (r.id, r.governorate_id) for r in c.execute(sa.select(dele.c.ins_code, dele.c.id, dele.c.governorate_id))}
    have = {r.ins_code for r in c.execute(sa.select(sec.c.ins_code))}
    rows = []
    for p in (f["properties"] for f in _features("sectors.geojson.gz")):
        d = del_id.get(p["delegation"].removeprefix("delegation-"))
        if d and p["ins_code"] not in have:
            rows.append({"name": p.get("name_ar") or p.get("name_fr"), "name_fr": p.get("name_fr"), "ins_code": p["ins_code"],
                         "delegation_id": d[0], "governorate_id": d[1]})
    if rows:
        c.execute(sa.insert(sec), rows)
