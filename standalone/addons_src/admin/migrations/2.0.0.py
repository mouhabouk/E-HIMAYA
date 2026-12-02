"""From admin 1.0.0 to 2.0.0: the announcements of the first version stay, published (they were shown), to everyone
(their free «audience» text is kept at the head of the text when it said something), without acknowledgement."""

import sqlalchemy as sa


def migrate(conn):
    cols = {c["name"] for c in sa.inspect(conn).get_columns("admin_notice")}
    t = sa.table("admin_notice", *(sa.column(c) for c in ("id", "body", "status", "acks", "ack_required")),
                 *(sa.column("audience"),) if "audience" in cols else ())
    for r in conn.execute(sa.select(t)).fetchall():
        m = r._mapping
        old = (m.get("audience") or "").strip()
        body = m["body"] or "—"
        if old and old not in ("all", "الجميع"):
            body = f"إلى: {old}\n{body}"
        conn.execute(sa.update(t).where(t.c.id == m["id"]).values(audience="all", body=body, status="published", acks=0, ack_required="no"))
