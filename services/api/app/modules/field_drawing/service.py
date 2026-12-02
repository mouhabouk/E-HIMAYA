"""The shared intervention field map, OS26 (Yamen 2026-11-19; additions/41-field-map/plan.md).

One map per intervention, on which the field commander, the team leaders and the head of the regional room draw the
civil-protection symbols (the list the system administrator sets), seen live by every surface that shows the
intervention (the incident file, the field app, the central room's big screen and the interactive map's layer
«خرائط التدخلات الجارية»). Nothing is copied from the other ideas:

* the vehicles and the roll-call teams drawn on it are the layers «آخر موقع للآليات» and «فرق نداء الحضور»
  (``ops.field_map``), for whoever sees them there;
* a team inside a hot zone drawn on the map whose team is not in the roll call (OS7) is an alert for its leader, the
  commander and the room, computed when the map is read (the phones and the boards poll it, as the roll call does);
* the marks of the dangerous addresses (OS8) are the warnings of the intervention, each with the drawn area it is in;
  a drawn danger zone may be proposed as a dangerous address, pending until the room reviews it;
* the coverage the committed vehicles leave (OS3) is read by the screens from the live coverage itself.

A closed intervention freezes its map in the database (``ops.field_drawing_frozen``, migration 0139).
"""

import uuid
from collections.abc import Sequence
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import cast, func, select
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.core.security import Principal, Role
from app.modules.address_warnings import schemas as aw_schemas
from app.modules.address_warnings import service as aw
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.field_drawing import schemas
from app.modules.field_drawing.models import Drawing, Event, Symbol
from app.modules.ops import field_map
from app.modules.ops.field_map import Point
from app.modules.ops.models import Assignment, CrewPosition, Incident, Resource
from app.modules.par.models import Team

AXIS = "idea.field_drawing"
PAGE = "field_drawing"
DRAW = "field_drawing.add"
PROPOSE = "field_drawing.propose"
LAYER = "map.field_drawings"
CREW_TAB = "field_missions.field_drawing"
#: Who draws by default (Yamen 2026-11-19, question 2): the field commander, the team leader and the head of the
#: regional room; everyone else who sees the intervention watches. The administrator grants or hides it.
DRAW_ROLES = frozenset({Role.FIELD_COMMANDER, Role.TEAM_LEADER, Role.OPS_MANAGER})
CLOSED = ("closed", "merged", "dissolved")
#: A position older than this is not where the team is now.
FRESH = timedelta(minutes=30)
#: A mark of a dangerous address this close to a drawn area counts as inside it.
NEAR_M = 30.0


def now() -> datetime:
    return datetime.now(UTC)


def _name(principal: Principal) -> str | None:
    return audit.name_of(principal)


def frozen(incident: Incident) -> bool:
    return incident.status in CLOSED


def _closed(incident: Incident) -> None:
    if frozen(incident):
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")


# ---------------------------------------------------------------- the symbols


def symbol_out(s: Symbol) -> schemas.SymbolOut:
    return schemas.SymbolOut(
        key=s.key,
        name_ar=s.name_ar,
        name_fr=s.name_fr,
        name_en=s.name_en,
        colour=s.colour,
        shape=s.shape,
        counted=s.counted,
        hot=s.hot,
        position=s.position,
        active=s.active,
    )


async def symbols(session: AsyncSession, *, active_only: bool = False) -> list[Symbol]:
    query = select(Symbol).order_by(Symbol.position, Symbol.key)
    if active_only:
        query = query.where(Symbol.active)
    return list(await session.scalars(query))


async def save_symbol(
    session: AsyncSession, principal: Principal, key: str, body: schemas.SymbolIn, *, new: bool
) -> schemas.SymbolOut:
    s = await session.get(Symbol, key)
    if new and s is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "symbol_exists")
    if not new and s is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if s is not None and s.shape != body.shape:
        used = await session.scalar(select(func.count()).select_from(Drawing).where(Drawing.symbol == key))
        if used:
            raise HTTPException(status.HTTP_409_CONFLICT, "symbol_in_use")
    if s is None:
        s = Symbol(key=key)
        session.add(s)
    for field in ("name_ar", "name_fr", "name_en", "colour", "shape", "counted", "hot", "position", "active"):
        setattr(s, field, getattr(body, field))
    s.updated_at, s.updated_by_name = now(), _name(principal)
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="field_drawing.symbol",
        target=f"field_symbol:{key}",
        details={"new": new, "active": body.active},
    )
    return symbol_out(s)


# ---------------------------------------------------------------- the drawings


_GEOJSON = func.ST_AsGeoJSON(Drawing.shape, 7)
_LENGTH = func.ST_Length(Drawing.shape)
_AREA = func.ST_Area(Drawing.shape)
_PERIMETER = func.ST_Perimeter(Drawing.shape)


def _geojson(value: Any) -> dict[str, Any]:
    import json

    return json.loads(value) if isinstance(value, str) else dict(value)


def drawing_out(
    d: Drawing, geo: Any, length: float | None, area: float | None, perimeter: float | None, subject: str | None
) -> schemas.DrawingOut:
    geometry = _geojson(geo)
    kind = geometry.get("type")
    return schemas.DrawingOut(
        id=d.id,
        client_uid=d.client_uid,
        incident_id=d.incident_id,
        symbol=d.symbol,
        geometry=geometry,
        text=d.text,
        count=d.count,
        by_kind=d.by_kind,
        by_name=d.by_name,
        drawn_at=d.drawn_at,
        created_at=d.created_at,
        updated_at=d.updated_at,
        late=d.late,
        aw_marker_id=d.aw_marker_id,
        version=d.version,
        mine=subject is not None and d.by_subject == subject,
        length_m=round(float(length), 1) if kind == "LineString" and length is not None else None,
        area_m2=round(float(area), 1) if kind == "Polygon" and area is not None else None,
        perimeter_m=round(float(perimeter), 1) if kind == "Polygon" and perimeter is not None else None,
    )


async def drawings(
    session: AsyncSession, incident_ids: Sequence[uuid.UUID], subject: str | None = None
) -> list[schemas.DrawingOut]:
    if not incident_ids:
        return []
    rows = await session.execute(
        select(Drawing, _GEOJSON, _LENGTH, _AREA, _PERIMETER)
        .where(Drawing.incident_id.in_(incident_ids), Drawing.deleted_at.is_(None))
        .order_by(Drawing.drawn_at, Drawing.created_at)
    )
    return [drawing_out(d, geo, length, area, per, subject) for d, geo, length, area, per in rows]


async def _one(session: AsyncSession, drawing_id: uuid.UUID, subject: str | None) -> schemas.DrawingOut:
    row = (
        await session.execute(select(Drawing, _GEOJSON, _LENGTH, _AREA, _PERIMETER).where(Drawing.id == drawing_id))
    ).one()
    d, geo, length, area, per = row
    return drawing_out(d, geo, length, area, per, subject)


def _shape(geometry: schemas.FieldGeometry) -> Any:
    import json

    return func.ST_GeogFromText(
        func.ST_AsText(func.ST_SetSRID(func.ST_GeomFromGeoJSON(json.dumps(geometry.model_dump())), 4326))
    )


async def _symbol(session: AsyncSession, key: str, geometry: schemas.FieldGeometry | None) -> Symbol:
    s = await session.get(Symbol, key)
    if s is None or not s.active:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_symbol")
    if geometry is not None and geometry.shape != s.shape:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "wrong_shape")
    return s


def _event(d: Drawing, kind: str, by_name: str | None, shape: Any = None) -> Event:
    return Event(
        drawing_id=d.id,
        incident_id=d.incident_id,
        gouvernorat_code=d.gouvernorat_code,
        at=now(),
        kind=kind,
        symbol=d.symbol,
        shape=shape,
        text=d.text,
        count=d.count,
        by_name=by_name,
    )


async def create(
    session: AsyncSession,
    principal: Principal,
    incident: Incident,
    body: schemas.DrawingIn,
    *,
    by_kind: str,
    assignment_id: uuid.UUID | None = None,
    device_id: uuid.UUID | None = None,
) -> schemas.DrawingOut:
    """A symbol drawn. Sent again with the same ``client_uid`` (the phone's queue), the stored one is returned. A
    drawing the phone made before the intervention was closed and sends after it is kept and marked late; anything else
    on a closed intervention is refused (409 ``closed_record``)."""
    async with as_system(session):
        known = await session.scalar(select(Drawing).where(Drawing.client_uid == body.client_uid))
        if known is not None:
            if known.incident_id != incident.id:
                raise HTTPException(status.HTTP_409_CONFLICT, "client_uid_reused")
            return await _one(session, known.id, principal.subject)
        drawn_at = min(body.drawn_at or now(), now())
        if frozen(incident) and not (by_kind == "crew" and incident.closed_at and drawn_at <= incident.closed_at):
            raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
        symbol = await _symbol(session, body.symbol, body.geometry)
        shape = _shape(body.geometry)
        d = Drawing(
            incident_id=incident.id,
            gouvernorat_code=incident.gouvernorat_code,
            symbol=symbol.key,
            shape=shape,
            text=(body.text or "").strip() or None,
            count=body.count if symbol.counted else None,
            by_kind=by_kind,
            by_subject=principal.subject,
            by_name=_name(principal),
            assignment_id=assignment_id,
            device_id=device_id,
            drawn_at=drawn_at,
            client_uid=body.client_uid,
        )
        session.add(d)
        await session.flush()
        await session.refresh(d)
        session.add(_event(d, "add", d.by_name, shape))
        await session.flush()
        out = await _one(session, d.id, principal.subject)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="field_drawing.add",
        target=f"field_drawing:{d.id}",
        details={"incident_id": str(incident.id), "symbol": d.symbol, "late": d.late},
        gouvernorats=[incident.gouvernorat_code] if incident.gouvernorat_code else None,
    )
    return out


async def load(session: AsyncSession, drawing_id: uuid.UUID) -> Drawing:
    async with as_system(session):
        d = await session.get(Drawing, drawing_id, with_for_update=True)
    if d is None or d.deleted_at is not None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return d


async def patch(
    session: AsyncSession, principal: Principal, incident: Incident, d: Drawing, body: schemas.DrawingPatch
) -> schemas.DrawingOut:
    _closed(incident)
    if body.version != d.version:
        raise HTTPException(status.HTTP_409_CONFLICT, "stale")
    symbol = await _symbol(session, d.symbol, body.geometry)
    async with as_system(session):
        shape = None
        if body.geometry is not None:
            shape = _shape(body.geometry)
            d.shape = shape
        if "text" in body.model_fields_set:
            d.text = (body.text or "").strip() or None
        if "count" in body.model_fields_set and symbol.counted:
            d.count = body.count
        d.updated_at, d.version = now(), d.version + 1
        await session.flush()
        current = select(Drawing.shape).where(Drawing.id == d.id).scalar_subquery()
        session.add(_event(d, "edit", _name(principal), shape if shape is not None else current))
        await session.flush()
        out = await _one(session, d.id, principal.subject)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="field_drawing.edit",
        target=f"field_drawing:{d.id}",
        details={"incident_id": str(incident.id), "symbol": d.symbol},
        gouvernorats=[incident.gouvernorat_code] if incident.gouvernorat_code else None,
    )
    return out


async def delete(session: AsyncSession, principal: Principal, incident: Incident, d: Drawing) -> None:
    """Removed from the map; the row and its history stay (the replay and the report)."""
    _closed(incident)
    async with as_system(session):
        d.deleted_at, d.deleted_by_name = now(), _name(principal)
        d.version += 1
        await session.flush()
        session.add(_event(d, "delete", d.deleted_by_name))
        await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="field_drawing.delete",
        target=f"field_drawing:{d.id}",
        details={"incident_id": str(incident.id), "symbol": d.symbol},
        gouvernorats=[incident.gouvernorat_code] if incident.gouvernorat_code else None,
    )


async def history(session: AsyncSession, incident: Incident) -> list[schemas.FieldEventOut]:
    async with as_system(session):
        rows = await session.execute(
            select(Event, func.ST_AsGeoJSON(Event.shape, 7))
            .where(Event.incident_id == incident.id)
            .order_by(Event.at, Event.id)
        )
    return [
        schemas.FieldEventOut(
            id=e.id,
            drawing_id=e.drawing_id,
            at=e.at,
            kind=e.kind,
            symbol=e.symbol,
            geometry=_geojson(geo) if geo is not None else None,
            text=e.text,
            count=e.count,
            by_name=e.by_name,
        )
        for e, geo in rows
    ]


# ---------------------------------------------------------------- the hot zones and the roll call (OS7)


def _lat(col: Any) -> Any:
    return func.ST_Y(cast(col, Geometry))


def _lon(col: Any) -> Any:
    return func.ST_X(cast(col, Geometry))


async def alerts(
    session: AsyncSession, incident: Incident, mine: uuid.UUID | None = None, at: datetime | None = None
) -> list[schemas.FieldAlertOut]:
    """The teams of the intervention whose last position (the leader's phone, under 30 minutes old) is inside a hot
    zone drawn on the map while their team is not in the roll call (Yamen 2026-11-19, question 3: the leader, the
    commander and the room are alerted together)."""
    if frozen(incident):
        return []
    at = at or now()
    async with as_system(session):
        hot = (
            select(Drawing.id, Drawing.text, Drawing.shape)
            .join(Symbol, Symbol.key == Drawing.symbol)
            .where(Drawing.incident_id == incident.id, Drawing.deleted_at.is_(None), Symbol.hot)
            .subquery()
        )
        last = (
            select(
                CrewPosition.assignment_id,
                CrewPosition.at,
                CrewPosition.location,
            )
            .where(CrewPosition.incident_id == incident.id, CrewPosition.at >= at - FRESH)
            .order_by(CrewPosition.assignment_id, CrewPosition.at.desc())
            .ext(distinct_on(CrewPosition.assignment_id))
            .subquery()
        )
        in_roll_call = select(Team.assignment_id).where(Team.incident_id == incident.id, Team.out_at.is_(None))
        rows = await session.execute(
            select(
                Assignment.id,
                Assignment.resource_id,
                Resource.label,
                hot.c.id,
                hot.c.text,
                last.c.at,
                _lat(last.c.location),
                _lon(last.c.location),
            )
            .join(last, last.c.assignment_id == Assignment.id)
            .join(hot, func.ST_Covers(hot.c.shape, last.c.location))
            .outerjoin(Resource, Resource.id == Assignment.resource_id)
            .where(
                Assignment.incident_id == incident.id,
                Assignment.released_at.is_(None),
                Assignment.cancelled_at.is_(None),
                Assignment.id.not_in(in_roll_call),
            )
            .order_by(last.c.at)
        )
    seen: set[uuid.UUID] = set()
    out: list[schemas.FieldAlertOut] = []
    for assignment_id, resource_id, label, zone_id, zone_text, fix_at, lat, lon in rows:
        if assignment_id in seen:
            continue
        seen.add(assignment_id)
        out.append(
            schemas.FieldAlertOut(
                assignment_id=assignment_id,
                resource_id=resource_id,
                label=label or "—",
                zone_id=zone_id,
                zone_text=zone_text,
                at=fix_at,
                location=Point(lat=float(lat), lon=float(lon)),
                mine=assignment_id == mine,
            )
        )
    return out


# ---------------------------------------------------------------- the dangerous addresses (OS8)


async def warnings(session: AsyncSession, incident: Incident, *, team: bool) -> list[schemas.FieldWarningOut]:
    """The warnings of the intervention (the OS8 rules: radius of the category, the team's view) and the drawn area
    (hot or warm zone, perimeter, sector) each mark is inside or within 30 m of."""
    found = await aw.warnings(session, incident, team=team)
    if not found.items:
        return []
    async with as_system(session):
        areas = (
            await session.execute(
                select(Drawing.id, func.ST_AsText(Drawing.shape))
                .where(
                    Drawing.incident_id == incident.id,
                    Drawing.deleted_at.is_(None),
                    func.GeometryType(cast(Drawing.shape, Geometry)) == "POLYGON",
                )
                .order_by(Drawing.drawn_at)
            )
        ).all()
        inside: dict[uuid.UUID, uuid.UUID] = {}
        for w in found.items:
            for area_id, wkt in areas:
                hit = await session.scalar(
                    select(
                        func.ST_DWithin(
                            func.ST_GeogFromText(wkt),
                            func.ST_GeogFromText(f"SRID=4326;POINT({w.location.lon} {w.location.lat})"),
                            NEAR_M,
                        )
                    )
                )
                if hit:
                    inside[w.marker_id] = area_id
                    break
    return [
        schemas.FieldWarningOut(
            marker_id=w.marker_id,
            category=w.category,
            category_name=w.category_name,
            address=w.address,
            description=w.description,
            location=Point(lat=w.location.lat, lon=w.location.lon),
            distance_m=w.distance_m,
            critical=w.critical,
            personal=w.personal,
            inside=inside.get(w.marker_id),
        )
        for w in found.items
    ]


async def propose(
    session: AsyncSession, principal: Principal, incident: Incident, d: Drawing, body: schemas.ProposeIn
) -> schemas.DrawingOut:
    """A drawn danger zone proposed as a dangerous address at its centre: pending until the room reviews it (OS8)."""
    _closed(incident)
    symbol = await session.get(Symbol, d.symbol)
    if symbol is None or symbol.shape != "area":
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "area_only")
    if d.aw_marker_id is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_proposed")
    async with as_system(session):
        centre = (
            await session.execute(
                select(
                    func.ST_Y(func.ST_Centroid(cast(Drawing.shape, Geometry))),
                    func.ST_X(func.ST_Centroid(cast(Drawing.shape, Geometry))),
                ).where(Drawing.id == d.id)
            )
        ).one()
    marker = await aw.propose(
        session,
        principal,
        incident,
        aw_schemas.ProposalIn(
            category=body.category,
            description=body.description,
            address=body.address,
            location=aw_schemas.LocationIn(lat=float(centre[0]), lon=float(centre[1])),
        ),
    )
    async with as_system(session):
        d.aw_marker_id, d.updated_at, d.version = marker.id, now(), d.version + 1
        await session.flush()
        return await _one(session, d.id, principal.subject)


# ---------------------------------------------------------------- the whole map


async def can(principal: Principal, key: str) -> bool:
    seen_as = await features.as_for(principal, key)
    return seen_as is not None and bool(seen_as.roles & DRAW_ROLES)


def incident_out(incident: Incident, centroid: tuple[float | None, float | None] | None) -> schemas.FieldIncidentOut:
    lat, lon = centroid if centroid else (None, None)
    point = Point(lat=float(lat), lon=float(lon)) if lat is not None and lon is not None else None
    return schemas.FieldIncidentOut(
        id=incident.id,
        title=incident.title,
        category=incident.category,
        status=incident.status,
        gouvernorat_code=incident.gouvernorat_code,
        centroid=point,
        closed_at=incident.closed_at,
        frozen=frozen(incident),
    )


async def _centroid(session: AsyncSession, incident: Incident) -> tuple[float | None, float | None]:
    async with as_system(session):
        row = (
            await session.execute(
                select(_lat(Incident.centroid), _lon(Incident.centroid)).where(Incident.id == incident.id)
            )
        ).one()
    return row[0], row[1]


async def map_of(
    session: AsyncSession,
    principal: Principal,
    incident: Incident,
    *,
    crew: Assignment | None = None,
) -> schemas.FieldMapOut:
    """The map of one intervention as ``principal`` sees it (the room or the team leader's phone)."""
    async with as_system(session):
        drawn = await drawings(session, [incident.id], principal.subject)
    vehicles = teams = None
    if crew is None:
        if await field_map.sees_vehicles(principal):
            vehicles = [v for v in (await field_map.vehicles(session, principal)).items if v.incident_id == incident.id]
        if await field_map.sees_vehicles(principal) and await features.visible(principal, "map.par"):
            teams = [t for t in (await field_map.par_teams(session)).items if t.incident_id == incident.id]
    aw_key = "field_missions.address_warnings" if crew else "address_warnings"
    shows_warnings = await features.visible(principal, aw_key)
    open_ = not frozen(incident)
    return schemas.FieldMapOut(
        incident=incident_out(incident, await _centroid(session, incident)),
        symbols=[symbol_out(s) for s in await symbols(session)],
        drawings=drawn,
        alerts=await alerts(session, incident, mine=crew.id if crew else None),
        warnings=await warnings(session, incident, team=crew is not None) if shows_warnings else [],
        vehicles=vehicles,
        teams=teams,
        can_draw=open_ and await can(principal, CREW_TAB if crew else DRAW),
        can_propose=open_ and shows_warnings and await can(principal, CREW_TAB if crew else PROPOSE),
        at=now(),
    )


async def layer(session: AsyncSession, principal: Principal) -> schemas.FieldLayerOut:
    """The interactive map's layer «خرائط التدخلات الجارية»: the drawings of the open interventions the caller sees
    (row-level security keeps a regional account to its gouvernorat)."""
    incidents = list(
        await session.execute(
            select(Incident.id, Incident.title, Incident.gouvernorat_code)
            .join(Drawing, Drawing.incident_id == Incident.id)
            .where(Incident.status == "open", Drawing.deleted_at.is_(None))
            .distinct()
        )
    )
    by_id = {i.id: i for i in incidents}
    drawn = await drawings(session, list(by_id), principal.subject)
    return schemas.FieldLayerOut(
        items=[
            schemas.LayerItem(
                incident_id=d.incident_id,
                incident_title=by_id[d.incident_id].title,
                gouvernorat_code=by_id[d.incident_id].gouvernorat_code,
                drawing=d,
            )
            for d in drawn
        ],
        symbols=[symbol_out(s) for s in await symbols(session)],
    )


# ---------------------------------------------------------------- the table of the elements (export, report annex)

HEAD = ["الرمز", "الشكل", "النص", "العدد", "القياس", "رسمه", "من", "وقت الرسم", "وصل بعد الغلق", "عنوان خطر مقترح"]
SHAPES = {"Point": "نقطة", "LineString": "خط", "Polygon": "مساحة"}


def measure(d: schemas.DrawingOut) -> str:
    if d.length_m is not None:
        return f"{d.length_m:.0f} م"
    if d.area_m2 is not None:
        return f"{d.area_m2:.0f} م² · محيط {d.perimeter_m or 0:.0f} م"
    coords = d.geometry.get("coordinates") or [0, 0]
    return f"{coords[1]:.5f}, {coords[0]:.5f}"


def table_rows(drawn: list[schemas.DrawingOut], names: dict[str, str]) -> list[list[Any]]:
    return [
        [
            names.get(d.symbol, d.symbol),
            SHAPES.get(str(d.geometry.get("type")), ""),
            d.text or "",
            d.count or "",
            measure(d),
            d.by_name or "",
            "القاعة" if d.by_kind == "room" else "الميدان",
            d.drawn_at,
            "نعم" if d.late else "",
            "نعم" if d.aw_marker_id else "",
        ]
        for d in drawn
    ]
