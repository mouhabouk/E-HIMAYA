"""Step 3/4: fine-tune YOLOX-Tiny (Megvii, Apache-2.0) from its COCO weights into a fire and smoke detector, or,
with ``--classes``, into another detector such as the search-and-rescue one (training/sar_datasets.py).

Pure PyTorch training loop around the YOLOX model and loss (no YOLOX trainer: it assumes CUDA). Runs on a CPU
(hours) or a GPU (minutes): --device cuda. Augmentations: mosaic and mixup (first 85 % of the epochs), random
scale and placement, horizontal flip, HSV jitter, occasional blur; EMA of the weights; L1 box loss for the last
epochs, as in YOLOX.

Each epoch sees every positive image (images with smoke repeated --smoke-repeat times, smoke being the rare
class) and a share of negatives (verified absent, ordinary scenes) drawn at random. A fixed --val-fraction of the
images (grouped, so that frames of one video stay together) is held out; the EMA model is scored on it after every
epoch (image-level average precision per class) and the best epoch is kept in ``best.pth``.

Several pseudo-labelled sets can be given (--data, repeated). Extra datasets in YOLO format (one ``.txt`` per
image: ``class cx cy w h`` normalised) can be added with --yolo DIR:MAP, e.g. D-Fire (CC0, classes 0 = smoke,
1 = fire): ``--yolo /data/D-Fire/train:smoke,fire``. --exclude takes a JSON list or object of image file names to
leave out (near-duplicates of the evaluation images, see dedupe.py).

    PYTHONPATH=<YOLOX checkout> python training/train.py --data training/work/data --weights yolox_tiny.pth \
        --out training/work/run --epochs 30

Search and rescue (no pseudo-labelled set; drone footage: larger input and zoomed crops around people):

    PYTHONPATH=<YOLOX checkout> python training/train.py --classes person,person_lying,person_in_water,body_part \
        --yolo work/sar/nomad/train:person,person_lying,person_in_water,body_part --yolo ... \
        --weights yolox_tiny.pth --size 640 --zoom 0.5 --repeat person_in_water:3 --repeat body_part:2 \
        --val-fraction 0.1 --val-metric box --out work/sar-run --device cuda
"""

import argparse
import hashlib
import json
import math
import random
import re
import time
from copy import deepcopy
from pathlib import Path

import numpy as np
import torch
from PIL import Image, ImageFilter
from torch.utils.data import DataLoader, Dataset

CLASSES: tuple[str, ...] = ("fire", "smoke")
SIZE = 416
MAX_LABELS = 120
VALIDATION_SCORE = 0.01  # boxes under this score are not counted by the box-level validation
VALIDATION_CANDIDATES = 300  # best boxes kept per image and class before NMS
ARCHS = {"tiny": (0.33, 0.375), "s": (0.33, 0.50)}  # YOLOX depth and width multipliers


def configure(classes: tuple[str, ...], size: int) -> None:
    """The classes and the square input size of this run (module globals, read by the data loaders)."""
    global CLASSES, SIZE
    if size % 32:
        raise SystemExit("--size must be a multiple of 32")
    CLASSES, SIZE = classes, size


def build_model(num_classes: int, arch: str = "tiny") -> torch.nn.Module:
    from yolox.models import YOLOPAFPN, YOLOX, YOLOXHead

    depth, width = ARCHS[arch]
    in_channels = [256, 512, 1024]
    backbone = YOLOPAFPN(depth, width, in_channels=in_channels, act="silu")
    head = YOLOXHead(num_classes, width, in_channels=in_channels, act="silu")
    model = YOLOX(backbone, head)
    for module in model.modules():
        if isinstance(module, torch.nn.BatchNorm2d):
            module.eps, module.momentum = 1e-3, 0.03
    head.initialize_biases(1e-2)
    return model


def load_coco(model: torch.nn.Module, weights: Path) -> None:
    """COCO weights, except the class prediction layers (80 classes → ours)."""
    state = torch.load(weights, map_location="cpu", weights_only=False)["model"]
    own = model.state_dict()
    usable = {k: v for k, v in state.items() if k in own and own[k].shape == v.shape}
    model.load_state_dict(usable, strict=False)
    skipped = sorted(set(own) - set(usable))
    print(f"COCO weights: {len(usable)} tensors loaded, {len(skipped)} re-initialised ({skipped[:3]}…)")


class Samples:
    """(image path, boxes N x 5 [class, x1, y1, x2, y2] normalised)."""

    def __init__(self, exclude: set[str] | None = None) -> None:
        self.items: list[tuple[Path, np.ndarray]] = []
        self.exclude = exclude or set()

    def add_pseudo_labels(self, data: Path) -> None:
        for line in (data / "labels.jsonl").open():
            item = json.loads(line)
            if f"{item['id']}.jpg" in self.exclude:
                continue
            boxes = [[CLASSES.index(name), *box] for name, _score, box in item["boxes"]]
            array = np.array(boxes, dtype=np.float32).reshape(-1, 5)
            self.items.append((data / "images" / f"{item['id']}.jpg", array))

    def add_yolo(self, spec: str) -> None:
        directory, names = spec.rsplit(":", 1)
        mapping = [CLASSES.index(n) if n in CLASSES else -1 for n in names.split(",")]
        root = Path(directory)
        for image in sorted((root / "images").glob("*.jpg")):
            if image.name in self.exclude:
                continue
            label = root / "labels" / f"{image.stem}.txt"
            rows = []
            if label.exists():
                for line in label.read_text().split("\n"):
                    if line.strip():
                        cls, cx, cy, w, h = (float(v) for v in line.split()[:5])
                        if mapping[int(cls)] >= 0:
                            rows.append([mapping[int(cls)], cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2])
            self.items.append((image, np.array(rows, dtype=np.float32).reshape(-1, 5)))


def load(path: Path, boxes: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """Image resized so that its longest side is ``size``; boxes in pixels."""
    image = Image.open(path).convert("RGB")
    ratio = size / max(image.size)
    image = image.resize((max(1, round(image.width * ratio)), max(1, round(image.height * ratio))))
    pixels = boxes.copy()
    pixels[:, [1, 3]] *= image.width
    pixels[:, [2, 4]] *= image.height
    return np.asarray(image), pixels


def load_zoom(path: Path, boxes: np.ndarray, size: int) -> tuple[np.ndarray, np.ndarray]:
    """A crop of the full-resolution image around one random box, resized to ``size``: a person 10 pixels wide in
    a 4K drone frame keeps its pixels instead of vanishing in the downscale (the service tiles such frames too)."""
    image = Image.open(path).convert("RGB")
    width, height = image.size
    if not len(boxes) or max(width, height) <= size:
        return load(path, boxes, size)
    target = boxes[random.randrange(len(boxes))]
    side = int(min(max(width, height), random.uniform(1.0, 2.5) * size))
    cw, ch = min(side, width), min(side, height)
    bx1, by1, bx2, by2 = target[1] * width, target[2] * height, target[3] * width, target[4] * height
    x1 = int(random.uniform(max(0, bx2 - cw), max(0, min(bx1, width - cw)) + 1e-6))
    y1 = int(random.uniform(max(0, by2 - ch), max(0, min(by1, height - ch)) + 1e-6))
    x1, y1 = min(max(0, x1), width - cw), min(max(0, y1), height - ch)
    crop = image.crop((x1, y1, x1 + cw, y1 + ch))
    ratio = size / max(cw, ch)
    crop = crop.resize((max(1, round(cw * ratio)), max(1, round(ch * ratio))))
    pixels = boxes.copy()
    pixels[:, [1, 3]] = (pixels[:, [1, 3]] * width - x1) * ratio
    pixels[:, [2, 4]] = (pixels[:, [2, 4]] * height - y1) * ratio
    full = (pixels[:, 3] - pixels[:, 1]) * (pixels[:, 4] - pixels[:, 2])
    pixels[:, [1, 3]] = np.clip(pixels[:, [1, 3]], 0, crop.width)
    pixels[:, [2, 4]] = np.clip(pixels[:, [2, 4]], 0, crop.height)
    kept = (pixels[:, 3] - pixels[:, 1]) * (pixels[:, 4] - pixels[:, 2]) > 0.5 * np.maximum(full, 1e-6)
    return np.asarray(crop), pixels[kept]


def group_of(path: Path) -> str:
    """Frames of one video (``name_000123``) share a group, so that they all fall on the same side of the split."""
    return re.sub(r"_\d+$", "", path.stem)


def is_validation(path: Path, fraction: float) -> bool:
    # Salted: build_dataset.py already picks its negatives by the unsalted SHA-256 of the image id.
    digest = hashlib.sha256(f"validation:{group_of(path)}".encode()).digest()
    return int.from_bytes(digest[:4], "big") / 2**32 < fraction


class Train(Dataset):
    def __init__(
        self, samples: list[tuple[Path, np.ndarray]], mosaic: bool, mixup: float = 0.0, zoom: float = 0.0
    ) -> None:
        self.samples = samples
        self.mosaic = mosaic
        self.mixup = mixup if mosaic else 0.0
        self.zoom = zoom

    def __len__(self) -> int:
        return len(self.samples)

    def _one(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        if self.zoom and random.random() < self.zoom:
            image, boxes = load_zoom(*self.samples[index], SIZE)
        elif self.mosaic and random.random() < 0.5:
            image, boxes = self._mosaic(index)
        else:
            image, boxes = load(*self.samples[index], SIZE)
        return place(image, boxes)

    def __getitem__(self, index: int) -> tuple[torch.Tensor, torch.Tensor]:
        image, boxes = self._one(index)
        if random.random() < self.mixup:
            # Mixup (YOLOX): blend with another random sample; both sets of boxes are kept.
            other, other_boxes = self._one(random.randrange(len(self.samples)))
            image = (image.astype(np.float32) * 0.5 + other.astype(np.float32) * 0.5).astype(np.uint8)
            boxes = np.concatenate([boxes, other_boxes])
        if random.random() < 0.5:
            image = image[:, ::-1]
            boxes[:, [1, 3]] = SIZE - boxes[:, [3, 1]]
        image = hsv_jitter(image)
        if random.random() < 0.1:
            # Mild blur: out-of-focus CCTV, compression, haze (smoke edges are soft).
            radius = random.uniform(0.5, 1.5)
            image = np.asarray(Image.fromarray(np.ascontiguousarray(image)).filter(ImageFilter.GaussianBlur(radius)))
        boxes = boxes[((boxes[:, 3] - boxes[:, 1]) > 3) & ((boxes[:, 4] - boxes[:, 2]) > 3)][:MAX_LABELS]
        targets = np.zeros((MAX_LABELS, 5), dtype=np.float32)
        if len(boxes):
            targets[: len(boxes), 0] = boxes[:, 0]
            targets[: len(boxes), 1] = (boxes[:, 1] + boxes[:, 3]) / 2
            targets[: len(boxes), 2] = (boxes[:, 2] + boxes[:, 4]) / 2
            targets[: len(boxes), 3] = boxes[:, 3] - boxes[:, 1]
            targets[: len(boxes), 4] = boxes[:, 4] - boxes[:, 2]
        tensor = torch.from_numpy(np.ascontiguousarray(image[:, :, ::-1].transpose(2, 0, 1))).float()  # BGR 0..255
        return tensor, torch.from_numpy(targets)

    def _mosaic(self, index: int) -> tuple[np.ndarray, np.ndarray]:
        """Four images around a random centre of a 2S x 2S canvas."""
        canvas = np.full((2 * SIZE, 2 * SIZE, 3), 114, dtype=np.uint8)
        xc, yc = (int(random.uniform(0.5 * SIZE, 1.5 * SIZE)) for _ in range(2))
        indices = [index] + [random.randrange(len(self.samples)) for _ in range(3)]
        all_boxes = []
        for quadrant, i in enumerate(indices):
            image, boxes = load(*self.samples[i], SIZE)
            h, w = image.shape[:2]
            if quadrant == 0:
                x1, y1, x2, y2 = max(xc - w, 0), max(yc - h, 0), xc, yc
                crop = image[h - (y2 - y1) :, w - (x2 - x1) :]
            elif quadrant == 1:
                x1, y1, x2, y2 = xc, max(yc - h, 0), min(xc + w, 2 * SIZE), yc
                crop = image[h - (y2 - y1) :, : x2 - x1]
            elif quadrant == 2:
                x1, y1, x2, y2 = max(xc - w, 0), yc, xc, min(yc + h, 2 * SIZE)
                crop = image[: y2 - y1, w - (x2 - x1) :]
            else:
                x1, y1, x2, y2 = xc, yc, min(xc + w, 2 * SIZE), min(yc + h, 2 * SIZE)
                crop = image[: y2 - y1, : x2 - x1]
            canvas[y1:y2, x1:x2] = crop
            dx = x1 - (w - crop.shape[1] if quadrant in (0, 2) else 0)
            dy = y1 - (h - crop.shape[0] if quadrant in (0, 1) else 0)
            shifted = boxes.copy()
            shifted[:, [1, 3]] = np.clip(shifted[:, [1, 3]] + dx, x1, x2)
            shifted[:, [2, 4]] = np.clip(shifted[:, [2, 4]] + dy, y1, y2)
            all_boxes.append(shifted)
        return canvas, np.concatenate(all_boxes)


def place(image: np.ndarray, boxes: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    """Random scale (0.5-1.5 of fit) and position in the S x S input; padding 114 like inference."""
    h, w = image.shape[:2]
    scale = SIZE / max(h, w) * random.uniform(0.5, 1.5)
    nw, nh = max(1, int(w * scale)), max(1, int(h * scale))
    resized = np.asarray(Image.fromarray(image).resize((nw, nh), Image.Resampling.BILINEAR))
    ox = random.randint(min(0, SIZE - nw), max(0, SIZE - nw))
    oy = random.randint(min(0, SIZE - nh), max(0, SIZE - nh))
    canvas = np.full((SIZE, SIZE, 3), 114, dtype=np.uint8)
    sx1, sy1 = max(0, -ox), max(0, -oy)
    dx1, dy1 = max(0, ox), max(0, oy)
    cw, ch = min(nw - sx1, SIZE - dx1), min(nh - sy1, SIZE - dy1)
    canvas[dy1 : dy1 + ch, dx1 : dx1 + cw] = resized[sy1 : sy1 + ch, sx1 : sx1 + cw]
    out = boxes.copy()
    out[:, 1:] *= scale
    out[:, [1, 3]] = np.clip(out[:, [1, 3]] + ox, 0, SIZE)
    out[:, [2, 4]] = np.clip(out[:, [2, 4]] + oy, 0, SIZE)
    # Keep boxes that are still mostly visible.
    area = (boxes[:, 3] - boxes[:, 1]) * (boxes[:, 4] - boxes[:, 2]) * scale * scale
    visible = (out[:, 3] - out[:, 1]) * (out[:, 4] - out[:, 2])
    return canvas, out[visible > 0.3 * np.maximum(area, 1e-6)]


def hsv_jitter(image: np.ndarray) -> np.ndarray:
    hsv = np.asarray(Image.fromarray(np.ascontiguousarray(image)).convert("HSV")).astype(np.float32)
    gains = np.random.uniform(-1, 1, 3) * np.array([0.015, 0.7, 0.4]) + 1  # small hue shift: fire is orange
    hsv[..., 0] = (hsv[..., 0] * gains[0]) % 256
    hsv[..., 1:] = np.clip(hsv[..., 1:] * gains[1:], 0, 255)
    return np.asarray(Image.fromarray(hsv.astype(np.uint8), "HSV").convert("RGB"))


def box_iou(box: np.ndarray, others: np.ndarray) -> np.ndarray:
    """IoU of one ``x1, y1, x2, y2`` box with ``M x 4`` boxes."""
    width = np.maximum(0.0, np.minimum(box[2], others[:, 2]) - np.maximum(box[0], others[:, 0]))
    height = np.maximum(0.0, np.minimum(box[3], others[:, 3]) - np.maximum(box[1], others[:, 1]))
    inter = width * height
    areas = np.maximum(others[:, 2] - others[:, 0], 0) * np.maximum(others[:, 3] - others[:, 1], 0)
    return inter / np.maximum((box[2] - box[0]) * (box[3] - box[1]) + areas - inter, 1e-9)


def image_matches(
    boxes: np.ndarray, scores: np.ndarray, truth: np.ndarray, iou: float = 0.5, nms_iou: float = 0.65
) -> tuple[np.ndarray, np.ndarray]:
    """One class of one image: greedy NMS, then each kept box (best score first) takes the free ground-truth box it
    overlaps most, if by ``iou`` or more. Returns the kept scores and whether each one is a true positive."""
    order = np.argsort(-scores)
    boxes, scores = boxes[order], scores[order]
    alive = np.ones(len(boxes), dtype=bool)
    kept: list[int] = []
    for i in range(len(boxes)):
        if alive[i]:
            kept.append(i)
            alive[i + 1 :] &= box_iou(boxes[i], boxes[i + 1 :]) < nms_iou
    taken = np.zeros(len(truth), dtype=bool)
    hits = np.zeros(len(kept), dtype=bool)
    for n, i in enumerate(kept):
        if len(truth):
            overlap = np.where(taken, 0.0, box_iou(boxes[i], truth))
            j = int(overlap.argmax())
            if overlap[j] >= iou:
                taken[j] = hits[n] = True
    return scores[kept], hits


def average_precision(scores: np.ndarray, hits: np.ndarray, total: int) -> float:
    """Area under the precision-recall curve (precision made non-increasing), ``total`` ground-truth boxes."""
    if not total:
        return 0.0
    order = np.argsort(-scores)
    true = np.cumsum(hits[order])
    precision = true / np.arange(1, len(true) + 1)
    precision = np.maximum.accumulate(precision[::-1])[::-1] if len(precision) else precision
    recall = np.concatenate(([0.0], true / total))
    return float(((recall[1:] - recall[:-1]) * precision).sum())


@torch.no_grad()
def validate(
    model: torch.nn.Module, samples: list[tuple[Path, np.ndarray]], device: str, metric: str = "image"
) -> dict[str, float]:
    """Average precision per class on held-out images.

    ``image``: the score of an image is its best box score (objectness x class), the decision the service takes on
    each frame (fire and smoke). ``box``: AP50 of the boxes themselves, for sets where nearly every image holds the
    object (people seen from a drone), on which the image-level score is 1 from the first epoch and ranks nothing.
    """
    was_training = model.training
    model.eval()
    model.head.decode_in_inference = True
    best = np.zeros((len(samples), len(CLASSES)), dtype=np.float32)
    truth = np.zeros_like(best, dtype=bool)
    wanted: list[list[np.ndarray]] = [[] for _ in CLASSES]  # per class, per image: ground-truth boxes in pixels
    found: list[list[tuple[np.ndarray, np.ndarray]]] = [[] for _ in CLASSES]
    for start in range(0, len(samples), 16):
        chunk = samples[start : start + 16]
        batch = np.full((len(chunk), 3, SIZE, SIZE), 114, dtype=np.float32)
        for i, (path, boxes) in enumerate(chunk):
            image, pixels = load(path, boxes, SIZE)  # longest side = SIZE, top-left letterbox like app/processing.py
            batch[i, :, : image.shape[0], : image.shape[1]] = image[:, :, ::-1].transpose(2, 0, 1)
            for c in range(len(CLASSES)):
                truth[start + i, c] = bool((boxes[:, 0] == c).any())
            if metric == "box":
                for c in range(len(CLASSES)):
                    wanted[c].append(pixels[pixels[:, 0] == c, 1:5])
        output = model(torch.from_numpy(batch).to(device)).cpu().numpy()  # B x N x (5 + C)
        scores = output[:, :, 4:5] * output[:, :, 5:]
        best[start : start + len(chunk)] = scores.max(axis=1)
        if metric == "box":
            corners = np.concatenate(
                (output[:, :, :2] - output[:, :, 2:4] / 2, output[:, :, :2] + output[:, :, 2:4] / 2), axis=2
            )
            for i in range(len(chunk)):
                for c in range(len(CLASSES)):
                    top = np.argsort(-scores[i, :, c])[:VALIDATION_CANDIDATES]
                    top = top[scores[i, top, c] >= VALIDATION_SCORE]
                    found[c].append(image_matches(corners[i, top], scores[i, top, c], wanted[c][start + i]))
    model.train(was_training)
    result = {}
    if metric == "box":
        for c, name in enumerate(CLASSES):
            total = sum(len(t) for t in wanted[c])
            if not total:
                continue
            all_scores = np.concatenate([f[0] for f in found[c]])
            all_hits = np.concatenate([f[1] for f in found[c]])
            result[f"ap_{name}"] = round(average_precision(all_scores, all_hits, total), 4)
        result["map"] = round(float(np.mean(list(result.values()))), 4) if result else 0.0
        return result
    for c, name in enumerate(CLASSES):
        order = np.argsort(-best[:, c])
        hits = truth[order, c]
        if not hits.any():
            continue
        precision = np.cumsum(hits) / np.arange(1, len(hits) + 1)
        result[f"ap_{name}"] = round(float((precision * hits).sum() / hits.sum()), 4)
    result["map"] = round(float(np.mean([v for k, v in result.items() if k.startswith("ap_")])), 4)
    return result


class WorkerInit:
    """Seeds each loader worker and re-applies the run's classes and input size. Picklable, because on Windows and
    macOS workers are spawned: they re-import this module and would otherwise fall back to the default 416 input."""

    def __init__(self, base_seed: int, classes: tuple[str, ...], size: int) -> None:
        self.base_seed, self.classes, self.size = base_seed, classes, size

    def __call__(self, worker: int) -> None:
        configure(self.classes, self.size)
        random.seed(self.base_seed + worker)
        np.random.seed(self.base_seed + worker)


class EMA:
    def __init__(self, model: torch.nn.Module, decay: float = 0.9998) -> None:
        self.model = deepcopy(model).eval()
        self.decay, self.updates = decay, 0
        for p in self.model.parameters():
            p.requires_grad_(False)

    @torch.no_grad()
    def update(self, model: torch.nn.Module) -> None:
        self.updates += 1
        d = self.decay * (1 - math.exp(-self.updates / 2000))
        source = model.state_dict()
        for key, value in self.model.state_dict().items():
            if value.dtype.is_floating_point:
                value.mul_(d).add_(source[key].detach(), alpha=1 - d)


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument(
        "--data", type=Path, action="append", default=[], help="output of build_dataset.py + pseudo_label.py"
    )
    parser.add_argument("--yolo", action="append", default=[], help="extra YOLO-format dataset DIR:class,names")
    parser.add_argument("--weights", type=Path, required=True, help="yolox_tiny.pth (COCO)")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=30)
    parser.add_argument("--batch", type=int, default=16)
    parser.add_argument("--lr", type=float, default=0.005)
    parser.add_argument("--negatives-per-positive", type=float, default=1.0)
    parser.add_argument("--smoke-repeat", type=int, default=1, help="times each image with smoke is seen per epoch")
    parser.add_argument("--classes", default="fire,smoke", help="the detector's classes, in output order")
    parser.add_argument("--size", type=int, default=416, help="square input size (multiple of 32)")
    parser.add_argument("--arch", choices=sorted(ARCHS), default="tiny", help="YOLOX size; weights must match")
    parser.add_argument("--repeat", action="append", default=[], help="CLASS:N, images with CLASS seen N times")
    parser.add_argument("--zoom", type=float, default=0.0, help="share of samples cropped around a box (drone)")
    parser.add_argument("--mixup", type=float, default=0.0, help="mixup probability during the mosaic epochs")
    parser.add_argument("--val-fraction", type=float, default=0.0, help="held-out share for picking the best epoch")
    parser.add_argument(
        "--val-metric",
        choices=("image", "box"),
        default="image",
        help="what picks the best epoch: image-level AP (fire, smoke) or box AP50 (people from a drone)",
    )
    parser.add_argument("--exclude", type=Path, help="JSON list/object of image file names to leave out")
    parser.add_argument("--workers", type=int, default=2)
    parser.add_argument("--threads", type=int, default=4)
    parser.add_argument("--device", default="cpu")
    parser.add_argument("--seed", type=int, default=0)
    args = parser.parse_args()

    configure(tuple(c.strip() for c in args.classes.split(",") if c.strip()), args.size)
    repeats = {"smoke": args.smoke_repeat} if "smoke" in CLASSES else {}
    for spec in args.repeat:
        name, times = spec.rsplit(":", 1)
        if name not in CLASSES:
            raise SystemExit(f"--repeat: unknown class {name!r}")
        repeats[name] = int(times)
    if not args.data and not args.yolo:
        raise SystemExit("give at least one --data or --yolo set")
    random.seed(args.seed)
    np.random.seed(args.seed)
    torch.manual_seed(args.seed)
    torch.set_num_threads(args.threads)
    args.out.mkdir(parents=True, exist_ok=True)

    exclude = set(json.loads(args.exclude.read_text())) if args.exclude else set()
    samples = Samples(exclude)
    for data in args.data:
        samples.add_pseudo_labels(data)
    for spec in args.yolo:
        samples.add_yolo(spec)
    held_out = [s for s in samples.items if is_validation(s[0], args.val_fraction)]
    training = [s for s in samples.items if not is_validation(s[0], args.val_fraction)]
    positives = [s for s in training if len(s[1])]
    negatives = [s for s in training if not len(s[1])]
    extra: list[tuple[Path, np.ndarray]] = []
    counts = {}
    for name, times in repeats.items():
        having = [s for s in positives if (s[1][:, 0] == CLASSES.index(name)).any()]
        counts[name] = len(having)
        extra += having * (times - 1)
    print(
        f"{len(positives)} training images with boxes ({counts} repeated {repeats}), {len(negatives)} without; "
        f"{len(held_out)} held out for validation; classes {CLASSES}, input {SIZE}, YOLOX-{args.arch}"
    )

    model = build_model(len(CLASSES), args.arch)
    load_coco(model, args.weights)
    model.to(args.device).train()
    ema = EMA(model)

    decay, no_decay = [], []
    for name, param in model.named_parameters():
        (no_decay if param.ndim <= 1 or name.endswith(".bias") else decay).append(param)
    optimiser = torch.optim.SGD(no_decay, lr=args.lr, momentum=0.9, nesterov=True)
    optimiser.add_param_group({"params": decay, "weight_decay": 5e-4})

    start_epoch, best_map = 0, -1.0
    checkpoint = args.out / "last.pth"
    if checkpoint.exists():  # resume
        state = torch.load(checkpoint, map_location="cpu", weights_only=False)
        model.load_state_dict(state["model"])
        ema.model.load_state_dict(state["ema"])
        ema.updates = state["ema_updates"]
        optimiser.load_state_dict(state["optimiser"])
        start_epoch = state["epoch"] + 1
        best_map = state.get("best_map", -1.0)
        print(f"resumed after epoch {state['epoch']}")

    repeated = positives + extra
    per_epoch = len(repeated) + min(len(negatives), int(len(positives) * args.negatives_per_positive))
    steps_per_epoch = per_epoch // args.batch
    total_steps = steps_per_epoch * args.epochs
    warmup = steps_per_epoch  # one epoch
    no_aug_from = int(args.epochs * 0.85)

    for epoch in range(start_epoch, args.epochs):
        rng = random.Random(args.seed + epoch)
        chosen = repeated + rng.sample(negatives, per_epoch - len(repeated))
        mosaic = epoch < no_aug_from
        model.head.use_l1 = not mosaic
        loader = DataLoader(
            Train(chosen, mosaic, args.mixup, args.zoom),
            batch_size=args.batch,
            shuffle=True,
            num_workers=args.workers,
            drop_last=True,
            persistent_workers=False,
            worker_init_fn=WorkerInit(args.seed * 1000 + epoch * 10, CLASSES, SIZE),
        )
        started, totals = time.perf_counter(), {}
        for step, (images, targets) in enumerate(loader):
            global_step = epoch * steps_per_epoch + step
            if global_step < warmup:
                lr = args.lr * (global_step / warmup) ** 2
            else:
                lr = 0.05 * args.lr + 0.95 * args.lr * 0.5 * (1 + math.cos(math.pi * global_step / total_steps))
            for group in optimiser.param_groups:
                group["lr"] = lr
            outputs = model(images.to(args.device), targets.to(args.device))
            optimiser.zero_grad()
            outputs["total_loss"].backward()
            optimiser.step()
            ema.update(model)
            for key in ("total_loss", "iou_loss", "conf_loss", "cls_loss"):
                totals[key] = totals.get(key, 0.0) + float(outputs[key])
            if step % 20 == 0:
                print(
                    f"epoch {epoch} step {step}/{steps_per_epoch} lr {lr:.5f} loss {float(outputs['total_loss']):.3f}"
                    f" ({(time.perf_counter() - started) / (step + 1):.1f} s/step)",
                    flush=True,
                )
        means = {k: round(v / max(1, step + 1), 4) for k, v in totals.items()}
        if held_out:
            means.update(validate(ema.model, held_out, args.device, args.val_metric))
            if means["map"] > best_map:
                best_map = means["map"]
                torch.save(
                    {
                        "model": ema.model.state_dict(),
                        "classes": CLASSES,
                        "size": SIZE,
                        "arch": args.arch,
                        "epoch": epoch,
                    },
                    args.out / "best.pth",
                )
                means["best"] = True
        print(f"epoch {epoch} done in {time.perf_counter() - started:.0f} s: {means}", flush=True)
        torch.save(
            {
                "model": model.state_dict(),
                "ema": ema.model.state_dict(),
                "ema_updates": ema.updates,
                "optimiser": optimiser.state_dict(),
                "epoch": epoch,
                "best_map": best_map,
            },
            checkpoint,
        )
        with (args.out / "history.jsonl").open("a") as history:
            history.write(json.dumps({"epoch": epoch, **means}) + "\n")
    torch.save(
        {"model": ema.model.state_dict(), "classes": CLASSES, "size": SIZE, "arch": args.arch}, args.out / "final.pth"
    )
    print(f"saved {args.out / 'final.pth'}")


if __name__ == "__main__":
    main()
