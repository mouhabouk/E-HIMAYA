"""OS11: the link with Traccar, the devices and their vehicles, the poll of positions, the vehicle card and its path.

The tracker feeds the vehicle's position everywhere it is already read (``ops.resource.location``: the vehicles layer,
the centre screen, the decision window), with ``location_source = 'tracker'``; the leader's phone keeps writing it
during a mission and the newest fix wins, so a silent tracker gives way to the phone by itself. The odometer of the
vehicle's card follows the tracker's, and a mission's odometer at departure and return (OS6) is filled from it when the
team left it empty; the leader corrects it.
"""

import itertools
import math
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

import structlog
from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import and_, cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.events import emit
from app.core.security import Principal
from app.modules.decision import routing
from app.modules.decision.domain import TRUCK_KINDS
from app.modules.features import service as features
from app.modules.geo.models import Gouvernorat
from app.modules.ops import hospitals as near_hospitals
from app.modules.ops import resources
from app.modules.ops.models import Assignment, CrewPosition, Incident, Resource, Unit
from app.modules.tracking import domain, fleet
from app.modules.tracking.client import TraccarClient, TraccarError
from app.modules.tracking.models import Device, Fix, Group, Link

log = structlog.get_logger()
ANNOUNCE_MOVE_M = 30.0
ANNOUNCE_EVERY_S = 120.0
#: A mission's return odometer is taken from a fix at most this long after the vehicle is back at its unit.
RETURN_WINDOW = timedelta(hours=12)


def now() -> datetime:
    return datetime.now(UTC)


def _dist_m(a: tuple[float, float], b: tuple[float, float]) -> float:
    return routing.haversine_m(routing.Point(a[0], a[1]), routing.Point(b[0], b[1]))


async def link(session: AsyncSession) -> Link:
    row = await session.get(Link, 1)
    if row is None:
        row = Link(id=1)
        session.add(row)
        await session.flush()
        await session.refresh(row)
    return row


def client_of(row: Link) -> TraccarClient | None:
    if not row.base_url or not row.token:
        return None
    return TraccarClient(row.base_url, row.token)


# ---------------------------------------------------------------- devices and groups


async def _gouvernorat_names(session: AsyncSession) -> dict[int, tuple[str, ...]]:
    rows = await session.execute(select(Gouvernorat.code, Gouvernorat.name_ar, Gouvernorat.name_fr))
    return {code: (ar, fr) for code, ar, fr in rows}


async def sync_devices(session: AsyncSession, client: TraccarClient, at: datetime) -> dict[str, int]:
    """Groups and devices as Traccar lists them; a new device whose name is the internal number of exactly one vehicle
    is linked to it by itself. What the administrator chose is never overwritten."""
    names = await _gouvernorat_names(session)
    groups = {g.traccar_id: g for g in await session.scalars(select(Group))}
    for g in await client.groups():
        gid, name = int(g["id"]), str(g.get("name") or "")[:120]
        group = groups.get(gid)
        if group is None:
            group = Group(traccar_id=gid, name=name, gouvernorat_code=domain.match_gouvernorat(name, names))
            session.add(group)
            groups[gid] = group
        else:
            group.name = name
            if group.set_by == "auto":
                group.gouvernorat_code = domain.match_gouvernorat(name, names)
        group.updated_at = at
    codes: dict[str, list[tuple[uuid.UUID, int]]] = {}
    for rid, code, gov in await session.execute(
        select(Resource.id, Resource.code, Unit.gouvernorat_code)
        .join(Unit, Unit.id == Resource.unit_id)
        .where(Resource.retired_on.is_(None), Resource.code.is_not(None))
    ):
        key = domain.code_key(code)
        if key:
            codes.setdefault(key, []).append((rid, gov))
    devices = {d.traccar_id: d for d in await session.scalars(select(Device))}
    taken = {d.resource_id for d in devices.values() if d.resource_id is not None}
    added = linked = 0
    for d in await client.devices():
        did = int(d["id"])
        row = devices.get(did)
        if row is None:
            row = Device(traccar_id=did, unique_id=str(d.get("uniqueId") or ""), name="")
            session.add(row)
            devices[did] = row
            added += 1
        row.unique_id = str(d.get("uniqueId") or "")[:64]
        row.name = str(d.get("name") or "")[:120]
        row.model = str(d["model"])[:80] if d.get("model") else None
        row.category = str(d["category"])[:40] if d.get("category") else None
        row.group_id = int(d["groupId"]) if d.get("groupId") else None
        row.traccar_state = str(d["status"])[:20] if d.get("status") else None
        row.last_update = domain.parse_time(d["lastUpdate"]) if d.get("lastUpdate") else None
        row.disabled = bool(d.get("disabled"))
        row.seen_at = at
        if row.resource_id is None and not row.ignored:
            hits = codes.get(domain.code_key(row.name) or "", [])
            if len(hits) == 1 and hits[0][0] not in taken:
                row.resource_id, row.matched_by = hits[0][0], "auto"
                taken.add(hits[0][0])
                await set_positioning(session, hits[0][0], "gps")
                linked += 1
        row.gouvernorat_code = await _device_gouvernorat(session, row, groups)
        row.updated_at = at
    await session.flush()
    return {"devices": len(devices), "added": added, "linked": linked}


async def set_positioning(session: AsyncSession, resource_id: uuid.UUID, positioning: str) -> None:
    """A device linked makes the vehicle «gps»; unlinked, it goes back to the staff app («phone»), unless its card
    said «none»."""
    resource = await session.get(Resource, resource_id)
    if resource is None:
        return
    if positioning == "gps" or resource.positioning == "gps":
        resource.positioning = positioning


async def _device_gouvernorat(session: AsyncSession, row: Device, groups: dict[int, Group]) -> int | None:
    if row.resource_id is not None:
        gov = await session.scalar(
            select(Unit.gouvernorat_code)
            .join(Resource, Resource.unit_id == Unit.id)
            .where(Resource.id == row.resource_id)
        )
        if gov is not None:
            return int(gov)
    g = groups.get(row.group_id) if row.group_id is not None else None
    return g.gouvernorat_code if g is not None else None


# ---------------------------------------------------------------- positions (pull and push)


async def _linked(session: AsyncSession) -> dict[int, Device]:
    return {
        d.traccar_id: d
        for d in await session.scalars(select(Device).where(Device.resource_id.is_not(None), Device.ignored.is_(False)))
    }


async def take(session: AsyncSession, r: domain.Reading, dev: Device | None, at: datetime) -> bool:
    """One position of a linked device: the vehicle's fix, its position where the newest wins (the phone and the
    tracker), its card's odometer, and a mission's odometer left empty. Returns whether it was newer than the fix."""
    if dev is None or dev.resource_id is None or dev.ignored or not r.valid or r.at > at + timedelta(minutes=5):
        return False
    fix = await session.get(Fix, dev.resource_id)
    if fix is not None and fix.at >= r.at:
        return False
    resource = await session.get(Resource, dev.resource_id, with_for_update=True)
    if resource is None:
        return False
    gov = await session.scalar(select(Unit.gouvernorat_code).where(Unit.id == resource.unit_id))
    if gov is None:
        return False
    before = (fix.lat, fix.lon, fix.at) if fix is not None else None
    if fix is None:
        fix = Fix(resource_id=resource.id)
        session.add(fix)
    fix.device_id, fix.gouvernorat_code, fix.at = r.device_id, int(gov), r.at
    fix.location, fix.lat, fix.lon = f"SRID=4326;POINT({r.lon} {r.lat})", r.lat, r.lon
    fix.kmh, fix.course, fix.motion, fix.ignition = r.kmh, r.course, r.motion, r.ignition
    fix.odometer_km, fix.odometer_source = r.odometer_km, r.odometer_source
    fix.power_v, fix.sat, fix.hdop, fix.received_at = r.power_v, r.sat, r.hdop, at
    if resource.location_at is None or r.at > resource.location_at:
        resource.location = f"SRID=4326;POINT({r.lon} {r.lat})"
        resource.location_at = r.at
        resource.location_source = "tracker"
        far = before is None or _dist_m((before[0], before[1]), (r.lat, r.lon)) >= ANNOUNCE_MOVE_M
        late = before is None or (r.at - before[2]).total_seconds() >= ANNOUNCE_EVERY_S
        if far or late:
            await session.flush()
            await resources.announce(session, resource.id)
    if r.odometer_km is not None:
        # Package B: the reading plus the gap of the last correction, kept for the day (fleet.py).
        km = await fleet.tracker_reading(session, resource, int(gov), r.odometer_km, r.at)
        await _mission_odometer(session, resource.id, km, r.at)
    return True


async def _newest(session: AsyncSession, newest: datetime | None) -> None:
    link_row = await link(session)
    if newest is not None and (link_row.last_fix_at is None or newest > link_row.last_fix_at):
        link_row.last_fix_at = newest


async def poll(session: AsyncSession, client: TraccarClient, at: datetime) -> dict[str, int]:
    """Pull mode: the latest position of every linked device."""
    devices = await _linked(session)
    taken = 0
    newest: datetime | None = None
    for p in await client.latest():
        try:
            r = domain.reading(p)
        except (KeyError, TypeError, ValueError):
            continue
        if await take(session, r, devices.get(r.device_id), at):
            taken += 1
            newest = r.at if newest is None or r.at > newest else newest
    await _newest(session, newest)
    await session.flush()
    return {"fixes": taken}


async def receive(session: AsyncSession, body: dict[str, Any], at: datetime) -> str:
    """Push mode: one position Traccar forwarded (``{"position": {...}, "device": {...}}`` with ``forward.json``, or
    the position alone). Returns ``taken``, ``ignored`` (unknown or unlinked device, invalid or older fix)."""
    inner = body.get("position")
    position: dict[str, Any] = inner if isinstance(inner, dict) else body
    try:
        r = domain.reading(position)
    except (KeyError, TypeError, ValueError):
        return "ignored"
    dev = await session.get(Device, r.device_id)
    row = await link(session)
    row.last_push_at = at
    if not await take(session, r, dev, at):
        return "ignored"
    await _newest(session, r.at)
    return "taken"


async def _mission_odometer(session: AsyncSession, resource_id: uuid.UUID, km: int, at: datetime) -> None:
    rows = await session.scalars(
        select(Assignment).where(
            Assignment.resource_id == resource_id,
            or_(
                and_(Assignment.status.in_(("en_route", "on_scene")), Assignment.odo_start_km.is_(None)),
                and_(
                    Assignment.back_at_unit_at > at - RETURN_WINDOW,
                    Assignment.back_at_unit_at <= at,
                    Assignment.odo_end_km.is_(None),
                    Assignment.odo_start_km.is_not(None),
                ),
            ),
        )
    )
    for a in rows:
        sources = dict(a.time_sources or {})
        if a.odo_start_km is None and a.status in ("en_route", "on_scene"):
            a.odo_start_km = km
            sources["odo_start_km"] = "tracker"
        elif a.odo_end_km is None and a.odo_start_km is not None and km >= a.odo_start_km:
            a.odo_end_km = km
            sources["odo_end_km"] = "tracker"
        a.time_sources = sources


async def run_once(session: AsyncSession, at: datetime, *, devices_every: timedelta = timedelta(hours=24)) -> str:
    """One turn of the loop: the devices once a day (or when never read), then the positions in pull mode; in push mode
    the positions arrive by themselves and the link is down when none came for ``down_after_s``. Returns what happened
    for the log: ``off``, ``ok`` or the error code."""
    await keep_daily(session, at)
    row = await link(session)
    client = client_of(row) if row.enabled else None
    if client is None:
        return "off"
    try:
        if row.devices_synced_at is None or at - row.devices_synced_at >= devices_every:
            await sync_devices(session, client, at)
            row.devices_synced_at = at
        if row.mode == "pull":
            await poll(session, client, at)
    except TraccarError as exc:
        await _failed(session, row, exc.code, at)
        return exc.code
    if row.mode == "push":
        last = row.last_push_at
        if last is None or (at - last).total_seconds() >= row.down_after_s:
            await _failed(session, row, "no_push", at)
            return "no_push"
    if row.down_since is not None:
        await emit(session, "tracking.link", {"state": "recovered", "down_since": row.down_since.isoformat()})
    row.last_ok_at, row.down_since, row.last_error = at, None, None
    return "ok"


async def keep_daily(session: AsyncSession, at: datetime) -> None:
    """Package B: once a day, the odometer of every vehicle (with or without a tracker) is kept for the board."""
    day = fleet.day_of(at)
    s = await fleet.settings(session)
    if s.odo_kept_on == day:
        return
    await fleet.keep_all(session, day)
    s.odo_kept_on = day


async def _failed(session: AsyncSession, row: Link, code: str, at: datetime) -> None:
    row.last_error, row.last_error_at = code, at
    since = row.last_ok_at or row.updated_at
    if row.down_since is None and since is not None and (at - since).total_seconds() >= row.down_after_s:
        row.down_since = since
        log.warning("tracking.link_down", since=since.isoformat(), error=code)
        await emit(session, "tracking.link", {"state": "down", "down_since": since.isoformat(), "error": code})


# ---------------------------------------------------------------- what the screens read


def _point(col: Any) -> tuple[Any, Any]:
    g = cast(col, Geometry)
    return func.ST_Y(g), func.ST_X(g)


async def _resource_in_scope(
    session: AsyncSession, principal: Principal, resource_id: uuid.UUID
) -> tuple[Resource, Unit]:
    row = (
        await session.execute(
            select(Resource, Unit).join(Unit, Unit.id == Resource.unit_id).where(Resource.id == resource_id)
        )
    ).first()
    if row is None or not principal.can_access_gouvernorat(row[1].gouvernorat_code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row[0], row[1]


def profile_of(resource: Resource) -> routing.Profile:
    return "truck" if resource.kind in TRUCK_KINDS else "car"


async def card(session: AsyncSession, principal: Principal, resource_id: uuid.UUID) -> dict[str, Any]:
    """The vehicle's card on the map: where it is and from which source, its tracker's readings, and while on a
    mission the road distance and time to the incident, then from the incident to the nearest hospitals."""
    resource, unit = await _resource_in_scope(session, principal, resource_id)
    lnk = await link(session)
    at = now()
    fix = await session.get(Fix, resource.id)
    device = await session.scalar(select(Device).where(Device.resource_id == resource.id))
    lat_c, lon_c = _point(Resource.location)
    pos = (await session.execute(select(lat_c, lon_c).where(Resource.id == resource.id))).first()
    here = routing.Point(float(pos[0]), float(pos[1])) if pos is not None and pos[0] is not None else None
    source = resource.location_source or ("phone" if resource.location_at is not None else None)
    tracker: dict[str, Any] | None = None
    if fix is not None:
        age = (at - fix.at).total_seconds()
        tracker = {
            "at": fix.at,
            "age_s": max(0, round(age)),
            "kmh": fix.kmh,
            "course": fix.course,
            "motion": fix.motion,
            "ignition": fix.ignition,
            "odometer_km": float(fix.odometer_km) if fix.odometer_km is not None else None,
            "odometer_source": fix.odometer_source,
            "power_v": fix.power_v,
            "sat": fix.sat,
            "hdop": fix.hdop,
            # Silent while it should be talking: moving or engine on at its last fix, and quiet since.
            "silent": age > lnk.silence_s and bool(fix.motion or fix.ignition or fix.kmh >= 5),
            "stale": age > lnk.stale_days * 86400,
        }
    active = (
        await session.execute(
            select(Assignment, Incident)
            .join(Incident, Incident.id == Assignment.incident_id)
            .where(Assignment.resource_id == resource.id, Assignment.status.in_(("en_route", "on_scene")))
            .order_by(Assignment.created_at.desc())
            .limit(1)
        )
    ).first()
    mission: dict[str, Any] | None = None
    divergence_m: int | None = None
    if active is not None:
        assignment, incident = active
        ilat, ilon = _point(Incident.centroid)
        ipos = (await session.execute(select(ilat, ilon).where(Incident.id == incident.id))).first()
        target = routing.Point(float(ipos[0]), float(ipos[1])) if ipos is not None and ipos[0] is not None else None
        to_incident = None
        if here is not None and target is not None and assignment.status == "en_route":
            leg = await routing.route(here, target, profile_of(resource))
            to_incident = {"road_m": round(leg.distance_m), "road_s": round(leg.duration_s), "engine": leg.engine}
        near = await near_hospitals.nearest(session, principal, incident)
        hospitals = [h.model_dump(mode="json") for h in near]
        total = None
        if hospitals:
            total = (to_incident["road_s"] if to_incident else 0) + hospitals[0]["road_s"]
        mission = {
            "assignment_id": assignment.id,
            "incident_id": incident.id,
            "status": assignment.status,
            "incident": {"lat": target.lat, "lon": target.lon} if target is not None else None,
            "to_incident": to_incident,
            "hospitals": hospitals,
            "total_s": total,
            "odo_start_km": assignment.odo_start_km,
            "odo_end_km": assignment.odo_end_km,
        }
        phone = (
            await session.execute(
                select(CrewPosition.at, *_point(CrewPosition.location))
                .where(CrewPosition.assignment_id == assignment.id)
                .order_by(CrewPosition.at.desc())
                .limit(1)
            )
        ).first()
        if phone is not None and fix is not None and abs((phone[0] - fix.at).total_seconds()) <= 60:
            d = _dist_m((float(phone[1]), float(phone[2])), (fix.lat, fix.lon))
            divergence_m = round(d) if d > lnk.divergence_m else None
    return {
        "id": resource.id,
        "label": resource.label,
        "code": resource.code,
        "kind": resource.kind,
        "status": resource.status,
        "year": resource.year,
        "plate": resource.plate,
        "unit_name": unit.name_ar,
        "gouvernorat_code": unit.gouvernorat_code,
        "location": {"lat": here.lat, "lon": here.lon} if here is not None else None,
        "location_at": resource.location_at,
        "location_source": source,
        "positioning": resource.positioning,
        "odometer_km": resource.odometer_km,
        "device": {"name": device.name, "model": device.model} if device is not None else None,
        "tracker": tracker,
        "mission": mission,
        "divergence_m": divergence_m,
        "upkeep": await _upkeep(session, principal, resource.id),
    }


async def _upkeep(session: AsyncSession, principal: Principal, resource_id: uuid.UUID) -> dict[str, Any] | None:
    """Package B on the card: its odometer corrected or not, and its oil (what is left before the change), unless the
    system administrator stopped the oil tab."""
    if await features.off("tracking.oil"):
        return None
    rows = await fleet.oil(session, principal, resource_id=resource_id)
    if not rows:
        return None
    r = rows[0]
    return {"corrected": r["corrected"], "oil_state": r["state"], "oil_left_km": r["left_km"], "plan_km": r["plan_km"]}


async def path(
    session: AsyncSession, principal: Principal, resource_id: uuid.UUID, start: datetime, end: datetime
) -> dict[str, Any]:
    """The vehicle's path between two times, read from Traccar on demand (nothing stored): 48 hours at most, inside
    the server's 90 days."""
    await _resource_in_scope(session, principal, resource_id)
    if end <= start or end - start > timedelta(hours=domain.PATH_MAX_HOURS):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "path_window")
    if start < now() - timedelta(days=domain.RETENTION_DAYS):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "path_too_old")
    device = await session.scalar(select(Device).where(Device.resource_id == resource_id, Device.ignored.is_(False)))
    client = client_of(await link(session))
    if device is None or client is None:
        return {"points": [], "km": 0.0, "available": False}
    try:
        raw = await client.route(device.traccar_id, start, end)
    except TraccarError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, f"traccar_{exc.code}") from exc
    points: list[dict[str, Any]] = []
    for p in raw:
        try:
            r = domain.reading(p)
        except (KeyError, TypeError, ValueError):
            continue
        if r.valid:
            points.append({"at": r.at, "lat": r.lat, "lon": r.lon, "kmh": r.kmh})
    if len(points) > domain.PATH_MAX_POINTS:
        step = math.ceil(len(points) / domain.PATH_MAX_POINTS)
        points = [*points[::step], points[-1]]
    km = sum(_dist_m((a["lat"], a["lon"]), (b["lat"], b["lon"])) for a, b in itertools.pairwise(points))
    return {"points": points, "km": round(km / 1000, 1), "available": True}
