"""Places kept twice, linked to their map feature (Yamen 2026-11-18, data sync step 3).

A crisis shelter, a liaison body, a programme point and an institution card keep their own position, often of a place
the interactive map already holds. Linking the card to the feature (``feature_id``) makes the map the one source of
the place: the card takes the feature's position when linked, and follows it each time the mapping team moves it
(``follow_feature``), so the place is never drawn twice in two spots. The review list «ربط الأماكن» offers, for each
card not yet linked, the nearest visible feature within ``RADIUS_M``; the administrator links it or sets it aside.
"""

import uuid
from dataclasses import dataclass
from typing import Any, Literal

from sqlalchemy import select, text, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import Base, as_system
from app.modules.crisis.models import Shelter
from app.modules.geo.models import LayerFeature
from app.modules.liaison.models import Body
from app.modules.orgs.models import Organization
from app.modules.programmes.models import ProgrammePoint

Kind = Literal["shelter", "liaison_body", "programme_point", "org"]
State = Literal["suggested", "unlinked", "linked", "all"]
RADIUS_M = 150


@dataclass(frozen=True)
class Linkable:
    model: type[Base]
    table: str
    name: str


LINKABLE: dict[str, Linkable] = {
    "shelter": Linkable(Shelter, "crisis.shelter", "name"),
    "liaison_body": Linkable(Body, "liaison.body", "name"),
    "programme_point": Linkable(ProgrammePoint, "programme.point", "place_name"),
    "org": Linkable(Organization, "org.organization", "name"),
}

_STATE_SQL = {
    "suggested": "r.feature_id IS NULL AND s.id IS NOT NULL",
    "unlinked": "r.feature_id IS NULL",
    "linked": "r.feature_id IS NOT NULL",
    "all": "true",
}


async def review(session: AsyncSession, kind: str, state: str, limit: int) -> list[dict[str, Any]]:
    """The cards of a kind with their linked feature, or the nearest feature to link (national scope)."""
    spec = LINKABLE[kind]
    sql = text(
        f"""
        SELECT r.id, r.{spec.name} AS name,
               ST_Y(r.location::geometry) AS lat, ST_X(r.location::geometry) AS lon,
               r.feature_id, lf.name AS feature_name, ll.key AS feature_layer, ll.name AS feature_layer_name,
               s.id AS s_id, s.name AS s_name, s.key AS s_layer, s.layer_name AS s_layer_name, s.dist AS s_dist
        FROM {spec.table} r
        LEFT JOIN geo.layer_feature lf ON lf.id = r.feature_id
        LEFT JOIN geo.layer ll ON ll.id = lf.layer_id
        LEFT JOIN LATERAL (
            SELECT f.id, f.name, l.key, l.name AS layer_name, ST_Distance(f.location, r.location) AS dist
            FROM geo.layer_feature f JOIN geo.layer l ON l.id = f.layer_id
            WHERE r.feature_id IS NULL AND r.location IS NOT NULL AND NOT f.hidden AND l.deleted_at IS NULL
              AND ST_DWithin(f.location, r.location, :radius)
              AND NOT EXISTS (
                  SELECT 1 FROM sync.link_dismissal d
                  WHERE d.kind = :kind AND d.row_id = r.id AND d.feature_id = f.id
              )
            ORDER BY ST_Distance(f.location, r.location)
            LIMIT 1
        ) s ON true
        WHERE {_STATE_SQL[state]}
        ORDER BY s.dist NULLS LAST, r.{spec.name}
        LIMIT :limit
        """  # noqa: S608 - table and column names come from LINKABLE, never from the request
    )
    async with as_system(session):
        rows = (await session.execute(sql, {"radius": RADIUS_M, "kind": kind, "limit": limit})).mappings().all()
    return [
        {
            "kind": kind,
            "id": str(r["id"]),
            "name": r["name"],
            "lat": r["lat"],
            "lon": r["lon"],
            "feature": (
                {
                    "id": str(r["feature_id"]),
                    "name": r["feature_name"],
                    "layer": r["feature_layer"],
                    "layer_name": r["feature_layer_name"],
                    "distance_m": 0.0,
                }
                if r["feature_id"]
                else None
            ),
            "suggestion": (
                {
                    "id": str(r["s_id"]),
                    "name": r["s_name"],
                    "layer": r["s_layer"],
                    "layer_name": r["s_layer_name"],
                    "distance_m": round(float(r["s_dist"]), 1),
                }
                if r["s_id"]
                else None
            ),
        }
        for r in rows
    ]


async def link(session: AsyncSession, kind: str, row_id: uuid.UUID, feature_id: uuid.UUID | None) -> bool:
    """Link a card to a feature (it takes the feature's position at once), or unlink it. False when either is gone."""
    spec = LINKABLE[kind]
    model: Any = spec.model
    async with as_system(session):
        values: dict[str, Any] = {"feature_id": feature_id}
        if feature_id is not None:
            if await session.scalar(select(LayerFeature.id).where(LayerFeature.id == feature_id)) is None:
                return False
            values["location"] = select(LayerFeature.location).where(LayerFeature.id == feature_id).scalar_subquery()
        done = await session.execute(
            update(model).where(model.id == row_id).values(**values).execution_options(synchronize_session=False)
        )
    return bool(getattr(done, "rowcount", 0))


async def dismiss(session: AsyncSession, kind: str, row_id: uuid.UUID, feature_id: uuid.UUID, by: str | None) -> None:
    """Set a suggestion aside: the review list will offer the next nearest feature, or none."""
    async with as_system(session):
        await session.execute(
            text(
                "INSERT INTO sync.link_dismissal (kind, row_id, feature_id, by_name) VALUES (:k, :r, :f, :b)"
                " ON CONFLICT DO NOTHING"
            ),
            {"k": kind, "r": row_id, "f": feature_id, "b": by},
        )


async def follow_feature(session: AsyncSession, feature_id: uuid.UUID, location: object) -> int:
    """The mapping team moved a feature: every card linked to it takes the new position (each change is journaled,
    so the screens showing those cards reload through the change feed). Returns how many cards followed."""
    moved = 0
    async with as_system(session):
        for spec in LINKABLE.values():
            model: Any = spec.model
            done = await session.execute(
                update(model)
                .where(model.feature_id == feature_id)
                .values(location=location)
                .execution_options(synchronize_session=False)
            )
            moved += int(getattr(done, "rowcount", 0) or 0)
    return moved
