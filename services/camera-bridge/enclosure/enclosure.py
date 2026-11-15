"""3D-printable enclosure for the camera bridge (Raspberry Pi 4 + PoE+ HAT + DS3231 RTC).

Builds the STL files next to this script:

* ``base-indoor.stl``: port windows (Ethernet, USB, USB-C/HDMI) and side vents, for an office or a network cabinet
  (IP20).
* ``base-sealed.stl``: no windows, one M16 cable-gland hole, for a factory floor (dust and splashes, about IP54 with a
  gasket in the lid groove).
* ``lid-indoor.stl`` and ``lid-sealed.stl``: lid with a locating lip, fan vents (indoor only), LED light-pipe hole and a
  recess for the label.
* ``din-clip.stl``: clip for a 35 mm DIN rail, screwed under the base with two M3 screws.

Run: ``python -m venv .venv && .venv/bin/pip install manifold3d trimesh numpy && .venv/bin/python enclosure.py``.
All sizes are in millimetres. Guide: docs/guides/camera-bridge.md, section 12.
"""

from __future__ import annotations

from pathlib import Path

import numpy as np
import trimesh
from manifold3d import CrossSection, JoinType, Manifold

OUT = Path(__file__).resolve().parent

# Raspberry Pi 4 (official mechanical drawing): board 85 x 56, holes 3.5 from the edges, 58 x 49 apart.
BOARD = (85.0, 56.0, 1.6)
HOLES = [(3.5, 3.5), (61.5, 3.5), (3.5, 52.5), (61.5, 52.5)]
# Ports on the short edge (x = 85), centres along y: USB 2 at 9, USB 3 at 27, Ethernet at 45.75.
PORTS_X = [(9.0, 15.0, 16.5), (27.0, 15.0, 16.5), (45.75, 17.0, 14.5)]  # (centre y, width, height above board)

WALL, FLOOR, LID = 2.4, 2.0, 2.4
INNER = (100.0, 70.0, 36.0)  # board + PoE+ HAT and fan (about 24 mm) + cable slack and RTC room
STANDOFF = 5.0
BOARD_AT = (INNER[0] - BOARD[0] - 0.6, 7.0)  # ports 0.6 mm from the +x wall
FIT = 0.25  # clearance between the lid lip and the walls
SEG = 48


def box(x: float, y: float, z: float, at: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Manifold:
    return Manifold.cube((x, y, z)).translate(at)


def cyl(h: float, r: float, at: tuple[float, float, float] = (0.0, 0.0, 0.0)) -> Manifold:
    return Manifold.cylinder(h, r, r, SEG).translate(at)


def rounded(x: float, y: float, h: float, r: float) -> Manifold:
    """Box with rounded vertical edges, origin at its corner."""
    sq = CrossSection.square((x - 2 * r, y - 2 * r)).translate((r, r)).offset(r, JoinType.Round, circular_segments=SEG)
    return Manifold.extrude(sq, h)


OX, OY = INNER[0] + 2 * WALL, INNER[1] + 2 * WALL
OZ = FLOOR + INNER[2]
CORNER = [
    (WALL + 4.0, WALL + 4.0),
    (OX - WALL - 4.0, WALL + 4.0),
    (WALL + 4.0, OY - WALL - 4.0),
    (OX - WALL - 4.0, OY - WALL - 4.0),
]


def board_xy(px: float, py: float) -> tuple[float, float]:
    return WALL + BOARD_AT[0] + px, WALL + BOARD_AT[1] + py


def base(sealed: bool) -> Manifold:
    body = rounded(OX, OY, OZ, 4.0) - box(INNER[0], INNER[1], INNER[2] + 1, (WALL, WALL, FLOOR))
    # corner bosses for the lid screws (M3 self-tapping, 2.5 mm pilot), full height
    for cx, cy in CORNER:
        body += cyl(OZ, 3.8, (cx, cy, 0)) - cyl(OZ + 1, 1.25, (cx, cy, 6))
    # board standoffs (M2.5 self-tapping, 2.1 mm pilot)
    for hx, hy in HOLES:
        x, y = board_xy(hx, hy)
        body += cyl(STANDOFF, 3.0, (x, y, FLOOR)) - cyl(STANDOFF + 1, 1.05, (x, y, FLOOR + 1))
    top = FLOOR + STANDOFF + BOARD[2]  # top face of the board
    if not sealed:
        for cy, w, h in PORTS_X:  # Ethernet and USB windows in the +x wall
            _, y = board_xy(0, cy)
            body -= box(WALL + 2, w + 1.0, h + 1.5, (OX - WALL - 1, y - (w + 1.0) / 2, top - 1.0))
        x0, _ = board_xy(4.0, 0)  # USB-C and both micro-HDMI in the -y wall, one window
        body -= box(42.0, WALL + 2, 9.0, (x0, -1, top - 2.0))
        for i in range(7):  # vents on both long walls, above the board
            x = WALL + 18 + i * 9.0
            for y in (-1, OY - WALL - 1):
                body -= box(4.0, WALL + 2, 14.0, (x, y, top + 8))
    else:
        body -= cyl(WALL + 2, 8.25, (0, 0, 0)).rotate((0, 90, 0)).translate((-1, OY / 2, FLOOR + 14))  # M16 gland
    # wall-mount ears on the short ends (4.5 mm holes, 110 mm on centre)
    for x in (-8.0, OX):
        ear = box(8.0, 20.0, 3.0, (x, OY / 2 - 10, 0))
        hole_x = x + 4.0
        body += ear - cyl(5, 2.25, (hole_x, OY / 2, -1))
    # DIN-clip holes in the floor (M3, 30 mm apart)
    for dx in (-15.0, 15.0):
        body -= cyl(FLOOR + 2, 1.6, (OX / 2 + dx, OY / 2, -1))
    # light-pipe post is in the lid; here only a cable-tie anchor on the -x side
    body += box(6, 10, 4, (WALL + 2, OY / 2 - 5, FLOOR)) - box(8, 4, 2, (WALL + 1, OY / 2 - 2, FLOOR + 1))
    return body


def lid(sealed: bool) -> Manifold:
    plate = rounded(OX, OY, LID, 4.0)
    lip_o = box(INNER[0] - 2 * FIT, INNER[1] - 2 * FIT, 4.0, (WALL + FIT, WALL + FIT, LID))
    lip_i = box(
        INNER[0] - 2 * FIT - 3.2, INNER[1] - 2 * FIT - 3.2, 5.0, (WALL + FIT + 1.6, WALL + FIT + 1.6, LID - 0.5)
    )
    part = plate + (lip_o - lip_i)
    for cx, cy in CORNER:  # screw holes, with room in the lip for the bosses
        part -= cyl(10, 4.4, (cx, cy, LID))
        part -= cyl(LID + 2, 1.7, (cx, cy, -1))
        part -= cyl(1.6, 3.1, (cx, cy, -0.01))  # head counterbore
    if sealed:  # gasket groove (2 mm cord) around the lip
        ring = rounded(OX - 0.6, OY - 0.6, 1.2, 3.7).translate((0.3, 0.3, LID - 1.2))
        ring -= rounded(OX - 4.2, OY - 4.2, 2.0, 2.1).translate((2.1, 2.1, LID - 1.5))
        part -= ring
    else:  # vents over the PoE+ HAT fan
        fx, fy = board_xy(32.5, 28.0)
        for i in range(-3, 4):
            part -= box(3.0, 26.0, LID + 2, (OX - fx - 1.5 + i * 5.0, fy - 13.0, -1))
    # LED light pipe (3 mm) and label recess (60 x 22 x 0.6), on the outer face (z = 0, the face printed on the bed)
    part -= cyl(LID + 2, 1.6, (OX - 12.0, OY - 10.0, -1))
    part -= box(60.0, 22.0, 0.6, (8.0, 8.0, -0.01))
    return part


def din_clip() -> Manifold:
    """Profile in x/z, extruded 20 mm along y. Rail: 35 mm tall, 1 mm flange."""
    back = box(8.0, 20.0, 50.0, (0, 0, 0))
    top_hook = box(4.0, 20.0, 3.0, (8.0, 0, 45.6)) + box(1.6, 20.0, 5.0, (10.4, 0, 41.6))
    tongue = box(2.0, 20.0, 9.0, (8.0, 0, 1.0)) + box(3.4, 20.0, 1.6, (8.0, 0, 8.6))
    part = back + top_hook + tongue - box(4.0, 22.0, 12.0, (3.0, -1, 0.6))  # slot makes the tongue flex
    for z in (10.0, 40.0):  # M3 holes, 30 mm apart, into the base floor
        part -= cyl(10, 1.7, (0, 0, 0)).rotate((0, 90, 0)).translate((-1, 10.0, z))
    return part


def save(m: Manifold, name: str) -> trimesh.Trimesh:
    mesh = m.to_mesh()
    t = trimesh.Trimesh(vertices=np.asarray(mesh.vert_properties)[:, :3], faces=np.asarray(mesh.tri_verts))
    assert t.is_watertight, name
    t.export(OUT / name)
    return t


if __name__ == "__main__":
    for sealed, tag in ((False, "indoor"), (True, "sealed")):
        save(base(sealed), f"base-{tag}.stl")
        save(lid(sealed), f"lid-{tag}.stl")
    save(din_clip(), "din-clip.stl")
    print(f"outside {OX:.1f} x {OY:.1f} x {OZ + LID:.1f} mm")
