"""OS20-1, what the room does with the automatic link (docs/phase-os20-1/design-os20-1.md): the agreements of the
bodies, a report shared with a party and its answers, the short messages, the inbox of the bodies' offers and the log.
The engine (delivery, signatures, the trial partner, the bodies' calls) is ``exchange``."""

import uuid
from datetime import UTC, datetime, timedelta

from fastapi import HTTPException, status
from geoalchemy2 import Geometry
from sqlalchemy import and_, cast, func, or_, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.crypto import get_cipher
from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.liaison import exchange, schemas
from app.modules.liaison.models import Agreement, Body, Exchange, Inbound, Message, Party, Share
from app.modules.ops.models import Incident

NEARBY_M = 1000
NEARBY_WINDOW = timedelta(hours=1)
LOG_LIMIT = 500


def _now() -> datetime:
    return datetime.now(UTC)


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


# ---------------------------------------------------------------- agreements


async def agreement_out(session: AsyncSession, body: Body) -> schemas.AgreementOut:
    a = await session.get(Agreement, body.id)
    since = _now() - timedelta(days=30)
    sent, received, mean = (
        await session.execute(
            select(
                func.count(),
                func.count().filter(Exchange.delivery == "received"),
                func.avg(func.extract("epoch", Exchange.received_at - Exchange.at)).filter(
                    Exchange.delivery == "received"
                ),
            ).where(Exchange.body_id == body.id, Exchange.direction == "out", Exchange.at >= since)
        )
    ).one()
    return schemas.AgreementOut(
        body_id=body.id,
        channel=exchange.channel_of(body),
        reference=a.reference if a else None,
        signed_on=a.signed_on if a else None,
        endpoint=a.endpoint if a else None,
        key_id=a.key_id if a else None,
        key_expires_on=a.key_expires_on if a else None,
        key_expiring=exchange.expiring(a),
        profile=exchange.profile_of(a),
        receipt_window_s=a.receipt_window_s if a else 60,
        attempts=a.attempts if a else 3,
        tested_at=a.tested_at if a else None,
        test_ok=a.test_ok if a else None,
        test_detail=a.test_detail if a else None,
        updated_at=a.updated_at if a else None,
        updated_by_name=a.updated_by_name if a else None,
        version=a.version if a else 0,
        sent_30d=int(sent or 0),
        received_30d=int(received or 0),
        receipt_s=round(float(mean), 1) if mean is not None else None,
    )


async def _body(session: AsyncSession, body_id: uuid.UUID) -> Body:
    body = await session.get(Body, body_id)
    if body is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "body_not_found")
    return body


async def get_agreement(session: AsyncSession, body_id: uuid.UUID) -> schemas.AgreementOut:
    return await agreement_out(session, await _body(session, body_id))


async def put_agreement(
    session: AsyncSession, principal: Principal, body_id: uuid.UUID, data: schemas.AgreementIn
) -> schemas.AgreementOut:
    exchange.national_keeper(principal)
    body = await _body(session, body_id)
    if body.status != "active":
        raise HTTPException(status.HTTP_409_CONFLICT, "body_archived")
    a = await session.get(Agreement, body.id, with_for_update=True)
    if (a.version if a else 0) != data.version:
        raise HTTPException(status.HTTP_409_CONFLICT, "version_conflict")
    if data.channel in ("two_way", "notify") and not data.endpoint:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "endpoint_required")
    given: dict[str, str] = {str(k): str(v) for k, v in data.profile.items()}
    if any(given.get(f) == "send" for f in exchange.PERSONAL):
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "personal_needs_reason")
    profile = {f: given.get(f, "never") for f in exchange.FIELDS}
    for f in exchange.ALWAYS:
        profile[f] = "send"
    name = audit.name_of(principal)
    if a is None:
        a = Agreement(body_id=body.id, gouvernorat_code=body.gouvernorat_code, version=0)
        session.add(a)
    a.reference, a.signed_on, a.endpoint = data.reference, data.signed_on, data.endpoint
    a.key_expires_on, a.profile = data.key_expires_on, profile
    a.receipt_window_s, a.attempts = data.receipt_window_s, data.attempts
    a.updated_at, a.updated_by_name, a.version = _now(), name, a.version + 1
    before = body.channel
    if body.channel != data.channel:
        body.channel = data.channel
        body.version += 1
        body.updated_at, body.updated_by_name = _now(), name
    await session.flush()
    await _record(
        session,
        principal,
        "agreement",
        f"liaison_body:{body.id}",
        body.gouvernorat_code,
        channel_before=before,
        channel=data.channel,
        profile=profile,
    )
    return await agreement_out(session, body)


async def new_key(session: AsyncSession, principal: Principal, body_id: uuid.UUID) -> schemas.KeyOut:
    exchange.national_keeper(principal)
    body = await _body(session, body_id)
    a = await session.get(Agreement, body.id, with_for_update=True)
    if a is None:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_agreement")
    key_id, secret = exchange.new_secret()
    a.key_id, a.key_enc = key_id, get_cipher().encrypt(secret, context=exchange.KEY_CONTEXT)
    if a.key_expires_on is None or a.key_expires_on <= _now().date():
        a.key_expires_on = (_now() + timedelta(days=365)).date()
    a.updated_at, a.updated_by_name, a.version = _now(), audit.name_of(principal), a.version + 1
    await session.flush()
    await _record(session, principal, "agreement_key", f"liaison_body:{body.id}", body.gouvernorat_code, key_id=key_id)
    return schemas.KeyOut(key_id=key_id, secret=secret, agreement=await agreement_out(session, body))


async def test_link(session: AsyncSession, principal: Principal, body_id: uuid.UUID) -> schemas.AgreementOut:
    """A test message that enters no report: the handshake, the signature and the time of the answer."""
    exchange.national_keeper(principal)
    body = await _body(session, body_id)
    a = await session.get(Agreement, body.id, with_for_update=True)
    if a is None or exchange.channel_of(body) in ("phone", exchange.APP):
        raise HTTPException(status.HTTP_409_CONFLICT, "no_agreement")
    started = _now()
    ex = await exchange.queue(
        session,
        body,
        "link.test",
        {"test": True},
        key=exchange.short_key("test", body.id, int(started.timestamp())),
        by_name=audit.name_of(principal),
    )
    ok = await exchange.deliver(session, ex)
    ex.next_attempt_at = None
    if not ok and ex.delivery == "pending":
        ex.delivery = "stale"
    took = (_now() - started).total_seconds()
    a.tested_at, a.test_ok = _now(), ok
    a.test_detail = (
        f"{'[SIM] ' if body.channel == 'trial' else ''}ok {took:.1f}s" if ok else f"failed: {ex.error or 'no answer'}"
    )[:300]
    await session.flush()
    await _record(session, principal, "agreement_test", f"liaison_body:{body.id}", body.gouvernorat_code, ok=ok)
    return await agreement_out(session, body)


# ---------------------------------------------------------------- shares


async def share_out(session: AsyncSession, share: Share, now: datetime) -> schemas.ShareOut:
    messages = await session.scalars(select(Message).where(Message.share_id == share.id).order_by(Message.at))
    return schemas.ShareOut(
        id=share.id,
        channel=share.channel,
        fields=list(share.fields),
        reason=share.reason,
        note=share.note,
        state=share.state,
        sent_at=share.sent_at,
        received_at=share.received_at,
        accepted_at=share.accepted_at,
        means=share.means,
        eta_at=share.eta_at,
        en_route_at=share.en_route_at,
        on_scene_at=share.on_scene_at,
        declined_at=share.declined_at,
        declined_reason=share.declined_reason,
        attempts=share.attempts,
        call_now=await exchange.call_now(session, share, now),
        simulated=share.simulated,
        by_name=share.by_name,
        messages=[_message_out(m) for m in messages],
        purpose=share.purpose,
        handover_what=share.handover_what,
        handed_at=share.handed_at,
    )


async def shares_of(session: AsyncSession, incident_id: uuid.UUID) -> dict[uuid.UUID, schemas.ShareOut]:
    now = _now()
    return {
        s.party_id: await share_out(session, s, now)
        for s in await session.scalars(select(Share).where(Share.incident_id == incident_id))
    }


async def offer(session: AsyncSession, incident: Incident, party_id: uuid.UUID) -> schemas.ShareOffer:
    _, body = await exchange.party_of(session, incident, party_id)
    profile = exchange.profile_of(await session.get(Agreement, body.id))
    sent = [f for f, rule in profile.items() if rule == "send"]
    preview = await exchange.incident_data(session, incident, sent, None)
    return schemas.ShareOffer(channel=exchange.channel_of(body), profile=profile, preview=preview)


async def share(
    session: AsyncSession, principal: Principal, incident: Incident, party_id: uuid.UUID, data: schemas.ShareIn
) -> schemas.ShareOut:
    exchange.require_open(incident)
    party, body = await exchange.party_of(session, incident, party_id)
    channel = exchange.channel_of(body)
    if channel == "phone":
        raise HTTPException(status.HTTP_409_CONFLICT, "phone_only")
    if await session.scalar(select(Share.id).where(Share.party_id == party.id)) is not None:
        raise HTTPException(status.HTTP_409_CONFLICT, "already_shared")
    profile = exchange.profile_of(await session.get(Agreement, body.id))
    fields = list(dict.fromkeys([*exchange.ALWAYS, *data.fields]))
    for f in fields:
        if profile[f] == "never":
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "field_not_allowed")
    if any(profile[f] == "reason" for f in fields) and not data.reason:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "reason_required")
    handover = data.purpose == "handover"
    if handover and data.handover_what is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "handover_what_required")
    now = _now()
    name = audit.name_of(principal)
    row = Share(
        purpose=data.purpose,
        handover_what=data.handover_what if handover else None,
        handed_at=now if handover else None,
        party_id=party.id,
        incident_id=incident.id,
        gouvernorat_code=incident.gouvernorat_code,
        body_id=body.id,
        channel=channel,
        fields=fields,
        reason=data.reason if any(profile[f] == "reason" for f in fields) else None,
        note=data.note,
        state="pending",
        sent_at=now,
        simulated=channel == "trial",
        by_name=name,
        updated_at=now,
    )
    session.add(row)
    await session.flush()
    payload = await exchange.incident_data(session, incident, fields, data.note)
    payload["share"] = str(row.id)
    payload["cap"] = exchange.cap_of(incident, body, payload, now)
    event = "incident.notified" if channel == "notify" else "incident.shared"
    ex = await exchange.queue(
        session,
        body,
        event,
        payload,
        key=exchange.short_key(incident.id, body.id, "share"),
        incident_id=incident.id,
        share_id=row.id,
        gouvernorat=incident.gouvernorat_code,
        by_name=name,
    )
    await exchange.deliver(session, ex)
    await _record(
        session,
        principal,
        "share",
        f"incident:{incident.id}",
        incident.gouvernorat_code,
        body_id=str(body.id),
        channel=channel,
        fields=fields,
        reason=row.reason,
    )
    return await share_out(session, row, _now())


async def _share(session: AsyncSession, incident: Incident, party_id: uuid.UUID) -> tuple[Share, Body]:
    _, body = await exchange.party_of(session, incident, party_id)
    row = await session.scalar(select(Share).where(Share.party_id == party_id).with_for_update())
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_shared")
    return row, body


async def update_share(
    session: AsyncSession, principal: Principal, incident: Incident, party_id: uuid.UUID
) -> schemas.ShareOut:
    """The report's current data sent again (same fields, same reason)."""
    exchange.require_open(incident)
    row, body = await _share(session, incident, party_id)
    if exchange.channel_of(body) == "phone":
        raise HTTPException(status.HTTP_409_CONFLICT, "phone_only")
    now = _now()
    payload = await exchange.incident_data(session, incident, list(row.fields), row.note)
    payload["share"] = str(row.id)
    count = await session.scalar(select(func.count()).where(Exchange.share_id == row.id, Exchange.direction == "out"))
    ex = await exchange.queue(
        session,
        body,
        "incident.updated",
        payload,
        key=exchange.short_key(incident.id, body.id, "update", count),
        incident_id=incident.id,
        share_id=row.id,
        gouvernorat=incident.gouvernorat_code,
        by_name=audit.name_of(principal),
    )
    await exchange.deliver(session, ex)
    row.updated_at = now
    await _record(session, principal, "share_update", f"incident:{incident.id}", incident.gouvernorat_code)
    return await share_out(session, row, _now())


async def hand_over(
    session: AsyncSession, principal: Principal, incident: Incident, party_id: uuid.UUID, data: schemas.HandoverIn
) -> schemas.ShareOut:
    """The room hands a report it shared over to the body (the injured to health ...), on the same share: the body
    reads it as a hand-over in its app, and answers it with the same steps."""
    exchange.require_open(incident)
    row, body = await _share(session, incident, party_id)
    if row.state == "declined":
        raise HTTPException(status.HTTP_409_CONFLICT, "closed_record")
    if row.purpose == "handover":
        raise HTTPException(status.HTTP_409_CONFLICT, "already_handed_over")
    now = _now()
    row.purpose, row.handover_what, row.handed_at, row.updated_at = "handover", data.what, now, now
    await session.flush()
    if row.channel == exchange.APP:
        from app.modules.liaison import body_push

        await body_push.notify_request(session, body.id, row.id)
    await _record(
        session, principal, "share_handover", f"incident:{incident.id}", incident.gouvernorat_code, what=data.what
    )
    return await share_out(session, row, now)


async def send_message(
    session: AsyncSession, principal: Principal, incident: Incident, party_id: uuid.UUID, data: schemas.MessageIn
) -> schemas.ShareOut:
    exchange.require_open(incident)
    row, body = await _share(session, incident, party_id)
    if exchange.channel_of(body) not in exchange.MESSAGING:
        raise HTTPException(status.HTTP_409_CONFLICT, "no_messages")
    now = _now()
    name = audit.name_of(principal)
    message = Message(
        share_id=row.id,
        incident_id=incident.id,
        gouvernorat_code=incident.gouvernorat_code,
        direction="out",
        text=data.text,
        by_name=name,
        at=now,
    )
    session.add(message)
    await session.flush()
    ex = await exchange.queue(
        session,
        body,
        "message.sent",
        {"share": str(row.id), "ref": str(incident.id), "text": data.text},
        key=exchange.short_key("msg", message.id),
        incident_id=incident.id,
        share_id=row.id,
        message_id=message.id,
        gouvernorat=incident.gouvernorat_code,
        by_name=name,
    )
    await exchange.deliver(session, ex)
    await _record(session, principal, "message", f"incident:{incident.id}", incident.gouvernorat_code)
    return await share_out(session, row, _now())


# ---------------------------------------------------------------- the inbox


_LAT = func.ST_Y(cast(Inbound.location, Geometry))
_LON = func.ST_X(cast(Inbound.location, Geometry))


async def _nearby(session: AsyncSession, inbound: Inbound) -> tuple[uuid.UUID | None, str | None, int | None]:
    if inbound.location is None:
        return None, None, None
    row = (
        await session.execute(
            text(
                "SELECT i.id, i.title, ST_Distance(i.centroid, x.location)::int AS d FROM liaison.inbound x "
                "JOIN ops.incident i ON i.status = 'open' AND i.centroid IS NOT NULL "
                " AND ST_DWithin(i.centroid, x.location, :m)"
                " AND i.opened_at >= x.received_at - make_interval(hours => 1)"
                " AND (x.category IS NULL OR i.category = x.category OR i.category = 'sos') "
                "WHERE x.id = :id ORDER BY d LIMIT 1"
            ),
            {"id": inbound.id, "m": NEARBY_M},
        )
    ).one_or_none()
    return (row[0], row[1], int(row[2])) if row else (None, None, None)


async def _inbound_out(session: AsyncSession, inbound: Inbound, body: Body) -> schemas.InboundOut:
    point = None
    if inbound.location is not None:
        lat, lon = (await session.execute(select(_LAT, _LON).where(Inbound.id == inbound.id))).one()
        point = schemas.Point(lat=float(lat), lon=float(lon))
    near_id, near_title, near_m = (None, None, None)
    if inbound.state == "new":
        near_id, near_title, near_m = await _nearby(session, inbound)
    to = await session.get(Body, inbound.to_body_id) if inbound.to_body_id is not None else None
    messages = (
        list(await session.scalars(select(Message).where(Message.inbound_id == inbound.id).order_by(Message.at)))
        if inbound.to_body_id is not None
        else []
    )
    return schemas.InboundOut(
        id=inbound.id,
        body_id=body.id,
        body_name=body.name,
        channel=exchange.channel_of(body),
        kind=inbound.kind,
        handover_what=inbound.handover_what,
        category=inbound.category,
        title=inbound.title,
        description=inbound.description,
        address=inbound.address,
        location=point,
        their_ref=inbound.their_ref,
        received_at=inbound.received_at,
        state=inbound.state,
        decided_at=inbound.decided_at,
        decided_by_name=inbound.decided_by_name,
        report_id=inbound.report_id,
        incident_id=inbound.incident_id,
        decline_reason=inbound.decline_reason,
        simulated=inbound.simulated,
        nearby_incident_id=near_id,
        nearby_title=near_title,
        nearby_distance_m=near_m,
        to_body_id=inbound.to_body_id,
        to_body_name=to.name if to is not None else None,
        from_name=inbound.from_name,
        answer_state=inbound.answer_state,
        answered_at=inbound.answered_at,
        answer_means=inbound.answer_means,
        answer_eta_at=inbound.answer_eta_at,
        answer_reason=inbound.answer_reason,
        answered_by_name=inbound.answered_by_name,
        messages=[_message_out(m) for m in messages],
    )


def _message_out(m: Message) -> schemas.MessageOut:
    return schemas.MessageOut(
        id=m.id, direction=m.direction, text=m.text, by_name=m.by_name, at=m.at, received_at=m.received_at
    )


async def inbox(
    session: AsyncSession,
    *,
    state: str | None = None,
    q: str | None = None,
    limit: int = 200,
    between: bool | None = None,
) -> list[schemas.InboundOut]:
    """The bodies' offers to the room, and (0172) the requests between two bodies the room follows (``between``)."""
    query = select(Inbound, Body).join(Body, Body.id == Inbound.body_id)
    if state:
        query = query.where(Inbound.state == state)
    if between is not None:
        query = query.where(Inbound.to_body_id.is_not(None) if between else Inbound.to_body_id.is_(None))
    if q and q.strip():
        like = f"%{q.strip()}%"
        query = query.where(
            or_(
                Inbound.title.ilike(like),
                Inbound.description.ilike(like),
                Inbound.address.ilike(like),
                Body.name.ilike(like),
            )
        )
    rows = (
        await session.execute(
            query.order_by(
                and_(Inbound.state == "new", Inbound.to_body_id.is_(None)).desc(), Inbound.received_at.desc()
            ).limit(limit)
        )
    ).all()
    return [await _inbound_out(session, i, b) for i, b in rows]


async def _pending(session: AsyncSession, inbound_id: uuid.UUID) -> tuple[Inbound, Body]:
    inbound = await session.get(Inbound, inbound_id, with_for_update=True)
    if inbound is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if inbound.state != "new":
        raise HTTPException(status.HTTP_409_CONFLICT, "already_decided")
    body = await session.get(Body, inbound.body_id)
    assert body is not None
    return inbound, body


async def _reply(
    session: AsyncSession, body: Body, inbound: Inbound, event: str, data: dict[str, object], by: str | None
) -> None:
    if exchange.channel_of(body) not in exchange.MESSAGING:
        return
    ex = await exchange.queue(
        session,
        body,
        event,
        {"offer": str(inbound.id), "their_ref": inbound.their_ref, **data},
        key=exchange.short_key("offer", inbound.id, event),
        incident_id=inbound.incident_id,
        gouvernorat=inbound.gouvernorat_code,
        by_name=by,
    )
    await exchange.deliver(session, ex)


async def create_from(
    session: AsyncSession, principal: Principal, inbound_id: uuid.UUID, data: schemas.CreateIn
) -> schemas.InboundOut:
    """A room report whose source is the body (intake channel «partner»)."""
    from app.modules.reports import intake
    from app.modules.reports import schemas as reports_schemas
    from app.modules.reports.domain import Category
    from app.modules.reports.models import Report

    inbound, body = await _pending(session, inbound_id)
    if inbound.location is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "location_required")
    lat, lon = (await session.execute(select(_LAT, _LON).where(Inbound.id == inbound.id))).one()
    wanted = data.category or inbound.category or "other"
    category = Category(wanted) if wanted in {c.value for c in Category} else Category.OTHER
    words = [f"[{body.name}] {inbound.title}"]
    if inbound.description:
        words.append(inbound.description)
    if inbound.their_ref:
        words.append(f"مرجع الجهة: {inbound.their_ref}")
    room = reports_schemas.RoomReportIn(
        category=category,
        location=reports_schemas.LocationIn(lat=float(lat), lon=float(lon)),
        channel="partner",
        text="\n".join(words)[:4000],
        received_at=inbound.received_at,
    )
    report_id = await intake.create(session, principal, room)
    tracking = await session.scalar(select(Report.tracking_code).where(Report.id == report_id))
    name = audit.name_of(principal)
    inbound.state, inbound.decided_at, inbound.decided_by_name, inbound.report_id = "created", _now(), name, report_id
    await session.flush()
    await _reply(session, body, inbound, "offer.taken", {"report": tracking}, name)
    await _record(session, principal, "inbound_create", f"report:{report_id}", inbound.gouvernorat_code)
    return await _inbound_out(session, inbound, body)


async def link(
    session: AsyncSession, principal: Principal, inbound_id: uuid.UUID, data: schemas.LinkIn
) -> schemas.InboundOut:
    """Linked to a report the room already has: the body becomes one of its parties (once, uq_party)."""
    from app.modules.liaison.models import IncidentLevel
    from app.modules.ops import service as incidents

    inbound, body = await _pending(session, inbound_id)
    incident = await incidents.get_in_scope(session, principal, data.incident_id)
    exchange.require_open(incident)
    name = audit.name_of(principal)
    party = await session.scalar(
        select(Party).where(Party.incident_id == incident.id, Party.body_id == body.id, Party.removed_at.is_(None))
    )
    if party is None:
        if await session.get(IncidentLevel, incident.id) is None:
            session.add(
                IncidentLevel(
                    incident_id=incident.id, gouvernorat_code=incident.gouvernorat_code, level=2, set_by_name=name
                )
            )
        session.add(
            Party(
                incident_id=incident.id,
                gouvernorat_code=incident.gouvernorat_code,
                body_id=body.id,
                body_name=body.name,
                reason="الجهة أبلغت عن الحادث نفسه",
                added_by_name=name,
            )
        )
    inbound.state, inbound.decided_at, inbound.decided_by_name = "linked", _now(), name
    inbound.incident_id = incident.id
    await session.flush()
    await _reply(session, body, inbound, "offer.linked", {"ref": str(incident.id)}, name)
    await _record(session, principal, "inbound_link", f"incident:{incident.id}", incident.gouvernorat_code)
    return await _inbound_out(session, inbound, body)


async def decline(
    session: AsyncSession, principal: Principal, inbound_id: uuid.UUID, data: schemas.DeclineIn
) -> schemas.InboundOut:
    inbound, body = await _pending(session, inbound_id)
    if inbound.to_body_id is not None:
        # A request between two bodies: the asked body answers it; the room follows (or opens a report from it).
        raise HTTPException(status.HTTP_409_CONFLICT, "between_bodies")
    name = audit.name_of(principal)
    inbound.state, inbound.decided_at, inbound.decided_by_name = "declined", _now(), name
    inbound.decline_reason = data.reason
    await session.flush()
    await _reply(session, body, inbound, "offer.declined", {"reason": data.reason}, name)
    await _record(session, principal, "inbound_decline", f"liaison_inbound:{inbound.id}", inbound.gouvernorat_code)
    return await _inbound_out(session, inbound, body)


async def sim_offer(session: AsyncSession, principal: Principal, data: schemas.SimOfferIn) -> schemas.InboundOut:
    """[SIM] An offer from a body on the trial channel, as its system would send it."""
    body = await _body(session, data.body_id)
    if exchange.channel_of(body) != "trial":
        raise HTTPException(status.HTTP_409_CONFLICT, "trial_only")
    now = _now()
    payload: dict[str, object] = {
        "event": "incident.offered" if data.kind == "incident" else "support.requested",
        "simulated": True,
        "data": {
            "title": data.title,
            "description": data.description,
            "category": data.category,
            "address": data.address,
            "lat": data.location.lat if data.location else None,
            "lon": data.location.lon if data.location else None,
        },
    }
    ex = Exchange(
        body_id=body.id,
        gouvernorat_code=body.gouvernorat_code,
        direction="in",
        event=str(payload["event"]),
        idempotency_key=exchange.short_key("sim", uuid.uuid4()),
        payload=payload,
        signature_ok=True,
        delivery="accepted",
        attempts=1,
        received_at=now,
        simulated=True,
        by_name=audit.name_of(principal),
        at=now,
    )
    session.add(ex)
    await session.flush()
    data_ = payload["data"]
    assert isinstance(data_, dict)
    inbound = await exchange._offer(session, body, ex, data.kind, data_, payload, now, simulated=True)
    return await _inbound_out(session, inbound, body)


# ---------------------------------------------------------------- the log


def _row(ex: Exchange, body: Body | None, title: str | None) -> dict[str, object]:
    return {
        "id": ex.id,
        "at": ex.at,
        "direction": ex.direction,
        "body_id": ex.body_id,
        "body_name": body.name if body else None,
        "channel": exchange.channel_of(body) if body else None,
        "event": ex.event,
        "incident_id": ex.incident_id,
        "incident_title": title,
        "delivery": ex.delivery,
        "signature_ok": ex.signature_ok,
        "attempts": ex.attempts,
        "simulated": ex.simulated,
        "error": ex.error,
        "by_name": ex.by_name,
    }


async def log(
    session: AsyncSession,
    *,
    direction: str | None = None,
    body_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    delivery: str | None = None,
    days: int = 1,
    limit: int = LOG_LIMIT,
) -> list[schemas.ExchangeRow]:
    query = (
        select(Exchange, Body, Incident.title)
        .outerjoin(Body, Body.id == Exchange.body_id)
        .outerjoin(Incident, Incident.id == Exchange.incident_id)
        .where(Exchange.at >= _now() - timedelta(days=days))
    )
    if direction:
        query = query.where(Exchange.direction == direction)
    if body_id:
        query = query.where(Exchange.body_id == body_id)
    if incident_id:
        query = query.where(Exchange.incident_id == incident_id)
    if delivery:
        query = query.where(Exchange.delivery == delivery)
    rows = (await session.execute(query.order_by(Exchange.at.desc()).limit(limit))).all()
    return [schemas.ExchangeRow.model_validate(_row(ex, b, t)) for ex, b, t in rows]


async def log_detail(session: AsyncSession, exchange_id: uuid.UUID) -> schemas.ExchangeDetail:
    row = (
        await session.execute(
            select(Exchange, Body, Incident.title)
            .outerjoin(Body, Body.id == Exchange.body_id)
            .outerjoin(Incident, Incident.id == Exchange.incident_id)
            .where(Exchange.id == exchange_id)
        )
    ).one_or_none()
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    ex, body, title = row
    return schemas.ExchangeDetail.model_validate(
        {
            **_row(ex, body, title),
            "idempotency_key": ex.idempotency_key,
            "payload": ex.payload,
            "received_at": ex.received_at,
        }
    )
