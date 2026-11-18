"""The field survey on the database (FS1, docs/phase-fs/design-fs.md): who surveys what, the server's computation after
every batch (merge, conflicts, proposal), the decisions on points and conflicts, the integrity check and publishing to
the interactive map as an ordinary layer.

The computation runs with the system scope (``as_system``), after the caller's own check: a phone of one gouvernorat
sends captures that change points and conflicts seen nationally.
"""

import uuid
from collections import defaultdict
from dataclasses import dataclass
from datetime import UTC, datetime
from typing import Any

from sqlalchemy import any_, delete, func, literal, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, Role
from app.modules.inventory.models import Agent
from app.modules.survey import domain
from app.modules.survey.models import Assignee, Capture, Conflict, Point, SurveyLayer, TeamMember

LOCK_KEY = 0x5F5E_0121
# Conflicts raised by an event (a withdrawal, a file changing a card), never drawn again by the computation.
EVENTS = ("withdrawn", "update")  # one computation at a time (pg_advisory_xact_lock)


def now() -> datetime:
    return datetime.now(UTC)


# ---------------------------------------------------------------- who


def is_admin(p: Principal) -> bool:
    """The system administrator with a national scope: creates, assigns, publishes and hides."""
    return p.is_staff and p.is_national and Role.SYSADMIN in p.roles


def works_on(p: Principal, layer: SurveyLayer) -> bool:
    """The administrator, or a member of the mapping team the layer was lent to (map, conflicts, approval, export)."""
    return is_admin(p) or (p.is_staff and p.subject in (layer.team or []))


async def layers_of_agent(session: AsyncSession, agent: Agent) -> list[tuple[SurveyLayer, list[str]]]:
    """The open layers an agent of the register surveys, and through what (by name, centre, gouvernorat, group)."""
    groups = set(await session.scalars(select(TeamMember.group_id).where(TeamMember.agent_id == agent.id)))
    conds = [Assignee.agent_id == agent.id, Assignee.gouvernorat_code == agent.gouvernorat_code]
    if agent.unit_id is not None:
        conds.append(Assignee.unit_id == agent.unit_id)
    if groups:
        conds.append(Assignee.group_id.in_(groups))
    rows = (
        await session.execute(
            select(SurveyLayer, Assignee.kind)
            .join(Assignee, Assignee.layer_id == SurveyLayer.id)
            .where(or_(*conds), SurveyLayer.status == "open")
            .order_by(SurveyLayer.name)
        )
    ).all()
    out: dict[uuid.UUID, tuple[SurveyLayer, list[str]]] = {}
    for layer, kind in rows:
        out.setdefault(layer.id, (layer, []))[1].append(kind)
    return list(out.values())


async def assigned_agents(session: AsyncSession, layer_id: uuid.UUID, limit: int = 500) -> list[uuid.UUID]:
    rows = list(await session.scalars(select(Assignee).where(Assignee.layer_id == layer_id)))
    ids: set[uuid.UUID] = {r.agent_id for r in rows if r.agent_id}
    units = [r.unit_id for r in rows if r.unit_id]
    govs = [r.gouvernorat_code for r in rows if r.gouvernorat_code]
    groups = [r.group_id for r in rows if r.group_id]
    if units:
        ids |= set(await session.scalars(select(Agent.id).where(Agent.unit_id.in_(units)).limit(limit)))
    if govs:
        ids |= set(await session.scalars(select(Agent.id).where(Agent.gouvernorat_code.in_(govs)).limit(limit)))
    if groups:
        ids |= set(await session.scalars(select(TeamMember.agent_id).where(TeamMember.group_id.in_(groups))))
    return sorted(ids)[:limit]


# ---------------------------------------------------------------- the computation


def usable(c: Capture) -> bool:
    return c.status == "ok" or (c.status == "weak" and c.weak_decision == "accepted")


async def _next_number(session: AsyncSession, layer_id: uuid.UUID) -> int:
    n = await session.scalar(select(func.coalesce(func.max(Point.number), 0)).where(Point.layer_id == layer_id))
    return int(n or 0)


async def _locate(session: AsyncSession, points: list[Point]) -> None:
    """The gouvernorat and the delegation of each point (the administrative division is a fixed reference)."""
    if not points:
        return
    found = await session.execute(
        text(
            """
            SELECT t.i,
                   (SELECT g.code FROM geo.gouvernorat g
                     WHERE ST_Intersects(g.boundary, ST_SetSRID(ST_MakePoint(t.lon, t.lat), 4326)) LIMIT 1),
                   (SELECT d.id FROM geo.delegation d
                     WHERE d.boundary IS NOT NULL
                       AND ST_Intersects(d.boundary, ST_SetSRID(ST_MakePoint(t.lon, t.lat), 4326)) LIMIT 1)
            FROM unnest(CAST(:lons AS float8[]), CAST(:lats AS float8[])) WITH ORDINALITY AS t(lon, lat, i)
            """
        ),
        {"lons": [p.lon for p in points], "lats": [p.lat for p in points]},
    )
    for i, g, d in found.all():
        points[i - 1].gouvernorat_code = g
        points[i - 1].delegation_id = d


async def recompute(session: AsyncSession, layer_ids: set[uuid.UUID]) -> None:
    """Merge the captures of these layers again, then draw the conflicts of every layer. Deterministic: the same
    captures and decisions give the same points (a new point keeps its row through the capture it grew from)."""
    await session.execute(text("SELECT pg_advisory_xact_lock(:k)"), {"k": LOCK_KEY})
    for layer_id in sorted(layer_ids):
        layer = await session.get(SurveyLayer, layer_id)
        if layer is not None:
            await _merge_layer(session, layer)
    await session.flush()
    await draw_conflicts(session)


async def _merge_layer(session: AsyncSession, layer: SurveyLayer) -> None:
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id)))
    point_ids = [p.id for p in points]
    caps = list(
        await session.scalars(
            select(Capture)
            .where(or_(Capture.layer_id == layer.id, Capture.point_id.in_(point_ids or [uuid.uuid4()])))
            .order_by(Capture.captured_at, Capture.received_at, Capture.id)
        )
    )
    locked = [p for p in points if p.locked]
    locked_ids = {p.id for p in locked}
    unlocked_by_seed = {p.seed_capture_id: p for p in points if not p.locked}
    pinned: dict[uuid.UUID, list[Capture]] = defaultdict(list)
    free: list[Capture] = []
    for c in caps:
        if c.pinned and c.point_id in locked_ids:
            if usable(c):
                pinned[c.point_id].append(c)
            continue
        if c.pinned:
            # Pinned to a point that is no longer locked (cannot happen through the API): free it.
            c.pinned = False
        if c.layer_id != layer.id:
            continue  # pinned elsewhere once; follows its own layer
        if usable(c):
            free.append(c)
        else:
            c.point_id = None

    def cap(c: Capture) -> domain.Cap:
        return domain.Cap(c.id, c.lat, c.lon, c.accuracy_m, c.subject)

    pts: list[domain.Pt] = []
    gone: list[Point] = []
    for p in locked:
        fixed = p.state == "approved" or p.origin != "field" or p.place_fixed
        mine = pinned.get(p.id, [])
        if not fixed and not mine:
            gone.append(p)  # a point a decision split off whose captures were all withdrawn
            continue
        pt = domain.Pt(str(p.id), p.lat, p.lon, fixed=fixed, target=p.state != "rejected")
        for c in mine:
            pt.add(cap(c))
        pts.append(pt)
    merged = domain.merge(pts, [cap(c) for c in free], layer.radius_m)
    by_id = {c.id: c for c in caps}
    rows = {str(p.id): p for p in locked}
    used_seeds: set[uuid.UUID] = set()
    number = await _next_number(session, layer.id)
    changed: list[Point] = []
    for pt in merged:
        mine_caps = [by_id[c.id] for c in pt.caps]
        if pt.key.startswith("seed:"):
            seed = uuid.UUID(pt.key[5:])
            row = unlocked_by_seed.get(seed)
            if row is None:
                number += 1
                row = Point(
                    layer_id=layer.id,
                    number=number,
                    origin="field",
                    seed_capture_id=seed,
                    lat=pt.lat,
                    lon=pt.lon,
                    state="proposed",
                    locked=False,
                )
                session.add(row)
                await session.flush()
            used_seeds.add(seed)
            row.values, _ = domain.merged_values([c.values for c in mine_caps], layer.fields)
        else:
            row = rows[pt.key]
        if not pt.fixed and (row.lat, row.lon) != (pt.lat, pt.lon):
            row.lat, row.lon = pt.lat, pt.lon
            changed.append(row)
        if mine_caps:
            row.accuracy_m = min(c.accuracy_m for c in mine_caps)
        row.updated_at = now()
        for c in mine_caps:
            c.point_id = row.id
    for old_seed, old_row in unlocked_by_seed.items():
        if old_seed not in used_seeds:
            gone.append(old_row)
    for row in gone:
        await session.delete(row)
    await session.flush()
    await _locate(
        session,
        [p for p in changed if p not in gone]
        + [p for p in points if p.gouvernorat_code is None and p not in gone and p not in changed],
    )


async def draw_conflicts(session: AsyncSession) -> None:
    layers = {lay.id: lay for lay in await session.scalars(select(SurveyLayer))}
    points = list(await session.scalars(select(Point)))
    found: dict[str, dict[str, Any]] = {}
    for f in domain.pair_conflicts(
        [
            domain.P(
                p.id,
                p.layer_id,
                p.lat,
                p.lon,
                layers[p.layer_id].radius_m,
                p.state,
                p.locked,
                p.number,
                p.created_at.timestamp() if p.created_at else 0.0,
            )
            for p in points
        ]
    ):
        found[f.key] = {
            "kind": f.kind,
            "layer_id": f.layer,
            "point_id": f.point,
            "other_point_id": f.other,
            "distance_m": f.distance_m,
        }
    weak = await session.scalars(select(Capture).where(Capture.status == "weak", Capture.weak_decision.is_(None)))
    for c in weak:
        found[f"weak:{c.id}"] = {
            "kind": "weak",
            "layer_id": c.layer_id,
            "capture_id": c.id,
            "distance_m": c.accuracy_m,
            "detail": {"limit_m": layers[c.layer_id].accuracy_m},
        }
    by_point: dict[uuid.UUID, list[Capture]] = defaultdict(list)
    for c in await session.scalars(select(Capture).where(Capture.point_id.is_not(None))):
        if usable(c) and c.point_id is not None:
            by_point[c.point_id].append(c)
    for p in points:
        if p.state != "proposed" or p.locked:
            continue
        _, differ = domain.merged_values([c.values for c in by_point.get(p.id, [])], layers[p.layer_id].fields)
        if differ:
            found[f"diff:{p.id}"] = {
                "kind": "diff",
                "layer_id": p.layer_id,
                "point_id": p.id,
                "detail": {"fields": differ},
            }
    existing = {c.key: c for c in await session.scalars(select(Conflict))}
    for key, old_conflict in existing.items():
        if old_conflict.status == "open" and old_conflict.kind not in EVENTS and key not in found:
            await session.delete(old_conflict)
    for key, row in found.items():
        old = existing.get(key)
        if old is None:
            session.add(Conflict(key=key, **row))
        elif old.status == "open":
            old.distance_m = row.get("distance_m")
            old.point_id = row.get("point_id", old.point_id)
            old.other_point_id = row.get("other_point_id", old.other_point_id)
            old.layer_id = row["layer_id"]
            old.detail = row.get("detail", {})
    await session.flush()


# ---------------------------------------------------------------- decisions


async def pin(session: AsyncSession, point: Point) -> list[Capture]:
    caps = list(await session.scalars(select(Capture).where(Capture.point_id == point.id)))
    for c in caps:
        c.pinned = True
    point.locked = True
    return caps


def decided(point: Point, by: str | None, state: str | None = None) -> None:
    if state:
        point.state = state
    point.decided_by_name = by
    point.decided_at = now()
    point.updated_at = now()


async def settle(session: AsyncSession, conflict: Conflict, resolution: str, by: str | None) -> None:
    conflict.status = "resolved"
    conflict.resolution = resolution
    conflict.resolved_by_name = by
    conflict.resolved_at = now()


async def split(
    session: AsyncSession, point: Point, layer: SurveyLayer, groups: list[list[uuid.UUID]], by: str | None
) -> list[Point]:
    """One point into two or more: the first group stays, every other group becomes a point of its own; they are
    kept apart from then on (locked), and a new capture joins the nearest."""
    caps = {c.id: c for c in await session.scalars(select(Capture).where(Capture.point_id == point.id))}
    listed = [i for g in groups for i in g]
    if (
        len(groups) < 2
        or any(not g for g in groups)
        or sorted(listed) != sorted(caps)
        or len(set(listed)) != len(listed)
    ):
        raise ValueError("groups_must_cover_the_captures")
    number = await _next_number(session, point.layer_id)
    out = [point]
    for i, g in enumerate(groups):
        rows = [caps[c] for c in g]
        if i == 0:
            target = point
        else:
            number += 1
            target = Point(
                layer_id=point.layer_id,
                number=number,
                origin="field",
                seed_capture_id=rows[0].id,
                lat=rows[0].lat,
                lon=rows[0].lon,
                state="proposed",
            )
            session.add(target)
            await session.flush()
            out.append(target)
        good = [c for c in rows if usable(c)] or rows
        target.lat, target.lon, target.accuracy_m = domain.place(
            [domain.Cap(c.id, c.lat, c.lon, c.accuracy_m, c.subject) for c in good]
        )
        target.values, _ = domain.merged_values([c.values for c in good], layer.fields)
        target.locked = True
        decided(target, by)
        for c in rows:
            c.point_id = target.id
            c.pinned = True
    await _locate(session, out)
    return out


async def merge_points(
    session: AsyncSession, points: list[Point], layer: SurveyLayer, at: uuid.UUID | None, by: str | None
) -> Point:
    """Two points or more of one layer into one, even beyond the radius: the place is the weighted mean of their
    captures (or their mean), or the place of the point chosen."""
    keep = next((p for p in points if p.id == at), None) or min(points, key=lambda p: p.number)
    keep.place_fixed = at is not None
    caps: list[Capture] = []
    for p in points:
        caps += list(await session.scalars(select(Capture).where(Capture.point_id == p.id)))
    good = [c for c in caps if usable(c)]
    if at is None:
        if good:
            keep.lat, keep.lon, keep.accuracy_m = domain.place(
                [domain.Cap(c.id, c.lat, c.lon, c.accuracy_m, c.subject) for c in good]
            )
        else:
            keep.lat = sum(p.lat for p in points) / len(points)
            keep.lon = sum(p.lon for p in points) / len(points)
    values, _ = domain.merged_values([c.values for c in good], layer.fields)
    keep.values = {**values, **(keep.values or {})}
    if any(p.state == "approved" for p in points):
        keep.state = "approved"
    for c in caps:
        c.point_id = keep.id
        c.pinned = True
    keep.locked = True
    decided(keep, by)
    for p in points:
        if p.id != keep.id:
            await session.execute(
                delete(Conflict).where(or_(Conflict.point_id == p.id, Conflict.other_point_id == p.id))
            )
            await session.delete(p)
    await session.flush()
    await _locate(session, [keep])
    return keep


# ---------------------------------------------------------------- the integrity check


@dataclass
class Check:
    key: str
    ok: bool
    blocking: bool
    detail: dict[str, Any]


async def integrity(session: AsyncSession, layer: SurveyLayer) -> list[Check]:
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id)))
    live = [p for p in points if p.state != "rejected"]
    approved = [p for p in points if p.state == "approved"]
    open_conflicts = int(
        await session.scalar(
            select(func.count(Conflict.id)).where(Conflict.layer_id == layer.id, Conflict.status == "open")
        )
        or 0
    )
    pending = sum(1 for p in points if p.state == "proposed")
    close: tuple[float, int, int] | None = None
    too_close = 0
    for i, p in enumerate(live):
        for q in live[i + 1 :]:
            d = domain.distance_m(p.lat, p.lon, q.lat, q.lon)
            if close is None or d < close[0]:
                close = (d, p.number, q.number)
            if d <= layer.radius_m and not (p.locked and q.locked):
                too_close += 1
    outside = [p.number for p in approved if layer.area and p.gouvernorat_code not in layer.area]
    agents: dict[uuid.UUID, set[str]] = defaultdict(set)
    weak_kept = 0
    for c in await session.scalars(select(Capture).where(Capture.point_id.in_([p.id for p in approved] or [None]))):
        if usable(c) and c.point_id is not None:
            agents[c.point_id].add(c.subject)
            weak_kept += c.status == "weak"
    worst = max((p.accuracy_m or 0 for p in approved), default=0)
    two = sum(1 for p in approved if len(agents[p.id]) >= 2)
    missing = [p.number for p in approved if domain.missing_required(layer.fields, p.values or {})]
    near_published = await _near_published(session, layer, approved)
    return [
        Check("conflicts", open_conflicts == 0, True, {"open": open_conflicts}),
        Check(
            "decided",
            pending == 0,
            True,
            {"approved": len(approved), "rejected": len(points) - len(live), "pending": pending},
        ),
        Check(
            "spacing",
            too_close == 0,
            True,
            {"too_close": too_close, "radius_m": layer.radius_m, "closest_m": round(close[0]) if close else None},
        ),
        Check("area", not outside, True, {"outside": outside[:20], "area": layer.area}),
        Check(
            "accuracy",
            worst <= layer.accuracy_m,
            False,
            {"worst_m": round(worst, 1), "limit_m": layer.accuracy_m, "weak_accepted": weak_kept},
        ),
        Check("confirmation", two == len(approved), False, {"two_or_more": two, "approved": len(approved)}),
        Check("fields", not missing, False, {"missing": missing[:20]}),
        Check("campaign", layer.status == "closed", False, {"status": layer.status}),
        Check("published_layers", not near_published, False, {"near": near_published[:20]}),
    ]


async def _near_published(session: AsyncSession, layer: SurveyLayer, approved: list[Point]) -> list[dict[str, Any]]:
    """Approved points within the radius of a place of another published layer of the map (a warning)."""
    if not approved:
        return []
    own = layer.target_layer_key or layer.source_layer_key or ""
    rows = await session.execute(
        text(
            """
            SELECT t.n, l.key, f.name, ST_Distance(f.location,
                   CAST(ST_SetSRID(ST_MakePoint(t.lon, t.lat), 4326) AS geography)) AS d
            FROM unnest(CAST(:ns AS int[]), CAST(:lons AS float8[]), CAST(:lats AS float8[])) AS t(n, lon, lat)
            JOIN geo.layer_feature f ON ST_DWithin(f.location,
                   CAST(ST_SetSRID(ST_MakePoint(t.lon, t.lat), 4326) AS geography), :r)
            JOIN geo.layer l ON l.id = f.layer_id
            WHERE l.key <> :own AND l.enabled AND l.deleted_at IS NULL AND NOT f.hidden
            ORDER BY d LIMIT 50
            """
        ),
        {
            "ns": [p.number for p in approved],
            "lons": [p.lon for p in approved],
            "lats": [p.lat for p in approved],
            "r": float(layer.radius_m),
            "own": own,
        },
    )
    return [{"number": n, "layer": k, "name": name, "distance_m": round(d)} for n, k, name, d in rows.all()]


# ---------------------------------------------------------------- data sync (Yamen 2026-11-17)


async def on_mapping_team(session: AsyncSession, p: Principal, layer_key: str) -> bool:
    """A member of the mapping team of a survey of this map layer (national scope): corrects its cards by hand, as the
    system administrator does. Only they and the administrator change a card; the field proposes."""
    if not (p.is_staff and p.is_national):
        return False
    found = await session.scalar(
        select(SurveyLayer.id).where(
            or_(SurveyLayer.source_layer_key == layer_key, SurveyLayer.target_layer_key == layer_key),
            literal(p.subject) == any_(SurveyLayer.team),
        )
    )
    return found is not None


async def follow_source(
    session: AsyncSession,
    layer_key: str,
    ref: str,
    values: dict[str, Any],
    lat: float,
    lon: float,
    by: str | None,
) -> int:
    """A place of a map layer was corrected: the survey points called up from it take its card and position, and keep
    when and by whom, so the survey teams see it approved and up to date instead of capturing it again. Returns how
    many points followed."""
    surveys = select(SurveyLayer.id).where(
        or_(SurveyLayer.source_layer_key == layer_key, SurveyLayer.target_layer_key == layer_key)
    )
    points = (await session.scalars(select(Point).where(Point.layer_id.in_(surveys), Point.feature_ref == ref))).all()
    now = datetime.now(UTC)
    for point in points:
        point.values = {**(point.values or {}), **values}
        point.lat, point.lon = lat, lon
        point.source_synced_at, point.source_synced_by = now, by
        point.updated_at = now
    return len(points)
