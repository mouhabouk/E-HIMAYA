"""The auditor's window, AU1 (Yamen 2026-11-17: «نافذة للمدقق يمنحها مدير النظام لمتابعة جميع عمليات الحذف والتحيين
وجميع الحسابات والصلاحيات والفرق الجاهزة والموارد المتاحة»; additions/38-auditor, docs/phase-au/design-au.md).

Read-only. Nothing here is a new log: every tab reads what the platform already keeps.

* deletions, updates and additions: the change journal (``audit.change``, the same rows as the administrator's
  «سجل التغييرات»), with the same masks (personal values never stored, public-realm accounts by a pseudonym);
* accounts: the staff directory (no e-mail, no phone) and the account administration log (``access.account_admin_log``);
* permissions: the administrator's rules (``access.feature_rule``), granted, hidden, stopped, revoked;
* ready teams and available resources: the open shifts and the resources of the units, as the rooms see them;
* the action log: the hash-chained audit log, redacted as in the scoped view of phase 9.

The auditor writes only one thing: notes and recommendations to one or several accounts (the head of an operations
room, a committee...). Each recipient reads them in «المراسلات», and the first opening is recorded with its date and
time, so the auditor sees who opened each one and who has not.

The window is dormant (``catalogue.py``): nobody holds it until the system administrator grants it, to an account, a
group or a role (the role «auditor» first), tab by tab, for one gouvernorat or all, until a date. A regional auditor
reads their gouvernorat only. Every read and export is written to the audit log under the auditor's name.
"""

import csv
import io
import uuid
from datetime import UTC, datetime, timedelta, timezone
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Path, Query, Response, status
from pydantic import BaseModel, Field
from sqlalchemy import Select, func, or_, select, text, true
from sqlalchemy.dialects.postgresql import distinct_on
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system, get_session
from app.core.security import REALM_ROLES, Principal, Realm, Role, require_roles
from app.modules.access.accounts import ALL_STAFF_ROLES, directory
from app.modules.access.keycloak import DirectoryError, StaffAccount
from app.modules.access.models import AccountAdminLog
from app.modules.audit import journal
from app.modules.audit import service as audit
from app.modules.audit.models import AuditLog, Change
from app.modules.audit.router import ScopedPage, redact
from app.modules.auditor.models import AuditorNote, AuditorNoteRecipient
from app.modules.features import registry
from app.modules.features.ideas import IDEA_PREFIX
from app.modules.features.models import FeatureRule
from app.modules.geo.models import Gouvernorat
from app.modules.ops.models import Resource, Shift, Unit

router = APIRouter(prefix="/api/v1/staff/auditor", tags=["staff", "auditor"])
inbox_router = APIRouter(prefix="/api/v1/staff/auditor-notes", tags=["staff", "auditor"])

Session = Annotated[AsyncSession, Depends(get_session)]
Auditor = Annotated[Principal, Depends(require_roles(Role.AUDITOR))]
# Every staff member reads the notes sent to them (in «المراسلات»).
Recipient = Annotated[Principal, Depends(require_roles(*sorted(REALM_ROLES[Realm.STAFF])))]

PAGE_MAX = 200
# The «needs attention» thresholds (fixed for now; the administrator's settings may take them later).
BULK_DELETES = 20
BULK_MINUTES = 10
NIGHT = (22, 6)
# Tunisia keeps UTC+1 all year: «at night» is read on its clock.
TUNIS = timezone(timedelta(hours=1))


def _scope(principal: Principal) -> int | None:
    """The gouvernorat the auditor reads (None: national)."""
    return principal.gouvernorat_code


async def _read(session: AsyncSession, principal: Principal, what: str, **details: Any) -> None:
    code = _scope(principal)
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"auditor.{what}",
        details={"actor_name": audit.name_of(principal), **details},
        gouvernorats=[code] if code is not None else None,
    )


# ---------------------------------------------------------------- the change journal


def _changes_query(
    principal: Principal,
    *,
    op: journal.Op | None,
    schema: str | None,
    table: str | None,
    actor_kind: journal.ActorKind | None,
    request_id: str | None,
    row: str | None,
    from_: datetime | None,
    to: datetime | None,
    cursor: str | None,
    limit: int,
) -> Select[Change]:
    query = journal._filtered(
        select(Change).order_by(Change.id.desc()).limit(limit),
        schema=schema,
        table=table,
        op=op,
        from_=from_,
        to=to,
        cursor=journal._cursor(cursor),
    )
    code = _scope(principal)
    if code is not None:
        query = query.where(Change.gouvernorat_code == code)
    if actor_kind == "staff":
        query = query.where(Change.actor.like(Realm.STAFF.value + ":%"))
    elif actor_kind == "public":
        query = query.where(Change.actor.like(Realm.PUBLIC.value + ":%"))
    elif actor_kind == "system":
        query = query.where(Change.actor == audit.SYSTEM_ACTOR)
    elif actor_kind == "database":
        query = query.where(Change.actor.like("db:%"))
    if request_id:
        query = query.where(Change.request_id == request_id)
    if row:
        query = query.where(
            text("EXISTS (SELECT 1 FROM jsonb_each_text(audit.change.row_key) AS k WHERE k.value = :row)").bindparams(
                row=row
            )
        )
    return query


Name = journal.Name


@router.get("/changes", response_model=journal.ChangePage)
async def changes(
    principal: Auditor,
    session: Session,
    op: journal.Op | None = None,
    schema: Name = None,
    table: Name = None,
    actor_kind: journal.ActorKind | None = None,
    request_id: Annotated[str | None, Query(max_length=64)] = None,
    row: Annotated[str | None, Query(max_length=100)] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
    cursor: str | None = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = 50,
) -> journal.ChangePage:
    query = _changes_query(
        principal,
        op=op,
        schema=schema,
        table=table,
        actor_kind=actor_kind,
        request_id=request_id,
        row=row,
        from_=from_,
        to=to,
        cursor=cursor,
        limit=limit,
    )
    # The journal is national-only for the row-level security; the scope of a regional auditor is applied above.
    async with as_system(session):
        rows = list(await session.scalars(query))
    await _read(session, principal, "changes", op=op, schema=schema, table=table, count=len(rows))
    await session.commit()
    return journal.ChangePage(
        items=[journal.admin_view(r) for r in rows], next_cursor=str(rows[-1].id) if len(rows) == limit else None
    )


@router.get("/export")
async def export(
    principal: Auditor,
    session: Session,
    op: journal.Op | None = None,
    schema: Name = None,
    table: Name = None,
    actor_kind: journal.ActorKind | None = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
) -> Response:
    """The changes of the filter as a CSV file (opened by Excel), at most 5 000 rows, the newest first."""
    query = _changes_query(
        principal,
        op=op,
        schema=schema,
        table=table,
        actor_kind=actor_kind,
        request_id=None,
        row=None,
        from_=from_,
        to=to,
        cursor=None,
        limit=5000,
    )
    async with as_system(session):
        rows = [journal.admin_view(r) for r in await session.scalars(query)]
    out = io.StringIO()
    out.write("﻿")
    w = csv.writer(out)
    w.writerow(["id", "at", "op", "table", "row", "columns", "actor_kind", "actor", "actor_name", "request_id"])
    for c in rows:
        w.writerow(
            [
                c.id,
                c.at.isoformat(),
                c.op,
                f"{c.schema_name}.{c.table_name}",
                " ".join(f"{k}={v}" for k, v in c.row_key.items()),
                " ".join(c.columns),
                c.actor_kind,
                c.actor,
                c.actor_name or "",
                c.request_id or "",
            ]
        )
    await _read(session, principal, "export", op=op, schema=schema, table=table, count=len(rows))
    await session.commit()
    stamp = datetime.now(UTC).strftime("%Y%m%d-%H%M")
    return Response(
        out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": f'attachment; filename="auditor-changes-{stamp}.csv"'},
    )


# ---------------------------------------------------------------- summary


class Count(BaseModel):
    key: str
    count: int


class Signal(BaseModel):
    # bulk_delete | night_grant | account_reenabled | no_ready_team
    kind: str
    at: datetime | None
    title: str
    detail: str
    # Where the auditor follows it (a filter of a tab).
    tab: str
    params: dict[str, str] = Field(default_factory=dict)


class RecentDelete(BaseModel):
    id: int
    at: datetime
    table: str
    row_key: dict[str, Any]
    actor: str
    actor_name: str | None


class Summary(BaseModel):
    hours: int
    changes: int
    by_op: list[Count]
    by_schema: list[Count]
    deletes: list[RecentDelete]
    accounts_changed: int
    permissions_changed: int
    teams_on_duty: int
    teams_ready: int
    resources_available: int
    resources_total: int
    signals: list[Signal]


def _since(hours: int) -> datetime:
    return datetime.now(UTC) - timedelta(hours=hours)


@router.get("/summary", response_model=Summary)
async def summary(principal: Auditor, session: Session, hours: Annotated[int, Query(ge=1, le=24 * 31)] = 24) -> Summary:
    code = _scope(principal)
    since = _since(hours)
    week = _since(24 * 7)
    window = [Change.at >= since] + ([Change.gouvernorat_code == code] if code is not None else [])

    async def counts(column: Any) -> list[Count]:
        rows = await session.execute(
            select(column, func.count()).where(*window).group_by(column).order_by(func.count().desc()).limit(12)
        )
        return [Count(key=str(k), count=int(c)) for k, c in rows]

    signals: list[Signal] = []
    async with as_system(session):
        by_op = await counts(Change.op)
        by_schema = await counts(Change.schema_name)
        deletes = [
            journal.admin_view(r)
            for r in await session.scalars(
                select(Change).where(*window, Change.op == "D").order_by(Change.id.desc()).limit(6)
            )
        ]
        # Many deletions by one account within a few minutes.
        minute = func.date_trunc("hour", Change.at)
        bulk = await session.execute(
            select(
                Change.actor, func.max(Change.actor_name), Change.table_name, minute, func.count(), func.max(Change.at)
            )
            .where(*window, Change.op == "D")
            .group_by(Change.actor, Change.table_name, minute)
            .having(func.count() >= BULK_DELETES)
            .having(func.max(Change.at) - func.min(Change.at) <= timedelta(minutes=BULK_MINUTES))
            .order_by(func.max(Change.at).desc())
            .limit(5)
        )
        for actor, name, table, _, n, at in bulk:
            kind = journal.actor_kind(actor)
            who = name if kind == "staff" and name else journal.pseudonym(actor) if kind == "public" else actor
            signals.append(
                Signal(
                    kind="bulk_delete",
                    at=at,
                    title=f"{n} × {table}",
                    detail=str(who),
                    tab="changes",
                    params={"op": "D", "table": table},
                )
            )
        rules = list(
            await session.scalars(
                select(FeatureRule).where(or_(FeatureRule.created_at >= week, FeatureRule.revoked_at >= week))
            )
        )
        accounts_changed = await session.scalar(
            select(func.count())
            .select_from(AccountAdminLog)
            .where(
                AccountAdminLog.at >= week,
                *([AccountAdminLog.gouvernorat_code == code] if code is not None else []),
            )
        )
        reenabled = list(
            await session.scalars(
                select(AccountAdminLog)
                .where(
                    AccountAdminLog.at >= week,
                    AccountAdminLog.details["enabled"].astext == "true",
                    *([AccountAdminLog.gouvernorat_code == code] if code is not None else []),
                )
                .order_by(AccountAdminLog.at.desc())
                .limit(5)
            )
        )
    if code is not None:
        rules = [r for r in rules if r.gouvernorat_code in (None, code)]
    for r in rules:
        local = r.created_at.astimezone(TUNIS)
        if r.effect == "grant" and (local.hour >= NIGHT[0] or local.hour < NIGHT[1]):
            signals.append(
                Signal(
                    kind="night_grant",
                    at=r.created_at,
                    title=_feature_name(r.feature_key),
                    detail=f"{r.target_name or r.target} · {r.created_by_name or ''}".strip(" ·"),
                    tab="permissions",
                )
            )
    for log in reenabled:
        signals.append(
            Signal(
                kind="account_reenabled",
                at=log.at,
                title=log.username or log.account_id,
                detail=log.actor_name or "",
                tab="accounts",
                params={"account": log.account_id},
            )
        )
    ready = await _readiness(session, principal)
    for g in ready.gouvernorats:
        if g.teams_on_duty == 0 and g.resources_total > 0:
            signals.append(Signal(kind="no_ready_team", at=None, title=g.name, detail="0", tab="readiness", params={}))
    await _read(session, principal, "summary", hours=hours)
    await session.commit()
    return Summary(
        hours=hours,
        changes=sum(c.count for c in by_op),
        by_op=by_op,
        by_schema=by_schema,
        deletes=[
            RecentDelete(
                id=d.id,
                at=d.at,
                table=f"{d.schema_name}.{d.table_name}",
                row_key=d.row_key,
                actor=d.actor,
                actor_name=d.actor_name,
            )
            for d in deletes
        ],
        accounts_changed=int(accounts_changed or 0),
        permissions_changed=len(rules),
        teams_on_duty=sum(g.teams_on_duty for g in ready.gouvernorats),
        teams_ready=sum(g.teams_ready for g in ready.gouvernorats),
        resources_available=sum(g.resources_available for g in ready.gouvernorats),
        resources_total=sum(g.resources_total for g in ready.gouvernorats),
        signals=sorted(signals, key=lambda s: s.at or datetime.now(UTC), reverse=True)[:12],
    )


def _feature_name(key: str) -> str:
    feature = registry.get().features.get(key)
    return feature.names[0] if feature else key


# ---------------------------------------------------------------- accounts


class AccountRow(BaseModel):
    id: str
    username: str
    name: str
    enabled: bool
    roles: list[str]
    scope_level: Literal["national", "gouvernorat"] | None
    gouvernorat_code: int | None
    mfa_configured: bool
    last_change_at: datetime | None
    last_change: str | None


class AccountPage(BaseModel):
    items: list[AccountRow]
    next_cursor: str | None


ACCOUNT_PAGE = 50


def _name(a: StaffAccount) -> str:
    return " ".join(p for p in (a.first_name, a.last_name) if p) or a.username


@router.get("/accounts", response_model=AccountPage)
async def accounts(
    principal: Auditor,
    session: Session,
    gouvernorat: Annotated[int | None, Query(ge=1, le=99)] = None,
    role: Role | None = None,
    enabled: bool | None = None,
    q: Annotated[str | None, Query(max_length=100)] = None,
    cursor: Annotated[str | None, Query(pattern=r"^\d{1,6}$")] = None,
) -> AccountPage:
    """The staff accounts (no e-mail, no phone): roles, state, and the last change made to each by an administrator."""
    code = _scope(principal)
    if code is not None:
        if gouvernorat not in (None, code):
            raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
        gouvernorat = code
    first = int(cursor or 0)
    try:
        found = await directory().list_accounts(
            gouvernorat_code=gouvernorat, q=q, first=first, max_results=ACCOUNT_PAGE
        )
    except DirectoryError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "identity_provider_error") from exc
    staff = {r.value for r in ALL_STAFF_ROLES}
    kept = [
        a
        for a in found
        if (gouvernorat is None or a.gouvernorat_code == gouvernorat)
        and (role is None or role.value in a.roles)
        and (enabled is None or a.enabled == enabled)
        and (q is None or q.lower() in f"{a.username} {a.first_name or ''} {a.last_name or ''}".lower())
    ]
    last: dict[str, AccountAdminLog] = {}
    if kept:
        async with as_system(session):
            for log in await session.scalars(
                select(AccountAdminLog)
                .where(AccountAdminLog.account_id.in_([a.id for a in kept]))
                .order_by(AccountAdminLog.account_id, AccountAdminLog.at.desc())
                .ext(distinct_on(AccountAdminLog.account_id))
            ):
                last[log.account_id] = log
    items = [
        AccountRow(
            id=a.id,
            username=a.username,
            name=_name(a),
            enabled=a.enabled,
            roles=sorted(r for r in a.roles if r in staff),
            scope_level="national" if a.scope_level == "national" else "gouvernorat" if a.scope_level else None,
            gouvernorat_code=a.gouvernorat_code,
            mfa_configured=a.mfa_configured,
            last_change_at=last[a.id].at if a.id in last else None,
            last_change=last[a.id].action if a.id in last else None,
        )
        for a in kept
    ]
    await _read(session, principal, "accounts", gouvernorat=gouvernorat, count=len(items))
    await session.commit()
    return AccountPage(items=items, next_cursor=str(first + ACCOUNT_PAGE) if len(found) == ACCOUNT_PAGE else None)


class AccountEvent(BaseModel):
    at: datetime
    # account.create | account.update | account.reset | account.sign_out | permission.grant | permission.hide ...
    action: str
    details: dict[str, Any]
    by: str | None


class AccountHistory(BaseModel):
    account: AccountRow
    events: list[AccountEvent]
    # The permission rules naming this account today.
    rules: list["RuleRow"]


@router.get("/accounts/{account_id}/history", response_model=AccountHistory)
async def account_history(
    principal: Auditor, session: Session, account_id: Annotated[str, Path(max_length=64)]
) -> AccountHistory:
    try:
        account = await directory().get_account(account_id)
    except DirectoryError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "identity_provider_error") from exc
    code = _scope(principal)
    if account is None or (code is not None and account.gouvernorat_code != code):
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    async with as_system(session):
        logs = list(
            await session.scalars(
                select(AccountAdminLog)
                .where(AccountAdminLog.account_id == account_id)
                .order_by(AccountAdminLog.at.desc())
                .limit(100)
            )
        )
        rules = list(
            await session.scalars(
                select(FeatureRule)
                .where(FeatureRule.target_kind == "user", FeatureRule.target == account_id)
                .order_by(FeatureRule.created_at.desc())
                .limit(100)
            )
        )
    events = [
        AccountEvent(
            at=log.at,
            action=log.action,
            details={k: v for k, v in (log.details or {}).items() if k in _ACCOUNT_DETAILS},
            by=log.actor_name,
        )
        for log in logs
    ]
    for r in rules:
        events.append(
            AccountEvent(
                at=r.created_at,
                action=f"permission.{r.effect}",
                details={"feature": r.feature_key},
                by=r.created_by_name,
            )
        )
        if r.revoked_at is not None:
            events.append(
                AccountEvent(
                    at=r.revoked_at,
                    action="permission.revoke",
                    details={"feature": r.feature_key},
                    by=r.revoked_by_name,
                )
            )
    events.sort(key=lambda e: e.at, reverse=True)
    staff = {r.value for r in ALL_STAFF_ROLES}
    await _read(session, principal, "account", account_id=account_id)
    await session.commit()
    return AccountHistory(
        account=AccountRow(
            id=account.id,
            username=account.username,
            name=_name(account),
            enabled=account.enabled,
            roles=sorted(r for r in account.roles if r in staff),
            scope_level="national"
            if account.scope_level == "national"
            else "gouvernorat"
            if account.scope_level
            else None,
            gouvernorat_code=account.gouvernorat_code,
            mfa_configured=account.mfa_configured,
            last_change_at=logs[0].at if logs else None,
            last_change=logs[0].action if logs else None,
        ),
        events=events,
        rules=[_rule_row(r) for r in rules if r.revoked_at is None],
    )


# What an account change says (never a password, a code or an e-mail).
_ACCOUNT_DETAILS = frozenset({"enabled", "added", "removed", "roles", "scope_level"})


# ---------------------------------------------------------------- permissions


class RuleRow(BaseModel):
    id: uuid.UUID
    feature_key: str
    feature: str
    kind: str
    effect: str
    target_kind: str
    target: str
    target_name: str | None
    gouvernorat_code: int | None
    reason: str
    starts_at: datetime | None
    ends_at: datetime | None
    created_at: datetime
    created_by_name: str | None
    revoked_at: datetime | None
    revoked_by_name: str | None
    # in_force | ended | revoked | planned
    state: str


class PermissionsOut(BaseModel):
    days: int
    rules: list[RuleRow]
    # The axes stopped for everyone today.
    stopped: list[RuleRow]


def _rule_row(r: FeatureRule) -> RuleRow:
    now = datetime.now(UTC)
    feature = registry.get().features.get(r.feature_key)
    state = (
        "revoked"
        if r.revoked_at is not None
        else "ended"
        if r.ends_at is not None and r.ends_at <= now
        else "planned"
        if r.starts_at is not None and r.starts_at > now
        else "in_force"
    )
    return RuleRow(
        id=r.id,
        feature_key=r.feature_key,
        feature=feature.names[0] if feature else r.feature_key,
        kind=feature.kind if feature else "page",
        effect=r.effect,
        target_kind=r.target_kind,
        target=r.target,
        target_name=r.target_name,
        gouvernorat_code=r.gouvernorat_code,
        reason=r.reason,
        starts_at=r.starts_at,
        ends_at=r.ends_at,
        created_at=r.created_at,
        created_by_name=r.created_by_name,
        revoked_at=r.revoked_at,
        revoked_by_name=r.revoked_by_name,
        state=state,
    )


@router.get("/permissions", response_model=PermissionsOut)
async def permissions(
    principal: Auditor,
    session: Session,
    days: Annotated[int, Query(ge=1, le=366)] = 30,
    effect: Literal["grant", "hide", "suspend"] | None = None,
) -> PermissionsOut:
    """Every rule of the permissions page made or revoked in the period, and the axes stopped for everyone."""
    since = _since(24 * days)
    async with as_system(session):
        query = select(FeatureRule).where(or_(FeatureRule.created_at >= since, FeatureRule.revoked_at >= since))
        if effect:
            query = query.where(FeatureRule.effect == effect)
        rules = list(await session.scalars(query.order_by(FeatureRule.created_at.desc()).limit(500)))
        stopped = list(
            await session.scalars(
                select(FeatureRule).where(
                    FeatureRule.target_kind == "everyone",
                    FeatureRule.gouvernorat_code.is_(None),
                    FeatureRule.effect.in_(("hide", "suspend")),
                    FeatureRule.revoked_at.is_(None),
                    or_(FeatureRule.ends_at.is_(None), FeatureRule.ends_at > func.now()),
                    FeatureRule.feature_key.like(IDEA_PREFIX + "%"),
                )
            )
        )
    code = _scope(principal)
    if code is not None:
        rules = [r for r in rules if r.gouvernorat_code in (None, code)]
    await _read(session, principal, "permissions", days=days, count=len(rules))
    await session.commit()
    return PermissionsOut(days=days, rules=[_rule_row(r) for r in rules], stopped=[_rule_row(r) for r in stopped])


# ---------------------------------------------------------------- ready teams and available resources


class GouvernoratReadiness(BaseModel):
    code: int
    name: str
    teams_on_duty: int
    # A team on duty whose vehicle is available (not on a mission, not out of service).
    teams_ready: int
    teams_engaged: int
    resources_total: int
    resources_available: int
    resources_assigned: int
    resources_out_of_service: int


class KindReadiness(BaseModel):
    kind: str
    available: int
    assigned: int
    out_of_service: int


class ReadinessChange(BaseModel):
    id: int
    at: datetime
    label: str | None
    old: str | None
    new: str | None
    actor_name: str | None
    actor_kind: str


class Readiness(BaseModel):
    gouvernorats: list[GouvernoratReadiness]
    kinds: list[KindReadiness]
    changes: list[ReadinessChange]


async def _readiness(session: AsyncSession, principal: Principal) -> Readiness:
    code = _scope(principal)
    async with as_system(session):
        gov_query = select(Gouvernorat.code, Gouvernorat.name_ar).order_by(Gouvernorat.code)
        if code is not None:
            gov_query = gov_query.where(Gouvernorat.code == code)
        names = dict((await session.execute(gov_query)).all())
        res = (
            await session.execute(
                select(Unit.gouvernorat_code, Resource.kind, Resource.status, func.count())
                .join(Unit, Unit.id == Resource.unit_id)
                .where(Unit.gouvernorat_code.in_(list(names)))
                .group_by(Unit.gouvernorat_code, Resource.kind, Resource.status)
            )
        ).all()
        shifts = (
            await session.execute(
                select(Shift.gouvernorat_code, Resource.status, func.count())
                .join(Resource, Resource.id == Shift.resource_id)
                .where(Shift.ended_at.is_(None), Shift.gouvernorat_code.in_(list(names)))
                .group_by(Shift.gouvernorat_code, Resource.status)
            )
        ).all()
        today = datetime.now(UTC) - timedelta(hours=24)
        changed = list(
            await session.scalars(
                select(Change)
                .where(
                    Change.schema_name == "ops",
                    Change.table_name == "resource",
                    Change.op == "U",
                    Change.columns.contains(["status"]),
                    Change.at >= today,
                    *([Change.gouvernorat_code == code] if code is not None else []),
                )
                .order_by(Change.id.desc())
                .limit(20)
            )
        )
    gov: dict[int, GouvernoratReadiness] = {
        c: GouvernoratReadiness(
            code=c,
            name=n,
            teams_on_duty=0,
            teams_ready=0,
            teams_engaged=0,
            resources_total=0,
            resources_available=0,
            resources_assigned=0,
            resources_out_of_service=0,
        )
        for c, n in names.items()
    }
    kinds: dict[str, KindReadiness] = {}
    for g, kind, state, n in res:
        row = gov[g]
        row.resources_total += n
        if state == "available":
            row.resources_available += n
        elif state == "assigned":
            row.resources_assigned += n
        else:
            row.resources_out_of_service += n
        k = kinds.setdefault(kind, KindReadiness(kind=kind, available=0, assigned=0, out_of_service=0))
        field = state if state in ("available", "assigned") else "out_of_service"
        setattr(k, field, getattr(k, field) + n)
    for g, state, n in shifts:
        row = gov[g]
        row.teams_on_duty += n
        if state == "available":
            row.teams_ready += n
        elif state == "assigned":
            row.teams_engaged += n
    return Readiness(
        gouvernorats=[g for g in gov.values() if g.resources_total or g.teams_on_duty or code is not None],
        kinds=sorted(kinds.values(), key=lambda k: k.kind),
        changes=[
            ReadinessChange(
                id=c.id,
                at=c.at,
                label=str((c.new_values or {}).get("label") or (c.old_values or {}).get("label") or "") or None,
                old=str((c.old_values or {}).get("status")) if c.old_values else None,
                new=str((c.new_values or {}).get("status")) if c.new_values else None,
                actor_name=c.actor_name if journal.actor_kind(c.actor) == "staff" else None,
                actor_kind=journal.actor_kind(c.actor),
            )
            for c in changed
        ],
    )


@router.get("/readiness", response_model=Readiness)
async def readiness(principal: Auditor, session: Session) -> Readiness:
    out = await _readiness(session, principal)
    await _read(session, principal, "readiness")
    await session.commit()
    return out


# ---------------------------------------------------------------- the action log


@router.get("/log", response_model=ScopedPage)
async def action_log(
    principal: Auditor,
    session: Session,
    action: Annotated[str | None, Query(max_length=100)] = None,
    from_: Annotated[datetime | None, Query(alias="from")] = None,
    to: datetime | None = None,
    cursor: Annotated[str | None, Query(pattern=r"^\d{1,18}$")] = None,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = 50,
) -> ScopedPage:
    """The audit log, redacted as in the scoped view (no account identifier, a whitelist of details, no hash)."""
    query = select(AuditLog).order_by(AuditLog.seq.desc()).limit(limit)
    code = _scope(principal)
    if code is not None:
        query = query.where(AuditLog.gouvernorats.any_() == code)
    if action:
        query = query.where(AuditLog.action.startswith(action))
    if from_:
        query = query.where(AuditLog.at >= from_)
    if to:
        query = query.where(AuditLog.at < to)
    if cursor:
        query = query.where(AuditLog.seq < int(cursor))
    async with as_system(session):
        rows = list(await session.scalars(query))
    items = [redact(r) for r in rows]
    await _read(session, principal, "log", action=action, count=len(rows))
    await session.commit()
    return ScopedPage(items=items, next_cursor=str(rows[-1].seq) if len(rows) == limit else None)


# ---------------------------------------------------------------- notes and recommendations


class NoteIn(BaseModel):
    kind: Literal["note", "recommendation"] = "note"
    subject: str = Field(min_length=3, max_length=200)
    body: str = Field(min_length=1, max_length=5000)
    change_id: int | None = Field(default=None, ge=1)
    recipients: list[str] = Field(min_length=1, max_length=50)


class ReceiptOut(BaseModel):
    account_id: str
    name: str | None
    roles: str | None
    gouvernorat_code: int | None
    delivered_at: datetime
    opened_at: datetime | None
    last_opened_at: datetime | None
    opens: int


class NoteOut(BaseModel):
    id: uuid.UUID
    kind: str
    subject: str
    body: str
    change_id: int | None
    gouvernorat_code: int | None
    created_by_name: str | None
    created_at: datetime
    recipients: list[ReceiptOut]
    opened: int
    total: int


class NotePage(BaseModel):
    items: list[NoteOut]


def _note_out(note: AuditorNote, receipts: list[AuditorNoteRecipient]) -> NoteOut:
    rs = sorted(receipts, key=lambda r: (r.opened_at is None, r.opened_at or r.delivered_at, r.name or ""))
    return NoteOut(
        id=note.id,
        kind=note.kind,
        subject=note.subject,
        body=note.body,
        change_id=note.change_id,
        gouvernorat_code=note.gouvernorat_code,
        created_by_name=note.created_by_name,
        created_at=note.created_at,
        recipients=[
            ReceiptOut(
                account_id=r.account_id,
                name=r.name,
                roles=r.roles,
                gouvernorat_code=r.gouvernorat_code,
                delivered_at=r.delivered_at,
                opened_at=r.opened_at,
                last_opened_at=r.last_opened_at,
                opens=r.opens,
            )
            for r in rs
        ],
        opened=sum(1 for r in rs if r.opened_at is not None),
        total=len(rs),
    )


async def _receipts(session: AsyncSession, ids: list[uuid.UUID]) -> dict[uuid.UUID, list[AuditorNoteRecipient]]:
    out: dict[uuid.UUID, list[AuditorNoteRecipient]] = {i: [] for i in ids}
    if ids:
        for r in await session.scalars(select(AuditorNoteRecipient).where(AuditorNoteRecipient.note_id.in_(ids))):
            out[r.note_id].append(r)
    return out


def _notes_in_scope(principal: Principal) -> Any:
    code = _scope(principal)
    return true() if code is None else AuditorNote.gouvernorat_code == code


@router.get("/notes", response_model=NotePage)
async def notes(
    principal: Auditor,
    session: Session,
    unopened: bool = False,
    limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = 50,
) -> NotePage:
    """The notes and recommendations sent in the auditor's scope, with who opened each one and when."""
    async with as_system(session):
        found = list(
            await session.scalars(
                select(AuditorNote)
                .where(_notes_in_scope(principal))
                .order_by(AuditorNote.created_at.desc())
                .limit(limit)
            )
        )
        receipts = await _receipts(session, [n.id for n in found])
    items = [_note_out(n, receipts[n.id]) for n in found]
    if unopened:
        items = [i for i in items if i.opened < i.total]
    await _read(session, principal, "notes", count=len(items))
    await session.commit()
    return NotePage(items=items)


@router.get("/notes/{note_id}", response_model=NoteOut)
async def note(principal: Auditor, session: Session, note_id: uuid.UUID) -> NoteOut:
    async with as_system(session):
        found = await session.scalar(select(AuditorNote).where(AuditorNote.id == note_id, _notes_in_scope(principal)))
        if found is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "note_not_found")
        receipts = await _receipts(session, [found.id])
    await session.commit()
    return _note_out(found, receipts[found.id])


@router.post("/notes", response_model=NoteOut, status_code=status.HTTP_201_CREATED)
async def send_note(principal: Auditor, session: Session, body: NoteIn) -> NoteOut:
    """Send a note or a recommendation to one or several accounts; each recipient's opening is recorded."""
    code = _scope(principal)
    wanted = list(dict.fromkeys(body.recipients))
    accounts: list[StaffAccount] = []
    try:
        for account_id in wanted:
            found = await directory().get_account(account_id)
            if found is None or not found.enabled:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_recipient")
            if code is not None and found.gouvernorat_code != code:
                raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
            if found.id == principal.subject:
                raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "self_recipient")
            accounts.append(found)
    except DirectoryError as exc:
        raise HTTPException(status.HTTP_502_BAD_GATEWAY, "identity_provider_error") from exc
    staff = {r.value for r in ALL_STAFF_ROLES}
    async with as_system(session):
        note = AuditorNote(
            kind=body.kind,
            subject=body.subject.strip(),
            body=body.body.strip(),
            change_id=body.change_id,
            gouvernorat_code=code,
            created_by=audit.actor_of(principal),
            created_by_name=audit.name_of(principal),
        )
        session.add(note)
        await session.flush()
        receipts = [
            AuditorNoteRecipient(
                note_id=note.id,
                account_id=a.id,
                name=_name(a),
                roles=",".join(sorted(r for r in a.roles if r in staff)),
                gouvernorat_code=a.gouvernorat_code,
                opens=0,
            )
            for a in accounts
        ]
        session.add_all(receipts)
        await session.flush()
        await session.refresh(note)
        for r in receipts:
            await session.refresh(r)
    gouvernorats = sorted(
        {a.gouvernorat_code for a in accounts if a.gouvernorat_code is not None} | ({code} if code else set())
    )
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="auditor.note_sent",
        target=f"auditor_note:{note.id}",
        details={"actor_name": audit.name_of(principal), "kind": body.kind, "recipients": len(accounts)},
        gouvernorats=gouvernorats or None,
    )
    out = _note_out(note, receipts)
    await session.commit()
    return out


# ---------------------------------------------------------------- the recipient's side («المراسلات»)


class InboxNote(BaseModel):
    id: uuid.UUID
    kind: str
    subject: str
    body: str
    created_by_name: str | None
    created_at: datetime
    delivered_at: datetime
    opened_at: datetime | None


class InboxPage(BaseModel):
    items: list[InboxNote]
    unopened: int


def _inbox(note: AuditorNote, r: AuditorNoteRecipient, *, body: bool) -> InboxNote:
    return InboxNote(
        id=note.id,
        kind=note.kind,
        subject=note.subject,
        # The text shows once the note is opened (opening it is the receipt).
        body=note.body if body else "",
        created_by_name=note.created_by_name,
        created_at=note.created_at,
        delivered_at=r.delivered_at,
        opened_at=r.opened_at,
    )


@inbox_router.get("", response_model=InboxPage)
async def my_notes(
    principal: Recipient, session: Session, limit: Annotated[int, Query(ge=1, le=PAGE_MAX)] = 50
) -> InboxPage:
    """The notes and recommendations of the auditors sent to the caller; the text shows once opened."""
    async with as_system(session):
        rows = (
            await session.execute(
                select(AuditorNote, AuditorNoteRecipient)
                .join(AuditorNoteRecipient, AuditorNoteRecipient.note_id == AuditorNote.id)
                .where(AuditorNoteRecipient.account_id == principal.subject)
                .order_by(AuditorNoteRecipient.delivered_at.desc())
                .limit(limit)
            )
        ).all()
        unopened = await session.scalar(
            select(func.count()).where(
                AuditorNoteRecipient.account_id == principal.subject, AuditorNoteRecipient.opened_at.is_(None)
            )
        )
    await session.commit()
    return InboxPage(items=[_inbox(n, r, body=r.opened_at is not None) for n, r in rows], unopened=int(unopened or 0))


@inbox_router.post("/{note_id}/open", response_model=InboxNote)
async def open_note(principal: Recipient, session: Session, note_id: uuid.UUID) -> InboxNote:
    """Open a note: the first opening is the receipt the auditor sees (date and time); later ones are counted."""
    async with as_system(session):
        row = (
            await session.execute(
                select(AuditorNote, AuditorNoteRecipient)
                .join(AuditorNoteRecipient, AuditorNoteRecipient.note_id == AuditorNote.id)
                .where(AuditorNote.id == note_id, AuditorNoteRecipient.account_id == principal.subject)
                .with_for_update(of=AuditorNoteRecipient)
            )
        ).one_or_none()
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "note_not_found")
        note, receipt = row
        now = datetime.now(UTC)
        first = receipt.opened_at is None
        if first:
            receipt.opened_at = now
        receipt.last_opened_at = now
        receipt.opens = receipt.opens + 1
        await session.flush()
    if first:
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="auditor.note_opened",
            target=f"auditor_note:{note.id}",
            details={"actor_name": audit.name_of(principal), "note_id": str(note.id)},
            gouvernorats=[principal.gouvernorat_code] if principal.gouvernorat_code is not None else None,
        )
    out = _inbox(note, receipt, body=True)
    await session.commit()
    return out


AccountHistory.model_rebuild()
