"""One-time codes from an authenticator app on the phone (TOTP, RFC 6238): no message to send, works offline.

The secret is 20 random bytes shown once (a QR code and its text in base32), kept encrypted with the data key. A code
is accepted in its 30-second step or the one before or after (a phone's clock a little off), and never twice: the last
step used is kept, so a code seen over a shoulder or in a log is worth nothing afterwards.

Recovery codes: ten single-use codes shown once at enrollment, kept hashed, for a lost phone.
"""

import base64
import hashlib
import hmac
import secrets
import struct
import time
import urllib.parse

STEP = 30
DIGITS = 6
WINDOW = 1  # steps accepted before and after the current one
ISSUER = "e-Himaya"


def new_secret() -> str:
    return base64.b32encode(secrets.token_bytes(20)).decode().rstrip("=")


def _key(secret: str) -> bytes:
    s = secret.strip().replace(" ", "").upper()
    return base64.b32decode(s + "=" * (-len(s) % 8))


def code_at(secret: str, step: int) -> str:
    mac = hmac.new(_key(secret), struct.pack(">Q", step), hashlib.sha1).digest()
    off = mac[-1] & 0x0F
    n = struct.unpack(">I", mac[off:off + 4])[0] & 0x7FFFFFFF
    return f"{n % 10 ** DIGITS:0{DIGITS}d}"


def now_step(at: float | None = None) -> int:
    return int((time.time() if at is None else at) // STEP)


def check(secret: str, code: str, last_step: int | None, at: float | None = None) -> int | None:
    """The step the code belongs to when it is valid and newer than ``last_step``, else None."""
    code = "".join(ch for ch in (code or "") if ch.isdigit())
    if len(code) != DIGITS:
        return None
    cur = now_step(at)
    for step in range(cur - WINDOW, cur + WINDOW + 1):
        if last_step is not None and step <= last_step:
            continue
        if hmac.compare_digest(code_at(secret, step), code):
            return step
    return None


def uri(secret: str, account: str) -> str:
    label = urllib.parse.quote(f"{ISSUER}:{account}", safe=":@")
    q = urllib.parse.urlencode({"secret": secret, "issuer": ISSUER, "algorithm": "SHA1", "digits": DIGITS, "period": STEP})
    return f"otpauth://totp/{label}?{q}"


def qr_svg(text: str) -> str:
    """The QR code of the enrollment link, as an SVG (drawn on the server: the browser loads nothing from outside)."""
    import io

    import segno
    buf = io.BytesIO()
    segno.make(text, error="m").save(buf, kind="svg", scale=5, border=2, dark="#111", light="#fff", xmldecl=False)
    return buf.getvalue().decode()


# ------------------------------------------------------------------ recovery codes
def new_recovery(n: int = 10) -> list[str]:
    alphabet = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
    return ["-".join("".join(secrets.choice(alphabet) for _ in range(4)) for _ in range(2)) for _ in range(n)]


def recovery_hash(code: str) -> str:
    return hashlib.sha256(("eh-recovery:" + code.strip().upper().replace(" ", "")).encode()).hexdigest()


def looks_like_recovery(code: str) -> bool:
    c = (code or "").strip().upper()
    return len(c) == 9 and c[4] == "-"
