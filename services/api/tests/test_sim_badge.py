"""Taking the [SIM] badge off (Yamen 2026-12-01; app/modules/simdata): every simulated column of the database is
classified, a confirmation is scoped, journaled and undone exactly, a removal deletes only the scoped simulated rows,
and invented data is never confirmed as real."""

import uuid
from typing import Any

from sqlalchemy import text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.simdata import registry, service
from app.modules.simdata.service import Scope

TABLE = "snacr.special_risk"
MARK = "snacr.special_risk.simulated"


async def test_every_simulated_column_is_classified(session: AsyncSession) -> None:
    flags = {m.key for m in await service.discover(session) if m.kind == "flag"}
    unclassified = sorted(flags - set(registry.CONFIRMABLE) - set(registry.GENERATED))
    assert not unclassified, f"classify these [SIM] columns in app/modules/simdata/registry.py: {unclassified}"
    stale = sorted((set(registry.CONFIRMABLE) | set(registry.GENERATED)) - flags)
    assert not stale, f"no such column any more, remove from registry.py: {stale}"
    assert not set(registry.CONFIRMABLE) & set(registry.GENERATED)
    present = {m.name for m in await service.discover(session) if m.kind != "flag"}
    assert set(registry.PREFIX) | set(registry.SOURCE) <= present
    for schema in {k.split(".")[0] for k in flags | present}:
        assert schema in registry.SYSTEMS_AR, f"name the system {schema} in registry.SYSTEMS_AR"


async def _risks(session: AsyncSession) -> list[dict[str, Any]]:
    """Two simulated risks of gouvernorat 11 and one of 12, on a hazard no other test uses for them."""
    await session.execute(
        text("DELETE FROM snacr.special_risk WHERE gouvernorat_code IN (11, 12) AND hazard = 'epidemic'")
    )
    await session.execute(text("DELETE FROM snacr.special_risk WHERE gouvernorat_code = 11 AND hazard = 'drought'"))
    rows = []
    for gov, hazard in ((11, "epidemic"), (11, "drought"), (12, "epidemic")):
        rid = uuid.uuid4()
        await session.execute(
            text(
                "INSERT INTO snacr.special_risk (id, gouvernorat_code, hazard, probability, gravity, updated_by, "
                "simulated) VALUES (:id, :gov, :hazard, 2, 3, 'test', true)"
            ),
            {"id": rid, "gov": gov, "hazard": hazard},
        )
        rows.append({"id": str(rid), "gov": gov})
    await session.commit()
    return rows


async def _flag(session: AsyncSession, rid: str) -> bool | None:
    value: bool | None = await session.scalar(
        text("SELECT simulated FROM snacr.special_risk WHERE id = :id"), {"id": rid}
    )
    return value


async def test_unmark_is_scoped_journaled_and_undone(session: AsyncSession) -> None:
    rows = await _risks(session)
    scope = Scope(tables=[TABLE], gouvernorats=[11], ids=[r["id"] for r in rows])

    dry = await service.apply(session, "unmark", scope)
    assert [x.selected for x in dry.lines] == [2] and dry.lines[0].done == 0
    assert await _flag(session, rows[0]["id"]) is True

    out = await service.apply(session, "unmark", scope, apply=True, reason="validated by the Office")
    assert out.lines[0].done == 2
    assert [await _flag(session, r["id"]) for r in rows] == [False, False, True]
    entry = out.journal["tables"][0]
    assert entry["mark"] == MARK and sorted(r["id"] for r in entry["rows"]) == sorted(r["id"] for r in rows[:2])
    logged = await session.scalar(
        text("SELECT count(*) FROM audit.log WHERE action = 'sim.unmark' AND target = :t AND reason = :r"),
        {"t": MARK, "r": "validated by the Office"},
    )
    assert logged and logged >= 1

    back = await service.undo(session, out.journal, apply=True)
    assert back[0].done == 2
    assert [await _flag(session, r["id"]) for r in rows] == [True, True, True]


async def test_purge_deletes_only_the_scope(session: AsyncSession) -> None:
    rows = await _risks(session)
    out = await service.apply(
        session, "purge", Scope(tables=[TABLE], ids=[r["id"] for r in rows], gouvernorats=[12]), apply=True
    )
    assert out.lines[0].done == 1
    left = await session.scalar(
        text("SELECT count(*) FROM snacr.special_risk WHERE id = ANY (:ids)"),
        {"ids": [uuid.UUID(r["id"]) for r in rows]},
    )
    assert left == 2
    await service.apply(session, "purge", Scope(tables=[TABLE], ids=[r["id"] for r in rows]), apply=True)


async def test_generated_data_is_never_confirmed_and_partial_marks_never_delete(session: AsyncSession) -> None:
    out = await service.apply(session, "unmark", Scope(systems=["weather"]), apply=False)
    for line in out.lines:
        expected = "confirmable" if line.mark == "weather.river_point.thresholds_simulated" else "generated"
        assert line.policy == expected
    marks = {m.key: m for m in await service.discover(session)}
    assert not marks["weather.river_point.thresholds_simulated"].whole_row
    assert marks["weather.grid_point.simulated"].whole_row


async def test_an_unmark_journal_alone_is_undone(session: AsyncSession) -> None:
    import pytest

    with pytest.raises(ValueError):
        await service.undo(session, {"action": "purge", "tables": []})
