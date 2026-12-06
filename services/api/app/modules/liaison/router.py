"""Informing the partner bodies by phone, OS20 (docs/phase-os20/design-os20.md).

``/api/v1/staff/liaison``: the operations rooms.

* ``/bodies``, ``/officials``: the contact system, central and regional (a regional room reads its gouvernorat and the
  national bodies and keeps its own; the central room reads every body and keeps the national ones).
* ``/incidents/{id}``: the level of a report, its parties with their calls, and the engine's suggestions;
  ``/incidents/{id}/picker``: suggestions, bodies used in earlier reports of the same kind and the reports' history.
* ``/follow-ups``, ``/calls``, ``/history``: the reminders to call back, the log of the calls and the history of the
  reports with the bodies informed.
"""

import uuid
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.liaison import body_accounts, links, schemas, service
from app.modules.ops import service as incidents
from app.modules.reports.staff_router import READ_ROLES, WRITE_ROLES

router = APIRouter(prefix="/api/v1/staff/liaison", tags=["staff", "liaison"])

Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]
Writer = Annotated[Principal, Depends(require_roles(*WRITE_ROLES))]
Sysadmin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
AccountReader = Annotated[Principal, Depends(require_roles(*READ_ROLES, Role.SYSADMIN))]


# ---------------------------------------------------------------- the contact system


@router.get("/bodies", response_model=list[schemas.BodyOut])
async def list_bodies(
    principal: Reader,
    session: Session,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    national: bool = False,
    category: schemas.Category | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
) -> list[schemas.BodyOut]:
    return await service.list_bodies(
        session, principal, gouvernorat=gouvernorat, national=national, category=category, q=q, archived=archived
    )


@router.post("/bodies", response_model=schemas.BodyOut, status_code=status.HTTP_201_CREATED)
async def create_body(principal: Writer, session: Session, body: schemas.BodyIn) -> schemas.BodyOut:
    out = await service.create_body(session, principal, body)
    await session.commit()
    return out


@router.get("/bodies/{body_id}", response_model=schemas.BodyOut)
async def get_body(principal: Reader, session: Session, body_id: uuid.UUID) -> schemas.BodyOut:
    return await service.get_body(session, principal, body_id)


@router.patch("/bodies/{body_id}", response_model=schemas.BodyOut)
async def patch_body(
    principal: Writer, session: Session, body_id: uuid.UUID, body: schemas.BodyPatch
) -> schemas.BodyOut:
    out = await service.patch_body(session, principal, body_id, body)
    await session.commit()
    return out


@router.post("/bodies/{body_id}/archive", response_model=schemas.BodyOut)
async def archive_body(principal: Writer, session: Session, body_id: uuid.UUID) -> schemas.BodyOut:
    out = await service.archive_body(session, principal, body_id)
    await session.commit()
    return out


@router.put("/bodies/{body_id}/mode", response_model=schemas.BodyOut)
async def set_body_mode(
    principal: Sysadmin, session: Session, body_id: uuid.UUID, body: schemas.BodyModeIn
) -> schemas.BodyOut:
    """Crisis management (0148): only the system administrator makes a body work inside the platform, or not."""
    out = await service.switch_body_mode(session, principal, body_id, body)
    await session.commit()
    return out


# ---------------------------------------------------------------- the accounts of a body inside the platform (0150)


@router.get("/bodies/{body_id}/accounts", response_model=list[body_accounts.BodyAccountOut])
async def body_account_list(
    principal: AccountReader,
    session: Session,
    body_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[body_accounts.BodyAccountOut]:
    return await body_accounts.listing(session, body_id, None, q)


@router.post(
    "/bodies/{body_id}/accounts", response_model=body_accounts.BodyAccountOut, status_code=status.HTTP_201_CREATED
)
async def request_body_account(
    principal: Writer, session: Session, body_id: uuid.UUID, body: body_accounts.BodyAccountIn
) -> body_accounts.BodyAccountOut:
    """A member on the list the body's manager sent, entered by the room; the system administrator decides."""
    out = await body_accounts.request(session, principal, body_id, body)
    await session.commit()
    return out


@router.get("/body-accounts", response_model=list[body_accounts.BodyAccountOut])
async def body_account_queue(
    principal: Sysadmin,
    session: Session,
    state: Annotated[body_accounts.Status | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> list[body_accounts.BodyAccountOut]:
    """Every body's accounts for the system administrator, the requests waiting first when filtered."""
    return await body_accounts.listing(session, None, state, q)


@router.get("/body-accounts/export")
async def export_body_accounts(
    principal: Sysadmin,
    session: Session,
    format: table_export.Format,
    state: Annotated[body_accounts.Status | None, Query(alias="status")] = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    body_id: uuid.UUID | None = None,
) -> Response:
    rows = await body_accounts.listing(session, body_id, state, q)
    return table_export.respond(body_accounts.book(rows), format, "body-accounts")


@router.post("/body-accounts/{account_id}/approve", response_model=body_accounts.BodyAccountApprovedOut)
async def approve_body_account(
    principal: Sysadmin, session: Session, account_id: uuid.UUID
) -> body_accounts.BodyAccountApprovedOut:
    """The system administrator activates the account: the temporary password is shown once, here only."""
    out = await body_accounts.approve(session, principal, account_id)
    await session.commit()
    return out


@router.post("/body-accounts/{account_id}/refuse", response_model=body_accounts.BodyAccountOut)
async def refuse_body_account(
    principal: Sysadmin, session: Session, account_id: uuid.UUID, body: body_accounts.BodyAccountReasonIn
) -> body_accounts.BodyAccountOut:
    out = await body_accounts.refuse(session, principal, account_id, body.reason)
    await session.commit()
    return out


@router.post("/body-accounts/{account_id}/suspend", response_model=body_accounts.BodyAccountOut)
async def suspend_body_account(
    principal: Sysadmin, session: Session, account_id: uuid.UUID, body: body_accounts.BodyAccountReasonIn
) -> body_accounts.BodyAccountOut:
    out = await body_accounts.suspend(session, principal, account_id, body.reason)
    await session.commit()
    return out


@router.post("/body-accounts/{account_id}/reactivate", response_model=body_accounts.BodyAccountOut)
async def reactivate_body_account(
    principal: Sysadmin, session: Session, account_id: uuid.UUID
) -> body_accounts.BodyAccountOut:
    out = await body_accounts.reactivate(session, principal, account_id)
    await session.commit()
    return out


@router.put("/bodies/{body_id}/accounts-manager", response_model=body_accounts.MembersOut)
async def name_body_accounts_manager(
    principal: Sysadmin, session: Session, body_id: uuid.UUID, body: body_accounts.ManagerIn
) -> body_accounts.MembersOut:
    """Phase 3c (0152): the body's accounts manager, proposed by its head, and the cap on its accounts."""
    out = await body_accounts.name_manager(session, principal, body_id, body)
    await session.commit()
    return out


@router.delete("/bodies/{body_id}/accounts-manager", response_model=body_accounts.MembersOut)
async def withdraw_body_accounts_manager(
    principal: Sysadmin, session: Session, body_id: uuid.UUID
) -> body_accounts.MembersOut:
    """The room enters the body's list again; the member stays, and so does the cap."""
    out = await body_accounts.withdraw_manager(session, principal, body_id)
    await session.commit()
    return out


@router.post("/bodies/{body_id}/restore", response_model=schemas.BodyOut)
async def restore_body(principal: Writer, session: Session, body_id: uuid.UUID) -> schemas.BodyOut:
    out = await service.restore_body(session, principal, body_id)
    await session.commit()
    return out


@router.post("/bodies/{body_id}/officials", response_model=schemas.OfficialOut, status_code=status.HTTP_201_CREATED)
async def add_official(
    principal: Writer, session: Session, body_id: uuid.UUID, body: schemas.OfficialIn
) -> schemas.OfficialOut:
    out = await service.add_official(session, principal, body_id, body)
    await session.commit()
    return out


@router.patch("/officials/{official_id}", response_model=schemas.OfficialOut)
async def patch_official(
    principal: Writer, session: Session, official_id: uuid.UUID, body: schemas.OfficialPatch
) -> schemas.OfficialOut:
    out = await service.patch_official(session, principal, official_id, body)
    await session.commit()
    return out


@router.delete("/officials/{official_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_official(principal: Writer, session: Session, official_id: uuid.UUID) -> Response:
    await service.archive_official(session, principal, official_id)
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/officials/{official_id}/restore", response_model=schemas.OfficialOut)
async def restore_official(principal: Writer, session: Session, official_id: uuid.UUID) -> schemas.OfficialOut:
    out = await service.restore_official(session, principal, official_id)
    await session.commit()
    return out


# ---------------------------------------------------------------- a report


@router.get("/incidents/{incident_id}", response_model=schemas.IncidentLiaison)
async def incident_view(principal: Reader, session: Session, incident_id: uuid.UUID) -> schemas.IncidentLiaison:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    return await service.incident_view(session, incident, principal)


@router.put("/incidents/{incident_id}/level", response_model=schemas.IncidentLiaison)
async def set_level(
    principal: Writer, session: Session, incident_id: uuid.UUID, body: schemas.LevelIn
) -> schemas.IncidentLiaison:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await service.set_level(session, principal, incident, body)
    await session.commit()
    return out


@router.get("/incidents/{incident_id}/picker", response_model=schemas.PickerOut)
async def picker(principal: Reader, session: Session, incident_id: uuid.UUID) -> schemas.PickerOut:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    return await service.picker(session, incident)


@router.post("/incidents/{incident_id}/parties", response_model=schemas.IncidentLiaison)
async def add_parties(
    principal: Writer, session: Session, incident_id: uuid.UUID, body: schemas.PartiesIn
) -> schemas.IncidentLiaison:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await service.add_parties(session, principal, incident, body)
    await session.commit()
    return out


@router.patch("/incidents/{incident_id}/parties/{party_id}", response_model=schemas.IncidentLiaison)
async def patch_party(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID, body: schemas.PartyPatch
) -> schemas.IncidentLiaison:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await service.patch_party(session, principal, incident, party_id, body)
    await session.commit()
    return out


@router.delete("/incidents/{incident_id}/parties/{party_id}", response_model=schemas.IncidentLiaison)
async def remove_party(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID
) -> schemas.IncidentLiaison:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await service.remove_party(session, principal, incident, party_id)
    await session.commit()
    return out


@router.post(
    "/incidents/{incident_id}/parties/{party_id}/calls",
    response_model=schemas.CallOut,
    status_code=status.HTTP_201_CREATED,
)
async def add_call(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID, body: schemas.CallIn
) -> schemas.CallOut:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await service.add_call(session, principal, incident, party_id, body)
    await session.commit()
    return out


# ---------------------------------------------------------------- follow-ups, log, history


@router.get("/follow-ups", response_model=list[schemas.CallOut])
async def follow_ups(_: Reader, session: Session, incident_id: uuid.UUID | None = None) -> list[schemas.CallOut]:
    return await service.follow_ups(session, incident_id)


@router.post("/calls/{call_id}/follow-up-done", response_model=schemas.CallOut)
async def follow_up_done(principal: Writer, session: Session, call_id: uuid.UUID) -> schemas.CallOut:
    out = await service.follow_up_done(session, principal, call_id)
    await session.commit()
    return out


@router.get("/calls", response_model=list[schemas.CallOut])
async def call_log(
    _: Reader,
    session: Session,
    incident_id: uuid.UUID | None = None,
    result: Literal["answered", "no_answer", "busy", "wrong_number"] | None = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
) -> list[schemas.CallOut]:
    return await service.call_log(session, incident_id=incident_id, result=result, limit=limit)


@router.get("/history", response_model=list[schemas.HistoryRow])
async def history(
    _: Reader,
    session: Session,
    category: Annotated[str | None, Query(max_length=40)] = None,
    level: Annotated[int | None, Query(ge=1, le=2)] = None,
    limit: Annotated[int, Query(ge=1, le=200)] = 50,
) -> list[schemas.HistoryRow]:
    return await service.history(session, category=category, level=level, limit=limit)


# ---------------------------------------------------------------- OS20-1, the automatic link
# Held by one axis of the administrator (idea.liaison_exchange): hidden until the agreements are signed, every route
# below is refused, every body reads as phone only, and nothing is deleted.

Keeper = Annotated[Principal, Depends(require_roles(Role.OPS_MANAGER))]


@router.get("/bodies/{body_id}/agreement", response_model=schemas.AgreementOut)
async def get_agreement(_: Reader, session: Session, body_id: uuid.UUID) -> schemas.AgreementOut:
    return await links.get_agreement(session, body_id)


@router.put("/bodies/{body_id}/agreement", response_model=schemas.AgreementOut)
async def put_agreement(
    principal: Keeper, session: Session, body_id: uuid.UUID, body: schemas.AgreementIn
) -> schemas.AgreementOut:
    out = await links.put_agreement(session, principal, body_id, body)
    await session.commit()
    return out


@router.post("/bodies/{body_id}/agreement/key", response_model=schemas.KeyOut)
async def new_key(principal: Keeper, session: Session, body_id: uuid.UUID) -> schemas.KeyOut:
    out = await links.new_key(session, principal, body_id)
    await session.commit()
    return out


@router.post("/bodies/{body_id}/agreement/test", response_model=schemas.AgreementOut)
async def test_link(principal: Keeper, session: Session, body_id: uuid.UUID) -> schemas.AgreementOut:
    out = await links.test_link(session, principal, body_id)
    await session.commit()
    return out


@router.get("/incidents/{incident_id}/parties/{party_id}/share", response_model=schemas.ShareOffer)
async def share_offer(
    principal: Reader, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID
) -> schemas.ShareOffer:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    return await links.offer(session, incident, party_id)


@router.post(
    "/incidents/{incident_id}/parties/{party_id}/share",
    response_model=schemas.ShareOut,
    status_code=status.HTTP_201_CREATED,
)
async def share(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID, body: schemas.ShareIn
) -> schemas.ShareOut:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await links.share(session, principal, incident, party_id, body)
    await session.commit()
    return out


@router.post("/incidents/{incident_id}/parties/{party_id}/share/update", response_model=schemas.ShareOut)
async def update_share(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID
) -> schemas.ShareOut:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await links.update_share(session, principal, incident, party_id)
    await session.commit()
    return out


@router.post("/incidents/{incident_id}/parties/{party_id}/share/handover", response_model=schemas.ShareOut)
async def hand_over(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID, body: schemas.HandoverIn
) -> schemas.ShareOut:
    """The room hands the report over to the body it shared it with (0175)."""
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await links.hand_over(session, principal, incident, party_id, body)
    await session.commit()
    return out


@router.post("/incidents/{incident_id}/parties/{party_id}/messages", response_model=schemas.ShareOut)
async def send_message(
    principal: Writer, session: Session, incident_id: uuid.UUID, party_id: uuid.UUID, body: schemas.MessageIn
) -> schemas.ShareOut:
    incident = await incidents.get_in_scope(session, principal, incident_id)
    out = await links.send_message(session, principal, incident, party_id, body)
    await session.commit()
    return out


@router.get("/inbox", response_model=list[schemas.InboundOut])
async def inbox(
    _: Reader,
    session: Session,
    state: schemas.InboundState | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    limit: Annotated[int, Query(ge=1, le=500)] = 200,
    between: bool | None = None,
) -> list[schemas.InboundOut]:
    return await links.inbox(session, state=state, q=q, limit=limit, between=between)


@router.post("/inbox/{inbound_id}/create", response_model=schemas.InboundOut)
async def inbox_create(
    principal: Writer, session: Session, inbound_id: uuid.UUID, body: schemas.CreateIn
) -> schemas.InboundOut:
    out = await links.create_from(session, principal, inbound_id, body)
    await session.commit()
    return out


@router.post("/inbox/{inbound_id}/link", response_model=schemas.InboundOut)
async def inbox_link(
    principal: Writer, session: Session, inbound_id: uuid.UUID, body: schemas.LinkIn
) -> schemas.InboundOut:
    out = await links.link(session, principal, inbound_id, body)
    await session.commit()
    return out


@router.post("/inbox/{inbound_id}/decline", response_model=schemas.InboundOut)
async def inbox_decline(
    principal: Writer, session: Session, inbound_id: uuid.UUID, body: schemas.DeclineIn
) -> schemas.InboundOut:
    out = await links.decline(session, principal, inbound_id, body)
    await session.commit()
    return out


@router.post("/inbox/sim", response_model=schemas.InboundOut, status_code=status.HTTP_201_CREATED)
async def inbox_sim(principal: Writer, session: Session, body: schemas.SimOfferIn) -> schemas.InboundOut:
    """[SIM] An offer from a body on the trial channel."""
    out = await links.sim_offer(session, principal, body)
    await session.commit()
    return out


@router.get("/exchange", response_model=list[schemas.ExchangeRow])
async def exchange_log(
    _: Reader,
    session: Session,
    direction: Literal["out", "in"] | None = None,
    body_id: uuid.UUID | None = None,
    incident_id: uuid.UUID | None = None,
    delivery: Literal["pending", "received", "refused", "accepted", "stale"] | None = None,
    days: Annotated[int, Query(ge=1, le=90)] = 1,
    limit: Annotated[int, Query(ge=1, le=500)] = 500,
) -> list[schemas.ExchangeRow]:
    return await links.log(
        session,
        direction=direction,
        body_id=body_id,
        incident_id=incident_id,
        delivery=delivery,
        days=days,
        limit=limit,
    )


@router.get("/exchange/{exchange_id}", response_model=schemas.ExchangeDetail)
async def exchange_detail(_: Reader, session: Session, exchange_id: uuid.UUID) -> schemas.ExchangeDetail:
    return await links.log_detail(session, exchange_id)
