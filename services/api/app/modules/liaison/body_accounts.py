"""The accounts of a partner body working inside the platform (crisis management, phase 3, migration 0150).

The rules Yamen set (2026-12-03): an account has a username, a password and a generated code, and works only once the
system administrator has activated it. Agreed with him:

* the body's manager sends the list of its members; the room enters it on the body's behalf (``request``);
* the system administrator alone accepts (``approve``) or refuses it, and only while the body is «inside» the
  platform. Accepting creates a staff account of the role partner_body with a temporary password, shown once to the
  administrator and changed at the first sign-in, and the authenticator-app code set up at the same sign-in;
* a body brought back to «contacted», or archived, suspends every account it has at once; nothing is deleted, and the
  administrator activates them again one by one once the body is inside again.

The database row is the authority: the body's window refuses an account that is not active or a body that is not
inside, even if the identity provider could not be reached when it was suspended.

Phase 3c (Yamen 2026-12-04, migration 0152): the system administrator names, for each body inside the platform, one
accounts manager among its active members (proposed by the body's head) with a cap on the number of accounts. The
manager then submits and keeps the list of the body's own members from its window (``members_*``), and the room no
longer enters it; the system administrator still accepts or refuses every account. The cap counts the accounts waiting
or active; a suspended or refused account does not count.
"""

import secrets
import string
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

import structlog
from fastapi import HTTPException, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import func, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import sessions, table_export
from app.core.security import Principal, Role
from app.modules.access.accounts import directory
from app.modules.access.keycloak import DirectoryError, StaffAccount, UsernameTaken, get_directory
from app.modules.audit import service as audit
from app.modules.liaison.models import Body, BodyAccount

log = structlog.get_logger()

Status = Literal["pending", "active", "suspended", "refused"]
Text = Annotated[str, StringConstraints(strip_whitespace=True)]
# A new member's first sign-in: change the temporary password, set up the authenticator app (the generated code).
FIRST_SIGN_IN = ["UPDATE_PASSWORD", "CONFIGURE_TOTP"]


class BodyAccountIn(BaseModel):
    full_name: Annotated[Text, StringConstraints(min_length=2, max_length=200)]
    username: Annotated[Text, StringConstraints(to_lower=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$")]
    email: Annotated[Text, StringConstraints(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")] | None = None
    phone: Annotated[Text, StringConstraints(pattern=r"^[0-9+ ]{3,20}$")] | None = None
    title: Annotated[Text, StringConstraints(max_length=200)] | None = None
    sub_unit: Annotated[Text, StringConstraints(max_length=200)] | None = None


class BodyAccountReasonIn(BaseModel):
    reason: Annotated[Text, StringConstraints(min_length=5, max_length=500)]


class BodyAccountPatch(BaseModel):
    """The manager keeps its members' details; the username changes only while the request waits."""

    full_name: Annotated[Text, StringConstraints(min_length=2, max_length=200)] | None = None
    username: Annotated[Text, StringConstraints(to_lower=True, pattern=r"^[A-Za-z0-9][A-Za-z0-9._-]{2,59}$")] | None = (
        None
    )
    email: Annotated[Text, StringConstraints(max_length=254, pattern=r"^[^@\s]+@[^@\s]+\.[^@\s]+$")] | None = None
    phone: Annotated[Text, StringConstraints(pattern=r"^[0-9+ ]{3,20}$")] | None = None
    title: Annotated[Text, StringConstraints(max_length=200)] | None = None
    sub_unit: Annotated[Text, StringConstraints(max_length=200)] | None = None


class ManagerIn(BaseModel):
    """The system administrator names the body's accounts manager, proposed by the body's head, with the cap."""

    account_id: uuid.UUID
    cap: Annotated[int, Field(ge=1, le=500)]
    proposed_by: Annotated[Text, StringConstraints(min_length=2, max_length=200)]


class BodyAccountOut(BaseModel):
    id: str
    body_id: str
    body_name: str
    body_mode: str
    full_name: str
    username: str
    email: str | None
    phone: str | None
    title: str | None
    sub_unit: str | None
    status: Status
    reason: str | None
    requested_by_name: str | None
    requested_at: datetime
    decided_by_name: str | None
    decided_at: datetime | None
    updated_at: datetime
    # Phase 3c (0152): the body's accounts manager, and who entered the member (the room or the manager).
    manager: bool = False
    manager_proposed_by: str | None = None
    manager_named_by_name: str | None = None
    manager_named_at: datetime | None = None
    requested_via: Literal["room", "manager"] = "room"


class MembersOut(BaseModel):
    """The list a body's accounts manager keeps, with the cap the system administrator set."""

    body_id: str
    body_name: str
    cap: int | None
    used: int
    items: list[BodyAccountOut]


class BodyAccountApprovedOut(BaseModel):
    account: BodyAccountOut
    # Shown once to the system administrator, to hand to the member; never stored nor logged.
    temporary_password: str


def _now() -> datetime:
    return datetime.now(UTC)


def _conflict(code: str) -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, code)


def out(row: BodyAccount, body: Body) -> BodyAccountOut:
    return BodyAccountOut(
        id=str(row.id),
        body_id=str(row.body_id),
        body_name=body.name,
        body_mode=body.mode,
        full_name=row.full_name,
        username=row.username,
        email=row.email,
        phone=row.phone,
        title=row.title,
        sub_unit=row.sub_unit,
        status=row.status,
        reason=row.reason,
        requested_by_name=row.requested_by_name,
        requested_at=row.requested_at,
        decided_by_name=row.decided_by_name,
        decided_at=row.decided_at,
        updated_at=row.updated_at,
        manager=row.manager,
        manager_proposed_by=row.manager_proposed_by,
        manager_named_by_name=row.manager_named_by_name,
        manager_named_at=row.manager_named_at,
        requested_via="manager" if row.requested_via == "manager" else "room",
    )


async def _body(session: AsyncSession, body_id: uuid.UUID) -> Body:
    body = await session.get(Body, body_id)
    if body is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return body


async def _row(session: AsyncSession, account_id: uuid.UUID) -> tuple[BodyAccount, Body]:
    row = await session.get(BodyAccount, account_id, with_for_update=True)
    if row is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return row, await _body(session, row.body_id)


async def _audit(session: AsyncSession, principal: Principal, row: BodyAccount, action: str, **details: object) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"liaison.body_account_{action}",
        target=f"liaison_body:{row.body_id}",
        details={"body_account_id": str(row.id), "username": row.username, **details},
        gouvernorats=[row.gouvernorat_code] if row.gouvernorat_code is not None else None,
    )


async def listing(
    session: AsyncSession, body_id: uuid.UUID | None, state: Status | None, q: str | None
) -> list[BodyAccountOut]:
    query = select(BodyAccount, Body).join(Body, Body.id == BodyAccount.body_id)
    if body_id is not None:
        query = query.where(BodyAccount.body_id == body_id)
    if state is not None:
        query = query.where(BodyAccount.status == state)
    term = (q or "").strip()
    if term:
        like = f"%{term}%"
        query = query.where(
            or_(
                BodyAccount.full_name.ilike(like),
                BodyAccount.username.ilike(like),
                BodyAccount.sub_unit.ilike(like),
                Body.name.ilike(like),
            )
        )
    rows = await session.execute(query.order_by(BodyAccount.requested_at.desc()).limit(500))
    return [out(a, b) for a, b in rows]


async def request(
    session: AsyncSession, principal: Principal, body_id: uuid.UUID, body: BodyAccountIn
) -> BodyAccountOut:
    """A member on the body's list, entered by the room; it waits for the system administrator."""
    partner = await _body(session, body_id)
    # The room that keeps the body enters its list: the central room a national body, a regional room its own.
    keeper = (
        partner.gouvernorat_code is None
        if principal.is_national
        else partner.gouvernorat_code is not None and partner.gouvernorat_code == principal.gouvernorat_code
    )
    if not keeper:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "not_owner")
    if partner.status != "active":
        raise _conflict("closed_record")
    if await _manager(session, partner.id) is not None:
        # The body's accounts manager keeps its list now (phase 3c); the room no longer enters it.
        raise _conflict("body_has_manager")
    return await _add(session, principal, partner, body, "room")


async def _manager(session: AsyncSession, body_id: uuid.UUID) -> BodyAccount | None:
    return await session.scalar(select(BodyAccount).where(BodyAccount.body_id == body_id, BodyAccount.manager))


async def used(session: AsyncSession, body_id: uuid.UUID, *, lock: bool = False) -> int:
    """The accounts that count against the cap: waiting or active."""
    if lock:
        # Two requests at once for the same body cannot both pass the cap.
        await session.get(Body, body_id, with_for_update=True)
    return int(
        await session.scalar(
            select(func.count())
            .select_from(BodyAccount)
            .where(BodyAccount.body_id == body_id, BodyAccount.status.in_(("pending", "active")))
        )
        or 0
    )


async def _room_for_one_more(session: AsyncSession, body: Body) -> None:
    if body.accounts_cap is not None and await used(session, body.id, lock=True) >= body.accounts_cap:
        raise _conflict("accounts_cap_reached")


async def _username_free(session: AsyncSession, username: str, but: uuid.UUID | None = None) -> None:
    query = select(BodyAccount.id).where(BodyAccount.username == username, BodyAccount.status != "refused")
    if but is not None:
        query = query.where(BodyAccount.id != but)
    if await session.scalar(query) is not None:
        raise _conflict("username_taken")


async def _add(
    session: AsyncSession, principal: Principal, partner: Body, body: BodyAccountIn, via: Literal["room", "manager"]
) -> BodyAccountOut:
    await _room_for_one_more(session, partner)
    await _username_free(session, body.username)
    row = BodyAccount(
        body_id=partner.id,
        gouvernorat_code=partner.gouvernorat_code,
        full_name=body.full_name,
        username=body.username,
        email=body.email,
        phone=body.phone,
        title=body.title,
        sub_unit=body.sub_unit,
        requested_by=audit.actor_of(principal),
        requested_by_name=audit.name_of(principal),
        requested_via=via,
    )
    session.add(row)
    await session.flush()
    await _audit(session, principal, row, "requested", via=via)
    await session.refresh(row)
    return out(row, partner)


def _temporary_password() -> str:
    """12 characters with a lower case letter, an upper case letter, a digit and a sign (the realm's policy)."""
    alphabet = string.ascii_letters + string.digits
    core = [secrets.choice(alphabet) for _ in range(8)]
    core += [
        secrets.choice(string.ascii_lowercase),
        secrets.choice(string.ascii_uppercase),
        secrets.choice(string.digits),
        secrets.choice("!@#%*-_"),
    ]
    secrets.SystemRandom().shuffle(core)
    return "".join(core)


def _decided(row: BodyAccount, principal: Principal) -> None:
    at = _now()
    row.decided_by_name, row.decided_at = audit.name_of(principal), at
    row.updated_by_name, row.updated_at = audit.name_of(principal), at
    row.version += 1


async def approve(session: AsyncSession, principal: Principal, account_id: uuid.UUID) -> BodyAccountApprovedOut:
    """The system administrator activates a member: a staff account of the role partner_body, a temporary password
    (shown once) and the authenticator-app code at the first sign-in."""
    row, partner = await _row(session, account_id)
    if row.status != "pending":
        raise _conflict("not_pending")
    if partner.status != "active" or partner.mode != "inside":
        raise _conflict("body_not_inside")
    names = row.full_name.split(" ", 1)
    account = StaffAccount(
        id="",
        username=row.username,
        email=row.email,
        first_name=names[0],
        last_name=names[1] if len(names) > 1 else None,
        enabled=True,
        roles={Role.PARTNER_BODY.value},
        scope_level="national" if partner.gouvernorat_code is None else "gouvernorat",
        gouvernorat_code=partner.gouvernorat_code,
    )
    password = _temporary_password()
    keycloak = directory()
    try:
        account.id = await keycloak.create_account(account, list(FIRST_SIGN_IN))
        await keycloak.set_temporary_password(account.id, password)
    except UsernameTaken as exc:
        raise _conflict("username_taken") from exc
    except DirectoryError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "identity_provider_error") from exc
    row.status, row.account_id, row.reason = "active", account.id, None
    _decided(row, principal)
    await session.flush()
    await _audit(session, principal, row, "approved")
    await session.refresh(row)
    return BodyAccountApprovedOut(account=out(row, partner), temporary_password=password)


async def refuse(session: AsyncSession, principal: Principal, account_id: uuid.UUID, reason: str) -> BodyAccountOut:
    row, partner = await _row(session, account_id)
    if row.status != "pending":
        raise _conflict("not_pending")
    row.status, row.reason = "refused", reason
    _decided(row, principal)
    await session.flush()
    await _audit(session, principal, row, "refused")
    await session.refresh(row)
    return out(row, partner)


async def _disable(row: BodyAccount, enabled: bool) -> bool:
    """The identity provider follows the row; False when it could not be reached (the row still decides)."""
    if row.account_id is None:
        return True
    keycloak = get_directory()
    if keycloak is None:
        log.warning("liaison.body_account_provider_unconfigured", body_account_id=str(row.id))
        return False
    try:
        await keycloak.set_enabled(row.account_id, enabled)
    except DirectoryError:
        log.warning("liaison.body_account_provider_unreachable", body_account_id=str(row.id), enabled=enabled)
        return False
    return True


async def _end_sessions(row: BodyAccount) -> None:
    """The tokens the member already holds stop at the next request (the session store, not the provider)."""
    if row.account_id is not None:
        await sessions.revoke(row.account_id)


async def suspend(session: AsyncSession, principal: Principal, account_id: uuid.UUID, reason: str) -> BodyAccountOut:
    """The archive of an account: suspended with its reason, its sessions ended, never deleted."""
    row, partner = await _row(session, account_id)
    if row.status != "active":
        raise _conflict("not_active")
    row.status, row.reason = "suspended", reason
    _decided(row, principal)
    synced = await _disable(row, enabled=False)
    await _end_sessions(row)
    await session.flush()
    await _audit(session, principal, row, "suspended", provider=synced)
    await session.refresh(row)
    return out(row, partner)


async def reactivate(session: AsyncSession, principal: Principal, account_id: uuid.UUID) -> BodyAccountOut:
    row, partner = await _row(session, account_id)
    if row.status != "suspended":
        raise _conflict("not_suspended")
    if partner.status != "active" or partner.mode != "inside":
        raise _conflict("body_not_inside")
    await _room_for_one_more(session, partner)
    if row.account_id is not None:
        try:
            await directory().set_enabled(row.account_id, True)
        except DirectoryError as exc:
            raise HTTPException(status.HTTP_502_BAD_GATEWAY, "identity_provider_error") from exc
    row.status, row.reason = "active", None
    _decided(row, principal)
    await session.flush()
    await _audit(session, principal, row, "reactivated")
    await session.refresh(row)
    return out(row, partner)


async def suspend_all(session: AsyncSession, principal: Principal, body: Body, reason: str) -> int:
    """Every active account of a body that goes back to «contacted» or is archived, at once."""
    rows = list(
        await session.scalars(
            select(BodyAccount).where(BodyAccount.body_id == body.id, BodyAccount.status == "active").with_for_update()
        )
    )
    for row in rows:
        row.status, row.reason = "suspended", reason
        _decided(row, principal)
        synced = await _disable(row, enabled=False)
        await _end_sessions(row)
        await _audit(session, principal, row, "suspended", provider=synced, automatic=True)
    await session.flush()
    return len(rows)


# ---------------------------------------------------------------- the body's accounts manager (phase 3c, 0152)


async def name_manager(session: AsyncSession, principal: Principal, body_id: uuid.UUID, body: ManagerIn) -> MembersOut:
    """The system administrator names the body's accounts manager (an active member, proposed by the body's head) and
    the cap; naming another one replaces the former, who stays a member."""
    partner = await session.get(Body, body_id, with_for_update=True)
    if partner is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if partner.status != "active" or partner.mode != "inside":
        raise _conflict("body_not_inside")
    row = await session.get(BodyAccount, body.account_id, with_for_update=True)
    if row is None or row.body_id != partner.id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    if row.status != "active":
        raise _conflict("not_active")
    if body.cap < await used(session, partner.id):
        raise _conflict("cap_below_used")
    former = await _manager(session, partner.id)
    at, name = _now(), audit.name_of(principal)
    if former is not None and former.id != row.id:
        former.manager = False
        former.updated_by_name, former.updated_at = name, at
        former.version += 1
        await session.flush()
        await _audit(session, principal, former, "manager_withdrawn", replaced_by=row.username)
    row.manager, row.manager_proposed_by = True, body.proposed_by
    row.manager_named_by_name, row.manager_named_at = name, at
    row.updated_by_name, row.updated_at = name, at
    row.version += 1
    partner.accounts_cap = body.cap
    partner.updated_by_name, partner.updated_at = name, at
    partner.version += 1
    await session.flush()
    await _audit(session, principal, row, "manager_named", cap=body.cap, proposed_by=body.proposed_by)
    return await members(session, partner, None)


async def withdraw_manager(session: AsyncSession, principal: Principal, body_id: uuid.UUID) -> MembersOut:
    """The body has no accounts manager any more: the room enters its list again. The member and the cap stay."""
    partner = await _body(session, body_id)
    row = await _manager(session, partner.id)
    if row is None:
        raise _conflict("no_manager")
    row.manager = False
    row.updated_by_name, row.updated_at = audit.name_of(principal), _now()
    row.version += 1
    await session.flush()
    await _audit(session, principal, row, "manager_withdrawn")
    return await members(session, partner, None)


async def members(session: AsyncSession, partner: Body, q: str | None) -> MembersOut:
    return MembersOut(
        body_id=str(partner.id),
        body_name=partner.name,
        cap=partner.accounts_cap,
        used=await used(session, partner.id),
        items=await listing(session, partner.id, None, q),
    )


def _own(row: BodyAccount, manager: BodyAccount) -> None:
    """The manager keeps its own body's members only (404 for another body's, as if it did not exist)."""
    if row.body_id != manager.body_id:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")


async def member_request(
    session: AsyncSession, principal: Principal, manager: BodyAccount, partner: Body, body: BodyAccountIn
) -> BodyAccountOut:
    """A member the body's manager submits; it waits for the system administrator, like the room's."""
    return await _add(session, principal, partner, body, "manager")


async def member_patch(
    session: AsyncSession, principal: Principal, manager: BodyAccount, account_id: uuid.UUID, body: BodyAccountPatch
) -> BodyAccountOut:
    row, partner = await _row(session, account_id)
    _own(row, manager)
    if row.status not in ("pending", "active"):
        # A refused request is closed; a suspended member waits for the system administrator.
        raise _conflict("closed_record")
    changes = body.model_dump(exclude_unset=True)
    if "username" in changes and changes["username"] != row.username:
        if row.status != "pending" or changes["username"] is None:
            raise _conflict("username_fixed")
        await _username_free(session, changes["username"], but=row.id)
    if changes.get("full_name", "") is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "full_name_required")
    for key, value in changes.items():
        setattr(row, key, value)
    row.updated_by_name, row.updated_at = audit.name_of(principal), _now()
    row.version += 1
    await session.flush()
    await _audit(session, principal, row, "edited", fields=sorted(changes))
    await session.refresh(row)
    return out(row, partner)


async def member_archive(
    session: AsyncSession, principal: Principal, manager: BodyAccount, account_id: uuid.UUID, reason: str
) -> BodyAccountOut:
    """The manager takes a member off its list: an active member is suspended (kept, its sessions ended; only the
    system administrator activates it again), a waiting request is withdrawn (kept as refused, with the reason)."""
    row, partner = await _row(session, account_id)
    _own(row, manager)
    if row.id == manager.id:
        raise _conflict("own_account")
    if row.status == "pending":
        row.status, row.reason = "refused", f"سحبه مسؤول الحسابات: {reason}"[:500]
        _decided(row, principal)
        await session.flush()
        await _audit(session, principal, row, "withdrawn")
    elif row.status == "active":
        row.status, row.reason = "suspended", reason
        _decided(row, principal)
        synced = await _disable(row, enabled=False)
        await _end_sessions(row)
        await session.flush()
        await _audit(session, principal, row, "suspended", provider=synced, by_manager=True)
    else:
        raise _conflict("closed_record")
    await session.refresh(row)
    return out(row, partner)


_STATUS_AR = {"pending": "في الانتظار", "active": "مفعّل", "suspended": "موقوف", "refused": "مرفوض"}


def book(rows: list[BodyAccountOut]) -> table_export.Book:
    head = [
        "الجهة",
        "الاسم",
        "اسم المستعمل",
        "الوحدة الفرعية",
        "الصفة",
        "الهاتف",
        "الحالة",
        "مسؤول الحسابات",
        "أدخله",
        "السبب",
        "تاريخ الطلب",
    ]
    return table_export.single(
        "حسابات الجهات الشريكة",
        head,
        [
            [
                r.body_name,
                r.full_name,
                r.username,
                r.sub_unit or "",
                r.title or "",
                r.phone or "",
                _STATUS_AR[r.status],
                "نعم" if r.manager else "",
                "مسؤول الحسابات" if r.requested_via == "manager" else "القاعة",
                r.reason or "",
                r.requested_at,
            ]
            for r in rows
        ],
    )
