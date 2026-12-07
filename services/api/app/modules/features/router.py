"""Permissions of the system administrator (L4 §8): the catalogue, the rules, a preview, and the caller's own."""

import dataclasses
import uuid
from datetime import UTC, datetime
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, HTTPException, Query, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.access import ApiError
from app.core.db import as_system, get_session, get_system_sessionmaker
from app.core.security import REALM_ROLES, Principal, Realm, Role, get_optional_principal, require_roles
from app.modules.audit import service as audit
from app.modules.features import ideas as ideas_mod
from app.modules.features import registry, schemas, service
from app.modules.features.catalogue import FINE_KINDS
from app.modules.features.models import Audience, AudienceMember, FeatureRule
from app.modules.features.registry import TECHNICAL, Feature
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service

router = APIRouter(prefix="/api/v1/staff/features", tags=["features"])

Session = Annotated[AsyncSession, Depends(get_session)]
AnyStaff = Annotated[Principal, Depends(require_roles(*REALM_ROLES[Realm.STAFF]))]
STAFF_ROLES = REALM_ROLES[Realm.STAFF]


async def _administrator(principal: Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]) -> Principal:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")
    return principal


Admin = Annotated[Principal, Depends(_administrator)]


def _feature_out(f: Feature) -> schemas.FeatureOut:
    return schemas.FeatureOut(
        key=f.key,
        kind=f.kind,
        names=schemas.Names(ar=f.names[0], fr=f.names[1], en=f.names[2]),
        parent=f.parent,
        group=f.group,
        nav=f.nav,
        flags=sorted(f.flags),
        roles=sorted(r.value for r in f.roles),
        act_as=f.act_as.value if f.act_as else None,
        # A finer element is shown by a grant (it lends no role).
        grantable=f.act_as is not None or f.kind in FINE_KINDS,
        routes=list(f.routes),
        value=f.value,
        list_key=f.list_key,
        within=f.within,
    )


def _rule_out(row: FeatureRule, now: datetime) -> schemas.RuleOut:
    if row.revoked_at is not None:
        state = "revoked"
    elif row.ends_at is not None and row.ends_at <= now:
        state = "ended"
    elif row.starts_at is not None and row.starts_at > now:
        state = "scheduled"
    else:
        state = "active"
    return schemas.RuleOut(
        id=row.id,
        feature_key=row.feature_key,
        effect=row.effect,
        target_kind=row.target_kind,
        target=row.target,
        target_name=row.target_name,
        gouvernorat_code=row.gouvernorat_code,
        reason=row.reason,
        starts_at=row.starts_at,
        ends_at=row.ends_at,
        created_by_name=row.created_by_name,
        created_at=row.created_at,
        revoked_at=row.revoked_at,
        revoked_by_name=row.revoked_by_name,
        revoke_reason=row.revoke_reason,
        message=schemas.SystemMessage(**row.message) if row.message else None,
        state=state,
    )


async def _announcement(surface: str) -> dict[str, str] | None:
    async with get_system_sessionmaker()() as session:
        return await settings_service.announcement(session, surface)


async def _idle_minutes() -> int:
    async with get_system_sessionmaker()() as session:
        return int(await settings_service.get(session, settings_domain.STAFF_IDLE_MINUTES))


@router.get("/mine", response_model=schemas.Mine)
async def mine(principal: AnyStaff) -> schemas.Mine:
    rules = await service.rules_in_force()
    eff = service.effective(principal, rules, datetime.now(UTC))
    granted = [k for k, e in eff.items() if e.granted and not e.hidden]
    features = registry.get().features
    now = datetime.now(UTC)
    suspended = {
        s.key: schemas.SystemMessage(**m)
        for s in registry.get().systems
        if (m := service.suspension(principal, s.key, rules, now)) is not None
    }
    return schemas.Mine(
        granted=granted,
        hidden=[k for k, e in eff.items() if e.hidden],
        lent={k: act_as.value for k in granted if (act_as := features[k].act_as) is not None},
        announcement=schemas.Announcement(**message) if (message := await _announcement("dashboard")) else None,
        suspended=suspended,
        # A security floor: the timeout applies to everyone, even while its settings tab is withheld.
        idle_minutes=await _idle_minutes(),
    )


@router.get("/catalogue", response_model=list[schemas.FeatureOut])
async def catalogue(principal: Admin) -> list[schemas.FeatureOut]:
    reg = registry.get()
    return [_feature_out(reg.features[k]) for k in reg.order]


def _core(items: dict[str, str]) -> list[schemas.CoreItem]:
    return [schemas.CoreItem(key=k, reason=v) for k, v in items.items()]


@router.get("/ideas", response_model=schemas.IdeasOut)
async def ideas(principal: Admin) -> schemas.IdeasOut:
    """The axes of the system (2026-11-16): what each holds and stops, and whether it is shown, hidden or stopped."""
    reg = registry.get()
    now = datetime.now(UTC)
    rules = [r for r in await service.rules_in_force() if r.active(now)]
    out: list[schemas.IdeaOut] = []
    for idea in ideas_mod.IDEAS:
        key = ideas_mod.IDEA_PREFIX + idea.key
        own = [r for r in rules if r.feature_key == key and r.effect == "hide"]
        state: Literal["shown", "hidden", "off"] = (
            "off" if service.off_in(key, rules, now) else "hidden" if own else "shown"
        )
        parts = [reg.features[k] for k in idea.features]
        out.append(
            schemas.IdeaOut(
                key=idea.key,
                feature_key=key,
                names=schemas.Names(ar=idea.names[0], fr=idea.names[1], en=idea.names[2]),
                group=idea.group,
                codes=list(idea.codes),
                parts=[
                    schemas.IdeaPart(
                        key=f.key,
                        kind=f.kind,
                        group=f.group,
                        names=schemas.Names(ar=f.names[0], fr=f.names[1], en=f.names[2]),
                    )
                    for f in parts
                ],
                loops=list(idea.loops),
                layers=list(idea.layers),
                also=[schemas.Names(ar=a[0], fr=a[1], en=a[2]) for a in idea.also],
                state=state,
                rule_ids=[r.id for r in own],
            )
        )
    return schemas.IdeasOut(
        ideas=out,
        core_codes=_core(ideas_mod.CORE_CODES),
        core_pages=_core(ideas_mod.CORE_PAGES),
        core_loops=_core(ideas_mod.CORE_LOOPS),
    )


@router.get("/rules", response_model=list[schemas.RuleOut])
async def list_rules(
    principal: Admin,
    session: Session,
    feature: str | None = None,
    include_ended: bool = False,
) -> list[schemas.RuleOut]:
    now = datetime.now(UTC)
    async with as_system(session):
        query = select(FeatureRule).order_by(FeatureRule.created_at.desc()).limit(1000)
        if feature:
            query = query.where(FeatureRule.feature_key == feature)
        rows = list(await session.scalars(query))
    out = [_rule_out(r, now) for r in rows]
    return out if include_ended else [r for r in out if r.state in ("active", "scheduled")]


def _refuse(code: str, **extra: object) -> ApiError:
    return ApiError(status.HTTP_422_UNPROCESSABLE_CONTENT, code, **extra)


#: The surfaces whose users are citizens and organisations (phase 5): their windows are hidden, never granted.
PUBLIC_GROUPS = frozenset({"citizen_app", "portal"})
PUBLIC_ROLES = frozenset(r.value for r in REALM_ROLES[Realm.PUBLIC])


def _check(principal: Principal, body: schemas.RuleIn, feature: Feature, now: datetime) -> None:
    public = feature.group in PUBLIC_GROUPS
    if body.target_kind == "role":
        if body.target not in {r.value for r in STAFF_ROLES} | (PUBLIC_ROLES if public else frozenset()):
            raise _refuse("unknown_role")
    elif body.target_kind == "everyone":
        # Everyone in one gouvernorat (2026-11-17) is a hiding the exceptions open; in every gouvernorat it stops.
        if body.target != "*" or (body.gouvernorat_code is not None and body.effect != "hide"):
            raise _refuse("everyone_rule_is_global")
        if body.effect == "grant":
            raise _refuse("ceiling", reason="fixed")
    elif body.gouvernorat_code is not None:
        raise _refuse("user_rule_has_no_gouvernorat")
    if body.ends_at is not None and (body.ends_at <= now or (body.starts_at and body.ends_at <= body.starts_at)):
        raise _refuse("invalid_period")
    if body.effect == "suspend":
        # Only a whole system is suspended, and its users read why (2026-11-13).
        if feature.kind != "system":
            raise _refuse("suspend_needs_system")
        if body.message is None or not any(v.strip() for v in body.message.model_dump().values()):
            raise _refuse("suspend_needs_message")
        return
    if feature.kind == "system" and body.effect == "grant":
        # A system is granted page by page, under the ceiling (POST /features/systems/{key}/grant).
        raise _refuse("system_grant_by_pages")
    if body.effect == "hide":
        if "safety" in feature.flags and feature.group in (*PUBLIC_GROUPS, "field_app"):
            # The emergency report, the SOS, the crew's alerts: never hidden. (A dashboard safety feature such as the
            # drill's stop may carry a rule; the drill itself keeps it for the rooms taking part.)
            raise _refuse("ceiling", reason="safety")
        if feature.page == service.PERMISSIONS and (
            body.target_kind == "everyone"
            or (body.target_kind == "role" and body.target == Role.SYSADMIN.value)
            or (body.target_kind == "user" and body.target == principal.subject)
        ):
            raise _refuse("self_lockout")
        return
    if feature.kind in FINE_KINDS:
        # A finer element is only shown by a grant; personal data still never reaches a governor or a minister.
        if body.target_kind == "role" and "personal" in feature.flags and Role(body.target) in service.NO_PERSONAL:
            raise _refuse("ceiling", reason="personal_data")
        return
    # The fixed ceiling (Yamen 2026-10-28): checked here for what is known, and again on every request.
    if feature.act_as is None:
        raise _refuse("ceiling", reason="fixed")
    if body.target_kind == "role":
        role = Role(body.target)
        if role in TECHNICAL:
            raise _refuse("ceiling", reason="technical_account")
        if "personal" in feature.flags and role in service.NO_PERSONAL:
            raise _refuse("ceiling", reason="personal_data")
        if "national" in feature.flags and body.gouvernorat_code is not None:
            raise _refuse("ceiling", reason="national_scope")


@router.post("/rules", response_model=schemas.RuleOut, status_code=status.HTTP_201_CREATED)
async def create_rule(principal: Admin, session: Session, body: schemas.RuleIn) -> schemas.RuleOut:
    feature = registry.get().features.get(body.feature_key)
    if feature is None:
        raise _refuse("unknown_feature")
    now = datetime.now(UTC)
    _check(principal, body, feature, now)
    async with as_system(session):
        if body.target_kind in service.AUDIENCE_KINDS:
            # A group of agents: its id, of the same kind, not archived; its name is kept on the rule.
            audience_id = service._uuid(body.target)
            audience = await session.get(Audience, audience_id) if audience_id else None
            if audience is None or audience.kind != body.target_kind or audience.archived_at is not None:
                raise _refuse("unknown_audience")
            if body.gouvernorat_code is not None:
                raise _refuse("user_rule_has_no_gouvernorat")
            body = body.model_copy(update={"target": str(audience.id), "target_name": audience.name})
        row = FeatureRule(
            feature_key=feature.key,
            effect=body.effect,
            target_kind=body.target_kind,
            target=body.target,
            target_name=body.target_name,
            gouvernorat_code=body.gouvernorat_code,
            reason=body.reason,
            starts_at=body.starts_at,
            ends_at=body.ends_at,
            created_by=audit.actor_of(principal),
            created_by_name=audit.name_of(principal),
            created_at=now,
            message=body.message.model_dump() if body.effect == "suspend" and body.message else None,
        )
        session.add(row)
        await session.flush()
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action=f"features.{body.effect}",
            target=str(row.id),
            reason=body.reason,
            details={
                "feature": feature.key,
                "target_kind": body.target_kind,
                "target": body.target,
                "starts_at": body.starts_at.isoformat() if body.starts_at else None,
                "ends_at": body.ends_at.isoformat() if body.ends_at else None,
                **({"message": row.message} if row.message else {}),
            },
            gouvernorats=[body.gouvernorat_code] if body.gouvernorat_code else None,
        )
        out = _rule_out(row, now)
        await session.commit()
    service.invalidate()
    return out


@router.post("/rules/{rule_id}/revoke", response_model=schemas.RuleOut)
async def revoke_rule(
    principal: Admin, session: Session, rule_id: uuid.UUID, body: schemas.RevokeIn
) -> schemas.RuleOut:
    now = datetime.now(UTC)
    async with as_system(session):
        row = await session.get(FeatureRule, rule_id)
        if row is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
        if row.revoked_at is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "already_revoked")
        row.revoked_at = now
        row.revoked_by_name = audit.name_of(principal)
        row.revoke_reason = body.reason
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="features.revoke",
            target=str(row.id),
            reason=body.reason,
            details={"feature": row.feature_key, "target_kind": row.target_kind, "target": row.target},
            gouvernorats=[row.gouvernorat_code] if row.gouvernorat_code else None,
        )
        out = _rule_out(row, now)
        await session.commit()
    service.invalidate()
    return out


@router.get("/preview", response_model=list[schemas.PreviewRow])
async def preview(
    principal: Admin,
    session: Session,
    roles: Annotated[str, Query(max_length=400, description="Comma-separated roles")],
    gouvernorat: int | None = None,
    subject: str | None = None,
) -> list[schemas.PreviewRow]:
    """What an account with these roles (and this subject, for its own rules) sees once the rules apply."""
    wanted = frozenset(Role(r) for r in roles.split(",") if r in {x.value for x in STAFF_ROLES})
    who = Principal(subject or f"preview:{uuid.uuid4()}", Realm.STAFF, wanted, gouvernorat)
    now = datetime.now(UTC)
    async with as_system(session):
        rules = await service.load(session, now)
    return [
        schemas.PreviewRow(key=k, default=e.default, hidden=e.hidden, granted=e.granted, refused=e.refused, open=e.open)
        for k, e in service.effective(who, rules, now).items()
    ]


public_router = APIRouter(prefix="/api/v1/app", tags=["features"])


@public_router.get("/features", response_model=schemas.Hidden)
async def public_features(
    principal: Annotated[Principal | None, Depends(get_optional_principal)],
    surface: Annotated[Literal["citizen_app", "portal"], Query()] = "citizen_app",
) -> schemas.Hidden:
    """The windows of the citizen app or of the portal the administrator closed for the caller (anonymous too), and
    the administrator's message for that surface."""
    message = await _announcement(surface)
    return schemas.Hidden(
        # The app holds the institution's space too (one account with the portal): its buttons follow the portal's keys.
        hidden=await service.hidden_keys(principal, (surface,) if surface == "portal" else ("citizen_app", "portal")),
        announcement=schemas.Announcement(**message) if message else None,
    )


# ---------------------------------------------------------------- who sees what (Yamen 2026-11-17)


async def _audience_out(
    session: AsyncSession, a: Audience, members: list[AudienceMember], rules: int
) -> schemas.AudienceOut:
    from app.modules.ops.models import Unit

    unit = await session.get(Unit, a.unit_id) if a.unit_id else None
    everyone = (await service.members_of(session, [a.id])).get(a.id, frozenset())
    return schemas.AudienceOut(
        id=a.id,
        kind=a.kind,
        name=a.name,
        description=a.description,
        gouvernorat_code=a.gouvernorat_code,
        unit_id=a.unit_id,
        unit_name=unit.name_ar if unit else None,
        team_label=a.team_label,
        members=[schemas.MemberOut(subject=m.subject, name=m.subject_name) for m in members],
        roster_count=len(everyone - {m.subject for m in members}),
        rules=rules,
        archived=a.archived_at is not None,
        created_by_name=a.created_by_name,
        updated_at=a.updated_at,
    )


@router.get("/audiences", response_model=list[schemas.AudienceOut])
async def list_audiences(principal: Admin, session: Session, archived: bool = False) -> list[schemas.AudienceOut]:
    async with as_system(session):
        query = select(Audience).order_by(Audience.kind, Audience.name)
        if not archived:
            query = query.where(Audience.archived_at.is_(None))
        audiences = list(await session.scalars(query))
        ids = [a.id for a in audiences]
        members: dict[uuid.UUID, list[AudienceMember]] = {i: [] for i in ids}
        for m in await session.scalars(
            select(AudienceMember).where(AudienceMember.audience_id.in_(ids)).order_by(AudienceMember.subject_name)
        ):
            members[m.audience_id].append(m)
        now = datetime.now(UTC)
        in_force = await service.load(session, now)
        counts: dict[str, int] = {}
        for r in in_force:
            if r.target_kind in service.AUDIENCE_KINDS:
                counts[r.target] = counts.get(r.target, 0) + 1
        return [await _audience_out(session, a, members[a.id], counts.get(str(a.id), 0)) for a in audiences]


def _check_audience(body: schemas.AudienceIn) -> None:
    if body.team_label is not None and body.kind != "team":
        raise _refuse("team_label_needs_team")
    if body.unit_id is not None and body.kind != "centre":
        raise _refuse("unit_needs_centre")
    subjects = [m.subject.strip() for m in body.members]
    if len(set(subjects)) != len(subjects) or not all(subjects):
        raise _refuse("duplicate_member")


async def _set_members(session: AsyncSession, principal: Principal, a: Audience, body: schemas.AudienceIn) -> None:
    current = {
        m.subject: m for m in await session.scalars(select(AudienceMember).where(AudienceMember.audience_id == a.id))
    }
    wanted = {m.subject.strip(): m for m in body.members}
    for subject, row in current.items():
        if subject not in wanted:
            await session.delete(row)
    for subject, given in wanted.items():
        if subject in current:
            current[subject].subject_name = given.name
        else:
            session.add(
                AudienceMember(
                    audience_id=a.id, subject=subject, subject_name=given.name, added_by_name=audit.name_of(principal)
                )
            )


@router.post("/audiences", response_model=schemas.AudienceOut, status_code=status.HTTP_201_CREATED)
async def create_audience(principal: Admin, session: Session, body: schemas.AudienceIn) -> schemas.AudienceOut:
    _check_audience(body)
    async with as_system(session):
        a = Audience(
            kind=body.kind,
            name=body.name.strip(),
            description=body.description,
            gouvernorat_code=body.gouvernorat_code,
            unit_id=body.unit_id,
            team_label=body.team_label,
            created_by=audit.actor_of(principal),
            created_by_name=audit.name_of(principal),
            updated_by_name=audit.name_of(principal),
        )
        session.add(a)
        await session.flush()
        await _set_members(session, principal, a, body)
        await session.flush()
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="features.audience_create",
            target=str(a.id),
            details={"kind": a.kind, "name": a.name, "members": len(body.members), "team_label": a.team_label},
        )
        members = list(await session.scalars(select(AudienceMember).where(AudienceMember.audience_id == a.id)))
        out = await _audience_out(session, a, members, 0)
        await session.commit()
    service.invalidate()
    return out


@router.put("/audiences/{audience_id}", response_model=schemas.AudienceOut)
async def update_audience(
    principal: Admin, session: Session, audience_id: uuid.UUID, body: schemas.AudienceUpdate
) -> schemas.AudienceOut:
    """Rename a group, change its members (a member who leaves loses its rules at once), or archive it (its rules
    then reach nobody)."""
    _check_audience(body)
    now = datetime.now(UTC)
    async with as_system(session):
        a = await session.get(Audience, audience_id)
        if a is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
        if a.kind != body.kind:
            raise _refuse("audience_kind_fixed")
        a.name = body.name.strip()
        a.description = body.description
        a.gouvernorat_code = body.gouvernorat_code
        a.unit_id = body.unit_id
        a.team_label = body.team_label
        a.updated_by_name = audit.name_of(principal)
        a.updated_at = now
        a.archived_at = (a.archived_at or now) if body.archived else None
        await _set_members(session, principal, a, body)
        await session.flush()
        await audit.record(
            session,
            actor=audit.actor_of(principal),
            action="features.audience_update",
            target=str(a.id),
            details={"name": a.name, "members": len(body.members), "archived": body.archived},
        )
        members = list(await session.scalars(select(AudienceMember).where(AudienceMember.audience_id == a.id)))
        in_force = await service.load(session, now)
        out = await _audience_out(session, a, members, sum(1 for r in in_force if r.target == str(a.id)))
        await session.commit()
    service.invalidate()
    return out


def _why_out(w: service.Why) -> schemas.WhyOut:
    return schemas.WhyOut(
        key=w.key,
        visible=w.visible,
        cause=w.cause,
        on=w.on,
        rule_id=w.rule_id,
        level=w.level,
        effect=w.effect,
        conflict=w.conflict,
    )


def _probe(roles: frozenset[Role], gouvernorat: int | None, subject: str | None = None) -> Principal:
    return Principal(subject or f"preview:{uuid.uuid4()}", Realm.STAFF, roles, gouvernorat)


@router.get("/explain", response_model=schemas.WhoOut)
async def explain(principal: Admin, session: Session, key: str) -> schemas.WhoOut:
    """Who sees this element: every role (an account of that role with no rule of its own), then every group, account
    and gouvernorat a rule on it, its page, its system or its axis names, with the rule that decides."""
    reg = registry.get()
    if key not in reg.features:
        raise _refuse("unknown_feature")
    now = datetime.now(UTC)
    chain_keys = {f.key for f in reg.chain(key)}
    async with as_system(session):
        rules = await service.load(session, now)
        names = {
            row.id: row.target_name
            for row in await session.scalars(
                select(FeatureRule).where(FeatureRule.id.in_([r.id for r in rules if r.feature_key in chain_keys]))
            )
        }
    rows: list[schemas.WhoRow] = []
    for role in sorted(STAFF_ROLES, key=lambda r: r.value):
        if role in TECHNICAL and role is not Role.SYSADMIN:
            continue
        rows.append(
            schemas.WhoRow(
                kind="role",
                target=role.value,
                name=None,
                why=_why_out(service.explain(_probe(frozenset({role}), None), key, rules, now)),
            )
        )
    seen: set[tuple[str, str, int | None]] = set()
    for r in rules:
        if r.feature_key not in chain_keys or (r.target_kind, r.target, r.gouvernorat_code) in seen:
            continue
        seen.add((r.target_kind, r.target, r.gouvernorat_code))
        if r.target_kind == "role" and r.gouvernorat_code is not None:
            who = _probe(frozenset({Role(r.target)}), r.gouvernorat_code)
            rows.append(
                schemas.WhoRow(
                    kind="role",
                    target=r.target,
                    name=None,
                    gouvernorat_code=r.gouvernorat_code,
                    why=_why_out(service.explain(who, key, rules, now)),
                )
            )
        elif r.target_kind in service.AUDIENCE_KINDS or r.target_kind == "user":
            # What this group's or account's own rules decide, for an account with no role and no other rule (a
            # member's own account rule still wins, and shows on that account's row).
            probe = f"probe:{uuid.uuid4()}"
            only = tuple(
                _as_probe(x, probe)
                for x in rules
                if x.target_kind in ("role", "everyone") or (x.target_kind == r.target_kind and x.target == r.target)
            )
            why = service.explain(_probe(frozenset(), None, probe), key, only, now)
            if why.cause in ("not_held", "default"):
                continue
            rows.append(
                schemas.WhoRow(
                    kind=r.target_kind,
                    target=r.target,
                    name=names.get(r.id),
                    count=len(r.members) if r.target_kind != "user" else None,
                    why=_why_out(why),
                )
            )
        elif r.target_kind == "everyone" and r.gouvernorat_code is not None:
            rows.append(
                schemas.WhoRow(
                    kind="role",
                    target="*",
                    name=None,
                    gouvernorat_code=r.gouvernorat_code,
                    why=_why_out(service.explain(_probe(frozenset(), r.gouvernorat_code), key, rules, now)),
                )
            )
    return schemas.WhoOut(key=key, rows=rows)


def _as_probe(r: service.Rule, probe: str) -> service.Rule:
    if r.target_kind == "user":
        return dataclasses.replace(r, target=probe)
    if r.target_kind in service.AUDIENCE_KINDS:
        return dataclasses.replace(r, members=frozenset({probe}))
    return r


@router.get("/sees", response_model=list[schemas.SeesRow])
async def sees(
    principal: Admin,
    session: Session,
    account: str | None = None,
    roles: Annotated[str | None, Query(max_length=400, description="Comma-separated roles")] = None,
    gouvernorat: int | None = None,
    subject: str | None = Query(default=None, max_length=255),
) -> list[schemas.SeesRow]:
    """What this agent sees, with why: an account of the directory (its roles and gouvernorat), or roles, a
    gouvernorat and a subject typed by hand; ``differs`` marks what its own rules and groups change from its roles."""
    if account:
        from app.modules.access.accounts import directory

        found = await directory().get_account(account)
        if found is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
        wanted = frozenset(r for r in STAFF_ROLES if r.value in found.roles)
        code = None if found.scope_level == "national" else found.gouvernorat_code
        subject = found.id
    else:
        wanted = frozenset(Role(r) for r in (roles or "").split(",") if r in {x.value for x in STAFF_ROLES})
        code = gouvernorat
    who = _probe(wanted, code, subject)
    base = _probe(wanted, code)
    now = datetime.now(UTC)
    async with as_system(session):
        rules = await service.load(session, now)
    reg = registry.get()
    out: list[schemas.SeesRow] = []
    for key in reg.order:
        mine = service.explain(who, key, rules, now)
        by_role = service.explain(base, key, rules, now).visible
        out.append(schemas.SeesRow(**_why_out(mine).model_dump(), by_role=by_role, differs=by_role != mine.visible))
    return out
