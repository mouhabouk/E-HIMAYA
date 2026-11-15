"""Brings a folder of the Office's archive into the trial space of the training centre (docs/learning.md §7).

One sub-folder per intervention: the tool opens one batch per sub-folder (its name is the intervention) for the
training and the kind of material given, then sends each file the way the browser does
(``POST /learning/archive/batches/{id}/files``). The platform checks each file from its bytes and never keeps the
same file twice, so a run can be repeated after an interruption. Nothing leaves the Office's network: the API, the
object store and this machine are on premises. No training starts.

    set EHIMAYA_TOKEN=<token of a national system or AI administrator>
    python training/archive_import.py --api https://ehimaya.local/api --task fire_smoke --kind image \\
        --consent "مراسلة 114/2026" D:\\ARCHIVE\\حرائق
    python training/archive_import.py ... --kind video --frame-every 2 D:\\ARCHIVE\\فيديو   # videos
    python training/archive_import.py ... --dry-run D:\\ARCHIVE\\حرائق                        # counts only

Standard library only.
"""

from __future__ import annotations

import argparse
import json
import os
import sys
import urllib.error
import urllib.request
from pathlib import Path
from typing import Any

TYPES = {
    "image": {".jpg": "image/jpeg", ".jpeg": "image/jpeg", ".png": "image/png", ".webp": "image/webp"},
    "video": {".mp4": "video/mp4", ".mov": "video/quicktime", ".webm": "video/webm", ".3gp": "video/3gpp"},
}
MAX_BYTES = {"image": 25 * 1024 * 1024, "video": 300 * 1024 * 1024}


def interventions(root: Path, kind: str) -> list[tuple[str, list[Path]]]:
    """The sub-folders of ``root`` with their files of ``kind`` (sorted, hidden files left out)."""
    out = []
    for folder in sorted(p for p in root.iterdir() if p.is_dir() and not p.name.startswith(".")):
        files = sorted(
            f
            for f in folder.rglob("*")
            if f.is_file() and not f.name.startswith(".") and f.suffix.lower() in TYPES[kind]
        )
        if files:
            out.append((folder.name[:120], files))
    return out


class Api:
    def __init__(self, base: str, token: str) -> None:
        self.base = base.rstrip("/") + "/v1/staff/learning/archive"
        self.token = token

    def _call(self, path: str, data: bytes, content_type: str) -> dict[str, Any]:
        request = urllib.request.Request(  # noqa: S310 - the platform's own address, given by the administrator
            self.base + path,
            data=data,
            method="POST",
            headers={"Authorization": f"Bearer {self.token}", "Content-Type": content_type},
        )
        with urllib.request.urlopen(request, timeout=600) as response:  # noqa: S310
            body: dict[str, Any] = json.loads(response.read() or b"{}")
            return body

    def batch(self, body: dict[str, Any]) -> str:
        return str(self._call("/batches", json.dumps(body).encode(), "application/json")["id"])

    def send(self, batch_id: str, path: Path, content_type: str) -> str:
        return str(self._call(f"/batches/{batch_id}/files", path.read_bytes(), content_type)["status"])


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("root", type=Path, help="the archive folder: one sub-folder per intervention")
    parser.add_argument("--api", default="https://ehimaya.local/api")
    parser.add_argument("--task", choices=("fire_smoke", "victims"), required=True)
    parser.add_argument("--kind", choices=("image", "video"), required=True)
    parser.add_argument("--consent", required=True, help="reference of the Office's written consent")
    parser.add_argument("--frame-every", type=int, choices=(1, 2), default=1, help="videos: one frame every N s")
    parser.add_argument("--gouvernorat", type=int, help="INS code of the gouvernorat, when the folder is one")
    parser.add_argument("--dry-run", action="store_true", help="count the files only")
    args = parser.parse_args(argv)

    found = interventions(args.root, args.kind)
    total = sum(len(files) for _, files in found)
    print(f"{len(found)} interventions, {total} files ({args.kind})")
    if args.dry_run:
        for name, files in found:
            print(f"  {name}: {len(files)}")
        return 0
    token = os.environ.get("EHIMAYA_TOKEN")
    if not token:
        print("EHIMAYA_TOKEN is not set", file=sys.stderr)
        return 2
    api = Api(args.api, token)
    counts = {"added": 0, "duplicate": 0, "refused": 0, "too_large": 0}
    for name, files in found:
        body = {"task": args.task, "media_kind": args.kind, "intervention": name, "consent_ref": args.consent}
        if args.kind == "video":
            body["frame_every_s"] = args.frame_every
        if args.gouvernorat:
            body["gouvernorat_code"] = args.gouvernorat
        batch_id = api.batch(body)
        for path in files:
            if path.stat().st_size > MAX_BYTES[args.kind]:
                counts["too_large"] += 1
                continue
            try:
                counts[api.send(batch_id, path, TYPES[args.kind][path.suffix.lower()])] += 1
            except urllib.error.HTTPError as e:
                counts["refused"] += 1
                print(f"  refused {path.name}: {e.code}", file=sys.stderr)
        print(f"  {name}: done")
    print(json.dumps(counts))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
