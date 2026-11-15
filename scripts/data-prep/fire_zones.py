"""The forest zones of OS13 (docs/phase-os13/design-os13.md §2): every délégation holding at least 5 km² of the OSM
forest layer. Prints the VALUES rows of migration 0116_fire_readiness (INS code, km², number of forest areas).

    python3 scripts/data-prep/fire_zones.py [--min-km2 5]

Each forest polygon counts in the délégation that holds the centroid of its outer ring. Standard library only.
"""

import argparse
import gzip
import json
from collections import defaultdict
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
FORESTS = REPO / "data/osm/layers/forests_enriched.geojson"
DELEGATIONS = REPO / "services/api/seed/geo/admin/delegations.geojson.gz"


def ring_centroid(ring: list[list[float]]) -> tuple[float, float]:
    a = cx = cy = 0.0
    for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
        c = x1 * y2 - x2 * y1
        a += c
        cx += (x1 + x2) * c
        cy += (y1 + y2) * c
    if a == 0:
        return ring[0][0], ring[0][1]
    return cx / (3 * a), cy / (3 * a)


def inside(pt: tuple[float, float], ring: list[list[float]]) -> bool:
    x, y = pt
    hit = False
    for (x1, y1), (x2, y2) in zip(ring, ring[1:], strict=False):
        if (y1 > y) != (y2 > y) and x < (x2 - x1) * (y - y1) / (y2 - y1) + x1:
            hit = not hit
    return hit


def polygons(geometry: dict) -> list:
    return [geometry["coordinates"]] if geometry["type"] == "Polygon" else geometry["coordinates"]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--min-km2", type=float, default=5.0)
    args = parser.parse_args()
    delegations = json.load(gzip.open(DELEGATIONS))["features"]
    forests = json.load(FORESTS.open(encoding="utf-8"))["features"]
    area: dict[str, float] = defaultdict(float)
    count: dict[str, int] = defaultdict(int)
    for f in forests:
        centre = ring_centroid(polygons(f["geometry"])[0][0])
        for d in delegations:
            if any(inside(centre, p[0]) for p in polygons(d["geometry"])):
                code = d["properties"]["ins_code"]
                area[code] += f["properties"].get("area_km2") or 0.0
                count[code] += 1
                break
    rows = sorted(code for code in area if area[code] >= args.min_km2)
    print(",\n".join(f"    ('{code}', {area[code]:.1f}, {count[code]})" for code in rows))
    print(f"-- {len(rows)} zones, {sum(area[c] for c in rows):.1f} km²")


if __name__ == "__main__":
    main()
