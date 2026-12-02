"""From alerts 1.0.0 to 2.0.0: each campaign becomes an informational notice (awareness, for everyone) of its
governorate (or of the whole country), on its channel (the radio, which the platform does not send, becomes the app);
a campaign sent stays published (its time kept, nothing sent again), a draft stays a draft. The campaigns' table is
kept aside as _archived_alerts_campaign_<stamp>."""

import datetime as dt

import sqlalchemy as sa

CHANNEL = {"sms": "رسائل قصيرة", "email": "البريد", "app": "التطبيق", "radio": "التطبيق"}


def migrate(conn):
    names = sa.inspect(conn).get_table_names()
    if "alerts_campaign" not in names:
        return
    c = sa.table("alerts_campaign", *(sa.column(x) for x in ("id", "title", "channel", "governorate_id", "sent_at", "state", "text")))
    m = sa.table("alerts_message", *(sa.column(x) for x in ("kind", "title", "body", "channels", "topic", "audience", "area", "governorate_id",
                                                             "status", "published_at", "published_by", "created_by", "updated_by", "version",
                                                             "single_reviewer", "recipients", "create_date", "write_date")))
    now = dt.datetime.utcnow().replace(microsecond=0)
    for r in conn.execute(sa.select(c).order_by(c.c.id)).fetchall():
        sent = r.state == "sent"
        conn.execute(sa.insert(m).values(kind="info", title=r.title, body=r.text or r.title, channels=CHANNEL.get(r.channel, "التطبيق"),
                                         topic="awareness", audience="all", area="governorate" if r.governorate_id else "national",
                                         governorate_id=r.governorate_id, status="published" if sent else "draft",
                                         published_at=(r.sent_at or now) if sent else None, published_by="الإصدار الأول" if sent else None,
                                         created_by="الإصدار الأول", updated_by="الإصدار الأول", version=1, single_reviewer="no", recipients=0,
                                         create_date=now, write_date=now))
    stamp = now.strftime("%Y%m%d%H%M%S")
    conn.execute(sa.text(f"ALTER TABLE alerts_campaign RENAME TO _archived_alerts_campaign_{stamp}"))
