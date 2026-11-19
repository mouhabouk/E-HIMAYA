"""The search-and-rescue data tools: dataset conversion (training/sar_datasets.py) and the box-level evaluation
(eval/evaluate_sar.py). Both run without a model or a GPU; the converters are checked on small synthetic copies of
each documented layout."""

import json
import sys
from pathlib import Path

import numpy as np
import pytest
from PIL import Image

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "training"))
sys.path.insert(0, str(ROOT / "eval"))

import evaluate_sar as ev  # noqa: E402
import sar_datasets as sd  # noqa: E402

from app.processing import Detection  # noqa: E402


def image(path: Path, size: tuple[int, int] = (64, 48), mode: str = "RGB") -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    if mode == "I;16":
        Image.fromarray(np.arange(size[0] * size[1], dtype=np.uint16).reshape(size[1], size[0])).save(path)
    else:
        Image.new(mode, size, 90).save(path)
    return path


def convert(key: str, src: Path, out: Path, *extra: str) -> dict:
    sd.main(["convert", "--key", key, "--src", str(src), "--out", str(out), "--accept-licence", *extra])
    return json.loads(
        (out / (key if "--name" not in extra else extra[extra.index("--name") + 1]) / "summary.json").read_text()
    )


def labels(root: Path, split: str) -> dict[str, list[list[float]]]:
    return {
        p.stem: [[float(v) for v in line.split()] for line in p.read_text().splitlines()]
        for p in sorted((root / split / "labels").glob("*.txt"))
    }


def test_split_is_by_group_and_stable() -> None:
    splits = {sd.split_of("nomad", f"Actor{i:03d}-a10") for i in range(200)}
    assert splits == {"train", "test"}
    assert sd.split_of("nomad", "Actor001-a10") == sd.split_of("nomad", "Actor001-a10")
    share = sum(sd.split_of("x", f"g{i}") == "test" for i in range(2000)) / 2000
    assert 0.12 < share < 0.18


def test_slug_never_looks_like_a_frame_suffix() -> None:
    assert sd.slug("Actor001_a10") == "Actor001-a10"
    assert not sd.slug("flight_12").endswith("_12")


def test_nomad_classes_from_activity_and_visibility(tmp_path: Path) -> None:
    src = tmp_path / "nomad"
    video = "Actor001_a30"
    for frame in (10, 20, 30, 40):
        image(src / "images" / "Actor001" / video / f"frame_{frame}.jpg")
        label = src / "labels" / "Actor001" / video / f"frame_{frame}.txt"
        label.parent.mkdir(parents=True, exist_ok=True)
        label.write_text("0 0.5 0.5 0.2 0.4\n")
    (src / "annotations").mkdir()
    (src / "annotations" / "annotations.json").write_text(
        json.dumps(
            {
                "images": [{"id": i, "file_name": f"frame_{f}.jpg"} for i, f in enumerate((10, 20, 30, 40))],
                "annotations": [
                    {"image_id": 0, "visibility": 9},
                    {"image_id": 1, "visibility": 2},
                    {"image_id": 2, "visibility": 8},
                    {"image_id": 3, "visibility": 5},
                ],
            }
        )
    )
    (src / "annotations" / "activityLabels.json").write_text(
        json.dumps([{"id": 1, "labels": {"30": {"Walking": [[0, 15]], "Laying": [[25, 35]], "Hiding": [[36, 45]]}}}])
    )
    (src / "annotations" / "activityLabels_waterRoutine.json").write_text(
        json.dumps([{"id": 1, "labels": {"30": {"Drowning": [[38, 42]]}}}])
    )
    summary = convert("nomad", src, tmp_path / "out")
    split = "test" if summary["images"]["test"] else "train"
    assert summary["images"][split] == 4
    root = tmp_path / "out" / "nomad"
    classes = {stem.rsplit("_", 1)[1]: rows[0][0] for stem, rows in labels(root, split).items()}
    # frame 10 walking, 20 visibility 2 → body part, 30 laying, 40 drowning (water routine wins over Hiding)
    assert [classes[k] for k in sorted(classes)] == [0, 3, 1, 2]
    meta = [json.loads(line) for line in (root / split / "meta.jsonl").read_text().splitlines()]
    assert {m["altitude_m"] for m in meta} == {30.0}
    assert all(m["group"] == "Actor001" and m["video"] == "Actor001_a30" for m in meta)


def test_hit_uav_keeps_people_only_and_marks_thermal(tmp_path: Path) -> None:
    src = tmp_path / "hit"
    image(src / "images" / "train" / "0_60_30_0_01609.jpg", (100, 50))
    (src / "normal_json").mkdir()
    (src / "normal_json" / "annotation_train.json").write_text(
        json.dumps(
            {
                "images": [{"id": 1, "file_name": "0_60_30_0_01609.jpg", "width": 100, "height": 50}],
                "annotation": [
                    {"image_id": 1, "category_id": 0, "bbox": [10, 10, 20, 10]},
                    {"image_id": 1, "category_id": 1, "bbox": [50, 20, 30, 20]},
                ],
                "categories": [{"id": 0, "name": "Person"}, {"id": 1, "name": "Car"}],
            }
        )
    )
    convert("hit_uav", src, tmp_path / "out")
    root = tmp_path / "out" / "hit_uav"
    rows = next(iter(labels(root, "train").values()))
    assert rows == [[0.0, 0.2, 0.3, 0.2, 0.2]]
    meta = json.loads((root / "train" / "meta.jsonl").read_text().splitlines()[0])
    assert meta["modality"] == "thermal"
    assert meta["altitude_m"] == 60.0


def test_heridal_voc_and_its_test_folder(tmp_path: Path) -> None:
    src = tmp_path / "heridal"
    image(src / "testImages" / "img_001.jpg", (200, 100))
    (src / "testImages" / "img_001.xml").write_text(
        "<annotation><size><width>200</width><height>100</height></size>"
        "<object><name>human</name><bndbox><xmin>20</xmin><ymin>10</ymin><xmax>40</xmax><ymax>30</ymax></bndbox>"
        "</object></annotation>"
    )
    summary = convert("heridal", src, tmp_path / "out")
    assert summary["images"] == {"train": 0, "test": 1}
    assert summary["boxes"]["test"] == {"person": 1}


def test_generic_yolo_maps_and_drops_classes_and_converts_16_bit(tmp_path: Path) -> None:
    src = tmp_path / "field"
    image(src / "images" / "ex1.png", (32, 32), mode="I;16")
    (src / "labels").mkdir()
    (src / "labels" / "ex1.txt").write_text("0 0.5 0.5 0.2 0.2\n1 0.3 0.3 0.1 0.1\n2 0.7 0.7 0.1 0.1\n")
    summary = convert("yolo", src, tmp_path / "out", "--names", "person_lying,-,person", "--name", "sousse")
    split = "train" if summary["images"]["train"] else "test"
    assert summary["boxes"][split] == {"person_lying": 1, "person": 1}
    stored = next((tmp_path / "out" / "sousse" / split / "images").glob("*.jpg"))
    with Image.open(stored) as handle:
        assert handle.mode == "RGB"
        assert np.asarray(handle).max() > 200  # stretched, not divided into black


def test_unknown_class_is_refused(tmp_path: Path) -> None:
    with pytest.raises(SystemExit):
        sd.main(["convert", "--key", "yolo", "--src", str(tmp_path), "--names", "victim"])


def test_missing_layout_is_a_clear_error(tmp_path: Path) -> None:
    with pytest.raises(SystemExit, match="normal_json"):
        convert("hit_uav", tmp_path, tmp_path / "out")


# ------------------------------------------------------------------------------------------------------ evaluation


def test_tiles_cover_the_frame_with_overlap() -> None:
    grid = ev.tiles(1000, 500, 2)
    assert grid[0] == (0, 0, 1000, 500)
    assert len(grid) == 5
    assert max(t[2] for t in grid) == 1000 and max(t[3] for t in grid) == 500
    assert grid[2][0] < grid[1][2]  # neighbouring tiles overlap


def test_detect_maps_tile_boxes_back_to_the_frame() -> None:
    frame = np.zeros((100, 200, 3), dtype=np.uint8)

    def run(crop: np.ndarray) -> list[Detection]:
        # A box in the middle of every crop.
        return [Detection("person", 0.9, (0.4, 0.4, 0.6, 0.6))]

    found = ev.detect(run, frame, 2)
    assert any(abs(d.box[0] - 0.4) < 1e-6 and abs(d.box[2] - 0.6) < 1e-6 for d in found)  # whole frame
    assert any(d.box[0] < 0.3 for d in found)  # top-left tile, mapped back


def test_match_and_average_precision() -> None:
    truth = np.array([[0.1, 0.1, 0.2, 0.2], [0.5, 0.5, 0.6, 0.6]], dtype=np.float32)
    pred = np.array([[0.1, 0.1, 0.2, 0.2], [0.8, 0.8, 0.9, 0.9], [0.5, 0.5, 0.6, 0.61]], dtype=np.float32)
    scores = np.array([0.9, 0.8, 0.5], dtype=np.float32)
    hits, found = ev.match(pred, scores, truth)
    assert hits.tolist() == [True, False, True]
    assert found.tolist() == pytest.approx([0.9, 0.5])
    # Ranking: hit, miss, hit → precision 1 at recall 0.5, 2/3 at recall 1.
    assert ev.average_precision(scores, hits, 2) == pytest.approx(0.5 * 1 + 0.5 * 2 / 3, abs=1e-4)
    assert ev.average_precision(scores, hits, 0) is None


def test_evaluate_counts_conditions_and_false_boxes(tmp_path: Path) -> None:
    set_dir = tmp_path / "nomad" / "test"
    image(set_dir / "images" / "a_000000.jpg", (416, 416))
    image(set_dir / "images" / "b_000000.jpg", (416, 416))
    (set_dir / "labels").mkdir()
    (set_dir / "labels" / "a_000000.txt").write_text("3 0.5 0.5 0.02 0.02\n")
    (set_dir / "meta.jsonl").write_text(
        json.dumps({"image": "a_000000.jpg", "altitude_m": 90, "visibility": [2], "modality": "rgb"}) + "\n"
    )
    samples = ev.load_set(set_dir)
    predictions = [
        ev.Prediction([Detection("person", 0.7, (0.49, 0.49, 0.51, 0.51))], 416, 416, 0.01),
        ev.Prediction([Detection("person", 0.5, (0.1, 0.1, 0.2, 0.2))], 416, 416, 0.01),
    ]
    result = ev.evaluate(samples, predictions, ["person"], 416)
    assert result["any_person"]["recall@0.45"] == 1.0
    assert result["any_person"]["precision@0.45"] == 0.5
    assert result["false_boxes_per_negative_image"] == 1
    by = result["recall@0.45_by"]
    assert by["altitude"] == {"61-100 m": {"boxes": 1, "recall": 1.0}}
    assert by["visibility"] == {"1-3 (≤30 %)": {"boxes": 1, "recall": 1.0}}
    assert by["size"] == {"8-16 px": {"boxes": 1, "recall": 1.0}}
    assert by["class"] == {"body_part": {"boxes": 1, "recall": 1.0}}
    assert "per_class" in result and result["per_class"]["person"]["boxes"] == 0


# ------------------------------------------------------------------------------------------------------ trainer loop


def test_trainer_set_weighs_confirmed_images_and_keeps_task_classes(tmp_path: Path) -> None:
    import from_manifest as fm

    source = image(tmp_path / "frame.jpg", (80, 60))
    manifest = {
        "manifest": [
            {
                "id": "0b8f6a2e-0000-4000-8000-000000000001",
                "url": "x",
                "confirmed": True,
                "boxes": [
                    {"label": "person_lying", "box": [0.1, 0.2, 0.3, 0.4]},
                    {"label": "fire", "box": [0, 0, 1, 1]},
                ],
            },
            {"id": "../../etc", "url": "y", "confirmed": False, "boxes": []},
            {"id": "broken", "url": "z", "boxes": []},
        ]
    }

    def fetch(url: str) -> bytes:
        if url == "z":
            raise OSError("link expired")
        return source.read_bytes()

    counts = fm.write_set(manifest, fm.TASKS["victims"], tmp_path / "set", 3, fetch)
    assert counts == {"images": 2, "confirmed": 1, "boxes": 1, "skipped": 1}
    names = sorted(p.name for p in (tmp_path / "set" / "images").iterdir())
    assert names == ["------etc_0.jpg"] + [f"0b8f6a2e-0000-4000-8000-000000000001_{k}.jpg" for k in range(3)]
    label = (tmp_path / "set" / "labels" / "0b8f6a2e-0000-4000-8000-000000000001_2.txt").read_text()
    assert label == "1 0.200000 0.300000 0.200000 0.200000"  # fire is not a victim class: dropped


def test_heridal_follows_voc_imagesets_and_keeps_empty_xml_as_negative(tmp_path: Path) -> None:
    src = tmp_path / "heridal"
    for name in ("a_1", "b_2", "c_3"):
        image(src / "JPEGImages" / f"{name}.jpg", (200, 100))
    voc = "<annotation><size><width>200</width><height>100</height></size>{}</annotation>"
    # This export writes xmax before ymin.
    person = (
        "<object><name>person</name><bndbox><xmin>2</xmin><xmax>40</xmax><ymin>1</ymin><ymax>30</ymax></bndbox>"
        "</object>"
    )
    (src / "Annotations").mkdir()
    (src / "Annotations" / "a_1.xml").write_text(voc.format(person))
    (src / "Annotations" / "b_2.xml").write_text(voc.format(""))
    (src / "ImageSets" / "Main").mkdir(parents=True)
    (src / "ImageSets" / "Main" / "test.txt").write_text("b_2\n")
    summary = convert("heridal", src, tmp_path / "out")
    assert summary["images"] == {"train": 1, "test": 1}  # c_3 has no XML: left out
    assert summary["boxes"] == {"train": {"person": 1}, "test": {}}


def test_c2a_lying_pose_and_rgba(tmp_path: Path) -> None:
    src = tmp_path / "c2a"
    image(src / "train" / "images" / "scene1.png", (40, 40), mode="RGBA")
    (src / "train" / "labels").mkdir()
    (src / "train" / "labels" / "scene1.txt").write_text("0 0.5 0.5 0.1 0.1\n0 0.2 0.2 0.1 0.1\n")
    (src / "All labels with Pose info").mkdir()
    (src / "All labels with Pose info" / "scene1.txt").write_text("0 0.5 0.5 0.1 0.1 2\n0 0.2 0.2 0.1 0.1 4\n")
    summary = convert("c2a", src, tmp_path / "out")
    assert summary["images"] == {"train": 1, "test": 0}
    assert summary["boxes"]["train"] == {"person_lying": 1, "person": 1}


def test_wisard_sensors_of_one_flight_share_a_group(tmp_path: Path) -> None:
    src = tmp_path / "wisard"
    for folder, frame in (("210417_MtErie_Enterprise_IR_0004", 1), ("210417_MtErie_Enterprise_VIS_0003", 0)):
        path = image(src / folder / f"frame_{frame:05d}.jpg")
        path.with_suffix(".txt").write_text("0 0.5 0.5 0.1 0.1\n")
    convert("wisard", src, tmp_path / "out")
    metas = [
        json.loads(line)
        for split in ("train", "test")
        for line in (tmp_path / "out" / "wisard" / split / "meta.jsonl").read_text().splitlines()
    ]
    assert {m["group"] for m in metas} == {"210417-MtErie-Enterprise"}
    assert sorted(m["modality"] for m in metas) == ["rgb", "thermal"]


def test_layouts_as_found_in_the_real_downloads(tmp_path: Path) -> None:
    """HIT-UAV writes "filename" and grey JPEGs; a third of HERIDAL's XMLs have no <size>; C2A keeps its pose
    labels in "All labels with Pose information/labels/"."""
    hit = tmp_path / "hit"
    image(hit / "normal_json" / "train" / "1_60_30_0_00001.jpg", (100, 50), mode="L")
    (hit / "normal_json" / "annotations").mkdir(parents=True)
    (hit / "normal_json" / "annotations" / "train.json").write_text(
        json.dumps(
            {
                "images": [{"id": 0, "filename": "1_60_30_0_00001.jpg", "width": 100, "height": 50}],
                "annotation": [{"image_id": 0, "category_id": 0, "bbox": [10, 10, 20, 10]}],
                "categories": [{"id": 0, "name": "Person"}],
            }
        )
    )
    assert convert("hit_uav", hit, tmp_path / "out")["boxes"]["train"] == {"person": 1}
    written = next((tmp_path / "out" / "hit_uav" / "train" / "images").glob("*.jpg"))
    with Image.open(written) as opened:
        assert opened.mode == "RGB"

    heridal = tmp_path / "heridal"
    image(heridal / "testImages" / "X_0001.jpg", (200, 100))
    (heridal / "testImages" / "X_0001.xml").write_text(
        "<annotation><object><name>person</name><bndbox><xmin>20</xmin><xmax>40</xmax><ymin>10</ymin>"
        "<ymax>30</ymax></bndbox></object></annotation>"
    )
    assert convert("heridal", heridal, tmp_path / "out")["boxes"] == {"train": {}, "test": {"person": 1}}

    c2a = tmp_path / "c2a"
    image(c2a / "train" / "images" / "flood_image0001_0.png", (40, 40), mode="RGBA")
    (c2a / "train" / "labels").mkdir()
    (c2a / "train" / "labels" / "flood_image0001_0.txt").write_text("0 0.5 0.5 0.1 0.1\n")
    (c2a / "All labels with Pose information" / "labels").mkdir(parents=True)
    (c2a / "All labels with Pose information" / "labels" / "flood_image0001_0.txt").write_text("0 0.5 0.5 0.1 0.1 2\n")
    assert convert("c2a", c2a, tmp_path / "out")["boxes"]["train"] == {"person_lying": 1}


def test_box_validation_counts_boxes_not_images() -> None:
    """The epoch is picked on box AP50: a duplicate is removed, a box off its target is a false positive."""
    pytest.importorskip("torch")
    import train

    truth = np.array([[10, 10, 50, 50], [100, 100, 140, 140]], dtype=np.float32)
    boxes = np.array([[10, 10, 50, 50], [12, 12, 50, 50], [200, 200, 240, 240]], dtype=np.float32)
    scores, hits = train.image_matches(boxes, np.array([0.9, 0.8, 0.7], dtype=np.float32), truth)
    assert scores.tolist() == pytest.approx([0.9, 0.7])  # the near-duplicate went with NMS
    assert hits.tolist() == [True, False]
    assert train.average_precision(scores, hits, total=2) == pytest.approx(0.5)  # one of two people found
    assert train.average_precision(np.zeros(0), np.zeros(0, dtype=bool), total=2) == 0.0


def test_box_validation_scores_a_model_by_its_boxes(tmp_path: Path) -> None:
    """A model that puts every box on its person scores 1; the same boxes shifted off score 0, although the
    image-level score (somebody in the image) is 1 for both."""
    torch = pytest.importorskip("torch")
    import train

    train.configure(("person", "person_lying"), 64)
    Image.new("RGB", (64, 64), (90, 120, 90)).save(tmp_path / "a_000000.jpg")
    truth = np.array([[0, 0.125, 0.125, 0.375, 0.375], [1, 0.5, 0.5, 0.875, 0.75]], dtype=np.float32)
    samples = [(tmp_path / "a_000000.jpg", truth)]

    class Fixed(torch.nn.Module):
        def __init__(self, shift: float) -> None:
            super().__init__()
            self.head = torch.nn.Module()
            self.shift = shift

        def forward(self, batch: object) -> object:
            rows = [[16 + self.shift, 16, 16, 16, 1, 0.9, 0], [44 + self.shift, 40, 24, 16, 1, 0, 0.8]]
            return torch.tensor([rows], dtype=torch.float32)

    try:
        assert train.validate(Fixed(0), samples, "cpu", "box") == {"ap_person": 1.0, "ap_person_lying": 1.0, "map": 1.0}
        assert train.validate(Fixed(30), samples, "cpu", "box")["map"] == 0.0
        assert train.validate(Fixed(30), samples, "cpu", "image")["map"] == 1.0
    finally:
        train.configure(("fire", "smoke"), 416)


def test_nomad_as_released_annotations_json_boxes_percent_visibility_and_flat_tn(tmp_path: Path) -> None:
    """The released NOMAD: image zips without labels/, annotations.json as a Detectron2 list whose image_id is the
    file name and whose visibility is a percentage string, and TN.zip as one flat folder of empty frames."""
    src = tmp_path / "nomad"
    for name in ("Actor001_a10_f0001.jpg", "Actor001_a10_f0002.jpg"):
        image(src / "images" / "Actor001" / "Actor001_a10" / name, (100, 50))
    image(src / "images" / "TN" / "Actor001_a30_TN.jpg", (100, 50))
    (src / "annotations").mkdir()
    record = {"height": 50, "width": 100, "bbox_mode": 1}
    (src / "annotations" / "annotations.json").write_text(
        json.dumps(
            [
                {
                    **record,
                    "file_name": "Actor001_a10_f0001.jpg",
                    "image_id": "Actor001_a10_f0001.jpg",
                    "annotations": [{"bbox": [10, 10, 20, 10], "category_id": 0, "visibility": "100"}],
                },
                {
                    **record,
                    "file_name": "Actor001_a10_f0002.jpg",
                    "image_id": "Actor001_a10_f0002.jpg",
                    "annotations": [{"bbox": [10, 10, 20, 10], "category_id": 0, "visibility": "20"}],
                },
            ]
        )
    )
    summary = convert("nomad", src, tmp_path / "out")
    boxes = {**summary["boxes"]["train"], **summary["boxes"]["test"]}
    assert boxes == {"person": 1, "body_part": 1}
    metas = [
        json.loads(line)
        for split in ("train", "test")
        for line in (tmp_path / "out" / "nomad" / split / "meta.jsonl").read_text().splitlines()
    ]
    assert [m["group"] for m in metas] == ["Actor001"] * 3  # one actor, one side of the split
    assert sorted(m["video"] for m in metas) == ["Actor001_a10", "Actor001_a10", "Actor001_a30"]
    assert sorted(v for m in metas for v in (m["visibility"] or [])) == [2, 10]
    assert {m["altitude_m"] for m in metas} == {10.0, 30.0}


def test_wisard_full_archive_folder_names_and_counted_flights(tmp_path: Path) -> None:
    """The full WiSARD archive: folders ``…_VIS``, ``…_FLIR_IR_1`` (FLIR is the camera), and sequences that ship
    only a count.txt ("number of humans: 0"): the count is not reliable (people are visible in some of them), so
    their images are unknown and left out, never used as negatives."""
    src = tmp_path / "wisard"
    path = image(src / "200321_Baker_Phantom_VIS" / "DJI_0001_00000000.jpg")
    path.with_suffix(".txt").write_text("0 0.5 0.5 0.1 0.1\n")
    path = image(src / "200704_Baker_FLIR_IR_1" / "FLIR_0001.jpg")
    path.with_suffix(".txt").write_text("0 0.5 0.5 0.1 0.1\n")
    image(src / "210812_Hannegan_Enterprise_VIS_0053" / "DJI_0053_00000000.jpg")
    (src / "210812_Hannegan_Enterprise_VIS_0053" / "count.txt").write_text("number of humans: 0\n number of images: 1")
    image(src / "200717_Mission_FLIR_VIS" / "unlabelled.jpg")  # no label, no count.txt: unknown, left out
    summary = convert("wisard", src, tmp_path / "out")
    assert summary["images"]["train"] + summary["images"]["test"] == 2
    metas = [
        json.loads(line)
        for split in ("train", "test")
        for line in (tmp_path / "out" / "wisard" / split / "meta.jsonl").read_text().splitlines()
    ]
    by_group = {m["group"]: m["modality"] for m in metas}
    assert by_group == {
        "200321-Baker-Phantom": "rgb",
        "200704-Baker-FLIR": "thermal",
    }


def test_nomad_activity_tolerates_the_released_typos(tmp_path: Path) -> None:
    """activityLabels.json has ["0174.0334"], ["0876", "1320}"], ["3010", "2026"] and ["0728"] among its ranges."""
    (tmp_path / "activityLabels.json").write_text(
        json.dumps(
            [
                {
                    "id": 13,
                    "labels": {
                        "90": {
                            "Hiding": [["0174.0334"], ["0524", "0522"]],
                            "Walking": [["0900", "0901}"]],
                            "Laying": [["0728"]],
                        }
                    },
                }
            ]
        )
    )
    activity = sd.nomad_activity(tmp_path)
    assert activity[("Actor013_a90", 174)] == activity[("Actor013_a90", 334)] == "hiding"
    assert activity[("Actor013_a90", 523)] == "hiding"
    assert activity[("Actor013_a90", 728)] == "laying"
    assert activity[("Actor013_a90", 901)] == "walking"
    assert ("Actor013_a90", 729) not in activity


def test_tile_dataset_cuts_frames_keeps_visible_boxes_and_groups(tmp_path: Path) -> None:
    """tile_dataset.py: a 3000 x 1500 frame in 1280 tiles (20 % overlap): the box lands in the tiles that hold at
    least half of it, normalised to the tile, body_part (3) relabelled as person (0); empty tiles follow the share."""
    import tile_dataset as td

    assert td.grid(3000, 1280, 0.2) == [0, 860, 1720]
    assert td.grid(1000, 1280, 0.2) == [0]
    src = tmp_path / "split"
    image(src / "images" / "nomad-Actor001_000007.jpg", (3000, 1500))
    (src / "labels").mkdir()
    # a 100 x 200 px box at x 100-200, y 100-300: only in the left column of tiles
    (src / "labels" / "nomad-Actor001_000007.txt").write_text(
        f"3 {150 / 3000} {200 / 1500} {100 / 3000} {200 / 1500}\n"
    )
    options = {"size": 1280, "overlap": 0.2, "min_visible": 0.5, "negatives": 0.0, "relabel": {3: 0}, "quality": 90}
    summary = td.tile_split(src, tmp_path / "tiles", options)
    assert summary["frames"] == 1
    assert summary["empty_tiles"] == 0
    assert summary["boxes_by_class_id"] == {"0": 1}  # one tile row of 2 (1500 high: y 0 and 220): only y 0 holds it
    names = sorted(p.stem for p in (tmp_path / "tiles" / "images").glob("*.jpg"))
    assert names == ["nomad-Actor001_00000700"]
    line = (tmp_path / "tiles" / "labels" / "nomad-Actor001_00000700.txt").read_text().split()
    assert line[0] == "0"
    assert [round(float(v), 4) for v in line[1:]] == [
        round(150 / 1280, 4),
        round(200 / 1280, 4),
        round(100 / 1280, 4),
        round(200 / 1280, 4),
    ]
    with Image.open(tmp_path / "tiles" / "images" / "nomad-Actor001_00000700.jpg") as tile:
        assert tile.size == (1280, 1280)
    every = td.tile_split(src, tmp_path / "all", {**options, "negatives": 1.0})
    assert every["tiles"] == 6 and every["empty_tiles"] == 5


def test_test_groups_pins_groups_to_the_test_split(tmp_path: Path) -> None:
    """--test-groups puts the named groups in test whatever the hash says (a water actor kept for measurement)."""
    src = tmp_path / "field"
    for folder in ("flightA", "flightB", "flightC"):
        image(src / folder / "img_000001.jpg").with_suffix(".txt").write_text("0 0.5 0.5 0.1 0.1\n")
    summary = convert("yolo", src, tmp_path / "out", "--name", "ex", "--test-groups", "ex-flightB,ex-flightC")
    metas = {
        json.loads(line)["group"]: split
        for split in ("train", "test")
        for line in (tmp_path / "out" / "ex" / split / "meta.jsonl").read_text().splitlines()
    }
    assert metas["ex-flightB"] == metas["ex-flightC"] == "test"
    assert summary["images"]["test"] >= 2
