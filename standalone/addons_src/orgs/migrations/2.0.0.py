"""From orgs 1.0.0 to 2.0.0: the institutions of the first version stay, active (they were known), with their name,
governorate and capacity; their kind becomes an activity (hospital: health, school: education, factory: industrial,
hotel: tourism), their phone the contact phone (when it is a Tunisian number); their identifier is left to be given;
nothing declared yet (no safety file, plan or evacuation point). The classification comes from hooks.py."""

import re

import sqlalchemy as sa

KIND = {"hospital": "health", "school": "education", "factory": "industrial", "hotel": "tourism"}


def _phone(v):
    v = re.sub(r"[\s.-]", "", v or "")
    if re.fullmatch(r"\d{8}", v):
        v = "+216" + v
    return v if re.fullmatch(r"\+216\d{8}", v) else None


def migrate(conn):
    cols = {c["name"] for c in sa.inspect(conn).get_columns("orgs_org")}
    o = sa.table("orgs_org", *(sa.column(c) for c in ("id", "kind", "status", "contact_phone", "receives_public", "safety_file", "safety_plan",
                                                         "evacuation_points", "certificate_state", "identifier_type", "review_reason")),
                 *([sa.column("phone")] if "phone" in cols else []))
    for r in conn.execute(sa.select(o)).fetchall():
        m = r._mapping
        conn.execute(sa.update(o).where(o.c.id == m["id"]).values(
            kind=KIND.get(m["kind"], m["kind"] or "other"), status="active", contact_phone=_phone(m.get("phone")), receives_public="no",
            safety_file="no", safety_plan="no", evacuation_points=0, certificate_state="none", identifier_type="mf",
            review_reason="من الإصدار الأول: المعرّف ينقص"))
