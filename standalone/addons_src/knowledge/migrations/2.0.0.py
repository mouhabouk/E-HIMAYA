"""From knowledge 1.0.0 to 2.0.0: each lesson of the first version becomes a published entry of the national memory
(its title, its summary as the lessons, the kind «other», read by every room), with its version 1 and its readers'
copy; the lessons' table is then archived (renamed ``_archived_knowledge_lesson_<date>``, never dropped). The articles
stay in the library, read by every room."""

import datetime as dt

import sqlalchemy as sa


def migrate(conn):
    insp = sa.inspect(conn)
    now = dt.datetime.now(dt.timezone.utc).replace(tzinfo=None, microsecond=0)
    a = sa.table("knowledge_article", sa.column("audience"), sa.column("active"))
    conn.execute(sa.update(a).values(audience="all", active="yes"))
    if "knowledge_lesson" not in insp.get_table_names():
        return
    lesson = sa.table("knowledge_lesson", sa.column("id"), sa.column("title"), sa.column("incident_kind"), sa.column("summary"),
                      sa.column("create_date"))
    entry = sa.table("knowledge_entry", *(sa.column(c) for c in (
        "id", "title", "event_type", "started_at", "lessons", "summary", "access", "status", "version", "published_version", "published_at",
        "author", "author_uid", "editor", "editor_uid", "create_date", "write_date")))
    version = sa.table("knowledge_entry_version", *(sa.column(c) for c in ("entry_id", "version", "status", "change", "note", "by",
                                                                            "create_date", "write_date")))
    memory = sa.table("knowledge_memory", *(sa.column(c) for c in ("entry_id", "version", "title", "event_type", "started_at", "summary",
                                                                    "lessons", "access", "published_at", "create_date", "write_date")))
    for r in conn.execute(sa.select(lesson).order_by(lesson.c.id)).fetchall():
        at = r.create_date or now
        summary = "درس من الإصدار الأول" + (f" (صنف الحادث: {r.incident_kind})" if r.incident_kind else "")
        eid = conn.execute(sa.insert(entry).values(
            title=r.title, event_type="other", started_at=at, lessons=r.summary or r.title, summary=summary, access="all", status="published",
            version=1, published_version=1, published_at=at, author="الإصدار الأول", author_uid=0, editor="الإصدار الأول", editor_uid=0,
            create_date=now, write_date=now))
        eid = conn.execute(sa.select(sa.func.max(entry.c.id))).scalar()
        conn.execute(sa.insert(version).values(entry_id=eid, version=1, status="published", change="published", note="من الإصدار الأول",
                                               by="المنظومة", create_date=now, write_date=now))
        conn.execute(sa.insert(memory).values(entry_id=eid, version=1, title=r.title, event_type="other", started_at=at, summary=summary,
                                              lessons=r.summary or r.title, access="all", published_at=at, create_date=now, write_date=now))
    conn.execute(sa.text(f'ALTER TABLE knowledge_lesson RENAME TO "_archived_knowledge_lesson_{now:%Y%m%d%H%M%S}"'))
