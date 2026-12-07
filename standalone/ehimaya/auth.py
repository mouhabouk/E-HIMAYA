"""Accounts and access: a password, then a one-time code sent by e-mail or by SMS (the access confirmation).

* The first visit creates the system administrator (like the database creation of Odoo): name, e-mail, phone,
  password. There is no default password.
* Sign-in: the password is checked (scrypt), then a 6-digit code is sent on the channel the account chose
  (e-mail or phone). The code lives 5 minutes and allows 5 attempts. Only then is a session opened (12 hours).
* Delivery: SMTP when ``EH_SMTP_HOST`` is set, an SMS gateway when ``EH_SMS_URL`` is set. Without them (a test
  platform) the message is written to ``var/outbox.log`` and, only when ``EH_DEV=1``, shown on the screen with
  the amber [SIM] badge.
* The administrator grants each user the systems he may open (``apps``); the server refuses the others.

Hardening (platform 1.5.0):

* **Authenticator app (TOTP)**: a code from an app on the phone replaces the code by e-mail or SMS once the account has
  enrolled (``ehimaya.totp``). The policy ``auth.totp_required`` makes it mandatory for the administrators and the
  operations rooms ("staff", the default), for every account ("all"), the administrators only ("admins") or nobody
  ("off"). An account that must and has not enrolled yet signs in with its e-mail/SMS code and then gets a session
  that only lets it enroll. Ten recovery codes, single use, for a lost phone; the administrator can reset it.
* **Locking**: ``auth.max_failures`` wrong passwords or codes in a row lock the account ``auth.lock_minutes``
  minutes; the administrator can unlock it earlier.
* **Sign-in log** (``ir_login``): every attempt, good or bad, with its step, the address and the browser.
* **Identity provider** (``ehimaya.oidc``): when the administrator turns it on, the other accounts sign in through it
  and their password here is refused; the administrators keep their password and their authenticator app, to reach
  the platform when the provider is down.
"""

import datetime as dt
import hashlib
import hmac
import json
import os
import secrets
import smtplib
import urllib.request
from email.message import EmailMessage
from types import SimpleNamespace

import sqlalchemy as sa

from ehimaya import audit, crypto, totp, webauthn

CODE_TTL = dt.timedelta(minutes=5)
SESSION_TTL = dt.timedelta(hours=12)
MAX_ATTEMPTS = 5


def define(p):
    m = p.meta
    p.ir_user = sa.Table("ir_user", m, sa.Column("id", sa.Integer, primary_key=True),
                         sa.Column("name", sa.String(128)), sa.Column("login", sa.String(128), unique=True),
                         sa.Column("phone", sa.String(32)), sa.Column("password", sa.String(255)),
                         sa.Column("is_admin", sa.Boolean, default=False), sa.Column("channel", sa.String(8)),
                         sa.Column("apps", sa.Text, default="[]"), sa.Column("active", sa.Boolean, default=True),
                         sa.Column("lang", sa.String(4), default="ar"), sa.Column("create_date", sa.DateTime),
                         # the operations room of the user: "central" (the national room) or a governorate code
                         # ("TN-11" for Tunis): the regional rooms see the records of their governorate only
                         sa.Column("room", sa.String(16), default="central"),
                         # the authenticator app: its secret (encrypted), one waiting for confirmation, the last step
                         # used (a code is never accepted twice) and the hashes of the recovery codes left
                         sa.Column("totp_secret", sa.Text), sa.Column("totp_pending", sa.Text),
                         sa.Column("totp_step", sa.Integer), sa.Column("recovery", sa.Text),
                         # wrong passwords or codes in a row, and the end of a lock
                         sa.Column("failed", sa.Integer, default=0), sa.Column("locked_until", sa.DateTime))
    p.ir_challenge = sa.Table("ir_challenge", m, sa.Column("token", sa.String(64), primary_key=True),
                              sa.Column("user_id", sa.Integer), sa.Column("code", sa.String(128)),
                              sa.Column("channel", sa.String(8)), sa.Column("expires", sa.DateTime),
                              sa.Column("attempts", sa.Integer, default=0),
                              # the session the challenge opens: "full", or "enroll" (only the enrollment of the app)
                              sa.Column("scope", sa.String(8), default="full"), sa.Column("method", sa.String(8)))
    p.ir_session = sa.Table("ir_session", m, sa.Column("token", sa.String(64), primary_key=True),
                            sa.Column("user_id", sa.Integer), sa.Column("expires", sa.DateTime),
                            sa.Column("scope", sa.String(8), default="full"), sa.Column("ip", sa.String(64)))
    # every sign-in attempt: who, when, which step, from where, and how it ended
    p.ir_login = sa.Table("ir_login", m, sa.Column("id", sa.Integer, primary_key=True), sa.Column("at", sa.DateTime, index=True),
                          sa.Column("login", sa.String(128)), sa.Column("user_id", sa.Integer, index=True),
                          sa.Column("method", sa.String(8)), sa.Column("step", sa.String(16)),
                          sa.Column("result", sa.String(16)), sa.Column("ip", sa.String(64)),
                          sa.Column("agent", sa.String(255)), sa.Column("detail", sa.String(255)))
    # a sign-in sent to the identity provider, until it comes back (state, nonce, PKCE verifier)
    # security keys (WebAuthn): only their public key and their counter
    p.ir_webauthn = sa.Table("ir_webauthn", m, sa.Column("id", sa.Integer, primary_key=True),
                             sa.Column("user_id", sa.Integer, index=True, nullable=False),
                             sa.Column("cred_id", sa.String(512), unique=True, nullable=False),
                             sa.Column("public_key", sa.Text, nullable=False), sa.Column("sign_count", sa.BigInteger, default=0),
                             sa.Column("name", sa.String(64)), sa.Column("aaguid", sa.String(32)),
                             sa.Column("created", sa.DateTime), sa.Column("last_used", sa.DateTime))
    # exceptional access: systems (and a room) given to an account for a few hours, with its reason; it ends by itself
    p.ir_grant = sa.Table("ir_grant", m, sa.Column("id", sa.Integer, primary_key=True),
                          sa.Column("user_id", sa.Integer, index=True, nullable=False), sa.Column("apps", sa.Text),
                          sa.Column("room", sa.String(16)), sa.Column("reason", sa.Text), sa.Column("by_login", sa.String(128)),
                          sa.Column("start", sa.DateTime), sa.Column("until", sa.DateTime, index=True),
                          sa.Column("revoked_at", sa.DateTime), sa.Column("revoked_by", sa.String(128)))
    p.ir_oidc = sa.Table("ir_oidc", m, sa.Column("state", sa.String(64), primary_key=True), sa.Column("nonce", sa.String(64)),
                         sa.Column("verifier", sa.String(128)), sa.Column("expires", sa.DateTime))


def _now():
    return dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)


def hash_password(pw: str) -> str:
    salt = secrets.token_bytes(16)
    h = hashlib.scrypt(pw.encode(), salt=salt, n=2**14, r=8, p=1)
    return f"scrypt$16384$8$1${salt.hex()}${h.hex()}"


def check_password(pw: str, stored: str) -> bool:
    try:
        _, n, r, p_, salt, h = stored.split("$")
        got = hashlib.scrypt(pw.encode(), salt=bytes.fromhex(salt), n=int(n), r=int(r), p=int(p_))
        return hmac.compare_digest(got.hex(), h)
    except (ValueError, AttributeError):
        return False


def _sha(s: str) -> str:
    return hashlib.sha256(s.encode()).hexdigest()


class AuthError(Exception):
    pass


def needs_setup(p) -> bool:
    return not p.q(sa.select(p.ir_user.c.id).limit(1))


def check_strength(pw: str):
    if len(pw) < 10 or pw.isalpha() or pw.isdigit():
        raise AuthError("كلمة المرور: 10 أحرف على الأقل، فيها حروف وأرقام")


def create_user(p, name, login, phone, password, is_admin=False, channel="email", apps=None, lang="ar", by=None) -> int:
    check_strength(password)
    if channel not in ("email", "phone"):
        raise AuthError("قناة التأكيد: email أو phone")
    with p.engine.begin() as c:
        if c.execute(sa.select(p.ir_user.c.id).where(p.ir_user.c.login == login.lower())).first():
            raise AuthError("هذا البريد مسجل")
        vals = dict(name=name, login=login.lower(), phone=phone, is_admin=is_admin, channel=channel,
                    apps=json.dumps(apps or []), active=True, lang=lang)
        uid = c.execute(sa.insert(p.ir_user).values(**vals, password=hash_password(password), create_date=_now())
                        ).inserted_primary_key[0]
        audit.record(p, c, "account", "ir_user", uid, audit.diff(p, "ir_user", None, vals),
                     by or SimpleNamespace(id=uid, login=login.lower()))
        return uid


def send(p, user, text: str) -> str:
    """Deliver a code; returns where it went. Never logs the code itself outside the outbox of a test platform."""
    if user.channel == "phone" and os.environ.get("EH_SMS_URL"):
        req = urllib.request.Request(os.environ["EH_SMS_URL"], method="POST",
                                     data=json.dumps({"to": user.phone, "text": text}).encode(),
                                     headers={"Content-Type": "application/json",
                                              "Authorization": f"Bearer {os.environ.get('EH_SMS_TOKEN', '')}"})
        urllib.request.urlopen(req, timeout=15)  # noqa: S310 (gateway address set by the administrator)
        return "sms"
    if user.channel == "email" and os.environ.get("EH_SMTP_HOST"):
        msg = EmailMessage()
        msg["From"], msg["To"], msg["Subject"] = os.environ.get("EH_SMTP_FROM", "no-reply@ehimaya.tn"), user.login, "رمز النفاذ ء-حماية"
        msg.set_content(text)
        with smtplib.SMTP(os.environ["EH_SMTP_HOST"], int(os.environ.get("EH_SMTP_PORT", 587)), timeout=15) as s:
            s.starttls()
            if os.environ.get("EH_SMTP_USER"):
                s.login(os.environ["EH_SMTP_USER"], os.environ.get("EH_SMTP_PASSWORD", ""))
            s.send_message(msg)
        return "smtp"
    with open(p.var / "outbox.log", "a", encoding="utf-8") as f:
        f.write(f"{_now().isoformat()} [SIM] to {user.phone if user.channel == 'phone' else user.login}: {text}\n")
    return "outbox"


def mask(user) -> str:
    if user.channel == "totp":
        return "تطبيق المصادقة"
    if user.channel == "phone":
        return "•••• " + (user.phone or "")[-3:]
    name, _, dom = user.login.partition("@")
    return f"{name[:2]}•••@{dom}"


# ------------------------------------------------------------------ the policy, set by the administrator
POLICY = {"totp_required": "staff", "max_failures": 5, "lock_minutes": 15, "oidc_enabled": False, "oidc_issuer": "",
          "oidc_client_id": "", "oidc_label": "مزوّد الهوية"}
TOTP_MODES = ("staff", "all", "admins", "off")
_DUMMY = "scrypt$16384$8$1$00000000000000000000000000000000$" + "0" * 128


def policy(p) -> dict:
    """The policy in force: what the administrator set, else the defaults (the default of the second factor may come
    from ``EH_AUTH_TOTP_REQUIRED`` on the server, for a test platform)."""
    defaults = {**POLICY, "totp_required": os.environ.get("EH_AUTH_TOTP_REQUIRED", POLICY["totp_required"])}
    return {k: p.setting(f"auth.{k}", v) for k, v in defaults.items()}


def set_policy(p, vals: dict, by: str) -> dict:
    cur = policy(p)
    for k, v in vals.items():
        if k not in POLICY:
            raise AuthError(f"لا إعداد {k}")
        if k == "totp_required" and v not in TOTP_MODES:
            raise AuthError("المصادقة الثنائية: staff أو all أو admins أو off")
        if k in ("max_failures", "lock_minutes"):
            v = int(v)
            if not (k == "max_failures" and 3 <= v <= 20 or k == "lock_minutes" and 1 <= v <= 1440):
                raise AuthError("المحاولات من 3 إلى 20، والإيقاف من دقيقة إلى يوم")
        if k == "oidc_enabled":
            v = bool(v)
        cur[k] = v
    if cur["oidc_enabled"] and not (cur["oidc_issuer"] and cur["oidc_client_id"] and os.environ.get("EH_OIDC_CLIENT_SECRET")):
        raise AuthError("مزوّد الهوية: العنوان ومعرّف المنظومة في الإعدادات، والسر في EH_OIDC_CLIENT_SECRET على الخادم")
    before = policy(p)
    for k, v in cur.items():
        p.set_setting(f"auth.{k}", v)
    with p.engine.begin() as c:
        p.log(c, "auth_policy", "base", None, None, by, json.dumps(vals, ensure_ascii=False))
        audit.record(p, c, "account", "auth.policy", None, audit.diff(p, "auth.policy", before, cur),
                     SimpleNamespace(id=None, login=by), addon="base")
    return cur


def is_staff(u) -> bool:
    """An administrator, or an account of the operations rooms (the citizens' accounts are not staff)."""
    return bool(u.is_admin) or "opscentres" in json.loads(u.apps or "[]")


def totp_required(p, u) -> bool:
    mode = policy(p)["totp_required"]
    return mode == "all" or (mode == "staff" and is_staff(u)) or (mode == "admins" and bool(u.is_admin))


# ------------------------------------------------------------------ the sign-in log and the lock
def log_login(p, c, login_, user_id, step, result, ip=None, agent=None, detail=None, method="local"):
    c.execute(sa.insert(p.ir_login).values(at=_now(), login=(login_ or "")[:128], user_id=user_id, method=method, step=step,
                                           result=result, ip=(ip or "")[:64] or None, agent=(agent or "")[:255] or None,
                                           detail=(detail or "")[:255] or None))


def _locked(u) -> int:
    """Minutes left of the account's lock (0: not locked)."""
    if u.locked_until and u.locked_until > _now():
        return max(1, int((u.locked_until - _now()).total_seconds() // 60) + 1)
    return 0


def _failure(p, c, u, step, ip, agent, method="local", detail=None) -> bool:
    """Count a wrong password or code; lock the account at the limit. True when it is now locked."""
    pol = policy(p)
    n = (u.failed or 0) + 1
    if n >= int(pol["max_failures"]):
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(
            failed=0, locked_until=_now() + dt.timedelta(minutes=int(pol["lock_minutes"]))))
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.user_id == u.id))
        log_login(p, c, u.login, u.id, step, "locked", ip, agent, f"{n} محاولات خاطئة", method)
        return True
    c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(failed=n))
    log_login(p, c, u.login, u.id, step, "fail", ip, agent, detail, method)
    return False


def _locked_error(minutes: int) -> "AuthError":
    return AuthError(f"الحساب موقوف مؤقتا بعد محاولات خاطئة متتالية، أعد المحاولة بعد {minutes} دقيقة أو اطلب من مدير النظام فتحه")


# ------------------------------------------------------------------ sign-in
def login(p, login_: str, password: str, ip: str | None = None, agent: str | None = None) -> dict:
    u = p.q(sa.select(p.ir_user).where(p.ir_user.c.login == (login_ or "").lower()))
    u = u[0] if u else None
    if u is None or not u.active:
        check_password(password or "", _DUMMY)  # the same time whether the account exists or not
        with p.engine.begin() as c:
            log_login(p, c, login_, u.id if u else None, "password", "fail", ip, agent, "unknown" if u is None else "inactive")
        raise AuthError("البريد أو كلمة المرور غير صحيحة")
    left = _locked(u)
    if left:
        with p.engine.begin() as c:
            log_login(p, c, u.login, u.id, "password", "locked", ip, agent)
        raise _locked_error(left)
    if not check_password(password or "", u.password):
        with p.engine.begin() as c:
            locked = _failure(p, c, u, "password", ip, agent)
        if locked:
            raise _locked_error(int(policy(p)["lock_minutes"]))
        raise AuthError("البريد أو كلمة المرور غير صحيحة")
    if policy(p)["oidc_enabled"] and not u.is_admin:
        with p.engine.begin() as c:
            log_login(p, c, u.login, u.id, "password", "refused", ip, agent, "identity provider on")
        raise AuthError(f"الدخول بكلمة المرور موقوف: ادخل عبر «{policy(p)['oidc_label']}»")
    with p.engine.begin() as c:
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(failed=0))
        log_login(p, c, u.login, u.id, "password", "ok", ip, agent)
    return second_step(p, u, "local")


def second_step(p, u, method: str, provider_mfa: bool = False) -> dict:
    """The second factor after a good password (or a sign-in through the provider): the app's code when the account
    enrolled, else a code by e-mail or SMS, after which an account that must enroll gets an enrollment session."""
    token = secrets.token_urlsafe(24)
    if key_ids(p, u.id):  # a security key: the strongest factor first (its challenge also takes the app's code)
        with p.engine.begin() as c:
            c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.user_id == u.id))
            c.execute(sa.insert(p.ir_challenge).values(token=token, user_id=u.id, code=webauthn.new_challenge(), channel="key",
                                                       expires=_now() + CODE_TTL, attempts=0, scope="full", method=method))
        return {"challenge": token, "channel": "key", "to": mask(u), "via": "key", "totp": bool(u.totp_secret)}
    must_enroll = not u.totp_secret and totp_required(p, u) and not provider_mfa
    if u.totp_secret:
        with p.engine.begin() as c:
            c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.user_id == u.id))
            c.execute(sa.insert(p.ir_challenge).values(token=token, user_id=u.id, code="", channel="totp",
                                                       expires=_now() + CODE_TTL, attempts=0, scope="full", method=method))
        return {"challenge": token, "channel": "totp", "to": mask(u), "via": "app"}
    code = f"{secrets.randbelow(10**6):06d}"
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.user_id == u.id))
        c.execute(sa.insert(p.ir_challenge).values(token=token, user_id=u.id, code=_sha(token + code), channel=u.channel,
                                                   expires=_now() + CODE_TTL, attempts=0,
                                                   scope="enroll" if must_enroll else "full", method=method))
    via = send(p, u, f"رمز النفاذ إلى منظومة ء-حماية: {code} (صالح 5 دقائق)")
    out = {"challenge": token, "channel": u.channel, "to": mask(u), "via": via, "enroll": must_enroll}
    if via == "outbox" and os.environ.get("EH_DEV") == "1":
        out["dev_code"] = code  # [SIM] test platform only
    return out


def verify(p, token: str, code: str, ip: str | None = None, agent: str | None = None) -> tuple[str, str]:
    """Check the second factor; returns the new session and its scope ("full" or "enroll")."""
    ch = p.q(sa.select(p.ir_challenge).where(p.ir_challenge.c.token == (token or "")))
    if not ch:
        raise AuthError("انتهت المحاولة، أعد الدخول")
    ch = ch[0]
    u = p.q(sa.select(p.ir_user).where(p.ir_user.c.id == ch.user_id))[0]
    if ch.channel == "keyreg":
        raise AuthError("انتهت المحاولة، أعد الدخول")
    step = "totp" if ch.channel in ("totp", "key") else "code"
    if ch.expires < _now() or ch.attempts >= MAX_ATTEMPTS or _locked(u):
        with p.engine.begin() as c:
            c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        raise AuthError("انتهت صلاحية الرمز، أعد الدخول")
    ok, used = False, None
    if ch.channel in ("totp", "key"):  # the key's challenge also takes a recovery code, and the app's code if enrolled
        if totp.looks_like_recovery(code):
            hashes = json.loads(u.recovery or "[]")
            h = totp.recovery_hash(code)
            if h in hashes:
                ok, step = True, "recovery"
                hashes.remove(h)
                used = {"recovery": json.dumps(hashes)}
        elif u.totp_secret:
            got = totp.check(crypto.open_(u.totp_secret, "ir_user.totp"), code, u.totp_step)
            if got is not None:
                ok, used = True, {"totp_step": got}
    else:
        ok = hmac.compare_digest(ch.code, _sha(token + (code or "").strip()))
    if not ok:
        with p.engine.begin() as c:
            c.execute(sa.update(p.ir_challenge).where(p.ir_challenge.c.token == token).values(attempts=ch.attempts + 1))
            locked = _failure(p, c, u, step, ip, agent, ch.method or "local")
        if locked:
            raise _locked_error(int(policy(p)["lock_minutes"]))
        raise AuthError(f"الرمز غير صحيح ({MAX_ATTEMPTS - ch.attempts - 1} محاولات متبقية)")
    sid = secrets.token_urlsafe(32)
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(failed=0, **(used or {})))
        c.execute(sa.insert(p.ir_session).values(token=_sha(sid), user_id=ch.user_id, expires=_now() + SESSION_TTL,
                                                 scope=ch.scope or "full", ip=(ip or "")[:64] or None))
        log_login(p, c, u.login, u.id, step, "ok", ip, agent, "enroll" if ch.scope == "enroll" else None, ch.method or "local")
    return sid, ch.scope or "full"


def open_session(p, u, ip=None) -> str:
    sid = secrets.token_urlsafe(32)
    with p.engine.begin() as c:
        c.execute(sa.insert(p.ir_session).values(token=_sha(sid), user_id=u.id, expires=_now() + SESSION_TTL, scope="full",
                                                 ip=(ip or "")[:64] or None))
    return sid


def session_info(p, sid: str | None):
    """(user, scope) of a live session, or (None, None)."""
    if not sid:
        return None, None
    r = p.q(sa.select(p.ir_user, p.ir_session.c.scope.label("session_scope"))
            .join(p.ir_session, p.ir_session.c.user_id == p.ir_user.c.id)
            .where((p.ir_session.c.token == _sha(sid)) & (p.ir_session.c.expires > _now()) & p.ir_user.c.active))
    return (with_grants(p, r[0]), r[0].session_scope or "full") if r else (None, None)


def session_user(p, sid: str | None):
    """The user of a full session (an enrollment session opens nothing but the enrollment)."""
    u, scope = session_info(p, sid)
    return u if scope == "full" else None


def logout(p, sid: str):
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_session).where(p.ir_session.c.token == _sha(sid)))


# ------------------------------------------------------------------ the authenticator app
def totp_start(p, u) -> dict:
    """A new secret, waiting for the first code from the app: its QR code and its text."""
    secret = totp.new_secret()
    with p.engine.begin() as c:
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(totp_pending=crypto.seal(secret, "ir_user.totp")))
    link = totp.uri(secret, u.login)
    return {"secret": " ".join(secret[i:i + 4] for i in range(0, len(secret), 4)), "uri": link, "svg": totp.qr_svg(link)}


def totp_confirm(p, u, sid: str, code: str, ip=None, agent=None) -> list[str]:
    """The first code proves the app holds the secret: it becomes the account's, the session becomes full, and the
    recovery codes are returned (shown once)."""
    pending = crypto.open_(u.totp_pending, "ir_user.totp") if u.totp_pending else None
    if not pending:
        raise AuthError("ابدأ التسجيل من جديد")
    step = totp.check(pending, code, None)
    if step is None:
        with p.engine.begin() as c:
            log_login(p, c, u.login, u.id, "enroll", "fail", ip, agent)
        raise AuthError("الرمز غير صحيح: أدخل الرمز الظاهر الآن في التطبيق")
    codes = totp.new_recovery()
    with p.engine.begin() as c:
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(
            totp_secret=u.totp_pending, totp_pending=None, totp_step=step, channel="totp",
            recovery=json.dumps([totp.recovery_hash(x) for x in codes])))
        c.execute(sa.update(p.ir_session).where(p.ir_session.c.token == _sha(sid)).values(scope="full"))
        log_login(p, c, u.login, u.id, "enroll", "ok", ip, agent)
        audit.record(p, c, "account", "ir_user", u.id, {"second_factor": [u.channel, "totp"]}, u, addon="base")
    return codes


def reset_second_factor(p, uid: int, by) -> None:
    """For a lost phone: the account signs in with its e-mail/SMS code again, then enrolls again if it must."""
    if uid == by.id:
        raise AuthError("لا يعيد المدير تهيئة مصادقته بنفسه: يطلبها من مدير آخر، أو يستعمل رمزا احتياطيا")
    with p.engine.begin() as c:
        u = c.execute(sa.select(p.ir_user).where(p.ir_user.c.id == uid)).first()
        if not u:
            raise AuthError("الحساب غير موجود")
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == uid).values(
            totp_secret=None, totp_pending=None, totp_step=None, recovery=None,
            channel="phone" if (u.channel == "totp" and u.phone) else ("email" if u.channel == "totp" else u.channel)))
        c.execute(sa.delete(p.ir_session).where(p.ir_session.c.user_id == uid))
        c.execute(sa.delete(p.ir_webauthn).where(p.ir_webauthn.c.user_id == uid))
        p.log(c, "second_factor_reset", "base", None, None, by.login, u.login)
        audit.record(p, c, "account", "ir_user", uid, {"second_factor": [u.channel, "reset"], "sessions": ["open", "closed"]},
                     by, addon="base")


def unlock(p, uid: int, by) -> None:
    with p.engine.begin() as c:
        u = c.execute(sa.select(p.ir_user.c.login).where(p.ir_user.c.id == uid)).first()
        if not u:
            raise AuthError("الحساب غير موجود")
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == uid).values(failed=0, locked_until=None))
        p.log(c, "account_unlocked", "base", None, None, by.login, u.login)
        audit.record(p, c, "account", "ir_user", uid, {"locked": [True, False]}, by, addon="base")


# ------------------------------------------------------------------ exceptional access
MAX_HOURS = 72


def active_grants(p, uid: int, c=None) -> list[dict]:
    t = p.ir_grant
    stmt = sa.select(t).where(t.c.user_id == uid, t.c.revoked_at.is_(None), t.c.start <= _now(), t.c.until > _now()).order_by(t.c.id)
    rows = c.execute(stmt) if c is not None else p.q(stmt)
    return [dict(r._mapping) for r in rows]


def with_grants(p, row):
    """The account as it acts now: its own systems, and those of its exceptional access still running (its room too,
    the last one given)."""
    from types import SimpleNamespace
    u = SimpleNamespace(**dict(row._mapping)) if hasattr(row, "_mapping") else row
    u.grants = [] if u.is_admin else active_grants(p, u.id)
    if u.grants:
        apps = json.loads(u.apps or "[]")
        for g in u.grants:
            apps += [a for a in json.loads(g["apps"] or "[]") if a not in apps]
        u.own_apps, u.own_room = u.apps, u.room
        u.apps = json.dumps(apps)
        rooms = [g["room"] for g in u.grants if g["room"]]
        if rooms:
            u.room = rooms[-1]
    return u


def grant(p, uid: int, apps: list[str], hours: float, reason: str, by, room: str | None = None) -> dict:
    """Give an account systems (and a room) for ``hours`` (at most 72), for a written reason; logged and audited."""
    reason = (reason or "").strip()
    if len(reason) < 10:
        raise AuthError("اكتب سبب الدخول الاستثنائي (عشرة أحرف على الأقل)")
    try:
        hours = float(hours)
    except (TypeError, ValueError):
        raise AuthError("المدة بالساعات") from None
    if not 0 < hours <= MAX_HOURS:
        raise AuthError(f"المدة من دقائق إلى {MAX_HOURS} ساعة")
    apps = sorted({str(a) for a in apps or []})
    unknown = [a for a in apps if a not in p.installed()]
    if unknown:
        raise AuthError("أنظمة غير مثبّتة: " + "، ".join(unknown))
    room = (room or "").strip() or None
    if not apps and not room:
        raise AuthError("اختر نظاما أو غرفة")
    with p.engine.begin() as c:
        u = c.execute(sa.select(p.ir_user).where(p.ir_user.c.id == uid)).first()
        if not u or not u.active:
            raise AuthError("الحساب غير موجود أو غير نشط")
        if u.is_admin:
            raise AuthError("المدير يملك كل الأنظمة")
        if room and room != "central":
            g = p.tables.get("base.governorate")
            if g is None or not c.execute(sa.select(g.c.id).where(g.c.code == room)).first():
                raise AuthError("غرفة غير معروفة")
        start = _now()
        until = start + dt.timedelta(hours=hours)
        gid = c.execute(sa.insert(p.ir_grant).values(user_id=uid, apps=json.dumps(apps), room=room, reason=reason[:1000],
                                                     by_login=by.login, start=start, until=until)).inserted_primary_key[0]
        p.log(c, "access_granted", "base", None, None, by.login, f"{u.login}: {', '.join(apps)} {room or ''} → {until:%Y-%m-%d %H:%M}")
        audit.record(p, c, "account", "ir_grant", gid, {"user": [None, u.login], "apps": [None, apps], "room": [None, room],
                                                        "until": [None, until.isoformat(sep=" ")], "reason": [None, reason[:500]]},
                     by, addon="base")
    return {"id": gid, "until": until}


def revoke(p, gid: int, by) -> None:
    with p.engine.begin() as c:
        t = p.ir_grant
        g = c.execute(sa.select(t).where(t.c.id == gid)).first()
        if not g:
            raise AuthError("لا دخول استثنائي بهذا الرقم")
        if g.revoked_at or g.until <= _now():
            raise AuthError("انتهى هذا الدخول من قبل")
        c.execute(sa.update(t).where(t.c.id == gid).values(revoked_at=_now(), revoked_by=by.login))
        audit.record(p, c, "account", "ir_grant", gid, {"revoked": [False, True]}, by, addon="base")


def grants(p, limit: int = 100) -> list[dict]:
    t, u = p.ir_grant, p.ir_user
    rows = p.q(sa.select(t, u.c.login, u.c.name).join(u, u.c.id == t.c.user_id).order_by(t.c.id.desc()).limit(limit))
    now = _now()
    out = []
    for r in rows:
        d = dict(r._mapping)
        d["apps"] = json.loads(d["apps"] or "[]")
        d["state"] = "revoked" if d["revoked_at"] else "ended" if d["until"] <= now else "active"
        out.append(d)
    return out


def logins(p, limit: int = 200, user_id: int | None = None) -> list[dict]:
    t = p.ir_login
    stmt = sa.select(t).order_by(t.c.id.desc()).limit(max(1, min(int(limit), 2000)))
    if user_id:
        stmt = stmt.where(t.c.user_id == user_id)
    return [dict(r._mapping) for r in p.q(stmt)]


def second_factor_state(u, keys: int = 0) -> str:
    return "key" if keys else "app" if u.totp_secret else ("pending" if u.totp_pending else "none")


# ------------------------------------------------------------------ security keys (WebAuthn)
MAX_KEYS = 5


def key_ids(p, uid: int) -> list[str]:
    return [r.cred_id for r in p.q(sa.select(p.ir_webauthn.c.cred_id).where(p.ir_webauthn.c.user_id == uid))]


def keys_of(p, uid: int) -> list[dict]:
    t = p.ir_webauthn
    return [dict(r._mapping) for r in p.q(sa.select(t.c.id, t.c.name, t.c.created, t.c.last_used, t.c.aaguid)
                                          .where(t.c.user_id == uid).order_by(t.c.id))]


def key_counts(p) -> dict[int, int]:
    t = p.ir_webauthn
    return {r.user_id: r.n for r in p.q(sa.select(t.c.user_id, sa.func.count().label("n")).group_by(t.c.user_id))}


def key_register_start(p, u, rp_id: str, rp_name: str = "ء-حماية") -> dict:
    """The options of a new key for the account signed in (or enrolling); the challenge waits 5 minutes."""
    have = key_ids(p, u.id)
    if len(have) >= MAX_KEYS:
        raise AuthError(f"{MAX_KEYS} مفاتيح على الأكثر لكل حساب: احذف واحدا أولا")
    token, challenge = secrets.token_urlsafe(24), webauthn.new_challenge()
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where((p.ir_challenge.c.user_id == u.id) & (p.ir_challenge.c.channel == "keyreg")))
        c.execute(sa.insert(p.ir_challenge).values(token=token, user_id=u.id, code=challenge, channel="keyreg",
                                                   expires=_now() + CODE_TTL, attempts=0, scope="full", method="local"))
    return {"token": token, "options": webauthn.creation_options(rp_id, rp_name, u.id, u.login, u.name, challenge, have)}


def key_register_finish(p, u, sid: str, token: str, cred: dict, name: str, origin: str, rp_id: str,
                        ip=None, agent=None) -> list[str]:
    """Keep the new key; an enrollment session becomes full. Returns new recovery codes when the account had none
    (shown once), else []."""
    ch = p.q(sa.select(p.ir_challenge).where((p.ir_challenge.c.token == (token or "")) & (p.ir_challenge.c.channel == "keyreg")
                                              & (p.ir_challenge.c.user_id == u.id)))
    if not ch or ch[0].expires < _now():
        raise AuthError("انتهت مهلة التسجيل: أعد المحاولة")
    try:
        got = webauthn.verify_creation(cred or {}, ch[0].code, origin, rp_id)
    except webauthn.WebAuthnError as e:
        with p.engine.begin() as c:
            log_login(p, c, u.login, u.id, "enroll", "fail", ip, agent, f"key: {e}"[:255])
        raise AuthError(f"لم يُقبل المفتاح: {e}") from e
    codes = [] if u.recovery and json.loads(u.recovery) else totp.new_recovery()
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        if c.execute(sa.select(p.ir_webauthn.c.id).where(p.ir_webauthn.c.cred_id == got["cred_id"])).first():
            raise AuthError("هذا المفتاح مسجّل من قبل")
        kid = c.execute(sa.insert(p.ir_webauthn).values(user_id=u.id, cred_id=got["cred_id"], public_key=got["public_key"],
                                                        sign_count=got["sign_count"], aaguid=got["aaguid"],
                                                        name=(name or "مفتاح أمان").strip()[:64], created=_now())).inserted_primary_key[0]
        if codes:
            c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(recovery=json.dumps([totp.recovery_hash(x) for x in codes])))
        c.execute(sa.update(p.ir_session).where(p.ir_session.c.token == _sha(sid)).values(scope="full"))
        log_login(p, c, u.login, u.id, "enroll", "ok", ip, agent, "key")
        audit.record(p, c, "account", "ir_webauthn", kid, {"user": [None, u.login], "key": [None, (name or "")[:64] or "مفتاح أمان"]},
                     u, addon="base")
    return codes


def key_remove(p, uid: int, key: int, by) -> None:
    """An account removes its own key, or the administrator one of any account."""
    if uid != by.id and not by.is_admin:
        raise AuthError("لا يحذف مفتاح حساب إلا صاحبه أو المدير")
    t = p.ir_webauthn
    with p.engine.begin() as c:
        r = c.execute(sa.select(t).where((t.c.id == key) & (t.c.user_id == uid))).first()
        if not r:
            raise AuthError("لا مفتاح بهذا الرقم")
        c.execute(sa.delete(t).where(t.c.id == key))
        audit.record(p, c, "account", "ir_webauthn", key, {"key": [r.name, None]}, by, addon="base")


def key_options(p, token: str, rp_id: str) -> dict:
    """The options of ``navigator.credentials.get`` for the second step of a sign-in."""
    ch = p.q(sa.select(p.ir_challenge).where((p.ir_challenge.c.token == (token or "")) & (p.ir_challenge.c.channel == "key")))
    if not ch or ch[0].expires < _now():
        raise AuthError("انتهت المحاولة، أعد الدخول")
    return webauthn.request_options(rp_id, ch[0].code, key_ids(p, ch[0].user_id))


def key_verify(p, token: str, cred: dict, origin: str, rp_id: str, ip=None, agent=None) -> tuple[str, str]:
    """The key's answer to the second step: a session, or a failure that counts toward the lock."""
    ch = p.q(sa.select(p.ir_challenge).where((p.ir_challenge.c.token == (token or "")) & (p.ir_challenge.c.channel == "key")))
    if not ch:
        raise AuthError("انتهت المحاولة، أعد الدخول")
    ch = ch[0]
    u = p.q(sa.select(p.ir_user).where(p.ir_user.c.id == ch.user_id))[0]
    if ch.expires < _now() or ch.attempts >= MAX_ATTEMPTS or _locked(u):
        with p.engine.begin() as c:
            c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        raise AuthError("انتهت المحاولة، أعد الدخول")
    t = p.ir_webauthn
    row = p.q(sa.select(t).where((t.c.cred_id == str((cred or {}).get("id", ""))) & (t.c.user_id == u.id)))
    try:
        if not row:
            raise webauthn.WebAuthnError("this key is not one of the account's")
        count = webauthn.verify_assertion(cred, ch.code, origin, rp_id, row[0].public_key, row[0].sign_count or 0)
    except webauthn.WebAuthnError as e:
        with p.engine.begin() as c:
            c.execute(sa.update(p.ir_challenge).where(p.ir_challenge.c.token == token).values(attempts=ch.attempts + 1))
            copied = "copied" in str(e)  # a security event the administrator must see in the sign-in log
            locked = _failure(p, c, u, "key", ip, agent, ch.method or "local",
                              "عداد المفتاح رجع إلى الوراء: قد يكون منسوخا" if copied else None)
        if locked:
            raise _locked_error(int(policy(p)["lock_minutes"])) from e
        raise AuthError(f"لم يُقبل المفتاح ({MAX_ATTEMPTS - ch.attempts - 1} محاولات متبقية)") from e
    sid = secrets.token_urlsafe(32)
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        c.execute(sa.update(t).where(t.c.id == row[0].id).values(sign_count=count, last_used=_now()))
        c.execute(sa.update(p.ir_user).where(p.ir_user.c.id == u.id).values(failed=0))
        c.execute(sa.insert(p.ir_session).values(token=_sha(sid), user_id=u.id, expires=_now() + SESSION_TTL, scope="full",
                                                 ip=(ip or "")[:64] or None))
        log_login(p, c, u.login, u.id, "key", "ok", ip, agent, row[0].name, ch.method or "local")
    return sid, "full"


def user_apps(user) -> list[str] | None:
    """None means every system (the administrator)."""
    return None if user.is_admin else json.loads(user.apps or "[]")
