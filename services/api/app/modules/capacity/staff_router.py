"""Hospital capacity in the dashboard (OS5): the system administrator's accounts, nominative lists, proposals to the
survey and shared lists; the kinds of the portal in the permissions page (the mother board); the crisis axis' tab
«الطاقة والإيواء» and the map layer; the crews' ranking in the staff app."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.capacity import schemas, service
from app.modules.capacity.models import KindSetting, Transport
from app.modules.crisis import domain as crisis_domain
from app.modules.crisis import service as crisis
from app.modules.crisis.router import Reader as AxisReader
from app.modules.ops import crew
from app.modules.ops.crew_router import Device, Leader
from app.modules.ops.models import Incident
from app.modules.orgs.models import Organization
from app.modules.orgs.staff_router import ORG_READ_ROLES

router = APIRouter(prefix="/api/v1/staff", tags=["staff", "hospitals"])
crew_router = APIRouter(prefix="/api/v1/crew", tags=["crew"])
Session = Annotated[AsyncSession, Depends(get_session)]
Admin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
MapReader = Annotated[
    Principal,
    Depends(require_roles(Role.OPERATOR, Role.OPS_MANAGER, Role.FIELD_COMMANDER, Role.GOVERNOR, Role.MINISTER)),
]
# The singled-out kinds of the main menu: the readers of the institutions, and the administrator (their accounts).
KindListReader = Annotated[Principal, Depends(require_roles(*ORG_READ_ROLES, Role.SYSADMIN))]
State = Annotated[str, Query(pattern="^(pending|active|refused|suspended)$")]


async def _log(session: AsyncSession, principal: Principal, action: str, target: str, **details: object) -> None:
    await audit.record(session, actor=audit.actor_of(principal), action=action, target=target, details=details or None)
    await session.commit()


# ---------------------------------------------------------------- accounts of the health institutions


@router.get("/hospital-accounts", response_model=list[schemas.AccountRequestOut])
async def list_accounts(
    principal: Admin, session: Session, state: State = "pending"
) -> list[schemas.AccountRequestOut]:
    return await service.list_requests(session, state)


@router.post("/hospital-accounts/{request_id}/activate", response_model=schemas.AccountRequestOut)
async def activate(
    principal: Admin, session: Session, request_id: uuid.UUID, body: schemas.ActivateIn
) -> schemas.AccountRequestOut:
    """Activate and assign: only a person named on the institution's nominative list (409 ``not_on_nominal_list``)."""
    row = await service.activate(session, principal, request_id, body)
    org = await session.get(Organization, row.org_id)
    await _log(
        session, principal, "hospital.account_activated", f"cap_request:{row.id}", org_id=str(row.org_id), role=row.role
    )
    return service.request_out(row, org.name if org else None, full=True, matched=True)


@router.post("/hospital-accounts/{request_id}/refuse", response_model=schemas.AccountRequestOut)
async def refuse(
    principal: Admin, session: Session, request_id: uuid.UUID, body: schemas.DecisionIn
) -> schemas.AccountRequestOut:
    row = await service.decide(session, principal, request_id, "refused", body.reason)
    await _log(session, principal, "hospital.account_refused", f"cap_request:{row.id}")
    return service.request_out(row, full=True)


@router.post("/hospital-accounts/{request_id}/suspend", response_model=schemas.AccountRequestOut)
async def suspend(
    principal: Admin, session: Session, request_id: uuid.UUID, body: schemas.DecisionIn
) -> schemas.AccountRequestOut:
    row = await service.decide(session, principal, request_id, "suspended", body.reason)
    await _log(session, principal, "hospital.account_suspended", f"cap_request:{row.id}")
    return service.request_out(row, full=True)


@router.get("/hospital-accounts/orgs", response_model=list[schemas.HealthOrgOut])
async def health_orgs(principal: Admin, session: Session) -> list[schemas.HealthOrgOut]:
    return await service.health_orgs(session)


@router.get("/hospital-accounts/orgs/{org_id}/list", response_model=schemas.NominalListOut | None)
async def get_list(principal: Admin, session: Session, org_id: uuid.UUID) -> schemas.NominalListOut | None:
    row = await service.latest_list(session, org_id)
    return await service.list_out(session, row, full=True) if row else None


@router.post(
    "/hospital-accounts/orgs/{org_id}/list", response_model=schemas.NominalListOut, status_code=status.HTTP_201_CREATED
)
async def record_list(
    principal: Admin, session: Session, org_id: uuid.UUID, body: schemas.NominalListIn
) -> schemas.NominalListOut:
    """The stamped list received from the general manager, entered by the administrator."""
    org = await session.get(Organization, org_id)
    if org is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "org_not_found")
    row = await service.record_list(
        session, org, body, source="dashboard", actor=audit.actor_of(principal), name=audit.name_of(principal)
    )
    out = await service.list_out(session, row, full=True)
    await _log(session, principal, "hospital.nominal_list_recorded", f"org:{org.id}", entries=len(body.entries))
    return out


@router.get("/hospital-accounts/proposals", response_model=list[schemas.ProposalOut])
async def proposals(
    principal: Admin, session: Session, state: Annotated[str, Query(pattern="^(open|accepted|refused)$")] = "open"
) -> list[schemas.ProposalOut]:
    return await service.proposals(session, state)


@router.post("/hospital-accounts/proposals/{proposal_id}/decide", response_model=schemas.ProposalOut)
async def decide_proposal(
    principal: Admin, session: Session, proposal_id: uuid.UUID, body: schemas.ProposalDecisionIn
) -> schemas.ProposalOut:
    """What the portal sent to the field survey: accepted into the layer's next version, or refused."""
    row = await service.decide_proposal(session, principal, proposal_id, body.accept)
    out = next(p for p in await service.proposals(session, row.status) if p.id == row.id)
    await _log(session, principal, "hospital.proposal_decided", f"cap_proposal:{row.id}", accept=body.accept)
    return out


@router.get("/hospital-accounts/specialties", response_model=list[schemas.SpecialtyOut])
async def specialties(principal: Admin, session: Session) -> list[schemas.SpecialtyOut]:
    return await service.specialties(session)


@router.post("/hospital-accounts/specialties/{specialty_id}/merge", status_code=status.HTTP_204_NO_CONTENT)
async def merge_specialty(principal: Admin, session: Session, specialty_id: uuid.UUID, body: schemas.MergeIn) -> None:
    await service.merge_specialty(session, specialty_id, body.into)
    await _log(session, principal, "hospital.specialty_merged", f"cap_specialty:{specialty_id}", into=str(body.into))


# ---------------------------------------------------------------- the kinds of the portal (the permissions page)


@router.get("/features/org-kinds", response_model=schemas.KindMenuOut)
async def org_kinds(principal: Admin, session: Session) -> schemas.KindMenuOut:
    return await service.admin_kinds(session)


@router.get("/org-kinds/menu", response_model=list[schemas.KindItem])
async def menu_kinds(principal: KindListReader, session: Session) -> list[schemas.KindItem]:
    """The kinds shown as their own entry of the dashboard's main menu (the institutions page, filtered)."""
    return await service.menu_kinds(session)


@router.patch("/features/org-kinds/{kind}", response_model=schemas.KindMenuOut)
async def update_kind(principal: Admin, session: Session, kind: str, body: schemas.KindPatch) -> schemas.KindMenuOut:
    """Show or hide a kind (hidden: no new institution of it, and its pages close), rename it, change its icon or
    its place. The institutions already registered keep their accounts."""
    row = await session.get(KindSetting, kind, with_for_update=True)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "kind_not_found")
    changes = body.model_dump(exclude_unset=True)
    for key, value in changes.items():
        setattr(row, key, value or None if key.startswith("label") or key == "icon" else value)
    row.updated_by, row.updated_at = audit.actor_of(principal), service.now()
    await _log(session, principal, "org.kind_updated", f"org_kind:{kind}", **{k: str(v) for k, v in changes.items()})
    return await service.admin_kinds(session)


@router.put("/features/org-kinds/menu", response_model=schemas.KindMenuOut)
async def set_menu(principal: Admin, session: Session, body: schemas.MenuPatch) -> schemas.KindMenuOut:
    row = await service.menu_row(session)
    row.shown, row.updated_by, row.updated_at = body.shown, audit.actor_of(principal), service.now()
    await _log(session, principal, "org.kind_menu", "org_kind:menu", shown=body.shown)
    return await service.admin_kinds(session)


# ---------------------------------------------------------------- the crisis axis: «الطاقة والإيواء»


@router.get("/crisis/axes/{axis_id}/capacity", response_model=schemas.AxisCapacityOut)
async def axis_capacity(principal: AxisReader, session: Session, axis_id: uuid.UUID) -> schemas.AxisCapacityOut:
    axis = await crisis.get_axis(session, axis_id)
    codes = await crisis.codes_of(session, axis)
    manage = axis.status == "open" and crisis_domain.can_manage_axis(principal, axis.gouvernorat_code)
    return await service.axis_capacity(session, axis, codes, manage)


@router.post("/crisis/axes/{axis_id}/capacity/activate", response_model=schemas.AxisCapacityOut)
async def activate_capacity(
    principal: AxisReader, session: Session, axis_id: uuid.UUID, body: schemas.ActivationIn
) -> schemas.AxisCapacityOut:
    """The commander (or the regional room's manager on their axis) opens «طاقة المستشفيات» for the axis'
    gouvernorats: the hospitals' officials are told, the live capacity opens until the axis closes. A health
    crisis (kind «health», national) covers the 24 gouvernorats, entered twice a day."""
    axis = await crisis.get_axis(session, axis_id, lock=True)
    if axis.status != "open":
        raise crisis.conflict("axis_closed")
    if not crisis_domain.can_manage_axis(principal, axis.gouvernorat_code):
        raise crisis.forbidden()
    codes = await crisis.codes_of(session, axis)
    row = await service.activate_axis(session, principal, axis, codes, body.gouvernorats)
    await crisis.add_event(session, axis.id, principal, "capacity_activated", {"gouvernorats": row.gouvernorats})
    await _log(session, principal, "capacity.activated", f"axis:{axis.id}", gouvernorats=row.gouvernorats)
    return await service.axis_capacity(session, axis, codes, True)


@router.post("/crisis/axes/{axis_id}/capacity/stop", response_model=schemas.AxisCapacityOut)
async def stop_capacity(principal: AxisReader, session: Session, axis_id: uuid.UUID) -> schemas.AxisCapacityOut:
    axis = await crisis.get_axis(session, axis_id, lock=True)
    if not crisis_domain.can_manage_axis(principal, axis.gouvernorat_code):
        raise crisis.forbidden()
    await service.stop_axis(session, principal, axis)
    await crisis.add_event(session, axis.id, principal, "capacity_stopped", {})
    await _log(session, principal, "capacity.stopped", f"axis:{axis.id}")
    codes = await crisis.codes_of(session, axis)
    return await service.axis_capacity(session, axis, codes, axis.status == "open")


@router.post("/crisis/axes/{axis_id}/capacity/transports/{transport_id}", response_model=schemas.TransportOut)
async def decide_transport(
    principal: AxisReader,
    session: Session,
    axis_id: uuid.UUID,
    transport_id: uuid.UUID,
    body: schemas.TransportDecisionIn,
) -> schemas.TransportOut:
    """The Civil Protection answers a hospital's request (health crisis)."""
    axis = await crisis.get_axis(session, axis_id)
    if not crisis_domain.can_manage_axis(principal, axis.gouvernorat_code):
        raise crisis.forbidden()
    activation = await service.activation_of(session, axis)
    row = await session.scalar(select(Transport).where(Transport.id == transport_id).with_for_update())
    if row is None or activation is None or row.activation_id != activation.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "transport_not_found")
    row.status, row.decided_by_name, row.decided_at = body.status, audit.name_of(principal), service.now()
    [out] = await service.transports_out(session, [row])
    await _log(session, principal, "capacity.transport_decided", f"cap_transport:{row.id}", status=body.status)
    return out


# ---------------------------------------------------------------- the interactive map's layer


@router.get("/hospital-capacity/map", response_model=list[schemas.MapHospital])
async def capacity_map(
    principal: MapReader, session: Session, gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None
) -> list[schemas.MapHospital]:
    """The layer «طاقة المستشفيات»: every card, and the live status inside an activated axis."""
    if not principal.is_national and principal.gouvernorat_code is not None:
        gouvernorat = principal.gouvernorat_code
    return await service.map_layer(session, gouvernorat)


# ---------------------------------------------------------------- the crews: the transport screen


@crew_router.get("/missions/{assignment_id}/hospitals/ranked", response_model=list[schemas.CrewHospital])
async def ranked_hospitals(
    principal: Leader,
    session: Session,
    _device: Device,
    assignment_id: uuid.UUID,
    bed: Annotated[str | None, Query(pattern=r"^[a-z][a-z0-9_]{1,39}$")] = None,
) -> list[schemas.CrewHospital]:
    """The nearest hospitals with their card (always), and inside an activated crisis axis the emergency status, the
    free beds and «الأنسب» for the bed needed. The crew decides."""
    near = await crew.hospitals(session, principal, assignment_id)
    gouvernorat = await _mission_gouvernorat(session, assignment_id)
    out = await service.crew_hospitals(session, gouvernorat, near, bed)
    await session.commit()
    return out


@crew_router.post(
    "/missions/{assignment_id}/hospitals/choice", response_model=schemas.ChoiceOut, status_code=status.HTTP_201_CREATED
)
async def choose_hospital(
    principal: Leader, session: Session, _device: Device, assignment_id: uuid.UUID, body: schemas.ChoiceIn
) -> schemas.ChoiceOut:
    """The hospital chosen, kept with the ranking the crew saw (the axis' distribution of casualties reads it)."""
    await crew.hospitals(session, principal, assignment_id)  # the leader's mission, or 404
    gouvernorat = await _mission_gouvernorat(session, assignment_id)
    row = await service.record_choice(session, assignment_id, gouvernorat, body, audit.actor_of(principal))
    await session.commit()
    return schemas.ChoiceOut(feature_id=row.feature_id, rank=row.rank, in_axis=row.in_axis, chosen_at=row.chosen_at)


async def _mission_gouvernorat(session: AsyncSession, assignment_id: uuid.UUID) -> int | None:
    from app.modules.ops.models import Assignment

    return await session.scalar(
        select(Incident.gouvernorat_code)
        .join(Assignment, Assignment.incident_id == Incident.id)
        .where(Assignment.id == assignment_id)
    )
