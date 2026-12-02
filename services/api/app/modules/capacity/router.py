"""Hospital capacity in the portal and the app (realm ``ehimaya-public``, OS5): one account for both.

The kinds' drop-down of the sign-in window and its check (no crossing between kinds, decided here and never by the
page), the request «أمثّل مؤسسة استشفائية», and the space of a health institution: its hospitals picked from the field
survey's base, their cards, the live capacity inside an activated crisis axis, the map and the nominative list.
"""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.ratelimit import enforce
from app.modules.audit import service as audit
from app.modules.capacity import schemas, service
from app.modules.capacity.models import AccountRequest, Hospital, NominalList
from app.modules.orgs.domain import OrgKind, OrgRole
from app.modules.orgs.models import Organization
from app.modules.orgs.service import CurrentUser, PortalUser

router = APIRouter(prefix="/api/v1", tags=["hospitals"])
Session = Annotated[AsyncSession, Depends(get_session)]
REQUEST_LIMIT, REQUEST_WINDOW_S = 5, 3600


async def _log(session: AsyncSession, user: PortalUser, action: str, target: str, **details: object) -> None:
    await audit.record(session, actor=user.actor, action=action, target=target, details=details or None)
    await session.commit()


async def _in_health_space(session: AsyncSession, user: PortalUser) -> None:
    """A page of the hospitals' space outside one institution (the base, the map): a member of a health one only."""
    kinds = await service.account_kinds(session, user.user_id)
    if OrgKind.HEALTH.value not in kinds:
        await audit.record(session, actor=user.actor, action="org.kind_refused", details={"kinds": kinds})
        await session.commit()
        raise HTTPException(status.HTTP_403_FORBIDDEN, "kind_crossing")
    await service.require_kind_shown(session, OrgKind.HEALTH.value)


# ---------------------------------------------------------------- the kinds' drop-down of the sign-in window


@router.get("/public/portal-kinds", response_model=schemas.KindMenuOut, tags=["public"])
async def portal_kinds(session: Session, response: Response) -> schemas.KindMenuOut:
    """The kinds shown in the drop-down «صبغة المؤسسة», in the order and with the names the administrator set."""
    response.headers["Cache-Control"] = "public, max-age=300"
    return await service.public_menu(session)


@router.post("/orgs/kind-check", response_model=schemas.KindCheckOut)
async def kind_check(body: schemas.KindCheckIn, user: CurrentUser, session: Session) -> schemas.KindCheckOut:
    out = await service.kind_check(session, user, body.kind)
    await session.commit()
    return out


# ---------------------------------------------------------------- «أمثّل مؤسسة استشفائية»


@router.post("/hospital-accounts", response_model=schemas.AccountRequestOut, status_code=status.HTTP_201_CREATED)
async def request_account(
    body: schemas.AccountRequestIn, user: CurrentUser, session: Session
) -> schemas.AccountRequestOut:
    await enforce(f"hospital-request:{user.user_id}", REQUEST_LIMIT, REQUEST_WINDOW_S)
    row = await service.create_request(session, user, body)
    await audit.record(session, actor=user.actor, action="hospital.account_requested", target=f"cap_request:{row.id}")
    await session.commit()
    return service.request_out(row, full=True)


@router.get("/hospital-accounts/mine", response_model=schemas.AccountKindOut)
async def my_account(user: CurrentUser, session: Session) -> schemas.AccountKindOut:
    rows = list(
        await session.scalars(
            select(AccountRequest)
            .where(AccountRequest.user_id == user.user_id)
            .order_by(AccountRequest.created_at.desc())
            .limit(20)
        )
    )
    names = {
        o.id: o.name
        for o in await session.scalars(
            select(Organization).where(Organization.id.in_([r.org_id for r in rows if r.org_id]))
        )
    }
    return schemas.AccountKindOut(
        kinds=await service.account_kinds(session, user.user_id),
        requests=[service.request_out(r, names.get(r.org_id) if r.org_id else None, full=True) for r in rows],
    )


# ---------------------------------------------------------------- shared lists and the base


@router.get("/hospitals/bed-types", response_model=list[schemas.BedTypeOut])
async def bed_types(user: CurrentUser, session: Session) -> list[schemas.BedTypeOut]:
    await _in_health_space(session, user)
    return await service.bed_types(session)


@router.get("/hospitals/specialties", response_model=list[schemas.SpecialtyOut])
async def specialties(user: CurrentUser, session: Session) -> list[schemas.SpecialtyOut]:
    await _in_health_space(session, user)
    return await service.specialties(session)


@router.get("/hospitals/base", response_model=list[schemas.BasePlace])
async def base(
    user: CurrentUser,
    session: Session,
    q: Annotated[str | None, Query(max_length=80)] = None,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
) -> list[schemas.BasePlace]:
    """The hospitals of the field survey (its layer), to pick: no second copy of a hospital."""
    await _in_health_space(session, user)
    return await service.base(session, q, gouvernorat)


@router.get("/hospitals/map", response_model=list[schemas.MapHospital])
async def hospitals_map(
    user: CurrentUser, session: Session, gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None
) -> list[schemas.MapHospital]:
    """The portal's map of the hospitals (the same layer as the interactive map), coloured by the emergency status
    inside an activated axis, otherwise by the card's completeness."""
    await _in_health_space(session, user)
    return await service.map_layer(session, gouvernorat)


@router.post("/orgs/{org_id}/specialties", response_model=schemas.SpecialtyOut, status_code=status.HTTP_201_CREATED)
async def add_specialty(
    org_id: uuid.UUID, body: schemas.SpecialtyIn, user: CurrentUser, session: Session
) -> schemas.SpecialtyOut:
    await service.health_member(session, user, org_id, "card")
    row = await service.add_specialty(session, body.name, user.actor)
    await _log(session, user, "hospital.specialty_added", f"cap_specialty:{row.id}", org_id=str(org_id))
    return schemas.SpecialtyOut(id=row.id, name=row.name)


@router.post("/orgs/{org_id}/bed-types", response_model=schemas.BedTypeOut, status_code=status.HTTP_201_CREATED)
async def add_bed_type(
    org_id: uuid.UUID, body: schemas.BedTypeIn, user: CurrentUser, session: Session
) -> schemas.BedTypeOut:
    """«+ إضافة صنف سرير»: a type of bed the six base ones lack (isolation, dialysis...), shared by every hospital."""
    await service.health_member(session, user, org_id, "card")
    row = await service.add_bed_type(session, body, user.actor)
    await _log(session, user, "hospital.bed_type_added", f"cap_bed:{row.key}", org_id=str(org_id))
    return schemas.BedTypeOut(
        key=row.key, name_ar=row.name_ar, name_fr=row.name_fr, name_en=row.name_en, family=row.family, sort=row.sort
    )


# ---------------------------------------------------------------- the hospitals of an institution


@router.get("/orgs/{org_id}/hospitals", response_model=list[schemas.HospitalOut])
async def org_hospitals(org_id: uuid.UUID, user: CurrentUser, session: Session) -> list[schemas.HospitalOut]:
    await service.health_member(session, user, org_id)
    rows = list(await session.scalars(select(Hospital).where(Hospital.org_id == org_id).order_by(Hospital.created_at)))
    out = await service.hospitals_out(session, rows)
    await session.commit()
    return out


@router.post("/orgs/{org_id}/hospitals", response_model=schemas.HospitalOut, status_code=status.HTTP_201_CREATED)
async def claim(org_id: uuid.UUID, body: schemas.ClaimIn, user: CurrentUser, session: Session) -> schemas.HospitalOut:
    """Pick a hospital of the base for the institution; its location stays the survey's."""
    org, _, _ = await service.health_member(session, user, org_id, "card")
    hospital = await service.claim(session, org, body.feature_id, user)
    [out] = await service.hospitals_out(session, [hospital])
    await _log(session, user, "hospital.claimed", f"cap_hospital:{hospital.id}", feature_id=str(body.feature_id))
    return out


@router.put("/orgs/{org_id}/hospitals/{hospital_id}", response_model=schemas.HospitalOut)
async def update_card(
    org_id: uuid.UUID, hospital_id: uuid.UUID, body: schemas.CardIn, user: CurrentUser, session: Session
) -> schemas.HospitalOut:
    await service.health_member(session, user, org_id, "card")
    hospital = await service.org_hospital(session, org_id, hospital_id, lock=True)
    changed = await service.update_card(session, hospital, body, user)
    [out] = await service.hospitals_out(session, [hospital])
    await _log(session, user, "hospital.card_updated", f"cap_hospital:{hospital.id}", changed=",".join(changed))
    return out


@router.post("/orgs/{org_id}/hospitals/{hospital_id}/archive", response_model=schemas.HospitalOut)
async def archive(
    org_id: uuid.UUID, hospital_id: uuid.UUID, body: schemas.ArchiveIn, user: CurrentUser, session: Session
) -> schemas.HospitalOut:
    await service.health_member(session, user, org_id, "delete")
    hospital = await service.org_hospital(session, org_id, hospital_id, lock=True)
    await service.archive(session, hospital, body.reason, user)
    [out] = await service.hospitals_out(session, [hospital])
    await _log(session, user, "hospital.archived", f"cap_hospital:{hospital.id}")
    return out


@router.post(
    "/orgs/{org_id}/hospitals/{hospital_id}/location-report",
    response_model=schemas.ProposalOut,
    status_code=status.HTTP_201_CREATED,
)
async def report_location(
    org_id: uuid.UUID, hospital_id: uuid.UUID, body: schemas.LocationReportIn, user: CurrentUser, session: Session
) -> schemas.ProposalOut:
    """«الموقع خاطئ»: sent to the field survey; the point moves only once the administrator accepts."""
    org, _, _ = await service.health_member(session, user, org_id, "card")
    hospital = await service.org_hospital(session, org_id, hospital_id)
    row = await service.propose(
        session, org, user, kind="location", hospital=hospital, location=body.location, note=body.note
    )
    await _log(session, user, "hospital.location_reported", f"cap_proposal:{row.id}")
    return next(p for p in await service.proposals(session, "open", org.id) if p.id == row.id)


@router.post(
    "/orgs/{org_id}/hospital-proposals", response_model=schemas.ProposalOut, status_code=status.HTTP_201_CREATED
)
async def propose_new(
    org_id: uuid.UUID, body: schemas.ProposeNewIn, user: CurrentUser, session: Session
) -> schemas.ProposalOut:
    """«اقتراح مستشفى جديد»: a point sent to the field survey, not a hospital until it is captured and published."""
    org, _, _ = await service.health_member(session, user, org_id, "card")
    row = await service.propose(session, org, user, kind="new", name=body.name, location=body.location, note=body.note)
    await _log(session, user, "hospital.proposed", f"cap_proposal:{row.id}")
    return next(p for p in await service.proposals(session, "open", org.id) if p.id == row.id)


@router.get("/orgs/{org_id}/hospital-proposals", response_model=list[schemas.ProposalOut])
async def org_proposals(
    org_id: uuid.UUID,
    user: CurrentUser,
    session: Session,
    state: Annotated[str, Query(pattern="^(open|accepted|refused)$")] = "open",
) -> list[schemas.ProposalOut]:
    await service.health_member(session, user, org_id)
    return await service.proposals(session, state, org_id)


# ---------------------------------------------------------------- the live capacity


@router.get("/orgs/{org_id}/hospitals/{hospital_id}/capacity", response_model=schemas.CapacityOut)
async def get_capacity(
    org_id: uuid.UUID, hospital_id: uuid.UUID, user: CurrentUser, session: Session
) -> schemas.CapacityOut:
    await service.health_member(session, user, org_id)
    hospital = await service.org_hospital(session, org_id, hospital_id)
    return await service.capacity(session, hospital)


@router.post(
    "/orgs/{org_id}/hospitals/{hospital_id}/capacity",
    response_model=schemas.CapacityOut,
    status_code=status.HTTP_201_CREATED,
)
async def enter_capacity(
    org_id: uuid.UUID, hospital_id: uuid.UUID, body: schemas.StatusIn, user: CurrentUser, session: Session
) -> schemas.CapacityOut:
    """Opens only inside a crisis axis where «طاقة المستشفيات» is activated (409 ``capacity_closed`` otherwise)."""
    await service.health_member(session, user, org_id, "capacity")
    hospital = await service.org_hospital(session, org_id, hospital_id)
    row = await service.enter_status(session, hospital, body, user)
    await audit.record(
        session,
        actor=user.actor,
        action="hospital.capacity_entered",
        target=f"cap_hospital:{hospital.id}",
        details={"er_status": row.er_status},
        gouvernorats=[hospital.gouvernorat_code] if hospital.gouvernorat_code else None,
    )
    out = await service.capacity(session, hospital)
    await session.commit()
    return out


@router.post(
    "/orgs/{org_id}/hospitals/{hospital_id}/transport",
    response_model=schemas.TransportOut,
    status_code=status.HTTP_201_CREATED,
)
async def request_transport(
    org_id: uuid.UUID, hospital_id: uuid.UUID, body: schemas.TransportIn, user: CurrentUser, session: Session
) -> schemas.TransportOut:
    """A health crisis: the hospital asks the Civil Protection (a transfer, an oxygen escort, a disinfection)."""
    await service.health_member(session, user, org_id, "capacity")
    hospital = await service.org_hospital(session, org_id, hospital_id)
    row = await service.request_transport(session, hospital, body, user)
    [out] = await service.transports_out(session, [row])
    await _log(session, user, "hospital.transport_requested", f"cap_transport:{row.id}", kind=body.kind)
    return out


# ---------------------------------------------------------------- the nominative list (the general manager)


@router.get("/orgs/{org_id}/nominal-list", response_model=schemas.NominalListOut | None)
async def get_nominal_list(org_id: uuid.UUID, user: CurrentUser, session: Session) -> schemas.NominalListOut | None:
    _, member, _ = await service.health_member(session, user, org_id)
    row = await service.latest_list(session, org_id)
    return await service.list_out(session, row, full=member.role == OrgRole.ADMIN.value) if row else None


@router.post("/orgs/{org_id}/nominal-list", response_model=schemas.NominalListOut, status_code=status.HTTP_201_CREATED)
async def send_nominal_list(
    org_id: uuid.UUID, body: schemas.NominalListIn, user: CurrentUser, session: Session
) -> schemas.NominalListOut:
    """The general manager (the institution's administrator) sends the list of the people to activate."""
    org, member, _ = await service.health_member(session, user, org_id)
    if member.role != OrgRole.ADMIN.value:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "org_role_required")
    row: NominalList = await service.record_list(
        session, org, body, source="portal", actor=user.actor, name=user.display_name
    )
    out = await service.list_out(session, row, full=True)
    await _log(session, user, "hospital.nominal_list_sent", f"org:{org.id}", entries=len(body.entries))
    return out
