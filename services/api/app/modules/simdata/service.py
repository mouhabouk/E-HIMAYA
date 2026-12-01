"""Find, confirm or remove the [SIM] marks of the database (registry.py says which marks allow what).

Every action works on a *scope*: the systems (schemas), the tables, the gouvernorats and the record ids it may touch.
Nothing is written without ``apply=True``; a dry run answers the same plan with the counts. Writes run in the
``system`` scope (the closed-record lock lets the system scope through and the change journal records it, so every
surface sees the change at once), one savepoint per table, with an entry in the audit log. The journal returned by an
applied action lists every row it touched, so ``undo`` can put a confirmation back exactly.
"""

from dataclasses import asdict, dataclass, field
from datetime import UTC, datetime
from typing import Any, Literal

from sqlalchemy import text
from sqlalchemy.exc import DBAPIError
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.audit import service as audit
from app.modules.simdata import registry

Kind = Literal["flag", "prefix", "source"]
Policy = Literal["confirmable", "generated", "unclassified"]


@dataclass(frozen=True)
class Mark:
    """One place of the [SIM] badge: a table and the column that holds it."""

    schema: str
    table: str
    column: str
    kind: Kind

    @property
    def name(self) -> str:
        return f"{self.schema}.{self.table}"

    @property
    def key(self) -> str:
        return f"{self.name}.{self.column}"

    @property
    def policy(self) -> Policy:
        if self.kind == "prefix" or self.key in registry.CONFIRMABLE:
            return "confirmable"
        if self.kind == "source" or self.key in registry.GENERATED:
            return "generated"
        return "unclassified"

    @property
    def whole_row(self) -> bool:
        """True when the mark covers the whole row (``simulated``, a prefix, a source): only then may it be removed;
        ``thresholds_simulated`` marks some values of a real row."""
        return self.kind != "flag" or self.column == "simulated"

    @property
    def why(self) -> str:
        return registry.CONFIRMABLE.get(self.key) or registry.GENERATED.get(self.key) or ""


@dataclass
class Scope:
    systems: list[str] = field(default_factory=list)
    tables: list[str] = field(default_factory=list)
    gouvernorats: list[int] = field(default_factory=list)
    ids: list[str] = field(default_factory=list)

    def takes(self, mark: Mark) -> bool:
        if self.systems and mark.schema not in self.systems:
            return False
        return not self.tables or mark.name in self.tables or mark.key in self.tables


@dataclass
class Line:
    mark: str
    system: str
    kind: Kind
    policy: Policy
    marked: int
    selected: int
    done: int = 0
    note: str = ""


_QI = '"'


def qi(name: str) -> str:
    """A quoted SQL identifier (the names come from the catalogue, quoted all the same)."""
    return _QI + name.replace(_QI, _QI * 2) + _QI


async def discover(session: AsyncSession) -> list[Mark]:
    """Every mark present in the database: flag columns found in the catalogue, prefix and source marks of the
    registry whose table exists."""
    flags = await session.execute(
        text(
            "SELECT n.nspname AS sch, c.relname AS tbl, a.attname AS col "
            "FROM pg_attribute a JOIN pg_class c ON c.oid = a.attrelid JOIN pg_namespace n ON n.oid = c.relnamespace "
            "WHERE c.relkind IN ('r', 'p') AND NOT c.relispartition AND a.attnum > 0 AND NOT a.attisdropped "
            "AND a.atttypid = 'boolean'::regtype AND (a.attname = 'simulated' OR a.attname LIKE '%\\_simulated') "
            "AND n.nspname NOT IN ('pg_catalog', 'information_schema') AND n.nspname NOT LIKE 'pg\\_%' "
            "ORDER BY 1, 2, 3"
        )
    )
    marks = [Mark(r.sch, r.tbl, r.col, "flag") for r in flags]
    existing = set(
        await session.scalars(
            text(
                "SELECT n.nspname || '.' || c.relname FROM pg_class c JOIN pg_namespace n ON n.oid = c.relnamespace "
                "WHERE c.relkind IN ('r', 'p')"
            )
        )
    )
    for name, cols in registry.PREFIX.items():
        if name in existing:
            s, t = name.split(".", 1)
            marks.append(Mark(s, t, cols[0], "prefix"))
    for name, (col, _) in registry.SOURCE.items():
        if name in existing:
            s, t = name.split(".", 1)
            marks.append(Mark(s, t, col, "source"))
    return marks


async def _columns(session: AsyncSession, mark: Mark) -> set[str]:
    rows = await session.scalars(
        text(
            "SELECT a.attname FROM pg_attribute a WHERE a.attrelid = CAST(:rel AS regclass) "
            "AND a.attnum > 0 AND NOT a.attisdropped"
        ),
        {"rel": f"{qi(mark.schema)}.{qi(mark.table)}"},
    )
    return set(rows)


async def _primary_key(session: AsyncSession, mark: Mark) -> list[str]:
    rows = await session.scalars(
        text(
            "SELECT a.attname FROM pg_index i "
            "JOIN pg_attribute a ON a.attrelid = i.indrelid AND a.attnum = ANY (i.indkey::int2[]) "
            "WHERE i.indrelid = CAST(:rel AS regclass) AND i.indisprimary "
            "ORDER BY array_position(i.indkey::int2[], a.attnum)"
        ),
        {"rel": f"{qi(mark.schema)}.{qi(mark.table)}"},
    )
    return list(rows)


def _marked(mark: Mark) -> str:
    col = qi(mark.column)
    if mark.kind == "flag":
        return f"{col} IS TRUE"
    if mark.kind == "prefix":
        return f"starts_with({col}, :prefix)"
    return f"{col} = :source_value"


async def _where(session: AsyncSession, mark: Mark, scope: Scope) -> tuple[str, dict[str, Any], str]:
    """The WHERE clause of the selected rows, its parameters, and a note when the scope cannot apply."""
    params: dict[str, Any] = {}
    parts = [_marked(mark)]
    if mark.kind == "prefix":
        params["prefix"] = registry.PREFIX_TEXT
    if mark.kind == "source":
        params["source_value"] = registry.SOURCE[mark.name][1]
    note = ""
    if scope.gouvernorats:
        if "gouvernorat_code" in await _columns(session, mark):
            parts.append("gouvernorat_code = ANY (:govs)")
            params["govs"] = scope.gouvernorats
        else:
            parts.append("false")
            note = "جدول وطني دون عمود ولاية: لا يدخل في تصفية الولايات"
    if scope.ids:
        pk = await _primary_key(session, mark)
        if len(pk) == 1:
            parts.append(f"{qi(pk[0])}::text = ANY (:ids)")
            params["ids"] = scope.ids
        else:
            parts.append("false")
            note = "مفتاح مركّب: التصفية بالمعرّفات غير ممكنة"
    return " AND ".join(parts), params, note


def _table(mark: Mark) -> str:
    return f"{qi(mark.schema)}.{qi(mark.table)}"


async def report(session: AsyncSession, scope: Scope) -> list[Line]:
    lines: list[Line] = []
    for mark in await discover(session):
        if not scope.takes(mark):
            continue
        where, params, note = await _where(session, mark, scope)
        base, base_params, _ = await _where(session, mark, Scope())
        marked = await session.scalar(text(f"SELECT count(*) FROM {_table(mark)} WHERE {base}"), base_params)  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
        selected = await session.scalar(text(f"SELECT count(*) FROM {_table(mark)} WHERE {where}"), params)  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
        lines.append(
            Line(
                mark=mark.key,
                system=registry.SYSTEMS_AR.get(mark.schema, mark.schema),
                kind=mark.kind,
                policy=mark.policy,
                marked=int(marked or 0),
                selected=int(selected or 0),
                note=note or mark.why,
            )
        )
    return lines


@dataclass
class Outcome:
    action: Literal["unmark", "purge"]
    applied: bool
    lines: list[Line]
    journal: dict[str, Any]

    def as_dict(self) -> dict[str, Any]:
        return {"action": self.action, "applied": self.applied, "lines": [asdict(x) for x in self.lines]}


async def _pk_rows(session: AsyncSession, mark: Mark, pk: list[str], where: str, params: dict[str, Any]) -> list[Any]:
    cols = ", ".join(f"{qi(c)}::text AS {qi(c)}" for c in pk)
    rows = await session.execute(text(f"SELECT {cols} FROM {_table(mark)} WHERE {where}"), params)  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
    return [dict(r._mapping) for r in rows]


async def apply(
    session: AsyncSession,
    action: Literal["unmark", "purge"],
    scope: Scope,
    *,
    apply: bool = False,
    reason: str = "",
    actor: str = audit.SYSTEM_ACTOR,
) -> Outcome:
    """Confirm (``unmark``) or remove (``purge``) the marked rows of the scope. A dry run without ``apply``."""
    lines: list[Line] = []
    journal: dict[str, Any] = {
        "action": action,
        "at": datetime.now(UTC).isoformat(),
        "reason": reason,
        "scope": asdict(scope),
        "tables": [],
    }
    for mark in await discover(session):
        if not scope.takes(mark):
            continue
        where, params, note = await _where(session, mark, scope)
        selected = int(await session.scalar(text(f"SELECT count(*) FROM {_table(mark)} WHERE {where}"), params) or 0)  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
        base, base_params, _ = await _where(session, mark, Scope())
        marked = await session.scalar(text(f"SELECT count(*) FROM {_table(mark)} WHERE {base}"), base_params)  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
        line = Line(
            mark.key,
            registry.SYSTEMS_AR.get(mark.schema, mark.schema),
            mark.kind,
            mark.policy,
            int(marked or 0),
            selected,
            note=note,
        )
        lines.append(line)
        if not selected:
            continue
        if action == "purge" and not mark.whole_row:
            line.note = "وسم جزئي على سجل حقيقي: يُثبَّت (unmark) أو تُحيَّن قيمه، ولا يُحذف السجل"
            continue
        if action == "unmark" and mark.policy != "confirmable":
            line.note = "معطيات مولّدة لا تُثبَّت كحقيقية: تُحذف (purge) حين تتوفر المعطيات الحقيقية"
            continue
        if not apply:
            continue
        pk = await _primary_key(session, mark)
        try:
            async with session.begin_nested():
                rows = await _pk_rows(session, mark, pk, where, params) if pk else []
                if action == "unmark":
                    if mark.kind == "flag":
                        sql = f"UPDATE {_table(mark)} SET {qi(mark.column)} = false WHERE {where}"  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                    else:
                        cols = await _columns(session, mark)
                        sets = ", ".join(
                            f"{qi(c)} = CASE WHEN starts_with({qi(c)}, :prefix) "
                            f"THEN substr({qi(c)}, :cut) ELSE {qi(c)} END"
                            for c in registry.PREFIX[mark.name]
                            if c in cols
                        )
                        sql = f"UPDATE {_table(mark)} SET {sets} WHERE {where}"  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                        params = {**params, "cut": len(registry.PREFIX_TEXT) + 1}
                    if mark.kind == "prefix":
                        # Which columns carried the prefix, per row, so that undo puts it back only there.
                        for row in rows:
                            cond = " AND ".join(f"{qi(c)}::text = :pk_{i}" for i, c in enumerate(pk))
                            vals = {f"pk_{i}": row[c] for i, c in enumerate(pk)}
                            flags = await session.execute(
                                text(
                                    "SELECT "  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                                    + ", ".join(
                                        f"coalesce(starts_with({qi(c)}, :prefix), false) AS {qi(c)}"
                                        for c in registry.PREFIX[mark.name]
                                    )
                                    + f" FROM {_table(mark)} WHERE {cond}"
                                ),
                                {**vals, "prefix": registry.PREFIX_TEXT},
                            )
                            row["_prefixed"] = [c for c, on in flags.one()._mapping.items() if on]
                else:
                    sql = f"DELETE FROM {_table(mark)} WHERE {where}"  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                result = await session.execute(text(sql), params)
                line.done = int(result.rowcount or 0)  # type: ignore[attr-defined]
                await audit.record(
                    session,
                    actor=actor,
                    action=f"sim.{action}",
                    target=mark.key,
                    reason=reason or None,
                    details={"rows": line.done, "scope": asdict(scope)},
                    gouvernorats=scope.gouvernorats or None,
                )
                journal["tables"].append({"mark": mark.key, "kind": mark.kind, "pk": pk, "rows": rows})
        except DBAPIError as ex:
            line.done = 0
            line.note = "رُفض: " + str(ex.orig).splitlines()[0][:200]
    if apply:
        await session.commit()
    return Outcome(action, apply, lines, journal)


async def undo(session: AsyncSession, journal: dict[str, Any], *, apply: bool = False, reason: str = "") -> list[Line]:
    """Put back the marks a confirmation (``unmark``) took off. A removal cannot be undone here: restore the database
    backup taken before it (scripts/sim/sim-badge.sh takes one)."""
    if journal.get("action") != "unmark":
        raise ValueError("only a confirmation (unmark) is undone here; restore the backup taken before a purge")
    marks = {m.key: m for m in await discover(session)}
    lines: list[Line] = []
    for entry in journal["tables"]:
        mark = marks.get(entry["mark"])
        if mark is None:
            continue
        pk: list[str] = entry["pk"]
        rows: list[dict[str, Any]] = entry["rows"]
        line = Line(
            mark.key, registry.SYSTEMS_AR.get(mark.schema, mark.schema), mark.kind, mark.policy, len(rows), len(rows)
        )
        lines.append(line)
        if not apply or not pk:
            continue
        async with session.begin_nested():
            for row in rows:
                cond = " AND ".join(f"{qi(c)}::text = :pk_{i}" for i, c in enumerate(pk))
                vals: dict[str, Any] = {f"pk_{i}": row[c] for i, c in enumerate(pk)}
                if mark.kind == "flag":
                    sql = f"UPDATE {_table(mark)} SET {qi(mark.column)} = true WHERE {cond}"  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                else:
                    cols = row.get("_prefixed") or []
                    if not cols:
                        continue
                    sets = ", ".join(f"{qi(c)} = :prefix || {qi(c)}" for c in cols)
                    sql = f"UPDATE {_table(mark)} SET {sets} WHERE {cond}"  # noqa: S608 (catalogue identifiers quoted by qi, values bound)
                    vals["prefix"] = registry.PREFIX_TEXT
                line.done += int((await session.execute(text(sql), vals)).rowcount or 0)  # type: ignore[attr-defined]
            await audit.record(
                session,
                actor=audit.SYSTEM_ACTOR,
                action="sim.undo",
                target=mark.key,
                reason=reason or None,
                details={"rows": line.done, "of": journal.get("at")},
            )
    if apply:
        await session.commit()
    return lines


def environment() -> list[tuple[str, str, bool]]:
    """The simulators the settings still switch on: (setting, what it simulates, on?). The real values are set in
    ``.env`` by the operator (never by this tool), then the API restarts."""
    from app.core.config import get_settings
    from app.modules.notify.providers import sms_simulated

    s = get_settings()
    return [
        ("WEATHER_PROVIDER", "الطقس المحاكى (open-meteo للحقيقي)", s.weather_source == "sim"),
        ("PAYMENT_PROVIDER", "الدفع المحاكى (clictopay أو konnect أو none)", s.payment_provider == "sim"),
        ("STREAM_SIM_TOKEN", "محاكي البث (يُترك فارغا)", s.stream_sim_token is not None),
        ("TELEPHONY_SIM_TOKEN", "محاكي المكالمات (يُترك فارغا)", s.telephony_sim_token is not None),
        ("SMS_HTTP_URL", "بوابة الرسائل القصيرة notify-sim (بوابة المشغّل الحقيقية)", sms_simulated()),
        ("SMS_PHONE_URL", "الهاتف كبوابة رسائل للعرض فقط (يُترك فارغا)", bool(s.sms_phone_url)),
    ]
