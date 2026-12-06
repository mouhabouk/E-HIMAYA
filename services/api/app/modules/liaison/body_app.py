"""The window of a partner body inside the platform (crisis management, phase 3, migration 0150).

A member of a body signs in to the staff app with the account the system administrator activated (username, password,
authenticator-app code). The window gives the directives for all the bodies and those that list the member's body, with
its own receipt only (never another body's), and records the body's receipt or execution itself (channel ``system``).

Every call checks the row, not only the token: an account suspended or a body brought back to «contacted» is refused
at once (403 ``body_account_inactive``). A partner body's token reaches no other route (``get_principal``) and reads
nothing through row-level security; the window runs as the system and filters to the member's own body.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import as_system, get_session
from app.core.security import PARTNER_BODY_PREFIX, Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.crisis import schemas as crisis_schemas
from app.modules.crisis import seats, targets
from app.modules.crisis import service as crisis_service
from app.modules.crisis.models import Axis, Directive, DirectiveTarget, Seat
from app.modules.features import service as features
from app.modules.liaison import body_accounts, body_push, body_requests, body_sms
from app.modules.liaison import schemas as liaison_schemas
from app.modules.liaison.models import Body, BodyAccount

router = APIRouter(prefix=PARTNER_BODY_PREFIX, tags=["partner-body"])
Session = Annotated[AsyncSession, Depends(get_session)]
Member = Annotated[Principal, Depends(require_roles(Role.PARTNER_BODY))]


class BodyMeOut(BaseModel):
    body_id: str
    body_name: str
    full_name: str
    username: str
    sub_unit: str | None
    title: str | None
    #: Phase 3c (0152): the member keeps its body's list of members.
    accounts_manager: bool = False
    #: «ء-حماية شريك» (0173): the body's tone inside the royal frame, or none.
    colour: str | None = None
    roles: list[str] = Field(default_factory=lambda: [Role.PARTNER_BODY.value])
    # What the system administrator hides of the window (the app hides it too; the server refuses it anyway).
    hidden_features: list[str] = Field(default_factory=list)


async def _member(session: AsyncSession, principal: Principal) -> tuple[BodyAccount, Body]:
    found = (
        await session.execute(
            select(BodyAccount, Body)
            .join(Body, Body.id == BodyAccount.body_id)
            .where(BodyAccount.account_id == principal.subject)
        )
    ).first()
    if found is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "body_account_inactive")
    account, body = found
    if account.status != "active" or body.status != "active" or body.mode != "inside":
        raise HTTPException(status.HTTP_403_FORBIDDEN, "body_account_inactive")
    return account, body


@router.get("/me", response_model=BodyMeOut)
async def me(principal: Member, session: Session) -> BodyMeOut:
    async with as_system(session):
        account, body = await _member(session, principal)
    return BodyMeOut(
        body_id=str(body.id),
        body_name=body.name,
        full_name=account.full_name,
        username=account.username,
        sub_unit=account.sub_unit,
        title=account.title,
        accounts_manager=account.manager,
        colour=body.colour,
        hidden_features=await features.hidden_keys(principal, ("field_app",)),
    )


class BodyDeviceIn(BaseModel):
    """The push token of the member's phone (phase 3b): a new directive for its body rings it."""

    push_token: str = Field(min_length=10, max_length=4096)
    platform: Literal["android", "ios"] = "android"


@router.put("/device", status_code=status.HTTP_204_NO_CONTENT)
async def register_device(principal: Member, session: Session, body: BodyDeviceIn) -> Response:
    async with as_system(session):
        await _member(session, principal)
    await body_push.register(session, principal.subject, body.push_token, body.platform)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.delete("/device", status_code=status.HTTP_204_NO_CONTENT)
async def forget_device(principal: Member, session: Session, body: BodyDeviceIn) -> Response:
    """On sign-out: the phone stops ringing for this member (an inactive member may still forget its phone)."""
    await body_push.forget(session, principal.subject, body.push_token)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


async def _reaches_member(session: AsyncSession, directive: Directive, account: BodyAccount) -> bool:
    """A directive that names a sub-unit of the body is for that sub-unit's members and the members of the whole body,
    the same rule as its push (Greater Tunis exercise, 2026-12-05: a land guard officer read, and answered for the
    body, a decision addressed to the maritime guard)."""
    if directive.bodies_audience != "listed":
        return True
    target = await session.get(DirectiveTarget, (directive.id, account.body_id))
    return target is None or body_push.reaches(target.sub_unit, account.sub_unit)


@router.get("/directives", response_model=crisis_schemas.DirectiveList)
async def directives(principal: Member, session: Session) -> crisis_schemas.DirectiveList:
    """The body's directives, newest first, on the open axes and the closed ones."""
    async with as_system(session):
        account, body = await _member(session, principal)
        query = (
            select(Directive)
            .where(targets.for_body(body.id, body.gouvernorat_code))
            .order_by(Directive.issued_at.desc())
            .limit(200)
        )
        found = [d for d in await session.scalars(query) if await _reaches_member(session, d, account)]
        axes = {a.id: a for a in await session.scalars(select(Axis).where(Axis.id.in_({d.axis_id for d in found})))}
        items = await crisis_service.directives_out(session, found, principal, axes, only_body=body.id)
    return crisis_schemas.DirectiveList(items=items)


@router.post("/directives/{directive_id}/status", response_model=crisis_schemas.DirectiveOut)
async def record_status(
    principal: Member, session: Session, directive_id: uuid.UUID, body: crisis_schemas.TargetStatusIn
) -> crisis_schemas.DirectiveOut:
    """The body records its own receipt or execution (channel ``system``); the directive itself never changes."""
    async with as_system(session):
        account, partner = await _member(session, principal)
        directive = await session.scalar(
            select(Directive)
            .where(Directive.id == directive_id, targets.for_body(partner.id, partner.gouvernorat_code))
            .with_for_update()
        )
        if directive is None or not await _reaches_member(session, directive, account):
            raise HTTPException(status.HTTP_404_NOT_FOUND, "directive_not_found")
        axis = await crisis_service.get_axis(session, directive.axis_id)
        own = body.model_copy(update={"channel": "system"})
        await targets.record(session, principal, axis, directive, partner.id, own)
        listed = await crisis_service.directives_out(
            session, [directive], principal, {axis.id: axis}, only_body=partner.id
        )
    await session.commit()
    return listed[0]


# ---------------------------------------------------------------- the body's members, kept by its manager (phase 3c)


async def _accounts_manager(session: AsyncSession, principal: Principal) -> tuple[BodyAccount, Body]:
    account, body = await _member(session, principal)
    if not account.manager:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_accounts_manager")
    return account, body


@router.get("/members", response_model=body_accounts.MembersOut)
async def members(
    principal: Member, session: Session, q: Annotated[str | None, Query(max_length=100)] = None
) -> body_accounts.MembersOut:
    """The body's own members (never another body's), with the cap the system administrator set."""
    async with as_system(session):
        _, body = await _accounts_manager(session, principal)
        return await body_accounts.members(session, body, q)


@router.get("/members/export")
async def export_members(
    principal: Member,
    session: Session,
    format: table_export.Format,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    async with as_system(session):
        _, body = await _accounts_manager(session, principal)
        rows = await body_accounts.listing(session, body.id, None, q)
    return table_export.respond(body_accounts.book(rows), format, "body-members")


@router.post("/members", response_model=body_accounts.BodyAccountOut, status_code=status.HTTP_201_CREATED)
async def add_member(
    principal: Member, session: Session, body: body_accounts.BodyAccountIn
) -> body_accounts.BodyAccountOut:
    """A member the manager submits; the system administrator accepts or refuses it."""
    async with as_system(session):
        manager, partner = await _accounts_manager(session, principal)
        out = await body_accounts.member_request(session, principal, manager, partner, body)
    await session.commit()
    return out


@router.patch("/members/{account_id}", response_model=body_accounts.BodyAccountOut)
async def edit_member(
    principal: Member, session: Session, account_id: uuid.UUID, body: body_accounts.BodyAccountPatch
) -> body_accounts.BodyAccountOut:
    async with as_system(session):
        manager, _ = await _accounts_manager(session, principal)
        out = await body_accounts.member_patch(session, principal, manager, account_id, body)
    await session.commit()
    return out


@router.post("/members/{account_id}/archive", response_model=body_accounts.BodyAccountOut)
async def archive_member(
    principal: Member, session: Session, account_id: uuid.UUID, body: body_accounts.BodyAccountReasonIn
) -> body_accounts.BodyAccountOut:
    """Off the list, never deleted: an active member suspended, a waiting request withdrawn."""
    async with as_system(session):
        manager, _ = await _accounts_manager(session, principal)
        out = await body_accounts.member_archive(session, principal, manager, account_id, body.reason)
    await session.commit()
    return out


# ---------------------------------------------------------------- the body's seat in the crisis committee (0156)


class BodySeatOut(BaseModel):
    seat: seats.SeatOut
    axis_id: str
    axis_number: str
    axis_name: str
    route: seats.Route


async def _own_seat(session: AsyncSession, principal: Principal, seat_id: uuid.UUID) -> Seat:
    """A seat the member holds; any other seat does not exist for it (404)."""
    account, _ = await _member(session, principal)
    seat: Seat | None = await session.scalar(seats.member_seats_query(account).where(Seat.id == seat_id))
    if seat is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "seat_not_found")
    return seat


@router.get("/seats", response_model=list[BodySeatOut])
async def my_seats(principal: Member, session: Session) -> list[BodySeatOut]:
    """The member's seats on the open crisis axes: its body's, for its sub-unit, or given to it by name."""
    async with as_system(session):
        account, _ = await _member(session, principal)
        rows = list(await session.scalars(seats.member_seats_query(account).order_by(Seat.opened_at.desc())))
        axes = {a.id: a for a in await session.scalars(select(Axis).where(Axis.id.in_({r.axis_id for r in rows})))}
        outs = await seats.seats_out(session, rows)
    return [
        BodySeatOut(
            seat=o,
            axis_id=str(r.axis_id),
            axis_number=axes[r.axis_id].number,
            axis_name=axes[r.axis_id].name,
            route=axes[r.axis_id].auto_route,
        )
        for r, o in zip(rows, outs, strict=True)
    ]


@router.get("/seats/{seat_id}/incidents", response_model=list[seats.RoutingOut])
async def seat_incidents(principal: Member, session: Session, seat_id: uuid.UUID) -> list[seats.RoutingOut]:
    """The interventions routed to the seat: the facts only (no reporter, no title, none of our teams' positions)."""
    async with as_system(session):
        seat = await _own_seat(session, principal, seat_id)
        return await seats.routings(session, seat.axis_id, seat_id=seat.id)


@router.post("/seats/{seat_id}/incidents/{incident_id}/receipt", status_code=status.HTTP_204_NO_CONTENT)
async def seat_incident_receipt(
    principal: Member, session: Session, seat_id: uuid.UUID, incident_id: uuid.UUID
) -> Response:
    async with as_system(session):
        seat = await _own_seat(session, principal, seat_id)
        await seats.receive(session, principal, seat, incident_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.get("/seats/{seat_id}/updates", response_model=list[seats.SeatUpdateOut])
async def seat_updates(principal: Member, session: Session, seat_id: uuid.UUID) -> list[seats.SeatUpdateOut]:
    """Its own body's updates, and the other seats' shared ones (never another body's committee-only update)."""
    async with as_system(session):
        seat = await _own_seat(session, principal, seat_id)
        return await seats.updates(session, seat.axis_id, for_body=seat.body_id)


@router.post("/seats/{seat_id}/updates", response_model=seats.SeatUpdateOut, status_code=status.HTTP_201_CREATED)
async def post_seat_update(
    principal: Member, session: Session, seat_id: uuid.UUID, body: seats.SeatUpdateIn
) -> seats.SeatUpdateOut:
    """A structured update on the seat's own field, written by the member (channel ``system``)."""
    async with as_system(session):
        seat = await _own_seat(session, principal, seat_id)
        row = await seats.post_update(session, principal, seat, body, "system")
        (out,) = [u for u in await seats.updates(session, seat.axis_id, seat_id=seat.id) if u.id == str(row.id)]
    await session.commit()
    return out


# ---------------------------------------------------------------- «ء-حماية شريك» phase 2: requests (0172)


@router.get("/requests", response_model=list[body_requests.BodyRequestOut])
async def requests(
    principal: Member, session: Session, q: Annotated[str | None, Query(max_length=100)] = None
) -> list[body_requests.BodyRequestOut]:
    """The reports the room shared with the body, the requests another body asked of it, and its own."""
    async with as_system(session):
        _, body = await _member(session, principal)
        return await body_requests.listing(session, principal, body, q)


@router.get("/requests/export")
async def export_requests(
    principal: Member,
    session: Session,
    format: table_export.Format,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    async with as_system(session):
        _, body = await _member(session, principal)
        rows = await body_requests.listing(session, principal, body, q, limit=2000)
    return table_export.respond(body_requests.book(rows, body.name), format, "body-requests")


@router.get("/peers", response_model=list[body_requests.BodyPeerOut])
async def peers(principal: Member, session: Session) -> list[body_requests.BodyPeerOut]:
    """The other bodies inside the platform a request may be addressed to."""
    async with as_system(session):
        _, body = await _member(session, principal)
        return await body_requests.peers(session, body)


@router.post("/requests", response_model=body_requests.BodyRequestOut, status_code=status.HTTP_201_CREATED)
async def ask(principal: Member, session: Session, body: body_requests.BodyRequestIn) -> body_requests.BodyRequestOut:
    """A request of the body: to the room (its inbox), or to another body inside (the room follows it)."""
    async with as_system(session):
        account, partner = await _member(session, principal)
        out = await body_requests.ask(session, principal, account, partner, body)
    await session.commit()
    return out


@router.post("/requests/{request_id}/answer", response_model=body_requests.BodyRequestOut)
async def answer(
    principal: Member, session: Session, request_id: uuid.UUID, body: body_requests.BodyAnswerIn
) -> body_requests.BodyRequestOut:
    """The body's answer to a request asked of it: received, accepted (means, arrival), en route, on scene, declined."""
    async with as_system(session):
        account, partner = await _member(session, principal)
        out = await body_requests.answer(session, principal, account, partner, request_id, body)
    await session.commit()
    return out


class BodySmsKeyOut(BaseModel):
    key: str
    member_id: uuid.UUID


@router.post("/sms-key", response_model=BodySmsKeyOut)
async def sms_key(principal: Member, session: Session) -> BodySmsKeyOut:
    """The member's key for its signed EH4 short SMS answers, made on the first call while online (body_sms)."""
    async with as_system(session):
        account, _ = await _member(session, principal)
        if account.sms_key is None:
            account.sms_key = body_sms.new_key()
            await audit.record(
                session,
                actor=audit.actor_of(principal),
                action="liaison.body_sms_key",
                target=f"body_account:{account.id}",
                gouvernorats=[account.gouvernorat_code] if account.gouvernorat_code else None,
            )
        out = BodySmsKeyOut(key=account.sms_key, member_id=account.id)
    await session.commit()
    return out


@router.post("/requests/{request_id}/messages", response_model=body_requests.BodyRequestOut)
async def request_message(
    principal: Member, session: Session, request_id: uuid.UUID, body: liaison_schemas.MessageIn
) -> body_requests.BodyRequestOut:
    async with as_system(session):
        account, partner = await _member(session, principal)
        out = await body_requests.message(session, principal, account, partner, request_id, body)
    await session.commit()
    return out
