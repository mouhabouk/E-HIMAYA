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


def publish(root: Path, channel: str = "stable", days: int = 30, with_backup: bool = False, events: list[dict] | None = None) -> dict:
    """``with_backup``: sign with the backup key; ``events``: the key events of a rotation (``rotate``), added after
    those of the earlier catalogues, which every catalogue keeps."""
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
    prev_doc = json.loads((out / "catalogue.json").read_text()) if (out / "catalogue.json").exists() else {}
    key_events = (prev_doc.get("key_events") or []) + (events or [])  # never dropped: late platforms replay them
    if key_events:
        doc["key_events"] = key_events
    key = root / "keys" / ("store-backup.key" if with_backup else "store-signing.key")
    if not key.exists():
        raise SystemExit(f"no signing key {key.name}: run 'python -m ehimaya keygen' first (on the publishing machine only)")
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


def rotate(root: Path, stolen: str, channel: str = "stable", days: int = 30) -> dict:
    """One of the two store keys is lost or stolen: the other one revokes it and endorses its replacement, made here
    in the same files; the stolen pair goes to ``keys/revoked/``. Publishes the catalogue that tells every platform."""
    import shutil

    from ehimaya.store import endorse, key_id, keygen
    keys = root / "keys"
    pairs = {"signing": ("store-signing.key", "store.pub"), "backup": ("store-backup.key", "store-backup.pub")}
    ids = {name: key_id((keys / pub).read_bytes()) for name, (_, pub) in pairs.items() if (keys / pub).exists()}
    which = next((n for n, k in ids.items() if k == stolen), None)
    if which is None:
        raise SystemExit(f"{stolen} is none of the two store keys ({', '.join(f'{n}: {k}' for n, k in ids.items())})")
    other = "backup" if which == "signing" else "signing"
    if other not in ids or not (keys / pairs[other][0]).exists():
        raise SystemExit(f"the {other} key is needed to revoke the {which} key: without it every platform must be given a new store.pub by hand")
    (keys / "revoked").mkdir(exist_ok=True)
    for f in pairs[which]:
        if (keys / f).exists():
            shutil.move(str(keys / f), str(keys / "revoked" / f"{stolen}-{f}"))
    new = keygen(keys, backup=(which == "backup"))
    event = endorse((keys / pairs[which][1]).read_bytes(), (keys / pairs[other][0]).read_bytes())
    res = publish(root, channel, days, with_backup=(other == "backup"), events=[{"revoke": stolen}, event])
    return {**res, "revoked": stolen, "new_key": new["key_id"], "new_key_file": new["private"], "signed_by": other}


def add_backup(root: Path, channel: str = "stable", days: int = 30) -> dict:
    """Make the backup key and introduce it to every platform: the signing key endorses it in the next catalogue (a
    platform installed with only ``store.pub`` learns it there)."""
    from ehimaya.store import endorse, keygen
    keys = root / "keys"
    new = keygen(keys, backup=True)
    event = endorse((keys / "store-backup.pub").read_bytes(), (keys / "store-signing.key").read_bytes())
    return {**publish(root, channel, days, events=[event]), "backup_key": new["key_id"], "backup_key_file": new["private"]}

