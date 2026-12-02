"""إعدادات النظام والحسابات: العتبات الوطنية بحدودها وسجل تغييرها، والمراجع الجغرافية.

The depth of the e-Himaya settings module (services/api/app/modules/settings: thresholds and service; phase N, review
point 27), rebuilt as an independent system:

* The operational thresholds the system administrator tunes without a release, each with its group, its unit, its
  default and its bounds that the platform refuses to leave. The catalogue is built from the integer settings that the
  installed systems declare (``[[setting]]`` of their manifests), with the bounds known here (a setting of a new system
  takes 0 to ten times its default until it is given its own), and kept up to date after every install and update and every ten minutes.
* A threshold is changed only by the system administrator, with a reason, within its bounds; set back to its default
  with a reason; every change kept in its history (before, after, who, when, why). The change reaches the system that
  reads it at once (its setting).
* A value changed elsewhere (the systems' own settings page) is noticed every ten minutes: within the bounds it is adopted and
  written in the history as changed from outside; out of the bounds it is set back and the history says so.
"""

import json

import sqlalchemy as sa

from ehimaya.env import UserError
from ehimaya.orm import Char, Datetime, Integer, Many2one, Model, Selection, Text, action

UNITS = [("count", "عدد"), ("flag", "نعم (1) / لا (0)"), ("days", "أيام"), ("hours", "ساعات"), ("minutes", "دقائق"),
         ("seconds", "ثوان"), ("metres", "أمتار"), ("percent", "نسبة مئوية"), ("level", "درجة")]
# key: (unit, low, high); a setting not listed here takes 0 .. 10 x its default.
BOUNDS = {
    "alerts.max_days": ("days", 1, 30),
    "alerts.four_eyes": ("flag", 0, 1),
    "alerts.cap_actual": ("flag", 0, 1),
    "citizens.ready_max_hours": ("hours", 1, 24),
    "citizens.committee_max": ("count", 1, 30),
    "opscentres.critical_severity": ("level", 1, 5),
}
REASON_MIN = 5


# ---------------------------------------------------------------- pure rules
def spec_of(key, default):
    """(unit, low, high) of a threshold."""
    if key in BOUNDS:
        return BOUNDS[key]
    d = int(default or 0)
    return ("count", 0, max(10 * d, 1))


def bounds_error(value, low, high):
    if isinstance(value, bool) or not isinstance(value, int):
        return "عدد صحيح"
    if not low <= value <= high:
        return f"بين {low} و{high}"
    return None


def catalogue(manifests):
    """Every integer setting the installed systems declare: [(key, system, label, default)]."""
    out = []
    for system, man in sorted(manifests.items()):
        for st in man.get("setting", []):
            if st.get("kind") == "int":
                out.append((f"{system}.{st['key']}", system, st.get("string") or st["key"], int(st.get("default") or 0)))
    return out


# ---------------------------------------------------------------- the platform's settings
def current(env, key):
    r = env.c.execute(sa.select(env.P.ir_setting.c.value).where(env.P.ir_setting.c.key == key)).first()
    return json.loads(r.value) if r else None


def apply(env, key, value):
    t = env.P.ir_setting
    env.c.execute(sa.delete(t).where(t.c.key == key))
    env.c.execute(sa.insert(t).values(key=key, value=json.dumps(value)))


def _admin(env):
    if not env.user.is_admin:
        raise UserError("لمدير النظام وحده", 403)


class Parameter(Model):
    _name = "settings.parameter"
    _description = "عتبة وطنية"
    _rec_name = "key"
    _order = "system, key"
    _delete = "nobody"
    key = Char("المفتاح", readonly=True)
    label = Char("العتبة", readonly=True)
    system = Char("المنظومة", readonly=True)
    unit = Selection(UNITS, "الوحدة", readonly=True)
    number = Integer("القيمة", readonly=True, help="تتغير بزر «تغيير القيمة» مع السبب")
    default = Integer("القيمة الافتراضية", readonly=True)
    low = Integer("الحد الأدنى", readonly=True)
    high = Integer("الحد الأقصى", readonly=True)
    applies = Selection([("yes", "تطبقه منظومته"), ("no", "لا تطبقه منظومة")], "التطبيق", readonly=True, default="yes")
    help = Text("الشرح", list=False)
    changed_by = Char("آخر من غيّره", readonly=True, list=False)
    changed_at = Datetime("وقت آخر تغيير", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("العتبات من المنظومات المنصبة", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        _admin(env)
        return {k: v for k, v in vals.items() if k == "help"}

    def _set(cls, env, rec, value, reason, kind):
        _admin(env)
        if len((reason or "").strip()) < REASON_MIN:
            raise UserError(f"السبب مطلوب ({REASON_MIN} أحرف على الأقل)", 400)
        try:
            value = int(value)
        except (TypeError, ValueError):
            raise UserError("عدد صحيح", 400)
        err = bounds_error(value, rec["low"], rec["high"])
        if err:
            raise UserError(f"{rec['label']}: {err}", 400)
        if value == rec["number"]:
            raise UserError("القيمة نفسها", 409)
        record(env, rec, value, kind, reason.strip(), env.user.name)

    @action("تغيير القيمة", params=[{"name": "value", "string": "القيمة الجديدة", "kind": "integer", "required": True},
                                    {"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def change(cls, env, rec, value, reason):
        cls._set(cls, env, rec, value, reason, "change")

    @action("الرجوع إلى الافتراضي", params=[{"name": "reason", "string": "السبب", "kind": "text", "required": True}])
    def reset(cls, env, rec, reason):
        cls._set(cls, env, rec, rec["default"], reason, "reset")


def record(env, rec, value, kind, reason, by):
    env.c.execute(sa.update(env.table("settings.parameter")).where(env.table("settings.parameter").c.id == rec["id"])
                  .values(number=value, changed_by=by, changed_at=env.now))
    if rec["applies"] == "yes":
        apply(env, rec["key"], value)
    env.create("settings.change", {"_system": True, "parameter_id": rec["id"], "kind": kind, "before": rec["number"], "after": value,
                                   "reason": reason, "by": by, "at": env.now})


class Change(Model):
    _name = "settings.change"
    _description = "تغيير عتبة"
    _rec_name = "parameter_id"
    _order = "at desc, id desc"
    _delete = "nobody"
    parameter_id = Many2one("settings.parameter", "العتبة", readonly=True)
    kind = Selection([("change", "تغيير"), ("reset", "رجوع إلى الافتراضي"), ("outside", "تغيّر من خارج الإعدادات"),
                      ("restored", "أُعيد إلى حدوده"), ("legacy", "من الإصدار الأول")], "النوع", readonly=True)
    before = Integer("قبل", readonly=True)
    after = Integer("بعد", readonly=True)
    reason = Char("السبب", readonly=True)
    by = Char("من", readonly=True)
    at = Datetime("الوقت", readonly=True)

    @classmethod
    def on_create(cls, env, vals):
        if not vals.pop("_system", False):
            raise UserError("يُسجَّل مع التغيير", 409)
        return vals

    @classmethod
    def on_write(cls, env, rec, vals):
        raise UserError("سجل التغييرات لا يُعدَّل", 409)


def sync(env):
    """The catalogue from the installed systems: a new threshold added (its value the system's current one when within
    bounds), the label and bounds kept up to date; a threshold of a system no longer installed stops applying."""
    t = env.table("settings.parameter")
    have = {r.key: dict(r._mapping) for r in env.c.execute(sa.select(t))}
    seen = set()
    for key, system, label, default in catalogue(env.P.manifests):
        unit, low, high = spec_of(key, default)
        seen.add(key)
        cur = current(env, key)
        value = cur if isinstance(cur, int) and not isinstance(cur, bool) and low <= cur <= high else default
        if key not in have:
            env.create("settings.parameter", {"_system": True, "key": key, "label": label, "system": system, "unit": unit, "number": value,
                                              "default": default, "low": low, "high": high, "applies": "yes"})
        else:
            env.c.execute(sa.update(t).where(t.c.id == have[key]["id"]).values(label=label, system=system, unit=unit, default=default,
                                                                               low=low, high=high, applies="yes"))
    for key, row in have.items():
        if key not in seen and row["applies"] == "yes":
            env.c.execute(sa.update(t).where(t.c.id == row["id"]).values(applies="no"))


def tick(env):
    """Every ten minutes: the catalogue from the systems installed; a value changed outside the settings is adopted within its bounds, or set back."""
    sync(env)
    out = {"adopted": 0, "restored": 0}
    t = env.table("settings.parameter")
    for r in env.c.execute(sa.select(t).where(t.c.applies == "yes")).fetchall():
        rec = dict(r._mapping)
        cur = current(env, rec["key"])
        if cur is None or cur == rec["number"]:
            continue
        if isinstance(cur, int) and not isinstance(cur, bool) and rec["low"] <= cur <= rec["high"]:
            env.c.execute(sa.update(t).where(t.c.id == rec["id"]).values(number=cur, changed_by="خارج الإعدادات", changed_at=env.now))
            env.create("settings.change", {"_system": True, "parameter_id": rec["id"], "kind": "outside", "before": rec["number"], "after": cur,
                                           "reason": "تغيّرت من صفحة إعدادات المنظومة", "by": "المنظومة", "at": env.now})
            out["adopted"] += 1
        else:
            apply(env, rec["key"], rec["number"])
            env.create("settings.change", {"_system": True, "parameter_id": rec["id"], "kind": "restored", "before": None, "after": rec["number"],
                                           "reason": f"قيمة خارج حدودها ({cur}) أُعيدت", "by": "المنظومة", "at": env.now})
            out["restored"] += 1
    return out
