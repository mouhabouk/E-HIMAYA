"""The GPU trainer of the training centre (docs/learning.md §3): closes the loop "images that reach the platform →
local training → measured candidate → committee".

1. Downloads the anonymised image manifest of a training job (``GET /learning/datasets/{task}``, links valid six
   hours): the verified images of the media library with the boxes the detector drew and whether the operator
   confirmed them (the 3-of-5 confirmation, or a correction in the screens).
2. Writes them as a YOLO set. Confirmed images are written ``--confirmed-weight`` times (3, as for the texts:
   a confirmed label weighs more than the detector's own guess); copies share the image's group, so they never
   straddle the validation split.
3. Runs ``train.py`` on that set plus the reference sets given after ``--`` (the public datasets the current
   version was trained on, so that the new version does not forget them), from the given weights.
4. Exports ONNX (``export_onnx.py``) and measures the candidate on the fixed test sets (``--test``):
   ``eval/evaluate_sar.py`` for the victim detector, ``eval/evaluate_yolo.py`` for fire and smoke.
5. Sends the figures to ``POST /learning/jobs/{id}/trainer-result``. Nothing is installed: the administrator
   installs a new version after the committee's decision (model card, AI-01); until then it stays in the shadow.

Nothing leaves the platform: the API, the GPU machine and the files are all on premises.

    set EHIMAYA_TOKEN=<token of a national AI administrator>
    PYTHONPATH=<YOLOX checkout> python training/from_manifest.py --api https://ehimaya.local/api --task victims \\
        --job 6f0c… --weights work/sar-run/best.pth --work work/loop --test work/sar/nomad/test \\
        -- --yolo work/sar/nomad/train:person,person_lying,person_in_water,body_part --size 640 --zoom 0.5 \\
        --epochs 20 --device cuda
"""

from __future__ import annotations

import argparse
import io
import json
import os
import re
import subprocess
import sys
import tempfile
import urllib.request
from pathlib import Path
from typing import Any

from PIL import Image

HERE = Path(__file__).resolve().parent
VISION = HERE.parent
sys.path.insert(0, str(HERE))

from sar_datasets import SAR_CLASSES  # noqa: E402

TASKS: dict[str, tuple[str, ...]] = {"fire_smoke": ("fire", "smoke"), "victims": SAR_CLASSES}


def request(url: str, token: str, body: dict[str, Any] | None = None, timeout: int = 300) -> bytes:
    data = json.dumps(body).encode() if body is not None else None
    headers = {"Authorization": f"Bearer {token}", "User-Agent": "ehimaya-trainer"}
    if data is not None:
        headers["Content-Type"] = "application/json"
    req = urllib.request.Request(url, data=data, headers=headers, method="POST" if data else "GET")  # noqa: S310
    with urllib.request.urlopen(req, timeout=timeout) as response:  # noqa: S310
        return bytes(response.read())


def safe_id(value: str) -> str:
    """Media ids are UUIDs; anything else is reduced to a safe file name."""
    return re.sub(r"[^A-Za-z0-9-]", "-", value)[:80] or "x"


def write_set(manifest: dict[str, Any], classes: tuple[str, ...], out: Path, weight: int, fetch: Any) -> dict[str, int]:
    """Images + YOLO labels of the manifest; returns counts. ``fetch(url) -> bytes`` downloads one image."""
    images, labels = out / "images", out / "labels"
    images.mkdir(parents=True, exist_ok=True)
    labels.mkdir(parents=True, exist_ok=True)
    counts = {"images": 0, "confirmed": 0, "boxes": 0, "skipped": 0}
    for item in manifest.get("manifest", []):
        name = safe_id(str(item["id"]))
        rows = []
        for box in item.get("boxes", []):
            if box.get("label") not in classes:
                continue
            x1, y1, x2, y2 = (min(max(float(v), 0.0), 1.0) for v in box["box"][:4])
            if x2 > x1 and y2 > y1:
                rows.append(
                    f"{classes.index(box['label'])} {(x1 + x2) / 2:.6f} {(y1 + y2) / 2:.6f} {x2 - x1:.6f} {y2 - y1:.6f}"
                )
        cached = images / f"{name}_0.jpg"
        if not cached.exists():
            try:
                payload = fetch(item["url"])
                with Image.open(io.BytesIO(payload)) as image:
                    image.convert("RGB").save(cached, quality=95)
            except (OSError, ValueError) as exc:  # expired link, broken file: the image is skipped, not the job
                print(f"skip {name}: {type(exc).__name__}", flush=True)
                counts["skipped"] += 1
                continue
        copies = weight if item.get("confirmed") else 1
        for k in range(copies):
            target = images / f"{name}_{k}.jpg"
            if k and not target.exists():
                try:
                    os.link(cached, target)
                except OSError:
                    target.write_bytes(cached.read_bytes())
            (labels / f"{name}_{k}.txt").write_text("\n".join(rows), encoding="utf-8")
        counts["images"] += 1
        counts["confirmed"] += bool(item.get("confirmed"))
        counts["boxes"] += len(rows)
    return counts


def run(command: list[str]) -> None:
    print("$ " + " ".join(command), flush=True)
    subprocess.run(command, check=True)


def evaluate(task: str, model: Path, classes: tuple[str, ...], size: int, tests: list[Path], work: Path) -> dict:
    if not tests:
        return {}
    out = work / "evaluation.json"
    if task == "victims":
        command = [sys.executable, str(VISION / "eval" / "evaluate_sar.py"), "--model", str(model)]
        command += ["--labels", ",".join(classes), "--size", str(size), "--out", str(out)]
        for test in tests:
            command += ["--dir", str(test)]
        run(command)
        result = json.loads(out.read_text(encoding="utf-8"))
        overall = result.get("all") or next(iter(result["sets"].values()))
        return {"map50": overall["any_person"]["ap50"], "evaluation": result}
    # Fire and smoke: the service's own evaluation, on a temporary models folder holding only the candidate.
    figures: dict[str, Any] = {}
    with tempfile.TemporaryDirectory() as tmp:
        target = Path(tmp) / "fire-smoke"
        target.mkdir()
        (target / "model.onnx").write_bytes(model.read_bytes())
        manifest = {
            "name": "candidate",
            "version": "0",
            "license": "Apache-2.0",
            "format": "yolox",
            "input_size": [size, size],
            "labels": list(classes),
        }
        (target / "manifest.json").write_text(json.dumps(manifest), encoding="utf-8")
        env = {**os.environ, "VISION_MODELS_DIR": tmp, "VISION_ENABLED_MODELS": '["fire-smoke"]'}
        for test in tests:
            out = work / f"evaluation-{test.parent.name}.json"
            command = [sys.executable, str(VISION / "eval" / "evaluate_yolo.py"), "--dir", str(test)]
            command += ["--classes", ",".join(classes), "--json", str(out)]
            print("$ " + " ".join(command), flush=True)
            subprocess.run(command, check=True, env=env)
            figures[test.parent.name] = json.loads(out.read_text(encoding="utf-8"))
    aps = [v[c]["ap50"] for v in figures.values() for c in classes if c in v]
    return {"map50": round(sum(aps) / len(aps), 4) if aps else None, "evaluation": figures}


def main(argv: list[str] | None = None) -> None:
    argv = sys.argv[1:] if argv is None else argv
    split = argv.index("--") if "--" in argv else len(argv)
    own, train_args = argv[:split], argv[split + 1 :]
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--api", required=True, help="base URL of the core API")
    parser.add_argument("--task", choices=sorted(TASKS), required=True)
    parser.add_argument("--job", help="training job id: the figures are sent to it at the end")
    parser.add_argument("--weights", type=Path, required=True, help="starting weights (COCO or the current best)")
    parser.add_argument("--work", type=Path, required=True)
    parser.add_argument("--test", type=Path, action="append", default=[], help="fixed held-out test set (YOLO)")
    parser.add_argument("--confirmed-weight", type=int, default=3)
    parser.add_argument("--size", type=int, default=None, help="input size (default 416, or as given after --)")
    parser.add_argument("--manifest", type=Path, help="use a manifest file already downloaded")
    parser.add_argument("--dry-run", action="store_true", help="download and write the set, do not train")
    args = parser.parse_args(own)
    token = os.environ.get("EHIMAYA_TOKEN", "")
    if not token and not args.manifest:
        sys.exit("set EHIMAYA_TOKEN (a national AI administrator's token)")
    classes = TASKS[args.task]
    api = args.api.rstrip("/")
    args.work.mkdir(parents=True, exist_ok=True)

    if args.manifest:
        manifest = json.loads(args.manifest.read_text(encoding="utf-8"))
    else:
        manifest = json.loads(request(f"{api}/learning/datasets/{args.task}", token))
        (args.work / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False), encoding="utf-8")
    data = args.work / "set"
    counts = write_set(manifest, classes, data, args.confirmed_weight, lambda url: request(url, token, timeout=120))
    print(f"set: {counts}", flush=True)
    if args.dry_run:
        return

    size = args.size or (int(train_args[train_args.index("--size") + 1]) if "--size" in train_args else 416)
    run_dir = args.work / "run"
    command = [sys.executable, str(HERE / "train.py"), "--classes", ",".join(classes), "--weights", str(args.weights)]
    command += ["--out", str(run_dir), "--yolo", f"{data}:{','.join(classes)}"]
    if "--size" not in train_args:
        command += ["--size", str(size)]
    if "--val-fraction" not in train_args:
        command += ["--val-fraction", "0.1"]
    if "--val-metric" not in train_args and args.task == "victims":
        command += ["--val-metric", "box"]  # nearly every image holds somebody: image-level AP ranks nothing
    run(command + train_args)
    best = run_dir / "best.pth" if (run_dir / "best.pth").exists() else run_dir / "final.pth"
    model = args.work / f"{args.task}-candidate.onnx"
    run([sys.executable, str(HERE / "export_onnx.py"), "--checkpoint", str(best), "--out", str(model)])

    history = [
        json.loads(line)
        for line in (run_dir / "history.jsonl").read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    best_epoch = max(history, key=lambda h: h.get("map", -1)) if history else {}
    metrics: dict[str, Any] = {"set": counts, "validation": best_epoch}
    metrics.update(evaluate(args.task, model, classes, size, args.test, args.work))
    (args.work / "metrics.json").write_text(json.dumps(metrics, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps({k: v for k, v in metrics.items() if k != "evaluation"}, ensure_ascii=False, indent=2))
    if args.job:
        name = f"{args.task}-candidate ({model.name})"
        request(f"{api}/learning/jobs/{args.job}/trainer-result", token, {"model": name, "metrics": metrics})
        print(f"figures sent to job {args.job}")


if __name__ == "__main__":
    main()
