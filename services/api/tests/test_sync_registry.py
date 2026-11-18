"""Every idea joins the data sync (Yamen 2026-11-18, standing rule: «one piece of information is the same on the
dashboard and in every app»; «the sync principle applies automatically in the system»).

Opt-out, not opt-in: every table of the database is followed by the change journal (migrations/env.py attaches it
after every upgrade), and every change of the journal reaches the feed of every surface, under its name in
``JOURNAL_KINDS`` or as «schema.table». Only ``NOT_SYNCED`` (with its reason) and the personal schemas stay out. Each
surface reloads the kinds it shows, and the dashboard and the staff app reload everything on screen for a kind they do
not know yet, so a new idea is synced the day it ships."""

import re
from collections.abc import Callable
from datetime import UTC, datetime
from pathlib import Path

import httpx
from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.modules.audit import journal
from app.modules.sync import domain

Staff = Callable[..., dict[str, str]]
ROOT = Path(__file__).resolve().parents[3]
DASHBOARD = ROOT / "apps/dashboard/src/lib/sync.ts"
STAFF_APP = ROOT / "apps/mobile/lib/staff/staff_sync.dart"
CITIZEN_APP = ROOT / "apps/mobile/lib/features/admin/data_sync.dart"
PORTAL = ROOT / "apps/portal/src/components/SyncFollower.tsx"


async def _journaled(session: AsyncSession) -> set[str]:
    rows = await session.execute(
        text(
            "SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = 'zz_journal')"
        )
    )
    return {r[0] for r in rows}


async def test_every_table_is_synced_unless_left_out_with_a_reason(session: AsyncSession) -> None:
    journaled = await _journaled(session)
    named = {f"{s}.{t}" for s, t in domain.JOURNAL_KINDS}
    # What is named or left out exists, is followed by the journal, and is one or the other.
    assert sorted(named - journaled) == [], "JOURNAL_KINDS names a table the change journal does not follow"
    assert sorted(set(domain.NOT_SYNCED) - journaled) == [], "NOT_SYNCED names a table that is gone"
    assert not named & set(domain.NOT_SYNCED)
    assert all(reason.strip() for reason in domain.NOT_SYNCED.values())
    assert domain.PERSONAL_SCHEMAS == journal.PERSONAL_SCHEMAS
    # Every other table reaches the feed: by its name, or as «schema.table».
    for name in journaled:
        schema, table = name.split(".", 1)
        kind = domain.kind_of(schema, table)
        if name in domain.NOT_SYNCED or (schema in domain.PERSONAL_SCHEMAS and name not in named):
            assert kind is None, name
        else:
            assert kind is not None and domain.known_kind(kind), name
            assert domain.tables_of(kind), name
    # A part of a card names it by a column that exists.
    for (schema, table), column in domain.PARENT.items():
        assert (schema, table) in domain.JOURNAL_KINDS
        found = await session.scalar(
            text(
                "SELECT count(*) FROM information_schema.columns "
                "WHERE table_schema = :s AND table_name = :t AND column_name = :c"
            ),
            {"s": schema, "t": table, "c": column},
        )
        assert found == 1, f"{schema}.{table}.{column}"


def test_a_table_added_tomorrow_is_synced_by_itself() -> None:
    assert domain.kind_of("programme", "tomorrow") == "programme.tomorrow"
    assert domain.known_kind("programme.tomorrow") and domain.tables_of("programme.tomorrow") == [
        ("programme", "tomorrow")
    ]
    # Left out: the reasoned list, the personal schemas, and names that are not tables.
    assert domain.kind_of("ops", "incident") is None and not domain.known_kind("ops.incident")
    assert domain.kind_of("identity", "new_table") is None and not domain.known_kind("identity.new_table")
    assert domain.kind_of("access", "feature_rule") == "features"
    assert not domain.known_kind("x; drop") and not domain.known_kind("programme.point")
    now = datetime.now(UTC)
    item = domain.journal_item(1, "programme", "tomorrow", "U", {"id": "s1"}, ["staff"], {}, None, 32, now, "ع")
    assert item is not None and (item.kind, item.id) == ("programme.tomorrow", "s1")
    # The preventive-presence example (Yamen 2026-11-18): a point of a programme updated from 2 to 3 agents.
    point = domain.journal_item(
        2, "programme", "point", "U", {"id": "p1"}, ["staff_count"], {"programme_id": "g"}, None, 32, now, "ع"
    )
    assert point is not None and (point.kind, point.fields) == ("programme_point", ["staff_count"])


def _quoted(path: Path) -> set[str]:
    return set(re.findall(r"""['"]([a-z][a-z0-9_.]*)['"]""", path.read_text(encoding="utf-8")))


def test_every_surface_follows_the_kinds_it_shows() -> None:
    # The dashboard and the centre screen name every kind of the server, and reload everything for one they do not.
    source = DASHBOARD.read_text(encoding="utf-8")
    stale = source[source.index("const STALE") : source.index("export const SYNC_KINDS")]
    dashboard = set(re.findall(r"^  ([a-z_]+): \[", stale, re.M))
    assert sorted(set(domain.KINDS) - dashboard) == [], "apps/dashboard/src/lib/sync.ts STALE misses kinds"
    assert sorted(dashboard - set(domain.KINDS)) == [], "apps/dashboard/src/lib/sync.ts STALE names unknown kinds"
    assert 'refetchType: "active"' in source
    # The staff app names known kinds only, and reloads everything for the others.
    staff = STAFF_APP.read_text(encoding="utf-8")
    block = staff[staff.index("const staffSyncKinds") : staff.index("class StaffSyncFollower")]
    staff_kinds = set(re.findall(r"'([a-z_.]+)'", block))
    assert staff_kinds <= set(domain.KINDS), sorted(staff_kinds - set(domain.KINDS))
    assert "!staffSyncKinds.contains(k)" in staff
    # The public apps follow public kinds and the cards of the reader's institutions, and nothing else reaches them.
    public = domain.PUBLIC_KINDS | domain.MEMBER_KINDS
    portal = set(re.findall(r'"([a-z_]+)"', PORTAL.read_text(encoding="utf-8").split("PORTAL_SYNC_KINDS = [")[1]))
    portal = {k for k in portal if k in domain.KINDS}
    assert portal and portal <= public
    citizen = CITIZEN_APP.read_text(encoding="utf-8")
    assert {k for k in _quoted(CITIZEN_APP) if k in domain.KINDS} <= public
    for kind in ("guide", "tips", "org", "layer_feature"):
        assert f"'{kind}'" in citizen, kind


async def test_a_change_reaches_the_feed_of_every_surface(client: httpx.AsyncClient, staff: Staff) -> None:
    """A reference item renamed by the central room reaches the feed as «reference», with the field it touched."""
    room = staff(["operator"], gouvernorat=None)
    r = await client.get("/api/v1/staff/sync/changes", headers=room)
    assert r.status_code == 200, r.text
    cursor = r.json()["cursor"]
    async with get_system_sessionmaker()() as s:
        ident = await s.scalar(text("SELECT id FROM ref.item ORDER BY id LIMIT 1"))
        await s.execute(text("UPDATE ref.item SET updated_at = now() WHERE id = :id"), {"id": ident})
        await s.commit()
    r = await client.get("/api/v1/staff/sync/changes", headers=room, params={"since": cursor})
    assert r.status_code == 200, r.text
    mine = [i for i in r.json()["items"] if i["kind"] == "reference" and i["id"] == str(ident)]
    assert mine and mine[0]["op"] == "U"
    r = await client.get("/api/v1/staff/sync/history", headers=room, params={"kind": "reference", "id": str(ident)})
    assert r.status_code == 200 and r.json()[0]["action"] == "ref.item"
    # A derived kind is a known kind of the history window; a table left out is not.
    r = await client.get("/api/v1/staff/sync/history", headers=room, params={"kind": "ops.incident", "id": "1"})
    assert r.status_code == 422
