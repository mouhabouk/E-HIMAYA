"""Load test of the platform: many rooms at once on one server, as in a large incident [SIM].

    EH_TEST_PG=postgresql+psycopg://... .venv/bin/python tools/load_test.py --users 50 --seconds 120 [--workers 1]

It builds a fresh platform in a temporary folder (PostgreSQL when EH_TEST_PG is set, SQLite otherwise), starts the
server (uvicorn, as in production) on a free port, installs the operations rooms, creates one account per room
(the 24 governorates, then more on the central room), then each account, in parallel and without pause:

* reads the list of incidents (60 %), opens one (15 %), follows the sync feed (10 %),
* records a new incident (10 %) or changes one (5 %).

It prints, for each action, the count, the errors and the response times (median, 95th and 99th percentile), the
requests per second, and checks at the end that the audit log's chain still holds and that every incident created is
there. Nothing is kept: the temporary folder and the database are removed.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import random
import socket
import statistics
import subprocess
import sys
import time
from pathlib import Path

import httpx

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

PW_ADMIN, PW_ROOM = "Himaya-2026-ok", "Room-2026-okay"
ACTIONS = [("list", 60), ("open", 15), ("feed", 10), ("create", 10), ("write", 5)]


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


async def sign_in(c: httpx.AsyncClient, login: str, pw: str) -> None:
    r = (await c.post("/api/auth/login", json={"login": login, "password": pw})).json()
    v = await c.post("/api/auth/verify", json={"challenge": r["challenge"], "code": r["dev_code"]})
    v.raise_for_status()


def percentile(xs: list[float], p: float) -> float:
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(round(p / 100 * (len(xs) - 1))))] if xs else 0.0


async def run(base: str, users: int, seconds: int) -> dict:
    def client():
        return httpx.AsyncClient(base_url=base, headers={"X-EH": "1"}, timeout=60)

    async with client() as a:
        (await a.post("/api/setup", json={"name": "مدير النظام", "login": "admin@pc.tn", "phone": "+21698000000",
                                          "password": PW_ADMIN})).raise_for_status()
        await sign_in(a, "admin@pc.tn", PW_ADMIN)
        r = await a.post("/api/store/install", json={"keys": ["opscentres"]}, timeout=600)
        r.raise_for_status()
        await a.post("/api/admin/reveal", json={})
        govs = (await a.get("/api/m/base.governorate?limit=50")).json()["records"]
        accounts = []
        for i in range(users):
            g = govs[i] if i < len(govs) else None
            login = f"room{i:03d}@pc.tn"
            (await a.post("/api/users", json={"name": f"غرفة {i} [SIM]", "login": login, "password": PW_ROOM,
                                              "apps": ["opscentres"], "room": g["code"] if g else "central"})).raise_for_status()
            accounts.append((login, g))
        start_seq = (await a.get("/api/sync/feed?since=0&limit=1")).json()["next"]

    times: dict[str, list[float]] = {k: [] for k, _ in ACTIONS}
    errors: dict[str, list[str]] = {k: [] for k, _ in ACTIONS}
    created: list[int] = []
    names, weights = zip(*ACTIONS)

    async def user(login, gov):
        rnd = random.Random(login)
        async with client() as c:
            await sign_in(c, login, PW_ROOM)
            seen: list[int] = []
            cursor = start_seq
            lat, lon = (36.80, 10.18)
            if gov and gov.get("code"):
                lat, lon = 36.80 + rnd.uniform(-0.05, 0.05), 10.18 + rnd.uniform(-0.05, 0.05)
            end = time.monotonic() + seconds
            while time.monotonic() < end:
                act = rnd.choices(names, weights)[0]
                if act in ("open", "write") and not seen:
                    act = "create"
                t0 = time.perf_counter()
                try:
                    if act == "list":
                        r = await c.get("/api/m/opscentres.incident?limit=80")
                        seen = [x["id"] for x in r.json()["records"]][:40] if r.status_code == 200 else seen
                    elif act == "open":
                        r = await c.get(f"/api/m/opscentres.incident/{rnd.choice(seen)}")
                    elif act == "feed":
                        r = await c.get(f"/api/sync/feed?since={cursor}&limit=500")
                        if r.status_code == 200:
                            cursor = r.json()["next"]
                    elif act == "create":
                        r = await c.post("/api/m/opscentres.incident", json={
                            "name": f"حادث تجريبي {rnd.randint(1, 10**6)} [SIM]", "category": "fire",
                            "classification": "forest_fire", "severity": rnd.randint(1, 4), "lat": lat, "lon": lon})
                        if r.status_code == 200:
                            created.append(r.json()["id"])
                            seen.append(r.json()["id"])
                    else:
                        r = await c.put(f"/api/m/opscentres.incident/{rnd.choice(seen)}",
                                        json={"name": f"حادث تجريبي محيَّن {rnd.randint(1, 10**6)} [SIM]"})
                    ok = r.status_code == 200 or (act == "write" and r.status_code in (403, 409))  # another room's, or closed
                    if not ok:
                        errors[act].append(f"{r.status_code} {r.text[:120]}")
                except httpx.HTTPError as e:
                    errors[act].append(type(e).__name__)
                times[act].append(time.perf_counter() - t0)

    t0 = time.monotonic()
    await asyncio.gather(*(user(login, g) for login, g in accounts))
    elapsed = time.monotonic() - t0

    async with client() as a:
        await sign_in(a, "admin@pc.tn", PW_ADMIN)
        chain = (await a.get("/api/audit/verify", timeout=600)).json()
        missing = 0
        for i in range(0, len(created), 200):
            ids = created[i:i + 200]
            for rid in ids:
                if (await a.get(f"/api/m/opscentres.incident/{rid}")).status_code != 200:
                    missing += 1
    total = sum(len(v) for v in times.values())
    return {"users": users, "seconds": round(elapsed, 1), "requests": total, "rps": round(total / elapsed, 1),
            "errors": sum(len(v) for v in errors.values()), "created": len(created), "missing": missing,
            "chain_ok": chain.get("ok"), "audit_lines": chain.get("lines"),
            "actions": {k: {"n": len(v), "errors": len(errors[k]), "p50_ms": round(statistics.median(v) * 1000) if v else 0,
                            "p95_ms": round(percentile(v, 95) * 1000), "p99_ms": round(percentile(v, 99) * 1000),
                            "first_error": errors[k][0] if errors[k] else None} for k, v in times.items()}}


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("--users", type=int, default=50)
    ap.add_argument("--seconds", type=int, default=120)
    ap.add_argument("--workers", type=int, default=1)
    ap.add_argument("--json", help="write the result here too")
    a = ap.parse_args()
    os.environ.setdefault("EH_TEST_PG", "")
    from tests.test_platform import World
    w = World("pg" if os.environ.get("EH_TEST_PG") else "sqlite")
    port = free_port()
    env = {**os.environ, "EH_HOME": str(w.home), "EH_STORE": str(w.dev / "store"), "EH_STORE_PUBKEY": str(w.dev / "keys" / "store.pub"),
           "EH_DEV": "1", "EH_CRON": "0", "EH_AUTH_TOTP_REQUIRED": "off"}  # the rooms sign in with the code [SIM]
    if w.db_url:
        env["EH_DATABASE_URL"] = w.db_url
    srv = subprocess.Popen([sys.executable, "-m", "uvicorn", "ehimaya.server:app", "--port", str(port), "--workers", str(a.workers),
                            "--log-level", "warning"], cwd=ROOT, env=env)
    try:
        for _ in range(120):
            try:
                if httpx.get(f"http://127.0.0.1:{port}/api/session", timeout=2).status_code == 200:
                    break
            except httpx.HTTPError:
                time.sleep(0.5)
        res = asyncio.run(run(f"http://127.0.0.1:{port}", a.users, a.seconds))
        res.update(database="postgresql" if w.db_url else "sqlite", workers=a.workers)
        out = json.dumps(res, ensure_ascii=False, indent=1)
        print(out)
        if a.json:
            Path(a.json).write_text(out, encoding="utf-8")
    finally:
        srv.terminate()
        srv.wait(30)
        w.close()


if __name__ == "__main__":
    main()
