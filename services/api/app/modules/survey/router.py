"""Field survey endpoints, FS1 (Yamen 2026-11-16; additions/29-field-survey, docs/phase-fs/design-fs.md).

``/api/v1/staff/survey/*`` is the dashboard screen «المسح الميداني», seen by the system administrator alone: the
survey layers and their card fields, who surveys them, the survey map, the conflicts and duplicates, the proposal, the
integrity check, publishing to the interactive map and hiding. A layer may be lent to a mapping team (accounts named on
the layer): they see its map, settle its conflicts, approve and export; publishing and hiding stay the administrator's.

``/api/v1/crew/survey/*`` is the staff app screen «مسح ميداني», for the assigned agents only: their layers with the
fields to fill in, the captures sent as they are (offline queue), their own captures and the withdrawal of one.

The whole idea is an axis of the administrator (``idea.field_survey``, features/ideas.py).
"""

import csv
import io
import json
import re
import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system, get_session
from app.core.security import CurrentPrincipal, Principal
from app.modules.audit import service as audit
from app.modules.geo.models import Gouvernorat, Layer, LayerFeature, LayerGroup
from app.modules.inventory.models import Agent
from app.modules.layers import router as layers_router
from app.modules.layers import service as layers_service
from app.modules.notify import outbox
from app.modules.ops import crew
from app.modules.ops.crew_router import FieldDevice, FieldStaff
from app.modules.ops.models import FieldAgent, StaffDevice, Unit
from app.modules.schedule.exchange import agent_of
from app.modules.settings import service as platform_settings
from app.modules.survey import domain
from app.modules.survey import schemas as s
from app.modules.survey import service as svc
from app.modules.survey.models import (
    Assignee,
    Capture,
    Conflict,
    Point,
    Preset,
    SurveyLayer,
    TeamGroup,
    TeamMember,
)
from app.modules.sync import domain as sync_domain

router = APIRouter(prefix="/api/v1/staff/survey", tags=["staff", "survey"])
crew_router = APIRouter(prefix="/api/v1/crew/survey", tags=["crew"])
Session = Annotated[AsyncSession, Depends(get_session)]
GROUP_KEY = "field_survey"
# The code of a point: N new from the field, E from the layer called up, M added by the administrator, T by the team.
CODE = {"field": "N", "existing": "E", "admin": "M", "team": "T"}
GROUP_NAME = {"ar": "مسح ميداني", "fr": "Relevé de terrain", "en": "Field survey"}


async def _staff(principal: CurrentPrincipal) -> Principal:
    if not principal.is_staff or not principal.roles:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    return principal


Staff = Annotated[Principal, Depends(_staff)]


def _admin(p: Principal) -> None:
    if not svc.is_admin(p):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "system_administrator_only")


async def _layer(session: AsyncSession, p: Principal, layer_id: uuid.UUID, *, manage: bool = False) -> SurveyLayer:
    layer = await session.get(SurveyLayer, layer_id)
    if layer is None or not svc.works_on(p, layer):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "layer_not_found")
    if manage:
        _admin(p)
    return layer


async def _point(session: AsyncSession, p: Principal, point_id: uuid.UUID) -> tuple[Point, SurveyLayer]:
    point = await session.get(Point, point_id)
    if point is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "point_not_found")
    return point, await _layer(session, p, point.layer_id)


async def _record(session: AsyncSession, p: Principal, action: str, target: str, **details: Any) -> None:
    await audit.record(
        session, actor=audit.actor_of(p), action=f"survey.{action}", target=target, details=details or None
    )


# ---------------------------------------------------------------- building the answers


async def _map_status(session: AsyncSession, layer: SurveyLayer) -> str | None:
    key = layer.target_layer_key or layer.source_layer_key
    if not key:
        return None
    return await session.scalar(select(Layer.status).where(Layer.key == key, Layer.deleted_at.is_(None)))


async def _layer_out(session: AsyncSession, layer: SurveyLayer, p: Principal) -> s.LayerOut:
    states = dict(
        (
            await session.execute(
                select(Point.state, func.count(Point.id)).where(Point.layer_id == layer.id).group_by(Point.state)
            )
        ).all()
    )
    conflicts = await session.scalar(
        select(func.count(Conflict.id)).where(Conflict.layer_id == layer.id, Conflict.status == "open")
    )
    captures = await session.scalar(
        select(func.count(Capture.id)).where(Capture.layer_id == layer.id, Capture.status != "withdrawn")
    )
    return s.LayerOut(
        id=layer.id,
        key=layer.key,
        name=layer.name,
        one=layer.one,
        colour=layer.colour,
        icon=layer.icon,
        radius_m=layer.radius_m,
        accuracy_m=layer.accuracy_m,
        area=list(layer.area or []),
        campaign=layer.campaign,
        fields=layer.fields or [],
        source_layer_key=layer.source_layer_key,
        target_layer_key=layer.target_layer_key,
        map_status=await _map_status(session, layer),
        team=[s.TeamMemberIn(subject=t, name=(layer.team_names or {}).get(t, "")) for t in layer.team or []],
        team_can_delete=layer.team_can_delete,
        can_delete=svc.is_admin(p) or (svc.works_on(p, layer) and layer.team_can_delete),
        status=layer.status,
        published_version=layer.published_version,
        published_at=layer.published_at,
        published_by_name=layer.published_by_name,
        counts={
            "proposed": int(states.get("proposed", 0)),
            "approved": int(states.get("approved", 0)),
            "rejected": int(states.get("rejected", 0)),
            "conflicts": int(conflicts or 0),
            "captures": int(captures or 0),
        },
        can_manage=svc.is_admin(p),
    )


def _capture_out(c: Capture, numbers: dict[uuid.UUID, int] | None = None) -> s.CaptureOut:
    return s.CaptureOut(
        id=c.id,
        client_id=c.client_id,
        layer_id=c.layer_id,
        agent_name=c.agent_name,
        lat=round(c.lat, 6),
        lon=round(c.lon, 6),
        accuracy_m=c.accuracy_m,
        captured_at=c.captured_at,
        received_at=c.received_at,
        values=c.values or {},
        status=c.status,
        weak_decision=c.weak_decision,
        point_id=c.point_id,
        point_number=(numbers or {}).get(c.point_id) if c.point_id else None,
    )


async def _points_out(
    session: AsyncSession, points: list[Point], open_ids: set[uuid.UUID] | None = None
) -> list[s.PointOut]:
    if not points:
        return []
    ids = [p.id for p in points]
    agents: dict[uuid.UUID, set[str]] = {i: set() for i in ids}
    counts: dict[uuid.UUID, int] = dict.fromkeys(ids, 0)
    for c in await session.scalars(select(Capture).where(Capture.point_id.in_(ids))):
        if svc.usable(c) and c.point_id is not None:
            agents[c.point_id].add(c.subject)
            counts[c.point_id] += 1
    if open_ids is None:
        open_ids = set()
        for a, b in (
            await session.execute(
                select(Conflict.point_id, Conflict.other_point_id).where(
                    Conflict.status == "open", or_(Conflict.point_id.in_(ids), Conflict.other_point_id.in_(ids))
                )
            )
        ).all():
            open_ids |= {x for x in (a, b) if x}
    return [
        s.PointOut(
            id=p.id,
            layer_id=p.layer_id,
            number=p.number,
            code=f"{CODE[p.origin]}{p.number:02d}",
            lat=round(p.lat, 6),
            lon=round(p.lon, 6),
            accuracy_m=round(p.accuracy_m, 1) if p.accuracy_m is not None else None,
            gouvernorat_code=p.gouvernorat_code,
            delegation_id=p.delegation_id,
            values=p.values or {},
            origin=p.origin,
            feature_ref=p.feature_ref,
            state=p.state,
            locked=p.locked,
            moved_from=p.moved_from,
            agents=len(agents[p.id]),
            captures=counts[p.id],
            proposal=domain.proposal(p.state, len(agents[p.id]), p.id in open_ids),
            decided_by_name=p.decided_by_name,
            decided_at=p.decided_at,
        )
        for p in points
    ]


async def _conflicts_out(session: AsyncSession, rows: list[Conflict]) -> list[s.ConflictOut]:
    pids = {x for c in rows for x in (c.point_id, c.other_point_id) if x}
    points = list(await session.scalars(select(Point).where(Point.id.in_(pids)))) if pids else []
    pout = {p.id: p for p in await _points_out(session, points)}
    numbers = {p.id: p.number for p in points}
    cids = {c.capture_id for c in rows if c.capture_id}
    caps = {c.id: c for c in await session.scalars(select(Capture).where(Capture.id.in_(cids)))} if cids else {}
    return [
        s.ConflictOut(
            id=c.id,
            key=c.key,
            kind=c.kind,
            layer_id=c.layer_id,
            point=pout.get(c.point_id) if c.point_id else None,
            other=pout.get(c.other_point_id) if c.other_point_id else None,
            capture=_capture_out(caps[c.capture_id], numbers) if c.capture_id in caps else None,
            distance_m=c.distance_m,
            detail=c.detail or {},
            status=c.status,
            resolution=c.resolution,
            resolved_by_name=c.resolved_by_name,
            resolved_at=c.resolved_at,
        )
        for c in rows
    ]


async def _assignees_out(session: AsyncSession, layer_id: uuid.UUID) -> list[s.AssigneeOut]:
    out: list[s.AssigneeOut] = []
    for a in await session.scalars(select(Assignee).where(Assignee.layer_id == layer_id).order_by(Assignee.created_at)):
        label = ""
        if a.agent_id:
            agent = await session.get(Agent, a.agent_id)
            label = f"{agent.full_name} · {agent.matricule}" if agent else ""
        elif a.unit_id:
            unit = await session.get(Unit, a.unit_id)
            label = unit.name_ar if unit else ""
        elif a.gouvernorat_code:
            g = await session.get(Gouvernorat, a.gouvernorat_code)
            label = f"ولاية {g.name_ar}" if g else ""
        elif a.group_id:
            grp = await session.get(TeamGroup, a.group_id)
            label = grp.name if grp else ""
        out.append(
            s.AssigneeOut(
                id=a.id,
                kind=a.kind,
                agent_id=a.agent_id,
                unit_id=a.unit_id,
                gouvernorat_code=a.gouvernorat_code,
                group_id=a.group_id,
                label=label,
            )
        )
    return out


async def _groups_out(session: AsyncSession) -> list[s.GroupOut]:
    members: dict[uuid.UUID, list[uuid.UUID]] = {}
    for m in await session.scalars(select(TeamMember)):
        members.setdefault(m.group_id, []).append(m.agent_id)
    return [
        s.GroupOut(id=g.id, name=g.name, agent_ids=members.get(g.id, []))
        for g in await session.scalars(select(TeamGroup).order_by(TeamGroup.name))
    ]


# ---------------------------------------------------------------- layers, fields, team, assignment


@router.get("", response_model=s.Overview)
async def overview(principal: Staff, session: Session) -> s.Overview:
    layers = [
        lay
        for lay in await session.scalars(select(SurveyLayer).order_by(SurveyLayer.created_at))
        if svc.works_on(principal, lay)
    ]
    if not layers and not svc.is_admin(principal):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "system_administrator_only")
    return s.Overview(
        layers=[await _layer_out(session, lay, principal) for lay in layers],
        groups=await _groups_out(session) if svc.is_admin(principal) else [],
        presets=await _presets(session),
        can_manage=svc.is_admin(principal),
    )


async def _presets(session: AsyncSession) -> list[s.PresetOut]:
    """The kinds of layer of the settings: the built-in ones (overridden by a saved row), then those added."""
    rows = {p.key: p for p in await session.scalars(select(Preset).order_by(Preset.updated_at))}
    out = []
    for key, t in domain.TEMPLATES.items():
        r = rows.pop(key, None)
        out.append(
            s.PresetOut(
                key=key,
                name=r.name,
                radius_m=r.radius_m,
                fields=r.fields,
                builtin=True,
                updated_by_name=r.updated_by_name,
            )
            if r
            else s.PresetOut(key=key, name=t["name"], radius_m=t["radius_m"], fields=t["fields"], builtin=True)
        )
    out += [
        s.PresetOut(
            key=r.key,
            name=r.name,
            radius_m=r.radius_m,
            fields=r.fields,
            builtin=False,
            updated_by_name=r.updated_by_name,
        )
        for r in rows.values()
    ]
    return out


@router.put("/presets/{key}", response_model=list[s.PresetOut])
async def put_preset(principal: Staff, session: Session, key: str, body: s.PresetIn) -> list[s.PresetOut]:
    """Add a kind of layer to the settings (name and merge distance), or change one."""
    _admin(principal)
    if not re.fullmatch(r"[a-z][a-z0-9_]{1,39}", key):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "bad_key")
    row = await session.get(Preset, key)
    fields = [f.model_dump() for f in body.fields] if body.fields is not None else None
    if row is None:
        builtin = domain.TEMPLATES.get(key)
        row = Preset(
            key=key,
            name=body.name,
            radius_m=body.radius_m,
            fields=fields if fields is not None else (builtin["fields"] if builtin else domain.BASE_FIELDS),
        )
        session.add(row)
    else:
        row.name, row.radius_m = body.name, body.radius_m
        if fields is not None:
            row.fields = fields
    row.updated_by_name = audit.name_of(principal)
    row.updated_at = svc.now()
    await _record(session, principal, "preset", f"survey-preset:{key}", radius_m=body.radius_m)
    await session.flush()
    out = await _presets(session)
    await session.commit()
    return out


@router.delete("/presets/{key}", response_model=list[s.PresetOut])
async def delete_preset(principal: Staff, session: Session, key: str) -> list[s.PresetOut]:
    """Remove a kind added to the settings (a built-in kind returns to its first values); layers keep theirs."""
    _admin(principal)
    row = await session.get(Preset, key)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "preset_not_found")
    await session.delete(row)
    await _record(session, principal, "preset_delete", f"survey-preset:{key}")
    await session.flush()
    out = await _presets(session)
    await session.commit()
    return out


@router.post("/layers", response_model=s.LayerOut, status_code=status.HTTP_201_CREATED)
async def create_layer(principal: Staff, session: Session, body: s.LayerIn) -> s.LayerOut:
    _admin(principal)
    if await session.scalar(select(SurveyLayer.id).where(SurveyLayer.key == body.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "key_taken")
    template = next((p for p in await _presets(session) if p.key == body.template), None)
    if body.template and template is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_template")
    fields = (
        [f.model_dump() for f in body.fields]
        if body.fields is not None
        else (template.fields if template else domain.BASE_FIELDS)
    )
    radius = body.radius_m or (template.radius_m if template else domain.DEFAULT_RADIUS_M)
    layer = SurveyLayer(
        key=body.key,
        name=body.name,
        one=body.one,
        colour=body.colour,
        icon=body.icon,
        radius_m=radius,
        accuracy_m=body.accuracy_m,
        area=sorted(set(body.area)),
        campaign=body.campaign,
        fields=fields,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(layer)
    await session.flush()
    await _record(session, principal, "layer_create", f"survey:{layer.key}")
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


@router.get("/layers/{layer_id}", response_model=s.LayerOut)
async def get_layer(principal: Staff, session: Session, layer_id: uuid.UUID) -> s.LayerOut:
    return await _layer_out(session, await _layer(session, principal, layer_id), principal)


@router.patch("/layers/{layer_id}", response_model=s.LayerOut)
async def update_layer(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.LayerPatch) -> s.LayerOut:
    layer = await _layer(session, principal, layer_id, manage=True)
    data = body.model_dump(exclude_unset=True)
    if "fields" in data and body.fields is not None:
        data["fields"] = [f.model_dump() for f in body.fields]
    if "area" in data and data["area"] is not None:
        data["area"] = sorted(set(data["area"]))
    radius_changed = "radius_m" in data and data["radius_m"] != layer.radius_m
    for k, v in data.items():
        if v is not None:
            setattr(layer, k, v)
    layer.updated_at = svc.now()
    await _record(session, principal, "layer_update", f"survey:{layer.key}", changed=sorted(data))
    if radius_changed or "fields" in data:
        await svc.recompute(session, {layer.id})
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


@router.delete("/layers/{layer_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_layer(
    principal: Staff,
    session: Session,
    layer_id: uuid.UUID,
    confirm: Annotated[str, Query(max_length=120)],
    with_map: bool = False,
    reason: Annotated[str, Query(max_length=500)] = "",
) -> Response:
    """Delete a survey layer (its captures, points and conflicts), typing its name to confirm; with ``with_map`` the
    layer registered on the map goes to the bin of the map layers too (restorable there), once hidden."""
    layer = await _layer(session, principal, layer_id)
    admin = svc.is_admin(principal)
    if not (admin or layer.team_can_delete):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "delete_withheld")
    if with_map and not admin:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "system_administrator_only")
    if confirm.strip() != layer.name:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "confirm_with_the_name")
    if with_map:
        key = layer.target_layer_key
        target = await session.scalar(select(Layer).where(Layer.key == key)) if key else None
        if target is not None and target.deleted_at is None:
            if target.status == "published":
                raise HTTPException(status.HTTP_409_CONFLICT, "hide_the_layer_first")
            target.deleted_at, target.deleted_by = svc.now(), audit.actor_of(principal)
            target.delete_reason = reason or f"مسح ميداني: حذف «{layer.name}»"
            layers_service.sync_columns(target)
            await layers_router._revise(session, target, principal, "delete", target.delete_reason)
    await _record(session, principal, "layer_delete", f"survey:{layer.key}", with_map=with_map)
    async with as_system(session):
        await session.delete(layer)
        await session.flush()
        await svc.draw_conflicts(session)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.put("/layers/{layer_id}/team", response_model=s.LayerOut)
async def set_team(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.TeamIn) -> s.LayerOut:
    """Lend the layer to a mapping team (or take it back with an empty list)."""
    layer = await _layer(session, principal, layer_id, manage=True)
    layer.team = [m.subject for m in body.members]
    layer.team_names = {m.subject: m.name for m in body.members}
    layer.team_can_delete = body.can_delete
    layer.updated_at = svc.now()
    await _record(session, principal, "team", f"survey:{layer.key}", members=len(body.members))
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


@router.get("/layers/{layer_id}/assignees", response_model=list[s.AssigneeOut])
async def get_assignees(principal: Staff, session: Session, layer_id: uuid.UUID) -> list[s.AssigneeOut]:
    await _layer(session, principal, layer_id, manage=True)
    return await _assignees_out(session, layer_id)


@router.put("/layers/{layer_id}/assignees", response_model=list[s.AssigneeOut])
async def set_assignees(
    principal: Staff, session: Session, layer_id: uuid.UUID, body: s.AssigneesIn
) -> list[s.AssigneeOut]:
    layer = await _layer(session, principal, layer_id, manage=True)
    before = set(await svc.assigned_agents(session, layer.id))
    for old in await session.scalars(select(Assignee).where(Assignee.layer_id == layer.id)):
        await session.delete(old)
    await session.flush()
    for a in body.assignees:
        ref = {"agent": a.agent_id, "unit": a.unit_id, "gouvernorat": a.gouvernorat_code, "group": a.group_id}[a.kind]
        if ref is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, f"{a.kind}_required")
        session.add(
            Assignee(
                layer_id=layer.id,
                kind=a.kind,
                **{f"{a.kind}_id" if a.kind != "gouvernorat" else "gouvernorat_code": ref},
            )
        )
    await session.flush()
    added = [i for i in await svc.assigned_agents(session, layer.id) if i not in before]
    await _push(session, added, layer.id)
    await _record(session, principal, "assign", f"survey:{layer.key}", rows=len(body.assignees), new=len(added))
    out = await _assignees_out(session, layer.id)
    await session.commit()
    return out


PUSH_TITLE = outbox.localized("مهمة مسح ميداني", "Mission de relevé de terrain", "Field survey assignment")
PUSH_BODY = outbox.localized(
    "افتح «مسح ميداني» في التطبيق.", "Ouvrez « Relevé de terrain » dans l'application.", "Open «Field survey»."
)


async def _push(session: AsyncSession, agent_ids: list[uuid.UUID], layer_id: uuid.UUID) -> int:
    """A content-free push to the phones of the newly assigned agents: the screen appears without an app update."""
    if not agent_ids:
        return 0
    matricules = list(await session.scalars(select(Agent.matricule).where(Agent.id.in_(agent_ids))))
    if not matricules:
        return 0
    devices = await session.scalars(
        select(StaffDevice)
        .join(FieldAgent, FieldAgent.id == StaffDevice.agent_id)
        .where(
            FieldAgent.matricule.in_(matricules), StaffDevice.revoked_at.is_(None), StaffDevice.push_token.is_not(None)
        )
    )
    n = 0
    for d in devices:
        assert d.push_token is not None
        outbox.staff_push(
            session,
            d.push_token,
            d.platform,
            "survey",
            {"id": str(layer_id), "what": "assigned"},
            title=PUSH_TITLE,
            body=PUSH_BODY,
        )
        n += 1
    return n


@router.get("/agents", response_model=list[dict[str, Any]])
async def find_agents(
    principal: Staff, session: Session, q: Annotated[str, Query(min_length=2, max_length=60)]
) -> list[dict[str, Any]]:
    _admin(principal)
    like = f"%{q}%"
    rows = await session.scalars(
        select(Agent)
        .where(or_(Agent.full_name.ilike(like), Agent.matricule.ilike(like)))
        .order_by(Agent.full_name)
        .limit(30)
    )
    return [
        {
            "id": a.id,
            "full_name": a.full_name,
            "matricule": a.matricule,
            "unit_id": a.unit_id,
            "gouvernorat_code": a.gouvernorat_code,
        }
        for a in rows
    ]


@router.post("/groups", response_model=s.GroupOut, status_code=status.HTTP_201_CREATED)
async def create_group(principal: Staff, session: Session, body: s.GroupIn) -> s.GroupOut:
    _admin(principal)
    if await session.scalar(select(TeamGroup.id).where(TeamGroup.name == body.name)):
        raise HTTPException(status.HTTP_409_CONFLICT, "name_taken")
    group = TeamGroup(name=body.name)
    session.add(group)
    await session.flush()
    for a in set(body.agent_ids):
        session.add(TeamMember(group_id=group.id, agent_id=a))
    await session.flush()
    await _record(session, principal, "group_create", f"survey-group:{group.id}", members=len(body.agent_ids))
    await session.commit()
    return s.GroupOut(id=group.id, name=group.name, agent_ids=sorted(set(body.agent_ids)))


@router.put("/groups/{group_id}", response_model=s.GroupOut)
async def update_group(principal: Staff, session: Session, group_id: uuid.UUID, body: s.GroupIn) -> s.GroupOut:
    _admin(principal)
    group = await session.get(TeamGroup, group_id)
    if group is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "group_not_found")
    group.name = body.name
    for m in await session.scalars(select(TeamMember).where(TeamMember.group_id == group.id)):
        await session.delete(m)
    await session.flush()
    for a in set(body.agent_ids):
        session.add(TeamMember(group_id=group.id, agent_id=a))
    await session.flush()
    await _record(session, principal, "group_update", f"survey-group:{group.id}", members=len(body.agent_ids))
    await session.commit()
    return s.GroupOut(id=group.id, name=group.name, agent_ids=sorted(set(body.agent_ids)))


# ---------------------------------------------------------------- an existing layer of the map


@router.get("/existing", response_model=list[s.ExistingLayer])
async def existing_layers(principal: Staff, session: Session) -> list[s.ExistingLayer]:
    """The layers of the map the administrator may call up (a layer of shapes is a fixed reference, not surveyed)."""
    _admin(principal)
    taken = dict((await session.execute(select(SurveyLayer.source_layer_key, SurveyLayer.name))).all())
    rows = (
        await session.execute(
            select(Layer, func.count(LayerFeature.id), func.count(LayerFeature.shape))
            .outerjoin(LayerFeature, LayerFeature.layer_id == Layer.id)
            .where(Layer.deleted_at.is_(None))
            .group_by(Layer.id)
            .order_by(Layer.key)
        )
    ).all()
    return [
        s.ExistingLayer(
            key=lay.key,
            name=lay.name,
            colour=lay.colour,
            status=lay.status,
            features=n,
            points=shapes == 0,
            surveyed_by=taken.get(lay.key),
        )
        for lay, n, shapes in rows
    ]


@router.post("/layers/from-existing", response_model=s.LayerOut, status_code=status.HTTP_201_CREATED)
async def call_up(principal: Staff, session: Session, body: s.CallUpIn) -> s.LayerOut:
    """Call up a layer of the map: its places enter the survey as approved points with their cards; publishing
    updates the same layer as a new version (never a second layer)."""
    _admin(principal)
    source = await session.scalar(select(Layer).where(Layer.key == body.layer_key, Layer.deleted_at.is_(None)))
    if source is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "layer_not_found")
    if await session.scalar(select(SurveyLayer.id).where(SurveyLayer.source_layer_key == source.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "already_called_up")
    if await session.scalar(select(SurveyLayer.id).where(SurveyLayer.key == body.key)):
        raise HTTPException(status.HTTP_409_CONFLICT, "key_taken")
    if await session.scalar(
        select(func.count(LayerFeature.id)).where(LayerFeature.layer_id == source.id, LayerFeature.shape.is_not(None))
    ):
        raise HTTPException(status.HTTP_409_CONFLICT, "shapes_are_a_reference")
    rows = (
        await session.execute(
            select(LayerFeature, layers_service.LAT, layers_service.LON).where(
                LayerFeature.layer_id == source.id, LayerFeature.hidden.is_(False)
            )
        )
    ).all()
    keys: list[str] = []
    for f, _, _ in rows:
        keys += [k for k in (f.props or {}) if k not in keys and k not in ("name", "phone")]
    extra = [domain._f(k, k) for k in keys if re.fullmatch(r"[a-z][a-z0-9_]{0,39}", k)][:30]
    fields = [*domain.BASE_FIELDS[:1], domain._f("phone", "الهاتف", "phone"), *extra]
    layer = SurveyLayer(
        key=body.key,
        name=source.name.get("ar") or source.key,
        one=body.one,
        colour=source.colour,
        icon=source.icon,
        radius_m=body.radius_m,
        accuracy_m=body.accuracy_m,
        area=sorted(source.scope or []),
        campaign=body.campaign,
        fields=fields,
        source_layer_key=source.key,
        target_layer_key=source.key,
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(layer)
    await session.flush()
    for i, (f, lat, lon) in enumerate(rows, start=1):
        values = {"name": f.name, **({"phone": f.phone} if f.phone else {}), **(f.props or {})}
        session.add(
            Point(
                layer_id=layer.id,
                number=i,
                lat=float(lat),
                lon=float(lon),
                origin="existing",
                feature_ref=f.ref,
                values=values,
                locked=True,
                state="approved",
                gouvernorat_code=f.gouvernorat_code,
                delegation_id=f.delegation_id,
                decided_by_name=source.updated_by_name,
            )
        )
    await session.flush()
    await svc.draw_conflicts(session)
    await _record(session, principal, "call_up", f"survey:{layer.key}", source=source.key, places=len(rows))
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


# ---------------------------------------------------------------- the survey map, conflicts, duplicates, proposal


@router.get("/layers/{layer_id}/map", response_model=s.MapOut)
async def survey_map(principal: Staff, session: Session, layer_id: uuid.UUID) -> s.MapOut:
    layer = await _layer(session, principal, layer_id)
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id).order_by(Point.number)))
    numbers = {p.id: p.number for p in points}
    caps = list(
        await session.scalars(
            select(Capture).where(Capture.layer_id == layer.id).order_by(Capture.captured_at.desc()).limit(5000)
        )
    )
    others: list[Point] = []
    if points:
        lat0, lat1 = min(p.lat for p in points) - 0.01, max(p.lat for p in points) + 0.01
        lon0, lon1 = min(p.lon for p in points) - 0.01, max(p.lon for p in points) + 0.01
        others = list(
            await session.scalars(
                select(Point)
                .where(Point.layer_id != layer.id, Point.lat.between(lat0, lat1), Point.lon.between(lon0, lon1))
                .limit(2000)
            )
        )
    return s.MapOut(
        layer=await _layer_out(session, layer, principal),
        points=await _points_out(session, points),
        captures=[_capture_out(c, numbers) for c in caps],
        others=await _points_out(session, others),
    )


@router.get("/conflicts", response_model=s.ConflictsOut)
async def conflicts(
    principal: Staff,
    session: Session,
    layer_id: uuid.UUID | None = None,
    include_resolved: bool = False,
) -> s.ConflictsOut:
    layers = [lay for lay in await session.scalars(select(SurveyLayer)) if svc.works_on(principal, lay)]
    if layer_id is not None:
        layers = [lay for lay in layers if lay.id == layer_id]
        if not layers:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "layer_not_found")
    ids = [lay.id for lay in layers]
    ids = ids or [uuid.uuid4()]
    # A conflict between two layers shows in both (it is filed under the point to settle first).
    q = select(Conflict).where(
        or_(
            Conflict.layer_id.in_(ids),
            Conflict.other_point_id.in_(select(Point.id).where(Point.layer_id.in_(ids))),
        )
    )
    if not include_resolved:
        q = q.where(Conflict.status == "open")
    rows = list(await session.scalars(q.order_by(Conflict.status, Conflict.kind, Conflict.created_at)))
    dup_points = list(
        await session.scalars(select(Point).where(Point.layer_id.in_(ids or [uuid.uuid4()])).order_by(Point.number))
    )
    duplicates = [p for p in await _points_out(session, dup_points) if p.captures >= 2]
    counts: dict[str, int] = {}
    for c in rows:
        if c.status == "open":
            counts[c.kind] = counts.get(c.kind, 0) + 1
    return s.ConflictsOut(conflicts=await _conflicts_out(session, rows), duplicates=duplicates, counts=counts)


@router.post("/conflicts/{conflict_id}/resolve", response_model=s.ConflictOut)
async def resolve(principal: Staff, session: Session, conflict_id: uuid.UUID, body: s.ResolveIn) -> s.ConflictOut:
    conflict = await session.get(Conflict, conflict_id)
    if conflict is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "conflict_not_found")
    await _layer(session, principal, conflict.layer_id)
    if conflict.status != "open":
        raise HTTPException(status.HTTP_409_CONFLICT, "already_resolved")
    allowed = {
        "cross": {"adjacent", "move", "drop"},
        "border": {"separate", "merge"},
        "weak": {"accept", "reject"},
        "diff": {"keep"},
        "withdrawn": {"keep", "remove"},
        "update": {"update", "keep"},
    }[conflict.kind]
    if body.action not in allowed:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "action_not_allowed")
    by = audit.name_of(principal)
    touched: set[uuid.UUID] = {conflict.layer_id}
    async with as_system(session):
        point = await session.get(Point, conflict.point_id) if conflict.point_id else None
        other = await session.get(Point, conflict.other_point_id) if conflict.other_point_id else None
        if body.action == "move":
            target = await session.get(SurveyLayer, body.to_layer_id) if body.to_layer_id else None
            if point is None or target is None or not svc.works_on(principal, target) or target.id == point.layer_id:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "target_layer_required")
            source = await session.get(SurveyLayer, point.layer_id)
            await svc.pin(session, point)
            point.moved_from = source.name if source else None
            point.layer_id = target.id
            point.number = await svc._next_number(session, target.id) + 1
            svc.decided(point, by)
            touched |= {target.id}
        elif body.action in ("drop", "remove"):
            assert point is not None
            await svc.pin(session, point)
            svc.decided(point, by, "rejected")
        elif body.action == "separate":
            assert point is not None and other is not None
            for p in (point, other):
                await svc.pin(session, p)
                svc.decided(p, by)
        elif body.action == "merge":
            assert point is not None and other is not None
            layer = await session.get(SurveyLayer, point.layer_id)
            assert layer is not None
            await svc.merge_points(session, [other, point], layer, None, by)
        elif body.action in ("accept", "reject"):
            cap = await session.get(Capture, conflict.capture_id) if conflict.capture_id else None
            assert cap is not None
            cap.weak_decision = "accepted" if body.action == "accept" else "rejected"
        elif body.action == "update":
            assert point is not None
            changes = (conflict.detail or {}).get("changes", {})
            point.values = {**(point.values or {}), **{k: v[1] for k, v in changes.items()}}
            svc.decided(point, by)
        elif body.action == "keep" and point is not None and conflict.kind == "diff":
            await svc.pin(session, point)
            svc.decided(point, by)
        conflict = await session.get(Conflict, conflict_id) or conflict
        await svc.settle(session, conflict, body.action, by)
        await session.flush()
        await svc.recompute(session, touched)
        await _record(
            session, principal, "resolve", f"survey-conflict:{conflict_id}", kind=conflict.kind, how=body.action
        )
        fresh = await session.get(Conflict, conflict_id)
        out = (await _conflicts_out(session, [fresh]))[0] if fresh is not None else None
    await session.commit()
    if out is None:  # merged away with its points
        raise HTTPException(status.HTTP_410_GONE, "merged")
    return out


@router.post("/points/{point_id}/split", response_model=list[s.PointOut])
async def split_point(principal: Staff, session: Session, point_id: uuid.UUID, body: s.SplitIn) -> list[s.PointOut]:
    point, layer = await _point(session, principal, point_id)
    async with as_system(session):
        try:
            points = await svc.split(session, point, layer, body.groups, audit.name_of(principal))
        except ValueError as e:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, str(e)) from e
        await session.flush()
        await svc.recompute(session, {layer.id})
        await _record(session, principal, "split", f"survey-point:{point.id}", into=len(points))
        out = await _points_out(session, points)
    await session.commit()
    return out


@router.post("/points/merge", response_model=s.PointOut)
async def merge_points(principal: Staff, session: Session, body: s.MergeIn) -> s.PointOut:
    points = list(await session.scalars(select(Point).where(Point.id.in_(body.point_ids))))
    if len(points) != len(set(body.point_ids)) or len({p.layer_id for p in points}) != 1:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "points_of_one_layer_required")
    layer = await _layer(session, principal, points[0].layer_id)
    if body.at is not None and body.at not in body.point_ids:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "at_must_be_one_of_the_points")
    async with as_system(session):
        keep = await svc.merge_points(session, points, layer, body.at, audit.name_of(principal))
        await svc.recompute(session, {layer.id})
        await _record(session, principal, "merge", f"survey-point:{keep.id}", points=len(points))
        out = (await _points_out(session, [keep]))[0]
    await session.commit()
    return out


@router.post("/layers/{layer_id}/decide", response_model=list[s.PointOut])
async def decide(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.DecideIn) -> list[s.PointOut]:
    """Approve, reject or put back to the proposal points of the layer (the mapping team too)."""
    layer = await _layer(session, principal, layer_id)
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id, Point.id.in_(body.point_ids))))
    if len(points) != len(set(body.point_ids)):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "point_not_found")
    by = audit.name_of(principal)
    async with as_system(session):
        for p in points:
            if body.state == "proposed":
                if p.origin != "field":
                    raise HTTPException(status.HTTP_409_CONFLICT, "only_field_points")
                p.state = "proposed"
                p.locked = False
                for c in await session.scalars(select(Capture).where(Capture.point_id == p.id)):
                    c.pinned = False
                svc.decided(p, by)
            else:
                await svc.pin(session, p)
                svc.decided(p, by, body.state)
        await session.flush()
        await svc.recompute(session, {layer.id})
        await _record(session, principal, "decide", f"survey:{layer.key}", state=body.state, points=len(points))
        fresh = list(await session.scalars(select(Point).where(Point.id.in_([p.id for p in points]))))
        out = await _points_out(session, fresh)
    await session.commit()
    return out


@router.post("/layers/{layer_id}/approve-confirmed", response_model=s.LayerOut)
async def approve_confirmed(principal: Staff, session: Session, layer_id: uuid.UUID) -> s.LayerOut:
    """Approve at once every point confirmed by two agents or more and in no open conflict."""
    layer = await _layer(session, principal, layer_id)
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id, Point.state == "proposed")))
    chosen = [p.id for p in await _points_out(session, points) if p.proposal == "confirmed"]
    async with as_system(session):
        for p in points:
            if p.id in chosen:
                await svc.pin(session, p)
                svc.decided(p, audit.name_of(principal), "approved")
        await session.flush()
        await svc.recompute(session, {layer.id})
        await _record(session, principal, "approve_confirmed", f"survey:{layer.key}", points=len(chosen))
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


@router.patch("/points/{point_id}", response_model=s.PointOut)
async def update_point(principal: Staff, session: Session, point_id: uuid.UUID, body: s.ValuesIn) -> s.PointOut:
    """Update the card of a point (and move it by hand); the computation no longer changes it."""
    point, layer = await _point(session, principal, point_id)
    async with as_system(session):
        point.values = {k: v for k, v in {**(point.values or {}), **body.values}.items() if v not in (None, "")}
        if body.lat is not None and body.lon is not None:
            point.lat, point.lon = body.lat, body.lon
            point.place_fixed = True
            await svc._locate(session, [point])
        await svc.pin(session, point)
        svc.decided(point, audit.name_of(principal))
        await session.flush()
        await svc.recompute(session, {layer.id})
        await _record(session, principal, "card", f"survey-point:{point.id}", keys=sorted(body.values))
        out = (await _points_out(session, [point]))[0]
    await session.commit()
    return out


# ---------------------------------------------------------------- the administrator adds points


async def _hidden_first(session: AsyncSession, layer: SurveyLayer) -> None:
    """Points are added to a layer of the map only while it is hidden from the rooms (Yamen 2026-11-16)."""
    if await _map_status(session, layer) == "published":
        raise HTTPException(status.HTTP_409_CONFLICT, "hide_the_layer_first")


@router.post("/layers/{layer_id}/points", response_model=s.PointOut, status_code=status.HTTP_201_CREATED)
async def add_point(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.PointIn) -> s.PointOut:
    """One point placed by hand on the map. The administrator's is approved at once; the mapping team's enters the
    proposal («added by the mapping team») and is approved like any point. Never on a layer shown in the rooms."""
    layer = await _layer(session, principal, layer_id)
    admin = svc.is_admin(principal)
    await _hidden_first(session, layer)
    point = Point(
        layer_id=layer.id,
        number=await svc._next_number(session, layer.id) + 1,
        lat=body.lat,
        lon=body.lon,
        accuracy_m=body.accuracy_m,
        origin="admin" if admin else "team",
        values=body.values,
        locked=True,
        state="approved" if admin else "proposed",
        decided_by_name=audit.name_of(principal),
        decided_at=svc.now(),
    )
    async with as_system(session):
        session.add(point)
        await session.flush()
        await svc._locate(session, [point])
        await svc.draw_conflicts(session)
        await _record(session, principal, "add_point", f"survey:{layer.key}", number=point.number, team=not admin)
        out = (await _points_out(session, [point]))[0]
    await session.commit()
    return out


@router.post("/layers/{layer_id}/points/bulk", response_model=s.BulkOut, status_code=status.HTTP_201_CREATED)
async def add_points(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.BulkIn) -> s.BulkOut:
    """A group of points from a file (CSV / GeoJSON read by the dashboard): they enter as captures, so the table
    shows the duplicates and conflicts to merge, split or settle before anything is approved."""
    layer = await _layer(session, principal, layer_id, manage=True)
    await _hidden_first(session, layer)
    before = set(await session.scalars(select(Point.id).where(Point.layer_id == layer.id)))
    at = svc.now()
    name = f"ملف: {body.source}" if body.source else "مدير النظام"
    caps = []
    for row in body.points:
        c = Capture(
            client_id=uuid.uuid4(),
            layer_id=layer.id,
            gouvernorat_code=0,
            subject=audit.actor_of(principal),
            agent_name=name,
            lat=row.lat,
            lon=row.lon,
            accuracy_m=row.accuracy_m,
            captured_at=at,
            values=row.values,
            status="ok",
        )
        caps.append(c)
    probes = [Point(lat=c.lat, lon=c.lon) for c in caps]
    await svc._locate(session, probes)
    for c, p in zip(caps, probes, strict=True):
        if p.gouvernorat_code is None:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "outside_tunisia")
        c.gouvernorat_code = p.gouvernorat_code
        session.add(c)
    await session.flush()
    await svc.recompute(session, {layer.id})
    ids = [c.id for c in caps]
    joined = set(await session.scalars(select(Capture.point_id).where(Capture.id.in_(ids))))
    # A row of the file on a point already approved: no second point; what it would change on the card is a row of
    # the table («update the card» or «keep the old»).
    changes = unchanged = 0
    approved = {
        p.id: p
        for p in await session.scalars(select(Point).where(Point.id.in_(joined & before), Point.state == "approved"))
    }
    for c in caps:
        hit = approved.get(c.point_id) if c.point_id else None
        if hit is None:
            continue
        old = hit.values or {}
        diff = {
            k: [old.get(k), v]
            for k, v in (c.values or {}).items()
            if v not in (None, "") and domain._norm(v) != domain._norm(old.get(k, ""))
        }
        if diff:
            changes += 1
            session.add(
                Conflict(
                    key=f"update:{c.id}",
                    kind="update",
                    layer_id=layer.id,
                    point_id=hit.id,
                    capture_id=c.id,
                    detail={"changes": diff, "source": body.source[:120]},
                )
            )
        else:
            unchanged += 1
    outside = sum(1 for p in probes if layer.area and p.gouvernorat_code not in layer.area)
    await session.flush()
    conflicts_n = await session.scalar(
        select(func.count(Conflict.id)).where(Conflict.layer_id == layer.id, Conflict.status == "open")
    )
    await _record(session, principal, "bulk", f"survey:{layer.key}", rows=len(caps), source=body.source[:60])
    await session.commit()
    return s.BulkOut(
        added=len(caps),
        merged_into_existing=len(joined & before),
        changes=changes,
        unchanged=unchanged,
        new_points=len(joined - before),
        outside_area=outside,
        conflicts=int(conflicts_n or 0),
    )


# ---------------------------------------------------------------- integrity, publishing, hiding, export


@router.get("/layers/{layer_id}/check", response_model=s.IntegrityOut)
async def check(principal: Staff, session: Session, layer_id: uuid.UUID) -> s.IntegrityOut:
    layer = await _layer(session, principal, layer_id)
    checks = await svc.integrity(session, layer)
    return s.IntegrityOut(
        ready=all(c.ok for c in checks if c.blocking),
        checks=[s.CheckOut(key=c.key, ok=c.ok, blocking=c.blocking, detail=c.detail) for c in checks],
    )


async def _survey_group(session: AsyncSession, by: str) -> None:
    if await session.get(LayerGroup, GROUP_KEY) is None:
        session.add(LayerGroup(key=GROUP_KEY, name=GROUP_NAME, icon="map", tone="teal", position=90, updated_by=by))
        await session.flush()


@router.post("/layers/{layer_id}/publish", response_model=s.PublishOut)
async def publish(principal: Staff, session: Session, layer_id: uuid.UUID, body: s.PublishIn) -> s.PublishOut:
    """Register the approved points as a version of an ordinary layer of the map, then show it or keep it hidden.
    The administrator alone, even when a mapping team worked on the layer."""
    layer = await _layer(session, principal, layer_id, manage=True)
    checks = await svc.integrity(session, layer)
    failed = [c.key for c in checks if c.blocking and not c.ok]
    if failed:
        raise HTTPException(status.HTTP_409_CONFLICT, {"code": "integrity_failed", "checks": failed})
    actor = audit.actor_of(principal)
    by = audit.name_of(principal)
    key = layer.target_layer_key or layer.source_layer_key
    target = await session.scalar(select(Layer).where(Layer.key == key)) if key else None
    if target is None:
        key = (
            layer.key
            if not await session.scalar(select(Layer.id).where(Layer.key == layer.key))
            else (f"{layer.key[:32]}_survey")
        )
        await _survey_group(session, actor)
        target = Layer(
            key=key,
            name={"ar": layer.name, "fr": layer.name, "en": layer.name},
            icon=layer.icon,
            colour=layer.colour,
            audience="staff",
            source="مسح ميداني",
            licence="",
            to_verify=False,
            created_by=actor,
            updated_by=actor,
            updated_by_name=by,
            status="paused",
            audiences=sorted(set(body.audiences)),
            scope=list(layer.area or []),
            default_on=False,
            fields={},
            actions={"call": True, "directions": True},
            group_key=GROUP_KEY,
        )
        session.add(target)
        await session.flush()
        await layers_router._revise(session, target, principal, "create", body.reason or "مسح ميداني")
    else:
        target.audiences = sorted(set(body.audiences))
    points = list(await session.scalars(select(Point).where(Point.layer_id == layer.id)))
    features = {f.ref: f for f in await session.scalars(select(LayerFeature).where(LayerFeature.layer_id == target.id))}
    card = {f["key"] for f in layer.fields or [] if f.get("card", True)}
    shown = hidden = 0
    for p in points:
        ref = p.feature_ref or f"FS-{layer.key[:20]}-{p.number:04d}"
        values = dict(p.values or {})
        name = str(values.pop("name", "") or f"{layer.one} {p.number}")[:200]
        phone = values.pop("phone", None)
        props = {k: v for k, v in values.items() if k in card or p.origin == "existing"}
        props["survey"] = {
            "version": layer.published_version + 1,
            "origin": p.origin,
            "accuracy_m": p.accuracy_m,
            "approved_by": p.decided_by_name,
        }
        f = features.get(ref)
        if p.state != "approved":
            if f is not None and not f.hidden:
                f.hidden = True
                f.version += 1
                hidden += 1
            continue
        if f is None:
            f = LayerFeature(
                layer_id=target.id,
                ref=ref,
                name=name,
                kind=layer.one,
                phone=str(phone) if phone else None,
                location=layers_service.point(p.lat, p.lon),
                gouvernorat_code=p.gouvernorat_code,
                delegation_id=p.delegation_id,
                props=props,
                updated_by=actor,
            )
            session.add(f)
        else:
            f.name, f.phone, f.props, f.hidden = name, str(phone) if phone else None, props, False
            f.location = layers_service.point(p.lat, p.lon)
            f.gouvernorat_code, f.delegation_id = p.gouvernorat_code, p.delegation_id
            f.updated_by = actor
            f.version += 1
        p.feature_ref = ref
        shown += 1
    target.status = "published" if body.show else "paused"
    target.data_version += 1
    target.updated_by, target.updated_by_name, target.updated_at = actor, by, svc.now()
    layers_service.sync_columns(target)
    layer.target_layer_key = target.key
    layer.published_version += 1
    layer.published_at = svc.now()
    layer.published_by_name = by
    layer.shown = body.show
    await session.flush()
    await layers_router._revise(session, target, principal, "survey_publish", body.reason or None)
    await _record(
        session,
        principal,
        "publish",
        f"survey:{layer.key}",
        layer=target.key,
        version=layer.published_version,
        features=shown,
        show=body.show,
    )
    out = s.PublishOut(
        layer=await _layer_out(session, layer, principal),
        map_layer_key=target.key,
        version=layer.published_version,
        features=shown,
        hidden_features=hidden,
    )
    await session.commit()
    return out


@router.post("/layers/{layer_id}/visibility", response_model=s.LayerOut)
async def visibility(
    principal: Staff, session: Session, layer_id: uuid.UUID, show: Annotated[bool, Query()]
) -> s.LayerOut:
    """Show the layer of the map in the rooms, or hide it (to update it, or to keep it); hiding deletes nothing."""
    layer = await _layer(session, principal, layer_id, manage=True)
    key = layer.target_layer_key or layer.source_layer_key
    target = await session.scalar(select(Layer).where(Layer.key == key)) if key else None
    if target is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "not_published_yet")
    target.status = "published" if show else "paused"
    target.updated_by, target.updated_by_name, target.updated_at = (
        audit.actor_of(principal),
        audit.name_of(principal),
        svc.now(),
    )
    layers_service.sync_columns(target)
    layer.shown = show
    await session.flush()
    await layers_router._revise(session, target, principal, "show" if show else "hide", None)
    await _record(session, principal, "show" if show else "hide", f"survey:{layer.key}", layer=target.key)
    out = await _layer_out(session, layer, principal)
    await session.commit()
    return out


@router.get("/layers/{layer_id}/export")
async def export(
    principal: Staff, session: Session, layer_id: uuid.UUID, fmt: Annotated[str, Query(pattern="^(geojson|csv)$")]
) -> Response:
    layer = await _layer(session, principal, layer_id)
    points = await _points_out(
        session, list(await session.scalars(select(Point).where(Point.layer_id == layer.id).order_by(Point.number)))
    )
    keys = [f["key"] for f in layer.fields or []]
    await _record(session, principal, "export", f"survey:{layer.key}", fmt=fmt, points=len(points))
    await session.commit()
    if fmt == "geojson":
        doc = {
            "type": "FeatureCollection",
            "name": layer.key,
            "features": [
                {
                    "type": "Feature",
                    "geometry": {"type": "Point", "coordinates": [round(p.lon, 5), round(p.lat, 5)]},
                    "properties": {
                        "code": p.code,
                        "state": p.state,
                        "proposal": p.proposal,
                        "agents": p.agents,
                        "accuracy_m": p.accuracy_m,
                        "lat": round(p.lat, 5),
                        "lon": round(p.lon, 5),
                        **p.values,
                    },
                }
                for p in points
            ],
        }
        return Response(
            json.dumps(doc, ensure_ascii=False, default=str),
            media_type="application/geo+json",
            headers={"Content-Disposition": f'attachment; filename="{layer.key}.geojson"'},
        )
    buf = io.StringIO()
    w = csv.writer(buf)
    w.writerow(["code", "lat", "lon", "state", "proposal", "agents", "accuracy_m", *keys])
    for p in points:
        w.writerow(
            [
                p.code,
                f"{p.lat:.5f}",
                f"{p.lon:.5f}",
                p.state,
                p.proposal,
                p.agents,
                p.accuracy_m,
                *[p.values.get(k, "") for k in keys],
            ]
        )
    return Response(
        "﻿" + buf.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="{layer.key}.csv"'},
    )


# ---------------------------------------------------------------- the staff app


async def _agent(session: AsyncSession, principal: Principal) -> Agent:
    agent = await agent_of(session, principal)
    if agent is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "not_in_register")
    return agent


VIA = {"agent": "بالاسم", "unit": "المركز", "gouvernorat": "الولاية", "group": "المجموعة"}


APP_POINTS = 500


async def _approved_near(
    session: AsyncSession, layer_ids: list[uuid.UUID], gouvernorat: int | None
) -> dict[uuid.UUID, list[s.AppPoint]]:
    """Data sync (Yamen 2026-11-17): per layer, the approved points of the agent's gouvernorat decided or updated
    within the administrator's days (``sync.data`` → ``resurvey_days``); none when the days are 0."""
    if not layer_ids:
        return {}
    rules = sync_domain.settings_of(await platform_settings.get(session, sync_domain.SETTING))
    if rules.resurvey_days <= 0:
        return {}
    since = datetime.now(UTC) - timedelta(days=rules.resurvey_days)
    query = select(Point).where(
        Point.layer_id.in_(layer_ids),
        Point.state == "approved",
        or_(Point.decided_at >= since, Point.source_synced_at >= since),
    )
    if gouvernorat is not None:
        query = query.where(or_(Point.gouvernorat_code == gouvernorat, Point.gouvernorat_code.is_(None)))
    out: dict[uuid.UUID, list[s.AppPoint]] = {}
    for p in await session.scalars(query.order_by(Point.updated_at.desc()).limit(APP_POINTS * len(layer_ids))):
        bucket = out.setdefault(p.layer_id, [])
        if len(bucket) < APP_POINTS:
            bucket.append(
                s.AppPoint(
                    id=p.id,
                    number=p.number,
                    lat=p.lat,
                    lon=p.lon,
                    values=p.values or {},
                    decided_at=p.decided_at,
                    decided_by_name=p.decided_by_name,
                    source_synced_at=p.source_synced_at,
                    source_synced_by=p.source_synced_by,
                )
            )
    return out


@crew_router.get("", response_model=s.AppOut)
async def my_survey(principal: FieldStaff, session: Session, _device: FieldDevice) -> s.AppOut:
    """The layers this agent surveys (none: the screen stays hidden) and their own recent captures."""
    crew.gouvernorat_of(principal)
    agent = await agent_of(session, principal)
    layers = await svc.layers_of_agent(session, agent) if agent else []
    mine = list(
        await session.scalars(
            select(Capture).where(Capture.subject == principal.subject).order_by(Capture.received_at.desc()).limit(200)
        )
    )
    approved = await _approved_near(session, [lay.id for lay, _ in layers], agent.gouvernorat_code if agent else None)
    return s.AppOut(
        layers=[
            s.AppLayer(
                id=lay.id,
                name=lay.name,
                one=lay.one,
                colour=lay.colour,
                icon=lay.icon,
                accuracy_m=lay.accuracy_m,
                campaign=lay.campaign,
                fields=[f for f in lay.fields or [] if f.get("agent", True)],
                via=sorted({VIA[k] for k in kinds}),
                radius_m=lay.radius_m,
                approved=approved.get(lay.id, []),
            )
            for lay, kinds in layers
        ],
        mine=[_capture_out(c) for c in mine],
    )


@crew_router.post("/captures", response_model=s.CapturesOut)
async def send_captures(
    principal: FieldStaff, session: Session, _device: FieldDevice, body: s.CapturesIn
) -> s.CapturesOut:
    """The captures of the phone as they are (the phone checks nothing): the server refuses a layer the agent does not
    survey, sets aside a weak accuracy, merges and draws the conflicts."""
    g = crew.gouvernorat_of(principal)
    agent = await _agent(session, principal)
    allowed = {lay.id: lay for lay, _ in await svc.layers_of_agent(session, agent)}
    results: list[s.CaptureResult] = []
    touched: set[uuid.UUID] = set()
    async with as_system(session):
        for c in body.captures:
            lat, lon = round(c.lat, 6), round(c.lon, 6)
            if await session.scalar(select(Capture.id).where(Capture.client_id == c.client_id)):
                results.append(s.CaptureResult(client_id=c.client_id, result="duplicate", lat=lat, lon=lon))
                continue
            layer = allowed.get(c.layer_id)
            if layer is None:
                closed = await session.scalar(
                    select(SurveyLayer.status).where(SurveyLayer.id == c.layer_id)
                )  # assigned once, now closed
                result = "closed" if closed == "closed" else "refused"
                results.append(s.CaptureResult(client_id=c.client_id, result=result, lat=lat, lon=lon))
                continue
            weak = c.accuracy_m > layer.accuracy_m
            session.add(
                Capture(
                    client_id=c.client_id,
                    layer_id=layer.id,
                    gouvernorat_code=g,
                    agent_id=agent.id,
                    agent_name=agent.full_name,
                    subject=principal.subject,
                    lat=c.lat,
                    lon=c.lon,
                    accuracy_m=c.accuracy_m,
                    captured_at=c.captured_at,
                    values=c.values,
                    status="weak" if weak else "ok",
                )
            )
            touched.add(layer.id)
            results.append(
                s.CaptureResult(client_id=c.client_id, result="weak" if weak else "received", lat=lat, lon=lon)
            )
        await session.flush()
        if touched:
            await svc.recompute(session, touched)
    await session.commit()
    return s.CapturesOut(results=results)


@crew_router.post("/captures/{client_id}/withdraw", response_model=s.CaptureOut)
async def withdraw(principal: FieldStaff, session: Session, _device: FieldDevice, client_id: uuid.UUID) -> s.CaptureOut:
    """The agent deletes a capture of their own sent by mistake: the server computes again; a point already approved
    does not change silently, the withdrawal becomes a row of the conflicts table."""
    crew.gouvernorat_of(principal)
    async with as_system(session):
        cap = await session.scalar(select(Capture).where(Capture.client_id == client_id))
        if cap is None or cap.subject != principal.subject:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "capture_not_found")
        if cap.status == "withdrawn":
            raise HTTPException(status.HTTP_409_CONFLICT, "already_withdrawn")
        point = await session.get(Point, cap.point_id) if cap.point_id else None
        cap.status = "withdrawn"
        cap.withdrawn_at = svc.now()
        if point is not None and point.state == "approved":
            session.add(
                Conflict(
                    key=f"withdrawn:{cap.id}",
                    kind="withdrawn",
                    layer_id=point.layer_id,
                    point_id=point.id,
                    capture_id=cap.id,
                    detail={"agent": cap.agent_name or ""},
                )
            )
        await session.flush()
        await svc.recompute(session, {cap.layer_id} | ({point.layer_id} if point else set()))
        out = _capture_out(cap)
    await session.commit()
    return out
