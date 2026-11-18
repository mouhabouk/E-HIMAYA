import asyncio
import os
from logging.config import fileConfig

from alembic import context
from sqlalchemy import pool, text
from sqlalchemy.engine import Connection
from sqlalchemy.ext.asyncio import async_engine_from_config

from app.core.config import get_settings
from app.core.db import Base
from app.core.db_roles import apply_runtime_grants
from app.modules import models  # noqa: F401  (registers all tables on Base.metadata)
from app.modules.audit import journal
from app.modules.closed import rules as closed_rules

config = context.config
if config.config_file_name is not None:
    fileConfig(config.config_file_name)
# Migrations run as the owner of the database (MIGRATION_DATABASE_URL); the API itself connects with the runtime
# role (DATABASE_URL), which owns nothing. Single-role development setups leave MIGRATION_DATABASE_URL unset.
MIGRATION_URL = os.environ.get("MIGRATION_DATABASE_URL") or get_settings().database_url
# Runtime role granted DML on the migrated schemas after every upgrade (app/core/db_roles.py). Empty = no grants.
RUNTIME_ROLE = os.environ.get("DB_RUNTIME_ROLE", "").strip()
config.set_main_option("sqlalchemy.url", MIGRATION_URL.replace("%", "%%"))
target_metadata = Base.metadata

SCHEMAS = ("geo", "identity", "reports", "ops", "audit")


def include_name(name: str | None, type_: str, parent_names: dict[str, str | None]) -> bool:
    if type_ == "schema":
        return name in SCHEMAS
    return True


_TABLES = (
    "SELECT n.nspname || '.' || c.relname AS name, n.nspname AS schema, "
    "EXISTS (SELECT 1 FROM pg_trigger t WHERE t.tgrelid = c.oid AND t.tgname = 'zz_journal') AS journaled "
    "FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
    "WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition "
    "AND n.nspname NOT IN ('public', 'information_schema', 'tiger', 'topology', 'pg_catalog', 'pg_toast') "
    "AND n.nspname NOT LIKE 'pg\\_%'"
)


def apply_platform_rules(connection: Connection) -> tuple[list[str], list[str]]:
    """The rules every table follows without anyone asking (Yamen 2026-11-18, «the sync principle applies
    automatically in the system»): after every upgrade, a table the change journal does not follow yet gets its trigger
    (unless journal.EXCLUDED names it: then the data sync reads it too, app/modules/sync/domain.py), and the tables of
    app/modules/closed/rules.py get the closed-record lock. Idempotent; skipped below the revisions that bring them."""
    has = connection.execute(
        text(
            "SELECT to_regprocedure('audit.journal_attach(regclass, boolean)') IS NOT NULL, "
            "to_regprocedure('ehimaya.closed_guard()') IS NOT NULL"
        )
    ).one()
    attached: list[str] = []
    locked: list[str] = []
    if has[0]:
        for row in connection.execute(text(_TABLES)).all():
            if row.journaled or row.name in journal.EXCLUDED:
                continue
            connection.execute(
                text("SELECT audit.journal_attach(CAST(:t AS regclass), :p)"),
                {"t": row.name, "p": row.schema in journal.PERSONAL_SCHEMAS},
            )
            attached.append(row.name)
    if has[1]:
        present = {
            r[0]
            for r in connection.execute(
                text("SELECT t FROM unnest(CAST(:ts AS text[])) AS t WHERE to_regclass(t) IS NOT NULL"),
                {"ts": [*closed_rules.CLOSED, *closed_rules.CHILDREN]},
            )
        }
        for table, (column, values) in closed_rules.CLOSED.items():
            if table not in present:
                continue
            connection.execute(text(f"DROP TRIGGER IF EXISTS zz_closed ON {table}"))
            connection.execute(
                text(
                    f"CREATE TRIGGER zz_closed BEFORE UPDATE OR DELETE ON {table} FOR EACH ROW "
                    f"EXECUTE FUNCTION ehimaya.closed_guard('{column}', '{','.join(values)}')"
                )
            )
            locked.append(table)
        for table, (parent, fk, kind) in closed_rules.CHILDREN.items():
            if table not in present or parent not in present:
                continue
            column, values = closed_rules.CLOSED[parent]
            connection.execute(text(f"DROP TRIGGER IF EXISTS zz_closed_parent ON {table}"))
            connection.execute(
                text(
                    f"CREATE TRIGGER zz_closed_parent BEFORE INSERT OR UPDATE OR DELETE ON {table} FOR EACH ROW "
                    f"EXECUTE FUNCTION ehimaya.closed_child_guard('{parent}', '{fk}', '{kind}', '{column}', "
                    f"'{','.join(values)}')"
                )
            )
            locked.append(table)
    return attached, locked


def do_run_migrations(connection: Connection) -> None:
    context.configure(
        connection=connection,
        target_metadata=target_metadata,
        include_schemas=True,
        include_name=include_name,
        version_table_schema="public",
        transaction_per_migration=True,
    )
    with context.begin_transaction():
        context.run_migrations()
    attached, locked = apply_platform_rules(connection)
    connection.commit()
    print(
        f"change journal attached to: {', '.join(attached) or 'none new'}; closed-record lock on {len(locked)} tables"
    )
    if RUNTIME_ROLE:
        schemas = apply_runtime_grants(connection, RUNTIME_ROLE)
        connection.commit()
        print(f"runtime grants for {RUNTIME_ROLE}: {', '.join(schemas) or 'role absent, skipped'}")


async def run_async_migrations() -> None:
    connectable = async_engine_from_config(
        config.get_section(config.config_ini_section, {}), prefix="sqlalchemy.", poolclass=pool.NullPool
    )
    async with connectable.connect() as connection:
        await connection.run_sync(do_run_migrations)
    await connectable.dispose()


if context.is_offline_mode():
    context.configure(
        url=config.get_main_option("sqlalchemy.url"),
        target_metadata=target_metadata,
        literal_binds=True,
        include_schemas=True,
    )
    with context.begin_transaction():
        context.run_migrations()
else:
    asyncio.run(run_async_migrations())
