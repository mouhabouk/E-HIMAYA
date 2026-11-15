"""Large drone frames cut into fixed-size tiles for training (victim detector, ``person-sar`` v0.3 and later).

A person 30 to 90 m below the drone is 3 to 8 pixels wide once a 5472 x 3078 frame is shrunk to the 640 input:
too small to learn. Training on 1280-pixel crops of the full-resolution frame keeps two to four times more pixels
per person, and the service already runs the same model on tiles of large frames (eval/evaluate_sar.py ``--tiles``).

Input and output are the converted layout of sar_datasets.py (``images/*.jpg`` + YOLO ``labels/*.txt`` +
``meta.jsonl``), one folder per split. Each frame is cut into a grid of ``--size`` tiles overlapping by
``--overlap``; a box is kept in a tile when at least ``--min-visible`` of its area falls inside, and clipped to the
tile. Tiles with a box are all kept; empty tiles are kept with probability ``--negatives`` (deterministic, from the
tile name), so the detector still sees background. ``--relabel 3:0`` maps a class id to another (body_part → person
while the four-class head and its label order stay unchanged). A frame smaller than one tile becomes a single tile
holding the whole frame.

Tile names keep the source group, ``<group>_<frame><tile>``, so that train.py's ``group_of`` keeps every tile of
one video, flight or actor on the same side of its validation split.

    python training/tile_dataset.py --src work/sar/nomad/train --out work/tiles-v0.3/nomad/train \\
        --size 1280 --overlap 0.2 --negatives 0.02 --relabel 3:0
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

Image.MAX_IMAGE_PIXELS = None  # 5472 x 3078 drone frames and larger


def grid(length: int, size: int, overlap: float) -> list[int]:
    """Start offsets of tiles of ``size`` covering ``length`` with at least ``overlap`` of a tile shared."""
    if length <= size:
        return [0]
    count = math.ceil((length - size) / (size * (1 - overlap))) + 1
    step = (length - size) / (count - 1)
    return [round(i * step) for i in range(count)]


def read_labels(path: Path) -> np.ndarray:
    """YOLO ``class cx cy w h`` (normalised) → N x 5 ``class, x1, y1, x2, y2`` (normalised)."""
    rows = []
    if path.exists():
        for line in path.read_text(encoding="utf-8").splitlines():
            parts = line.split()
            if len(parts) >= 5:
                cls, cx, cy, w, h = (float(v) for v in parts[:5])
                rows.append([cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
    return np.array(rows, dtype=np.float64).reshape(-1, 5)


def tile_boxes(
    boxes: np.ndarray, width: int, height: int, tile: tuple[int, int, int, int], min_visible: float
) -> np.ndarray:
    """Boxes (normalised to the frame) that keep ``min_visible`` of their area in ``tile`` (pixels x1, y1, x2, y2),
    clipped and normalised to the tile."""
    if not len(boxes):
        return boxes
    x1, y1, x2, y2 = tile
    px = boxes[:, 1:] * np.array([width, height, width, height])
    area = np.clip(px[:, 2] - px[:, 0], 0, None) * np.clip(px[:, 3] - px[:, 1], 0, None)
    clipped = np.stack(
        [np.clip(px[:, 0], x1, x2), np.clip(px[:, 1], y1, y2), np.clip(px[:, 2], x1, x2), np.clip(px[:, 3], y1, y2)],
        axis=1,
    )
    inside = (clipped[:, 2] - clipped[:, 0]) * (clipped[:, 3] - clipped[:, 1])
    keep = (inside > 0) & (inside >= min_visible * np.maximum(area, 1e-9))
    tw, th = x2 - x1, y2 - y1
    out = np.column_stack(
        [
            boxes[keep, 0],
            (clipped[keep, 0] - x1) / tw,
            (clipped[keep, 1] - y1) / th,
            (clipped[keep, 2] - x1) / tw,
            (clipped[keep, 3] - y1) / th,
        ]
    )
    return out.reshape(-1, 5)


def keep_empty(name: str, share: float) -> bool:
    digest = hashlib.sha256(f"tile-negative:{name}".encode()).digest()
    return int.from_bytes(digest[:4], "big") / 2**32 < share


def yolo_line(row: np.ndarray) -> str:
    cls, x1, y1, x2, y2 = row
    return f"{int(cls)} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}"


def split_name(stem: str) -> tuple[str, str]:
    """``nomad-Actor001_000123`` → (``nomad-Actor001``, ``000123``)."""
    match = re.match(r"(.*)_(\d+)$", stem)
    return (match.group(1), match.group(2)) if match else (stem, "0")


def tile_one(job: tuple[str, str, str, dict[str, Any]]) -> list[dict[str, Any]]:
    """Cut one frame; returns one record per written tile (name, boxes per class, source)."""
    image_path, label_path, out_dir, options = job
    source = Path(image_path)
    boxes = read_labels(Path(label_path))
    for old, new in options["relabel"].items():
        boxes[boxes[:, 0] == old, 0] = new
    group, frame = split_name(source.stem)
    out = Path(out_dir)
    written = []
    with Image.open(source) as opened:
        image = opened.convert("RGB")
        width, height = image.size
        size = options["size"]
        tiles = [
            (x, y, min(x + size, width), min(y + size, height))
            for y in grid(height, size, options["overlap"])
            for x in grid(width, size, options["overlap"])
        ]
        for index, tile in enumerate(tiles):
            inside = tile_boxes(boxes, width, height, tile, options["min_visible"])
            name = f"{group}_{frame}{index:02d}"
            if not len(inside) and not keep_empty(name, options["negatives"]):
                continue
            image.crop(tile).save(out / "images" / f"{name}.jpg", quality=options["quality"])
            (out / "labels" / f"{name}.txt").write_text("\n".join(yolo_line(r) for r in inside), encoding="utf-8")
            written.append(
                {
                    "image": f"{name}.jpg",
                    "tile": list(tile),
                    "source": source.name,
                    "classes": inside[:, 0].astype(int).tolist(),
                }
            )
    return written


def tile_split(src: Path, out: Path, options: dict[str, Any], workers: int = 1) -> dict[str, Any]:
    (out / "images").mkdir(parents=True, exist_ok=True)
    (out / "labels").mkdir(parents=True, exist_ok=True)
    jobs = [
        (str(image), str(src / "labels" / f"{image.stem}.txt"), str(out), options)
        for image in sorted((src / "images").glob("*.jpg"))
    ]
    records: list[dict[str, Any]] = []
    if workers > 1:
        with ProcessPoolExecutor(workers) as pool:
            for written in pool.map(tile_one, jobs, chunksize=8):
                records += written
    else:
        for job in jobs:
            records += tile_one(job)
    with (out / "meta.jsonl").open("w", encoding="utf-8") as meta:
        for record in records:
            meta.write(json.dumps({k: v for k, v in record.items() if k != "classes"}, ensure_ascii=False) + "\n")
    counts = Counter(c for r in records for c in r["classes"])
    summary = {
        "frames": len(jobs),
        "tiles": len(records),
        "empty_tiles": sum(1 for r in records if not r["classes"]),
        "boxes_by_class_id": {str(k): v for k, v in sorted(counts.items())},
        "options": {k: v for k, v in options.items() if k != "relabel"} | {"relabel": options["relabel"]},
    }
    (out / "summary.json").write_text(json.dumps(summary, indent=2), encoding="utf-8")
    return summary


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--src", type=Path, required=True, help="a converted split: images/, labels/")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--size", type=int, default=1280, help="tile side in pixels of the original frame")
    parser.add_argument("--overlap", type=float, default=0.2, help="share of a tile shared with its neighbour")
    parser.add_argument("--min-visible", type=float, default=0.5, help="share of a box that must fall in the tile")
    parser.add_argument("--negatives", type=float, default=0.02, help="share of empty tiles kept")
    parser.add_argument("--relabel", action="append", default=[], help="FROM:TO class ids, e.g. 3:0")
    parser.add_argument("--quality", type=int, default=92, help="JPEG quality of the tiles")
    parser.add_argument("--workers", type=int, default=1)
    args = parser.parse_args(argv)
    relabel = {int(a): int(b) for a, b in (spec.split(":") for spec in args.relabel)}
    options = {
        "size": args.size,
        "overlap": args.overlap,
        "min_visible": args.min_visible,
        "negatives": args.negatives,
        "relabel": relabel,
        "quality": args.quality,
    }
    print(json.dumps(tile_split(args.src, args.out, options, args.workers), indent=2))


if __name__ == "__main__":
    main()
