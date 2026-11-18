"""A closed record is closed for every surface (Yamen 2026-11-18; app/modules/closed/rules.py): the database refuses
any change to a closed programme, axis, exercise or dispatch and to what belongs to it, whatever the endpoint; the
transaction that closes it, the system scope and the owner's own connection go through."""

import os
import secrets
import uuid
from collections.abc import AsyncIterator
from datetime import date

import pytest
from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncConnection, create_async_engine
from sqlalchemy.pool import NullPool

from app.core.config import get_settings
from app.modules.closed import rules


@pytest.fixture
async def owner() -> AsyncIterator[AsyncConnection]:
    url = os.environ.get("MIGRATION_DATABASE_URL") or get_settings().database_url
    engine = create_async_engine(url, poolclass=NullPool)
    async with engine.connect() as conn:
        yield conn
    await engine.dispose()


async def test_every_closable_table_is_locked_or_left_open_with_a_reason(owner: AsyncConnection) -> None:
    rows = await owner.execute(
        text(
            "SELECT DISTINCT n.nspname || '.' || c.relname AS name, pg_get_constraintdef(k.oid) AS body "
            "FROM pg_constraint k JOIN pg_class c ON c.oid = k.conrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE k.contype = 'c'"
        )
    )
    closable = {
        r.name
        for r in rows
        if any(f"'{w}'" in r.body for w in rules.CLOSED_WORDS) and ("status" in r.body or "state" in r.body)
    }
    missing = sorted(closable - set(rules.CLOSED) - set(rules.LOCKED_ELSEWHERE) - set(rules.OPEN_ON_PURPOSE))
    assert missing == [], f"tables with a closed state: lock them in closed/rules.py or say why not: {missing}"
    assert not set(rules.CLOSED) & set(rules.OPEN_ON_PURPOSE)
    assert not set(rules.LOCKED_ELSEWHERE) & (set(rules.CLOSED) | set(rules.OPEN_ON_PURPOSE))
    assert all(reason.strip() for reason in rules.OPEN_ON_PURPOSE.values())
    for parent, _, _ in rules.CHILDREN.values():
        assert parent in rules.CLOSED
    # The triggers are in place (migrations/env.py attaches them after every upgrade).
    found = await owner.execute(
        text(
            "SELECT c.oid::regclass::text AS tab, t.tgname FROM pg_trigger t JOIN pg_class c ON c.oid = t.tgrelid "
            "WHERE t.tgname IN ('zz_closed', 'zz_closed_parent')"
        )
    )
    attached = {(r.tab, r.tgname) for r in found}
    assert {(t, "zz_closed") for t in rules.CLOSED} <= attached
    assert {(t, "zz_closed_parent") for t in rules.CHILDREN} <= attached
    own = await owner.execute(
        text(
            "SELECT c.oid::regclass::text AS tab, p.oid::regprocedure::text AS fn FROM pg_trigger t "
            "JOIN pg_class c ON c.oid = t.tgrelid JOIN pg_proc p ON p.oid = t.tgfoid WHERE NOT t.tgisinternal"
        )
    )
    functions = {(r.tab, r.fn.split("(")[0]) for r in own}
    for table, where in rules.LOCKED_ELSEWHERE.items():
        assert (table, where.split(" ")[0]) in functions, table


async def _as(conn: AsyncConnection, scope: str) -> None:
    await conn.execute(text("SELECT set_config('ehimaya.scope', :s, true)"), {"s": scope})


async def test_a_closed_programme_and_its_points_refuse_every_change(owner: AsyncConnection) -> None:
    pid, point = uuid.uuid4(), uuid.uuid4()
    code = f"CL-2026-{secrets.token_hex(3).upper()}"
    # Seeded by the owner (no scope: the lock lets it through).
    async with owner.begin():
        await owner.execute(
            text(
                "INSERT INTO programme.programme (id, code, kind, title, valid_from, valid_to, status, created_by, "
                "updated_by) VALUES (:id, :code, 'beach', '[SIM] برنامج حضور وقائي', :f, :t, 'approved', 'test', "
                "'test')"
            ),
            {"id": pid, "code": code, "f": date(2026, 6, 1), "t": date(2026, 9, 15)},
        )
        await owner.execute(
            text(
                "INSERT INTO programme.point (id, programme_id, ref, place_name, staff_count, status) "
                "VALUES (:id, :p, '1', '[SIM] شاطئ', 2, 'open')"
            ),
            {"id": point, "p": pid},
        )
    # A live programme is updated: 2 agents become 3. Then it is ended, and the same transaction still writes.
    async with owner.begin():
        await _as(owner, "national")
        await owner.execute(text("UPDATE programme.point SET staff_count = 3 WHERE id = :id"), {"id": point})
        await owner.execute(text("UPDATE programme.programme SET status = 'ended' WHERE id = :id"), {"id": pid})
        await owner.execute(text("UPDATE programme.programme SET title = title || ' ' WHERE id = :id"), {"id": pid})
        await owner.execute(text("UPDATE programme.point SET notes = 'closing' WHERE id = :id"), {"id": point})
    # Closed: nobody changes it, its points, or adds one; through any path.
    for sql, params in (
        ("UPDATE programme.programme SET title = 'x' WHERE id = :id", {"id": pid}),
        ("DELETE FROM programme.programme WHERE id = :id", {"id": pid}),
        ("UPDATE programme.point SET staff_count = 4 WHERE id = :id", {"id": point}),
        ("DELETE FROM programme.point WHERE id = :id", {"id": point}),
        (
            "INSERT INTO programme.point (id, programme_id, ref, place_name, staff_count, status) "
            "VALUES (gen_random_uuid(), :id, '2', '[SIM] شاطئ 2', 1, 'open')",
            {"id": pid},
        ),
    ):
        with pytest.raises(DBAPIError) as caught:
            async with owner.begin():
                await _as(owner, "national")
                await owner.execute(text(sql), params)
        assert getattr(caught.value.orig, "sqlstate", None) == rules.CLOSED_SQLSTATE
    count = await owner.scalar(text("SELECT staff_count FROM programme.point WHERE id = :id"), {"id": point})
    assert count == 3
    await owner.commit()
    # The system scope (lifecycle, retention) goes through.
    async with owner.begin():
        await _as(owner, "system")
        await owner.execute(text("DELETE FROM programme.point WHERE id = :id"), {"id": point})
        await owner.execute(text("DELETE FROM programme.programme WHERE id = :id"), {"id": pid})
