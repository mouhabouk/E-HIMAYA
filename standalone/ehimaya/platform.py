"""The platform: the installed systems, their tables, and the rules every caller follows (web, CLI, scripts).

Rules kept here:
* ``base`` (the core), ``admin`` (the mother panel) and ``settings`` come with the platform and are never removed;
* a system is installed with every system it depends on, in order, and its models may only point to models of
  itself or of those systems (the independence contract), or the install is refused;
* an update needs the administrator's approval, recorded with his name, before anything is fetched; the database
  is copied first; new tables and columns are added, nothing is dropped or emptied;
* a rollback puts the previous code back; the columns the update added stay, unused, so no data is lost;
* a removal archives the system's tables (renamed ``_archived_<table>_<date>``), it never drops them; their timeline
  and files are set aside with them (``~<date>~<model>``), never shown on the records of a later install;
* the mother panel is revealed to the users only by the administrator, once every chosen system is installed.
"""

import datetime as dt
import hashlib
import importlib.util
import io
import json
import shutil
import sys
import tomllib
import zipfile
from pathlib import Path

import sqlalchemy as sa

from ehimaya.orm import Many2one, Model
from ehimaya.store import Store, StoreError

FIXED = ("base", "admin", "settings")


class PlatformError(Exception):
    pass


def _ver(v: str) -> tuple:
    return tuple(int(x) for x in v.split("."))


def utcnow() -> dt.datetime:
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


class Platform:
    def __init__(self, home: Path, db_url: str | None = None, store: Store | None = None):
        self.home = Path(home)
        self.var = self.home / "var"
        self.addons_dir = self.var / "addons"
        for d in (self.var, self.addons_dir, self.var / "addons_prev", self.var / "addons_removed", self.var / "backups"):
            d.mkdir(parents=True, exist_ok=True)
        self.db_url = db_url or f"sqlite:///{self.var / 'ehimaya.db'}"
        self.engine = sa.create_engine(self.db_url, future=True)
        if self.engine.dialect.name == "sqlite":
            @sa.event.listens_for(self.engine, "connect")
            def _fk_on(dbapi_conn, _rec):  # SQLite checks foreign keys only when asked, on every connection
                dbapi_conn.execute("PRAGMA foreign_keys=ON")
        self.store = store
        from ehimaya import guard
        guard.attach(self)  # a refusal of the database is an IsolationError where the query runs
        from ehimaya import crypto
        crypto.configure(self.var)  # the data key of the encrypted fields and files
        self.modules: dict[str, object] = {}  # "reports" -> its models.py module (periodic jobs)
        self.meta = sa.MetaData()
        self.models: dict[str, type[Model]] = {}  # "fleet.vehicle" -> class
        self.model_addon: dict[str, str] = {}  # "fleet.vehicle" -> "fleet"
        self.tables: dict[str, sa.Table] = {}
        self.manifests: dict[str, dict] = {}  # installed systems
        self._define_ir()
        self.meta.create_all(self.engine)
        self._upgrade_ir()
        for row in self.q(sa.select(self.ir_module).where(self.ir_module.c.state == "installed")):
            if (self.addons_dir / row.key).exists():
                try:
                    self._load(row.key)
                except PlatformError as e:  # a system the code check refuses does not start; the others do
                    with self.engine.begin() as c:
                        self.log(c, "code_refused", row.key, None, None, "system", str(e)[:2000])
        from ehimaya import guard
        guard.sync_roles(self)  # each system a role of its own on PostgreSQL (ehimaya.guard)

    # ------------------------------------------------------------------ kernel tables
    def _define_ir(self):
        m = self.meta
        self.ir_module = sa.Table("ir_module", m, sa.Column("key", sa.String(64), primary_key=True),
                                  sa.Column("version", sa.String(32)), sa.Column("state", sa.String(16)),
                                  sa.Column("installed_at", sa.DateTime()), sa.Column("manifest", sa.Text()))
        self.ir_history = sa.Table("ir_history", m, sa.Column("id", sa.Integer, primary_key=True),
                                   sa.Column("at", sa.DateTime()), sa.Column("action", sa.String(32)),
                                   sa.Column("addon", sa.String(64)), sa.Column("from_version", sa.String(32)),
                                   sa.Column("to_version", sa.String(32)), sa.Column("by", sa.String(128)),
                                   sa.Column("detail", sa.Text()))
        self.ir_setting = sa.Table("ir_setting", m, sa.Column("key", sa.String(64), primary_key=True),
                                   sa.Column("value", sa.Text()))
        self.ir_approval = sa.Table("ir_approval", m, sa.Column("addon", sa.String(64), primary_key=True),
                                    sa.Column("version", sa.String(32), primary_key=True),
                                    sa.Column("by", sa.String(128)), sa.Column("at", sa.DateTime()))
        self.ir_ref = sa.Table("ir_ref", m, sa.Column("name", sa.String(128), primary_key=True),
                               sa.Column("addon", sa.String(64)), sa.Column("model", sa.String(64)),
                               sa.Column("res_id", sa.Integer))
        # the timeline of every record (Odoo's chatter): states, buttons, notes, files
        self.ir_message = sa.Table("ir_message", m, sa.Column("id", sa.Integer, primary_key=True),
                                   sa.Column("res_model", sa.String(64), index=True), sa.Column("res_id", sa.Integer, index=True),
                                   sa.Column("at", sa.DateTime()), sa.Column("kind", sa.String(32)),
                                   sa.Column("body", sa.Text()), sa.Column("data", sa.Text()),
                                   sa.Column("author_id", sa.Integer), sa.Column("author", sa.String(128)))
        # files attached to records: checked by their bytes, stored encrypted in var/filestore
        self.ir_attachment = sa.Table("ir_attachment", m, sa.Column("id", sa.Integer, primary_key=True),
                                      sa.Column("res_model", sa.String(64), index=True), sa.Column("res_id", sa.Integer, index=True),
                                      sa.Column("name", sa.String(255)), sa.Column("declared_type", sa.String(128)),
                                      sa.Column("verified_type", sa.String(128)), sa.Column("format", sa.String(32)),
                                      sa.Column("sha256", sa.String(64)), sa.Column("size", sa.Integer),
                                      sa.Column("stored", sa.String(255)), sa.Column("status", sa.String(16)),
                                      sa.Column("reason", sa.String(64)), sa.Column("at", sa.DateTime()),
                                      sa.Column("author_id", sa.Integer), sa.Column("author", sa.String(128)))
        self.ir_cron = sa.Table("ir_cron", m, sa.Column("name", sa.String(128), primary_key=True),
                                sa.Column("last_run", sa.DateTime()), sa.Column("last_result", sa.Text()))
        from ehimaya import audit, auth, events, links
        events.define(self)
        from ehimaya import bridge
        bridge.define(self)  # the bridge client with the integrated platform (1.14.0)
        auth.define(self)
        audit.define(self)
        links.define(self)

    def _upgrade_ir(self):
        """Add the kernel columns a newer platform brings to an existing database (never drop anything)."""
        insp = sa.inspect(self.engine)
        with self.engine.begin() as c:
            for t in self.meta.sorted_tables:
                if not (t.name.startswith("ir_")) or t.name not in insp.get_table_names():
                    continue
                have = {col["name"] for col in insp.get_columns(t.name)}
                for col in t.columns:
                    if col.name not in have:
                        ctype = col.type.compile(dialect=self.engine.dialect)
                        default = ""
                        if col.default is not None and getattr(col.default, "is_scalar", False):
                            v = col.default.arg
                            default = f" DEFAULT {int(v) if isinstance(v, bool) else repr(v)}"
                        c.execute(sa.text(f'ALTER TABLE "{t.name}" ADD COLUMN "{col.name}" {ctype}{default}'))

    def q(self, stmt):
        with self.engine.connect() as c:
            return list(c.execute(stmt))

    def setting(self, key: str, default=None):
        r = self.q(sa.select(self.ir_setting.c.value).where(self.ir_setting.c.key == key))
        return json.loads(r[0].value) if r else default

    def set_setting(self, key: str, value) -> None:
        with self.engine.begin() as c:
            c.execute(sa.delete(self.ir_setting).where(self.ir_setting.c.key == key))
            c.execute(sa.insert(self.ir_setting).values(key=key, value=json.dumps(value, ensure_ascii=False)))

    def log(self, c, action, addon, frm=None, to=None, by=None, detail=None):
        c.execute(sa.insert(self.ir_history).values(at=utcnow(), action=action, addon=addon, from_version=frm,
                                                    to_version=to, by=by, detail=detail))
        if action in ("install", "approve", "update", "rollback", "purge", "uninstall"):  # the store's steps: audited too
            from types import SimpleNamespace

            from ehimaya import audit
            audit.record(self, c, "store", None, None, {"action": [None, action], "version": [frm, to]},
                         SimpleNamespace(id=None, login=by or "system"), addon=addon)

    def follow(self, every: float = 2.0) -> bool:
        """Several server processes (``uvicorn --workers N``) share one database: a system installed, updated, rolled
        back or removed by one of them reaches the others here (called by each request, at most every ``every``
        seconds). Returns True when something was loaded or removed."""
        import threading
        import time
        now = time.monotonic()
        if now - self.__dict__.get("_followed", 0.0) < every:
            return False
        lock = self.__dict__.setdefault("_follow_lock", threading.Lock())
        if not lock.acquire(blocking=False):
            return False
        try:
            self._followed = now
            want = self.installed()
            if want == self.__dict__.get("_seen"):
                return False
            self._seen = want
            have = {k: m.get("version") for k, m in self.manifests.items()}
            changed = False
            for k in set(have) - set(want):
                for name in [n for n, a in self.model_addon.items() if a == k]:
                    self._unregister(name)
                self.manifests.pop(k, None)
                self.modules.pop(k, None)
                changed = True
            for k, v in want.items():
                if have.get(k) != v and (self.addons_dir / k).exists():
                    try:
                        self._load(k)
                        changed = True
                    except PlatformError:
                        pass  # refused by the code check: the process that installed it said so
            return changed
        finally:
            lock.release()

    def installed(self) -> dict[str, str]:
        return {r.key: r.version for r in self.q(sa.select(self.ir_module).where(self.ir_module.c.state == "installed"))}

    # ------------------------------------------------------------------ loading the code of a system
    def _load(self, key: str) -> dict:
        path = self.addons_dir / key
        man = tomllib.loads((path / "manifest.toml").read_text())
        if man.get("key") != key:
            raise PlatformError(f"the folder {key} holds the manifest of {man.get('key')}")
        for name in [n for n, a in self.model_addon.items() if a == key]:
            self._unregister(name)
        from ehimaya import codecheck
        refused = codecheck.check_addon(path, key, FIXED)
        if refused:  # read before it is ever run (ehimaya.codecheck)
            raise PlatformError(f"{key}: the code check refuses: " + "; ".join(refused[:10]))
        found = []
        if (path / "models.py").exists():
            modname = f"ehimaya_addons.{key}"
            spec = importlib.util.spec_from_file_location(modname, path / "models.py")
            mod = importlib.util.module_from_spec(spec)
            sys.modules[modname] = mod
            spec.loader.exec_module(mod)
            found = [v for v in vars(mod).values() if isinstance(v, type) and issubclass(v, Model) and v._name]
            self.modules[key] = mod
        for cls in found:
            self.models[cls._name] = cls
            self.model_addon[cls._name] = key
            self.tables[cls._name] = sa.Table(cls.table_name(), self.meta, *cls.columns(), extend_existing=True)
        self.manifests[key] = man
        return man

    def _unregister(self, name: str):
        t = self.tables.pop(name, None)
        if t is not None:
            self.meta.remove(t)
        self.models.pop(name, None)
        self.model_addon.pop(name, None)

    def closure(self, key: str) -> set[str]:
        """The system and every system it depends on, among the loaded ones."""
        out, todo = set(), [key]
        while todo:
            k = todo.pop()
            if k not in out:
                out.add(k)
                todo += self.manifests.get(k, {}).get("depends", [])
        return out

    def contract_errors(self, key: str) -> list[str]:
        allowed = self.closure(key)
        errors = []
        for name, addon in self.model_addon.items():
            if addon != key:
                continue
            for f in self.models[name]._fields.values():
                if isinstance(f, Many2one):
                    target = self.model_addon.get(f.comodel)
                    if target is None:
                        errors.append(f"{name}.{f.name} points to {f.comodel}, which no installed system provides")
                    elif target not in allowed:
                        errors.append(f"{name}.{f.name} points to {f.comodel} of {target}, "
                                      f"which is not in the depends of {key}")
        from ehimaya import bridge, events, guard
        return errors + guard.access_errors(self, key) + events.contract_errors(self, key) + bridge.contract_errors(self, key)

    # ------------------------------------------------------------------ the store
    def catalogue(self) -> dict:
        if not self.store:
            raise PlatformError("no store is connected (EH_STORE)")
        revoked = set(self.setting("store.revoked_keys", []))
        cat = self.store.catalogue(self.setting("store.last_sequence", 0), revoked)
        gone = cat.pop("_revoked")
        self.set_setting("store.last_sequence", cat["sequence"])
        if set(gone) != revoked:  # kept for ever: a revoked key never signs again here
            self.set_setting("store.revoked_keys", gone)
        return cat

    def store_view(self) -> list[dict]:
        """Every system of the store, with what is installed and what can be updated."""
        cat, inst = self.catalogue(), self.installed()
        approvals = {(r.addon, r.version): r.by for r in self.q(sa.select(self.ir_approval))}
        out = []
        for a in sorted(cat["addons"], key=lambda a: a.get("sequence", 99)):
            cur = inst.get(a["key"])
            prev = [v["version"] for v in a["versions"] if cur and _ver(v["version"]) < _ver(cur)]
            out.append({**{k: v for k, v in a.items() if k != "versions"}, "installed": cur,
                        "update": bool(cur and _ver(a["version"]) > _ver(cur)), "fixed": a["key"] in FIXED,
                        "bridge": bool(a.get("auto_install")), "approved_by": approvals.get((a["key"], a["version"])),
                        "rollback_to": max(prev, key=_ver) if prev else None,
                        "notes": next((v.get("notes", {}) for v in a["versions"] if v["version"] == a["version"]), {})})
        return out

    def plan(self, keys: list[str], cat: dict | None = None) -> list[str]:
        """The order to install ``keys`` with their dependencies (those not installed yet)."""
        cat = cat or self.catalogue()
        by = {a["key"]: a for a in cat["addons"]}
        inst, order, seen = self.installed(), [], set()

        def visit(k, path=()):
            if k in path:
                raise PlatformError(f"circular dependency: {' -> '.join(path + (k,))}")
            if k in seen:
                return
            if k not in by:
                raise PlatformError(f"{k} is not in the store")
            for d in by[k].get("depends", []):
                visit(d, path + (k,))
            seen.add(k)
            if k not in inst:
                order.append(k)

        for k in ["base", *keys]:
            visit(k)
        return order

    def _platform_ok(self, entry: dict):
        from ehimaya import __version__
        need = entry.get("min_platform")
        if need and _ver(__version__) < _ver(need):
            raise PlatformError(f"{entry['key']} {entry.get('version')} needs the platform {need} or newer "
                                f"(this one is {__version__}): update the platform first (scripts/06-platform-update.sh)")

    def _extract(self, key: str, data: bytes):
        """Unpack beside the system's folder, then swap: a refused or broken package leaves the old folder as it was."""
        from ehimaya.store import StoreError, check_package
        dest = self.addons_dir / key
        tmp = self.addons_dir / f".{key}.new"
        if tmp.exists():
            shutil.rmtree(tmp)
        try:
            with zipfile.ZipFile(io.BytesIO(data)) as z:
                check_package(z)
                tmp.mkdir(parents=True)
                z.extractall(tmp)
        except (StoreError, zipfile.BadZipFile) as e:
            shutil.rmtree(tmp, ignore_errors=True)
            raise PlatformError(f"the package of {key} is refused: {e}") from e
        if dest.exists():
            shutil.rmtree(dest)
        tmp.rename(dest)

    def bridges(self, cat: dict, installed: set) -> list[str]:
        """Bridge systems (``auto_install``) whose every dependency is installed and that are not yet installed."""
        return [a["key"] for a in cat["addons"] if a.get("auto_install") and a["key"] not in installed
                and all(d in installed for d in a.get("depends", []))]

    def install(self, keys: list[str], by: str = "system") -> list[str]:
        cat = self.catalogue()
        order = self.plan(keys, cat)
        self._install_order(cat, order, by)
        while more := self.bridges(cat, set(self.installed())):  # the bridges between the systems now present
            self._install_order(cat, more, by)
            order += more
        return order

    def _install_order(self, cat: dict, order: list[str], by: str):
        for k in order:
            ver, data = self.store.package(cat, k)
            self._platform_ok({"key": k, **ver})
            self._extract(k, data)
            man = self._load(k)
            errors = self.contract_errors(k)
            if errors:
                for name in [n for n, a in self.model_addon.items() if a == k]:
                    self._unregister(name)
                self.manifests.pop(k, None)
                shutil.rmtree(self.addons_dir / k)
                raise PlatformError(f"{k} breaks the independence contract: " + "; ".join(errors))
            self._create_tables(k)
            self._load_data(k)
            self._hook(k, "post_install")
            with self.engine.begin() as c:
                c.execute(sa.delete(self.ir_module).where(self.ir_module.c.key == k))
                c.execute(sa.insert(self.ir_module).values(key=k, version=man["version"], state="installed",
                                                           installed_at=utcnow(), manifest=json.dumps(man, ensure_ascii=False)))
                self.log(c, "install", k, None, man["version"], by)

    def _create_tables(self, key: str) -> list[str]:
        """Create the missing tables of a system and add its missing columns (never drop anything)."""
        added = []
        insp = sa.inspect(self.engine)
        existing = set(insp.get_table_names())
        with self.engine.begin() as c:
            for name, addon in list(self.model_addon.items()):
                if addon != key:
                    continue
                t = self.tables[name]
                if t.name not in existing:
                    t.create(c)
                    added.append(t.name)
                    continue
                have = {col["name"] for col in insp.get_columns(t.name)}
                for col in t.columns:
                    if col.name not in have:
                        ctype = col.type.compile(dialect=self.engine.dialect)
                        c.execute(sa.text(f'ALTER TABLE "{t.name}" ADD COLUMN "{col.name}" {ctype}'))
                        added.append(f"{t.name}.{col.name}")
        from ehimaya import guard
        guard.sync_roles(self)  # the new tables reach the roles of the systems that may touch them
        return added

    def _load_data(self, key: str):
        f = self.addons_dir / key / "data.json"
        if not f.exists():
            return
        data = json.loads(f.read_text())
        with self.engine.begin() as c:
            for model, records in data.items():
                t = self.tables[model]
                for rec in records:
                    ref = rec.get("_ref")
                    if ref and c.execute(sa.select(self.ir_ref).where(self.ir_ref.c.name == ref)).first():
                        continue  # data already there: never overwritten by an update
                    vals = {}
                    for k, v in rec.items():
                        if k == "_ref":
                            continue
                        if isinstance(v, str) and v.startswith("@"):
                            r = c.execute(sa.select(self.ir_ref.c.res_id).where(self.ir_ref.c.name == v[1:])).first()
                            v = r.res_id if r else None
                        else:
                            fld = self.models[model]._fields.get(k)
                            v = fld.parse(v) if fld else v
                        vals[k] = v
                    vals.setdefault("create_date", utcnow())
                    rid = c.execute(sa.insert(t).values(**vals)).inserted_primary_key[0]
                    if ref:
                        c.execute(sa.insert(self.ir_ref).values(name=ref, addon=key, model=model, res_id=rid))

    def _hook(self, key: str, name: str):
        """Run ``hooks.py:<name>(platform, connection)`` of a system, when it has one (like Odoo's init hooks)."""
        f = self.addons_dir / key / "hooks.py"
        if not f.exists():
            return
        spec = importlib.util.spec_from_file_location(f"ehimaya_hooks_{key}", f)
        mod = importlib.util.module_from_spec(spec)
        spec.loader.exec_module(mod)
        if hasattr(mod, name):
            from ehimaya import guard
            with self.engine.begin() as c, guard.running(self, c, key):
                getattr(mod, name)(self, c)

    # ------------------------------------------------------------------ updates
    def approve(self, key: str, version: str, by: str):
        with self.engine.begin() as c:
            c.execute(sa.delete(self.ir_approval).where((self.ir_approval.c.addon == key) & (self.ir_approval.c.version == version)))
            c.execute(sa.insert(self.ir_approval).values(addon=key, version=version, by=by, at=utcnow()))
            self.log(c, "approve", key, None, version, by)

    def backup(self, label: str) -> str:
        stamp = utcnow().strftime("%Y%m%d-%H%M%S")
        n = 1
        while list((self.var / "backups").glob(f"{stamp}-{label}.*")):  # two copies in the same second keep both
            n += 1
            stamp = utcnow().strftime("%Y%m%d-%H%M%S") + f"-{n}"
        if self.engine.dialect.name == "sqlite":
            dest = self.var / "backups" / f"{stamp}-{label}.db"
            with self.engine.connect() as c:  # a consistent copy, even while the platform runs
                c.exec_driver_sql(f"VACUUM INTO '{dest}'")
            return str(dest)
        dump = shutil.which("pg_dump")
        if not dump:
            raise PlatformError("pg_dump is missing: install postgresql-client, the update needs a copy of the database first")
        dest = self.var / "backups" / f"{stamp}-{label}.dump"
        url = self.engine.url.set(drivername="postgresql")
        import subprocess
        env = {**__import__("os").environ, "PGPASSWORD": url.password or ""}
        subprocess.run([dump, "-Fc", "-f", str(dest), "-h", url.host or "localhost", "-p", str(url.port or 5432),
                        "-U", url.username or "postgres", url.database], check=True, env=env)
        return str(dest)

    def data_impact(self, key: str) -> dict:
        """What choosing ``data="delete"`` on an update would empty: the records of the system, and the records of
        other installed systems that point to them (deleted with them, or emptied, by their foreign key's rule)."""
        own = [n for n, a in self.model_addon.items() if a == key]
        names = {self.tables[n].name for n in own}
        out = {"system": key, "records": {}, "linked": {}}
        with self.engine.connect() as c:
            for n in own:
                out["records"][n] = c.execute(sa.select(sa.func.count()).select_from(self.tables[n])).scalar()
            for n, a in self.model_addon.items():
                if a == key:
                    continue
                for col in self.tables[n].columns:
                    for fk in col.foreign_keys:
                        if fk.column.table.name in names:
                            cnt = c.execute(sa.select(sa.func.count()).select_from(self.tables[n]).where(col.isnot(None))).scalar()
                            if cnt:
                                out["linked"][f"{n}.{col.name}"] = {"records": cnt, "rule": fk.ondelete or "NO ACTION"}
        return out

    def _wipe(self, key: str, c) -> dict:
        """Delete every record of a system (its tables stay, empty), children first; foreign keys of other systems
        apply their own rule. Its initial data is loaded again after."""
        names = {self.tables[n].name for n, a in self.model_addon.items() if a == key}
        deleted = {}
        for t in reversed(self.meta.sorted_tables):
            if t.name in names:
                deleted[t.name] = c.execute(sa.delete(t)).rowcount
        stamp = utcnow().strftime("%Y%m%d%H%M%S")
        for n in [n for n, a in self.model_addon.items() if a == key]:  # set aside with the old records (kept in the backup)
            for t in (self.ir_message, self.ir_attachment):
                c.execute(sa.update(t).where(t.c.res_model == n).values(res_model=f"~{stamp}~{n}"[:64]))
        c.execute(sa.delete(self.ir_ref).where(self.ir_ref.c.addon == key))
        return deleted

    def update(self, key: str, by: str, version: str | None = None, data: str = "keep") -> dict:
        """Apply an approved update. ``data``, the administrator's choice: ``keep`` (the records stay, nothing is
        dropped) or ``delete`` (the system starts again empty with its initial data; the database copy taken first
        keeps the old records)."""
        if data not in ("keep", "delete"):
            raise PlatformError("data is keep or delete")
        if data == "delete" and key in FIXED:
            raise PlatformError(f"the data of {key} is shared by every system: it is never deleted")
        cat = self.catalogue()
        inst = self.installed()
        if key not in inst:
            raise PlatformError(f"{key} is not installed")
        entry = next(a for a in cat["addons"] if a["key"] == key)
        target = version or entry["version"]
        if _ver(target) <= _ver(inst[key]):
            raise PlatformError(f"{key} is already at {inst[key]}")
        appr = self.q(sa.select(self.ir_approval).where((self.ir_approval.c.addon == key) & (self.ir_approval.c.version == target)))
        if not appr:
            raise PlatformError(f"the update of {key} to {target} has not been approved by the administrator")
        ver, pkg = self.store.package(cat, key, target)  # fetched only after approval, checked against its SHA-256
        self._platform_ok({"key": key, **ver})
        backup = self.backup(f"before-{key}-{target}")
        deleted = {}
        if data == "delete":
            try:
                with self.engine.begin() as c:  # all or nothing, before the code changes
                    deleted = self._wipe(key, c)
                    from types import SimpleNamespace

                    from ehimaya import audit
                    audit.record(self, c, "wipe", None, None,  # each table: its records before and after
                                 {**{t: [n, 0] for t, n in deleted.items()}, "version": [inst[key], target],
                                  "backup": [None, str(backup).rsplit("/", 1)[-1]]},
                                 SimpleNamespace(id=None, login=by), addon=key)
            except sa.exc.IntegrityError as e:
                raise PlatformError(f"the records of {key} are still used by another system whose link forbids "
                                    f"their deletion: nothing was changed ({e.orig})") from e
        prev = self.var / "addons_prev" / f"{key}-{inst[key]}"
        if prev.exists():
            shutil.rmtree(prev)
        shutil.copytree(self.addons_dir / key, prev)
        self._extract(key, pkg)
        stale = self.var / "addons_prev" / f"{key}-{target}"
        if stale.exists():
            shutil.rmtree(stale)  # the version now installed is no longer a rollback copy
        man = self._load(key)
        errors = self.contract_errors(key)
        if errors:
            self._restore_code(key, prev)
            raise PlatformError(f"{key} {target} breaks the independence contract: " + "; ".join(errors))
        added = self._create_tables(key)
        self._migrate(key, inst[key], target)
        self._load_data(key)
        self._hook(key, "post_install")  # hooks are idempotent: they add what a new version brings
        with self.engine.begin() as c:
            c.execute(sa.update(self.ir_module).where(self.ir_module.c.key == key).values(
                version=target, manifest=json.dumps(man, ensure_ascii=False)))
            self.log(c, "update", key, inst[key], target, by,
                     json.dumps({"added": added, "backup": backup, "data": data, "deleted": deleted}, ensure_ascii=False))
        return {"system": key, "from": inst[key], "to": target, "added": added, "backup": backup, "data": data,
                "deleted": deleted}

    def _migrate(self, key: str, frm: str, to: str):
        mdir = self.addons_dir / key / "migrations"
        if not mdir.exists():
            return
        steps = sorted((p for p in mdir.glob("*.py")), key=lambda p: _ver(p.stem))
        for p in steps:
            if _ver(frm) < _ver(p.stem) <= _ver(to):
                spec = importlib.util.spec_from_file_location(f"ehimaya_mig_{key}_{p.stem.replace('.', '_')}", p)
                mod = importlib.util.module_from_spec(spec)
                spec.loader.exec_module(mod)
                with self.engine.begin() as c:
                    mod.migrate(c)

    def _restore_code(self, key: str, prev: Path):
        shutil.rmtree(self.addons_dir / key)
        shutil.copytree(prev, self.addons_dir / key)
        self._load(key)

    def kept(self, key: str) -> list[str]:
        """Versions of a system kept on this platform for a rollback (var/addons_prev/<key>-<version>/)."""
        return sorted((p.name.rsplit("-", 1)[1] for p in self.var.glob(f"addons_prev/{key}-*") if p.is_dir()), key=_ver)

    def versions(self, key: str) -> dict:
        """The installed version, the versions kept here, and the versions the store offers."""
        out = {"system": key, "installed": self.installed().get(key), "kept": self.kept(key), "store": []}
        if self.store:
            entry = next((a for a in self.catalogue()["addons"] if a["key"] == key), None)
            out["store"] = [v["version"] for v in entry["versions"]] if entry else []
        return out

    def rollback(self, key: str, by: str, to: str | None = None, force: bool = False) -> dict:
        """Put back an earlier version: the newest kept one, or ``to`` (kept here, or fetched again from the store).
        The version replaced is kept in turn, so the update can be applied again without fetching it.
        The data stays: columns added by the newer version stay, unused. A version whose migrations changed data
        is refused unless ``force``: restore the database copy taken before that update instead."""
        inst = self.installed()
        if key not in inst:
            raise PlatformError(f"{key} is not installed")
        cur = inst[key]
        kept = [v for v in self.kept(key) if _ver(v) < _ver(cur)]
        target = to or (kept[-1] if kept else None)
        if not target:
            raise PlatformError(f"no earlier version of {key} is kept here: name one from the store with --to")
        if _ver(target) >= _ver(cur):
            raise PlatformError(f"{target} is not earlier than the installed {cur}: use update")
        mig = self.addons_dir / key / "migrations"
        crossed = [p.stem for p in mig.glob("*.py") if _ver(target) < _ver(p.stem) <= _ver(cur)] if mig.exists() else []
        if crossed and not force:
            raise PlatformError(f"the migrations {', '.join(crossed)} changed the data of {key}: restore the database "
                                f"copy taken before that update (var/backups/) or confirm with force")
        here = self.var / "addons_prev" / f"{key}-{cur}"
        if here.exists():
            shutil.rmtree(here)
        shutil.copytree(self.addons_dir / key, here)  # the newer version stays at hand
        src = self.var / "addons_prev" / f"{key}-{target}"
        if src.exists():
            self._restore_code(key, src)
            shutil.rmtree(src)
        else:
            _, data = self.store.package(self.catalogue(), key, target)  # an older version, fetched and checked again
            self._extract(key, data)
            self._load(key)
        errors = self.contract_errors(key)
        if errors:
            self._restore_code(key, here)
            raise PlatformError(f"{key} {target} breaks the independence contract: " + "; ".join(errors))
        self._create_tables(key)
        man = self.manifests[key]
        with self.engine.begin() as c:
            c.execute(sa.update(self.ir_module).where(self.ir_module.c.key == key).values(
                version=target, manifest=json.dumps(man, ensure_ascii=False)))
            self.log(c, "rollback", key, cur, target, by, "the columns added by the newer version are kept, unused")
        return {"system": key, "from": cur, "to": target, "kept": self.kept(key)}

    def purge(self, by: str, key: str | None = None, keep: int = 1, backups_days: int = 30) -> dict:
        """Delete the old versions kept for rollback, keeping the ``keep`` newest of each system (0: none), and the
        database copies older than ``backups_days``. The installed version is never touched."""
        removed = []
        keys = [key] if key else sorted({p.name.rsplit("-", 1)[0] for p in self.var.glob("addons_prev/*-*")})
        for k in keys:
            vs = self.kept(k)
            for v in vs[: max(0, len(vs) - keep)]:
                shutil.rmtree(self.var / "addons_prev" / f"{k}-{v}")
                removed.append(f"{k}-{v}")
        limit = utcnow().timestamp() - backups_days * 86400
        old = [f for f in (self.var / "backups").glob("*") if f.is_file() and f.stat().st_mtime < limit]
        for f in old:
            f.unlink()
        with self.engine.begin() as c:
            self.log(c, "purge", key or "*", None, None, by, json.dumps({"versions": removed, "backups": [f.name for f in old]}))
        return {"removed_versions": removed, "removed_backups": [f.name for f in old]}

    def platform_check(self, download: bool = False) -> dict:
        """The platform release the signed catalogue offers, against the one running here. With ``download``, the
        release is fetched into var/platform/, checked against its SHA-256, for scripts/06-platform-update.sh."""
        from ehimaya import __version__
        rel = (self.catalogue().get("platform") or {})
        out = {"running": __version__, "offered": rel.get("version"), "releases": [r["version"] for r in rel.get("releases", [])]}
        out["update"] = bool(rel.get("version")) and _ver(rel["version"]) > _ver(__version__)
        if download and out["update"]:
            r = next(x for x in rel["releases"] if x["version"] == rel["version"])
            data = self.store._get(r["file"])
            if hashlib.sha256(data).hexdigest() != r["sha256"]:
                raise PlatformError(f"{r['file']} does not match its SHA-256 in the signed catalogue")
            dest = self.var / "platform" / Path(r["file"]).name
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(data)
            out["file"], out["sha256"] = str(dest), r["sha256"]
        return out

    # ------------------------------------------------------------------ removal
    def dependents(self, key: str) -> list[str]:
        return sorted(k for k in self.installed() if k != key and key in self.closure(k))

    def uninstall(self, key: str, by: str) -> dict:
        if key in FIXED:
            raise PlatformError(f"{key} is part of the platform and is never removed")
        inst = self.installed()
        if key not in inst:
            raise PlatformError(f"{key} is not installed")
        deps = self.dependents(key)
        for b in [d for d in deps if self.manifests.get(d, {}).get("auto_install")]:
            if not [x for x in self.dependents(b)]:
                self.uninstall(b, by)  # a bridge goes first, by itself
        deps = self.dependents(key)
        if deps:
            raise PlatformError(f"remove first the systems that depend on {key}: {', '.join(deps)}")
        stamp = utcnow().strftime("%Y%m%d%H%M%S")
        archived = []
        names = [n for n, a in self.model_addon.items() if a == key]
        insp = sa.inspect(self.engine)
        existing = set(insp.get_table_names())
        with self.engine.begin() as c:
            for n in names:
                t = self.tables[n].name
                if t in existing:
                    new = f"_archived_{t}_{stamp}"
                    for i, ix in enumerate(insp.get_indexes(t)):  # free the index names for a later install
                        if self.engine.dialect.name == "sqlite":
                            c.execute(sa.text(f'DROP INDEX "{ix["name"]}"'))  # an index holds no data
                        else:
                            c.execute(sa.text(f'ALTER INDEX "{ix["name"]}" RENAME TO "{new[:50]}_ix{i}"'))
                    c.execute(sa.text(f'ALTER TABLE "{t}" RENAME TO "{new}"'))
                    if self.engine.dialect.name == "postgresql":  # names that PostgreSQL keeps per schema
                        pk = insp.get_pk_constraint(t).get("name")
                        if pk:
                            c.execute(sa.text(f'ALTER TABLE "{new}" RENAME CONSTRAINT "{pk}" TO "{new[:55]}_pk"'))
                        seq = c.execute(sa.text("SELECT pg_get_serial_sequence(:t, 'id')"), {"t": f'"{new}"'}).scalar()
                        if seq:
                            c.execute(sa.text(f'ALTER SEQUENCE {seq} RENAME TO "{new[:55]}_seq"'))
                    archived.append(new)
            for n in names:  # the timeline and files go with the archive: a later install reuses the record ids
                for t in (self.ir_message, self.ir_attachment):
                    c.execute(sa.update(t).where(t.c.res_model == n).values(res_model=f"~{stamp}~{n}"[:64]))
            c.execute(sa.delete(self.ir_ref).where(self.ir_ref.c.addon == key))
            c.execute(sa.update(self.ir_module).where(self.ir_module.c.key == key).values(state="removed"))
            self.log(c, "remove", key, inst[key], None, by, json.dumps({"archived": archived}))
        for n in names:
            self._unregister(n)
        self.manifests.pop(key, None)
        from ehimaya import guard
        guard.sync_roles(self)  # the role of the removed system keeps no right on its archived tables
        dest = self.var / "addons_removed" / f"{key}-{inst[key]}-{stamp}"
        shutil.move(str(self.addons_dir / key), dest)
        return {"system": key, "archived": archived}

    # ------------------------------------------------------------------ the mother panel
    def reveal(self, chosen: list[str], by: str) -> dict:
        inst = self.installed()
        missing = [k for k in chosen if k not in inst]
        if missing:
            return {"ok": False, "errors": [f"not installed yet: {', '.join(missing)}"]}
        self.set_setting("platform.revealed", True)
        with self.engine.begin() as c:
            self.log(c, "reveal", "admin", None, None, by, json.dumps(sorted(inst)))
        return {"ok": True, "revealed": True}

    # ------------------------------------------------------------------ periodic jobs
    def crons(self) -> list[dict]:
        """The periodic jobs of the installed systems: ``[[cron]] name, every (seconds), function`` in a manifest,
        the function in the system's models.py: ``def sla_tick(env)``."""
        out = []
        for key, man in self.manifests.items():
            for cr in man.get("cron", []):
                out.append({"addon": key, "name": f"{key}.{cr['name']}", "every": int(cr.get("every", 60)),
                            "function": cr["function"], "string": cr.get("string", cr["name"])})
        return out

    def listeners(self, model: str, event: str, with_addon: bool = False) -> list:
        """The functions other systems attached to a model's changes: ``[[on]] model, event, function`` in a manifest
        (event: create, write or state), the function in that system's models.py. This is how a bridge follows the
        records of the two systems it joins, without either of them knowing it (like Odoo's inheritance)."""
        out = []
        for key, man in self.manifests.items():
            for on in man.get("on", []):
                if on.get("model") == model and on.get("event") == event:
                    fn = getattr(self.modules.get(key), on["function"], None)
                    if fn is not None:
                        out.append((key, fn) if with_addon else fn)
        return out

    def run_crons(self, now=None, force: bool = False) -> dict:
        """Run the jobs that are due (or all with ``force``), each in its own transaction, as the system. With several
        server processes on PostgreSQL, one runs them at a time (an advisory lock); the others skip that turn."""
        if self.engine.dialect.name == "postgresql" and not force:
            with self.engine.connect() as lk:
                if not lk.execute(sa.select(sa.func.pg_try_advisory_lock(727275))).scalar():
                    return {}
                try:
                    return self._run_crons(now, force)
                finally:
                    lk.execute(sa.select(sa.func.pg_advisory_unlock(727275)))
                    lk.commit()
        return self._run_crons(now, force)

    def _run_crons(self, now=None, force: bool = False) -> dict:
        from ehimaya.env import Env, utcnow
        now = now or utcnow()
        done = {}
        for cr in self.crons():
            if self.setting(f"cron.{cr['name']}.stopped", False):
                continue
            last = self.q(sa.select(self.ir_cron.c.last_run).where(self.ir_cron.c.name == cr["name"]))
            last = last[0].last_run if last else None
            if not force and last and (now - last).total_seconds() < cr["every"]:
                continue
            fn = getattr(self.modules.get(cr["addon"]), cr["function"], None)
            if fn is None:
                continue
            try:
                from ehimaya import guard
                with self.engine.begin() as c, guard.running(self, c, cr["addon"]):
                    result = fn(Env(self, c, now=now))
                res = json.dumps(result, ensure_ascii=False, default=str)
            except Exception as e:  # one failing job never stops the others
                res = json.dumps({"error": str(e)}, ensure_ascii=False)
            with self.engine.begin() as c:
                c.execute(sa.delete(self.ir_cron).where(self.ir_cron.c.name == cr["name"]))
                c.execute(sa.insert(self.ir_cron).values(name=cr["name"], last_run=now, last_result=res))
            done[cr["name"]] = json.loads(res)
        return done

    def history(self, limit: int = 100) -> list[dict]:
        return [dict(r._mapping) for r in self.q(sa.select(self.ir_history).order_by(self.ir_history.c.id.desc()).limit(limit))]


def from_env(home: Path | None = None) -> Platform:
    import os

    home = Path(home or os.environ.get("EH_HOME", Path(__file__).resolve().parents[1]))
    store = None
    src = os.environ.get("EH_STORE", str(home / "store"))
    pub = Path(os.environ.get("EH_STORE_PUBKEY", home / "keys" / "store.pub"))
    if pub.exists():
        backup = os.environ.get("EH_STORE_BACKUP_PUBKEY")
        store = Store(src, pub, os.environ.get("EH_CHANNEL", "stable"), Path(backup) if backup else None)
    return Platform(home, os.environ.get("EH_DATABASE_URL"), store)


__all__ = ["Platform", "PlatformError", "StoreError", "FIXED", "from_env"]
