"""«ء-حماية شريك», phase 2: a request in every direction (Yamen 2026-12-06, PTN-01 and PTN-03; migration 0172).

A request goes in every direction: the room to a body, a body to the room, a body to another body; the room follows
every one, also those between two bodies, without standing in their way. Nothing is written twice:

* the room to a body is the share the room already sends from a report's liaison panel (``liaison.share``). A body
  inside the platform without an automatic link reads as the channel ``app``: the share waits in the server, rings
  the body's members and they answer it from their app with the steps of the agreement's link (received, accepted
  with its means and arrival, en route, on scene, declined) and short messages, the very ``apply_share_event``;
* a body to the room is the offer the room already decides in its inbox (``liaison.inbound``: a report created or
  linked, or declined with a reason);
* a body to another body is that offer with the body asked (``to_body_id``): the asked body answers it with the same
  steps, the two exchange short messages, and the room reads it in its inbox (``between``) and may open a report.

Our teams' positions reach a body only inside a request addressed to it (PTN-03): the report the room shared with it,
or the report the room opened or linked from its own request, while the report is open and the request not declined;
they are gone when it closes. The system administrator withholds them (``partner_body_requests.teams``).
"""

import uuid
from datetime import UTC, datetime, timedelta
from typing import Annotated, Any, Literal

from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import cast, func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.liaison import body_push, exchange, schemas
from app.modules.liaison.models import Body, BodyAccount, Inbound, Message, Share
from app.modules.ops.models import Assignment, Incident, Resource

ROOM = "القاعة"
TEAMS = "partner_body_requests.teams"
HANDOVER = "partner_body_requests.handover"
#: The fields of a shared report the app shows (the photos and the reporter stay in the room's channel).
SHOWN = ("kind", "location", "time", "casualties", "description")
OPEN_STEPS = ("pending", "received", "accepted", "en_route", "on_scene")
Text200 = Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]


class BodyPeerOut(BaseModel):
    id: uuid.UUID
    name: str


class BodyTeamOut(BaseModel):
    """One of our means on the report, where it is: inside a request addressed to the body only (PTN-03)."""

    label: str
    kind: str
    status: str
    lat: float | None
    lon: float | None
    at: datetime | None


class BodyRequestOut(BaseModel):
    id: uuid.UUID
    #: ``share``: a report the room shared with the body; ``request``: a body's request (to the room or to a body).
    kind: Literal["share", "request"]
    #: ``in``: asked of the member's body; ``out``: its body asked.
    direction: Literal["in", "out"]
    from_name: str
    to_name: str
    #: The member who asked (a request), or the room agent who shared.
    by_name: str | None
    #: ``handover``: a mission handed over (0175), by the room on a share or by a body on its request.
    nature: Literal["incident", "support", "handover"]
    #: Hand-over: what is handed over, and the request it hands over (an id of this list, the giver's).
    handover_what: schemas.HandoverWhat | None = None
    handover_of: uuid.UUID | None = None
    #: On the request handed over: to whom, and the receiver's step (one record, read from the hand-over).
    handed_to: str | None = None
    handed_state: str | None = None
    category: str | None
    title: str
    description: str | None
    address: str | None
    lat: float | None
    lon: float | None
    at: datetime
    #: The answer's step: pending until the asked side received it. A request to the room: the room's decision.
    state: str
    means: str | None
    eta_at: datetime | None
    reason: str | None
    #: Closed: the report closed, the request declined or decided; read-only then.
    closed: bool
    can_answer: bool
    can_message: bool
    messages: list[schemas.MessageOut] = Field(default_factory=list)
    teams: list[BodyTeamOut] = Field(default_factory=list)


class BodyRequestIn(BaseModel):
    #: The body asked; empty: the room.
    to_body_id: uuid.UUID | None = None
    nature: Literal["incident", "support", "handover"] = "support"
    #: A hand-over names the request handed over (its report and place go with it) and what is handed over.
    handover_of: uuid.UUID | None = None
    handover_what: schemas.HandoverWhat | None = None
    category: Annotated[str, StringConstraints(pattern=r"^[a-z_]{2,40}$")] | None = None
    title: Text200
    description: Annotated[str, StringConstraints(strip_whitespace=True, max_length=2000)] | None = None
    address: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    lat: float | None = Field(default=None, ge=-90, le=90)
    lon: float | None = Field(default=None, ge=-180, le=180)


class BodyAnswerIn(BaseModel):
    state: schemas.AnswerState
    means: Annotated[str, StringConstraints(strip_whitespace=True, max_length=200)] | None = None
    eta_min: int | None = Field(default=None, ge=0, le=1440)
    reason: Annotated[str, StringConstraints(strip_whitespace=True, max_length=300)] | None = None


async def _record(
    session: AsyncSession, principal: Principal, action: str, target: str, gouvernorat: int | None, **details: object
) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"liaison.{action}",
        target=target,
        details=details or None,
        gouvernorats=[gouvernorat] if gouvernorat else None,
    )


def _now() -> datetime:
    return datetime.now(UTC)


def _messages(rows: list[Message]) -> list[schemas.MessageOut]:
    return [
        schemas.MessageOut(
            id=m.id, direction=m.direction, text=m.text, by_name=m.by_name, at=m.at, received_at=m.received_at
        )
        for m in rows
    ]


async def _teams(session: AsyncSession, principal: Principal, incident_id: uuid.UUID | None) -> list[BodyTeamOut]:
    """Our means on an open report, where they are (PTN-03); nothing once it closed, nothing when withheld."""
    if incident_id is None or await features.withheld(principal, TEAMS):
        return []
    incident = await session.get(Incident, incident_id)
    if incident is None or incident.status in exchange.CLOSED_INCIDENT:
        return []
    rows = (
        await session.execute(
            select(
                Resource.label,
                Assignment.kind,
                Assignment.status,
                func.ST_Y(cast(Resource.location, Geometry)),
                func.ST_X(cast(Resource.location, Geometry)),
                Resource.location_at,
            )
            .join(Resource, Resource.id == Assignment.resource_id)
            .where(
                Assignment.incident_id == incident_id,
                Assignment.cancelled_at.is_(None),
                Assignment.released_at.is_(None),
            )
            .order_by(Assignment.created_at)
        )
    ).all()
    return [
        BodyTeamOut(
            label=label,
            kind=kind,
            status=st,
            lat=float(lat) if lat is not None else None,
            lon=float(lon) if lon is not None else None,
            at=at,
        )
        for label, kind, st, lat, lon, at in rows
    ]


async def _handed(session: AsyncSession, request_id: uuid.UUID) -> tuple[str | None, str | None]:
    """To whom a request was handed over, and the receiver's step: read from the hand-over itself (one record)."""
    found = await session.scalar(
        select(Inbound).where(Inbound.handover_of == request_id).order_by(Inbound.received_at.desc()).limit(1)
    )
    if found is None:
        return None, None
    if found.to_body_id is None:
        return ROOM, found.state
    to = await session.get(Body, found.to_body_id)
    return (to.name if to is not None else None), found.answer_state or "pending"


async def _share_out(session: AsyncSession, principal: Principal, share: Share, body: Body) -> BodyRequestOut:
    incident = await session.get(Incident, share.incident_id)
    assert incident is not None
    shown = [f for f in share.fields if f in SHOWN]
    data: dict[str, Any] = await exchange.incident_data(session, incident, shown, share.note)
    place = data.get("location") or {}
    kind = data.get("kind") or {}
    closed = incident.status in exchange.CLOSED_INCIDENT or share.state == "declined"
    messages = list(await session.scalars(select(Message).where(Message.share_id == share.id).order_by(Message.at)))
    handed_to, handed_state = await _handed(session, share.id)
    return BodyRequestOut(
        id=share.id,
        kind="share",
        direction="in",
        from_name=ROOM,
        to_name=body.name,
        by_name=share.by_name,
        nature="handover" if share.purpose == "handover" else "incident",
        handover_what=share.handover_what,
        handed_to=handed_to,
        handed_state=handed_state,
        category=kind.get("category"),
        title=incident.title or "—",
        description=data.get("description"),
        address=None,
        lat=place.get("lat"),
        lon=place.get("lon"),
        at=share.sent_at,
        state=share.state,
        means=share.means,
        eta_at=share.eta_at,
        reason=share.declined_reason,
        closed=closed,
        can_answer=not closed,
        can_message=not closed,
        # The body would not have the messages of a link it does not answer through (its system's, OS20-1).
        messages=[] if share.channel != exchange.APP else _messages(messages),
        teams=[] if closed else await _teams(session, principal, incident.id),
    )


_LAT = func.ST_Y(cast(Inbound.location, Geometry))
_LON = func.ST_X(cast(Inbound.location, Geometry))


async def _request_out(
    session: AsyncSession, principal: Principal, inbound: Inbound, mine: uuid.UUID
) -> BodyRequestOut:
    lat, lon = (await session.execute(select(_LAT, _LON).where(Inbound.id == inbound.id))).one()
    sender = await session.get(Body, inbound.body_id)
    to = await session.get(Body, inbound.to_body_id) if inbound.to_body_id is not None else None
    assert sender is not None
    to_room = to is None
    incident = await session.get(Incident, inbound.incident_id) if inbound.incident_id is not None else None
    report_closed = incident is not None and incident.status in exchange.CLOSED_INCIDENT
    if to_room:
        state = inbound.state
        closed = inbound.state == "declined" or report_closed
    else:
        state = inbound.answer_state or "pending"
        closed = state == "declined" or report_closed
    messages = (
        []
        if to_room
        else list(await session.scalars(select(Message).where(Message.inbound_id == inbound.id).order_by(Message.at)))
    )
    asked = inbound.to_body_id == mine
    handed_to, handed_state = await _handed(session, inbound.id)
    return BodyRequestOut(
        id=inbound.id,
        kind="request",
        direction="in" if asked else "out",
        from_name=sender.name,
        to_name=ROOM if to is None else to.name,
        by_name=inbound.from_name,
        nature=inbound.kind,
        handover_what=inbound.handover_what,
        handover_of=inbound.handover_of,
        handed_to=handed_to,
        handed_state=handed_state,
        category=inbound.category,
        title=inbound.title,
        description=inbound.description,
        address=inbound.address,
        lat=float(lat) if lat is not None else None,
        lon=float(lon) if lon is not None else None,
        at=inbound.received_at,
        state=state,
        means=inbound.answer_means,
        eta_at=inbound.answer_eta_at,
        reason=inbound.decline_reason if to_room else inbound.answer_reason,
        closed=closed,
        can_answer=asked and not closed,
        can_message=not to_room and not closed,
        messages=_messages(messages),
        # The report the room opened or linked from the body's own request: our teams answer it (PTN-03).
        teams=[]
        if closed or asked or inbound.state not in ("created", "linked")
        else await _teams(session, principal, inbound.incident_id),
    )


async def listing(
    session: AsyncSession, principal: Principal, body: Body, q: str | None = None, limit: int = 200
) -> list[BodyRequestOut]:
    """The body's requests, newest first: the reports the room shared with it, the requests asked of it by another
    body, and its own (to the room or to a body)."""
    shares = list(
        await session.scalars(select(Share).where(Share.body_id == body.id).order_by(Share.sent_at.desc()).limit(limit))
    )
    inbound = list(
        await session.scalars(
            select(Inbound)
            .where(or_(Inbound.body_id == body.id, Inbound.to_body_id == body.id), Inbound.simulated.is_(False))
            .order_by(Inbound.received_at.desc())
            .limit(limit)
        )
    )
    out = [await _share_out(session, principal, s, body) for s in shares]
    out += [await _request_out(session, principal, i, body.id) for i in inbound]
    if q and q.strip():
        needle = q.strip().casefold()
        out = [
            r
            for r in out
            if any(
                needle in (v or "").casefold()
                for v in (r.title, r.description, r.address, r.from_name, r.to_name, r.category, r.by_name)
            )
        ]
    out.sort(key=lambda r: (r.closed, -r.at.timestamp()))
    return out[:limit]


async def peers(session: AsyncSession, body: Body) -> list[BodyPeerOut]:
    """The other bodies inside the platform a request may be addressed to."""
    rows = await session.scalars(
        select(Body).where(Body.id != body.id, Body.status == "active", Body.mode == "inside").order_by(Body.name)
    )
    return [BodyPeerOut(id=b.id, name=b.name) for b in rows]


async def ask(
    session: AsyncSession, principal: Principal, account: BodyAccount, body: Body, data: BodyRequestIn
) -> BodyRequestOut:
    """A request of the body: to the room (its inbox), or to another body inside (rung, and followed by the room)."""
    to: Body | None = None
    if data.to_body_id is not None:
        to = await session.get(Body, data.to_body_id)
        if to is None or to.id == body.id or to.status != "active" or to.mode != "inside":
            raise HTTPException(status.HTTP_404_NOT_FOUND, "body_not_found")
    payload: dict[str, Any] = {
        "category": data.category,
        "title": data.title,
        "description": data.description,
        "address": data.address,
        "lat": data.lat,
        "lon": data.lon,
    }
    parent: Share | Inbound | None = None
    if data.nature == "handover":
        parent = await _handover_parent(session, principal, body, data)
        given = (
            await _share_out(session, principal, parent, body)
            if isinstance(parent, Share)
            else await _request_out(session, principal, parent, body.id)
        )
        # The hand-over carries the report and the place of the request handed over.
        payload |= {"category": given.category, "lat": given.lat, "lon": given.lon}
        payload["address"] = data.address or given.address
    inbound = await exchange._offer(session, body, None, data.nature, payload, {}, _now(), simulated=False)
    inbound.to_body_id = to.id if to is not None else None
    inbound.from_name = account.full_name[:200]
    if parent is not None:
        inbound.handover_of, inbound.handover_what = parent.id, data.handover_what
        inbound.incident_id = parent.incident_id
    await session.flush()
    if to is not None:
        await body_push.notify_request(session, to.id, inbound.id)
    await _record(
        session,
        principal,
        "body_request",
        f"liaison_inbound:{inbound.id}",
        inbound.gouvernorat_code,
        to_body_id=str(to.id) if to is not None else None,
    )
    return await _request_out(session, principal, inbound, body.id)


async def _handover_parent(
    session: AsyncSession, principal: Principal, body: Body, data: BodyRequestIn
) -> Share | Inbound:
    """The request a body hands over: one of its own (asked of it, or its own), open, not handed over already."""
    if await features.withheld(principal, HANDOVER):
        raise HTTPException(status.HTTP_403_FORBIDDEN, "feature_hidden")
    if data.handover_of is None or data.handover_what is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "handover_required")
    parent = await _find(session, body, data.handover_of)
    if parent.incident_id is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_report")
    incident = await session.get(Incident, parent.incident_id)
    declined = (parent.state if isinstance(parent, Share) else parent.answer_state) == "declined"
    if declined or incident is None or incident.status in exchange.CLOSED_INCIDENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    pending = await session.scalar(
        select(Inbound.id).where(
            Inbound.handover_of == parent.id,
            Inbound.state != "declined",
            or_(Inbound.answer_state.is_(None), Inbound.answer_state != "declined"),
        )
    )
    if pending is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_handed_over")
    return parent


async def _find(session: AsyncSession, body: Body, request_id: uuid.UUID) -> Share | Inbound:
    share = await session.scalar(
        select(Share).where(Share.id == request_id, Share.body_id == body.id).with_for_update()
    )
    if share is not None:
        return share
    inbound = await session.scalar(
        select(Inbound)
        .where(Inbound.id == request_id, or_(Inbound.body_id == body.id, Inbound.to_body_id == body.id))
        .with_for_update()
    )
    if inbound is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "request_not_found")
    return inbound


async def answer(
    session: AsyncSession,
    principal: Principal,
    account: BodyAccount,
    body: Body,
    request_id: uuid.UUID,
    data: BodyAnswerIn,
    via: str = "app",
) -> BodyRequestOut:
    """The asked body's answer: the steps of a share, never back, never once the request or its report closed.

    ``via``: "app", or "sms" for a short SMS (``body_sms``), kept on the record."""
    found = await _find(session, body, request_id)
    now = _now()
    if data.state == "declined" and not data.reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
    if isinstance(found, Share):
        if found.channel != exchange.APP:
            # The body answers a share of its agreement's link from its own system (OS20-1).
            raise HTTPException(status.HTTP_409_CONFLICT, "answered_by_system")
        moved = await exchange.apply_share_event(
            session,
            found,
            f"share.{data.state}",
            {"means": data.means, "eta_min": data.eta_min, "reason": data.reason},
            now,
        )
        if not moved:
            raise HTTPException(status.HTTP_409_CONFLICT, "answer_refused")
        await _record(
            session,
            principal,
            "body_share_answer",
            f"incident:{found.incident_id}",
            found.gouvernorat_code,
            state=data.state,
            via=via,
        )
        await session.flush()
        return await _share_out(session, principal, found, body)
    inbound = found
    if inbound.to_body_id != body.id:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_asked")
    incident = await session.get(Incident, inbound.incident_id) if inbound.incident_id is not None else None
    if incident is not None and incident.status in exchange.CLOSED_INCIDENT:
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    if not exchange.moves(inbound.answer_state, data.state):
        raise HTTPException(status.HTTP_409_CONFLICT, "answer_refused")
    inbound.answer_state, inbound.answered_at = data.state, now
    inbound.answered_by_name = account.full_name[:200]
    if data.state == "accepted":
        inbound.answer_means = data.means or None
        if data.eta_min is not None:
            inbound.answer_eta_at = now + timedelta(minutes=data.eta_min)
    if data.state == "declined":
        inbound.answer_reason = data.reason
    await session.flush()
    await body_push.notify_request(session, inbound.body_id, inbound.id)
    await _record(
        session,
        principal,
        "body_request_answer",
        f"liaison_inbound:{inbound.id}",
        inbound.gouvernorat_code,
        state=data.state,
        via=via,
    )
    return await _request_out(session, principal, inbound, body.id)


async def message(
    session: AsyncSession,
    principal: Principal,
    account: BodyAccount,
    body: Body,
    request_id: uuid.UUID,
    data: schemas.MessageIn,
) -> BodyRequestOut:
    """A short message: to the room on a report it shared, or to the other body on a request between two bodies."""
    found = await _find(session, body, request_id)
    now = _now()
    name = account.full_name[:200]
    if isinstance(found, Share):
        incident = await session.get(Incident, found.incident_id)
        if found.channel != exchange.APP:
            raise HTTPException(status.HTTP_409_CONFLICT, "answered_by_system")
        if incident is None or incident.status in exchange.CLOSED_INCIDENT or found.state == "declined":
            raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
        session.add(
            Message(
                share_id=found.id,
                incident_id=found.incident_id,
                gouvernorat_code=found.gouvernorat_code,
                direction="in",
                text=data.text,
                by_name=name,
                at=now,
                received_at=now,
            )
        )
        await session.flush()
        await _record(session, principal, "body_message", f"incident:{found.incident_id}", found.gouvernorat_code)
        return await _share_out(session, principal, found, body)
    inbound = found
    if inbound.to_body_id is None:
        # A request to the room: the room decides it in its inbox; it carries no messages.
        raise HTTPException(status.HTTP_409_CONFLICT, "no_messages")
    if inbound.answer_state == "declined":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    asked = inbound.to_body_id == body.id
    session.add(
        Message(
            inbound_id=inbound.id,
            gouvernorat_code=inbound.gouvernorat_code,
            direction="out" if asked else "in",
            text=data.text,
            by_name=name,
            at=now,
            received_at=now,
        )
    )
    await session.flush()
    await body_push.notify_request(session, inbound.body_id if asked else inbound.to_body_id, inbound.id)
    await _record(session, principal, "body_request_message", f"liaison_inbound:{inbound.id}", inbound.gouvernorat_code)
    return await _request_out(session, principal, inbound, body.id)


_STATE_AR = {
    "pending": "لم يُستلم",
    "received": "مستلم",
    "accepted": "مقبول",
    "en_route": "في الطريق",
    "on_scene": "على عين المكان",
    "declined": "مرفوض",
    "new": "في انتظار القاعة",
    "created": "فتحت القاعة بلاغا",
    "linked": "ألحقته القاعة ببلاغ",
}


def book(rows: list[BodyRequestOut], body_name: str) -> table_export.Book:
    head = ["الاتجاه", "من", "إلى", "الموضوع", "الصنف", "العنوان", "التاريخ", "الحالة", "الوسائل", "السبب", "مغلق"]
    return table_export.single(
        "طلبات الجهة",
        head,
        [
            [
                "وارد" if r.direction == "in" else "صادر",
                r.from_name,
                r.to_name,
                r.title,
                r.category or "",
                r.address or "",
                r.at,
                _STATE_AR.get(r.state, r.state),
                r.means or "",
                r.reason or "",
                "نعم" if r.closed else "لا",
            ]
            for r in rows
        ],
        body_name,
    )
