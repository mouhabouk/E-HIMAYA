"""Accounts and access: a password, then a one-time code sent by e-mail or by SMS (the access confirmation).

* The first visit creates the system administrator (like the database creation of Odoo): name, e-mail, phone,
  password. There is no default password.
* Sign-in: the password is checked (scrypt), then a 6-digit code is sent on the channel the account chose
  (e-mail or phone). The code lives 5 minutes and allows 5 attempts. Only then is a session opened (12 hours).
* Delivery: SMTP when ``EH_SMTP_HOST`` is set, an SMS gateway when ``EH_SMS_URL`` is set. Without them (a test
  platform) the message is written to ``var/outbox.log`` and, only when ``EH_DEV=1``, shown on the screen with
  the amber [SIM] badge.
* The administrator grants each user the systems he may open (``apps``); the server refuses the others.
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

import sqlalchemy as sa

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
                         sa.Column("room", sa.String(16), default="central"))
    p.ir_challenge = sa.Table("ir_challenge", m, sa.Column("token", sa.String(64), primary_key=True),
                              sa.Column("user_id", sa.Integer), sa.Column("code", sa.String(128)),
                              sa.Column("channel", sa.String(8)), sa.Column("expires", sa.DateTime),
                              sa.Column("attempts", sa.Integer, default=0))
    p.ir_session = sa.Table("ir_session", m, sa.Column("token", sa.String(64), primary_key=True),
                            sa.Column("user_id", sa.Integer), sa.Column("expires", sa.DateTime))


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


def create_user(p, name, login, phone, password, is_admin=False, channel="email", apps=None, lang="ar") -> int:
    check_strength(password)
    if channel not in ("email", "phone"):
        raise AuthError("قناة التأكيد: email أو phone")
    with p.engine.begin() as c:
        if c.execute(sa.select(p.ir_user.c.id).where(p.ir_user.c.login == login.lower())).first():
            raise AuthError("هذا البريد مسجل")
        return c.execute(sa.insert(p.ir_user).values(
            name=name, login=login.lower(), phone=phone, password=hash_password(password), is_admin=is_admin,
            channel=channel, apps=json.dumps(apps or []), active=True, lang=lang, create_date=_now())).inserted_primary_key[0]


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
    if user.channel == "phone":
        return "•••• " + (user.phone or "")[-3:]
    name, _, dom = user.login.partition("@")
    return f"{name[:2]}•••@{dom}"


def login(p, login_: str, password: str) -> dict:
    u = p.q(sa.select(p.ir_user).where(p.ir_user.c.login == (login_ or "").lower()))
    if not u or not u[0].active or not check_password(password, u[0].password):
        raise AuthError("البريد أو كلمة المرور غير صحيحة")
    u = u[0]
    code, token = f"{secrets.randbelow(10**6):06d}", secrets.token_urlsafe(24)
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.user_id == u.id))
        c.execute(sa.insert(p.ir_challenge).values(token=token, user_id=u.id, code=_sha(token + code), channel=u.channel,
                                                   expires=_now() + CODE_TTL, attempts=0))
    via = send(p, u, f"رمز النفاذ إلى منظومة ء-حماية: {code} (صالح 5 دقائق)")
    out = {"challenge": token, "channel": u.channel, "to": mask(u), "via": via}
    if via == "outbox" and os.environ.get("EH_DEV") == "1":
        out["dev_code"] = code  # [SIM] test platform only
    return out


def verify(p, token: str, code: str) -> str:
    ch = p.q(sa.select(p.ir_challenge).where(p.ir_challenge.c.token == token))
    if not ch:
        raise AuthError("انتهت المحاولة، أعد الدخول")
    ch = ch[0]
    if ch.expires < _now() or ch.attempts >= MAX_ATTEMPTS:
        with p.engine.begin() as c:
            c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        raise AuthError("انتهت صلاحية الرمز، أعد الدخول")
    if not hmac.compare_digest(ch.code, _sha(token + (code or "").strip())):
        with p.engine.begin() as c:
            c.execute(sa.update(p.ir_challenge).where(p.ir_challenge.c.token == token).values(attempts=ch.attempts + 1))
        raise AuthError(f"الرمز غير صحيح ({MAX_ATTEMPTS - ch.attempts - 1} محاولات متبقية)")
    sid = secrets.token_urlsafe(32)
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_challenge).where(p.ir_challenge.c.token == token))
        c.execute(sa.insert(p.ir_session).values(token=_sha(sid), user_id=ch.user_id, expires=_now() + SESSION_TTL))
    return sid


def session_user(p, sid: str | None):
    if not sid:
        return None
    r = p.q(sa.select(p.ir_user).join(p.ir_session, p.ir_session.c.user_id == p.ir_user.c.id)
            .where((p.ir_session.c.token == _sha(sid)) & (p.ir_session.c.expires > _now()) & p.ir_user.c.active))
    return r[0] if r else None


def logout(p, sid: str):
    with p.engine.begin() as c:
        c.execute(sa.delete(p.ir_session).where(p.ir_session.c.token == _sha(sid)))


def user_apps(user) -> list[str] | None:
    """None means every system (the administrator)."""
    return None if user.is_admin else json.loads(user.apps or "[]")
