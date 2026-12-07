"""The web server: the API of the platform and the web client (``web/``).

    uvicorn ehimaya.server:app --host 0.0.0.0 --port 8069

Every request but the sign-in carries the session cookie (HttpOnly, SameSite=Strict); every change also carries the
header ``X-EH: 1`` (a page of another site cannot set it). The server refuses a system the user was not granted,
and, before the administrator reveals the mother panel, everything but the administrator's own screens.
"""

import datetime as dt
import json
import os
import urllib.parse
from pathlib import Path

import sqlalchemy as sa
from fastapi import Depends, FastAPI, HTTPException, Request, Response
from fastapi.responses import FileResponse, JSONResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles

from ehimaya import audit, auth, crypto, geo, i18n, links, oidc, sniff
from ehimaya.env import Env, UserError
from ehimaya.orm import Many2one, applies
from ehimaya import guard
from ehimaya.platform import FIXED, PlatformError, from_env
from ehimaya.store import StoreError

ROOT = Path(__file__).resolve().parents[1]
P = from_env()
LABELS = i18n.Labels(P)  # the systems' labels in French and English (1.11.0)
app = FastAPI(title="e-Himaya", docs_url=None, redoc_url=None)
COOKIE = "eh_sid"


@app.exception_handler(PlatformError)
@app.exception_handler(StoreError)
@app.exception_handler(auth.AuthError)
async def _known(req, exc):
    return JSONResponse({"error": LABELS.message(str(exc), i18n.lang_of(req))}, status_code=400)


@app.exception_handler(UserError)
async def _refused(req, exc):  # the refusals of the systems in the language of the screen (1.13.0)
    return JSONResponse({"error": LABELS.message(str(exc), i18n.lang_of(req))}, status_code=exc.status)


from starlette.exceptions import HTTPException as _HTTPError  # noqa: E402


@app.exception_handler(_HTTPError)
async def _http(req, exc):
    detail = LABELS.message(exc.detail, i18n.lang_of(req)) if isinstance(exc.detail, str) else exc.detail
    return JSONResponse({"detail": detail}, status_code=exc.status_code, headers=getattr(exc, "headers", None))


@app.middleware("http")
async def _guard(request: Request, call_next):
    if (request.method not in ("GET", "HEAD") and request.url.path.startswith("/api/") and request.headers.get("x-eh") != "1"
            and request.url.path != "/api/bridge/events"):  # the integrated platform signs its calls instead
        return JSONResponse({"error": "missing X-EH header"}, status_code=403)
    audit.ip_var.set(client(request)[0])  # the address the audit log writes for the changes of this request
    if request.url.path.startswith("/api/"):
        from starlette.concurrency import run_in_threadpool
        await run_in_threadpool(P.follow)  # what another server process installed or removed reaches this one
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
    u, scope = auth.session_info(P, request.cookies.get(COOKIE))
    pol = auth.policy(P)
    return {"setup": auth.needs_setup(P), "revealed": P.setting("platform.revealed", False),
            "dev": os.environ.get("EH_DEV") == "1", "store": bool(P.store),
            "sso": pol["oidc_label"] if pol["oidc_enabled"] else None,
            "enroll": scope == "enroll" or None,
            "user": u and scope == "full" and {"id": u.id, "name": u.name, "login": u.login, "is_admin": u.is_admin, "lang": u.lang,
                                               "room": u.room or "central", "second_factor": auth.second_factor_state(u, len(auth.key_ids(P, u.id))),
                                               "grants": [{"apps": json.loads(g["apps"] or "[]"), "room": g["room"],
                                                           "until": jsonable(g["until"])} for g in getattr(u, "grants", [])]}}


def client(request: Request) -> tuple[str | None, str | None]:
    """The address and the browser of a request, for the sign-in log (behind the proxy: its X-Forwarded-For)."""
    fwd = request.headers.get("x-forwarded-for", "").split(",")[0].strip() if os.environ.get("EH_BEHIND_PROXY") == "1" else ""
    return fwd or (request.client.host if request.client else None), request.headers.get("user-agent")


def set_session_cookie(request: Request, response: Response, sid: str):
    response.set_cookie(COOKIE, sid, httponly=True, samesite="strict", secure=request.url.scheme == "https",
                        max_age=int(auth.SESSION_TTL.total_seconds()))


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
    return auth.login(P, b.get("login", ""), b.get("password", ""), *client(request))


@app.post("/api/auth/verify")
async def verify(request: Request, response: Response):
    b = await request.json()
    sid, scope = auth.verify(P, b.get("challenge", ""), b.get("code", ""), *client(request))
    set_session_cookie(request, response, sid)
    return {"ok": True, "enroll": scope == "enroll"}


# ------------------------------------------------------------------ the authenticator app (enrollment)
def enrolling(request: Request):
    """A session that may enroll: a full one, or the enrollment session of an account that must enroll."""
    u, scope = auth.session_info(P, request.cookies.get(COOKIE))
    if not u:
        raise HTTPException(401, "sign in first")
    return u


@app.post("/api/auth/totp/start")
def totp_start(u=Depends(enrolling)):
    return auth.totp_start(P, u)


@app.post("/api/auth/totp/confirm")
async def totp_confirm(request: Request, u=Depends(enrolling)):
    b = await request.json()
    codes = auth.totp_confirm(P, u, request.cookies.get(COOKIE), b.get("code", ""), *client(request))
    return {"ok": True, "recovery": codes}


# ------------------------------------------------------------------ security keys (WebAuthn)
def relying_party(request: Request) -> tuple[str, str]:
    """(origin, relying party id) a key answers for: the public address of the platform (EH_PUBLIC_URL behind nginx),
    else the address of the request."""
    s = urllib.parse.urlsplit((os.environ.get("EH_PUBLIC_URL") or str(request.base_url)).rstrip("/"))
    return f"{s.scheme}://{s.netloc}", s.hostname or ""


@app.post("/api/auth/key/register/start")
def key_register_start(request: Request, u=Depends(enrolling)):
    return auth.key_register_start(P, u, relying_party(request)[1])


@app.post("/api/auth/key/register/finish")
async def key_register_finish(request: Request, u=Depends(enrolling)):
    b = await request.json()
    origin, rp_id = relying_party(request)
    codes = auth.key_register_finish(P, u, request.cookies.get(COOKIE), b.get("token", ""), b.get("credential") or {},
                                     b.get("name", ""), origin, rp_id, *client(request))
    return {"ok": True, "recovery": codes}


@app.get("/api/auth/keys")
def my_keys(u=Depends(user)):
    return [{k: jsonable(v) for k, v in x.items()} for x in auth.keys_of(P, u.id)]


@app.delete("/api/auth/keys/{kid}")
def my_key_remove(kid: int, u=Depends(user)):
    auth.key_remove(P, u.id, kid, u)
    return {"ok": True}


@app.post("/api/auth/key/options")
async def key_options(request: Request):
    b = await request.json()
    return auth.key_options(P, b.get("challenge", ""), relying_party(request)[1])


@app.post("/api/auth/key/verify")
async def key_verify(request: Request, response: Response):
    b = await request.json()
    origin, rp_id = relying_party(request)
    sid, scope = auth.key_verify(P, b.get("challenge", ""), b.get("credential") or {}, origin, rp_id, *client(request))
    set_session_cookie(request, response, sid)
    return {"ok": True, "enroll": False}


# ------------------------------------------------------------------ the identity provider (OpenID Connect)
def _redirect_uri(request: Request) -> str:
    return os.environ.get("EH_PUBLIC_URL", str(request.base_url)).rstrip("/") + "/api/auth/oidc/callback"


@app.get("/api/auth/oidc/start")
def oidc_start(request: Request):
    pol = auth.policy(P)
    if not pol["oidc_enabled"]:
        raise HTTPException(404, "no identity provider")
    url, kept = oidc.start(pol["oidc_issuer"], pol["oidc_client_id"], _redirect_uri(request))
    with P.engine.begin() as c:
        c.execute(sa.delete(P.ir_oidc).where(P.ir_oidc.c.expires < auth._now()))
        c.execute(sa.insert(P.ir_oidc).values(state=kept["state"], nonce=kept["nonce"], verifier=kept["verifier"],
                                              expires=auth._now() + dt.timedelta(seconds=oidc.STATE_TTL)))
    return RedirectResponse(url, status_code=302)


@app.get("/api/auth/oidc/callback")
def oidc_callback(request: Request, code: str = "", state: str = ""):
    pol = auth.policy(P)
    ip, agent = client(request)
    with P.engine.begin() as c:
        kept = c.execute(sa.select(P.ir_oidc).where(P.ir_oidc.c.state == state)).first()
        c.execute(sa.delete(P.ir_oidc).where(P.ir_oidc.c.state == state))  # once
    fail = lambda why: RedirectResponse("/#/login?sso=" + urllib.parse.quote(why), status_code=302)  # noqa: E731
    if not pol["oidc_enabled"] or not kept or kept.expires < auth._now() or not code:
        return fail("انتهت محاولة الدخول، أعد المحاولة")
    try:
        claims = oidc.finish(pol["oidc_issuer"], pol["oidc_client_id"], os.environ.get("EH_OIDC_CLIENT_SECRET", ""),
                             _redirect_uri(request), code, {"nonce": kept.nonce, "verifier": kept.verifier})
    except (oidc.OidcError, OSError, ValueError) as e:
        with P.engine.begin() as c:
            auth.log_login(P, c, "", None, "sso", "fail", ip, agent, str(e), "oidc")
        return fail("تعذّر الدخول عبر مزوّد الهوية")
    email = (claims.get("email") or "").lower()
    u = P.q(sa.select(P.ir_user).where(P.ir_user.c.login == email)) if email and claims.get("email_verified", True) else []
    if not u or not u[0].active or auth._locked(u[0]):
        with P.engine.begin() as c:
            auth.log_login(P, c, email, u[0].id if u else None, "sso", "refused", ip, agent,
                           "no account" if not u else "inactive or locked", "oidc")
        return fail("لا حساب نشط بهذا البريد في المنظومة: يطلبه صاحبه من مدير النظام")
    u = u[0]
    with P.engine.begin() as c:
        auth.log_login(P, c, u.login, u.id, "sso", "ok", ip, agent, ",".join(claims.get("amr") or []) or None, "oidc")
    if oidc.asked_second_factor(claims):  # the provider asked its second factor: the session opens
        resp = RedirectResponse("/#/home", status_code=302)
        set_session_cookie(request, resp, auth.open_session(P, u, ip))
        return resp
    ch = auth.second_step(P, u, "oidc")
    return RedirectResponse("/#/login?challenge=" + urllib.parse.quote(ch["challenge"]) + "&channel=" + ch["channel"]
                            + "&to=" + urllib.parse.quote(ch["to"]) + ("&dev_code=" + ch["dev_code"] if ch.get("dev_code") else ""),
                            status_code=302)


# ------------------------------------------------------------------ the security page of the administrator
@app.get("/api/security")
def security(_=Depends(admin)):
    users = P.q(sa.select(P.ir_user).order_by(P.ir_user.c.id))
    keys = auth.key_counts(P)
    return {"policy": auth.policy(P), "oidc_secret": bool(os.environ.get("EH_OIDC_CLIENT_SECRET")),
            "redirect_uri": os.environ.get("EH_PUBLIC_URL", "").rstrip("/") + "/api/auth/oidc/callback",
            "accounts": [{"id": u.id, "name": u.name, "login": u.login, "is_admin": u.is_admin, "staff": auth.is_staff(u),
                          "second_factor": auth.second_factor_state(u, keys.get(u.id, 0)), "keys": keys.get(u.id, 0),
                          "required": auth.totp_required(P, u),
                          "recovery_left": len(json.loads(u.recovery or "[]")), "locked": auth._locked(u),
                          "failed": u.failed or 0} for u in users]}


@app.put("/api/security")
async def set_security(request: Request, u=Depends(admin)):
    return {"policy": auth.set_policy(P, await request.json(), u.login)}


@app.get("/api/security/logins")
def security_logins(limit: int = 200, user_id: int | None = None, _=Depends(admin)):
    return [{k: jsonable(v) for k, v in r.items()} for r in auth.logins(P, limit, user_id)]


@app.post("/api/security/accounts/{uid}/unlock")
def security_unlock(uid: int, u=Depends(admin)):
    auth.unlock(P, uid, u)
    return {"ok": True}


@app.post("/api/security/accounts/{uid}/reset")
def security_reset(uid: int, u=Depends(admin)):
    auth.reset_second_factor(P, uid, u)
    return {"ok": True}


@app.get("/api/security/accounts/{uid}/keys")
def security_keys(uid: int, _=Depends(admin)):
    return [{k: jsonable(v) for k, v in x.items()} for x in auth.keys_of(P, uid)]


@app.delete("/api/security/accounts/{uid}/keys/{kid}")
def security_key_remove(uid: int, kid: int, u=Depends(admin)):
    auth.key_remove(P, uid, kid, u)
    return {"ok": True}


@app.get("/api/security/grants")
def security_grants(_=Depends(admin)):
    return [{k: jsonable(v) for k, v in g.items()} for g in auth.grants(P)]


@app.post("/api/security/grants")
async def security_grant(request: Request, u=Depends(admin)):
    b = await request.json()
    try:
        uid = int(b.get("user_id"))
    except (TypeError, ValueError):
        raise HTTPException(400, "user_id") from None
    g = auth.grant(P, uid, b.get("apps") or [], b.get("hours"), b.get("reason"), u, b.get("room"))
    return {"id": g["id"], "until": jsonable(g["until"])}


@app.post("/api/security/grants/{gid}/revoke")
def security_revoke(gid: int, u=Depends(admin)):
    auth.revoke(P, gid, u)
    return {"ok": True}


@app.post("/api/auth/logout")
def logout(request: Request, response: Response):
    if request.cookies.get(COOKIE):
        auth.logout(P, request.cookies[COOKIE])
    response.delete_cookie(COOKIE)
    return {"ok": True}


# ------------------------------------------------------------------ the home screen: the icons of the systems
@app.get("/api/apps")
def apps(request: Request, u=Depends(user)):
    out = []
    for key, man in sorted(P.manifests.items(), key=lambda kv: kv[1].get("sequence", 99)):
        if key == "base" or not man.get("application", True) or not can_open(u, key):
            continue
        menus = list(man.get("menu") or [{"model": n} for n, a in P.model_addon.items() if a == key])
        for b, bm in P.manifests.items():  # the menus of the bridges join the system they extend
            if bm.get("menu_parent") == key and (u.is_admin or b in (auth.user_apps(u) or []) or key in (auth.user_apps(u) or [])):
                menus += bm.get("menu", [])
        out.append({"key": key, "name": LABELS.names(man.get("name", {})), "summary": LABELS.names(man.get("summary", {})),
                    "tone": man.get("tone", "navy"),
                    "measures": [m for m in man.get("measure", []) if m["model"] in P.models],
                    "version": man["version"], "block": man.get("block"), "sequence": man.get("sequence", 99),
                    "menus": [{"model": m["model"], "name": LABELS.names(m.get("name") or {"ar": P.models[m["model"]]._description})}
                              for m in menus if m["model"] in P.models and (u.is_admin or not m.get("admin"))]})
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
    rows = [{k: v for k, v in dict(r._mapping).items() if not k.endswith("__bi")} for r in rows]
    for f in cls._fields.values():
        if isinstance(f, Many2one):
            names = display(c, f.comodel, {r[f.name] for r in rows if r.get(f.name)})
            for r in rows:
                if r.get(f.name):
                    r[f.name] = [r[f.name], names.get(r[f.name], f"#{r[f.name]}")]
    return [{k: jsonable(v) for k, v in r.items()} for r in rows]


def scoped(env, model, stmt):
    cond = guard.run_hook(P, env.c, model, P.models[model].scope, env)
    return stmt if cond is None else stmt.where(cond)


def query(cls, t, q: str, filters: dict):
    """The search box (plain words, or whole words of an encrypted field through its blind index) and the filters."""
    conds = []
    if q:
        ors = []
        for f in cls._fields.values():
            if not f.search:
                continue
            if f.encrypted:
                words = crypto.normalise(q)
                if words:
                    ors.append(sa.and_(*[t.c[f"{f.name}__bi"].like(f"%{crypto.token(w, f.context)}%") for w in words]))
            else:
                ors.append(t.c[f.name].ilike(f"%{q}%"))
        conds.append(sa.or_(*ors) if ors else sa.false())
    for k, v in filters.items():
        f = cls._fields.get(k)
        if f is None or f.encrypted:
            raise HTTPException(400, f"no filter on {k}")
        vals = [f.parse(x) for x in str(v).split(",")]
        conds.append(t.c[k].in_(vals) if len(vals) > 1 else (t.c[k].is_(None) if vals[0] is None else t.c[k] == vals[0]))
    return conds


def filters_of(request: Request) -> dict:
    return {k[2:]: v for k, v in request.query_params.items() if k.startswith("f_")}


@app.get("/api/m/{model}/fields")
def fields(model: str, request: Request, u=Depends(user)):
    return LABELS.model(model_or_404(model, u).describe(), i18n.lang_of(request))


@app.get("/api/m/{model}")
def search(model: str, request: Request, q: str = "", offset: int = 0, limit: int = 80, u=Depends(user)):
    cls = model_or_404(model, u)
    t = P.tables[model]
    stmt = sa.select(t)
    for cond in query(cls, t, q, filters_of(request)):
        stmt = stmt.where(cond)
    order = [t.c[o.split()[0]].desc() if o.endswith("desc") else t.c[o.split()[0]] for o in cls._order.split(",")]
    with P.engine.connect() as c:
        stmt = scoped(Env(P, c, u), model, stmt)
        total = c.execute(sa.select(sa.func.count()).select_from(stmt.subquery())).scalar()
        rows = c.execute(stmt.order_by(*order).offset(offset).limit(min(limit, 500)))
        return {"total": total, "records": serialise(c, cls, rows)}


@app.get("/api/kanban/{model}")
def kanban(model: str, request: Request, q: str = "", limit: int = 40, u=Depends(user)):
    """Odoo's board: the records in one column per value of the workflow field (or ``_kanban``)."""
    cls = model_or_404(model, u)
    by = cls._kanban or cls._workflow
    if not by:
        raise HTTPException(400, "this model has no board")
    t = P.tables[model]
    base = sa.select(t)
    for cond in query(cls, t, q, filters_of(request)):
        base = base.where(cond)
    order = [t.c[o.split()[0]].desc() if o.endswith("desc") else t.c[o.split()[0]] for o in cls._order.split(",")]
    cols = []
    with P.engine.connect() as c:
        base = scoped(Env(P, c, u), model, base)
        for key, label in cls._fields[by].options:
            st = base.where(t.c[by] == key)
            n = c.execute(sa.select(sa.func.count()).select_from(st.subquery())).scalar()
            cols.append({"key": key, "label": LABELS.word(label, i18n.lang_of(request)), "count": n,
                         "records": serialise(c, cls, c.execute(st.order_by(*order).limit(min(limit, 200))))})
    return {"by": by, "columns": cols}


@app.get("/api/m/{model}/names")
def names(model: str, q: str = "", u=Depends(user)):
    cls = model_or_404(model, u)
    t, rec = P.tables[model], cls.describe()["rec_name"]
    stmt = sa.select(t.c.id, t.c[rec]).order_by(t.c[rec]).limit(200)
    if q and not (rec in cls._fields and cls._fields[rec].encrypted):
        stmt = stmt.where(t.c[rec].ilike(f"%{q}%"))
    with P.engine.connect() as c:
        return [[r[0], str(r[1])] for r in c.execute(scoped(Env(P, c, u), model, stmt))]


def one(c, u, model, rid, changing=False):
    env = Env(P, c, u)
    rec = env.get(model, rid, scoped=True)
    if rec is None:
        raise HTTPException(404)
    if changing and links.of(P, c, model, rid):
        raise HTTPException(409, "linked_record: this record is a copy of the integrated platform's; it changes there")
    return env, rec


@app.get("/api/m/{model}/{rid}")
def read(model: str, rid: int, u=Depends(user)):
    cls = model_or_404(model, u)
    t = P.tables[model]
    with P.engine.connect() as c:
        rows = list(c.execute(scoped(Env(P, c, u), model, sa.select(t).where(t.c.id == rid))))
        if not rows:
            raise HTTPException(404)
        return {**serialise(c, cls, rows)[0], "_link": links.of(P, c, model, rid)}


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
def pivot(model: str, request: Request, level: str = "governorate", parent: str | None = None, col: str = "kind",
          via: str | None = None, u=Depends(user)):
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
    lang = i18n.lang_of(request)
    cols = [[k, LABELS.word(v, lang)] for k, v in getattr(fcol, "options", [])]
    return {"rows": sorted(table.values(), key=lambda r: -r["total"]), "cols": cols, "col_label": LABELS.word(fcol.string, lang),
            "total": sum(r["total"] for r in table.values())}


@app.post("/api/m/{model}")
async def create(model: str, request: Request, u=Depends(user)):
    cls = writable(model, u)
    vals = values(cls, await request.json())
    with P.engine.begin() as c:
        env = Env(P, c, u)
        rec = env.create(model, vals)
        t = P.tables[model]
        if not c.execute(scoped(env, model, sa.select(t.c.id).where(t.c.id == rec["id"]))).first():
            raise UserError("this record would be outside what you may see", 403)
    return {"id": rec["id"]}


@app.put("/api/m/{model}/{rid}")
async def write(model: str, rid: int, request: Request, u=Depends(user)):
    cls = writable(model, u)
    vals = values(cls, await request.json())
    with P.engine.begin() as c:
        env, _ = one(c, u, model, rid, changing=True)
        env.write(model, rid, vals)
    return {"ok": True}


@app.delete("/api/m/{model}/{rid}")
def unlink(model: str, rid: int, u=Depends(user)):
    cls = writable(model, u)
    if cls._delete == "nobody" or (cls._delete == "admin" and not u.is_admin):
        raise HTTPException(403, "these records are kept: they are not deleted" if cls._delete == "nobody" else "for the system administrator only")
    with P.engine.begin() as c:
        env, _ = one(c, u, model, rid, changing=True)
        env.unlink(model, rid)
    return {"ok": True}


@app.post("/api/m/{model}/{rid}/state")
async def move(model: str, rid: int, request: Request, u=Depends(user)):
    """Move the workflow field (checked against its transitions, recorded on the timeline)."""
    cls = writable(model, u)
    if not cls._workflow:
        raise HTTPException(400, "this model has no workflow")
    b = await request.json()
    with P.engine.begin() as c:
        env, _ = one(c, u, model, rid, changing=True)
        env.set_state(model, rid, b["state"], (b.get("note") or "").strip() or None)
    return {"ok": True}


@app.post("/api/m/{model}/{rid}/do/{name}")
async def do(model: str, rid: int, name: str, request: Request, u=Depends(user)):
    """Run a button of the form (``@action`` in the system's models.py)."""
    cls = writable(model, u)
    fn = cls._actions.get(name)
    if fn is None:
        raise HTTPException(404, f"no button {name}")
    meta = fn._action
    if meta["admin"] and not u.is_admin:
        raise HTTPException(403, "for the system administrator only")
    b = await request.json() if (await request.body()) else {}
    params = {}
    for prm in meta["params"]:
        v = b.get(prm["name"])
        if prm.get("required") and v in (None, ""):
            raise HTTPException(400, f"{prm['string']}: مطلوب")
        params[prm["name"]] = v
    with P.engine.begin() as c:
        env, rec = one(c, u, model, rid, changing=True)
        if (meta["states"] and rec.get(cls._workflow) not in meta["states"]) or not applies(meta["when"], rec):
            raise HTTPException(409, "this button does not apply in this state")
        with guard.running(P, c, P.model_addon.get(model)):
            result = fn(cls, env, rec, **params)
        env.post(model, rid, "action", None, {"action": name, "string": meta["string"],
                                               **{k: v for k, v in params.items() if v not in (None, "")}})
    return {"ok": True, "result": LABELS.deep(result, i18n.lang_of(request))}


@app.get("/api/m/{model}/{rid}/timeline")
def timeline(model: str, rid: int, request: Request, u=Depends(user)):
    model_or_404(model, u)
    m = P.ir_message
    lang = i18n.lang_of(request)
    # the lines a system writes follow the language of the screen (1.13.0); a person's note stays as it was written
    say = lambda r: r.body if r.kind == "note" else LABELS.message(r.body, lang)  # noqa: E731
    with P.engine.connect() as c:
        one(c, u, model, rid)
        rows = c.execute(sa.select(m).where((m.c.res_model == model) & (m.c.res_id == rid)).order_by(m.c.id.desc()).limit(300))
        return [{"id": r.id, "at": jsonable(r.at), "kind": r.kind, "body": say(r),
                 "data": json.loads(r.data or "{}") if r.kind == "note" else LABELS.deep(json.loads(r.data or "{}"), lang),
                 "author": LABELS.word(r.author, lang) if r.author_id is None else r.author} for r in rows]


@app.post("/api/m/{model}/{rid}/timeline")
async def note(model: str, rid: int, request: Request, u=Depends(user)):
    model_or_404(model, u)
    body = ((await request.json()).get("body") or "").strip()
    if not body:
        raise HTTPException(400, "empty note")
    with P.engine.begin() as c:
        env, _ = one(c, u, model, rid)
        env.post(model, rid, "note", body[:4000])
    return {"ok": True}


MAX_FILE = 25 * 1024 * 1024
MAX_FILES = 20


@app.get("/api/m/{model}/{rid}/attachments")
def attachments(model: str, rid: int, u=Depends(user)):
    model_or_404(model, u)
    a = P.ir_attachment
    with P.engine.connect() as c:
        one(c, u, model, rid)
        rows = c.execute(sa.select(a).where((a.c.res_model == model) & (a.c.res_id == rid)).order_by(a.c.id))
        return [{"id": r.id, "name": r.name, "type": r.verified_type or r.declared_type, "size": r.size,
                 "sha256": r.sha256, "status": r.status, "reason": r.reason, "at": jsonable(r.at), "author": r.author}
                for r in rows]


@app.post("/api/m/{model}/{rid}/attachments")
async def attach(model: str, rid: int, request: Request, u=Depends(user)):
    """A file in the body (``Content-Type`` its declared type, ``X-Filename`` its name, URL-encoded). It is checked by
    its first bytes: a file whose bytes do not confirm an allowed type is kept apart (quarantined) and never served.
    It is stored encrypted in var/filestore, named by its SHA-256."""
    import hashlib
    from urllib.parse import unquote

    cls = writable(model, u)
    if not cls._attachments:
        raise HTTPException(400, "no files on this model")
    data = await request.body()
    if not data or len(data) > MAX_FILE:
        raise HTTPException(413, f"a file of 1 byte to {MAX_FILE // 1024 // 1024} MB")
    declared = (request.headers.get("content-type") or "").split(";")[0].strip() or None
    name = unquote(request.headers.get("x-filename") or "file")[:200].replace("/", "_").replace("\\", "_")
    check = sniff.verify(declared, data[: sniff.HEAD_BYTES])
    sha = hashlib.sha256(data).hexdigest()
    a = P.ir_attachment
    with P.engine.begin() as c:
        env, _ = one(c, u, model, rid)
        n = c.execute(sa.select(sa.func.count()).where((a.c.res_model == model) & (a.c.res_id == rid))).scalar()
        if n >= MAX_FILES:
            raise HTTPException(409, f"at most {MAX_FILES} files per record")
        rel = f"{sha[:2]}/{sha}"
        dest = P.var / "filestore" / rel
        if not dest.exists():
            dest.parent.mkdir(parents=True, exist_ok=True)
            dest.write_bytes(crypto.encrypt(data, f"file:{sha}"))
        status = "ok" if check.reason is None else "quarantined"
        aid = c.execute(sa.insert(a).values(res_model=model, res_id=rid, name=name, declared_type=declared,
                                            verified_type=check.verified_type, format=check.detected, sha256=sha,
                                            size=len(data), stored=rel, status=status, reason=check.reason,
                                            at=env.now, author_id=u.id, author=u.name)).inserted_primary_key[0]
        env.post(model, rid, "file", None, {"name": name, "status": status, "reason": check.reason, "attachment": aid})
    return {"id": aid, "status": status, "reason": check.reason, "sha256": sha}


@app.get("/api/attachments/{aid}")
def download(aid: int, u=Depends(user)):
    a = P.ir_attachment
    r = P.q(sa.select(a).where(a.c.id == aid))
    if not r:
        raise HTTPException(404)
    r = r[0]
    model_or_404(r.res_model, u)
    with P.engine.connect() as c:
        one(c, u, r.res_model, r.res_id)
    if r.status != "ok":
        raise HTTPException(409, "this file was not confirmed by its bytes: it is never served")
    data = crypto.decrypt((P.var / "filestore" / r.stored).read_bytes(), f"file:{r.sha256}")
    from urllib.parse import quote
    return Response(data, media_type=r.verified_type, headers={
        "Content-Disposition": f"attachment; filename*=UTF-8''{quote(r.name)}",
        "Content-Security-Policy": "default-src 'none'; sandbox", "Cache-Control": "private, no-store"})


@app.get("/api/apps/{key}/overview")
def overview(key: str, request: Request, u=Depends(user)):
    if key not in P.manifests or not can_open(u, key):
        raise HTTPException(403)
    out = []
    with P.engine.connect() as c:
        for name, a in P.model_addon.items():
            if a == key:
                out.append({"model": name, "string": LABELS.word(P.models[name]._description, i18n.lang_of(request)),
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


@app.get("/api/store/isolation")
def isolation(_=Depends(admin)):
    """What each installed system may touch in the database, and how the database holds it (ehimaya.guard)."""
    return {"mode": guard.mode(P), "systems": guard.report(P)}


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
             "channel": r.channel, "apps": json.loads(r.apps or "[]"), "active": r.active, "room": r.room or "central"}
            for r in P.q(sa.select(P.ir_user).order_by(P.ir_user.c.id))]


# ------------------------------------------------------------------ the audit log of the changes (ehimaya.audit)
@app.get("/api/audit")
def audit_lines(model: str | None = None, res_id: int | None = None, login: str | None = None, addon: str | None = None,
                op: str | None = None, since: str | None = None, until: str | None = None, limit: int = 200,
                offset: int = 0, _=Depends(admin)):
    day = lambda s, end=False: dt.datetime.fromisoformat(s + (" 23:59:59" if end and len(s) == 10 else "")) if s else None  # noqa: E731
    try:
        res = audit.search(P, model, res_id, login, addon, op, day(since), day(until, True), limit, offset)
    except ValueError as e:
        raise HTTPException(400, "dates as YYYY-MM-DD") from e
    return {**res, "lines": [{k: jsonable(v) for k, v in r.items()} for r in res["lines"]]}


@app.get("/api/sync/feed")
def sync_feed(since: int = 0, limit: int = 500, u=Depends(user)):
    """The changes after the cursor ``since`` (an id of the audit log), for the surfaces that keep a copy (the partner
    app, a body's platform): each entry says only which record changed, and is given only for what the account may
    read; the record itself is then read through ``/api/m/...`` under the same scope. ``next`` is the cursor to send
    back, even when every line read was filtered out. A ``wipe`` asks to read the whole system again."""
    lines = audit.feed(P, max(0, since), max(1, min(limit, 2000)))
    allowed: dict[str, bool] = {}

    def may(model):
        if model not in allowed:
            try:
                allowed[model] = model in P.models and bool(model_or_404(model, u))
            except HTTPException:
                allowed[model] = False
        return allowed[model]

    wanted: dict[str, set[int]] = {}
    for x in lines:
        if x["model"] and x["op"] != "delete" and may(x["model"]):
            wanted.setdefault(x["model"], set()).add(x["res_id"])
    visible: dict[str, set[int]] = {}
    with P.engine.connect() as c:
        env = Env(P, c, u)
        for model, ids in wanted.items():
            t = P.tables[model]
            visible[model] = {r.id for r in c.execute(scoped(env, model, sa.select(t.c.id).where(t.c.id.in_(ids))))}
    out = []
    for x in lines:
        if x["op"] == "wipe":
            ok = x["addon"] and (u.is_admin or can_open(u, x["addon"]))
        elif x["op"] == "delete":
            ok = may(x["model"])  # the record is gone: only its model and id are given
        else:
            ok = x["res_id"] in visible.get(x["model"], ())
        if ok:
            out.append({"seq": x["id"], "at": jsonable(x["at"]), "op": x["op"], "addon": x["addon"], "model": x["model"],
                        "res_id": x["res_id"]})
    return {"changes": out, "next": lines[-1]["id"] if lines else since, "more": len(lines) == max(1, min(limit, 2000))}


@app.put("/api/sync/link/{model}/{source}/{ext_id}")
async def sync_link(model: str, source: str, ext_id: str, request: Request, _=Depends(admin)):
    """The bridge's entry: create or change here the copy of a record of the integrated platform (``ehimaya.links``)."""
    cls = model_or_404(model, _)
    return links.upsert(P, model, source, ext_id, values(cls, await request.json()))


@app.get("/api/audit/verify")
def audit_verify(_=Depends(admin)):
    return audit.verify(P)


@app.get("/api/audit/export.csv")
def audit_csv(model: str | None = None, login: str | None = None, addon: str | None = None, op: str | None = None,
              _=Depends(admin)):
    import csv
    import io
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["id", "at", "login", "ip", "addon", "model", "res_id", "op", "field", "before", "after"])
    for r in audit.search(P, model, None, login, addon, op, limit=5000)["lines"]:
        for f, pair in (r["changes"] or {"": [None, None]}).items():
            w.writerow([r["id"], r["at"], r["login"], r["ip"], r["addon"], r["model"], r["res_id"], r["op"], f, *pair])
    return Response("\ufeff" + buf.getvalue(), media_type="text/csv; charset=utf-8",
                    headers={"Content-Disposition": 'attachment; filename="audit.csv"'})


@app.post("/api/users")
async def add_user(request: Request, u=Depends(admin)):
    b = await request.json()
    room = room_of(b.get("room"))
    uid = auth.create_user(P, b["name"], b["login"], b.get("phone", ""), b["password"], bool(b.get("is_admin")),
                           b.get("channel", "email"), b.get("apps", []), by=u)
    with P.engine.begin() as c:
        c.execute(sa.update(P.ir_user).where(P.ir_user.c.id == uid).values(room=room))
        audit.record(P, c, "account", "ir_user", uid, {"room": [None, room]}, u, addon="base")
    return {"id": uid}


def room_of(v) -> str:
    """"central", or the code of a governorate ("TN-11"): the room of a user."""
    v = str(v or "central").strip()
    if v != "central" and not P.q(sa.select(P.tables["base.governorate"].c.id).where(P.tables["base.governorate"].c.code == v)):
        raise HTTPException(400, f"no governorate {v}")
    return v


@app.put("/api/users/{uid}")
async def edit_user(uid: int, request: Request, u=Depends(admin)):
    b = await request.json()
    vals = {k: b[k] for k in ("name", "phone", "channel", "active", "is_admin") if k in b}
    if "channel" in vals:  # an account with its authenticator app keeps it; the administrator resets it instead
        if vals["channel"] not in ("email", "phone"):
            raise HTTPException(400, "channel: email or phone")
        if P.q(sa.select(P.ir_user.c.id).where((P.ir_user.c.id == uid) & P.ir_user.c.totp_secret.isnot(None))):
            vals.pop("channel")
    if "room" in b:
        vals["room"] = room_of(b["room"])
    if "apps" in b:
        vals["apps"] = json.dumps(b["apps"])
    with P.engine.begin() as c:
        before = c.execute(sa.select(P.ir_user).where(P.ir_user.c.id == uid)).first()
        if before is None:
            raise HTTPException(404)
        c.execute(sa.update(P.ir_user).where(P.ir_user.c.id == uid).values(**vals))
        before = dict(before._mapping)
        audit.record(P, c, "account", "ir_user", uid,
                     audit.diff(P, "ir_user", {k: before[k] for k in vals}, vals), u, addon="base")
    return {"ok": True}


# ------------------------------------------------------------------ settings of the systems, periodic jobs
@app.get("/api/settings/{key}")
def system_settings(key: str, request: Request, u=Depends(user)):
    """The settings a system declares (``[[setting]] key, string, kind, default``), with their current values."""
    if key not in P.manifests or not can_open(u, key):
        raise HTTPException(403)
    lang = i18n.lang_of(request)
    return [{**st, "string": LABELS.word(st.get("string"), lang), "value": P.setting(f"{key}.{st['key']}", st.get("default"))}
            for st in P.manifests[key].get("setting", [])]


@app.put("/api/settings/{key}")
async def set_system_settings(key: str, request: Request, u=Depends(admin)):
    known = {st["key"]: st for st in P.manifests.get(key, {}).get("setting", [])}
    b = await request.json()
    for k, v in b.items():
        if k not in known:
            raise HTTPException(400, f"no setting {k}")
        P.set_setting(f"{key}.{k}", v)
    with P.engine.begin() as c:
        P.log(c, "setting", key, None, None, u.login, json.dumps(b, ensure_ascii=False))
    return {"ok": True}


@app.get("/api/admin/crons")
def crons(request: Request, _=Depends(admin)):
    last = {r.name: r for r in P.q(sa.select(P.ir_cron))}
    lang = i18n.lang_of(request)
    return [{**cr, "string": LABELS.word(cr.get("string"), lang), "last_run": jsonable(last[cr["name"]].last_run) if cr["name"] in last else None,
             "last_result": json.loads(last[cr["name"]].last_result) if cr["name"] in last else None,
             "stopped": P.setting(f"cron.{cr['name']}.stopped", False)} for cr in P.crons()]


@app.get("/api/events")
def events_state(limit: int = 100, _=Depends(admin)):
    from ehimaya import events
    out = events.state(P, min(limit, 500))
    for k in ("failing", "latest"):
        out[k] = [{a: jsonable(b) for a, b in x.items()} for x in out[k]]
    return out


@app.post("/api/events/dispatch")
def events_dispatch(_=Depends(admin)):
    from ehimaya import events
    return events.dispatch(P)


@app.post("/api/events/deliveries/{did}/retry")
def events_retry(did: int, u=Depends(admin)):
    from ehimaya import events
    try:
        events.retry(P, did, u.login)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True}


# ------------------------------------------------------------------ the bridge with the integrated platform (1.14.0)
@app.post("/api/bridge/events")
async def bridge_events(request: Request):
    """The integrated platform's calls (OS20-1): no session; the key, the signature, the clock and the idempotency key
    stand for it, behind the reverse proxy's mutual TLS (ehimaya.bridge)."""
    from starlette.concurrency import run_in_threadpool

    from ehimaya import bridge
    raw = await request.body()
    try:
        out, headers = await run_in_threadpool(bridge.receive, P, raw, request.headers.get)
    except bridge.Refused as e:
        return JSONResponse({"detail": e.reason}, status_code=e.status)
    return Response(out, media_type="application/json", headers=headers)


@app.get("/api/bridge")
def bridge_state(limit: int = 100, _=Depends(admin)):
    from ehimaya import bridge
    out = bridge.state(P, min(limit, 500))
    out["latest"] = [{a: jsonable(b) for a, b in x.items()} for x in out["latest"]]
    return out


@app.post("/api/bridge/deliver")
def bridge_deliver(_=Depends(admin)):
    from ehimaya import bridge
    return bridge.deliver(P)


@app.post("/api/bridge/{bid}/retry")
def bridge_retry(bid: int, u=Depends(admin)):
    from ehimaya import bridge
    try:
        bridge.retry(P, bid, u.login)
    except ValueError as e:
        raise HTTPException(400, str(e)) from e
    return {"ok": True}


@app.post("/api/admin/crons/run")
def run_crons(_=Depends(admin)):
    return P.run_crons(force=True)


def _cron_loop():
    import threading
    import time

    def loop():
        while True:
            time.sleep(int(os.environ.get("EH_CRON_EVERY", "30")))
            try:
                P.follow(every=0)  # the jobs of a system another process installed
                P.run_crons()
            except Exception:  # noqa: BLE001 (the loop must outlive one bad run)
                pass
    threading.Thread(target=loop, name="ehimaya-cron", daemon=True).start()

    def deliver():  # the queue of events between the systems (ehimaya.events): a few seconds after the change
        from ehimaya import events
        n = 0
        while True:
            time.sleep(int(os.environ.get("EH_EVENTS_EVERY", "5")))
            try:
                P.follow(every=0)
                events.dispatch(P)
                from ehimaya import bridge
                bridge.deliver(P)  # the messages to the integrated platform (1.14.0)
                n += 1
                if n % 720 == 0:  # about every hour
                    events.prune(P)
            except Exception:  # noqa: BLE001
                pass
    threading.Thread(target=deliver, name="ehimaya-events", daemon=True).start()


if os.environ.get("EH_CRON", "1") == "1" and not os.environ.get("PYTEST_CURRENT_TEST"):
    _cron_loop()


# ------------------------------------------------------------------ the phone app (platform 1.15.0)
@app.get("/api/mobile")
def mobile_state(request: Request, _=Depends(admin)):
    """What the administrator hands to the staff: the address to open on the phone (as a QR code) and what it keeps."""
    from ehimaya import mobile, totp
    url = (os.environ.get("EH_PUBLIC_URL") or str(request.base_url)).rstrip("/") + "/"
    return {"url": url, "qr": totp.qr_svg(url), "secure": url.startswith("https://"), "version": mobile.version(),
            "offline": mobile.offline_models(P), "keep_hours": mobile.KEEP_HOURS}


@app.get("/manifest.webmanifest")
def web_manifest(request: Request):
    from ehimaya import mobile
    return JSONResponse(mobile.manifest(i18n.lang_of(request)), media_type="application/manifest+json",
                        headers={"Cache-Control": "no-cache"})


@app.get("/sw.js")
def service_worker():
    """The service worker, at the root so that it serves the whole platform; its version changes with every update."""
    from ehimaya import mobile
    return Response(mobile.service_worker(P, ROOT / "web"), media_type="text/javascript",
                    headers={"Cache-Control": "no-cache", "Service-Worker-Allowed": "/"})


# ------------------------------------------------------------------ the web client
app.mount("/web", StaticFiles(directory=ROOT / "web"), name="web")


@app.get("/")
def index():
    return FileResponse(ROOT / "web" / "index.html", headers={"Cache-Control": "no-cache"})
