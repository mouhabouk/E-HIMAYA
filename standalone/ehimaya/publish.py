"""Publishing to the store (development team side).

    python -m ehimaya publish --channel stable

For every system of ``addons_src/`` it zips the folder into ``store/packages/<key>-<version>.zip`` (a version
already published is never rewritten: its bytes and SHA-256 stay as they were), then writes the catalogue of every
published version, with a sequence one higher than the last, and signs it with ``keys/store-signing.key``.
Release notes come from ``addons_src/<key>/CHANGES.toml`` (``["1.1.0"] ar = "..."``) when present.
"""

import datetime as dt
import hashlib
import json
import tomllib
from pathlib import Path

from ehimaya.store import SCHEMA, now, sign, zip_addon


def _ver(v):
    return tuple(int(x) for x in v.split("."))


def publish(root: Path, channel: str = "stable", days: int = 30) -> dict:
    src, out = root / "addons_src", root / "store"
    pk = out / "packages"
    pk.mkdir(parents=True, exist_ok=True)
    new = []
    for d in sorted(p for p in src.iterdir() if (p / "manifest.toml").exists()):
        man = tomllib.loads((d / "manifest.toml").read_text())
        from ehimaya import codecheck
        refused = codecheck.check_addon(d, man["key"])
        if refused:  # the store signs only code the platform would load (ehimaya.codecheck)
            raise SystemExit(f"{man['key']}: the code check refuses:\n  " + "\n  ".join(refused))
        f = pk / f"{man['key']}-{man['version']}.zip"
        data = zip_addon(d)
        if f.exists() and f.read_bytes() != data:
            raise SystemExit(f"{f.name} is already published with other content: raise the version of {man['key']}")
        if not f.exists():
            f.write_bytes(data)
            new.append(f.name)
    addons = {}
    for f in sorted(pk.glob("*.zip")):
        key, version = f.stem.rsplit("-", 1)
        import io, zipfile
        with zipfile.ZipFile(io.BytesIO(f.read_bytes())) as z:
            man = tomllib.loads(z.read("manifest.toml").decode())
            changes = tomllib.loads(z.read("CHANGES.toml").decode()) if "CHANGES.toml" in z.namelist() else {}
        entry = {"version": version, "file": f"packages/{f.name}", "sha256": hashlib.sha256(f.read_bytes()).hexdigest(),
                 "size": f.stat().st_size, "depends": man.get("depends", []), "notes": changes.get(version, {}),
                 "min_platform": man.get("min_platform")}
        a = addons.setdefault(key, {"versions": []})
        a["versions"].append(entry)
        if _ver(version) >= _ver(a.get("version", "0.0.0")):
            a.update({k: man.get(k) for k in ("key", "name", "summary", "category", "block", "tone", "icon", "sequence",
                                               "application", "auto_install", "menu_parent")}, version=version, depends=man.get("depends", []))
    for a in addons.values():
        a["versions"].sort(key=lambda v: _ver(v["version"]))
    platform = publish_platform(root, out)
    prev = json.loads((out / "catalogue.json").read_text()).get("sequence", 0) if (out / "catalogue.json").exists() else 0
    issued = now()
    doc = {"schema": SCHEMA, "publisher": "e-Himaya development team", "channel": channel, "sequence": prev + 1,
           "issued": issued.isoformat(), "expires": (issued + dt.timedelta(days=days)).isoformat(),
           "platform": platform, "addons": sorted(addons.values(), key=lambda a: a.get("sequence") or 0)}
    key = root / "keys" / "store-signing.key"
    if not key.exists():
        raise SystemExit("no signing key: run 'python -m ehimaya keygen' first (on the publishing machine only)")
    (out / "catalogue.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    (out / "catalogue.sig").write_text(json.dumps(sign(doc, key.read_bytes())))
    return {"sequence": doc["sequence"], "systems": len(addons), "new_packages": new}


PLATFORM_FILES = ["ehimaya", "web", "scripts", "deploy", "tools", "eh", "requirements.txt", "requirements-dev.txt",
                  "pyproject.toml", "README.md", "docs"]


def publish_platform(root: Path, out: Path) -> dict:
    """The platform itself (the kernel, the web client, the scripts) as one signed release, like a system: a version
    already published is never rewritten. Returns the releases for the catalogue."""
    import io
    import re
    import tarfile

    init = root / "ehimaya" / "__init__.py"
    if not init.exists():
        return None  # a store of systems only
    version = re.search(r'__version__ = "([^"]+)"', init.read_text()).group(1)
    pdir = out / "platform"
    pdir.mkdir(parents=True, exist_ok=True)
    buf = io.BytesIO()
    with tarfile.open(fileobj=buf, mode="w:gz", format=tarfile.PAX_FORMAT) as tar:
        for name in PLATFORM_FILES:
            base = root / name
            items = [base] if base.is_file() else sorted(p for p in base.rglob("*") if p.is_file())
            for p in items:
                if "__pycache__" in p.parts or p.suffix == ".pyc":
                    continue
                info = tar.gettarinfo(str(p), arcname=p.relative_to(root).as_posix())
                info.mtime, info.uid, info.gid, info.uname, info.gname = 1767225600, 0, 0, "", ""
                with open(p, "rb") as fh:
                    tar.addfile(info, fh)
    f = pdir / f"ehimaya-platform-{version}.tar.gz"
    if not f.exists():
        f.write_bytes(buf.getvalue())  # a release, once published, keeps its bytes
    releases = []
    for g in sorted(pdir.glob("ehimaya-platform-*.tar.gz"), key=lambda g: _ver(g.name[len("ehimaya-platform-"):-7])):
        releases.append({"version": g.name[len("ehimaya-platform-"):-7], "file": f"platform/{g.name}",
                         "sha256": hashlib.sha256(g.read_bytes()).hexdigest(), "size": g.stat().st_size})
    return {"version": releases[-1]["version"], "releases": releases}


def prune(root: Path, keep: int = 3) -> list[str]:
    """Store side: delete the packages older than the ``keep`` newest versions of each system (the catalogue no longer
    offers them; a platform that still runs one keeps its own copy for a rollback)."""
    pk = root / "store" / "packages"
    by = {}
    for f in pk.glob("*.zip"):
        key, version = f.stem.rsplit("-", 1)
        by.setdefault(key, []).append((version, f))
    gone = []
    for key, vs in by.items():
        vs.sort(key=lambda x: _ver(x[0]))
        for version, f in vs[: max(0, len(vs) - keep)]:
            f.unlink()
            gone.append(f.name)
    return gone
