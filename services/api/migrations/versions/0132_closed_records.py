"""A closed record is closed for every surface (Yamen 2026-11-18; app/modules/closed/rules.py).

Two trigger functions; migrations/env.py puts them on the tables of ``rules.CLOSED`` and ``rules.CHILDREN`` after every
upgrade, so a new idea only names its tables there.

* ``ehimaya.closed_guard(status column, closed values)``: refuses to change or remove a row whose status is closed;
* ``ehimaya.closed_child_guard(parent table, parent column, id type, status column, closed values)``: refuses to add,
  change or remove a row under a closed parent.

Both let through the transaction that closes the record (``ehimaya.closing``, local to the transaction), the system
scope (lifecycle, retention, erasure) and a direct connection of the owner (``ehimaya.scope`` unset). The error is
SQLSTATE ``EH409``; the API answers 409 ``closed_record``.

Revision ID: 0132_closed_records
Revises: 0131_display_screens
Create Date: 2026-11-18
"""

from collections.abc import Sequence

from migrations.sqlutil import run_script

revision: str = "0132_closed_records"
down_revision: str | None = "0131_display_screens"
branch_labels: str | Sequence[str] | None = None
depends_on: str | Sequence[str] | None = None

UPGRADE = """
CREATE FUNCTION ehimaya.closed_bypass() RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT coalesce(nullif(current_setting('ehimaya.scope', true), ''), 'none') IN ('system', 'none')
$$;

CREATE FUNCTION ehimaya.closed_closing(p_key text) RETURNS boolean LANGUAGE sql STABLE AS $$
    SELECT p_key = ANY (string_to_array(coalesce(current_setting('ehimaya.closing', true), ''), ' '))
$$;

CREATE FUNCTION ehimaya.closed_guard() RETURNS trigger LANGUAGE plpgsql AS $$
DECLARE
    closed text[] := string_to_array(TG_ARGV[1], ',');
    rec jsonb := to_jsonb(coalesce(OLD, NEW));
    key text := TG_TABLE_SCHEMA || '.' || TG_TABLE_NAME || ':' || coalesce(rec ->> 'id', '');
BEGIN
    IF ehimaya.closed_bypass() THEN
        RETURN coalesce(NEW, OLD);
    END IF;
    IF TG_OP <> 'INSERT' AND (to_jsonb(OLD) ->> TG_ARGV[0]) = ANY (closed) AND NOT ehimaya.closed_closing(key) THEN
        RAISE EXCEPTION 'record_closed' USING ERRCODE = 'EH409', DETAIL = key;
    END IF;
    IF TG_OP = 'UPDATE' AND (to_jsonb(NEW) ->> TG_ARGV[0]) = ANY (closed) THEN
        PERFORM set_config('ehimaya.closing',
                           coalesce(current_setting('ehimaya.closing', true), '') || ' ' || key, true);
    END IF;
    RETURN coalesce(NEW, OLD);
END
$$;

-- Reads the parent's status with the owner's rights (row-level security of the caller does not hide a closed parent).
CREATE FUNCTION ehimaya.closed_child_guard() RETURNS trigger LANGUAGE plpgsql SECURITY DEFINER
SET search_path = pg_catalog, public AS $$
DECLARE
    closed text[] := string_to_array(TG_ARGV[4], ',');
    parent text;
    state text;
BEGIN
    IF ehimaya.closed_bypass() THEN
        RETURN coalesce(NEW, OLD);
    END IF;
    FOR parent IN
        SELECT DISTINCT p FROM unnest(ARRAY[
            CASE WHEN TG_OP <> 'INSERT' THEN to_jsonb(OLD) ->> TG_ARGV[1] END,
            CASE WHEN TG_OP <> 'DELETE' THEN to_jsonb(NEW) ->> TG_ARGV[1] END]) AS p
        WHERE p IS NOT NULL
    LOOP
        EXECUTE format('SELECT %I::text FROM %s WHERE id = $1::%s', TG_ARGV[3], TG_ARGV[0], TG_ARGV[2])
            INTO state USING parent;
        IF state = ANY (closed) AND NOT ehimaya.closed_closing(TG_ARGV[0] || ':' || parent) THEN
            RAISE EXCEPTION 'record_closed' USING ERRCODE = 'EH409', DETAIL = TG_ARGV[0] || ':' || parent;
        END IF;
    END LOOP;
    RETURN coalesce(NEW, OLD);
END
$$;
REVOKE ALL ON FUNCTION ehimaya.closed_child_guard() FROM PUBLIC;
"""

DOWNGRADE = """
DO $$
DECLARE r record;
BEGIN
    FOR r IN SELECT tgrelid::regclass AS t, tgname FROM pg_trigger WHERE tgname IN ('zz_closed', 'zz_closed_parent')
    LOOP
        EXECUTE format('DROP TRIGGER %I ON %s', r.tgname, r.t);
    END LOOP;
END
$$;
DROP FUNCTION ehimaya.closed_child_guard();
DROP FUNCTION ehimaya.closed_guard();
DROP FUNCTION ehimaya.closed_closing(text);
DROP FUNCTION ehimaya.closed_bypass();
"""


def upgrade() -> None:
    run_script(UPGRADE)


def downgrade() -> None:
    run_script(DOWNGRADE)
