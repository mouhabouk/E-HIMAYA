"""Fields and models. An addon declares its models as classes; the kernel turns each one into a table.

    class Vehicle(Model):
        _name = "fleet.vehicle"
        _description = "وسيلة"
        plate = Char("رقم اللوحة", required=True)
        unit_id = Many2one("base.unit", "الوحدة")

The table is ``fleet_vehicle``. A Many2one may only point to a model of the same addon or of an addon listed in
``depends``: that is the contract that keeps every system independent (checked at install time).
"""

import datetime as dt
import json

import sqlalchemy as sa

from ehimaya.crypto import Encrypted


def _utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


class Field:
    kind = "char"

    def __init__(self, string, required=False, list=True, help=None, default=None, readonly=False, encrypted=False,
                 search=None):
        self.string, self.required, self.list, self.help = string, required, list, help
        self.default, self.readonly, self.name, self.model = default, readonly, None, None
        # encrypted: stored with AES-256-GCM (ehimaya.crypto); search: whole words found through blind indexes
        self.encrypted = encrypted
        self.search = (self.kind in ("char", "text", "selection")) if search is None else search

    @property
    def context(self) -> str:
        return f"{self.model}.{self.name}"

    def column(self) -> sa.Column:
        if self.encrypted:
            return sa.Column(self.name, Encrypted(self.context), nullable=not self.required)
        return sa.Column(self.name, self.sa_type(), nullable=not self.required)

    def extra_columns(self) -> list[sa.Column]:
        """The blind index of an encrypted field that can be searched."""
        if self.encrypted and self.search:
            return [sa.Column(f"{self.name}__bi", sa.Text(), nullable=True)]
        return []

    def sa_type(self):
        return sa.String(255)

    def describe(self) -> dict:
        return {"name": self.name, "kind": self.kind, "string": self.string, "required": self.required,
                "list": self.list, "help": self.help, "readonly": self.readonly, "encrypted": self.encrypted}

    def parse(self, value):
        return value


class Char(Field):
    pass


class Text(Field):
    kind = "text"

    def __init__(self, string, **kw):
        kw.setdefault("list", False)
        super().__init__(string, **kw)

    def sa_type(self):
        return sa.Text()


class Integer(Field):
    kind = "integer"

    def sa_type(self):
        return sa.Integer()

    def parse(self, v):
        return None if v in (None, "") else int(v)


class Float(Field):
    kind = "float"

    def sa_type(self):
        return sa.Float()

    def parse(self, v):
        return None if v in (None, "") else float(v)


class Boolean(Field):
    kind = "boolean"

    def sa_type(self):
        return sa.Boolean()

    def parse(self, v):
        return bool(v) if not isinstance(v, str) else v.lower() in ("1", "true", "yes", "on")


class Date(Field):
    kind = "date"

    def sa_type(self):
        return sa.Date()

    def parse(self, v):
        return dt.date.fromisoformat(v) if isinstance(v, str) and v else (v or None)


class Datetime(Field):
    kind = "datetime"

    def sa_type(self):
        return sa.DateTime()

    def parse(self, v):
        return dt.datetime.fromisoformat(v) if isinstance(v, str) and v else (v or None)


class Json(Field):
    """A structured value (answers of a card, a payload): a dictionary or a list."""
    kind = "json"

    def __init__(self, string, **kw):
        kw.setdefault("list", False)
        kw.setdefault("search", False)
        super().__init__(string, **kw)

    def sa_type(self):
        return sa.JSON()

    def parse(self, v):
        if isinstance(v, str):
            return json.loads(v) if v.strip() else None
        return v


class Selection(Field):
    kind = "selection"

    def __init__(self, options, string, transitions=None, **kw):
        """``transitions``: for a workflow field, the states each state may move to ({"new": ["open"], ...}).
        Such a field changes only through the state endpoint, which checks the move and records it."""
        super().__init__(string, **kw)
        self.options = list(options)
        self.transitions = transitions
        if transitions:
            self.readonly = True

    def sa_type(self):
        return sa.String(64)

    def describe(self):
        return {**super().describe(), "options": self.options, "transitions": self.transitions}

    def parse(self, v):
        if v in (None, ""):
            return None
        if v not in [k for k, _ in self.options]:
            raise ValueError(f"{self.string}: unknown choice {v}")
        return v


class Many2one(Field):
    kind = "many2one"

    def __init__(self, comodel, string, ondelete=None, **kw):
        super().__init__(string, **kw)
        self.comodel = comodel
        self.ondelete = ondelete or ("CASCADE" if self.required else "SET NULL")

    def column(self):
        """A real foreign key: the database itself refuses a reference to a record that does not exist."""
        fk = sa.ForeignKey(f"{self.comodel.replace('.', '_')}.id", ondelete=self.ondelete)
        return sa.Column(self.name, sa.Integer(), fk, nullable=not self.required, index=True)

    def describe(self):
        return {**super().describe(), "comodel": self.comodel}

    def parse(self, v):
        return None if v in (None, "") else int(v)


def applies(when, rec) -> bool:
    """``when`` of a button: {field: [allowed values]} or {field: "set" | "unset"}."""
    for k, v in (when or {}).items():
        x = rec.get(k)
        x = x[0] if isinstance(x, list) else x
        if v == "set" and x in (None, ""):
            return False
        if v == "unset" and x not in (None, ""):
            return False
        if isinstance(v, list) and x not in v:
            return False
    return True


def action(string, states=None, confirm=None, params=None, danger=False, admin=False, when=None):
    """A button of the form, run on the server: ``def claim(cls, env, rec, **params)``.

    ``states``: the values of the workflow field in which the button shows; ``when``: other conditions on the record
    ({"escalation_state": ["referred"]}, {"claimed_room": "unset"}); ``params``: what the button asks
    ([{"name", "string", "kind", "required", "options"}]); ``admin``: for the system administrator only."""
    def deco(fn):
        fn._action = {"name": fn.__name__, "string": string, "states": states, "confirm": confirm,
                      "params": params or [], "danger": danger, "admin": admin, "when": when}
        return fn
    return deco


class Model:
    _name: str = ""
    _description: str = ""
    _order: str = "id desc"
    _rec_name: str = "name"
    _workflow: str | None = None  # the Selection field with transitions, shown as the status bar
    _kanban: str | None = None  # the field the board groups by (Odoo's kanban), the workflow by default
    _attachments: bool = False  # files may be attached to the records (checked, encrypted at rest)
    _frozen: bool = False  # the form is filled at creation only; afterwards the record changes by its buttons
    _delete: str = "user"  # who may delete a record: "user", "admin", or "nobody" (records that are kept for good)
    _fields: dict
    _actions: dict

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        cls._fields, cls._actions = {}, {}
        for base in reversed(cls.__mro__[1:]):
            cls._fields.update(getattr(base, "_fields", {}))
            cls._actions.update(getattr(base, "_actions", {}))
        for k, v in list(vars(cls).items()):
            if isinstance(v, Field):
                v.name, v.model = k, cls._name
                cls._fields[k] = v
            elif callable(v) and hasattr(v, "_action"):
                cls._actions[k] = v

    # hooks a system may define (env: ehimaya.env.Env) ------------------------------------------------------------
    @classmethod
    def on_create(cls, env, vals: dict) -> dict:
        """Before a record is created: complete or check its values."""
        return vals

    @classmethod
    def after_create(cls, env, rec: dict) -> None:
        """After a record is created, in the same transaction."""

    @classmethod
    def on_write(cls, env, rec: dict, vals: dict) -> dict:
        """Before a record is changed: ``rec`` as it is, ``vals`` what changes."""
        return vals

    @classmethod
    def after_write(cls, env, rec: dict, old: dict) -> None:
        """After a record was changed (not by a workflow move), in the same transaction: ``rec`` as it is now,
        ``old`` as it was."""

    @classmethod
    def on_state(cls, env, rec: dict, old: str | None, new: str, note: str | None) -> dict:
        """A move of the workflow field (already checked against the transitions): extra values to write."""
        return {}

    @classmethod
    def scope(cls, env):
        """The records the user may see, as a condition on the table (None: all). The server applies it to every
        list, read, change, action and deletion: a record outside it does not exist for that user."""
        return None

    @classmethod
    def table_name(cls) -> str:
        return cls._name.replace(".", "_")

    @classmethod
    def columns(cls) -> list[sa.Column]:
        return [sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True)] + \
               [f.column() for f in cls._fields.values()] + \
               [x for f in cls._fields.values() for x in f.extra_columns()] + \
               [sa.Column("create_date", sa.DateTime(), default=_utcnow),
                sa.Column("write_date", sa.DateTime(), default=_utcnow, onupdate=_utcnow)]

    @classmethod
    def describe(cls) -> dict:
        rec = cls._rec_name if cls._rec_name in cls._fields else next(iter(cls._fields), "id")
        return {"model": cls._name, "string": cls._description, "rec_name": rec, "workflow": cls._workflow,
                "kanban": cls._kanban or cls._workflow, "attachments": cls._attachments, "delete": cls._delete,
                "frozen": cls._frozen, "actions": [a._action for a in cls._actions.values()],
                "fields": [f.describe() for f in cls._fields.values()]}
