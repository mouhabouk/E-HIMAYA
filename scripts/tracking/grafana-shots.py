"""Crops the Grafana screenshots of the presentations (assets/grafana/*.jpg) from the shots of the Grafana report
(project files, additions/49-grafana/shots: a test platform under a generated [SIM] load, PR 424).

    python3 -I scripts/tracking/grafana-shots.py /mnt/project-files/additions/49-grafana/shots

Each picture is written for the night set (Grafana's dark theme) and the day set (light theme), 1800 px wide.
"""

import sys
from pathlib import Path

from PIL import Image

OUT = Path(__file__).resolve().parent / "assets" / "grafana"
# name: (source for the night set, source for the day set, crop box (left, top, right, bottom) in source pixels)
CROPS = {
    "national": ("national-minister-dark", "national-minister-light", (0, 0, 3840, 2250)),
    "regional": ("regional-governor61-dark", "regional-governor61-light", (0, 0, 3840, 2090)),
    "operations": ("operations-operator61-dark", "operations-operator61-light", (0, 0, 3840, 1880)),
    "admin": ("admin-sysadmin-dark", "admin-sysadmin-light", (0, 0, 3840, 2560)),
    "intake": ("grafana-intake-dark", "grafana-intake-light", (0, 0, 3840, 1892)),
    # the Grafana window inside the system: the room's big screen (dark) and the command screen (light)
    "inside": ("dash-room-wall", "dash-command-light-frame", None),
}
INSIDE_DARK = (35, 1795, 3165, 2950)


def main(src: Path) -> None:
    OUT.mkdir(parents=True, exist_ok=True)
    for name, (dark, light, box) in CROPS.items():
        for mode, file in (("night", dark), ("day", light)):
            im = Image.open(src / f"{file}.png").convert("RGB")
            crop = box or (INSIDE_DARK if mode == "night" else None)
            if crop:
                im = im.crop(crop)
            im.thumbnail((1800, 1800), Image.Resampling.LANCZOS)
            im.save(OUT / f"{name}-{mode}.jpg", quality=82, optimize=True)
            print(f"{name}-{mode}.jpg {im.size[0]}x{im.size[1]} ({im.size[0] / im.size[1]:.3f})")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
