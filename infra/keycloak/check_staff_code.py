"""Proves the staff second factor by a code (Yamen 2026-12-07) on a real Keycloak, next to the authenticator app.

Against a Keycloak that imported infra/keycloak/realms with the provider jar (CI job "Keycloak · realm import"),
started with OTP_SMS_SECRET and EHIMAYA_API_INTERNAL_URL pointing at this script, which plays the API's
POST /internal/auth/staff-code: it checks the HMAC signature and the body, and keeps the code instead of sending it.

1. first sign-in: unchanged, the password change and the app's enrolment (no code is offered before the app is set
   up, and no request reaches the API);
2. second sign-in: the app's page comes first; «Try another way» lists the app, the e-mail code and the SMS code
   (the SMS code only when the account has a mobile number);
3. the e-mail code: one signed request with the account's id only (never an address), a wrong code is refused, the
   right one gives a token with amr ⊇ {pwd, otp};
4. the SMS code the same way; then a way the administrator withholds (the API answers 403) shows its message and no
   code field, and the app is still offered.

Standard library only. Usage: OTP_SMS_SECRET=... python3 infra/keycloak/check_staff_code.py http://localhost:8080 8099
"""

import base64
import hashlib
import hmac
import html
import json
import os
import re
import secrets
import sys
import threading
import time
import urllib.parse
import urllib.request
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from typing import Any

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from check_mfa import CLIENT, REALM, REDIRECT, Browser, admin_create_user, claims, form_action, sign_in, totp  # noqa: E402

SECRET = os.environ["OTP_SMS_SECRET"]
received: list[dict[str, Any]] = []
withheld: set[str] = set()
phones: list[str] = []  # the account's mobile number, as the API reads it from Keycloak


class FakeApi(BaseHTTPRequestHandler):
    def do_POST(self) -> None:  # noqa: N802 (http.server naming)
        body = self.rfile.read(int(self.headers["Content-Length"]))
        timestamp = self.headers.get("X-Timestamp", "")
        expected = "sha256=" + hmac.new(SECRET.encode(), timestamp.encode() + b"." + body, hashlib.sha256).hexdigest()
        if self.path != "/internal/auth/staff-code" or self.headers.get("X-Signature") != expected:
            self.send_response(401)
            self.end_headers()
            return
        message = json.loads(body)
        received.append(message)
        if message["channel"] in withheld or (message["channel"] == "sms" and not phones):
            answer, status = (b'{"detail":"no_address"}', 409) if message["channel"] == "sms" else (
                b'{"detail":"feature_hidden"}',
                403,
            )
        else:
            to = "c***@e***.invalid" if message["channel"] == "email" else "+216 ** *** 444"
            answer, status = json.dumps({"sent": True, "simulated": True, "to": to}).encode(), 200
        self.send_response(status)
        self.send_header("Content-Type", "application/json")
        self.send_header("Content-Length", str(len(answer)))
        self.end_headers()
        self.wfile.write(answer)

    def log_message(self, *args: Any) -> None:
        pass


def admin_token(kc: str) -> str:
    _, _, body = Browser().request(
        f"{kc}/realms/master/protocol/openid-connect/token",
        {"grant_type": "password", "client_id": "admin-cli", "username": "admin", "password": "admin"},
    )
    return str(json.loads(body)["access_token"])


def admin(kc: str, method: str, path: str, data: Any = None) -> Any:
    req = urllib.request.Request(  # noqa: S310
        f"{kc}/admin/realms/{REALM}{path}",
        data=json.dumps(data).encode() if data is not None else None,
        method=method,
        headers={"Authorization": f"Bearer {admin_token(kc)}", "Content-Type": "application/json"},
    )
    with urllib.request.urlopen(req, timeout=20) as resp:  # noqa: S310
        raw = resp.read()
        return json.loads(raw) if raw else None


def executions(kc: str) -> dict[str, str]:
    """providerId → execution id of the sub-flow where the member chooses."""
    flow = urllib.parse.quote("ehimaya second factor choice")
    return {e.get("providerId", ""): e["id"] for e in admin(kc, "GET", f"/authentication/flows/{flow}/executions")}


VERIFIER = secrets.token_urlsafe(48)
CHALLENGE = base64.urlsafe_b64encode(hashlib.sha256(VERIFIER.encode()).digest()).rstrip(b"=").decode()


def start(kc: str, username: str, password: str) -> tuple[Browser, str, int, str, str]:
    query = urllib.parse.urlencode(
        {
            "client_id": CLIENT,
            "redirect_uri": REDIRECT,
            "response_type": "code",
            "scope": "openid",
            "ui_locales": "en",
            "code_challenge": CHALLENGE,
            "code_challenge_method": "S256",
        }
    )
    browser = Browser()
    _, _, page = browser.request(f"{kc}/realms/{REALM}/protocol/openid-connect/auth?{query}")
    status, location, page = browser.request(form_action(page), {"username": username, "password": password})
    while status in (302, 303) and not location.startswith(REDIRECT):
        status, location, page = browser.request(urllib.parse.urljoin(kc, location))
    return browser, kc, status, location, page


def choose(browser: Browser, page: str, execution: str) -> tuple[int, str, str]:
    match = re.search(r'<form id="kc-select-try-another-way-form"[^>]*action="([^"]+)"', page)
    if not match:
        sys.exit(f"check_staff_code: no «Try another way» on the page:\n{page[:3000]}")
    status, location, page = browser.request(html.unescape(match.group(1)), {"tryAnotherWay": "on"})
    if execution not in page:
        sys.exit(f"check_staff_code: the way {execution} is not offered:\n{page[:3000]}")
    action = re.search(r'<form id="kc-select-credential-form"[^>]*action="([^"]+)"', page)
    if not action:
        sys.exit("check_staff_code: no choice of the way")
    return browser.request(html.unescape(action.group(1)), {"authenticationExecution": execution})


def expect_closed(kc: str, username: str, password: str, execution: str, words: str) -> None:
    """A way the API refuses (no address, withheld): its message, no code field, «Try another way» still there."""
    browser, _, _, _, page = start(kc, username, password)
    _, _, page = choose(browser, page, execution)
    if words not in page or 'name="otp"' in page or "try-another-way" not in page:
        sys.exit(f"check_staff_code: a closed way must say so and leave the other ways:\n{page}")


def token_of(browser: Browser, kc: str, location: str) -> dict[str, Any]:
    code = urllib.parse.parse_qs(urllib.parse.urlsplit(location).query)["code"][0]
    _, _, body = browser.request(
        f"{kc}/realms/{REALM}/protocol/openid-connect/token",
        {
            "grant_type": "authorization_code",
            "client_id": CLIENT,
            "redirect_uri": REDIRECT,
            "code": code,
            "code_verifier": VERIFIER,
        },
    )
    return claims(json.loads(body)["access_token"])


def by_code(kc: str, username: str, password: str, channel: str, provider: str, ids: dict[str, str]) -> None:
    before = len(received)
    browser, _, status, _, page = start(kc, username, password)
    if 'name="otp"' not in page or "kc-otp-login-form" not in page or "ehimaya-staff-code" in page:
        sys.exit(f"check_staff_code: the app is not the first way offered:\n{page[:2000]}")
    status, location, page = choose(browser, page, ids[provider])
    if len(received) != before + 1:
        sys.exit(f"check_staff_code: {channel}: expected one request to the API, got {len(received) - before}:\n{page}")
    sent = received[-1]
    if set(sent) != {"user_id", "channel", "code", "locale"} or sent["channel"] != channel:
        sys.exit(f"check_staff_code: unexpected body {sorted(sent)}")
    if "template: ehimaya-staff-code.ftl" not in page or "[SIM]" not in page:
        sys.exit(f"check_staff_code: {channel}: the code page (with its [SIM] badge) is missing:\n{page[:3000]}")
    wrong = f"{(int(sent['code']) + 1) % 1_000_000:06d}"
    status, location, page = browser.request(form_action(page), {"otp": wrong})
    if "Wrong code" not in page:
        sys.exit(f"check_staff_code: {channel}: a wrong code was not refused:\n{page[:3000]}")
    status, location, page = browser.request(form_action(page), {"otp": sent["code"]})
    while status in (302, 303) and not location.startswith(REDIRECT):
        status, location, page = browser.request(urllib.parse.urljoin(kc, location))
    if not location.startswith(REDIRECT):
        sys.exit(f"check_staff_code: {channel}: the right code did not sign in (HTTP {status}):\n{page[:3000]}")
    amr = token_of(browser, kc, location).get("amr") or []
    print(f"code by {channel}: amr = {amr}")
    if not {"pwd", "otp"} <= set(amr):
        sys.exit(f"check_staff_code: {channel}: the token does not prove the second factor")


def main() -> None:
    kc = (sys.argv[1] if len(sys.argv) > 1 else "http://localhost:8080").rstrip("/")
    port = int(sys.argv[2]) if len(sys.argv) > 2 else 8099
    server = ThreadingHTTPServer(("0.0.0.0", port), FakeApi)  # noqa: S104 (reached from the Keycloak container)
    threading.Thread(target=server.serve_forever, daemon=True).start()

    username = f"check.code.{secrets.token_hex(3)}"
    password, new_password = "Check#Code1-" + secrets.token_hex(4), "Check#Code2-" + secrets.token_hex(4)
    admin_create_user(kc, username, password)
    _, otp_key = sign_in(kc, username, password, new_password, None)
    if not otp_key or received:
        sys.exit("check_staff_code: the first sign-in must enrol the app and send no code")
    print("first sign-in: the app is set up, no code was sent")

    ids = executions(kc)
    by_code(kc, username, new_password, "email", "ehimaya-email-code", ids)

    # Before the number is on the account, the SMS way says so and leaves the others.
    expect_closed(kc, username, new_password, ids["ehimaya-sms-code"], "no mobile number")
    phones.append("+21622333444")
    user = admin(kc, "GET", f"/users?username={username}&exact=true")[0]
    user["attributes"] = {**user.get("attributes", {}), "phone_number": ["+21622333444"]}
    admin(kc, "PUT", f"/users/{user['id']}", user)
    by_code(kc, username, new_password, "sms", "ehimaya-sms-code", ids)

    withheld.add("email")
    time.sleep(61)  # one code a minute per way: the e-mail code above is still within its minute
    expect_closed(kc, username, new_password, ids["ehimaya-email-code"], "not open to your account")
    print("withheld way: refused with its message, the other ways stay")

    # The app is still accepted next to the codes.
    time.sleep(30 - time.time() % 30 + 1)
    browser, _, status, location, page = start(kc, username, new_password)
    status, location, page = browser.request(form_action(page), {"otp": totp(otp_key, time.time())})
    while status in (302, 303) and not location.startswith(REDIRECT):
        status, location, page = browser.request(urllib.parse.urljoin(kc, location))
    if not location.startswith(REDIRECT) or "otp" not in (token_of(browser, kc, location).get("amr") or []):
        sys.exit("check_staff_code: the authenticator app no longer signs in")
    print("authenticator app: still signs in")
    server.shutdown()
    print("check_staff_code: OK")


if __name__ == "__main__":
    main()
