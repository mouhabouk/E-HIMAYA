"""What each role opens, read from the permissions catalogue, for the user guides (Yamen, 2026-12-07).

Run with the API's own interpreter, from services/api (scripts/refresh-all.sh does it before building the guides):

    .venv/bin/python ../../scripts/user_guides/screens.py            # writes docs/user-guides/screens.json

For every role of app/core/security.py: the pages, tabs and buttons an account of that role holds by default (no rule of
the administrator), the way the permissions page computes it (features.service.explain), with their dashboard path and
system. The public surfaces (citizen app, portal, partner app) have no role-held pages: their catalogue pages are
listed under «public» with their tabs and buttons. Reads code only: no database, no network.
"""

import json
import os
import sys
from datetime import UTC, datetime
from pathlib import Path

for _name, _value in {
    "DATABASE_URL": "postgresql+asyncpg://ehimaya:ehimaya@localhost:5432/ehimaya",
    "OIDC_ISSUERS": "http://localhost:8080/realms/ehimaya-public,http://localhost:8080/realms/ehimaya-staff",
    "OIDC_AUDIENCE": "ehimaya-api",
    "ANON_PSEUDONYM_SECRET": "user-guides-placeholder-secret-0001",
    "FIELD_ENCRYPTION_KEY": "dGVzdC1rZXktdGVzdC1rZXktdGVzdC1rZXktMzJieXQ=",
    "BACKGROUND_WORKERS": "false",
}.items():
    os.environ.setdefault(_name, _value)
sys.path.insert(0, os.getcwd())

from app.core.security import REALM_ROLES, Principal, Realm, Role  # noqa: E402
from app.main import app  # noqa: E402
from app.modules.features import registry, service  # noqa: E402

ROOT = Path(os.getcwd()).resolve().parents[1]
OUT = ROOT / "docs/user-guides/screens.json"
PUBLIC_PREFIXES = ("citizen_", "portal_", "app_map", "partner_app", "sign_in")


def main() -> None:
    reg = registry.install(app.routes)
    now = datetime.now(UTC)
    systems = {s.key: s.names[0] for s in reg.systems}
    children: dict[str, list] = {}
    for key in reg.order:
        f = reg.features[key]
        if f.parent and f.kind in ("tab", "button"):
            children.setdefault(f.parent, []).append(f)
    roles: dict[str, list] = {}
    for role in Role:
        realm = Realm.PUBLIC if role in REALM_ROLES[Realm.PUBLIC] else Realm.STAFF
        who = Principal(f"guide:{role.value}", realm, frozenset({role}), None)
        pages = []
        for key in reg.order:
            f = reg.features[key]
            if f.kind != "page" or role not in f.roles or not service.explain(who, key, (), now).visible:
                continue
            kids = [c for c in children.get(key, []) if service.explain(who, c.key, (), now).visible]
            pages.append({
                "key": key, "name": f.names[0], "nav": f.nav, "system": f.system,
                "tabs": [c.names[0] for c in kids if c.kind == "tab"],
                "buttons": [c.names[0] for c in kids if c.kind == "button"],
            })
        roles[role.value] = pages
    public = []
    for key in reg.order:
        f = reg.features[key]
        if f.kind == "page" and key.startswith(PUBLIC_PREFIXES):
            kids = children.get(key, [])
            public.append({
                "key": key, "name": f.names[0],
                "tabs": [c.names[0] for c in kids if c.kind == "tab"],
                "buttons": [c.names[0] for c in kids if c.kind == "button"],
            })
    data = {"$comment": "Written by scripts/user_guides/screens.py from the permissions catalogue; never edited by hand.",
            "systems": systems, "roles": roles, "public": public}
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n", encoding="utf-8")
    print(f"user guides: {sum(len(p) for p in roles.values())} role pages, {len(public)} public pages → {OUT.relative_to(ROOT)}")


if __name__ == "__main__":
    main()
