"""The environment a system's code works in (hooks, buttons, periodic jobs): one transaction, one user, the time.

    def claim(cls, env, rec):
        env.write("reports.report", rec["id"], {"claimed_room": env.user.room})
        env.post("reports.report", rec["id"], "claim", "تكفلت الغرفة بالبلاغ")

Every change made through ``env`` runs the model's hooks, keeps the blind indexes of encrypted fields and the
automatic position (governorate, delegation, sector), and is part of the same transaction: an error undoes all of it.
"""

import datetime as dt
import json
from types import SimpleNamespace

import sqlalchemy as sa

from ehimaya import audit, crypto
from ehimaya.orm import Many2one


class UserError(Exception):
    """A refusal to show to the user as it is (HTTP 400/409), never a crash."""

    def __init__(self, message: str, status: int = 400):
        super().__init__(message)
        self.status = status


SYSTEM = SimpleNamespace(id=None, login="system", name="المنظومة", is_admin=True, room="central", apps="[]")


def utcnow():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


class Env:
    def __init__(self, P, c, user=None, now=None):
        self.P, self.c, self.user = P, c, user or SYSTEM
        self.now = now or utcnow()

    # ------------------------------------------------------------------ reading
    def table(self, model: str) -> sa.Table:
        from ehimaya import guard
        guard.check_read(self.P, self.c, model)
        return self.P.tables[model]

    def _hook(self, model: str, fn, *args):
        """Call a hook of the system that owns ``model``, as that system (ehimaya.guard)."""
        from ehimaya import guard
        return guard.run_hook(self.P, self.c, model, fn, *args)

    def _listeners(self, model: str, event: str, *args):
        from ehimaya import guard
        for addon, fn in self.P.listeners(model, event, with_addon=True):
            with guard.running(self.P, self.c, addon):
                fn(self, *args)

    def _check_write(self, model: str):
        from ehimaya import guard
        guard.check_write(self.P, self.c, model)

    def model(self, model: str):
        return self.P.models[model]

    def scoped(self, model: str, stmt):
        cond = self._hook(model, self.model(model).scope, self)
        return stmt if cond is None else stmt.where(cond)

    def get(self, model: str, rid: int, scoped: bool = False) -> dict | None:
        t = self.table(model)
        stmt = sa.select(t).where(t.c.id == rid)
        if scoped:
            stmt = self.scoped(model, stmt)
        r = self.c.execute(stmt).first()
        return dict(r._mapping) if r else None

    def search(self, model: str, where=None, order=None, limit=None) -> list[dict]:
        t = self.table(model)
        stmt = sa.select(t)
        if where is not None:
            stmt = stmt.where(where)
        if order is not None:
            stmt = stmt.order_by(order)
        if limit:
            stmt = stmt.limit(limit)
        return [dict(r._mapping) for r in self.c.execute(stmt)]

    def setting(self, key: str, default=None):
        r = self.c.execute(sa.select(self.P.ir_setting.c.value).where(self.P.ir_setting.c.key == key)).first()
        return json.loads(r.value) if r else default

    def ref(self, name: str) -> int | None:
        r = self.c.execute(sa.select(self.P.ir_ref.c.res_id).where(self.P.ir_ref.c.name == name)).first()
        return r.res_id if r else None

    # ------------------------------------------------------------------ writing
    def _complete(self, cls, vals: dict) -> dict:
        from ehimaya import geo
        if {"lat", "lon", "sector_id"} <= set(cls._fields) and vals.get("lat") is not None and vals.get("lon") is not None:
            where = geo.locate(self.P, vals["lat"], vals["lon"])
            for k in ("governorate_id", "delegation_id", "sector_id"):
                if k in cls._fields:
                    vals[k] = where[k][0] if where else None
        for name, f in cls._fields.items():
            if f.encrypted and f.search and name in vals:
                vals[f"{name}__bi"] = crypto.tokens(vals[name], f.context)
        return vals

    def create(self, model: str, vals: dict) -> dict:
        cls = self.model(model)
        self._check_write(model)
        vals = dict(vals)
        for f in cls._fields.values():
            if f.default is not None and vals.get(f.name) is None:
                vals[f.name] = self._hook(model, f.default, self) if callable(f.default) else f.default
        vals = self._hook(model, cls.on_create, self, vals) or vals
        missing = [f.string for f in cls._fields.values() if f.required and vals.get(f.name) in (None, "")]
        if missing:
            raise UserError("مطلوب: " + "، ".join(missing))
        vals = self._complete(cls, vals)
        rid = self.c.execute(sa.insert(self.table(model)).values(**vals, create_date=self.now, write_date=self.now)
                             ).inserted_primary_key[0]
        rec = self.get(model, rid)
        audit.record(self.P, self.c, "create", model, rid, audit.diff(self.P, model, None, rec), self.user)
        if cls._workflow:
            self.post(model, rid, "create", None, {"state": rec.get(cls._workflow)})
        self._hook(model, cls.after_create, self, rec)
        self._listeners(model, "create", self.get(model, rid))
        self._event(f"{model}.create", model, rid, {})
        return rec

    def write(self, model: str, rid: int, vals: dict, hooks: bool = True) -> dict:
        cls = self.model(model)
        self._check_write(model)
        rec = self.get(model, rid)
        if rec is None:
            raise UserError("السجل غير موجود", 404)
        if hooks:
            vals = self._hook(model, cls.on_write, self, rec, dict(vals)) or vals
        vals = self._complete(cls, dict(vals))
        if vals:
            t = self.table(model)
            self.c.execute(sa.update(t).where(t.c.id == rid).values(**vals, write_date=self.now))
            audit.record(self.P, self.c, "write", model, rid, audit.diff(self.P, model, rec, self.get(model, rid)), self.user)
        if hooks and vals:
            self._hook(model, cls.after_write, self, self.get(model, rid), rec)
            self._listeners(model, "write", self.get(model, rid), rec)
        return {**rec, **vals}

    def unlink(self, model: str, rid: int) -> None:
        """Delete a record (the rule of each foreign key applies to its children); the audit log keeps its values."""
        self._check_write(model)
        rec = self.get(model, rid)
        if rec is None:
            raise UserError("السجل غير موجود", 404)
        t = self.table(model)
        self.c.execute(sa.delete(t).where(t.c.id == rid))
        audit.record(self.P, self.c, "delete", model, rid, audit.diff(self.P, model, rec, None), self.user)

    def set_state(self, model: str, rid: int, new: str, note: str | None = None, check: bool = True) -> dict:
        """Move the workflow field, checked against its transitions, recorded on the record's timeline."""
        cls = self.model(model)
        self._check_write(model)
        fname = cls._workflow
        f = cls._fields[fname]
        rec = self.get(model, rid)
        old = rec[fname]
        if new not in [k for k, _ in f.options]:
            raise UserError(f"{f.string}: {new} غير معروفة")
        if check and old is not None and new not in (f.transitions or {}).get(old, []):
            labels = dict(f.options)
            raise UserError(f"لا يمكن الانتقال من «{labels.get(old, old)}» إلى «{labels.get(new, new)}»", 409)
        extra = self._hook(model, cls.on_state, self, rec, old, new, note) or {}
        rec = self.write(model, rid, {fname: new, **extra}, hooks=False)
        labels = dict(f.options)
        self.post(model, rid, "state", note, {"from": old, "to": new, "from_label": labels.get(old), "to_label": labels.get(new)})
        self._listeners(model, "state", self.get(model, rid), old, new, note)
        self._event(f"{model}.state", model, rid, {"from": old, "to": new, "note": note})
        return rec

    def _event(self, topic: str, model: str | None, rid: int | None, payload: dict) -> None:
        from ehimaya import events
        events.emit(self.P, self.c, topic, model, rid, payload, at=self.now)

    def emit(self, name: str, payload: dict | None = None, model: str | None = None, res_id: int | None = None) -> None:
        """A system's own event, ``<system>.<name>``, for the systems that subscribe to it (ehimaya.events). It is
        written with the change: undone with it, delivered after it."""
        from ehimaya import events, guard
        key = guard.current(self.c)
        if key is None or not name or "." in name:
            raise UserError("an event is emitted by a system's code, with a plain name")
        events.emit(self.P, self.c, f"{key}.{name}", model, res_id, payload, addon=key, at=self.now)

    def bridge_send(self, event: str, payload: dict, key: str) -> int:
        """A message to the integrated platform (ehimaya.bridge), written with the change: undone with it, sent after it,
        signed, once for its idempotency key ``key``."""
        from ehimaya import bridge, guard
        addon = guard.current(self.c)
        if addon is None:
            raise UserError("a message of the bridge is sent by a system's code")
        return bridge.queue(self.P, self.c, event, payload, f"{addon}:{key}", addon=addon, now=self.now)

    def linked(self, model: str, ext_id: str, vals: dict) -> int:
        """The bridge's handler keeps here the copy of a record of the integrated platform (ehimaya.links); returns its id."""
        from ehimaya import links
        if not getattr(self.user, "bridge", None):
            raise UserError("only the bridge keeps the copies of the integrated platform", 403)
        return links.upsert_in(self.P, self, model, self.user.bridge, ext_id, vals)["id"]

    def ext_id(self, model: str, rid: int | None) -> str | None:
        """The id on the integrated platform of a local copy, or None for a local record."""
        from ehimaya import links
        if rid is None:
            return None
        ln = links.of(self.P, self.c, model, rid)
        return ln["ext_id"] if ln and ln["source"] == "integrated" else None

    def local_id(self, model: str, ext_id: str | None) -> int | None:
        """The local copy of the record ``ext_id`` of the integrated platform, or None."""
        from ehimaya import guard
        if not ext_id:
            return None
        t = self.P.ir_link
        with guard.kernel(self.P, self.c):
            r = self.c.execute(sa.select(t.c.res_id).where((t.c.model == model) & (t.c.source == "integrated")
                                                           & (t.c.ext_id == str(ext_id)[:64]))).first()
        return r.res_id if r else None

    def post(self, model: str, rid: int, kind: str, body: str | None = None, data: dict | None = None) -> None:
        """One line on the record's timeline (Odoo's chatter): who, when, what."""
        from ehimaya import guard
        guard.check_read(self.P, self.c, model)  # a system writes on the timelines of the records it may read
        self.c.execute(sa.insert(self.P.ir_message).values(
            res_model=model, res_id=rid, at=self.now, kind=kind, body=body,
            data=json.dumps(data or {}, ensure_ascii=False), author_id=self.user.id, author=self.user.name))

    def display(self, model: str, rid: int | None) -> str | None:
        if rid is None:
            return None
        cls = self.model(model)
        rec = cls.describe()["rec_name"]
        t = self.table(model)
        r = self.c.execute(sa.select(t.c[rec]).where(t.c.id == rid)).first()
        return str(r[0]) if r else None


def references(cls) -> list[str]:
    return [f.name for f in cls._fields.values() if isinstance(f, Many2one)]
