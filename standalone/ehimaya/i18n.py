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
