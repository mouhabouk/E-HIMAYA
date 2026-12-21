"""SNACR queries (docs/phase-s/design-s.md): loading a year of the archive, the analysis of everyday risks and their
coverage, the register of specific risks and the plans."""

import json
import uuid
from collections.abc import Iterable
from datetime import UTC, datetime
from typing import Any, Literal

from fastapi import HTTPException, status
from sqlalchemy import delete, func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.modules.geo.models import Delegation, Gouvernorat, Sector
from app.modules.settings import service as settings_service
from app.modules.settings.thresholds import SPECS
from app.modules.snacr import damage, domain
from app.modules.snacr.models import Alias, Dataset, Intervention, Plan, SpecialRisk

BATCH = 5_000

# ---------------------------------------------------------------- loading


async def places(session: AsyncSession) -> domain.Places:
    gouvernorats = (await session.execute(select(Gouvernorat.code, Gouvernorat.name_ar))).all()
    delegations = (await session.execute(select(Delegation.gouvernorat_code, Delegation.id, Delegation.name_ar))).all()
    aliases = (await session.execute(select(Alias.gouvernorat_code, Alias.raw, Alias.delegation_id))).all()
    sectors = (
        await session.execute(select(Sector.gouvernorat_code, Sector.delegation_id, Sector.code, Sector.name_ar))
    ).all()
    return domain.places_from(
        [(c, n) for c, n in gouvernorats],
        [(g, d, n) for g, d, n in delegations],
        [(g, r, d) for g, r, d in aliases],
        [(g, d, c, n) for g, d, c, n in sectors],
    )


_INSERT = text(
    """
INSERT INTO snacr.intervention (dataset_id, year, family, nature, subtype, gouvernorat_code, delegation_id,
    delegation_raw, called_at, departed_at, arrived_at, ended_at, arrival_min, flags, seq_num, unit_raw, intervened,
    returned_at, vehicle_count, crew_count, sector_code)
SELECT CAST(:dataset AS uuid), CAST(:year AS smallint), u.family, u.nature, u.subtype, u.gouvernorat_code,
    u.delegation_id, u.delegation_raw, u.called_at, u.departed_at, u.arrived_at, u.ended_at, u.arrival_min,
    CASE WHEN u.flags = '' THEN '{}'::text[] ELSE string_to_array(u.flags, ',') END, u.seq_num, u.unit_raw,
    u.intervened, u.returned_at, u.vehicle_count, u.crew_count, u.sector_code
FROM unnest(CAST(:family AS text[]), CAST(:nature AS text[]), CAST(:subtype AS text[]),
    CAST(:gouvernorat AS smallint[]), CAST(:delegation AS integer[]), CAST(:raw AS text[]),
    CAST(:called AS timestamptz[]), CAST(:departed AS timestamptz[]), CAST(:arrived AS timestamptz[]),
    CAST(:ended AS timestamptz[]), CAST(:arrival AS double precision[]), CAST(:flags AS text[]),
    CAST(:seq AS bigint[]), CAST(:unit AS text[]), CAST(:intervened AS boolean[]), CAST(:returned AS timestamptz[]),
    CAST(:vehicles AS smallint[]), CAST(:crew AS smallint[]), CAST(:sector AS text[]))
    AS u(family, nature, subtype, gouvernorat_code, delegation_id, delegation_raw, called_at, departed_at,
         arrived_at, ended_at, arrival_min, flags, seq_num, unit_raw, intervened, returned_at, vehicle_count,
         crew_count, sector_code)
"""
)


async def _insert(session: AsyncSession, dataset: uuid.UUID, year: int, rows: list[domain.Row]) -> None:
    # One intervention is one row (NUM_SEQUENTIEL, Yamen 2026-12-08): the row already loaded under the same number, in
    # any year, gives way to the new one, so a file loaded again (each month) never doubles a row.
    seqs = [r.seq_num for r in rows if r.seq_num is not None]
    if seqs:
        await session.execute(
            text("DELETE FROM snacr.intervention WHERE seq_num = ANY(CAST(:seqs AS bigint[]))"), {"seqs": seqs}
        )
    await session.execute(
        _INSERT,
        {
            "dataset": str(dataset),
            "year": year,
            "family": [r.family for r in rows],
            "nature": [r.nature for r in rows],
            "subtype": [r.subtype for r in rows],
            "gouvernorat": [r.gouvernorat_code for r in rows],
            "delegation": [r.delegation_id for r in rows],
            "raw": [r.delegation_raw for r in rows],
            "called": [r.called_at for r in rows],
            "departed": [r.departed_at for r in rows],
            "arrived": [r.arrived_at for r in rows],
            "ended": [r.ended_at for r in rows],
            "arrival": [r.arrival_min for r in rows],
            "flags": [",".join(r.flags) for r in rows],
            "seq": [r.seq_num for r in rows],
            "unit": [r.unit_raw for r in rows],
            "intervened": [r.intervened for r in rows],
            "returned": [r.returned_at for r in rows],
            "vehicles": [r.vehicle_count for r in rows],
            "crew": [r.crew_count for r in rows],
            "sector": [r.sector_code for r in rows],
        },
    )


Mode = Literal["year", "merge", "upsert"]


def _clean_year(
    records: Iterable[dict[str, Any]], known: domain.Places, year: int | None, need_seq: bool
) -> tuple[list[domain.Row], domain.Quality]:
    """The cleaned rows of ``year`` (every year when None), one per NUM_SEQUENTIEL (the last line of a number wins)."""
    quality = domain.Quality()
    rows: dict[Any, domain.Row] = {}
    for record in records:
        if quality.read >= domain.MAX_ROWS:
            raise domain.FileError("file_too_many_rows")
        row = domain.clean(record, known, quality)
        if row is None:
            continue
        why = None
        if year is not None and row.called_at.astimezone(domain.TUNIS).year != year:
            why = "other_year"
        elif need_seq and row.seq_num is None:
            why = "seq_missing"
        if why:
            quality.kept -= 1
            quality.skip(why)
            continue
        if row.seq_num is not None and row.seq_num in rows:
            quality.kept -= 1
            quality.skip("seq_repeated")
            del rows[row.seq_num]  # the later line of the number replaces the earlier one
        rows[row.seq_num if row.seq_num is not None else object()] = row
    return list(rows.values()), quality


_YEAR_QUALITY = text(
    """
SELECT gouvernorat_code, count(*) AS rows,
    count(*) FILTER (WHERE arrival_min BETWEEN 0 AND :ceiling AND NOT ('arrival_estimated' = ANY(flags))) AS arrival_ok,
    count(*) FILTER (WHERE 'delegation_unmatched' = ANY(flags)) AS unmatched
FROM snacr.intervention WHERE dataset_id = :d GROUP BY gouvernorat_code ORDER BY gouvernorat_code
"""
)


async def _by_gouvernorat(session: AsyncSession, dataset: uuid.UUID) -> dict[str, dict[str, Any]]:
    found = await session.execute(_YEAR_QUALITY, {"d": dataset, "ceiling": domain.ARRIVAL_CEILING_MIN})
    return {
        str(g): {
            "rows": n,
            "arrival_ok": ok,
            "unmatched": u,
            "arrival_complete_pct": round(100 * ok / n, 1) if n else 0,
        }
        for g, n, ok, u in found.all()
    }


async def _known_seqs(session: AsyncSession, seqs: list[int]) -> int:
    if not seqs:
        return 0
    found = await session.scalar(
        text("SELECT count(*) FROM snacr.intervention WHERE seq_num = ANY(CAST(:s AS bigint[]))"), {"s": seqs}
    )
    return int(found or 0)


async def load(
    session: AsyncSession,
    year: int,
    records: Iterable[dict[str, Any]],
    source: str,
    file_name: str | None,
    actor: str,
    actor_name: str | None,
    merge: bool = False,
    mode: Mode | None = None,
) -> Dataset:
    """Load the cleaned ``records`` of ``year`` into its dataset; rows of another year are left out.

    ``mode`` (``merge`` is the older spelling of «merge»):

    * «year»: the whole year is replaced, as with the Office's national export;
    * «merge» (a regional file, 2026-11-01): only the gouvernorats found in the file are replaced in the year;
    * «upsert» (the interventions register, Yamen 2026-12-08): each line replaces the intervention of the same
      NUM_SEQUENTIEL and the others stay, so the file of each month is loaded over the previous ones without a doubled
      or a lost row. A line without a number is left out.

    In every mode a number already loaded in another year gives way to the new line."""
    chosen: Mode = mode or ("merge" if merge else "year")
    known = await places(session)
    rows, quality = _clean_year(records, known, year, chosen == "upsert")
    if quality.kept == 0:
        raise domain.FileError("file_empty")
    existing = await session.scalar(select(Dataset).where(Dataset.year == year)) if chosen != "year" else None
    if existing is not None and existing.source != source:
        existing = None  # a [SIM] or live year is replaced whole, never mixed with the Office's rows
    out = quality.out()
    seqs = [r.seq_num for r in rows if r.seq_num is not None]
    if existing is None:
        await session.execute(delete(Dataset).where(Dataset.year == year))
        dataset = Dataset(
            id=uuid.uuid4(),
            year=year,
            source=source,
            simulated=source == "simulated",
            file_name=file_name,
            rows=0,
            quality={},
            imported_by=actor,
            imported_by_name=actor_name,
        )
        session.add(dataset)
        await session.flush()
        updated = await _known_seqs(session, seqs)
    else:
        dataset = existing
        if chosen == "merge":
            codes = sorted({r.gouvernorat_code for r in rows})
            await session.execute(
                text("DELETE FROM snacr.intervention WHERE dataset_id = :d AND gouvernorat_code = ANY(:codes)"),
                {"d": dataset.id, "codes": codes},
            )
        updated = await _known_seqs(session, seqs)
        before = dict(dataset.quality or {})
        out = {**out, "files": [*(before.get("files") or []), file_name]}
        dataset.file_name = file_name
        dataset.imported_by, dataset.imported_by_name = actor, actor_name
    for start in range(0, len(rows), BATCH):
        await _insert(session, dataset.id, year, rows[start : start + BATCH])
    dataset.rows = int(await session.scalar(select(func.count()).where(Intervention.dataset_id == dataset.id)) or 0)
    # What the year holds after the load, not what this file brought (a regional or monthly file adds to the year).
    dataset.quality = {
        **out,
        "mode": chosen,
        "added": len(rows) - updated,
        "updated": updated,
        "by_gouvernorat": await _by_gouvernorat(session, dataset.id),
    }
    await session.flush()
    return dataset


async def preview(session: AsyncSession, records: list[dict[str, Any]]) -> dict[str, Any]:
    """What loading the file would do, without writing anything: the rows of each year, how many are new and how many
    replace an intervention already loaded (by NUM_SEQUENTIEL), and what the cleaning found (names to tie, missing
    arrival times and agent counts, rows placed in their imada)."""
    known = await places(session)
    rows, quality = _clean_year(records, known, None, False)
    out = quality.out()
    by_year: dict[int, list[domain.Row]] = {}
    for r in rows:
        by_year.setdefault(r.called_at.astimezone(domain.TUNIS).year, []).append(r)
    years = []
    for y, part in sorted(by_year.items()):
        seqs = [r.seq_num for r in part if r.seq_num is not None]
        existing = await _known_seqs(session, seqs)
        loaded = await session.scalar(select(Dataset).where(Dataset.year == y))
        years.append(
            {
                "year": y,
                "rows": len(part),
                "new": len(part) - existing,
                "existing": existing,
                "without_number": len(part) - len(seqs),
                "loaded": loaded.rows if loaded is not None else 0,
                "loaded_source": loaded.source if loaded is not None else None,
            }
        )
    return {**out, "years": years}


def years_in(records: list[dict[str, Any]]) -> list[int]:
    """The years a file covers, from the time of each call (a regional file often holds several years)."""
    found: set[int] = set()
    for r in records:
        called = domain.moment_of(r, "called")
        if called is not None:
            found.add(called.astimezone(domain.TUNIS).year)
    return sorted(found)


# One row per incident of the year, from the records of the operations rooms (phase S2): the call is the opening of
# the incident, then the first vehicle out, the first on scene, the first to leave it and reach the hospital, and the
# last back at its unit; the crew is the sum of the agents of its vehicles.
_LIVE = text(
    """
INSERT INTO snacr.intervention (dataset_id, year, family, nature, subtype, gouvernorat_code, delegation_id,
    delegation_raw, called_at, departed_at, arrived_at, ended_at, arrival_min, flags, left_at, hospital_at,
    returned_at, crew_count, incident_id)
SELECT CAST(:dataset AS uuid), CAST(:year AS smallint),
    CASE i.category WHEN 'fire' THEN 'fire' WHEN 'traffic_accident' THEN 'road' WHEN 'medical' THEN 'medical'
        ELSE 'rescue' END,
    i.category, i.classification, i.gouvernorat_code, i.delegation_id, coalesce(d.name_ar, ''),
    i.opened_at, a.departed, a.arrived, coalesce(a.returned, a.released), a.arrival_min,
    CASE WHEN a.arrived IS NULL THEN ARRAY['arrival_missing']
         WHEN a.arrival_min > :ceiling THEN ARRAY['arrival_outlier'] ELSE '{}'::text[] END,
    a.left_at, a.hospital_at, a.returned, a.crew, i.id
FROM ops.incident i
LEFT JOIN geo.delegation d ON d.id = i.delegation_id
JOIN LATERAL (
    SELECT min(x.en_route_at) AS departed, min(x.on_scene_at) AS arrived, min(x.left_scene_at) AS left_at,
        min(x.at_hospital_at) AS hospital_at, max(x.back_at_unit_at) AS returned, max(x.released_at) AS released,
        CAST(nullif(sum(coalesce(x.crew_count, 0)), 0) AS smallint) AS crew,
        EXTRACT(EPOCH FROM (min(x.on_scene_at) - i.opened_at)) / 60 AS arrival_min
    FROM ops.assignment x
    WHERE x.incident_id = i.id AND x.kind = 'resource' AND x.status <> 'cancelled'
) a ON a.departed IS NOT NULL
WHERE i.gouvernorat_code IS NOT NULL AND i.merged_into IS NULL AND i.status <> 'dissolved'
  AND EXTRACT(YEAR FROM i.opened_at AT TIME ZONE 'Africa/Tunis') = :year
"""
)


async def build_live(session: AsyncSession, year: int, actor: str, actor_name: str | None) -> Dataset:
    """The year drawn from the records of the operations rooms (phase S2). It never replaces the Office's file or a
    [SIM] year: delete that year first."""
    existing = await session.scalar(select(Dataset).where(Dataset.year == year))
    if existing is not None and existing.source != "live":
        raise HTTPException(status.HTTP_409_CONFLICT, "year_has_dataset")
    if existing is not None:
        await session.delete(existing)
        await session.flush()
    dataset = Dataset(
        id=uuid.uuid4(),
        year=year,
        source="live",
        simulated=False,
        file_name=None,
        rows=0,
        quality={},
        imported_by=actor,
        imported_by_name=actor_name,
    )
    session.add(dataset)
    await session.flush()
    result = await session.execute(
        _LIVE, {"dataset": str(dataset.id), "year": year, "ceiling": domain.ARRIVAL_CEILING_MIN}
    )
    rows = int(getattr(result, "rowcount", 0) or 0)
    if rows == 0:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "no_records")
    dataset.rows = rows
    dataset.quality = {"read": rows, "kept": rows, "skipped": {}, "flags": {}, "source": "live"}
    await session.flush()
    return dataset


async def datasets(session: AsyncSession) -> list[Dataset]:
    return list((await session.scalars(select(Dataset).order_by(Dataset.year))).all())


async def years_available(session: AsyncSession) -> list[int]:
    return [d.year for d in await datasets(session)]


async def default_years(session: AsyncSession) -> list[int]:
    """The last three years loaded: the indicators rest on three consecutive years and move on each year."""
    return (await years_available(session))[-3:]


# ---------------------------------------------------------------- settings


async def method(session: AsyncSession) -> dict[str, Any]:
    t = {name: await settings_service.threshold(session, name) for name in SPECS if name.startswith("snacr.")}
    return {
        "goal": t["snacr.goal_percent"],
        "urban": t["snacr.density.urban"],
        "periurban": t["snacr.density.periurban"],
        "targets": {f: {z: t[f"snacr.target.{f}.{z}"] for z in domain.ZONES} for f in domain.FAMILIES},
        "review_months": t["snacr.review_months"],
        "validity_years": t["snacr.validity_years"],
    }


# ---------------------------------------------------------------- analysis

_ZONE = """CASE WHEN coalesce(dl.population_2024, 0) = 0 OR coalesce(dl.area_km2, 0) <= 0 THEN 'rural'
    WHEN dl.population_2024 / dl.area_km2 >= :urban THEN 'urban'
    WHEN dl.population_2024 / dl.area_km2 >= :periurban THEN 'periurban' ELSE 'rural' END"""
# An arrival estimated as the departure + 10 minutes (the repair rule of 2026-12-08) is no measured arrival time: the
# intervention is counted everywhere, its arrival is left out of every arrival-time indicator (Yamen, 2026-12-21).
MEASURED = "NOT coalesce('arrival_estimated' = ANY(i.flags), false)"
_VALID = f"i.arrival_min BETWEEN 0 AND {domain.ARRIVAL_CEILING_MIN} AND {MEASURED}"
_DEPART = "EXTRACT(EPOCH FROM (i.departed_at - i.called_at)) / 60"
_TARGET = "CAST(CAST(:targets AS jsonb) #>> ARRAY[i.family, z.zone] AS double precision)"

_BY_DELEGATION = text(
    f"""
WITH z AS (SELECT dl.id, {_ZONE} AS zone FROM geo.delegation dl)
SELECT i.delegation_id, i.family, count(*) AS n,
    count(*) FILTER (WHERE i.arrival_min IS NOT NULL) AS recorded,
    count(*) FILTER (WHERE {_VALID}) AS valid,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY i.arrival_min) FILTER (WHERE {_VALID}) AS arrival_median,
    percentile_cont(0.9) WITHIN GROUP (ORDER BY i.arrival_min) FILTER (WHERE {_VALID}) AS arrival_p90,
    count(*) FILTER (WHERE {_VALID} AND i.arrival_min <= {_TARGET}) AS on_time,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY {_DEPART}) FILTER (WHERE {_DEPART} BETWEEN 0 AND 180)
        AS departure_median,
    percentile_cont(0.9) WITHIN GROUP (ORDER BY {_DEPART}) FILTER (WHERE {_DEPART} BETWEEN 0 AND 180)
        AS departure_p90
FROM snacr.intervention i JOIN z ON z.id = i.delegation_id
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY i.delegation_id, i.family
"""  # noqa: S608 (constants only, no input)
)
_BY_GOUVERNORAT = text(
    f"""
WITH z AS (SELECT dl.id, {_ZONE} AS zone FROM geo.delegation dl)
SELECT i.gouvernorat_code, i.family, count(*) AS n,
    count(*) FILTER (WHERE i.arrival_min IS NOT NULL) AS recorded,
    count(*) FILTER (WHERE {_VALID}) AS valid,
    count(*) FILTER (WHERE i.delegation_id IS NULL) AS unmatched,
    percentile_cont(0.5) WITHIN GROUP (ORDER BY i.arrival_min) FILTER (WHERE {_VALID}) AS arrival_median,
    percentile_cont(0.9) WITHIN GROUP (ORDER BY i.arrival_min) FILTER (WHERE {_VALID}) AS arrival_p90,
    count(*) FILTER (WHERE {_VALID} AND z.zone IS NOT NULL AND i.arrival_min <= {_TARGET}) AS on_time,
    count(*) FILTER (WHERE {_VALID} AND z.zone IS NOT NULL) AS judged
FROM snacr.intervention i LEFT JOIN z ON z.id = i.delegation_id
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY i.gouvernorat_code, i.family
"""  # noqa: S608 (constants only, no input)
)
_NATIONAL_RATES = text(
    """
SELECT dl.id, count(i.id) AS n, dl.population_2024 AS population
FROM geo.delegation dl LEFT JOIN snacr.intervention i ON i.delegation_id = dl.id AND i.year = ANY(:years)
GROUP BY dl.id
"""
)
_BY_YEAR = text(
    """
SELECT i.year, i.family, count(*) AS n FROM snacr.intervention i
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY 1, 2 ORDER BY 1, 2
"""
)
_SEASONS = text(
    """
SELECT i.family, EXTRACT(MONTH FROM i.called_at AT TIME ZONE 'Africa/Tunis')::int AS month,
    EXTRACT(ISODOW FROM i.called_at AT TIME ZONE 'Africa/Tunis')::int AS weekday,
    EXTRACT(HOUR FROM i.called_at AT TIME ZONE 'Africa/Tunis')::int AS hour, count(*) AS n
FROM snacr.intervention i
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY 1, 2, 3, 4
"""
)
_SUBTYPES = text(
    """
SELECT i.family, coalesce(i.subtype, '') AS subtype, count(*) AS n FROM snacr.intervention i
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY 1, 2 ORDER BY 3 DESC
"""
)

# The indicators of the whole mission (phase S2), in minutes, where both of their times are known: what the records
# of the rooms give beyond the Office's archive (leaving the scene, the hospital, the return, the crew).
_M = "EXTRACT(EPOCH FROM ({b} - {a})) / 60"
_ARRIVED = f"CASE WHEN {MEASURED} THEN i.arrived_at END"
_MISSION_PARTS = {
    "turnout": _M.format(a="i.called_at", b="i.departed_at"),
    "travel": _M.format(a="i.departed_at", b=_ARRIVED),
    "on_scene": _M.format(a=_ARRIVED, b="i.left_at"),
    "transport": _M.format(a="i.left_at", b="i.hospital_at"),
    "length": _M.format(a="i.called_at", b="i.returned_at"),
}
_MISSION_COLUMNS = ", ".join(
    f"percentile_cont(0.5) WITHIN GROUP (ORDER BY {e}) FILTER (WHERE {e} >= 0) AS {k}_median, "
    f"percentile_cont(0.9) WITHIN GROUP (ORDER BY {e}) FILTER (WHERE {e} >= 0) AS {k}_p90"
    for k, e in _MISSION_PARTS.items()
)
_MISSION = text(
    f"""
SELECT i.family, count(*) AS n, count(i.returned_at) AS returned, count(i.hospital_at) AS hospital,
    count(i.crew_count) AS crewed, avg(i.crew_count) AS crew_mean, {_MISSION_COLUMNS}
FROM snacr.intervention i
WHERE i.year = ANY(:years) AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
  AND (i.left_at IS NOT NULL OR i.returned_at IS NOT NULL OR i.crew_count IS NOT NULL)
GROUP BY i.family
"""  # noqa: S608 (constants only, no input)
)


async def mission_indicators(session: AsyncSession, params: dict[str, Any]) -> dict[str, Any]:
    """Per family, the medians and 90th percentiles of the parts of a mission, and the crew (phase S2)."""
    out: dict[str, Any] = {}
    for row in (await session.execute(_MISSION, params)).mappings():
        out[row["family"]] = {
            "rows": row["n"],
            "returned_pct": _pct(row["returned"], row["n"]),
            "hospital_rows": row["hospital"],
            "crew_mean": _round(row["crew_mean"]) if row["crewed"] else None,
            **{f"{k}_{q}": _round(row[f"{k}_{q}"]) for k in _MISSION_PARTS for q in ("median", "p90")},
        }
    return out


def _pct(part: int, whole: int) -> float | None:
    return round(100 * part / whole, 1) if whole else None


def _round(value: Any) -> float | None:
    return round(float(value), 1) if value is not None else None


def _figures(n: int, recorded: int, valid: int, on_time: int, judged: int) -> dict[str, Any]:
    return {
        "rows": n,
        "completeness_pct": _pct(valid, n),
        "recorded_pct": _pct(recorded, n),
        "compliance_pct": _pct(on_time, judged),
    }


async def analysis(session: AsyncSession, codes: list[int], years: list[int]) -> dict[str, Any]:
    """Everyday risks and their coverage over ``years`` for ``codes`` (``[]``: the whole country)."""
    m = await method(session)
    params = {
        "years": years,
        "codes": codes,
        "urban": m["urban"],
        "periurban": m["periurban"],
        "targets": json.dumps(m["targets"]),
    }
    span = max(1, len(years))
    # The frequency level compares a délégation with the whole country, whatever the caller may read: counts only.
    async with as_system(session) as system:
        national = (await system.execute(_NATIONAL_RATES, {"years": years})).all()
    national_rates = {d: 1000 * n / span / pop for d, n, pop in national if pop and n}
    breaks = domain.quintile_breaks(list(national_rates.values()))

    names = {
        d.id: d
        for d in (
            await session.scalars(
                select(Delegation).where(Delegation.gouvernorat_code.in_(codes)) if codes else select(Delegation)
            )
        ).all()
    }
    delegations: dict[int, dict[str, Any]] = {}
    for row in (await session.execute(_BY_DELEGATION, params)).mappings():
        d = names.get(row["delegation_id"])
        if d is None:
            continue
        entry = delegations.setdefault(
            d.id,
            {
                "id": d.id,
                "gouvernorat_code": d.gouvernorat_code,
                "name_ar": d.name_ar,
                "name_fr": d.name_fr,
                "population": d.population_2024,
                "area_km2": round(d.area_km2, 1) if d.area_km2 else None,
                "zone": domain.zone_of(d.population_2024, d.area_km2, m["urban"], m["periurban"]),
                "families": {},
                "_n": 0,
                "_recorded": 0,
                "_valid": 0,
                "_on_time": 0,
            },
        )
        entry["families"][row["family"]] = {
            **_figures(row["n"], row["recorded"], row["valid"], row["on_time"], row["valid"]),
            "arrival_median": _round(row["arrival_median"]),
            "arrival_p90": _round(row["arrival_p90"]),
            "departure_median": _round(row["departure_median"]),
            "departure_p90": _round(row["departure_p90"]),
            "target": m["targets"][row["family"]][entry["zone"]],
        }
        entry["_n"] += row["n"]
        entry["_recorded"] += row["recorded"]
        entry["_valid"] += row["valid"]
        entry["_on_time"] += row["on_time"]
    matrix = [[0] * 5 for _ in range(5)]
    out_delegations = []
    for entry in delegations.values():
        n, recorded, valid, on_time = (entry.pop(k) for k in ("_n", "_recorded", "_valid", "_on_time"))
        rate = 1000 * n / span / entry["population"] if entry["population"] else None
        compliance = _pct(on_time, valid)
        frequency = domain.frequency_level(rate, breaks)
        coverage = domain.coverage_level(compliance, m["goal"])
        entry.update(
            {
                **_figures(n, recorded, valid, on_time, valid),
                "annual": round(n / span),
                "rate_per_1000": round(rate, 2) if rate is not None else None,
                "frequency_level": frequency,
                "coverage_level": coverage,
                "priority": domain.priority_of(frequency, coverage),
            }
        )
        if frequency and coverage:
            matrix[frequency - 1][coverage - 1] += 1
        out_delegations.append(entry)
    out_delegations.sort(key=lambda e: (e["gouvernorat_code"], e["id"]))

    gouvernorats: dict[int, dict[str, Any]] = {}
    population = dict((await session.execute(select(Gouvernorat.code, Gouvernorat.population_2024))).all())
    for row in (await session.execute(_BY_GOUVERNORAT, params)).mappings():
        g = gouvernorats.setdefault(
            row["gouvernorat_code"],
            {
                "code": row["gouvernorat_code"],
                "families": {},
                "_n": 0,
                "_rec": 0,
                "_val": 0,
                "_ok": 0,
                "_jud": 0,
                "_unm": 0,
            },
        )
        g["families"][row["family"]] = {
            **_figures(row["n"], row["recorded"], row["valid"], row["on_time"], row["judged"]),
            "arrival_median": _round(row["arrival_median"]),
            "arrival_p90": _round(row["arrival_p90"]),
        }
        for key, col in (
            ("_n", "n"),
            ("_rec", "recorded"),
            ("_val", "valid"),
            ("_ok", "on_time"),
            ("_jud", "judged"),
            ("_unm", "unmatched"),
        ):
            g[key] += row[col]
    totals = {"n": 0, "rec": 0, "val": 0, "ok": 0, "jud": 0, "unm": 0}
    out_gouvernorats = []
    for g in sorted(gouvernorats.values(), key=lambda x: x["code"]):
        n, rec, val, ok, jud, unm = (g.pop(k) for k in ("_n", "_rec", "_val", "_ok", "_jud", "_unm"))
        for key, value in zip(totals, (n, rec, val, ok, jud, unm), strict=True):
            totals[key] += value
        pop = population.get(g["code"])
        g.update(
            {
                **_figures(n, rec, val, ok, jud),
                "unmatched": unm,
                "annual": round(n / span),
                "rate_per_1000": round(1000 * n / span / pop, 2) if pop else None,
            }
        )
        out_gouvernorats.append(g)
    scope_population = sum(population.get(c, 0) or 0 for c in (codes or population.keys()))

    by_year: dict[int, dict[str, int]] = {}
    for year, family, n in await session.execute(_BY_YEAR, params):
        by_year.setdefault(year, {})[family] = n
    month = {f: [0] * 12 for f in domain.FAMILIES}
    weekday_hour = {f: [[0] * 24 for _ in range(7)] for f in domain.FAMILIES}
    for family, mo, wd, hour, n in await session.execute(_SEASONS, params):
        month[family][mo - 1] += n
        weekday_hour[family][wd - 1][hour] += n
    subtypes: dict[str, list[dict[str, Any]]] = {f: [] for f in domain.FAMILIES}
    for family, subtype, n in await session.execute(_SUBTYPES, params):
        if subtype and len(subtypes[family]) < 10:
            subtypes[family].append({"subtype": subtype, "rows": n})
    used = [d for d in await datasets(session) if d.year in years]
    return {
        "years": years,
        "codes": codes,
        "simulated": any(d.simulated for d in used),
        "datasets": [{"year": d.year, "simulated": d.simulated, "rows": d.rows, "source": d.source} for d in used],
        "method": m,
        "breaks": [round(b, 2) for b in breaks],
        "totals": {
            **_figures(totals["n"], totals["rec"], totals["val"], totals["ok"], totals["jud"]),
            "unmatched": totals["unm"],
            "annual": round(totals["n"] / span),
            "population": scope_population or None,
            "rate_per_1000": round(1000 * totals["n"] / span / scope_population, 2) if scope_population else None,
        },
        "by_year": [{"year": y, "families": f} for y, f in sorted(by_year.items())],
        "mission": await mission_indicators(session, params),
        "gouvernorats": out_gouvernorats,
        "delegations": out_delegations,
        "matrix": matrix,
        "month": month,
        "weekday_hour": weekday_hour,
        "subtypes": subtypes,
    }


# ---------------------------------------------------------------- aliases and unmatched names


async def unmatched(session: AsyncSession, codes: list[int]) -> list[dict[str, Any]]:
    stmt = text(
        """
SELECT i.gouvernorat_code, i.delegation_raw, count(*) AS n FROM snacr.intervention i
WHERE i.delegation_id IS NULL AND (cardinality(CAST(:codes AS smallint[])) = 0 OR i.gouvernorat_code = ANY(:codes))
GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 500
"""
    )
    return [
        {"gouvernorat_code": g, "raw": raw, "rows": n} for g, raw, n in (await session.execute(stmt, {"codes": codes}))
    ]


async def add_alias(
    session: AsyncSession, gouvernorat: int, raw: str, delegation_id: int, actor: str, actor_name: str | None
) -> tuple[Alias, int]:
    """Record the name and give its délégation to the rows of the archive that carried it; returns the rows fixed."""
    delegation = await session.get(Delegation, delegation_id)
    if delegation is None or delegation.gouvernorat_code != gouvernorat:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "delegation_not_in_gouvernorat")
    normalized = domain.normalize(raw)
    if not normalized:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "alias_empty")
    exists = await session.scalar(
        select(Alias).where(Alias.gouvernorat_code == gouvernorat, Alias.normalized == normalized)
    )
    if exists is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "alias_exists")
    alias = Alias(
        gouvernorat_code=gouvernorat,
        raw=raw.strip(),
        normalized=normalized,
        delegation_id=delegation_id,
        created_by=actor,
        created_by_name=actor_name,
    )
    session.add(alias)
    raws = (
        (
            await session.execute(
                text(
                    "SELECT DISTINCT delegation_raw FROM snacr.intervention "
                    "WHERE gouvernorat_code = :g AND delegation_id IS NULL"
                ),
                {"g": gouvernorat},
            )
        )
        .scalars()
        .all()
    )
    same = [r for r in raws if domain.normalize(r) == normalized]
    fixed = 0
    if same:
        result = await session.execute(
            text(
                "UPDATE snacr.intervention SET delegation_id = :d, "
                "flags = array_remove(flags, 'delegation_unmatched') "
                "WHERE gouvernorat_code = :g AND delegation_id IS NULL AND delegation_raw = ANY(:raws)"
            ),
            {"d": delegation_id, "g": gouvernorat, "raws": same},
        )
        fixed = int(getattr(result, "rowcount", 0) or 0)
    await session.flush()
    return alias, fixed


async def aliases(session: AsyncSession, codes: list[int]) -> list[Alias]:
    stmt = select(Alias).order_by(Alias.gouvernorat_code, Alias.raw)
    if codes:
        stmt = stmt.where(Alias.gouvernorat_code.in_(codes))
    return list((await session.scalars(stmt)).all())


# ---------------------------------------------------------------- specific risks


async def special_risks(session: AsyncSession, codes: list[int]) -> list[SpecialRisk]:
    stmt = select(SpecialRisk).order_by(SpecialRisk.gouvernorat_code, SpecialRisk.hazard)
    if codes:
        stmt = stmt.where(SpecialRisk.gouvernorat_code.in_(codes))
    return list((await session.scalars(stmt)).all())


def special_out(risk: SpecialRisk) -> dict[str, Any]:
    return {
        "id": str(risk.id),
        "gouvernorat_code": risk.gouvernorat_code,
        "hazard": risk.hazard,
        "probability": risk.probability,
        "gravity": risk.gravity,
        "level": domain.special_level(risk.probability, risk.gravity),
        "note": risk.note,
        "simulated": risk.simulated,
        "updated_by_name": risk.updated_by_name,
        "updated_at": risk.updated_at.isoformat() if risk.updated_at else None,
    }


# ---------------------------------------------------------------- plans


def objectives(content: dict[str, Any]) -> list[dict[str, Any]]:
    """What the plan commits to, drawn from the analysis: the délégations of high priority, the gouvernorats whose
    archive is too incomplete to judge, and the specific risks of high level."""
    out: list[dict[str, Any]] = []
    a = content["analysis"]
    goal = a["method"]["goal"]
    for d in sorted(
        (d for d in a["delegations"] if d["priority"] == "high"),
        key=lambda d: (-(d["frequency_level"] or 0) * (d["coverage_level"] or 0), -d["rows"]),
    ):
        worst = min(
            ((f, v) for f, v in d["families"].items() if v["compliance_pct"] is not None and v["rows"] >= 30),
            key=lambda fv: fv[1]["compliance_pct"],
            default=None,
        )
        if worst is None:
            continue
        family, v = worst
        out.append(
            {
                "kind": "coverage",
                "gouvernorat_code": d["gouvernorat_code"],
                "delegation_id": d["id"],
                "delegation": d["name_ar"],
                "family": family,
                "target_min": v["target"],
                "from_pct": v["compliance_pct"],
                "to_pct": goal,
            }
        )
    for g in a["gouvernorats"]:
        if (g["completeness_pct"] or 0) < 80:
            out.append({"kind": "data", "gouvernorat_code": g["code"], "from_pct": g["completeness_pct"], "to_pct": 95})
        if g["unmatched"]:
            out.append({"kind": "names", "gouvernorat_code": g["code"], "rows": g["unmatched"]})
    for r in content["special_risks"]:
        if r["level"] == "high":
            out.append({"kind": "special", "gouvernorat_code": r["gouvernorat_code"], "hazard": r["hazard"]})
    return out


async def build_plan(
    session: AsyncSession, gouvernorat: int | None, years: list[int], actor: str, actor_name: str | None
) -> Plan:
    codes = [gouvernorat] if gouvernorat is not None else []
    result = await analysis(session, codes, years)
    content: dict[str, Any] = {
        "analysis": result,
        "special_risks": [special_out(r) for r in await special_risks(session, codes)],
        "references": list(domain.REFERENCES),
        "quality": [
            {"year": d.year, "simulated": d.simulated, "rows": d.rows, "quality": d.quality}
            for d in await datasets(session)
            if d.year in years
        ],
    }
    content["objectives"] = objectives(content)
    version = (
        await session.scalar(
            select(func.coalesce(func.max(Plan.version), 0)).where(
                Plan.gouvernorat_code.is_(None) if gouvernorat is None else Plan.gouvernorat_code == gouvernorat
            )
        )
        or 0
    ) + 1
    plan = Plan(
        gouvernorat_code=gouvernorat,
        version=version,
        years=years,
        status="draft",
        simulated=result["simulated"] or any(r["simulated"] for r in content["special_risks"]),
        content=content,
        created_by=actor,
        created_by_name=actor_name,
    )
    session.add(plan)
    await session.flush()
    return plan


async def approve(session: AsyncSession, plan: Plan, actor: str, actor_name: str | None) -> None:
    if plan.status != "draft":
        raise HTTPException(status.HTTP_409_CONFLICT, "plan_not_draft")
    await session.execute(
        text(
            "UPDATE snacr.plan SET status = 'superseded' WHERE status = 'approved' "
            "AND coalesce(gouvernorat_code, 0) = coalesce(CAST(:g AS smallint), 0)"
        ),
        {"g": plan.gouvernorat_code},
    )
    plan.status = "approved"
    plan.approved_by = actor
    plan.approved_by_name = actor_name
    plan.approved_at = datetime.now(UTC)
    await session.flush()


# ---------------------------------------------------------------- damages (degat_forestieres, degat_Agriculteur)


async def crop_reference(session: AsyncSession) -> dict[str, tuple[str, str | None]]:
    """The reference list of crops lost: normalized label → (code, unit)."""
    rows = await session.execute(
        text("SELECT label_ar, code, unit FROM ref.item WHERE list_key = 'crop_loss' AND code IS NOT NULL")
    )
    return {domain.normalize(label): (code, unit) for label, code, unit in rows}


async def load_damages(
    session: AsyncSession, lines: list[damage.Line], kind: str, file_name: str | None, actor: str
) -> None:
    """Replace the damage lines of ``kind`` with those of the file (the Office exports the whole table)."""
    await session.execute(text("DELETE FROM snacr.damage WHERE kind = :k"), {"k": kind})
    if lines:
        await session.execute(
            text(
                "INSERT INTO snacr.damage (kind, source_key, seq_num, place_code, place_label, crop_code, crop_label, "
                "unit, value, file_name, imported_by) VALUES (:kind, :source_key, :seq_num, :place_code, "
                ":place_label, :crop_code, :crop_label, :unit, :value, :file_name, :actor)"
            ),
            [
                {
                    "kind": ln.kind, "source_key": ln.source_key, "seq_num": ln.seq_num, "place_code": ln.place_code,
                    "place_label": ln.place_label, "crop_code": ln.crop_code, "crop_label": ln.crop_label,
                    "unit": ln.unit, "value": ln.value, "file_name": file_name, "actor": actor,
                }
                for ln in lines
            ],
        )  # fmt: skip


async def damage_status(session: AsyncSession) -> list[dict[str, Any]]:
    """Each damage table: its lines, how many find their intervention in the archive, the years they fall in."""
    rows = await session.execute(
        text(
            """
            SELECT d.kind, count(*) AS lines, count(i.seq_num) AS matched,
                   max(d.file_name) AS file_name, max(d.imported_at) AS imported_at,
                   array_remove(array_agg(DISTINCT i.year), NULL) AS years
            FROM snacr.damage d
            LEFT JOIN LATERAL (SELECT seq_num, year FROM snacr.intervention WHERE seq_num = d.seq_num LIMIT 1) i
              ON true
            GROUP BY d.kind ORDER BY d.kind
            """
        )
    )
    return [
        {"kind": k, "lines": n, "matched": m, "file_name": f, "imported_at": at, "years": sorted(y or [])}
        for k, n, m, f, at, y in rows
    ]
