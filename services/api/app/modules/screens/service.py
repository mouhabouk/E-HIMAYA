"""What a screen reads, OS17 (docs/phase-os17/design-os17.md): one answer built from the data the platform already
keeps, never a copy of it.

* the vehicles: the fleet's register (``ops.resource``) and its states (``inventory.domain.vehicle_state``), the
  active orders (``ops.assignment``) for the step and its time, the open shifts (``ops.shift``) for the team leader;
* the ongoing interventions: their kind, the délégation and the vehicles on them, never a reporter, a victim, a phone
  number or the room's free text;
* the duty: the agents of the centre by availability (``inv.agent``), the shifts open now, the day's programme
  (``sched.item``);
* the weather of the nearest grid point (``weather.observation``) and the fire readiness level of the day (OS13);
* the published alerts of the gouvernorat and what the room wrote for the screens (``ops.display_item``).

The device reads through the system scope after the token was checked, and only its own centre or gouvernorat.
"""

import uuid
from collections import Counter
from datetime import UTC, datetime, time, timedelta
from typing import Any

from geoalchemy2 import Geometry
from sqlalchemy import and_, cast, false, func, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.basemap.router import view_of as basemap_view
from app.modules.features import registry
from app.modules.features import service as features
from app.modules.features.catalogue import FINE_KINDS
from app.modules.geo.models import Delegation, Gouvernorat
from app.modules.inventory import domain as inv_domain
from app.modules.inventory.models import Agent, Category
from app.modules.notify.models import Message
from app.modules.ops.domain import ACTIVE_ASSIGNMENT
from app.modules.ops.models import Assignment, Incident, Resource, Shift, Unit
from app.modules.schedule.domain import TUNIS
from app.modules.schedule.models import Item as ScheduleItem
from app.modules.schedule.models import Period as SchedulePeriod
from app.modules.screens import domain
from app.modules.screens.models import DisplayItem, DisplayItemKind, DisplayScreen
from app.modules.weather import readiness_service
from app.modules.weather import service as weather

# The register states a screen never lists (a decommissioned vehicle is history).
HIDDEN_STATES = frozenset({"retired"})


def _lat(col: Any) -> Any:
    return func.ST_Y(cast(col, Geometry))


def _lon(col: Any) -> Any:
    return func.ST_X(cast(col, Geometry))


async def stopped(gouvernorat: int | None, now: datetime | None = None) -> bool:
    """The screens of this gouvernorat are stopped: the axis, the fleet page or the display hidden or suspended for
    everyone, nationally or in this gouvernorat (the administrator's «حسب الولاية»)."""
    now = now or datetime.now(UTC)
    rules = await features.rules_in_force()
    keys = {f.key for f in registry.get().chain(domain.DISPLAY_KEY) if f.kind not in FINE_KINDS}
    return any(
        r.feature_key in keys
        and r.effect in ("hide", "suspend")
        and r.target_kind == "everyone"
        and (r.gouvernorat_code is None or r.gouvernorat_code == gouvernorat)
        and r.active(now)
        for r in rules
    )


def settings_of(screen: DisplayScreen) -> domain.ScreenSettings:
    try:
        return domain.ScreenSettings.model_validate(screen.settings or {})
    except ValueError:
        return domain.ScreenSettings()


async def _units(session: AsyncSession, screen: DisplayScreen) -> list[Unit]:
    if screen.content == "national":
        return []
    if screen.content == "centre":
        unit = await session.get(Unit, screen.unit_id)
        return [unit] if unit is not None else []
    rows = await session.scalars(
        select(Unit).where(Unit.gouvernorat_code == screen.gouvernorat_code).order_by(Unit.name_ar)
    )
    return list(rows)


def _names(row: Any) -> dict[str, str]:
    return {"ar": row.name_ar, "fr": row.name_fr}


async def _vehicles(
    session: AsyncSession, unit_ids: list[uuid.UUID], names: str, now: datetime
) -> tuple[list[dict[str, Any]], dict[uuid.UUID, list[dict[str, Any]]]]:
    """The vehicles of the centre (or the gouvernorat), with the ones of other centres stationed here."""
    if not unit_ids:
        return [], {}
    resources = list(
        await session.scalars(
            select(Resource)
            .where(or_(Resource.unit_id.in_(unit_ids), Resource.stationed_unit_id.in_(unit_ids)))
            .order_by(Resource.label)
        )
    )
    ids = [r.id for r in resources]
    categories = {c.key: c.name for c in await session.scalars(select(Category))}
    hosts = {
        u.id: _names(u)
        for u in await session.scalars(
            select(Unit).where(
                Unit.id.in_(
                    {r.stationed_unit_id for r in resources if r.stationed_unit_id} | {r.unit_id for r in resources}
                )
            )
        )
    }
    orders: dict[uuid.UUID, Assignment] = {}
    if ids:
        for a in await session.scalars(
            select(Assignment)
            .where(Assignment.resource_id.in_(ids), Assignment.status.in_(ACTIVE_ASSIGNMENT))
            .order_by(Assignment.created_at)
        ):
            assert a.resource_id is not None
            orders[a.resource_id] = a
    shifts: dict[uuid.UUID, Shift] = {}
    if ids:
        for s in await session.scalars(
            select(Shift).where(Shift.resource_id.in_(ids), Shift.ended_at.is_(None)).order_by(Shift.started_at)
        ):
            shifts[s.resource_id] = s
    positions: dict[uuid.UUID, tuple[float, float]] = {}
    if ids:
        for rid, lat, lon in await session.execute(
            select(Resource.id, _lat(Resource.location), _lon(Resource.location)).where(
                Resource.id.in_(ids),
                Resource.location.is_not(None),
                Resource.location_at >= now - domain.POSITION_MAX_AGE,
            )
        ):
            positions[rid] = (lat, lon)
    out: list[dict[str, Any]] = []
    by_incident: dict[uuid.UUID, list[dict[str, Any]]] = {}
    own = set(unit_ids)
    for r in resources:
        stationed = r.stationed_unit_id is not None and r.stationed_unit_id != r.unit_id
        state = inv_domain.vehicle_state(r.status, r.out_reason, stationed)
        if state in HIDDEN_STATES:
            continue
        order = orders.get(r.id)
        shift = shifts.get(r.id)
        step = since = None
        if order is not None:
            step = domain.step_of(order.status, order.left_scene_at is not None, order.at_hospital_at is not None)
            since = (
                order.on_scene_at
                if order.status == "on_scene" and order.on_scene_at
                else (order.en_route_at if order.status == "en_route" and order.en_route_at else order.created_at)
            )
        guest = r.unit_id not in own
        item = {
            "id": str(r.id),
            "label": r.label,
            "code": r.code,
            "kind": r.kind,
            "category": r.category_key,
            "category_name": categories.get(r.category_key or ""),
            "state": state,
            "step": step,
            "since": since,
            "incident_id": str(order.incident_id) if order is not None else None,
            "leader": domain.shown_name(shift.leader_name, names) if shift is not None else None,
            "crew": shift.crew_size if shift is not None else None,
            "unit": hosts.get(r.unit_id),
            # Ours stationed elsewhere (where it went), or another centre's stationed here (where it comes from).
            "host": hosts.get(r.stationed_unit_id) if stationed and not guest and r.stationed_unit_id else None,
            "guest": guest,
            "out_reason": r.fault if state == "broken" else None,
            "position": {"lat": positions[r.id][0], "lon": positions[r.id][1]} if r.id in positions else None,
        }
        out.append(item)
        if order is not None:
            by_incident.setdefault(order.incident_id, []).append(item)
    return out, by_incident


async def _incidents(
    session: AsyncSession, screen: DisplayScreen, by_incident: dict[uuid.UUID, list[dict[str, Any]]]
) -> list[dict[str, Any]]:
    """The ongoing interventions: those of the centre's vehicles, or every open one of the gouvernorat."""
    where: list[Any] = [Incident.closed_at.is_(None), Incident.merged_into.is_(None)]
    if screen.content == "centre":
        if not by_incident:
            return []
        where.append(Incident.id.in_(by_incident))
    elif screen.content == "gouvernorat":
        where.append(Incident.gouvernorat_code == screen.gouvernorat_code)
    rows = await session.execute(
        select(
            Incident.id,
            Incident.category,
            Incident.classification,
            Incident.severity,
            Incident.opened_at,
            Incident.op_level,
            Delegation.name_ar,
            Delegation.name_fr,
            _lat(Incident.centroid),
            _lon(Incident.centroid),
        )
        .outerjoin(Delegation, Delegation.id == Incident.delegation_id)
        .where(*where)
        .order_by(Incident.opened_at.desc())
        .limit(12)
    )
    out = []
    for iid, category, classification, severity, opened_at, level, d_ar, d_fr, lat, lon in rows:
        vehicles = by_incident.get(iid, [])
        out.append(
            {
                "id": str(iid),
                "category": category,
                "classification": classification,
                "severity": severity,
                "level": level.value if hasattr(level, "value") else level,
                "opened_at": opened_at,
                "delegation": {"ar": d_ar, "fr": d_fr} if d_ar else None,
                "vehicles": [{"label": v["label"], "step": v["step"]} for v in vehicles],
                "position": {"lat": lat, "lon": lon} if lat is not None else None,
            }
        )
    return out


async def _dispatch(session: AsyncSession, vehicle_ids: list[uuid.UUID], now: datetime) -> list[dict[str, Any]]:
    """The orders of the last minutes not yet on the way: the «خروج» banner, grouped per intervention."""
    if not vehicle_ids:
        return []
    rows = await session.execute(
        select(
            Assignment.id,
            Assignment.incident_id,
            Assignment.created_at,
            Resource.label,
            Incident.category,
            Incident.classification,
            Delegation.name_ar,
            Delegation.name_fr,
        )
        .join(Resource, Resource.id == Assignment.resource_id)
        .join(Incident, Incident.id == Assignment.incident_id)
        .outerjoin(Delegation, Delegation.id == Incident.delegation_id)
        .where(
            Assignment.resource_id.in_(vehicle_ids),
            Assignment.status == "ordered",
            Assignment.created_at >= now - domain.DISPATCH_WINDOW,
        )
        .order_by(Assignment.created_at)
    )
    groups: dict[uuid.UUID, dict[str, Any]] = {}
    for aid, iid, at, label, category, classification, d_ar, d_fr in rows:
        g = groups.setdefault(
            iid,
            {
                "id": str(aid),
                "incident_id": str(iid),
                "at": at,
                "category": category,
                "classification": classification,
                "delegation": {"ar": d_ar, "fr": d_fr} if d_ar else None,
                "vehicles": [],
            },
        )
        g["vehicles"].append(label)
    return list(groups.values())


async def _duty(session: AsyncSession, unit_ids: list[uuid.UUID], vehicles: list[dict[str, Any]]) -> dict[str, Any]:
    counts: Counter[str] = Counter()
    if unit_ids:
        for availability, n in await session.execute(
            select(Agent.availability, func.count())
            .where(Agent.unit_id.in_(unit_ids), Agent.category == "intervention")
            .group_by(Agent.availability)
        ):
            counts[availability] = n
    crews = [v for v in vehicles if v["crew"] and not v["guest"]]
    return {
        "availability": {a: counts.get(a, 0) for a in inv_domain.AVAILABILITY},
        "teams": len(crews),
        "crew": sum(v["crew"] for v in crews),
    }


async def _programme(
    session: AsyncSession, screen: DisplayScreen, unit_ids: list[uuid.UUID], now: datetime
) -> list[dict[str, Any]]:
    """Today's activities of the centre (or of the gouvernorat) in an approved schedule («البرنامج اليومي»)."""
    if screen.gouvernorat_code is None:
        return []
    today = now.astimezone(TUNIS).date()
    where = [
        ScheduleItem.on_date == today,
        ScheduleItem.gouvernorat_code == screen.gouvernorat_code,
        SchedulePeriod.status == "approved",
    ]
    if screen.content == "centre":
        where.append(or_(ScheduleItem.unit_id.in_(unit_ids), ScheduleItem.unit_id.is_(None)))
    rows = await session.execute(
        select(
            ScheduleItem.id,
            ScheduleItem.activity,
            ScheduleItem.title,
            ScheduleItem.starts_at,
            ScheduleItem.ends_at,
            ScheduleItem.place,
        )
        .join(SchedulePeriod, SchedulePeriod.id == ScheduleItem.period_id)
        .where(*where)
        .order_by(ScheduleItem.starts_at.nulls_first(), ScheduleItem.title)
        .limit(12)
    )
    return [
        {
            "id": str(i),
            "activity": activity,
            "title": title,
            "starts_at": s.strftime("%H:%M") if isinstance(s, time) else None,
            "ends_at": e.strftime("%H:%M") if isinstance(e, time) else None,
            "place": place or None,
        }
        for i, activity, title, s, e, place in rows
    ]


async def _weather(session: AsyncSession, lat: float | None, lon: float | None, now: datetime) -> dict[str, Any] | None:
    if lat is None or lon is None:
        return None
    point = await weather.nearest_point(session, lat, lon)
    if point is None:
        return None
    rows = await weather.series_of(session, point.id, now - timedelta(hours=3), now + timedelta(hours=1))
    current = weather.current_of(rows, now)
    if current is None:
        return None
    out: dict[str, Any] = weather.hour_out(current).model_dump(mode="json", by_alias=True)
    level = await readiness_service.level_at(session, lat, lon, now)
    out["readiness_level"] = level["level"] if level else None
    out["simulated"] = point.simulated
    return out


async def _ticker(
    session: AsyncSession, screen: DisplayScreen, unit_ids: list[uuid.UUID], lang: str, now: datetime
) -> tuple[list[dict[str, Any]], list[dict[str, Any]]]:
    """The cards the room pinned on the board, and the lines of the news bar: the published alerts of the gouvernorat
    first, then what the room wrote (news, instructions, information, the handover), newest first."""
    g = screen.gouvernorat_code
    # The central room's lines for this gouvernorat (named, or sent to all); the central screen shows all of them.
    sent = and_(
        DisplayItem.gouvernorat_code.is_(None),
        or_(DisplayItem.targets.is_(None), DisplayItem.targets.contains([g])) if g is not None else true(),
    )
    own = (
        and_(
            DisplayItem.gouvernorat_code == g,
            or_(DisplayItem.unit_id.is_(None), DisplayItem.unit_id.in_(unit_ids))
            if screen.content == "centre"
            else true(),
        )
        if g is not None
        else false()
    )
    items = list(
        await session.scalars(
            select(DisplayItem)
            .where(
                or_(own, sent),
                DisplayItem.withdrawn_at.is_(None),
                DisplayItem.starts_at <= now,
                or_(DisplayItem.ends_at.is_(None), DisplayItem.ends_at > now),
            )
            .order_by(DisplayItem.starts_at.desc())
        )
    )
    kinds = await kinds_by_key(session)

    def styled(key: str) -> dict[str, Any]:
        k = kinds.get(key)
        if k is None:
            return {"label": key, "tone": "slate", "icon": "description", "urgent": False}
        return {"label": domain.text_in(k.name, lang), "tone": k.tone, "icon": k.icon, "urgent": k.urgent}

    def urgent(i: DisplayItem) -> bool:
        k = kinds.get(i.kind)
        return k is not None and k.urgent

    def order(i: DisplayItem) -> tuple[int, int]:
        k = kinds.get(i.kind)
        return (0 if urgent(i) else 1, k.sort if k is not None else 999)

    def placed(i: DisplayItem) -> str:
        k = kinds.get(i.kind)
        return k.place if k is not None else "ticker"

    shown = sorted(items, key=order)  # stable: newest first within a kind
    pinned = [
        {"id": str(i.id), "kind": i.kind, "text": domain.text_in(i.text, lang), "since": i.starts_at, **styled(i.kind)}
        for i in shown
        if placed(i) == "pinned"
    ][: domain.MAX_PINNED]
    lines: list[dict[str, Any]] = []

    def line(i: DisplayItem) -> dict[str, Any]:
        return {
            "id": str(i.id),
            "kind": i.kind,
            "text": domain.text_in(i.text, lang),
            "since": i.starts_at,
            "central": i.gouvernorat_code is None,
            **styled(i.kind),
        }

    # The central room's urgent lines lead the bar, before the published alerts.
    lines.extend(line(i) for i in shown if placed(i) == "ticker" and urgent(i))
    alerts = await session.execute(
        select(Message.id, Message.title, Message.severity, Message.hazard)
        .where(
            Message.kind == "alert",
            Message.status == "published",
            Message.cancelled_at.is_(None),
            or_(Message.expires_at.is_(None), Message.expires_at > now),
            or_(
                Message.gouvernorat_codes.contains([g]) if g is not None else false(),
                func.cardinality(Message.gouvernorat_codes) == 0,
            ),
        )
        .order_by(Message.published_at.desc())
        .limit(5)
    )
    for mid, title, severity, hazard in alerts:
        text = domain.text_in(title or {}, lang)
        if text:
            lines.append(
                {
                    "id": str(mid),
                    "kind": "alert",
                    "text": text,
                    "severity": severity,
                    "hazard": hazard,
                    **styled("alert"),
                }
            )
    lines.extend(line(i) for i in shown if placed(i) == "ticker" and not urgent(i))
    return pinned, lines[: domain.MAX_TICKER]


async def _regions(session: AsyncSession) -> list[dict[str, Any]]:
    """The central room's screen: for each gouvernorat, its vehicles by state and its open interventions."""
    states: dict[int, Counter[str]] = {}
    for status_, out_reason, unit_id, stationed_id, code in await session.execute(
        select(
            Resource.status, Resource.out_reason, Resource.unit_id, Resource.stationed_unit_id, Unit.gouvernorat_code
        ).join(Unit, Unit.id == Resource.unit_id)
    ):
        stationed = stationed_id is not None and stationed_id != unit_id
        state = inv_domain.vehicle_state(status_, out_reason, stationed)
        if state not in HIDDEN_STATES:
            states.setdefault(code, Counter())[state] += 1
    open_ = dict(
        (
            await session.execute(
                select(Incident.gouvernorat_code, func.count())
                .where(Incident.closed_at.is_(None), Incident.merged_into.is_(None))
                .group_by(Incident.gouvernorat_code)
            )
        ).all()
    )
    out = []
    for gov in await session.scalars(select(Gouvernorat).order_by(Gouvernorat.code)):
        counts = states.get(gov.code, Counter())
        out.append(
            {
                "code": gov.code,
                "name": {"ar": gov.name_ar, "fr": gov.name_fr, "en": gov.name_en},
                "states": {s: counts.get(s, 0) for s in inv_domain.VEHICLE_STATES if s not in HIDDEN_STATES},
                "incidents": int(open_.get(gov.code, 0)),
            }
        )
    return out


async def _life(session: AsyncSession, incidents: list[dict[str, Any]]) -> None:
    """OS25: the report's line under each intervention, unless the administrator stopped it on the screens."""
    if not incidents or await features.off("incidents.life_screen"):
        return
    from app.modules.life import service as life

    found = list(
        await session.scalars(select(Incident).where(Incident.id.in_([uuid.UUID(i["id"]) for i in incidents])))
    )
    by_id = {str(line.incident_id): line for line in await life.lines(session, found)}
    for i in incidents:
        line = by_id.get(i["id"])
        if line is not None:
            i["life"] = [s.model_dump(mode="json", exclude_none=True) for s in line.steps]


async def board(session: AsyncSession, screen: DisplayScreen, now: datetime | None = None) -> dict[str, Any]:
    """Everything one screen shows, in the scope of its centre or gouvernorat (the caller set the system scope)."""
    now = now or datetime.now(UTC)
    settings = settings_of(screen)
    units = await _units(session, screen)
    unit_ids = [u.id for u in units]
    vehicles, by_incident = await _vehicles(session, unit_ids, settings.names, now)
    incidents = await _incidents(session, screen, by_incident)
    await _life(session, incidents)
    own = [uuid.UUID(v["id"]) for v in vehicles if not v["guest"] or screen.content == "centre"]
    gov = await session.get(Gouvernorat, screen.gouvernorat_code) if screen.gouvernorat_code is not None else None
    centre = units[0] if screen.content == "centre" and units else None
    lat = lon = None
    if centre is not None:
        lat, lon = (
            await session.execute(select(_lat(Unit.location), _lon(Unit.location)).where(Unit.id == centre.id))
        ).one()
    elif gov is not None:
        point = (
            await session.execute(
                select(
                    func.ST_Y(func.ST_PointOnSurface(Gouvernorat.boundary)),
                    func.ST_X(func.ST_PointOnSurface(Gouvernorat.boundary)),
                ).where(Gouvernorat.code == gov.code, Gouvernorat.boundary.is_not(None))
            )
        ).first()
        if point is not None:
            lat, lon = point
    unit_points = (
        [
            {"id": str(uid), "name": {"ar": ar, "fr": fr}, "lat": la, "lon": lo, "ours": uid in set(unit_ids)}
            for uid, ar, fr, la, lo in await session.execute(
                select(Unit.id, Unit.name_ar, Unit.name_fr, _lat(Unit.location), _lon(Unit.location)).where(
                    Unit.gouvernorat_code == screen.gouvernorat_code
                )
            )
        ]
        if screen.gouvernorat_code is not None
        else []
    )
    pinned, lines = await _ticker(session, screen, unit_ids, settings.lang, now)
    states = Counter(v["state"] for v in vehicles)
    return {
        "screen": {
            "id": str(screen.id),
            "name": screen.name,
            "content": screen.content,
            "settings": settings.model_dump(),
        },
        "now": now,
        "centre": {"id": str(centre.id), "name": _names(centre), "lat": lat, "lon": lon} if centre else None,
        "gouvernorat": {
            "code": screen.gouvernorat_code,
            "name": {"ar": gov.name_ar, "fr": gov.name_fr, "en": gov.name_en} if gov else None,
        },
        "states": {s: states.get(s, 0) for s in inv_domain.VEHICLE_STATES if s not in HIDDEN_STATES},
        "vehicles": vehicles,
        "incidents": incidents,
        "dispatch": await _dispatch(session, own, now) if settings.dispatch else [],
        "duty": await _duty(session, unit_ids, vehicles),
        "programme": await _programme(session, screen, unit_ids, now) if settings.programme else [],
        "weather": await _weather(session, lat, lon, now),
        # The satellite of the map page, from the same source as every other map (phase R).
        "basemap": (await basemap_view(session)).model_dump(mode="json"),
        "pinned": pinned,
        "ticker": lines,
        # The central room's urgent lines, also on a band across the board so they draw the eye.
        "directives": [ln for ln in lines if ln.get("urgent")][: domain.MAX_DIRECTIVES],
        # The central room's screen: one row per gouvernorat.
        "regions": await _regions(session) if screen.content == "national" else [],
        "units": unit_points,
    }


def screen_out(s: DisplayScreen, unit: Unit | None, now: datetime) -> dict[str, Any]:
    online = s.last_seen_at is not None and now - s.last_seen_at < timedelta(minutes=2)
    return {
        "id": str(s.id),
        "name": s.name,
        "content": s.content,
        "unit": {"id": str(unit.id), "name": _names(unit)} if unit else None,
        "gouvernorat_code": s.gouvernorat_code,
        "settings": settings_of(s).model_dump(),
        "paired": s.token_hash is not None,
        "online": online and s.token_hash is not None,
        "last_seen_at": s.last_seen_at,
        "device_label": s.device_label,
        "paired_by_name": s.paired_by_name,
        "created_at": s.created_at,
        "version": s.version,
    }


async def kinds_by_key(session: AsyncSession) -> dict[str, DisplayItemKind]:
    return {k.key: k for k in await session.scalars(select(DisplayItemKind))}


def kind_out(k: DisplayItemKind) -> dict[str, Any]:
    return {
        "key": k.key,
        "name": k.name,
        "place": k.place,
        "tone": k.tone,
        "icon": k.icon,
        "sort": k.sort,
        "active": k.active,
        "builtin": k.builtin,
        "urgent": k.urgent,
        "gouvernorat_code": k.gouvernorat_code,
        "updated_by_name": k.updated_by_name,
        "version": k.version,
    }


def item_out(i: DisplayItem, unit: Unit | None) -> dict[str, Any]:
    return {
        "id": str(i.id),
        "kind": i.kind,
        "text": i.text,
        "gouvernorat_code": i.gouvernorat_code,
        # The central room's line: the gouvernorats it goes to (None: all of them).
        "central": i.gouvernorat_code is None,
        "targets": i.targets,
        "unit": {"id": str(unit.id), "name": _names(unit)} if unit else None,
        "starts_at": i.starts_at,
        "ends_at": i.ends_at,
        "created_by_name": i.created_by_name,
        "created_at": i.created_at,
        "updated_by_name": i.updated_by_name,
        "updated_at": i.updated_at,
        "version": i.version,
    }


def seen_by(g: int) -> Any:
    """The items a gouvernorat reads: its own, and the central room's sent to it (or to all)."""
    return or_(
        DisplayItem.gouvernorat_code == g,
        and_(
            DisplayItem.gouvernorat_code.is_(None),
            or_(DisplayItem.targets.is_(None), DisplayItem.targets.contains([g])),
        ),
    )


def live(now: datetime) -> Any:
    return and_(DisplayItem.withdrawn_at.is_(None), or_(DisplayItem.ends_at.is_(None), DisplayItem.ends_at > now))
