"""One queue of the account requests (self-audit on duplication, item 8, Yamen 2026-12-05).

Five flows ask for an account and wait for a decision, each on its own screen: the doctors (``identity.doctor``), the
volunteers (``identity.volunteer``), the health institutions' accounts (``cap.account_request``), the members of a
partner body (``liaison.body_account``) and the institutions registered on the portal (``org.organization`` waiting for
review; the members an institution invites are accepted by the institution itself, not by the platform).

The queue reads them together, sorted by type, and answers one question for the system administrator: which accounts
wait for a decision, since when, and where is it taken? Each flow keeps its own table, checks and decision (who may
decide, the reason, the account created in the identity provider); the queue only reads, and each row opens the
screen of its flow.
"""

import uuid
from datetime import datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.capacity.models import AccountRequest
from app.modules.doctors.models import Doctor
from app.modules.identity.models import Profile
from app.modules.liaison.models import Body, BodyAccount
from app.modules.orgs.models import Organization
from app.modules.volunteers.models import Volunteer

Kind = Literal["doctor", "volunteer", "hospital", "body_member", "institution"]
KINDS: tuple[Kind, ...] = ("doctor", "volunteer", "hospital", "body_member", "institution")
LIMIT = 500

#: A section of the system administrator's mother board (system 19).
router = APIRouter(prefix="/api/v1/staff/admin-board", tags=["accounts"])
Session = Annotated[AsyncSession, Depends(get_session)]


async def _administrator(principal: Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]) -> Principal:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    return principal


Admin = Annotated[Principal, Depends(_administrator)]


class AccountRequestEntry(BaseModel):
    kind: Kind
    id: uuid.UUID
    name: str
    #: What the request is for: the doctor's workplace, the body, the institution...
    detail: str | None
    gouvernorat_code: int | None
    submitted_at: datetime
    #: The screen where the decision is taken (a dashboard path).
    link: str


class AccountRequestCount(BaseModel):
    kind: Kind
    count: int


class AccountRequestQueue(BaseModel):
    items: list[AccountRequestEntry]
    counts: list[AccountRequestCount]


async def _names(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    if not ids:
        return {}
    rows = await session.execute(
        select(Profile.user_id, Profile.first_name, Profile.last_name).where(Profile.user_id.in_(ids))
    )
    return {r[0]: " ".join(p for p in (r[1], r[2]) if p) for r in rows.all()}


async def entries(session: AsyncSession, kind: Kind | None = None, q: str | None = None) -> list[AccountRequestEntry]:
    """The requests waiting for a decision, each read under its own row-level security."""
    wanted = (kind,) if kind else KINDS
    out: list[AccountRequestEntry] = []
    if "doctor" in wanted:
        doctors = list(await session.scalars(select(Doctor).where(Doctor.status == "pending").limit(LIMIT)))
        names = await _names(session, {d.user_id for d in doctors})
        out += [
            AccountRequestEntry(
                kind="doctor",
                id=d.user_id,
                name=names.get(d.user_id) or "—",
                detail=d.workplace,
                gouvernorat_code=d.gouvernorat_code,
                submitted_at=d.submitted_at,
                link=f"/doctors/{d.user_id}",
            )
            for d in doctors
        ]
    if "volunteer" in wanted:
        volunteers = list(await session.scalars(select(Volunteer).where(Volunteer.status == "pending").limit(LIMIT)))
        names = await _names(session, {v.user_id for v in volunteers})
        out += [
            AccountRequestEntry(
                kind="volunteer",
                id=v.user_id,
                name=names.get(v.user_id) or "—",
                detail=", ".join(v.skills) or None,
                gouvernorat_code=v.gouvernorat_code,
                submitted_at=v.submitted_at,
                link=f"/volunteers/{v.user_id}",
            )
            for v in volunteers
        ]
    if "hospital" in wanted:
        rows = (
            await session.execute(
                select(AccountRequest, Organization.gouvernorat_code, Organization.name)
                .outerjoin(Organization, Organization.id == AccountRequest.org_id)
                .where(AccountRequest.status == "pending")
                .limit(LIMIT)
            )
        ).all()
        out += [
            AccountRequestEntry(
                kind="hospital",
                id=r.id,
                name=r.full_name,
                detail=" · ".join(x for x in (r.title, r.org_name or org) if x) or None,
                gouvernorat_code=code,
                submitted_at=r.created_at,
                link=f"/orgs/kind/{r.kind}?tab=accounts",
            )
            for r, code, org in rows
        ]
    if "body_member" in wanted:
        members = (
            await session.execute(
                select(BodyAccount, Body.name)
                .join(Body, Body.id == BodyAccount.body_id)
                .where(BodyAccount.status == "pending")
                .limit(LIMIT)
            )
        ).all()
        out += [
            AccountRequestEntry(
                kind="body_member",
                id=a.id,
                name=a.full_name,
                detail=body_name,
                gouvernorat_code=a.gouvernorat_code,
                submitted_at=a.requested_at,
                link="/liaison",
            )
            for a, body_name in members
        ]
    if "institution" in wanted:
        orgs = list(
            await session.scalars(select(Organization).where(Organization.status == "pending_review").limit(LIMIT))
        )
        out += [
            AccountRequestEntry(
                kind="institution",
                id=o.id,
                name=o.name,
                detail=o.identifier,
                gouvernorat_code=o.gouvernorat_code,
                submitted_at=o.created_at,
                link=f"/orgs/{o.id}",
            )
            for o in orgs
        ]
    term = (q or "").strip().lower()
    if term:
        out = [e for e in out if term in e.name.lower() or term in (e.detail or "").lower()]
    out.sort(key=lambda e: (KINDS.index(e.kind), e.submitted_at))
    return out


def _counts(rows: list[AccountRequestEntry]) -> list[AccountRequestCount]:
    return [AccountRequestCount(kind=k, count=sum(1 for e in rows if e.kind == k)) for k in KINDS]


_KIND_AR = {
    "doctor": "طبيب",
    "volunteer": "متطوع",
    "hospital": "حساب مؤسسة صحية",
    "body_member": "عضو جهة شريكة",
    "institution": "تسجيل مؤسسة",
}


def book(rows: list[AccountRequestEntry]) -> table_export.Book:
    head = ["النوع", "الاسم", "موضوع الطلب", "الولاية", "تاريخ الطلب"]
    return table_export.single(
        "طلبات الحسابات",
        head,
        [[_KIND_AR[r.kind], r.name, r.detail or "", r.gouvernorat_code or "", r.submitted_at] for r in rows],
    )


@router.get("/account-requests", response_model=AccountRequestQueue)
async def account_requests(
    principal: Admin,
    session: Session,
    kind: Kind | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> AccountRequestQueue:
    rows = await entries(session, kind, q)
    every = rows if kind is None and not q else await entries(session)
    return AccountRequestQueue(items=rows, counts=_counts(every))


@router.get("/account-requests/export")
async def account_requests_export(
    principal: Admin,
    session: Session,
    format: table_export.Format = "xlsx",
    kind: Kind | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    return table_export.respond(book(await entries(session, kind, q)), format, "account-requests")
