"""The code check of a system, before its code is ever loaded: what would leave the rails of the isolation is refused.

The isolation of the systems (``ehimaya.guard``) holds a system's queries to its tables. A system's code could still
try to step around it: send raw SQL that changes its role, reach the engine or the driver's connection of the
platform, open files, start programs. This check reads the code (it never runs it) and refuses, in ``models.py`` and
``hooks.py``:

* a module outside a short list (the standard modules for dates, numbers, text and hashing, SQLAlchemy's query
  builder, and ``ehimaya``'s own helpers);
* the builtins that run or reach code and files: ``eval``, ``exec``, ``compile``, ``__import__``, ``open``,
  ``globals``, ``locals``, ``vars``, ``setattr``, ``delattr``, ``breakpoint``, ``input``; ``getattr`` only with a
  plain name written in the code;
* the names behind the database connection: ``engine``, ``connection``, ``dbapi_connection``, ``driver_connection``,
  ``raw_connection``, ``exec_driver_sql``, ``set_authorizer``, ``execution_options``, ``get_bind``, ``pool``,
  ``modules`` (except the system's own module); SQL written as text (``sa.text``, ``literal_column``...);
* the "dunder" names (``__class__``, ``__globals__``...), the doors of Python's introspection;
* SQL that changes who is speaking (``SET ROLE``, ``RESET ROLE``, ``SESSION AUTHORIZATION``, ``set_config``),
  ``PRAGMA`` and ``ATTACH``.

The migrations of a system are not checked: they change the schema, run only in an update the administrator
approved, after a copy of the database, and are part of the signed package. The install hooks of the three systems
of the platform (``base``, ``admin``, ``settings``) are not checked either: they come with the platform and load
its reference data from their own files.
"""

from __future__ import annotations

import ast
import re
from pathlib import Path

ALLOWED_MODULES = frozenset({
    "sqlalchemy", "datetime", "json", "re", "math", "hashlib", "hmac", "secrets", "statistics", "calendar",
    "collections", "dataclasses", "decimal", "enum", "functools", "itertools", "operator", "string", "textwrap",
    "typing", "unicodedata", "uuid", "base64", "bisect", "heapq", "copy", "random", "csv", "io", "zoneinfo",
    "xml.etree.ElementTree", "__future__",
    "ehimaya.env", "ehimaya.orm", "ehimaya.geo", "ehimaya.crypto", "ehimaya.sniff", "ehimaya",
})
EHIMAYA_NAMES = frozenset({"env", "orm", "geo", "crypto", "sniff"})
BUILTINS = frozenset({"eval", "exec", "compile", "__import__", "open", "globals", "locals", "vars", "setattr",
                      "delattr", "breakpoint", "input", "memoryview", "help"})
ATTRIBUTES = frozenset({"engine", "connection", "dbapi_connection", "driver_connection", "raw_connection",
                        "exec_driver_sql", "set_authorizer", "execution_options", "get_bind", "pool",
                        "f_globals", "f_locals", "f_back", "gi_frame", "tb_frame", "co_code"})
# SQL written as text, refused on the sqlalchemy module (``sa.text``) or imported from it
SQL_TEXT = frozenset({"text", "literal_column", "TextClause", "literal", "DDL"})
SQL = re.compile(r"\b(?:RESET\s+ROLE|SET\s+(?:LOCAL\s+)?ROLE|SESSION\s+AUTHORIZATION|SET_CONFIG|PRAGMA|ATTACH\s+DATABASE)\b",
                 re.IGNORECASE)
DUNDER_OK = frozenset({"__name__", "__doc__", "__init__", "__future__", "__func__", "__file__"})


def _plain_name(node) -> bool:
    """A name written in the code: a string, or an f-string that starts with written letters; never a dunder."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return not node.value.startswith("__")
    if isinstance(node, ast.JoinedStr) and node.values and isinstance(node.values[0], ast.Constant):
        head = str(node.values[0].value)
        return bool(head) and not head.startswith("_")
    return False


def check_source(src: str, where: str = "models.py", key: str | None = None) -> list[str]:
    """What the code check refuses in one file, as readable lines (empty: accepted)."""
    try:
        tree = ast.parse(src, filename=where)
    except SyntaxError as e:
        return [f"{where}:{e.lineno}: syntax error: {e.msg}"]
    out = []

    def bad(node, why):
        out.append(f"{where}:{getattr(node, 'lineno', '?')}: {why}")

    sa_names = {"sqlalchemy"}
    own_modules = set()  # P.modules["<this system>"]: a system reaches its own module only
    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            sa_names |= {a.asname or a.name for a in node.names if a.name == "sqlalchemy"}
        elif isinstance(node, ast.Subscript) and isinstance(node.value, ast.Attribute) and node.value.attr == "modules" \
                and isinstance(node.slice, ast.Constant) and node.slice.value == key:
            own_modules.add(id(node.value))

    for node in ast.walk(tree):
        if isinstance(node, ast.Import):
            for a in node.names:
                if a.name not in ALLOWED_MODULES:
                    bad(node, f"module {a.name} is not allowed")
        elif isinstance(node, ast.ImportFrom):
            mod = node.module or ""
            if node.level:
                bad(node, "relative imports are not allowed")
            elif mod == "ehimaya":
                for a in node.names:
                    if a.name not in EHIMAYA_NAMES:
                        bad(node, f"ehimaya.{a.name} is not allowed")
            elif mod not in ALLOWED_MODULES:
                bad(node, f"module {mod} is not allowed")
            else:
                for a in node.names:
                    if a.name == "*" or (mod == "sqlalchemy" and a.name in SQL_TEXT):
                        bad(node, f"{mod}.{a.name} is not allowed")
        elif isinstance(node, ast.Name) and isinstance(node.ctx, ast.Load):
            if node.id in BUILTINS:
                bad(node, f"{node.id} is not allowed")
            elif node.id.startswith("__") and node.id not in DUNDER_OK:
                bad(node, f"{node.id} is not allowed")
        elif isinstance(node, ast.Attribute):
            if node.attr in ATTRIBUTES:
                bad(node, f".{node.attr} is not allowed (the database is reached through env only)")
            elif node.attr == "modules" and id(node) not in own_modules:
                bad(node, ".modules is not allowed, except the system's own module")
            elif node.attr in SQL_TEXT and isinstance(node.value, ast.Name) and node.value.id in sa_names:
                bad(node, f"{node.value.id}.{node.attr} (SQL written as text) is not allowed")
            elif node.attr.startswith("__") and node.attr not in DUNDER_OK:
                bad(node, f".{node.attr} is not allowed")
        elif isinstance(node, ast.Call) and isinstance(node.func, ast.Name) and node.func.id in ("getattr", "hasattr"):
            name = node.args[1] if len(node.args) > 1 else None
            if not _plain_name(name):
                bad(node, f"{node.func.id} only with a plain name written in the code")
        elif isinstance(node, ast.Constant) and isinstance(node.value, (str, bytes)):
            v = node.value.decode("latin-1") if isinstance(node.value, bytes) else node.value
            if SQL.search(v):
                bad(node, "SQL that changes the role, the session or the database is not allowed")
    return out


def check_addon(path: Path, key: str, fixed: tuple = ("base", "admin", "settings")) -> list[str]:
    """The refusals of the code check for a system's folder (models.py and hooks.py)."""
    out = []
    for name in ("models.py", "hooks.py"):
        if name == "hooks.py" and key in fixed:
            continue
        f = Path(path) / name
        if f.exists():
            out += check_source(f.read_text(), f"{key}/{name}", key)
    return out
