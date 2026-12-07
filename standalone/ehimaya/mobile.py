"""The phone app (platform 1.15.0): the platform itself, installed on the phone's home screen (a progressive web app).

There is no second program to publish or to keep in step: the phone opens the platform's own address, signs in like a
browser (the same account, the same access code or security key, the same systems and scope), and every update of the
platform or of a system reaches it at once. What it adds:

* **The manifest** (``/manifest.webmanifest``): the name, the icon and the colours, so that the phone offers «install».
* **The service worker** (``/sw.js``): keeps the client's own files (the screens, the fonts, the map's points) so that
  the app opens without the network, and keeps the last copy of the records the staff need in the field: the incidents
  of the operations rooms and the requests of the integrated platform (``OFFLINE``, when their system is installed),
  read on the phone without the network for ``KEEP_HOURS`` at most. Nothing else is kept: no account, no audit, no
  other system. The copy is wiped at sign-out and at every sign-in, and nothing is written offline (a change needs the
  network, as the server checks it).

The worker's version is the platform's and the client's files' together: an update of either replaces the kept files.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

from ehimaya import __version__

OFFLINE = ("opscentres.incident", "partners.request")  # what the field needs, read-only, when the network goes
KEEP_HOURS = 24
SHELL = ("/", "/web/app.css", "/web/app.js", "/web/tn-points.js", "/web/tn-bg.js", "/web/logo.png",
         "/web/icon-192.png", "/web/icon-maskable.png", "/manifest.webmanifest")

NAMES = {"ar": ("منظومة ء-حماية", "ء-حماية"), "fr": ("Plateforme e-Himaya", "e-Himaya"),
         "en": ("e-Himaya platform", "e-Himaya")}


def version() -> str:
    return __version__


def offline_models(P) -> list[str]:
    return [m for m in OFFLINE if m in P.models]


def manifest(lang: str = "ar") -> dict:
    name, short = NAMES.get(lang, NAMES["ar"])
    return {"name": name, "short_name": short, "id": "/", "start_url": "/#/", "scope": "/", "display": "standalone",
            "orientation": "any", "lang": lang, "dir": "rtl" if lang == "ar" else "ltr",
            "background_color": "#0B1A3F", "theme_color": "#152D78",
            "icons": [{"src": "/web/icon-192.png", "sizes": "192x192", "type": "image/png"},
                      {"src": "/web/logo.png", "sizes": "512x512", "type": "image/png"},
                      {"src": "/web/icon-maskable.png", "sizes": "512x512", "type": "image/png", "purpose": "maskable"}]}


def _files_hash(web: Path) -> str:
    h = hashlib.sha256()
    for f in sorted(p for p in web.rglob("*") if p.is_file()):
        h.update(f.relative_to(web).as_posix().encode())
        h.update(f.read_bytes())
    return h.hexdigest()[:12]


_cache: dict = {}


def service_worker(P, web: Path) -> str:
    key = (__version__, tuple(offline_models(P)))
    if key not in _cache:
        fonts = sorted("/web/fonts/" + f.name for f in (web / "fonts").glob("*") if f.is_file()) if (web / "fonts").is_dir() else []
        cfg = {"version": f"{__version__}-{_files_hash(web)}", "shell": list(SHELL) + fonts,
               "offline": offline_models(P), "keep_ms": KEEP_HOURS * 3600 * 1000}
        _cache.clear()
        _cache[key] = "const EH = " + json.dumps(cfg, ensure_ascii=False) + ";\n" + (web / "sw-body.js").read_text("utf-8")
    return _cache[key]
