#!/usr/bin/env python3
"""Fills and checks the local mirror of the Docker images (scripts/install/19-image-mirror.sh, guide §13.5).

Usage: image-mirror.py list|warm|check [--registry http://127.0.0.1:5000]

- list:  the images pinned by digest in infra/compose*.yml, Docker Hub ones first, then the others (not mirrored).
- warm:  reads every Docker Hub image through the mirror, its manifests and every blob of this server's platform, so
         the mirror (a pull-through cache, proxy.ttl 0) keeps all of it. A `docker pull` alone is not enough: Docker
         skips the layers it already has, and the mirror then never stores them.
- check: asks the mirror for every manifest and blob, without the internet in the way when the mirror is offline;
         exit 1 if one is missing.

Standard library only, so it runs on a bare server. No secret is read or printed.
"""

import json
import platform
import re
import sys
import urllib.error
import urllib.request
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
ACCEPT = (
    "application/vnd.oci.image.index.v1+json, application/vnd.docker.distribution.manifest.list.v2+json, "
    "application/vnd.oci.image.manifest.v1+json, application/vnd.docker.distribution.manifest.v2+json"
)
INDEXES = {
    "application/vnd.oci.image.index.v1+json",
    "application/vnd.docker.distribution.manifest.list.v2+json",
}
# The mirror is on this server: never through an HTTP proxy of the environment.
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))
IMAGE = re.compile(r"^\s*image:\s*[\"']?([^\s\"'#]+@sha256:[0-9a-f]{64})", re.MULTILINE)


def pinned_images() -> list[str]:
    found: set[str] = set()
    for f in sorted((ROOT / "infra").glob("compose*.yml")):
        found.update(IMAGE.findall(f.read_text(encoding="utf-8")))
    return sorted(found)


def split(ref: str) -> tuple[str, str, str]:
    """name[:tag]@digest -> (registry, repository, digest); Docker Hub official images live under library/."""
    name, digest = ref.split("@", 1)
    first, _, rest = name.partition("/")
    if rest and ("." in first or ":" in first or first == "localhost"):
        registry, path = first, rest
    else:
        registry, path = "docker.io", name
    path = re.sub(r":[^/]+$", "", path)
    if registry == "docker.io" and "/" not in path:
        path = f"library/{path}"
    return registry, path, digest


def arch() -> str:
    machine = platform.machine().lower()
    return {"x86_64": "amd64", "aarch64": "arm64", "arm64": "arm64"}.get(
        machine, machine
    )


def fetch(url: str, accept: str | None = None, head: bool = False) -> tuple[str, bytes]:
    req = urllib.request.Request(url, method="HEAD" if head else "GET")
    if accept:
        req.add_header("Accept", accept)
    with OPENER.open(req, timeout=600) as resp:
        kind = resp.headers.get("Content-Type", "").split(";")[0]
        if head:
            return kind, b""
        if accept:
            return kind, resp.read()
        while resp.read(
            1 << 20
        ):  # a blob: read through (the mirror stores it), keep nothing
            pass
        return kind, b""


def walk(registry: str, repo: str, digest: str, head: bool) -> int:
    """Reads (or, with head, asks for) the manifest, the platform manifest and its blobs; returns the missing count."""
    base = f"{registry.rstrip('/')}/v2/{repo}"
    missing = 0
    try:
        kind, body = fetch(f"{base}/manifests/{digest}", ACCEPT)
    except (urllib.error.URLError, TimeoutError) as e:
        print(f"  ✖ {repo}@{digest[:19]}: {e}")
        return 1
    manifests = [json.loads(body)]
    if kind in INDEXES or "manifests" in manifests[0]:
        wanted = [
            m["digest"]
            for m in manifests[0]["manifests"]
            if m.get("platform", {}).get("os") == "linux"
            and m.get("platform", {}).get("architecture") == arch()
        ]
        manifests = []
        for d in wanted:
            try:
                manifests.append(json.loads(fetch(f"{base}/manifests/{d}", ACCEPT)[1]))
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"  ✖ {repo}@{d[:19]}: {e}")
                missing += 1
    for m in manifests:
        for blob in [m["config"], *m.get("layers", [])]:
            try:
                fetch(f"{base}/blobs/{blob['digest']}", head=head)
            except (urllib.error.URLError, TimeoutError) as e:
                print(f"  ✖ {repo} blob {blob['digest'][:19]}: {e}")
                missing += 1
    return missing


def main() -> int:
    args = sys.argv[1:]
    mode = args[0] if args else "list"
    registry = (
        args[args.index("--registry") + 1]
        if "--registry" in args
        else "http://127.0.0.1:5000"
    )
    hub = [r for r in pinned_images() if split(r)[0] == "docker.io"]
    other = [r for r in pinned_images() if split(r)[0] != "docker.io"]
    if mode == "list":
        print("\n".join(hub))
        for r in other:
            print(
                f"# {r}  (outside Docker Hub: not mirrored, kept on the server, §13.5)"
            )
        return 0
    if mode not in ("warm", "check"):
        print(
            "usage: image-mirror.py list|warm|check [--registry URL]", file=sys.stderr
        )
        return 2
    missing = 0
    for ref in hub:
        _, repo, digest = split(ref)
        print(f"{'warm' if mode == 'warm' else 'check'} {ref.split('@')[0]}")
        missing += walk(registry, repo, digest, head=mode == "check")
    for r in other:
        print(f"# {r.split('@')[0]}: outside Docker Hub, not mirrored (§13.5)")
    print(f"{len(hub)} images, {missing} missing")
    return 1 if missing else 0


if __name__ == "__main__":
    raise SystemExit(main())
