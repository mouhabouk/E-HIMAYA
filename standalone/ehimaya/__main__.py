"""The command line of the platform: ``python -m ehimaya <command>`` (or ``./eh <command>``).

Development team (publishing machine):
  keygen [--backup]              create the store signing key (keys/store-signing.key, keys/store.pub), or the
                                 backup key kept offline apart from it (keys/store-backup.key, keys/store-backup.pub),
                                 then publish the catalogue that introduces it to every platform
  publish [--channel stable]     package addons_src/ into store/ and sign the catalogue
  rotate --stolen ID             one of the two store keys is lost or stolen: the other revokes it and endorses
                                 its replacement (made in the same files), and the catalogue tells every platform
  prune [--keep 3]               delete the store packages older than the 3 newest versions (then publish again)
  scaffold <key> "<name>"        create a new independent system in addons_src/<key>
  check                          check every system of addons_src/ against the independence contract

Platform (server):
  serve [--port 8069]            start the platform (web client and API)
  create-admin                   create the system administrator (or use the first screen)
  store                          list the systems of the store, installed versions and updates
  plan <key>...                  show what an install would add, in order
  install <key>...               install systems with their dependencies
  full-suite                     install every system of the store (the full e-Himaya suite)
  approve <key> <version> <name> record the administrator's approval of an update
  versions <key>                 installed version, versions kept here for a rollback, versions in the store
  update <key> [--version X] [--data keep|delete]
                                 apply an approved update (database copied first, old code kept); the administrator
                                 keeps the records (default) or deletes them to start again with the initial data
  impact <key>                   the records that --data delete would remove, in this system and in the others
  rollback <key> [--to X] [--force]
                                 return to the previous version (kept here) or to X (kept, or fetched from the store)
  purge [<key>] [--keep 1] [--backups-days 30]
                                 delete the old versions kept for rollback and the old database copies
  platform-check [--download]    the platform release offered by the store; --download fetches it into var/platform/
  remove <key>                   remove a system (its tables are archived, never dropped)
  reveal                         reveal the mother panel to the users
  backup                         copy the database to var/backups/
  status                         installed systems, revelation, last actions
"""

import argparse
import getpass
import json
import os
import shutil
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def out(x):
    print(json.dumps(x, ensure_ascii=False, indent=1, default=str))


def main(argv=None):
    ap = argparse.ArgumentParser(prog="ehimaya", description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = ap.add_subparsers(dest="cmd", required=True)
    sub.add_parser("keygen").add_argument("--backup", action="store_true")
    p = sub.add_parser("publish"); p.add_argument("--channel", default="stable"); p.add_argument("--days", type=int, default=30)
    p = sub.add_parser("rotate"); p.add_argument("--stolen", required=True); p.add_argument("--channel", default="stable")
    p = sub.add_parser("scaffold"); p.add_argument("key"); p.add_argument("name"); p.add_argument("--tone", default="navy"); p.add_argument("--depends", default="base")
    sub.add_parser("check")
    p = sub.add_parser("serve"); p.add_argument("--host", default="0.0.0.0"); p.add_argument("--port", type=int, default=8069)
    sub.add_parser("create-admin")
    sub.add_parser("store")
    for c in ("plan", "install"):
        p = sub.add_parser(c); p.add_argument("keys", nargs="+")
    sub.add_parser("full-suite")
    p = sub.add_parser("approve"); p.add_argument("key"); p.add_argument("version"); p.add_argument("by")
    by = os.environ.get("USER", "cli")
    p = sub.add_parser("update"); p.add_argument("key"); p.add_argument("--version"); p.add_argument("--data", choices=["keep", "delete"], default="keep"); p.add_argument("--by", default=by)
    p = sub.add_parser("rollback"); p.add_argument("key"); p.add_argument("--to"); p.add_argument("--force", action="store_true"); p.add_argument("--by", default=by)
    p = sub.add_parser("remove"); p.add_argument("key"); p.add_argument("--by", default=by)
    p = sub.add_parser("versions"); p.add_argument("key")
    p = sub.add_parser("impact"); p.add_argument("key")
    p = sub.add_parser("purge"); p.add_argument("key", nargs="?"); p.add_argument("--keep", type=int, default=1); p.add_argument("--backups-days", type=int, default=30); p.add_argument("--by", default=by)
    p = sub.add_parser("prune"); p.add_argument("--keep", type=int, default=3)
    p = sub.add_parser("platform-check"); p.add_argument("--download", action="store_true")
    sub.add_parser("reveal"); sub.add_parser("backup"); sub.add_parser("status"); sub.add_parser("isolation")
    p = sub.add_parser("logins"); p.add_argument("--limit", type=int, default=50)
    p = sub.add_parser("unlock"); p.add_argument("login")
    p = sub.add_parser("reset-2fa"); p.add_argument("login")
    p = sub.add_parser("audit"); p.add_argument("--model"); p.add_argument("--login"); p.add_argument("--addon")
    p.add_argument("--limit", type=int, default=50)
    sub.add_parser("audit-verify")
    a = ap.parse_args(argv)

    if a.cmd == "keygen":
        from ehimaya.store import keygen
        name = "store-backup.key" if a.backup else "store-signing.key"
        if (ROOT / "keys" / name).exists():
            sys.exit(f"keys/{name} exists already: keep it (a new key would make every platform refuse the store)")
        if a.backup:  # made, then introduced to every platform by the signing key in the next catalogue
            from ehimaya.publish import add_backup
            return out(add_backup(ROOT))
        return out(keygen(ROOT / "keys"))
    if a.cmd == "publish":
        from ehimaya.publish import publish
        return out(publish(ROOT, a.channel, a.days))
    if a.cmd == "rotate":
        from ehimaya.publish import rotate
        return out(rotate(ROOT, a.stolen, a.channel))
    if a.cmd == "prune":
        from ehimaya.publish import prune
        return out(prune(ROOT, a.keep))
    if a.cmd == "scaffold":
        return out(scaffold(a.key, a.name, a.tone, [d for d in a.depends.split(",") if d]))
    if a.cmd == "check":
        return out(check_sources())
    if a.cmd == "serve":
        import uvicorn
        return uvicorn.run("ehimaya.server:app", host=a.host, port=a.port, proxy_headers=True)

    from ehimaya import auth
    from ehimaya.platform import from_env
    P = from_env()
    if a.cmd == "create-admin":
        name, login, phone = input("الاسم: "), input("البريد: "), input("الهاتف: ")
        ch = input("قناة التأكيد (email/phone) [email]: ") or "email"
        pw = getpass.getpass("كلمة المرور: ")
        auth.create_user(P, name, login, phone, pw, True, ch)
        if P.store and not {"admin", "settings"} <= set(P.installed()):
            P.install(["admin", "settings"], by=login)
        return out({"ok": True, "installed": P.installed()})
    if a.cmd == "store":
        return out([{k: s[k] for k in ("key", "version", "installed", "update", "approved_by", "depends")} | {"name": s["name"]["ar"]}
                    for s in P.store_view()])
    if a.cmd == "plan":
        return out({"order": P.plan(a.keys)})
    if a.cmd == "install":
        return out({"installed": P.install(a.keys, by="cli")})
    if a.cmd == "full-suite":
        return out({"installed": P.install([x["key"] for x in P.catalogue()["addons"]], by="cli")})
    if a.cmd == "approve":
        P.approve(a.key, a.version, a.by); return out({"approved": f"{a.key}@{a.version}", "by": a.by})
    if a.cmd == "update":
        return out(P.update(a.key, by=a.by, version=a.version, data=a.data))
    if a.cmd == "impact":
        return out(P.data_impact(a.key))
    if a.cmd == "rollback":
        return out(P.rollback(a.key, by=a.by, to=a.to, force=a.force))
    if a.cmd == "isolation":  # what each installed system may touch in the database (ehimaya.guard)
        from ehimaya import guard
        return out({"mode": guard.mode(P), "systems": guard.report(P)})
    if a.cmd in ("audit", "audit-verify"):  # the audit log of the changes and its chain (ehimaya.audit)
        from ehimaya import audit
        if a.cmd == "audit-verify":
            res = audit.verify(P)
            out(res)
            return None if res["ok"] else sys.exit(1)
        return out([{**r, "at": str(r["at"])} for r in audit.search(P, a.model, None, a.login, a.addon, limit=a.limit)["lines"]])
    if a.cmd in ("logins", "unlock", "reset-2fa"):  # sign-in log and the rescue of an account from the server's shell
        import types

        import sqlalchemy as sa

        from ehimaya import auth
        if a.cmd == "logins":
            return out([{k: str(v) if v is not None else None for k, v in r.items()} for r in auth.logins(P, a.limit)])
        rows = P.q(sa.select(P.ir_user.c.id).where(P.ir_user.c.login == a.login.strip().lower()))
        row = rows[0] if rows else None
        if not row:
            sys.exit(f"no account {a.login}")
        cli = types.SimpleNamespace(id=0, login="cli")
        (auth.unlock if a.cmd == "unlock" else auth.reset_second_factor)(P, row.id, cli)
        return out({"ok": True, a.cmd: a.login})
    if a.cmd == "versions":
        return out(P.versions(a.key))
    if a.cmd == "purge":
        return out(P.purge(a.by, a.key, a.keep, a.backups_days))
    if a.cmd == "platform-check":
        return out(P.platform_check(download=a.download))
    if a.cmd == "remove":
        return out(P.uninstall(a.key, by=a.by))
    if a.cmd == "reveal":
        return out(P.reveal(list(P.installed()), by="cli"))
    if a.cmd == "backup":
        return out({"backup": P.backup("manual")})
    if a.cmd == "status":
        return out({"installed": P.installed(), "revealed": P.setting("platform.revealed", False), "last": P.history(10)})


def scaffold(key: str, name: str, tone: str, depends: list[str]) -> dict:
    d = ROOT / "addons_src" / key
    if d.exists():
        sys.exit(f"addons_src/{key} exists already")
    (d / "static").mkdir(parents=True)
    (d / "manifest.toml").write_text(f'''key = "{key}"
version = "1.0.0"
sequence = 50
block = "support"
category = "أنظمة الدعم"
tone = "{tone}"
icon = "description"
depends = {json.dumps(depends)}
application = true

[name]
ar = "{name}"

[summary]
ar = "{name}"

[[menu]]
model = "{key}.record"
''')
    (d / "models.py").write_text(f'''"""{name}."""

from ehimaya.orm import Char, Date, Many2one, Model, Text


class Record(Model):
    _name = "{key}.record"
    _description = "سجل"
    name = Char("الاسم", required=True)
    date = Date("التاريخ")
    governorate_id = Many2one("base.governorate", "الولاية")
    notes = Text("ملاحظات")
''')
    # the French and English of every string the system shows (1.11.0); the system's own name is the developer's to
    # translate: tests/test_i18n.py names it until it is here
    words = {"سجل": ("Fiche", "Record"), "الاسم": ("Nom", "Name"), "التاريخ": ("Date", "Date"),
             "الولاية": ("Gouvernorat", "Governorate"), "ملاحظات": ("Remarques", "Remarks")}
    (d / "i18n.json").write_text(json.dumps({k: {"fr": f, "en": e} for k, (f, e) in words.items()}, ensure_ascii=False, indent=1) + "\n",
                                 encoding="utf-8")
    shutil.copy(ROOT / "addons_src" / "knowledge" / "static" / "icon.svg", d / "static" / "icon.svg")
    return {"created": str(d), "next": "edit models.py, manifest.toml and i18n.json, then: python -m ehimaya check && python -m ehimaya publish"}


def check_sources() -> dict:
    """Load every system of addons_src/ in a throw-away platform and check the independence contract."""
    import tempfile
    import tomllib

    from ehimaya.platform import Platform

    with tempfile.TemporaryDirectory() as tmp:
        P = Platform(Path(tmp))
        src = ROOT / "addons_src"
        mans = {p.name: tomllib.loads((p / "manifest.toml").read_text()) for p in src.iterdir() if (p / "manifest.toml").exists()}
        order, seen = [], set()

        def visit(k):
            if k in seen:
                return
            seen.add(k)
            for d in mans[k].get("depends", []):
                if d not in mans:
                    raise SystemExit(f"{k} depends on {d}, which is not in addons_src/")
                visit(d)
            order.append(k)

        for k in sorted(mans):
            visit(k)
        errors = {}
        for k in order:
            shutil.copytree(src / k, P.addons_dir / k)
            P._load(k)
            if e := P.contract_errors(k):
                errors[k] = e
        return {"ok": not errors, "systems": len(order), "models": len(P.models), "errors": errors}


if __name__ == "__main__":
    from ehimaya.platform import PlatformError
    from ehimaya.store import StoreError
    try:
        main()
    except (PlatformError, StoreError) as e:
        sys.exit(f"ehimaya: {e}")
