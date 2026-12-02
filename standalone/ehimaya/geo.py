"""Where is a point? The governorate, the delegation and the sector (imada) that hold it, from the boundaries the
core ships (OpenStreetMap, Map Tunisia, ODbL). Pure Python: a bounding-box filter, then ray casting (holes too).

    locate(P, lat=36.8065, lon=10.1815) -> {"governorate_id": [id, "تونس"], "delegation_id": [...], "sector_id": [...]}
"""

import gzip
import json
from functools import lru_cache
from pathlib import Path

import sqlalchemy as sa


def _rings(geom):
    polys = geom["coordinates"] if geom["type"] == "MultiPolygon" else [geom["coordinates"]]
    return polys


def _bbox(polys):
    xs = [x for p in polys for x, _ in p[0]]
    ys = [y for p in polys for _, y in p[0]]
    return min(xs), min(ys), max(xs), max(ys)


def _in_ring(x, y, ring):
    inside, j = False, len(ring) - 1
    for i in range(len(ring)):
        xi, yi = ring[i][0], ring[i][1]
        xj, yj = ring[j][0], ring[j][1]
        if (yi > y) != (yj > y) and x < (xj - xi) * (y - yi) / (yj - yi) + xi:
            inside = not inside
        j = i
    return inside


def _in(x, y, polys):
    return any(_in_ring(x, y, p[0]) and not any(_in_ring(x, y, h) for h in p[1:]) for p in polys)


@lru_cache(maxsize=4)
def _index(folder: str):
    with gzip.open(Path(folder) / "sectors.geojson.gz") as f:
        feats = json.load(f)["features"]
    return [(f["properties"]["ins_code"], _bbox(_rings(f["geometry"])), _rings(f["geometry"])) for f in feats]


def geo_folder(P) -> Path:
    return P.addons_dir / "base" / "static" / "geo"


def sector_code(P, lat: float, lon: float) -> str | None:
    for code, (x0, y0, x1, y1), polys in _index(str(geo_folder(P))):
        if x0 <= lon <= x1 and y0 <= lat <= y1 and _in(lon, lat, polys):
            return code
    return None


def locate(P, lat: float, lon: float) -> dict:
    code = sector_code(P, lat, lon)
    if not code:
        return {}
    sec, dele, gov = P.tables["base.sector"], P.tables["base.delegation"], P.tables["base.governorate"]
    with P.engine.connect() as c:
        r = c.execute(sa.select(sec.c.id, sec.c.name, dele.c.id.label("did"), dele.c.name.label("dname"), gov.c.id.label("gid"),
                                gov.c.name.label("gname")).join(dele, dele.c.id == sec.c.delegation_id)
                      .join(gov, gov.c.id == dele.c.governorate_id).where(sec.c.ins_code == code)).first()
    if not r:
        return {}
    return {"governorate_id": [r.gid, r.gname], "delegation_id": [r.did, r.dname], "sector_id": [r.id, r.name]}


@lru_cache(maxsize=64)
def _shapes(folder: str, level: str, parent: str | None, step: float):
    name = {"governorate": "governorates", "delegation": "delegations", "sector": "sectors"}[level]
    with gzip.open(Path(folder) / f"{name}.geojson.gz") as f:
        feats = json.load(f)["features"]
    out = []
    for f in feats:
        p = f["properties"]
        code = p.get("iso_3166_2") or p["ins_code"]
        up = p.get("governorate") if level == "delegation" else (p.get("delegation", "").removeprefix("delegation-") if level == "sector" else None)
        if parent and up != parent:
            continue
        rings = []
        for poly in _rings(f["geometry"]):
            ring, last = [], None
            for x, y in poly[0]:
                pt = (round(x, 4), round(y, 4))
                if last is None or abs(pt[0] - last[0]) + abs(pt[1] - last[1]) >= step:
                    ring.append(pt)
                    last = pt
            if len(ring) >= 3:
                rings.append(ring)
        out.append({"code": code, "name": p.get("name_ar") or p.get("name_fr") or p.get("name_en"), "rings": rings})
    return out


def shapes(P, level: str, parent: str | None = None) -> list[dict]:
    """Simplified outlines for drawing (about 1 km at the country level, finer below)."""
    step = {"governorate": 0.01, "delegation": 0.003, "sector": 0.0008}[level]
    return _shapes(str(geo_folder(P)), level, parent, step)
