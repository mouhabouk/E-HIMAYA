"""From reports 1.0.0 to 2.0.0: the existing records are carried over, nothing is dropped.

* state (new, dispatched, on_scene, closed) becomes status (received, in_progress, intervened, closed);
* kind "road" becomes "traffic_accident"; priority p1/p2/p3 becomes a priority score 90/75/50;
* reported_at becomes received_at; every report gets its random tracking code and its claim band;
* description is moved, encrypted, into text_original (then emptied: no clear copy stays); the caller's phone is
  encrypted in place, both with their blind indexes.
"""

import datetime as dt
import secrets

import sqlalchemy as sa

from ehimaya import crypto

STATE = {"new": "received", "dispatched": "in_progress", "on_scene": "intervened", "closed": "closed"}
PRIORITY = {"p1": 90, "p2": 75, "p3": 50}
DELAY = {"critical": 60, "high": 90, "normal": 120, "low": 180}


def _band(score, kind):
    if kind == "sos" or (score or 0) >= 85:
        return "critical"
    if score is None:
        return "normal"
    return "high" if score >= 70 else "normal" if score >= 40 else "low"


def migrate(conn):
    t = sa.table("reports_report", *[sa.column(c) for c in (
        "id", "state", "status", "kind", "priority", "priority_score", "reported_at", "received_at", "create_date",
        "tracking_code", "description", "text_original", "text_original__bi", "caller_phone", "caller_phone__bi",
        "sla_band", "sla_due_at", "escalation_state", "geo_state", "governorate_id", "claimed_room", "claimed_room_name",
        "lat", "lon")])
    g = sa.table("base_governorate", sa.column("id"), sa.column("code"), sa.column("name"))
    govs = {r.id: (r.code, r.name) for r in conn.execute(sa.select(g.c.id, g.c.code, g.c.name))}
    used = set()
    for r in conn.execute(sa.select(t)).fetchall():
        received = r.received_at or r.reported_at or r.create_date or dt.datetime.now(dt.timezone.utc).replace(tzinfo=None)
        if isinstance(received, str):  # SQLite returns the untyped column as text
            received = dt.datetime.fromisoformat(received)
        score = r.priority_score if r.priority_score is not None else PRIORITY.get(r.priority)
        kind = "traffic_accident" if r.kind == "road" else r.kind
        band = _band(score, kind)
        code, name = govs.get(r.governorate_id, (None, None))
        while True:
            digits = "".join(ch for ch in str(code or 0) if ch.isdigit()) or "0"
            tc = f"EH-{received.year % 100:02d}-{int(digits):02d}-{secrets.randbelow(10**7):07d}"
            if tc not in used:
                used.add(tc)
                break
        vals = {"status": r.status or STATE.get(r.state, "received"), "kind": kind, "priority_score": score,
                "received_at": received, "tracking_code": r.tracking_code or tc, "sla_band": band,
                "sla_due_at": received + dt.timedelta(seconds=DELAY[band]), "escalation_state": "none",
                "geo_state": "trusted" if r.governorate_id else "pending"}
        if vals["status"] != "received" and r.governorate_id:
            vals.update(claimed_room=code, claimed_room_name=f"الغرفة الجهوية {name}")
        if r.description and not r.text_original:
            vals["text_original"] = crypto.seal(r.description, "reports.report.text_original")
            vals["text_original__bi"] = crypto.tokens(r.description, "reports.report.text_original")
            vals["description"] = None
        if r.caller_phone and not str(r.caller_phone).startswith(crypto.PREFIX):
            vals["caller_phone"] = crypto.seal(r.caller_phone, "reports.report.caller_phone")
            vals["caller_phone__bi"] = crypto.tokens(r.caller_phone, "reports.report.caller_phone")
        conn.execute(sa.update(t).where(t.c.id == r.id).values(**vals))
