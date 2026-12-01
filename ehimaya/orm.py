"""Fields and models. An addon declares its models as classes; the kernel turns each one into a table.

    class Vehicle(Model):
        _name = "fleet.vehicle"
        _description = "مركبة"
        plate = Char("رقم اللوحة", required=True)
        unit_id = Many2one("base.unit", "الوحدة")

The table is ``fleet_vehicle``. A Many2one may only point to a model of the same addon or of an addon listed in
``depends``: that is the contract that keeps every system independent (checked at install time).
"""

import datetime as dt

import sqlalchemy as sa


def _utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


class Field:
    kind = "char"

    def __init__(self, string, required=False, list=True, help=None, default=None, readonly=False):
        self.string, self.required, self.list, self.help = string, required, list, help
        self.default, self.readonly, self.name = default, readonly, None

    def column(self) -> sa.Column:
        return sa.Column(self.name, self.sa_type(), nullable=not self.required)

    def sa_type(self):
        return sa.String(255)

    def describe(self) -> dict:
        return {"name": self.name, "kind": self.kind, "string": self.string, "required": self.required,
                "list": self.list, "help": self.help, "readonly": self.readonly}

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


class Selection(Field):
    kind = "selection"

    def __init__(self, options, string, **kw):
        super().__init__(string, **kw)
        self.options = list(options)

    def sa_type(self):
        return sa.String(64)

    def describe(self):
        return {**super().describe(), "options": self.options}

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


class Model:
    _name: str = ""
    _description: str = ""
    _order: str = "id desc"
    _rec_name: str = "name"
    _fields: dict

    def __init_subclass__(cls, **kw):
        super().__init_subclass__(**kw)
        cls._fields = {}
        for base in reversed(cls.__mro__[1:]):
            cls._fields.update(getattr(base, "_fields", {}))
        for k, v in list(vars(cls).items()):
            if isinstance(v, Field):
                v.name = k
                cls._fields[k] = v

    @classmethod
    def table_name(cls) -> str:
        return cls._name.replace(".", "_")

    @classmethod
    def columns(cls) -> list[sa.Column]:
        return [sa.Column("id", sa.Integer(), primary_key=True, autoincrement=True)] + \
               [f.column() for f in cls._fields.values()] + \
               [sa.Column("create_date", sa.DateTime(), default=_utcnow),
                sa.Column("write_date", sa.DateTime(), default=_utcnow, onupdate=_utcnow)]

    @classmethod
    def describe(cls) -> dict:
        rec = cls._rec_name if cls._rec_name in cls._fields else next(iter(cls._fields), "id")
        return {"model": cls._name, "string": cls._description, "rec_name": rec,
                "fields": [f.describe() for f in cls._fields.values()]}
