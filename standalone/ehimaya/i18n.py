"""The labels of the systems in French and English (platform 1.11.0).

A system is written in Arabic: the strings of its models (the model, its fields and their help, the choices, the
buttons and their questions) and of its manifest (its menus, its summary). Next to its models, a system ships
``i18n.json``: ``{"<the Arabic string>": {"fr": "...", "en": "..."}}``. The platform merges the files of the installed
systems and gives each screen its labels in the language of the interface (the ``X-Lang`` header). A string without a
translation stays in Arabic: nothing is ever hidden for a missing word. ``tests/test_i18n.py`` refuses a string of a
system without its French and English."""
import copy
import json

LANGS = ("fr", "en")


class Labels:
    def __init__(self, platform):
        self.p = platform
        self._key, self._map = None, {}
        self._rx_key, self._rx = None, []

    def table(self) -> dict:
        """The merged translations of the installed systems, read again when a system is installed or updated."""
        key = tuple(sorted((k, str(m.get("version"))) for k, m in self.p.manifests.items()))
        if key != self._key:
            out = {}
            for k in sorted(self.p.manifests):
                f = self.p.addons_dir / k / "i18n.json"
                if f.is_file():
                    try:
                        data = json.loads(f.read_text("utf-8"))
                    except ValueError:
                        continue
                    out.update({s: t for s, t in data.items() if isinstance(t, dict)})
            self._map, self._key = out, key
        return self._map

    def word(self, s, lang: str):
        if lang not in LANGS or not isinstance(s, str) or not s:
            return s
        t = self.table().get(s) or {}
        return t.get(lang) or s

    def names(self, d) -> dict:
        """{"ar": ...} with its French and English added where they are missing."""
        if not isinstance(d, dict) or not isinstance(d.get("ar"), str):
            return d
        return {**{lang: self.word(d["ar"], lang) for lang in LANGS}, **{k: v for k, v in d.items() if v}}

    def message(self, text, lang: str):
        """A refusal in the language asked: the exact string, else the template it was made from."""
        if lang not in LANGS or not isinstance(text, str) or not _AR.search(text):
            return text
        table = {**kernel_table(), **self.table()}
        hit = table.get(text)
        if hit and hit.get(lang):
            return hit[lang]
        if self._rx_key != (len(table), self._key):
            self._rx = [(_pattern(k), v) for k, v in table.items() if _HOLE.search(k)]
            self._rx.sort(key=lambda x: -len(x[0][0].pattern))  # the longest template first: the most specific
            self._rx_key = (len(table), self._key)
        for (rx, holes), v in self._rx:
            m = rx.match(text)
            if m and v.get(lang):
                vals = {h: self._value(g, lang, table) for h, g in zip(holes, m.groups())}
                try:
                    return _HOLE.sub(lambda mm: vals.get(int(mm.group(1)), mm.group(0)), v[lang])
                except Exception:  # noqa: BLE001 - a broken translation leaves the Arabic
                    return text
        return text


    def deep(self, obj, lang: str):
        """The strings of a button's result (a list, a dict) in the language asked: what the table knows."""
        if lang not in LANGS:
            return obj
        if isinstance(obj, str):
            return self.message(obj, lang)
        if isinstance(obj, list):
            return [self.deep(x, lang) for x in obj]
        if isinstance(obj, dict):
            return {k: self.deep(v, lang) for k, v in obj.items()}
        return obj

    def _value(self, v: str, lang: str, table: dict) -> str:
        """A value inside a message: a word of the table (a state, a field), a list of them, or kept as it is."""
        t = table.get(v)
        if t and t.get(lang):
            return t[lang]
        if "، " in v:
            return ", ".join(self._value(x, lang, table) for x in v.split("، "))
        return v

    def model(self, desc: dict, lang: str) -> dict:
        """A model's description (Model.describe()) in the language asked."""
        if lang not in LANGS:
            return desc
        w = lambda s: self.word(s, lang)  # noqa: E731
        d = copy.deepcopy(desc)
        d["string"] = w(d.get("string"))
        for f in d.get("fields", []):
            f["string"], f["help"] = w(f.get("string")), w(f.get("help"))
            if f.get("options"):
                f["options"] = [[k, w(v)] for k, v in f["options"]]
        for a in d.get("actions", []):
            a["string"], a["confirm"] = w(a.get("string")), w(a.get("confirm"))
            for prm in a.get("params") or []:
                prm["string"] = w(prm.get("string"))
                if prm.get("options"):
                    prm["options"] = [[o[0], w(o[1])] if isinstance(o, (list, tuple)) and len(o) == 2 else o for o in prm["options"]]
        return d


def lang_of(request) -> str:
    lang = (request.headers.get("x-lang") or request.query_params.get("lang") or "ar").lower()[:2]
    return lang if lang in LANGS else "ar"


# ------------------------------------------------------------------ the messages of refusal (platform 1.13.0)
# A refusal (UserError, AuthError, HTTPException...) is written in Arabic where it is raised, often with values in it:
# f"لا يمكن الانتقال من «{old}» إلى «{new}»". Its translation is keyed by its template, the values numbered in order:
# "لا يمكن الانتقال من «{0}» إلى «{1}»": {"fr": "Impossible de passer de «{0}» à «{1}»", ...}. The values themselves are
# translated where they are words of the table (a state, a field), and kept as they are otherwise (a name, a number).
import ast
import re

RAISERS = {"UserError", "AuthError", "HTTPException", "IsolationError", "fail", "post"}
_AR = re.compile("[\u0600-\u06FF]")
CHECKS = re.compile(r"(error|check|^can_|_ok$)")  # the names of the checks that return a refusal
_HOLE = re.compile(r"\{(\d+)\}")


def _template(node) -> str | None:
    """The template of a message expression: a string, an f-string, or strings and values joined by +."""
    if isinstance(node, ast.Constant) and isinstance(node.value, str):
        return node.value.replace("{", "{{").replace("}", "}}")
    if isinstance(node, ast.JoinedStr):
        out = []
        for v in node.values:
            if isinstance(v, ast.Constant):
                out.append(str(v.value).replace("{", "{{").replace("}", "}}"))
            else:
                out.append("{}")
        return "".join(out)
    if isinstance(node, ast.BinOp) and isinstance(node.op, ast.Add):
        a, b = _template(node.left), _template(node.right)
        return (a if a is not None else "{}") + (b if b is not None else "{}")
    return None


def _number(t: str) -> str:
    n = iter(range(1000))
    t = re.sub(r"(?<!\{)\{\}(?!\})", lambda _m: "{%d}" % next(n), t)
    return t.replace("{{", "{").replace("}}", "}")


def messages_of(source: str) -> list[str]:
    """The Arabic message templates a Python source raises, in order of appearance."""
    out = []
    tree = ast.parse(source)
    for fn in ast.walk(tree):  # a check that returns its refusal for the caller to raise: period_error, can_revoke...
        if isinstance(fn, ast.FunctionDef) and CHECKS.search(fn.name):
            for node in ast.walk(fn):
                if isinstance(node, ast.Return) and isinstance(node.value, (ast.Constant, ast.JoinedStr)):
                    t = _template(node.value)
                    if t is not None and _AR.search(t) and _number(t) not in out:
                        out.append(_number(t))
    for node in ast.walk(tree):
        if not isinstance(node, ast.Call) or not node.args:
            continue
        name = node.func.id if isinstance(node.func, ast.Name) else getattr(node.func, "attr", None)
        if name not in RAISERS:
            continue
        if name == "post":  # env.post(model, rid, kind, body): a line the system writes on a record's timeline
            arg = node.args[3] if len(node.args) > 3 else next((k.value for k in node.keywords if k.arg == "body"), None)
            if arg is None:
                continue
        else:
            arg = node.args[1] if name == "HTTPException" and len(node.args) > 1 else node.args[0]
        t = _template(arg)
        if t is not None and _AR.search(t):
            t = _number(t)
            if t not in out:
                out.append(t)
    return out


def _pattern(t: str):
    parts = _HOLE.split(t)
    rx = "".join(re.escape(p) if i % 2 == 0 else "(.*?)" for i, p in enumerate(parts))
    return re.compile("^" + rx + "$", re.S), [int(p) for p in parts[1::2]]


KERNEL = None  # the kernel's own translations (ehimaya/i18n.json), read once


def kernel_table() -> dict:
    global KERNEL
    if KERNEL is None:
        from pathlib import Path
        f = Path(__file__).with_name("i18n.json")
        KERNEL = json.loads(f.read_text("utf-8")) if f.is_file() else {}
    return KERNEL


