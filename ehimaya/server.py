"""The web server: the API of the platform and the web client (``web/``).

    uvicorn ehimaya.server:app --host 0.0.0.0 --port 8069

Every request but the sign-in carries the session cookie (HttpOnly, SameSite=Strict); every change also carries the
header ``X-EH: 1`` (a page of another site cannot set it). The server refuses a system the user was not granted,
and, before the administrator reveals the mother panel, everything but the administrator's own screens.
"""

import datetime as dt
import json
import os
from pathlib import Path

import sqlalchemy as sa
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse
from fastapi.staticfiles import StaticFiles

from ehimaya import auth, geo
from ehimaya.orm import Many2one
from ehimaya.platform import FIXED, PlatformError, from_env
from ehimaya.store import StoreError

ROOT = Path(__file__).resolve().parents[1]
P = from_env()
app = FastAPI(title="e-Himaya", docs_url=None, redoc_url=None)
COOKIE = "eh_sid"


@app.exception_handler(PlatformError)
@app.exception_handler(StoreError)
@app.exception_handler(auth.AuthError)
async def _known(_req, exc):
    return JSONResponse({"error": str(exc)}, status_code=400)


@app.middleware("http")
async def _guard(request: Request, call_next):
    if request.method not in ("GET", "HEAD") and request.url.path.startswith("/api/") and request.headers.get("x-eh") != "1":
        return JSONResponse({"error": "missing X-EH header"}, status_code=403)
    resp = await call_next(request)
    resp.headers["X-Content-Type-Options"] = "nosniff"
    resp.headers["Referrer-Policy"] = "same-origin"
    resp.headers["X-Frame-Options"] = "DENY"
    return resp


def user(request: Request):
    u = auth.session_user(P, request.cookies.get(COOKIE))
    if not u:
        raise HTTPException(401, "sign in first")
    return u


def admin(u=Depends(user)):
    if not u.is_admin:
        raise HTTPException(403, "for the system administrator only")
    return u


def can_open(u, addon: str) -> bool:
    if u.is_admin:
        return True
    if not P.setting("platform.revealed", False):
        return False
    apps = auth.user_apps(u)
    return addon in apps


def jsonable(v):
    if isinstance(v, (dt.date, dt.datetime)):
        return v.isoformat()
    return v


def _name(man: dict, lang: str) -> str:
    n = man.get("name", {})
    return n.get(lang) or n.get("ar") or man["key"]


# ------------------------------------------------------------------ setup and sign-in
@app.get("/api/session")
def session(request: Request):
    u = auth.session_user(P, request.cookies.get(COOKIE))
    return {"setup": auth.needs_setup(P), "revealed": P.setting("platform.revealed", False),
            "dev": os.environ.get("EH_DEV") == "1", "store": bool(P.store),
            "user": u and {"id": u.id, "name": u.name, "login": u.login, "is_admin": u.is_admin, "lang": u.lang}}


@app.post("/api/setup")
async def setup(request: Request):
    if not auth.needs_setup(P):
        raise HTTPException(400, "the platform already has its administrator")
    b = await request.json()
    auth.create_user(P, b["name"], b["login"], b.get("phone", ""), b["password"], True, b.get("channel", "email"))
    if P.store and not {"admin", "settings"} <= set(P.installed()):
        P.install(["admin", "settings"], by=b["login"])  # the core and the two mother panels come with the platform
    return {"ok": True}


@app.post("/api/auth/login")
async def login(request: Request):
    b = await request.json()
    return auth.login(P, b.get("login", ""), b.get("password", ""))


@app.post("/api/auth/verify")
async def verify(request: Request, response: Response):
    b = await request.json()
    sid = auth.verify(P, b.get("challenge", ""), b.get("code", ""))
    response.set_cookie(COOKIE, sid, httponly=True, samesite="strict", secure=request.url.scheme == "https",
                        max_age=int(auth.SESSION_TTL.total_seconds()))
    return {"ok": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    if request.cookies.get(COOKIE):
        auth.logout(P, request.cookies[COOKIE])
    response.delete_cookie(COOKIE)
    return {"ok": True}


# ------------------------------------------------------------------ the home screen: the icons of the systems
@app.get("/api/apps")
def apps(u=Depends(user)):
    out = []
    for key, man in sorted(P.manifests.items(), key=lambda kv: kv[1].get("sequence", 99)):
        if key == "base" or not man.get("application", True) or not can_open(u, key):
            continue
        menus = list(man.get("menu") or [{"model": n} for n, a in P.model_addon.items() if a == key])
        for b, bm in P.manifests.items():  # the menus of the bridges join the system they extend
            if bm.get("menu_parent") == key and (u.is_admin or b in (auth.user_apps(u) or []) or key in (auth.user_apps(u) or [])):
                menus += bm.get("menu", [])
        out.append({"key": key, "name": man.get("name", {}), "summary": man.get("summary", {}), "tone": man.get("tone", "navy"),
                    "measures": [m for m in man.get("measure", []) if m["model"] in P.models],
                    "version": man["version"], "block": man.get("block"), "sequence": man.get("sequence", 99),
                    "menus": [{"model": m["model"], "name": m.get("name") or {"ar": P.models[m["model"]]._description}}
                              for m in menus if m["model"] in P.models]})
    return out


@app.get("/api/addons/{key}/icon.svg")
def icon(key: str):
    for base in (P.addons_dir / key, ROOT / "addons_src" / key):
        f = base / "static" / "icon.svg"
        if f.exists() and f.resolve().is_relative_to(base.resolve()):
            return FileResponse(f, media_type="image/svg+xml", headers={"Cache-Control": "max-age=300"})
    raise HTTPException(404)


# ------------------------------------------------------------------ records (the generic views, like Odoo's list and form)
def model_or_404(name: str, u):
    if name not in P.models:
        raise HTTPException(404, f"unknown model {name}")
    addon = P.model_addon[name]
    addon = P.manifests.get(addon, {}).get("menu_parent") or addon
    if addon == "base":
        return P.models[name]  # shared references: every signed-in user may read them
    if not can_open(u, addon):
        raise HTTPException(403, "this system is not granted to you")
    return P.models[name]


def display(c, model: str, ids: set) -> dict:
    if not ids or model not in P.models:
        return {}
    cls, t = P.models[model], P.tables[model]
    rec = cls.describe()["rec_name"]
    col = t.c[rec] if rec in t.c else t.c.id
    return {r.id: str(r[1]) for r in c.execute(sa.select(t.c.id, col).where(t.c.id.in_(ids)))}


def serialise(c, cls, rows):
    rows = [dict(r._mapping) for r in rows]
    for f in cls._fields.values():
        if isinstance(f, Many2one):
            names = display(c, f.comodel, {r[f.name] for r in rows if r.get(f.name)})
            for r in rows:
                if r.get(f.name):
                    r[f.name] = [r[f.name], names.get(r[f.name], f"#{r[f.name]}")]
    return [{k: jsonable(v) for k, v in r.items()} for r in rows]


@app.get("/api/m/{model}/fields")
def fields(model: str, u=Depends(user)):
    return model_or_404(model, u).describe()


@app.get("/api/m/{model}")
def search(model: str, q: str = "", offset: int = 0, limit: int = 80, u=Depends(user)):
    cls = model_or_404(model, u)
    t = P.tables[model]
    stmt = sa.select(t)
    if q:
        likes = [t.c[f.name].ilike(f"%{q}%") for f in cls._fields.values() if f.kind in ("char", "text", "selection")]
        if likes:
            stmt = stmt.where(sa.or_(*likes))
    order = [t.c[o.split()[0]].desc() if o.endswith("desc") else t.c[o.split()[0]] for o in cls._order.split(",")]
    with P.engine.connect() as c:
        total = c.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar()
        rows = c.execute(stmt.order_by(*order).offset(offset).limit(min(limit, 500)))
        return {"total": total, "records": serialise(c, cls, rows)}


@app.get("/api/m/{model}/names")
def names(model: str, q: str = "", u=Depends(user)):
    cls = model_or_404(model, u)
    t, rec = P.tables[model], cls.describe()["rec_name"]
    stmt = sa.select(t.c.id, t.c[rec]).order_by(t.c[rec]).limit(200)
    if q:
        stmt = stmt.where(t.c[rec].ilike(f"%{q}%"))
    return [[r[0], str(r[1])] for r in P.q(stmt)]


@app.get("/api/m/{model}/{rid}")
def read(model: str, rid: int, u=Depends(user)):
    cls = model_or_404(model, u)
    t = P.tables[model]
    with P.engine.connect() as c:
        rows = list(c.execute(sa.select(t).where(t.c.id == rid)))
        if not rows:
            raise HTTPException(404)
        return serialise(c, cls, rows)[0]


def values(cls, body: dict) -> dict:
    out = {}
    for k, v in body.items():
        f = cls._fields.get(k)
        if f and not f.readonly:
            try:
                out[k] = f.parse(v)
            except ValueError as e:
                raise HTTPException(400, str(e)) from e
    for f in cls._fields.values():
        if f.required and f.name in out and out[f.name] in (None, ""):
            raise HTTPException(400, f"{f.string}: مطلوب")
    return out


def writable(model: str, u):
    cls = model_or_404(model, u)
    if P.model_addon[model] == "base" and not u.is_admin:
        raise HTTPException(403, "the shared references are kept by the administrator")
    return cls


def place(cls, vals: dict) -> dict:
    """A record with a position gets its governorate, delegation and sector (imada) from the boundaries."""
    if {"lat", "lon", "sector_id"} <= set(cls._fields) and vals.get("lat") is not None and vals.get("lon") is not None:
        where = geo.locate(P, vals["lat"], vals["lon"])
        for k in ("governorate_id", "delegation_id", "sector_id"):
            if k in cls._fields:
                vals[k] = where[k][0] if where else None
    return vals


@app.get("/api/geo/locate")
def locate(lat: float, lon: float, _=Depends(user)):
    return geo.locate(P, lat, lon)


@app.get("/api/geo/shapes")
def shapes(level: str = "governorate", parent: str | None = None, _=Depends(user)):
    if level not in ("governorate", "delegation", "sector"):
        raise HTTPException(400, "level: governorate, delegation or sector")
    return geo.shapes(P, level, parent)


@app.get("/api/map/{model}")
def map_view(model: str, level: str = "governorate", parent: str | None = None, u=Depends(user)):
    """Counts per area at one level (inside ``parent``), and the points of the records with a position."""
    cls = model_or_404(model, u)
    if not {"lat", "lon", "sector_id"} <= set(cls._fields):
        raise HTTPException(400, "this model has no position")
    t = P.tables[model]
    gov, dele, sec = P.tables["base.governorate"], P.tables["base.delegation"], P.tables["base.sector"]
    key = {"governorate": gov.c.code, "delegation": dele.c.ins_code, "sector": sec.c.ins_code}[level]
    j = t.outerjoin(sec, sec.c.id == t.c.sector_id).outerjoin(dele, dele.c.id == t.c.delegation_id).outerjoin(gov, gov.c.id == t.c.governorate_id)
    cond = sa.true()
    if parent and level == "delegation":
        cond = gov.c.code == parent
    elif parent and level == "sector":
        cond = dele.c.ins_code == parent
    rec = cls.describe()["rec_name"]
    with P.engine.connect() as c:
        counts = {r[0]: r[1] for r in c.execute(sa.select(key, sa.func.count()).select_from(j).where(cond).group_by(key)) if r[0]}
        pts = [{"id": r.id, "lat": r.lat, "lon": r.lon, "label": str(r[3])} for r in
               c.execute(sa.select(t.c.id, t.c.lat, t.c.lon, t.c[rec]).select_from(j)
                         .where(cond & t.c.lat.isnot(None) & t.c.lon.isnot(None)).limit(3000))]
    return {"counts": counts, "points": pts}


@app.get("/api/pivot/{model}")
def pivot(model: str, level: str = "governorate", parent: str | None = None, col: str = "kind", via: str | None = None,
          u=Depends(user)):
    """Count the records of ``model`` per area (rows) and per value of a selection field (columns), like Odoo's pivot.
    ``via`` follows one reference to the record that holds the position and the field: interventions via report_id."""
    cls = model_or_404(model, u)
    t = P.tables[model]
    pos_cls, pos = cls, t
    j = t
    if via:
        f = cls._fields.get(via)
        if not isinstance(f, Many2one):
            raise HTTPException(400, f"{via} is not a reference of {model}")
        pos_cls = model_or_404(f.comodel, u)
        pos = P.tables[f.comodel]
        j = t.join(pos, pos.c.id == t.c[via])
    if not {"sector_id", col} <= set(pos_cls._fields) or level not in ("governorate", "delegation", "sector"):
        raise HTTPException(400, "no position or no such column")
    gov, dele, sec = P.tables["base.governorate"], P.tables["base.delegation"], P.tables["base.sector"]
    area = {"governorate": gov, "delegation": dele, "sector": sec}[level]
    code = gov.c.code if level == "governorate" else area.c.ins_code
    j = j.join(area, area.c.id == pos.c[f"{level}_id"])
    cond = sa.true()
    if parent and level == "delegation":
        cond = dele.c.governorate_id == sa.select(gov.c.id).where(gov.c.code == parent).scalar_subquery()
    elif parent and level == "sector":
        cond = sec.c.delegation_id == sa.select(dele.c.id).where(dele.c.ins_code == parent).scalar_subquery()
    with P.engine.connect() as c:
        rows = c.execute(sa.select(code, area.c.name, pos.c[col], sa.func.count()).select_from(j).where(cond)
                         .group_by(code, area.c.name, pos.c[col]))
        table = {}
        for k, name, v, n in rows:
            r = table.setdefault(k, {"code": k, "name": name, "cells": {}, "total": 0})
            r["cells"][v or ""] = n
            r["total"] += n
    fcol = pos_cls._fields[col]
    cols = [list(o) for o in getattr(fcol, "options", [])]
    return {"rows": sorted(table.values(), key=lambda r: -r["total"]), "cols": cols, "col_label": fcol.string,
            "total": sum(r["total"] for r in table.values())}


@app.post("/api/m/{model}")
async def create(model: str, request: Request, u=Depends(user)):
    cls = writable(model, u)
    vals = place(cls, values(cls, await request.json()))
    missing = [f.string for f in cls._fields.values() if f.required and vals.get(f.name) in (None, "")]
    if missing:
        raise HTTPException(400, "مطلوب: " + "، ".join(missing))
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    with P.engine.begin() as c:
        rid = c.execute(sa.insert(P.tables[model]).values(**vals, create_date=now, write_date=now)).inserted_primary_key[0]
    return {"id": rid}


@app.put("/api/m/{model}/{rid}")
async def write(model: str, rid: int, request: Request, u=Depends(user)):
    cls = writable(model, u)
    vals = place(cls, values(cls, await request.json()))
    t = P.tables[model]
    with P.engine.begin() as c:
        n = c.execute(sa.update(t).where(t.c.id == rid).values(**vals, write_date=dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0))).rowcount
    if not n:
        raise HTTPException(404)
    return {"ok": True}


@app.delete("/api/m/{model}/{rid}")
def unlink(model: str, rid: int, u=Depends(user)):
    writable(model, u)
    t = P.tables[model]
    with P.engine.begin() as c:
        c.execute(sa.delete(t).where(t.c.id == rid))
    return {"ok": True}


@app.get("/api/apps/{key}/overview")
def overview(key: str, u=Depends(user)):
    if key not in P.manifests or not can_open(u, key):
        raise HTTPException(403)
    out = []
    with P.engine.connect() as c:
        for name, a in P.model_addon.items():
            if a == key:
                out.append({"model": name, "string": P.models[name]._description,
                            "count": c.execute(sa.select(sa.func.count()).select_from(P.tables[name])).scalar()})
    return out


# ------------------------------------------------------------------ the store (administrator)
@app.get("/api/store")
def store(_=Depends(admin)):
    return {"systems": P.store_view(), "fixed": list(FIXED)}


@app.post("/api/store/plan")
async def plan(request: Request, _=Depends(admin)):
    return {"order": P.plan((await request.json())["keys"])}


@app.post("/api/store/install")
async def install(request: Request, u=Depends(admin)):
    b = await request.json()
    keys = [a["key"] for a in P.catalogue()["addons"]] if b.get("full_suite") else b["keys"]
    return {"installed": P.install(keys, by=u.login)}


@app.post("/api/store/approve")
async def approve(request: Request, u=Depends(admin)):
    b = await request.json()
    P.approve(b["key"], b["version"], by=f"{u.name} <{u.login}>")
    return {"ok": True}


@app.post("/api/store/update")
async def update(request: Request, u=Depends(admin)):
    b = await request.json()
    return P.update(b["key"], by=u.login, version=b.get("version"), data=b.get("data", "keep"))


@app.get("/api/store/impact/{key}")
def impact(key: str, _=Depends(admin)):
    return P.data_impact(key)


@app.get("/api/store/versions/{key}")
def versions(key: str, _=Depends(admin)):
    return P.versions(key)


@app.post("/api/store/rollback")
async def rollback(request: Request, u=Depends(admin)):
    b = await request.json()
    return P.rollback(b["key"], by=u.login, to=b.get("to"), force=bool(b.get("force")))


@app.post("/api/store/purge")
async def purge(request: Request, u=Depends(admin)):
    b = await request.json()
    return P.purge(u.login, b.get("key"), int(b.get("keep", 1)), int(b.get("backups_days", 30)))


@app.get("/api/store/platform")
def platform_release(_=Depends(admin)):
    return P.platform_check()


@app.post("/api/store/uninstall")
async def uninstall(request: Request, u=Depends(admin)):
    return P.uninstall((await request.json())["key"], by=u.login)


@app.get("/api/admin/state")
def state(_=Depends(admin)):
    return {"installed": P.installed(), "revealed": P.setting("platform.revealed", False), "history": P.history(50),
            "names": {k: m.get("name", {}) for k, m in P.manifests.items()}}


@app.post("/api/admin/reveal")
async def reveal(request: Request, u=Depends(admin)):
    b = await request.json()
    return P.reveal(b.get("chosen", list(P.installed())), by=u.login)


# ------------------------------------------------------------------ users (settings)
@app.get("/api/users")
def users(_=Depends(admin)):
    return [{"id": r.id, "name": r.name, "login": r.login, "phone": r.phone, "is_admin": r.is_admin,
             "channel": r.channel, "apps": json.loads(r.apps or "[]"), "active": r.active}
            for r in P.q(sa.select(P.ir_user).order_by(P.ir_user.c.id))]


@app.post("/api/users")
async def add_user(request: Request, _=Depends(admin)):
    b = await request.json()
    return {"id": auth.create_user(P, b["name"], b["login"], b.get("phone", ""), b["password"], bool(b.get("is_admin")),
                                   b.get("channel", "email"), b.get("apps", []))}


@app.put("/api/users/{uid}")
async def edit_user(uid: int, request: Request, _=Depends(admin)):
    b = await request.json()
    vals = {k: b[k] for k in ("name", "phone", "channel", "active", "is_admin") if k in b}
    if "apps" in b:
        vals["apps"] = json.dumps(b["apps"])
    with P.engine.begin() as c:
        c.execute(sa.update(P.ir_user).where(P.ir_user.c.id == uid).values(**vals))
    return {"ok": True}


# ------------------------------------------------------------------ the web client
app.mount("/web", StaticFiles(directory=ROOT / "web"), name="web")


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-cache"})
