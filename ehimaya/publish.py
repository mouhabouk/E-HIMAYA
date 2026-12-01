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
                 "size": f.stat().st_size, "depends": man.get("depends", []), "notes": changes.get(version, {})}
        a = addons.setdefault(key, {"versions": []})
        a["versions"].append(entry)
        if _ver(version) >= _ver(a.get("version", "0.0.0")):
            a.update({k: man.get(k) for k in ("key", "name", "summary", "category", "block", "tone", "icon", "sequence",
                                               "application", "auto_install", "menu_parent")}, version=version, depends=man.get("depends", []))
    for a in addons.values():
        a["versions"].sort(key=lambda v: _ver(v["version"]))
    prev = json.loads((out / "catalogue.json").read_text()).get("sequence", 0) if (out / "catalogue.json").exists() else 0
    issued = now()
    doc = {"schema": SCHEMA, "publisher": "e-Himaya development team", "channel": channel, "sequence": prev + 1,
           "issued": issued.isoformat(), "expires": (issued + dt.timedelta(days=days)).isoformat(),
           "addons": sorted(addons.values(), key=lambda a: a.get("sequence") or 0)}
    key = root / "keys" / "store-signing.key"
    if not key.exists():
        raise SystemExit("no signing key: run 'python -m ehimaya keygen' first (on the publishing machine only)")
    (out / "catalogue.json").write_text(json.dumps(doc, ensure_ascii=False, indent=1))
    (out / "catalogue.sig").write_text(json.dumps(sign(doc, key.read_bytes())))
    return {"sequence": doc["sequence"], "systems": len(addons), "new_packages": new}
