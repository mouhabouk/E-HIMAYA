"""Isolation of the systems in the database: the code of a system sees only its own tables and what it declared.

A system's code (its hooks, buttons, periodic jobs, listeners and install hooks) always runs "as" that system. While
it runs, three layers hold it to its grants:

* the environment (``env.table``, ``env.create``, ``env.write``...) refuses a model the system may not read or write,
  with a clear message;
* the database refuses it too, whatever the query: on PostgreSQL each system is a role of its own (``ehs_<key>``),
  granted only its tables, that the transaction takes with ``SET LOCAL ROLE`` while the system's code runs; on
  SQLite an authorizer of the connection checks every table and column the statement touches;
* the code check (``ehimaya.codecheck``) refuses, before the code is ever loaded, what would leave these rails: raw
  SQL text, role statements, the engine or the driver's connection, modules outside a short list.

What a system may do:

* read and write its own tables;
* read the reference tables of the core (``base``: governorates, delegations, sectors, units) and the tables of the
  systems it depends on (a dependency is itself declared, signed and reviewed in the store);
* read or write more only by declaring it in its manifest::

      [access]
      read = ["citizens.volunteer"]          # a model, or a whole system: "citizens"
      write = ["opscentres.assignment", "fleet.vehicle"]

* of the kernel tables: read the settings, references and timelines, add to the timelines, and read the harmless
  columns of the accounts (never the password, the phone, the sessions or the one-time codes). Only the systems that
  come with the platform (``base``, ``admin``, ``settings``) touch more: the kernel knows what (``FIXED_KERNEL``:
  the accounts and sessions for the review of the accounts, the settings for the thresholds), and they may declare
  more under ``kernel_read``/``kernel_write``.

A refusal is an ``IsolationError`` (HTTP 403), and is recorded in the history as ``isolation_denied``.

No system touches the sign-in log (``ir_login``), the audit log of the changes (``ir_audit``) or the links to the integrated
platform (``ir_link``): the kernel writes the
audit line of a change made inside a system's code as the kernel (``kernel``), then gives the system its role back.
"""

from __future__ import annotations

import contextlib
import dataclasses
import hashlib
import json
import re
import sqlite3

import sqlalchemy as sa

from ehimaya.env import UserError


FIXED = ("base", "admin", "settings")

# kernel tables every system reads, and the one it adds to
KERNEL_READ = frozenset({"ir_message", "ir_ref", "ir_setting"})
KERNEL_INSERT = frozenset({"ir_message"})
# the columns of the accounts any system may read (who is who, never how they sign in or how to reach them)
USER_COLUMNS = ("id", "name", "login", "is_admin", "apps", "active", "lang", "room", "channel", "create_date")
KERNEL_DECLARABLE = frozenset({"ir_user", "ir_session", "ir_history", "ir_setting"})
# what the systems of the platform touch in the kernel: they come with it, so the kernel knows their needs
FIXED_KERNEL = {"admin": ({"ir_user"}, {"ir_user", "ir_session", "ir_history"}),  # the review of the accounts
                "settings": (set(), {"ir_setting"})}  # the national thresholds

STACK = "eh_isolation_stack"
LAST = "eh_isolation_last"
ROLE_PREFIX = "ehs_"


class IsolationError(UserError):
    def __init__(self, message: str):
        super().__init__(message, 403)


@dataclasses.dataclass
class Grants:
    addon: str
    own: frozenset
    read: frozenset  # tables, own included
    write: frozenset  # tables, own included
    kernel_read: frozenset
    kernel_write: frozenset

    def can_read(self, table: str, column: str | None = None) -> bool:
        if table in self.read or table in self.kernel_read or table in KERNEL_READ:
            return True
        if table == "ir_user":
            return not column or column in USER_COLUMNS
        return table.startswith("sqlite_")

    def can_write(self, table: str) -> bool:
        return table in self.write or table in self.kernel_write or table == "sqlite_sequence"

    def can_insert(self, table: str) -> bool:
        return self.can_write(table) or table in KERNEL_INSERT

    def fingerprint(self) -> str:
        return "|".join([self.addon, *sorted(self.read), "/", *sorted(self.write), "/", *sorted(self.kernel_read),
                         "/", *sorted(self.kernel_write)])


# ---------------------------------------------------------------------- what a system may touch
def _tables_of(P, entry: str) -> set[str]:
    """The tables of a declared entry: a model ("fleet.vehicle") or a whole system ("fleet"); none when absent."""
    if "." in entry:
        t = P.tables.get(entry)
        return {t.name} if t is not None else set()
    return {P.tables[m].name for m, a in P.model_addon.items() if a == entry and m in P.tables}


def access_errors(P, key: str) -> list[str]:
    """What is wrong in the ``[access]`` declarations of a system (part of the install contract)."""
    acc = P.manifests.get(key, {}).get("access", {})
    errors = []
    for k in acc:
        if k not in ("read", "write", "kernel_read", "kernel_write"):
            errors.append(f"[access] {k}: unknown (read, write, kernel_read, kernel_write)")
    for k in ("kernel_read", "kernel_write"):
        for t in acc.get(k, []):
            if key not in FIXED:
                errors.append(f"[access] {k} {t}: only the systems of the platform ({', '.join(FIXED)}) touch the kernel")
            elif t not in KERNEL_DECLARABLE:
                errors.append(f"[access] {k} {t}: not a kernel table that can be granted")
    for k in ("read", "write"):
        for e in acc.get(k, []):
            if not isinstance(e, str) or not re.fullmatch(r"[a-z_]+(\.[a-z_]+)?", e):
                errors.append(f"[access] {k} {e!r}: a model (system.model) or a system")
    return errors


def grants(P, key: str) -> Grants:
    acc = P.manifests.get(key, {}).get("access", {})
    own = _tables_of(P, key)
    read = set(own) | _tables_of(P, "base")
    for dep in P.closure(key):
        read |= _tables_of(P, dep)
    for e in acc.get("read", []):
        read |= _tables_of(P, e)
    write = set(own)
    for e in acc.get("write", []):
        write |= _tables_of(P, e)
    read |= write
    fixed = key in FIXED
    base_r, base_w = FIXED_KERNEL.get(key, (set(), set()))
    kr = frozenset(base_r | {t for t in acc.get("kernel_read", []) if fixed and t in KERNEL_DECLARABLE})
    kw = frozenset(base_w | {t for t in acc.get("kernel_write", []) if fixed and t in KERNEL_DECLARABLE})
    return Grants(key, frozenset(own), frozenset(read), frozenset(write), kr | kw, kw)


def _cached(P, key: str) -> Grants:
    cache = P.__dict__.setdefault("_grants", {})
    stamp = (len(P.tables), json.dumps(P.manifests.get(key, {}).get("access", {}), sort_keys=True),
             tuple(sorted(P.closure(key))))
    hit = cache.get(key)
    if hit is None or hit[0] != stamp:
        hit = cache[key] = (stamp, grants(P, key))
    return hit[1]


def current(c) -> str | None:
    """The system whose code runs on this connection now, or None for the kernel."""
    st = c.info.get(STACK) if c is not None else None
    return st[-1] if st else None


def current_grants(P, c) -> Grants | None:
    key = current(c)
    return _cached(P, key) if key else None


# ---------------------------------------------------------------------- checks of the environment
def check_read(P, c, model: str) -> None:
    g = current_grants(P, c)
    if g is None:
        return
    t = P.tables.get(model)
    if t is not None and not g.can_read(t.name):
        _deny(P, g.addon, "read", model)


def check_write(P, c, model: str) -> None:
    g = current_grants(P, c)
    if g is None:
        return
    t = P.tables.get(model)
    if t is not None and not g.can_write(t.name):
        _deny(P, g.addon, "write", model)


VERBS = {"read": "قراءة", "write": "تعديل", "schema": "تغيير بنية"}


def _deny(P, addon: str, verb: str, what: str):
    try:  # recorded apart, so that the refusal stays in the history although the transaction is undone
        with P.engine.begin() as c2:
            P.log(c2, "isolation_denied", addon, None, None, "system", f"{verb} {what}")
    except Exception:
        pass
    raise IsolationError(f"عزل الأنظمة: النظام «{addon}» لا يملك حق {VERBS.get(verb, verb)} «{what}». "
                         f"يُصرَّح بذلك في ملف تعريفه ([access]).")


# ---------------------------------------------------------------------- running a system's code
@contextlib.contextmanager
def running(P, c, key: str | None):
    """Run a block as the system ``key``: the environment checks and the database hold it to its grants."""
    if c is None or not key or key not in P.manifests:
        yield
        return
    st = c.info.setdefault(STACK, [])
    prev = st[-1] if st else None
    st.append(key)
    switched = prev != key
    try:
        if switched:
            _apply(P, c, key)
        try:
            yield
        except sa.exc.DBAPIError as e:
            what = _denied_table(c, e)
            if what is not None:
                _deny(P, key, what[0], what[1])
            raise
    finally:
        st.pop()
        if switched:
            try:
                _apply(P, c, prev)
            except sa.exc.DBAPIError:
                pass  # the transaction failed and is being undone: the role ends with it


@contextlib.contextmanager
def kernel(P, c):
    """Run a block as the kernel, inside a system's code: what the kernel writes for it (the audit log)."""
    key = current(c)
    if key is None:
        yield
        return
    st = c.info[STACK]
    st.append(None)
    _apply(P, c, None)
    try:
        yield
    finally:
        st.pop()
        try:
            _apply(P, c, key)
        except sa.exc.DBAPIError:
            pass  # the transaction failed and is being undone: the role ends with it


def attach(P):
    """Turn the database's refusals into an ``IsolationError`` where the query runs (SQLAlchemy's error event)."""
    @sa.event.listens_for(P.engine, "handle_error")
    def _translate(ctx):
        c = ctx.connection
        key = current(c) if c is not None else None
        if key and ctx.sqlalchemy_exception is not None:
            what = _denied_table(c, ctx.sqlalchemy_exception)
            if what is not None:
                _deny(P, key, what[0], what[1])


def run_hook(P, c, model: str, fn, *args):
    """Call a function of the system that owns ``model`` (on_create, after_write, scope...) as that system."""
    with running(P, c, P.model_addon.get(model)):
        return fn(*args)


def _denied_table(c, e) -> tuple[str, str] | None:
    """The refusal of the database behind an error, as (verb, table), or None when it is another error."""
    last = c.info.pop(LAST, None)
    if last:
        return last
    m = re.search(r"permission denied for (?:table|relation|sequence|column) (\w+)", str(getattr(e, "orig", e)))
    if m:
        first = (str(e.statement or "").lstrip().split() or [""])[0].upper()
        return ("write" if first in ("INSERT", "UPDATE", "DELETE") else "read"), m.group(1)
    return None


def mode(P) -> str:
    """How the database holds the systems: 'roles' (PostgreSQL), 'authorizer' (SQLite), or 'environment' (only the
    environment's checks: the PostgreSQL account of the platform may not create roles)."""
    if P.engine.dialect.name == "sqlite":
        return "authorizer"
    return "roles" if P.__dict__.get("_pg_roles") else "environment"


def _apply(P, c, key: str | None):
    if P.engine.dialect.name == "sqlite":
        dbapi = c.connection.dbapi_connection
        dbapi.set_authorizer(None if key is None else _authorizer(_cached(P, key), c.info))
    elif P.__dict__.get("_pg_roles"):
        c.exec_driver_sql("RESET ROLE" if key is None else f'SET LOCAL ROLE "{role_name(key)}"')


_ALLOWED = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_TRANSACTION, sqlite3.SQLITE_SAVEPOINT,
            getattr(sqlite3, "SQLITE_RECURSIVE", 33)}


def _authorizer(g: Grants, info: dict):
    def deny(verb, what):
        info[LAST] = (verb, what)
        return sqlite3.SQLITE_DENY

    def check(action, arg1, arg2, _db, _src):
        if action in _ALLOWED:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_READ:
            return sqlite3.SQLITE_OK if g.can_read(arg1, arg2) else deny("read", f"{arg1}.{arg2}" if arg2 else arg1)
        if action == sqlite3.SQLITE_INSERT:
            return sqlite3.SQLITE_OK if g.can_insert(arg1) else deny("write", arg1)
        if action in (sqlite3.SQLITE_UPDATE, sqlite3.SQLITE_DELETE):
            return sqlite3.SQLITE_OK if g.can_write(arg1) else deny("write", arg1)
        return deny("schema", str(arg1 or action))  # pragmas, attach, schema changes...
    return check


# ---------------------------------------------------------------------- PostgreSQL roles
def role_name(key: str) -> str:
    return ROLE_PREFIX + key


def sync_roles(P) -> str:
    """Create or refresh the role of every installed system, granted only its tables (PostgreSQL)."""
    if P.engine.dialect.name != "postgresql":
        return mode(P)
    keys = sorted(P.manifests)
    all_g = [_cached(P, k) for k in keys]
    finger = hashlib.sha256("\n".join(g.fingerprint() for g in all_g).encode()).hexdigest()
    with P.engine.begin() as c:
        me = c.execute(sa.text("SELECT rolsuper, rolcreaterole FROM pg_roles WHERE rolname = current_user")).first()
        if not me or not (me[0] or me[1]):
            P.__dict__["_pg_roles"] = False
            return mode(P)
        existing = {r[0] for r in c.execute(sa.text("SELECT tablename FROM pg_tables WHERE schemaname = current_schema()"))}
        done = c.execute(sa.select(P.ir_setting.c.value).where(P.ir_setting.c.key == "isolation.roles")).first()
    have_roles = set()
    with P.engine.connect() as c:
        have_roles = {r[0] for r in c.execute(sa.text("SELECT rolname FROM pg_roles WHERE rolname LIKE 'ehs\\_%'"))}
    if done and json.loads(done[0]) == finger and all(role_name(k) in have_roles for k in keys):
        P.__dict__["_pg_roles"] = True
        return mode(P)
    for k in keys:  # roles belong to the whole server: created once, granted per database
        if role_name(k) in have_roles:
            continue
        try:
            with P.engine.begin() as c:
                c.exec_driver_sql(f'CREATE ROLE "{role_name(k)}" NOLOGIN')
        except sa.exc.DBAPIError:
            pass  # created meanwhile by another platform on the same server
    with P.engine.begin() as c:
        for r in sorted(have_roles - {role_name(k) for k in keys}):  # a removed system keeps no right here
            c.exec_driver_sql(f'REVOKE ALL ON ALL TABLES IN SCHEMA public FROM "{r}"')
            c.exec_driver_sql(f'REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM "{r}"')
        kernel = [t for t in existing if t.startswith("ir_")]
        for g in all_g:
            r = f'"{role_name(g.addon)}"'
            c.exec_driver_sql(f"GRANT {r} TO CURRENT_USER")
            c.exec_driver_sql(f"REVOKE ALL ON ALL TABLES IN SCHEMA public FROM {r}")
            c.exec_driver_sql(f"REVOKE ALL ON ALL SEQUENCES IN SCHEMA public FROM {r}")
            for t in sorted(existing):
                if t in g.write or t in g.kernel_write:
                    c.exec_driver_sql(f'GRANT SELECT, INSERT, UPDATE, DELETE ON "{t}" TO {r}')
                elif t in g.read or t in g.kernel_read or t in KERNEL_READ:
                    c.exec_driver_sql(f'GRANT SELECT ON "{t}" TO {r}')
            for t in KERNEL_INSERT:
                if t in kernel:
                    c.exec_driver_sql(f'GRANT INSERT ON "{t}" TO {r}')
            if "ir_user" in kernel and "ir_user" not in g.kernel_read:
                cols = ", ".join(f'"{x}"' for x in USER_COLUMNS)
                c.exec_driver_sql(f'GRANT SELECT ({cols}) ON "ir_user" TO {r}')
            c.exec_driver_sql(f"GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA public TO {r}")
        c.execute(sa.delete(P.ir_setting).where(P.ir_setting.c.key == "isolation.roles"))
        c.execute(sa.insert(P.ir_setting).values(key="isolation.roles", value=json.dumps(finger)))
    P.__dict__["_pg_roles"] = True
    return mode(P)


def report(P) -> list[dict]:
    """What every installed system may touch, for the administrator (the isolation page)."""
    out = []
    for k in sorted(P.manifests):
        g = _cached(P, k)
        out.append({"addon": k, "own": sorted(g.own), "read": sorted(g.read - g.own), "write": sorted(g.write - g.own),
                    "kernel": sorted(g.kernel_read | KERNEL_READ) + ["ir_user(" + ", ".join(USER_COLUMNS) + ")"],
                    "kernel_write": sorted(g.kernel_write | KERNEL_INSERT)})
    return out
