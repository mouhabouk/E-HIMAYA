"""Evaluate a person or victim detector on the held-out search-and-rescue sets (training/sar_datasets.py).

Any YOLOX ONNX file can be measured, so that the stock COCO person model (phase 0: "where does it fail?") and
every trained ``person-sar`` version are compared on the same images with the same code. Pre- and
post-processing are the service's own (app/processing.py): letterbox, NumPy decoding, per-class NMS.

Reported, per test set and over all of them:

* **any person** (every SAR class merged into one, so a COCO "person" box counts): box AP50, and box recall and
  precision at the thresholds 0.25, 0.45 (VISION_MIN_CONFIDENCE) and 0.6 (VISION_ALERT_CONFIDENCE);
* **per class** when the model has SAR classes: AP50 and recall at 0.45;
* **recall at 0.45 by condition**: dataset, modality (rgb, thermal), altitude band, NOMAD visibility band, box
  size on the 416-pixel input (the small-person problem of drone footage);
* false boxes per image on the images without anybody (``negatives``), and the median latency per image.

``--tiles N`` also runs the model on an N x N grid of overlapping crops and merges the boxes (drone footage:
a person 10 pixels wide in a 4K frame is under one pixel after the 416 letterbox). The cost is N² + 1 runs.

    python eval/evaluate_sar.py --model /models/person/model.onnx --labels person \\
        --dir work/sar/nomad/test --dir work/sar/heridal/test --dir work/sar/hit_uav/test --out eval/sar/v0.json
    python eval/evaluate_sar.py --model person-sar.onnx --labels person,person_lying,person_in_water,body_part \\
        --dir ... --tiles 2 --out eval/sar/v1-tiles2.json
"""

from __future__ import annotations

import argparse
import json
import statistics
import sys
import time
from collections.abc import Callable, Iterator
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE.parent))

from app import processing  # noqa: E402
from app.processing import Detection  # noqa: E402

SAR_CLASSES = ("person", "person_lying", "person_in_water", "body_part")
THRESHOLDS = (0.25, 0.45, 0.6)
REPORT_THRESHOLD = 0.45
FLOOR = 0.05  # boxes kept for the AP curve
IOU = 0.5
TILE_OVERLAP = 0.2


@dataclass
class Sample:
    image: Path
    truth: np.ndarray  # N x 5: class index over SAR_CLASSES, x1, y1, x2, y2 (normalised)
    meta: dict[str, Any]


# ------------------------------------------------------------------------------------------------------- data


def load_set(directory: Path) -> list[Sample]:
    metas = {}
    meta_file = directory / "meta.jsonl"
    if meta_file.exists():
        for line in meta_file.read_text(encoding="utf-8").splitlines():
            if line.strip():
                record = json.loads(line)
                metas[record["image"]] = record
    samples = []
    for image in sorted((directory / "images").glob("*.jpg")):
        rows = []
        label = directory / "labels" / f"{image.stem}.txt"
        if label.exists():
            for line in label.read_text(encoding="utf-8").splitlines():
                parts = line.split()
                if len(parts) >= 5:
                    cls, cx, cy, w, h = (float(v) for v in parts[:5])
                    rows.append([cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
        meta = {"dataset": directory.parent.name, **metas.get(image.name, {})}
        samples.append(Sample(image, np.array(rows, dtype=np.float32).reshape(-1, 5), meta))
    return samples


# ------------------------------------------------------------------------------------------------------- model


def tiles(width: int, height: int, n: int, overlap: float = TILE_OVERLAP) -> list[tuple[int, int, int, int]]:
    """The whole frame, then an n x n grid of crops that overlap by ``overlap`` of a crop (x1, y1, x2, y2)."""
    boxes = [(0, 0, width, height)]
    if n <= 1:
        return boxes
    tile_w = width / (n - (n - 1) * overlap)
    tile_h = height / (n - (n - 1) * overlap)
    for row in range(n):
        for col in range(n):
            x1 = round(col * tile_w * (1 - overlap))
            y1 = round(row * tile_h * (1 - overlap))
            boxes.append((x1, y1, min(width, round(x1 + tile_w)), min(height, round(y1 + tile_h))))
    return boxes


class Model:
    def __init__(self, path: Path, labels: list[str | None], size: int, threads: int) -> None:
        import onnxruntime as ort

        options = ort.SessionOptions()
        options.intra_op_num_threads = threads
        self.session = ort.InferenceSession(str(path), sess_options=options, providers=["CPUExecutionProvider"])
        self.input = self.session.get_inputs()[0].name
        self.size = (size, size)
        self.labels = labels

    def raw(self, image: np.ndarray) -> list[Detection]:
        boxed = processing.letterbox(image, self.size)
        output = self.session.run(None, {self.input: boxed.tensor})[0][0].astype(np.float32)
        classes = output.shape[1] - 5
        labels = (self.labels + [None] * classes)[:classes]
        boxes, scores = processing.yolox_decode(output, self.size)
        return processing.select(
            boxes, scores, labels, letterboxed=boxed, min_confidence=FLOOR, iou_threshold=0.45, max_per_label=300
        )


def detect(run: Callable[[np.ndarray], list[Detection]], image: np.ndarray, n_tiles: int) -> list[Detection]:
    """Boxes of every tile mapped back to the frame, then NMS per label over the union."""
    height, width = image.shape[:2]
    found: list[Detection] = []
    for x1, y1, x2, y2 in tiles(width, height, n_tiles):
        crop = image[y1:y2, x1:x2]
        sx, sy = (x2 - x1) / width, (y2 - y1) / height
        for d in run(crop):
            bx1, by1, bx2, by2 = d.box
            found.append(
                Detection(
                    d.label,
                    d.confidence,
                    (x1 / width + bx1 * sx, y1 / height + by1 * sy, x1 / width + bx2 * sx, y1 / height + by2 * sy),
                )
            )
    if n_tiles <= 1:
        return found
    merged: list[Detection] = []
    for label in sorted({d.label for d in found}):
        same = [d for d in found if d.label == label]
        boxes = np.array([d.box for d in same], dtype=np.float32)
        scores = np.array([d.confidence for d in same], dtype=np.float32)
        merged.extend(same[i] for i in processing.nms(boxes, scores, 0.45))
    return merged


# ------------------------------------------------------------------------------------------------------- metrics


def iou(box: np.ndarray, others: np.ndarray) -> np.ndarray:
    x1 = np.maximum(box[0], others[:, 0])
    y1 = np.maximum(box[1], others[:, 1])
    x2 = np.minimum(box[2], others[:, 2])
    y2 = np.minimum(box[3], others[:, 3])
    inter = np.clip(x2 - x1, 0, None) * np.clip(y2 - y1, 0, None)
    union = (box[2] - box[0]) * (box[3] - box[1]) + (others[:, 2] - others[:, 0]) * (others[:, 3] - others[:, 1])
    return np.where(union > 0, inter / np.maximum(union - inter, 1e-12), 0.0)


def match(pred: np.ndarray, scores: np.ndarray, truth: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Greedy matching at IoU 0.5, best score first. Returns (true positive flag per prediction, best score that
    matched each truth box or 0)."""
    order = np.argsort(-scores)
    taken = np.zeros(len(truth), dtype=bool)
    hit = np.zeros(len(pred), dtype=bool)
    found = np.zeros(len(truth), dtype=np.float32)
    for i in order:
        if not len(truth):
            break
        overlaps = iou(pred[i], truth)
        overlaps[taken] = -1
        j = int(np.argmax(overlaps))
        if overlaps[j] >= IOU:
            taken[j], hit[i], found[j] = True, True, scores[i]
    return hit, found


def average_precision(scores: np.ndarray, hits: np.ndarray, positives: int) -> float | None:
    """All-point interpolated AP over the pooled predictions."""
    if positives == 0:
        return None
    order = np.argsort(-scores)
    tp = np.cumsum(hits[order])
    fp = np.cumsum(~hits[order])
    recall = tp / positives
    precision = tp / np.maximum(tp + fp, 1)
    recall = np.concatenate(([0.0], recall, [1.0]))
    precision = np.concatenate(([1.0], precision, [0.0]))
    for k in range(len(precision) - 2, -1, -1):
        precision[k] = max(precision[k], precision[k + 1])
    steps = np.where(recall[1:] != recall[:-1])[0]
    return round(float(((recall[steps + 1] - recall[steps]) * precision[steps + 1]).sum()), 4)


def altitude_band(value: float | None) -> str:
    if value is None:
        return "unknown"
    return "≤30 m" if value <= 30 else "31-60 m" if value <= 60 else "61-100 m" if value <= 100 else ">100 m"


def visibility_band(value: int | None) -> str:
    if value is None:
        return "unknown"
    return "1-3 (≤30 %)" if value <= 3 else "4-6" if value <= 6 else "7-10"


def size_band(box: np.ndarray, width: int, height: int, input_size: int) -> str:
    ratio = input_size / max(width, height)
    side = float(np.sqrt(max((box[2] - box[0]) * width * ratio, 0) * max((box[3] - box[1]) * height * ratio, 0)))
    return "<8 px" if side < 8 else "8-16 px" if side < 16 else "16-32 px" if side < 32 else "≥32 px"


class Tally:
    """Pooled predictions (score, hit) and per-truth best matched score, by key."""

    def __init__(self) -> None:
        self.scores: list[float] = []
        self.hits: list[bool] = []
        self.found: list[float] = []

    def summary(self) -> dict[str, Any]:
        scores, hits, found = np.array(self.scores), np.array(self.hits, dtype=bool), np.array(self.found)
        out: dict[str, Any] = {"boxes": len(found), "ap50": average_precision(scores, hits, len(found))}
        for t in THRESHOLDS:
            kept = scores >= t
            tp = int(hits[kept].sum())
            out[f"recall@{t}"] = round(float((found >= t).mean()), 4) if len(found) else None
            out[f"precision@{t}"] = round(tp / int(kept.sum()), 4) if kept.any() else None
        return out


@dataclass
class Prediction:
    found: list[Detection]
    width: int
    height: int
    seconds: float


def predict(samples: list[Sample], run: Callable[[np.ndarray], list[Detection]], n_tiles: int) -> list[Prediction]:
    out = []
    for sample in samples:
        with Image.open(sample.image) as handle:
            image = np.asarray(handle.convert("RGB"))
        started = time.perf_counter()
        found = [d for d in detect(run, image, n_tiles) if d.label in SAR_CLASSES]
        out.append(Prediction(found, image.shape[1], image.shape[0], time.perf_counter() - started))
    return out


def evaluate(
    samples: list[Sample], predictions: list[Prediction], model_classes: list[str | None], input_size: int
) -> dict[str, Any]:
    agnostic = Tally()
    per_class = {c: Tally() for c in SAR_CLASSES if c in model_classes}
    conditions: dict[str, dict[str, list[float]]] = {}
    false_on_negatives: list[int] = []
    latencies: list[float] = []
    for sample, prediction in zip(samples, predictions, strict=True):
        found, width, height = prediction.found, prediction.width, prediction.height
        latencies.append(prediction.seconds)
        truth = sample.truth
        pred = np.array([d.box for d in found], dtype=np.float32).reshape(-1, 4)
        scores = np.array([d.confidence for d in found], dtype=np.float32)
        # Any person: classes merged; one prediction per place (NMS across classes) so that a model that hesitates
        # between "person" and "person_lying" is not charged twice.
        keep = processing.nms(pred, scores, 0.45) if len(pred) else []
        hits, matched = match(pred[keep], scores[keep], truth[:, 1:])
        agnostic.scores += scores[keep].tolist()
        agnostic.hits += hits.tolist()
        agnostic.found += matched.tolist()
        if not len(truth):
            false_on_negatives.append(int((scores[keep] >= REPORT_THRESHOLD).sum()))
        for cls, tally in per_class.items():
            index = SAR_CLASSES.index(cls)
            mine = np.array([d.label == cls for d in found], dtype=bool)
            gold = truth[truth[:, 0] == index]
            hits_c, matched_c = match(pred[mine], scores[mine], gold[:, 1:])
            tally.scores += scores[mine].tolist()
            tally.hits += hits_c.tolist()
            tally.found += matched_c.tolist()
        levels = sample.meta.get("visibility") or []
        for j, row in enumerate(truth):
            keys = {
                "dataset": sample.meta.get("dataset", "?"),
                "modality": sample.meta.get("modality", "rgb"),
                "altitude": altitude_band(sample.meta.get("altitude_m")),
                "visibility": visibility_band(levels[j] if j < len(levels) else None),
                "size": size_band(row[1:], width, height, input_size),
                "class": SAR_CLASSES[int(row[0])],
            }
            for kind, value in keys.items():
                conditions.setdefault(kind, {}).setdefault(value, []).append(float(matched[j] >= REPORT_THRESHOLD))
    return {
        "images": len(samples),
        "negatives": len(false_on_negatives),
        "any_person": agnostic.summary(),
        "per_class": {c: t.summary() for c, t in per_class.items()},
        f"recall@{REPORT_THRESHOLD}_by": {
            kind: {k: {"boxes": len(v), "recall": round(sum(v) / len(v), 4)} for k, v in sorted(values.items())}
            for kind, values in conditions.items()
        },
        "false_boxes_per_negative_image": round(statistics.mean(false_on_negatives), 4) if false_on_negatives else None,
        "latency_ms_median": round(statistics.median(latencies) * 1000, 1) if latencies else None,
    }


def markdown(result: dict[str, Any]) -> Iterator[str]:
    a = result["any_person"]
    yield f"Images {result['images']} ({result['negatives']} without anybody), boxes {a['boxes']}"
    yield ""
    yield "| AP50 | " + " | ".join(f"recall@{t} | precision@{t}" for t in THRESHOLDS) + " |"
    yield "|---" * (1 + 2 * len(THRESHOLDS)) + "|"
    yield f"| {a['ap50']} | " + " | ".join(f"{a[f'recall@{t}']} | {a[f'precision@{t}']}" for t in THRESHOLDS) + " |"
    for kind, values in result[f"recall@{REPORT_THRESHOLD}_by"].items():
        yield ""
        yield f"Recall at {REPORT_THRESHOLD} by {kind}: " + ", ".join(
            f"{k} {v['recall']} ({v['boxes']})" for k, v in values.items()
        )


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--model", type=Path, required=True)
    parser.add_argument("--labels", required=True, help="SAR class of each output class, '-' to ignore one")
    parser.add_argument("--size", type=int, default=416)
    parser.add_argument("--dir", type=Path, action="append", required=True, help="a test split (images, labels)")
    parser.add_argument("--tiles", type=int, default=0, help="also run on an N x N grid of crops")
    parser.add_argument("--limit", type=int, default=0, help="at most this many images per set (quick look)")
    parser.add_argument("--threads", type=int, default=2)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args(argv)
    labels: list[str | None] = [None if n in ("", "-") else n for n in args.labels.split(",")]
    model = Model(args.model, labels, args.size, args.threads)
    results: dict[str, Any] = {"model": args.model.name, "labels": labels, "tiles": args.tiles, "sets": {}}
    pooled: list[Sample] = []
    pooled_predictions: list[Prediction] = []
    for directory in args.dir:
        samples = load_set(directory)
        if args.limit:
            samples = samples[: args.limit]
        predictions = predict(samples, model.raw, args.tiles)
        pooled += samples
        pooled_predictions += predictions
        name = f"{directory.parent.name}/{directory.name}"
        results["sets"][name] = evaluate(samples, predictions, labels, args.size)
        print(f"## {name}\n" + "\n".join(markdown(results["sets"][name])) + "\n", flush=True)
    if len(args.dir) > 1:
        results["all"] = evaluate(pooled, pooled_predictions, labels, args.size)
        print("## all\n" + "\n".join(markdown(results["all"])))
    if args.out:
        args.out.parent.mkdir(parents=True, exist_ok=True)
        args.out.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()
