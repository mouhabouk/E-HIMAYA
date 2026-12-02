"""From settings 1.0.0 to 2.0.0: the free parameters of the first version (text values) stay, as thresholds that no
system applies (the session and the access code lengths are fixed in the platform's kernel): their number from their
text, their bounds around it, their history opened with «from the first version». The catalogue of the systems'
thresholds is built by hooks.py."""

import datetime as dt

import sqlalchemy as sa


def migrate(conn):
    t = sa.table("settings_parameter", *(sa.column(c) for c in ("id", "key", "value", "label", "system", "unit", "number", "default", "low",
                                                                 "high", "applies", "help")))
    h = sa.table("settings_change", *(sa.column(c) for c in ("parameter_id", "kind", "before", "after", "reason", "by", "at", "create_date",
                                                              "write_date")))
    now = dt.datetime.utcnow().replace(microsecond=0)
    for r in conn.execute(sa.select(t).where(t.c.number.is_(None))).fetchall():
        try:
            n = int(str(r.value).strip())
        except (TypeError, ValueError):
            n = 0
        conn.execute(sa.update(t).where(t.c.id == r.id).values(label=r.help or r.key, system="platform", unit="count", number=n, default=n,
                                                               low=0, high=max(10 * n, 1), applies="no"))
        conn.execute(sa.insert(h).values(parameter_id=r.id, kind="legacy", before=None, after=n, reason="من الإصدار الأول؛ لا تطبقه منظومة",
                                         by="الإصدار الأول", at=now, create_date=now, write_date=now))
