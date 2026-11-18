"""Search-and-rescue person datasets converted to one layout, for the victim detector (``person-sar``).

Only free datasets whose own page grants a permissive licence are converted (README.md, "Licences"; ADR-08 covers
the code and the weights, the data licences are credited in the model's ``source``):

=========  ==============================================  ===========  ==========================================
key        dataset                                         licence      what it brings
=========  ==============================================  ===========  ==========================================
nomad      NOMAD, Bernal et al., github.com/ArtRuss/NOMAD  CC BY 4.0    aerial 10-90 m, 10 visibility levels,
                                                                        laying, swimming and drowning routines
heridal    HERIDAL (Zenodo 5662351, Pascal VOC)            CC BY 3.0    aerial wilderness search and rescue
hit_uav    HIT-UAV, Suo et al. (Zenodo 7633134)            CC0 1.0      aerial thermal 60-130 m, day and night
c2a        C2A, Nihal et al., github.com/Ragib-Amin-Nihal  CC0 1.0      people composited on disaster scenes,
                                                                        5 poses (lying among them)
wisard     WiSARD, Broyles et al. (UW)                     MIT          aerial visual and thermal, wilderness
yolo       any YOLO export (CVAT, field exercises)         own          Tunisian field data
=========  ==============================================  ===========  ==========================================

Output, per dataset: ``<out>/<key>/{train,test}/images/*.jpg`` + ``labels/*.txt`` (YOLO, class ids over
``SAR_CLASSES``) + ``meta.jsonl`` (one line per image: group, modality, altitude, visibility, source file).
Images are named ``<key>-<group>_<index>`` so that ``train.py``'s ``group_of`` keeps every frame of one video,
flight or actor on the same side of its validation split; the test split is drawn by group too (``split_of``),
or follows the authors' own test split when they publish one. Thermal images are stored as 3 equal channels.

The classes (decided 2026-11-15, see the proposal "مقترح تدريب كشف الضحايا"):

* ``person``: a person standing, walking, sitting, mostly visible;
* ``person_lying``: lying on the ground (a possible casualty; the operator decides, FR-C-11);
* ``person_in_water``: swimming, floating or drowning (NOMAD water routine);
* ``body_part``: a person of whom 30 % or less is visible (NOMAD visibility 1-3): a head, an arm, legs.

    python training/sar_datasets.py inventory --key nomad --src D:/E-HIMAYA-data/sar/nomad
    python training/sar_datasets.py convert --key nomad --src D:/E-HIMAYA-data/sar/nomad --out work/sar
    python training/sar_datasets.py convert --key yolo --src exports/sousse-2026-12 --out work/sar \\
        --names person,person_lying --name field-sousse
    # then: train.py --classes person,person_lying,person_in_water,body_part \\
    #           --yolo work/sar/nomad/train:person,person_lying,person_in_water,body_part ...

The formats below follow each dataset's README; ``inventory`` prints what a source really holds before a
conversion, and every converter stops with a clear message on a layout it does not know.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import re
import shutil
import sys
import xml.etree.ElementTree as ET
from collections import Counter
from collections.abc import Callable, Iterable, Iterator
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np
from PIL import Image

SAR_CLASSES = ("person", "person_lying", "person_in_water", "body_part")
IMAGE_SUFFIXES = {".jpg", ".jpeg", ".png", ".bmp", ".tif", ".tiff"}
TEST_FRACTION = 0.15
BODY_PART_MAX_VISIBILITY = 3  # NOMAD visibility label 1..10 = upper bound of the visible share, in tenths

LICENCES = {
    "nomad": "CC-BY-4.0 (NOMAD, Bernal et al., github.com/ArtRuss/NOMAD)",
    "heridal": "CC-BY-3.0 (HERIDAL, Bozic-Stulic et al., zenodo.org/records/5662351)",
    "hit_uav": "CC0-1.0 (HIT-UAV, Suo et al., doi.org/10.5281/zenodo.7633134)",
    "c2a": "CC0-1.0 (C2A, Nihal et al., github.com/Ragib-Amin-Nihal/C2A)",
    "wisard": "MIT (WiSARD, Broyles et al., sites.google.com/uw.edu/wisard)",
}


class LayoutError(SystemExit):
    """The source folder does not look like the dataset's documented layout."""


@dataclass
class Box:
    cls: str  # one of SAR_CLASSES
    x1: float  # normalised 0..1
    y1: float
    x2: float
    y2: float

    def yolo(self) -> str:
        cx, cy = (self.x1 + self.x2) / 2, (self.y1 + self.y2) / 2
        w, h = self.x2 - self.x1, self.y2 - self.y1
        return f"{SAR_CLASSES.index(self.cls)} {cx:.6f} {cy:.6f} {w:.6f} {h:.6f}"


@dataclass
class Item:
    """One source image, its boxes and what the evaluation breaks results down by."""

    source: Path
    group: str
    boxes: list[Box]
    modality: str = "rgb"  # rgb | thermal
    altitude_m: float | None = None
    visibility: list[int] | None = None  # NOMAD only, one per box
    split: str | None = None  # the authors' own split when they publish one ("train" | "test")
    extra: dict[str, Any] = field(default_factory=dict)


# ---------------------------------------------------------------------------------------------------------- helpers


def slug(text: str) -> str:
    """Group names become file-name safe and never end in ``_<digits>`` (that suffix is the frame index)."""
    cleaned = re.sub(r"[^A-Za-z0-9]+", "-", text).strip("-") or "x"
    return cleaned


def split_of(key: str, group: str, fraction: float = TEST_FRACTION) -> str:
    """Deterministic test split by group (whole videos, flights or actors), salted with the dataset key."""
    digest = hashlib.sha256(f"sar-test:{key}:{group}".encode()).digest()
    return "test" if int.from_bytes(digest[:4], "big") / 2**32 < fraction else "train"


def clip_box(cls: str, x1: float, y1: float, x2: float, y2: float) -> Box | None:
    x1, x2 = sorted((min(max(x1, 0.0), 1.0), min(max(x2, 0.0), 1.0)))
    y1, y2 = sorted((min(max(y1, 0.0), 1.0), min(max(y2, 0.0), 1.0)))
    if x2 - x1 <= 0 or y2 - y1 <= 0:
        return None
    return Box(cls, x1, y1, x2, y2)


def read_yolo(path: Path, names: list[str | None]) -> list[Box]:
    """YOLO ``class cx cy w h`` (normalised); ``names`` maps each source class id to a SAR class or None (dropped)."""
    boxes: list[Box] = []
    if not path.exists():
        return boxes
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        index = int(float(parts[0]))
        if index >= len(names) or names[index] is None:
            continue
        cx, cy, w, h = (float(v) for v in parts[1:5])
        box = clip_box(str(names[index]), cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        if box:
            boxes.append(box)
    return boxes


def read_voc(
    path: Path, mapping: Callable[[str], str | None], image: Path | None = None
) -> tuple[list[Box], tuple[int, int] | None]:
    """``image`` gives the size when the XML has no ``<size>`` (about a third of HERIDAL's files)."""
    root = ET.parse(path).getroot()  # noqa: S314 (local dataset files)
    size = root.find("size")
    width = height = 0
    if size is not None:
        width = int(float(size.findtext("width") or 0))
        height = int(float(size.findtext("height") or 0))
    if (not width or not height) and image is not None:
        with Image.open(image) as opened:
            width, height = opened.size
    boxes: list[Box] = []
    if not width or not height:
        return boxes, None
    for obj in root.iter("object"):
        cls = mapping((obj.findtext("name") or "").strip())
        bnd = obj.find("bndbox")
        if cls is None or bnd is None:
            continue
        x1, y1, x2, y2 = (float(bnd.findtext(k) or 0) for k in ("xmin", "ymin", "xmax", "ymax"))
        box = clip_box(cls, x1 / width, y1 / height, x2 / width, y2 / height)
        if box:
            boxes.append(box)
    return boxes, (width, height)


def read_coco(path: Path) -> tuple[dict[int, dict[str, Any]], dict[int, list[dict[str, Any]]], dict[int, str]]:
    """COCO / Detectron2 JSON: images by id, annotations by image id, category names by id."""
    data = json.loads(path.read_text(encoding="utf-8"))
    if isinstance(data, list):  # Detectron2 "list of dicts" flavour: one record per image with its annotations
        images, annotations = {}, {}
        for index, record in enumerate(data):
            raw_id = record.get("image_id", index)  # NOMAD: the file name
            image_id = int(raw_id) if str(raw_id).isdigit() else index
            images[image_id] = record
            annotations[image_id] = list(record.get("annotations", []))
        return images, annotations, {}
    images = {int(i["id"]): i for i in data.get("images", [])}
    by_image: dict[int, list[dict[str, Any]]] = {}
    for ann in data.get("annotations", data.get("annotation", [])):  # HIT-UAV writes "annotation"
        by_image.setdefault(int(ann["image_id"]), []).append(ann)
    categories = {int(c["id"]): str(c["name"]) for c in data.get("categories", [])}
    return images, by_image, categories


def images_under(root: Path) -> Iterator[Path]:
    for path in sorted(root.rglob("*")):
        if path.suffix.lower() in IMAGE_SUFFIXES and path.is_file():
            yield path


def find_one(root: Path, pattern: str, what: str) -> Path:
    found = sorted(root.rglob(pattern))
    if not found:
        raise LayoutError(f"{root}: no {what} ({pattern}) found; run 'inventory' and adapt the converter")
    return found[0]


def thermal_hint(path: Path) -> bool:
    text = str(path).lower()
    return any(token in text for token in ("thermal", "/ir/", "\\ir\\", "_ir", "lwir", "infrared"))


# ------------------------------------------------------------------------------------------------------- converters


def nomad(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """NOMAD: ``images/ActorNNN/ActorNNN_aDD/*`` with YOLO ``labels/`` alongside, ``annotations/annotations.json``
    (Detectron2/COCO, a visibility label 1..10 per box), ``annotations/activityLabels.json`` (frame ranges of
    Walking, Hiding, Laying, Hiding (Laying)) and ``activityLabels_waterRoutine.json`` (Walking, Swimming,
    Drowning). Group = the actor: the five distances film the same person on the same ground, so the videos of one
    actor stay on one side of the test and validation splits. Altitude = the ``aDD`` distance in metres."""
    images_root = src / "images" if (src / "images").is_dir() else find_one(src, "images", "images folder")
    labels_root = images_root.parent / "labels"
    visibility = nomad_visibility(src)
    annotated = nomad_boxes(src)
    activity = nomad_activity(src)
    for image in images_under(images_root):
        # ActorNNN_aDD: the frame's folder, or the start of the name (TN.zip is one flat "TN" folder of
        # ActorNNN_aDD_TN.jpg, one empty frame per video)
        named = re.match(r"(Actor\d+_a\d+)", image.stem)
        video = image.parent.name if re.match(r"Actor\d+_a\d+$", image.parent.name) or not named else named.group(1)
        match = re.search(r"_a(\d+)", video)
        altitude = float(match.group(1)) if match else None
        label = labels_root / image.relative_to(images_root).with_suffix(".txt")
        # The YOLO labels/ folder is optional: the image zips come without it, annotations.json has the same boxes.
        boxes = read_yolo(label, ["person"]) if label.exists() else annotated.get(image.name, [])
        state = activity.get((video, frame_number(image)), "")
        levels = visibility.get(image.name) or visibility.get(image.stem)
        for index, box in enumerate(boxes):
            level = levels[index] if levels and index < len(levels) else None
            if state in ("swimming", "drowning"):
                box.cls = "person_in_water"
            elif level is not None and level <= BODY_PART_MAX_VISIBILITY:
                box.cls = "body_part"
            elif state.startswith("laying") or state == "hiding (laying)":
                box.cls = "person_lying"
        yield Item(
            image,
            group=video.split("_")[0],
            boxes=boxes,
            altitude_m=altitude,
            visibility=levels,
            extra={"video": video, **({"activity": state} if state else {})},
        )


def frame_number(path: Path) -> int | None:
    numbers = re.findall(r"\d+", path.stem)
    return int(numbers[-1]) if numbers else None


def nomad_visibility(src: Path) -> dict[str, list[int]]:
    """File name → visibility level of each box, in the order of its annotations."""
    candidates = sorted(src.rglob("annotations.json"))
    if not candidates:
        return {}
    images, annotations, _ = read_coco(candidates[0])
    out: dict[str, list[int]] = {}
    for image_id, record in images.items():
        name = Path(str(record.get("file_name", ""))).name
        levels = []
        for ann in annotations.get(image_id, []):
            value = ann.get("visibility", ann.get("visibility_label", ann.get("category_id")))
            try:
                levels.append(int(float(value)))
            except (TypeError, ValueError):
                levels.append(10)
        if name:
            out[name] = levels
    # The released file gives the visible share in percent ("10" … "100"): back to levels 1..10.
    if any(level > 10 for levels in out.values() for level in levels):
        out = {name: [max(1, round(level / 10)) for level in levels] for name, levels in out.items()}
    return out


def nomad_boxes(src: Path) -> dict[str, list[Box]]:
    """File name → person boxes from ``annotations.json`` (Detectron2, ``bbox`` = x, y, w, h in pixels), in the
    order of its annotations (the order of the visibility levels)."""
    candidates = sorted(src.rglob("annotations.json"))
    if not candidates:
        return {}
    images, annotations, _ = read_coco(candidates[0])
    out: dict[str, list[Box]] = {}
    for image_id, record in images.items():
        width, height = float(record.get("width") or 0), float(record.get("height") or 0)
        name = Path(str(record.get("file_name", ""))).name
        if not name or not width or not height:
            continue
        boxes = []
        for ann in annotations.get(image_id, []):
            x, y, w, h = (float(v) for v in ann["bbox"])
            box = clip_box("person", x / width, y / height, (x + w) / width, (y + h) / height)
            if box:
                boxes.append(box)
        out[name] = boxes
    return out


def nomad_activity(src: Path) -> dict[tuple[str, int | None], str]:
    """(video, frame) → activity in lower case. ``activityLabels.json`` is a list of actors
    ``{"id": N, "labels": {"<altitude>": {"Walking": [[start, end], …], "Laying": …}}}``; the water-routine file has
    the same shape (Walking, Swimming, Drowning) and wins over Hiding. A video is ``ActorNNN_a<altitude>``."""
    out: dict[tuple[str, int | None], str] = {}
    for name in ("activityLabels.json", "activityLabels_waterRoutine.json"):
        for path in sorted(src.rglob(name)):
            data = json.loads(path.read_text(encoding="utf-8"))
            actors = data if isinstance(data, list) else [{"id": k, "labels": v} for k, v in data.items()]
            for actor in actors:
                ident = actor.get("id")
                prefix = f"Actor{int(ident):03d}" if str(ident).isdigit() else str(ident)
                for altitude, classes in (actor.get("labels") or {}).items():
                    if not isinstance(classes, dict):
                        continue
                    video = f"{prefix}_a{altitude}" if str(altitude).isdigit() else str(altitude)
                    for cls, ranges in classes.items():
                        for span in ranges or []:
                            # The released file has typos: ["0174.0334"] (a dot for a comma), ["0876", "1320}"],
                            # ["3010", "2026"] (reversed) and ["0728"] (one frame).
                            bounds = [int(d) for value in span for d in re.findall(r"\d+", str(value))]
                            if not bounds:
                                continue
                            for frame in range(min(bounds), max(bounds) + 1):
                                key = (video, frame)
                                if "water" in name.lower() or key not in out:
                                    out[key] = str(cls).strip().lower()
    return out


def heridal(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """HERIDAL (Zenodo keras-retinanet version): Pascal VOC XML next to (or beside a folder of) the images; every
    object is a person. Their train/test folders are kept when present. Group = file name without the trailing
    frame number (photos of one flight)."""
    xmls = {p.stem: p for p in src.rglob("*.xml")}
    if not xmls:
        raise LayoutError(f"{src}: no Pascal VOC XML found")
    official_test: set[str] = set()
    for listing in src.rglob("test.txt"):
        if listing.parent.name == "Main":  # VOC ImageSets/Main/test.txt
            official_test |= {line.strip() for line in listing.read_text(encoding="utf-8").splitlines() if line.strip()}
    for image in images_under(src):
        xml = xmls.get(image.stem)
        if xml is None:  # 37 images ship without an XML: unknown, not negative
            continue
        boxes, _ = read_voc(xml, lambda _name: "person", image)  # an XML without objects is a true negative
        if official_test:
            split = "test" if image.stem in official_test else "train"
        else:  # a folder named test / testImages, never a parent such as "tests"
            folder = image.parent.name.lower()
            split = "test" if folder.startswith("test") else "train" if folder.startswith(("train", "val")) else None
        yield Item(image, group=re.sub(r"[_-]?\d+$", "", image.stem) or image.stem, boxes=boxes, split=split)


HIT_UAV_NAMES = {"person": "person"}  # Car, Bicycle, OtherVehicle, DontCare are not victims: dropped
HIT_UAV_CATEGORIES = {0: "Person", 1: "Car", 2: "Bicycle", 3: "OtherVehicle", 4: "DontCare"}  # README order


def hit_uav(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """HIT-UAV (CC0 1.0): ``normal_json`` (COCO-like, key ``annotation``) with 640 x 512 grey thermal images;
    train 2,029 / val 290 / test 579, their test split kept. File names are ``<day 0|night 1>_<altitude>_<angle>_
    <w>_<frame>``. Group = everything but the frame number (one flight setting)."""
    jsons = sorted(p for p in src.rglob("*.json") if "normal_json" in str(p).replace("\\", "/"))
    if not jsons:
        raise LayoutError(f"{src}: no normal_json/*.json (COCO) found")
    files = {p.name: p for p in images_under(src)}
    for path in jsons:
        images, annotations, categories = read_coco(path)
        categories = categories or HIT_UAV_CATEGORIES
        split = "test" if "test" in path.name.lower() else "train"  # their val joins train (our own val split)
        for image_id, record in images.items():
            name = Path(str(record.get("file_name") or record["filename"])).name  # HIT-UAV writes "filename"
            image = files.get(name)
            if image is None:
                continue
            width, height = float(record["width"]), float(record["height"])
            boxes = []
            for ann in annotations.get(image_id, []):
                cls = HIT_UAV_NAMES.get(categories.get(int(ann["category_id"]), "").lower())
                x, y, w, h = (float(v) for v in ann["bbox"])
                box = clip_box(cls, x / width, y / height, (x + w) / width, (y + h) / height) if cls else None
                if box:
                    boxes.append(box)
            fields = image.stem.split("_")
            altitude = float(fields[1]) if len(fields) > 2 and fields[1].isdigit() else None
            yield Item(
                image,
                group=re.sub(r"_\d+$", "", image.stem),
                boxes=boxes,
                modality="thermal",
                altitude_m=altitude,
                split=split,
            )


C2A_POSES = ("bent", "kneeling", "lying", "sitting", "upright")  # 6th column of "All labels with Pose info"


def c2a(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """C2A (CC0 per its README): ``train|val|test/images`` (RGBA PNG, stored as RGB) + YOLO ``labels`` (class 0,
    person) and ``All labels with Pose info``: the same lines with a 6th column, the pose (0 bent, 1 kneeling,
    2 lying, 3 sitting, 4 upright). Lying becomes ``person_lying``. Composited images are independent: group = image.
    Synthetic: used to train only (their test split goes to ``train`` too), never in the test figures."""
    pose_root = next((p for p in src.rglob("*") if p.is_dir() and "pose" in p.name.lower()), None)
    if pose_root is not None and (pose_root / "labels").is_dir():  # "All labels with Pose information/labels/"
        pose_root = pose_root / "labels"
    seen: set[str] = set()
    for part in ("train", "val", "test"):
        roots = [p for p in src.rglob(part) if p.is_dir() and (p / "images").is_dir()]
        for root in roots:
            for image in images_under(root / "images"):
                if image.stem in seen:
                    continue
                seen.add(image.stem)
                pose_file = pose_root / f"{image.stem}.txt" if pose_root else None
                if pose_file and pose_file.exists():
                    boxes = read_c2a_poses(pose_file)
                else:
                    boxes = read_yolo(root / "labels" / f"{image.stem}.txt", ["person"])
                yield Item(image, group=image.stem, boxes=boxes, split="train", extra={"synthetic": True})


def read_c2a_poses(path: Path) -> list[Box]:
    boxes = []
    for line in path.read_text(encoding="utf-8").splitlines():
        parts = line.split()
        if len(parts) < 5:
            continue
        cx, cy, w, h = (float(v) for v in parts[1:5])
        pose = int(float(parts[5])) if len(parts) > 5 else 4
        cls = "person_lying" if pose == C2A_POSES.index("lying") else "person"
        box = clip_box(cls, cx - w / 2, cy - h / 2, cx + w / 2, cy + h / 2)
        if box:
            boxes.append(box)
    return boxes


def wisard(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """WiSARD: one folder per sensor and flight (``…_IR_0004`` 640 x 512, ``…_VIS_0003`` 3840 x 2160), each
    labelled on its own in YOLO (class 0, human). Modality from the folder name; group = the flight, shared by both
    sensors. Check the full archive with ``inventory`` first and pass ``--names`` if its label ids differ."""
    names: list[str | None] = [None if n in ("", "-") else n for n in args.names.split(",")]
    count = 0
    nobody: dict[Path, bool] = {}
    for image in images_under(src):
        label = yolo_label_for(image)
        if label is None:
            # Sequences without anybody ship one count.txt ("number of humans: 0") and no per-image labels: they are
            # true negatives. Other unlabelled images stay unknown and are left out.
            folder = image.parent
            if folder not in nobody:
                counted = folder / "count.txt"
                text = counted.read_text(encoding="utf-8", errors="replace") if counted.exists() else ""
                nobody[folder] = bool(re.search(r"number of humans:\s*0\b", text))
            if not nobody[folder]:
                continue
        count += 1
        sensor = wisard_sensor(image)
        yield Item(
            image,
            group=wisard_flight(image),
            boxes=read_yolo(label, names) if label else [],
            modality=("thermal" if sensor == "IR" else "rgb")
            if sensor
            else ("thermal" if thermal_hint(image) else "rgb"),
        )
    if not count:
        raise LayoutError(f"{src}: no image with a YOLO label next to it (labels/ sibling or same folder)")


def wisard_flight(image: Path) -> str:
    """One folder per sensor and flight, e.g. ``210417_MtErie_Enterprise_IR_0004`` and ``…_VIS_0003``: both sensors
    of a flight share a group (same scene, same people), so neither leaks into the other's split."""
    for folder in image.parents:
        match = WISARD_FOLDER.match(folder.name)
        if match:
            return match.group(1)
    return f"{image.parent.parent.name}-{image.parent.name}"


# The full archive names its folders ``…_VIS``, ``…_VIS_0006`` and ``…_IR_1``; ``FLIR`` is a camera brand, not a sensor.
WISARD_FOLDER = re.compile(r"(.+?)_(IR|VIS|RGB|EO|THERMAL)(?:_\d+)?$", flags=re.IGNORECASE)


def wisard_sensor(image: Path) -> str | None:
    """``IR`` or ``VIS`` (upper case) from the sequence folder name, None when no folder says."""
    for folder in image.parents:
        match = WISARD_FOLDER.match(folder.name)
        if match:
            return match.group(2).upper()
    return None


def yolo_label_for(image: Path) -> Path | None:
    for candidate in (
        image.with_suffix(".txt"),
        image.parent.parent / "labels" / f"{image.stem}.txt",
        Path(str(image.parent).replace("images", "labels")) / f"{image.stem}.txt",
    ):
        if candidate.exists():
            return candidate
    return None


def generic_yolo(src: Path, args: argparse.Namespace) -> Iterator[Item]:
    """Any YOLO export (CVAT "YOLO 1.1", field exercises): ``--names`` maps the export's class ids to SAR classes
    (``-`` drops one). Group = the folder of each image (one exercise, one flight); ``--modality`` for thermal."""
    names: list[str | None] = [None if n in ("", "-") else n for n in args.names.split(",")]
    for image in images_under(src):
        label = yolo_label_for(image)
        yield Item(
            image,
            group=f"{args.name or 'field'}-{image.parent.name}",
            boxes=read_yolo(label, names) if label else [],
            modality=args.modality,
        )


CONVERTERS: dict[str, Callable[[Path, argparse.Namespace], Iterable[Item]]] = {
    "nomad": nomad,
    "heridal": heridal,
    "hit_uav": hit_uav,
    "c2a": c2a,
    "wisard": wisard,
    "yolo": generic_yolo,
}


# ------------------------------------------------------------------------------------------------------- writing


def write_image(source: Path, target: Path) -> None:
    """JPEG copies (hard link when already JPEG on the same volume); grey or 16-bit thermal → 8-bit RGB."""
    if source.suffix.lower() in (".jpg", ".jpeg"):
        with Image.open(source) as image:
            rgb = image.mode == "RGB"  # grey thermal JPEGs (HIT-UAV) are re-saved as 3 channels below
        if rgb:
            try:
                os.link(source, target)
            except OSError:
                shutil.copyfile(source, target)
            return
    with Image.open(source) as image:
        if image.mode in ("I;16", "I;16B", "I;16L", "I"):
            # Raw 16-bit thermal: stretch the frame's own 1st-99th percentile to 8 bit (radiometry is not kept).
            values = np.asarray(image, dtype=np.float32)
            low, high = np.percentile(values, (1, 99))
            scaled = np.clip((values - low) / max(float(high - low), 1.0) * 255, 0, 255).astype(np.uint8)
            image = Image.fromarray(scaled)
        image.convert("RGB").save(target, quality=95)


def convert(key: str, src: Path, out: Path, args: argparse.Namespace) -> dict[str, Any]:
    if key in LICENCES and not args.accept_licence:
        print(f"{key}: {LICENCES[key]}")
    name = args.name or key
    root = out / name
    counters: dict[str, Counter[str]] = {"train": Counter(), "test": Counter()}
    images = {"train": 0, "test": 0}
    indexes: Counter[str] = Counter()
    metas: dict[str, list[str]] = {"train": [], "test": []}
    for split in ("train", "test"):
        (root / split / "images").mkdir(parents=True, exist_ok=True)
        (root / split / "labels").mkdir(parents=True, exist_ok=True)
    pinned = {slug(g) for g in (getattr(args, "test_groups", "") or "").split(",") if g.strip()}
    for item in CONVERTERS[key](src, args):
        group = slug(item.group)
        split = "test" if group in pinned else item.split or split_of(name, group)
        stem = f"{slug(name)}-{group}_{indexes[group]:06d}"
        indexes[group] += 1
        write_image(item.source, root / split / "images" / f"{stem}.jpg")
        (root / split / "labels" / f"{stem}.txt").write_text("\n".join(b.yolo() for b in item.boxes), encoding="utf-8")
        meta = {
            "image": f"{stem}.jpg",
            "group": group,
            "modality": item.modality,
            "altitude_m": item.altitude_m,
            "visibility": item.visibility,
            "source": str(item.source.relative_to(src)).replace("\\", "/"),
            **item.extra,
        }
        metas[split].append(json.dumps(meta, ensure_ascii=False))
        images[split] += 1
        counters[split].update(b.cls for b in item.boxes)
    for split in ("train", "test"):
        (root / split / "meta.jsonl").write_text(
            "\n".join(metas[split]) + ("\n" if metas[split] else ""), encoding="utf-8"
        )
    summary = {
        "dataset": key,
        "name": name,
        "licence": LICENCES.get(key, "own data"),
        "images": images,
        "boxes": {s: dict(c) for s, c in counters.items()},
        "groups": len(indexes),
    }
    (root / "summary.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    return summary


def inventory(src: Path) -> dict[str, Any]:
    """What a downloaded source really holds: folders, extensions, sample label lines (to fix a converter)."""
    suffixes: Counter[str] = Counter()
    folders: Counter[str] = Counter()
    samples: dict[str, list[str]] = {}
    for path in src.rglob("*"):
        if not path.is_file():
            continue
        suffix = path.suffix.lower()
        suffixes[suffix] += 1
        relative = path.relative_to(src)
        folders["/".join(relative.parts[:2]) if len(relative.parts) > 2 else str(relative.parent)] += 1
        if suffix in (".txt", ".xml", ".json") and len(samples.setdefault(suffix, [])) < 3:
            try:
                head = path.read_text(encoding="utf-8", errors="replace")[:400]
            except OSError:
                continue
            samples[suffix].append(f"{relative}: {head!r}")
    return {"suffixes": dict(suffixes.most_common()), "folders": dict(folders.most_common(30)), "samples": samples}


def main(argv: list[str] | None = None) -> None:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("action", choices=("inventory", "convert"))
    parser.add_argument("--key", choices=sorted(CONVERTERS), required=True)
    parser.add_argument("--src", type=Path, required=True)
    parser.add_argument("--out", type=Path, default=Path("training/work/sar"))
    parser.add_argument("--name", help="output folder name (default: the key); one per field exercise")
    parser.add_argument("--names", default="person", help="yolo/wisard: SAR class of each source class id")
    parser.add_argument("--modality", choices=("rgb", "thermal"), default="rgb", help="yolo: image modality")
    parser.add_argument("--accept-licence", action="store_true", help="do not print the licence reminder")
    parser.add_argument(
        "--test-groups",
        default="",
        help="groups always put in the test split, comma-separated (e.g. a NOMAD water actor: Actor038)",
    )
    args = parser.parse_args(argv)
    for name in (n for n in args.names.split(",") if n not in ("", "-")):
        if name not in SAR_CLASSES:
            sys.exit(f"unknown class {name!r}; expected one of {SAR_CLASSES}")
    if args.action == "inventory":
        print(json.dumps(inventory(args.src), ensure_ascii=False, indent=2))
        return
    print(json.dumps(convert(args.key, args.src, args.out, args), ensure_ascii=False, indent=2))


if __name__ == "__main__":
    main()
