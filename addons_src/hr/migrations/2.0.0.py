"""From hr 1.0.0 to 2.0.0: the agents are carried over, nothing is dropped.

* the name and the phone are encrypted in place, with their blind indexes (whole-word search);
* the governorate of each agent comes from its unit; the category is intervention; everyone is present today
  until the hourly job reads the absences;
* an empty matricule gets a temporary one (``M-<id>``), and a matricule given twice keeps its first holder, the
  others get ``<matricule>-<id>``, so that the rule «never given twice» holds from now on.
"""

import sqlalchemy as sa

from ehimaya import crypto


def migrate(conn):
    t = sa.table("hr_agent", *[sa.column(c) for c in (
        "id", "name", "name__bi", "phone", "phone__bi", "matricule", "unit_id", "governorate_id", "category", "today")])
    u = sa.table("base_unit", sa.column("id"), sa.column("governorate_id"))
    gov = {r.id: r.governorate_id for r in conn.execute(sa.select(u.c.id, u.c.governorate_id))}
    seen = set()
    for r in conn.execute(sa.select(t).order_by(t.c.id)).fetchall():
        mat = (r.matricule or "").strip() or f"M-{r.id}"
        if mat in seen:
            mat = f"{mat}-{r.id}"
        seen.add(mat)
        vals = {"matricule": mat, "governorate_id": r.governorate_id or gov.get(r.unit_id),
                "category": r.category or "intervention", "today": r.today or "present"}
        for f in ("name", "phone"):
            v = getattr(r, f)
            if v and not str(v).startswith(crypto.PREFIX):
                vals[f] = crypto.seal(v, f"hr.agent.{f}")
                vals[f"{f}__bi"] = crypto.tokens(v, f"hr.agent.{f}")
        conn.execute(sa.update(t).where(t.c.id == r.id).values(**vals))
