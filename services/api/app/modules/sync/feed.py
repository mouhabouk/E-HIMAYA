"""What changed since a cursor, read from the traceability the platform already keeps (``audit.change`` for the tables
the change journal follows, ``audit.log`` for the places of the map layers). Both are read through the system scope:
the API filters by gouvernorat itself (``domain.visible``), and an item names what changed, never its content; the
screens reload it through their own endpoints and checks."""

from datetime import UTC, datetime, timedelta
from typing import Any

from sqlalchemy import and_, func, not_, or_, select, tuple_
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.modules.audit.models import AuditLog, Change
from app.modules.sync import domain

_ACTIONS = list(domain.LOG_ACTIONS)


def synced() -> Any:
    """Every table of the change journal but those left out with their reason (domain.NOT_SYNCED): opt-out."""
    table = tuple_(Change.schema_name, Change.table_name)
    personal = and_(Change.schema_name.in_(domain.PERSONAL_SCHEMAS), not_(table.in_(domain.NAMED_PERSONAL)))
    return and_(not_(table.in_(domain.SKIPPED_TABLES)), not_(personal))


async def head(session: AsyncSession) -> tuple[int, int]:
    """The cursor of «now»: the newest settled journal row and the newest action."""
    settled = datetime.now(UTC) - timedelta(seconds=domain.SETTLE_S)
    async with as_system(session):
        journal = await session.scalar(select(func.max(Change.id)).where(Change.at <= settled))
        log = await session.scalar(select(func.max(AuditLog.seq)))
    return int(journal or 0), int(log or 0)


async def since(
    session: AsyncSession, cursor: tuple[int, int], limit: int = domain.MAX_ITEMS
) -> tuple[list[domain.Item], tuple[int, int]]:
    """The items after ``cursor`` and the next cursor. The journal part of the cursor stays ``SETTLE_S`` behind the
    newest row (a transaction committed late is read next time; an item read twice changes nothing)."""
    journal_from, log_from = cursor
    async with as_system(session):
        changes = (
            await session.execute(
                select(
                    Change.id,
                    Change.schema_name,
                    Change.table_name,
                    Change.op,
                    Change.row_key,
                    Change.columns,
                    Change.new_values,
                    Change.old_values,
                    Change.gouvernorat_code,
                    Change.at,
                    Change.actor_name,
                )
                .where(Change.id > journal_from, synced())
                .order_by(Change.id)
                .limit(limit)
            )
        ).all()
        actions = (
            await session.execute(
                select(AuditLog.seq, AuditLog.action, AuditLog.target, AuditLog.details, AuditLog.at)
                .where(AuditLog.seq > log_from, AuditLog.action.in_(_ACTIONS))
                .order_by(AuditLog.seq)
                .limit(limit)
            )
        ).all()
    items: list[domain.Item] = []
    for c in changes:
        item = domain.journal_item(
            c.id,
            c.schema_name,
            c.table_name,
            c.op,
            c.row_key,
            c.columns,
            c.new_values,
            c.old_values,
            c.gouvernorat_code,
            c.at,
            c.actor_name,
        )
        if item is not None:
            items.append(item)
    for a in actions:
        item = domain.log_item(a.seq, a.action, a.target, a.details, a.at)
        if item is not None:
            items.append(item)
    settled = datetime.now(UTC) - timedelta(seconds=domain.SETTLE_S)
    if len(changes) >= limit:
        journal_next = changes[-1].id
    else:
        old = [c.id for c in changes if c.at <= settled]
        journal_next = max([journal_from, *old])
    log_next = actions[-1].seq if actions else log_from
    items.sort(key=lambda i: i.at)
    return items, (journal_next, log_next)


async def history(session: AsyncSession, kind: str, ident: str, limit: int = 30) -> list[dict[str, Any]]:
    """Who updated one card and when, newest first: the action log for a place of a layer, the change journal for the
    other kinds. Values are not returned (the card shows the current ones)."""
    out: list[dict[str, Any]] = []
    async with as_system(session):
        if kind == "layer_feature":
            rows = (
                await session.execute(
                    select(AuditLog.at, AuditLog.action, AuditLog.details)
                    .where(
                        AuditLog.action.in_([a for a, (k, _) in domain.LOG_ACTIONS.items() if k == kind]),
                        AuditLog.details["feature"].astext == ident,
                    )
                    .order_by(AuditLog.seq.desc())
                    .limit(limit)
                )
            ).all()
            for at, action, details in rows:
                details = details or {}
                out.append(
                    {
                        "at": at,
                        "op": domain.LOG_ACTIONS[action][1],
                        "action": action,
                        "by": details.get("actor_name"),
                        "fields": sorted(str(f) for f in details.get("fields") or []),
                    }
                )
            return out
        tables = domain.tables_of(kind)
        if not tables:
            return out
        key = (
            "feature_id"
            if kind == "beach"
            else "key"
            if kind in ("layer", "survey_layer", "setting") and not _is_uuid(ident)
            else "id"
        )
        # The card itself, and its parts (an institution's equipment, a hospital's capacity...) that name it.
        matches = []
        for schema, table in tables:
            parent = domain.PARENT.get((schema, table))
            if parent is None:
                row = Change.row_key.contains({key: ident})
            else:
                row = or_(Change.new_values[parent].astext == ident, Change.old_values[parent].astext == ident)
            matches.append(and_(Change.schema_name == schema, Change.table_name == table, row))
        rows = (
            await session.execute(
                select(Change.at, Change.op, Change.actor_name, Change.columns, Change.schema_name, Change.table_name)
                .where(or_(*matches))
                .order_by(Change.id.desc())
                .limit(limit)
            )
        ).all()
        for at, op, by, columns, schema, table in rows:
            out.append(
                {
                    "at": at,
                    "op": op,
                    "action": f"{schema}.{table}",
                    "by": by,
                    "fields": sorted(c for c in (columns or []) if c not in ("updated_at", "version")),
                }
            )
    return out


def _is_uuid(text: str) -> bool:
    return len(text) == 36 and text.count("-") == 4
