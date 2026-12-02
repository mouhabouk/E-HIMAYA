"""Grants and hidings of the administrator (L4 §8): the rules in force, what they mean for a principal, the ceiling.

Precedence (Yamen 2026-11-17, additions/34-visibility-audiences), for each feature of a route's chain (a finer
element, a button or a tab, then its page, its system, its axis): the first level holding a rule that reaches the
account decides, and a hiding wins over a grant at the same level:

1. the account itself; 2. a named list of agents; 3. a team; 4. a centre; 5. a role in the account's gouvernorat,
then a role in every gouvernorat; 6. everyone in the account's gouvernorat, then (for a finer element) everyone;
7. no rule: what the roles hold.

Above the ladder, a page, tab, button, system or axis stopped for everyone (a rule for everyone in every gouvernorat)
stays stopped whatever an account's own rule says, and the safety base is never hidden. A hidden page hides everything
under it. A grant lets the account act as the feature's ``act_as`` role on that route only, never on a write route
through a page grant, and never beyond the fixed ceiling (``ceiling``); on a finer element a grant only shows it.
"""

import time
import uuid
from collections.abc import Iterable, Sequence
from dataclasses import dataclass, replace
from datetime import UTC, datetime
from typing import Literal

import structlog
from sqlalchemy import or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_sessionmaker
from app.core.security import Principal, Realm, Role
from app.modules.features import registry
from app.modules.features.catalogue import FINE_KINDS
from app.modules.features.models import Audience, AudienceMember, FeatureRule
from app.modules.features.registry import TECHNICAL, WRITE_METHODS, Feature

log = structlog.get_logger()

State = Literal["grant", "hide", "suspend"] | None
FEATURE_HIDDEN = "feature_hidden"
# The page the administrator works from: never hidden from a national system administrator (no lock-out).
PERMISSIONS = "permissions"
# The pages the national system administrator always keeps, whatever hides their page or their system (2026-11-13).
ADMIN_KEEPS = frozenset({PERMISSIONS, "systems"})
# Never granted a feature showing personal data (reporters, callers, victims, citizens, personnel).
NO_PERSONAL = frozenset({Role.GOVERNOR, Role.MINISTER})


@dataclass(frozen=True, slots=True)
class Rule:
    id: uuid.UUID
    feature_key: str
    # «suspend» (2026-11-13): a whole system closed for a while; it hides like «hide» and shows ``message``.
    effect: Literal["grant", "hide", "suspend"]
    target_kind: Literal["user", "role", "everyone", "centre", "team", "list"]
    target: str
    gouvernorat_code: int | None
    starts_at: datetime | None
    ends_at: datetime | None
    message: dict[str, str] | None = None
    # The accounts of the group a centre, team or list rule names (2026-11-17), read with the rules.
    members: frozenset[str] = frozenset()

    def active(self, now: datetime) -> bool:
        return (self.starts_at is None or self.starts_at <= now) and (self.ends_at is None or now < self.ends_at)


AUDIENCE_KINDS = frozenset({"centre", "team", "list"})


def _rule(row: FeatureRule, members: frozenset[str] = frozenset()) -> Rule:
    return Rule(
        row.id,
        row.feature_key,
        row.effect,  # type: ignore[arg-type]
        row.target_kind,  # type: ignore[arg-type]
        row.target,
        row.gouvernorat_code,
        row.starts_at,
        row.ends_at,
        row.message,
        members,
    )


# ---------------------------------------------------------------- the rules in force, cached per process

_TTL_S = 5.0
_cache: tuple[float, tuple[Rule, ...]] | None = None


def invalidate() -> None:
    global _cache
    _cache = None


async def members_of(session: AsyncSession, ids: Iterable[uuid.UUID]) -> dict[uuid.UUID, frozenset[str]]:
    """The accounts of each group: those the administrator put in it, and for a team named by its shift label the
    field agents of its gouvernorat on that shift (they come and go with the roster)."""
    wanted = set(ids)
    if not wanted:
        return {}
    found: dict[uuid.UUID, set[str]] = {i: set() for i in wanted}
    audiences = {
        a.id: a
        for a in await session.scalars(select(Audience).where(Audience.id.in_(wanted), Audience.archived_at.is_(None)))
    }
    for m in await session.scalars(select(AudienceMember).where(AudienceMember.audience_id.in_(audiences))):
        found[m.audience_id].add(m.subject)
    teams = [a for a in audiences.values() if a.kind == "team" and a.team_label]
    if teams:
        from app.modules.ops.field_agents import subject_of
        from app.modules.ops.models import FieldAgent

        labels = {a.team_label.strip().lower() for a in teams if a.team_label}
        agents = await session.scalars(
            select(FieldAgent).where(FieldAgent.disabled_at.is_(None), FieldAgent.shift_label.is_not(None))
        )
        for agent in agents:
            label = (agent.shift_label or "").strip().lower()
            if label not in labels:
                continue
            for a in teams:
                if (a.team_label or "").strip().lower() == label and a.gouvernorat_code in (
                    None,
                    agent.gouvernorat_code,
                ):
                    found[a.id].add(subject_of(agent))
    # An archived or unknown group reaches nobody.
    return {i: frozenset(v) if i in audiences else frozenset() for i, v in found.items()}


def _uuid(value: str) -> uuid.UUID | None:
    try:
        return uuid.UUID(value)
    except ValueError:
        return None


async def load(session: AsyncSession, now: datetime) -> tuple[Rule, ...]:
    rows = list(
        await session.scalars(
            select(FeatureRule).where(
                FeatureRule.revoked_at.is_(None), or_(FeatureRule.ends_at.is_(None), FeatureRule.ends_at > now)
            )
        )
    )
    ids = {i for r in rows if r.target_kind in AUDIENCE_KINDS and (i := _uuid(r.target)) is not None}
    members = await members_of(session, ids)
    return tuple(
        _rule(
            r,
            members.get(_uuid(r.target) or uuid.UUID(int=0), frozenset())
            if r.target_kind in AUDIENCE_KINDS
            else frozenset(),
        )
        for r in rows
    )


async def rules_in_force() -> tuple[Rule, ...]:
    """Rules not revoked nor ended (the start is checked per request); read at most every few seconds."""
    global _cache
    if _cache is not None and time.monotonic() - _cache[0] < _TTL_S:
        return _cache[1]
    async with get_system_sessionmaker()() as session:
        rules = await load(session, datetime.now(UTC))
    _cache = (time.monotonic(), rules)
    return rules


# ---------------------------------------------------------------- deciding


def _admin(principal: Principal) -> bool:
    return principal.is_national and Role.SYSADMIN in principal.roles


# The ladder (2026-11-17): the lower the number, the stronger the rule.
LEVELS = ("user", "list", "team", "centre", "role_gouvernorat", "role", "everyone_gouvernorat", "everyone")


def level(principal: Principal, r: Rule) -> int | None:
    """The step of the ladder at which rule ``r`` reaches ``principal``, None when it does not reach it."""
    kind = r.target_kind
    if kind == "user":
        return 0 if r.target == principal.subject else None
    if kind in AUDIENCE_KINDS:
        return LEVELS.index(kind) if principal.subject in r.members else None
    if kind == "role":
        if r.target not in principal.roles:
            return None
        if r.gouvernorat_code is None:
            return 5
        return 4 if r.gouvernorat_code == principal.gouvernorat_code else None
    if kind == "everyone":
        if r.gouvernorat_code is None:
            return 7
        return 6 if r.gouvernorat_code == principal.gouvernorat_code else None
    return None


def _applying(principal: Principal, key: str, rules: Iterable[Rule], now: datetime) -> list[Rule]:
    """The rules of ``key`` that reach ``principal`` at the strongest step of the ladder that has any."""
    best: int | None = None
    found: list[Rule] = []
    for r in rules:
        if r.feature_key != key or not r.active(now):
            continue
        step = level(principal, r)
        if step is None:
            continue
        if best is None or step < best:
            best, found = step, [r]
        elif step == best:
            found.append(r)
    return found


def stopped(feature: Feature, rules: Iterable[Rule], now: datetime) -> Rule | None:
    """The rule stopping ``feature`` for everyone (a rule for everyone in every gouvernorat on a page, tab, button,
    system or axis): no account's own rule opens it again. On a finer element such a rule is a hiding the
    exceptions open."""
    if feature.kind in FINE_KINDS:
        return None
    return next(
        (
            r
            for r in rules
            if r.feature_key == feature.key
            and r.target_kind == "everyone"
            and r.gouvernorat_code is None
            and r.effect in ("hide", "suspend")
            and r.active(now)
        ),
        None,
    )


def state(principal: Principal, feature: Feature, rules: Iterable[Rule], now: datetime) -> State:
    level = {r.effect for r in _applying(principal, feature.key, rules, now)}
    if "hide" in level:
        return "hide"
    if "suspend" in level:
        return "suspend"
    return "grant" if level else None


def suspension(principal: Principal, system_key: str, rules: Iterable[Rule], now: datetime) -> dict[str, str] | None:
    """The administrator's message when the system is suspended for ``principal`` (and not hidden), else None."""
    applying = _applying(principal, registry.SYSTEM_PREFIX + system_key, rules, now)
    if any(r.effect == "hide" for r in applying):
        return None
    found = next((r for r in applying if r.effect == "suspend"), None)
    if found is None:
        return None
    return found.message or {"ar": "", "fr": "", "en": ""}


def ceiling(principal: Principal, feature: Feature) -> str | None:
    """Why a grant of ``feature`` cannot reach ``principal`` (the fixed security rules), or None."""
    if feature.act_as is None or "fixed" in feature.flags:
        return "fixed"
    if not principal.is_staff:
        return "not_staff"
    if principal.roles & TECHNICAL:
        # Technical accounts never receive operational rights (phase 9 §1).
        return "technical_account"
    if "personal" in feature.flags and principal.roles & NO_PERSONAL:
        return "personal_data"
    if "national" in feature.flags and not principal.is_national:
        return "national_scope"
    return None


def holds_by_default(principal: Principal, feature: Feature) -> bool:
    if dormant(feature):
        return False
    return not feature.roles or bool(principal.roles & feature.roles)


def dormant(feature: Feature) -> bool:
    """Held by nobody until granted (the dry run, L5a); a safety button is never dormant."""
    return "dormant" in feature.flags and "safety" not in feature.flags


def off_in(key: str, rules: Iterable[Rule], now: datetime) -> bool:
    """Feature ``key`` is stopped for everyone: a rule «hide» or «suspend» for everyone, in every gouvernorat, on it or
    on its page, its system or its axis (Yamen 2026-11-16: the axis stops everywhere, its background work too)."""
    keys = {f.key for f in registry.get().chain(key) if f.kind not in FINE_KINDS}
    return any(
        r.feature_key in keys
        and r.effect in ("hide", "suspend")
        and r.target_kind == "everyone"
        and r.gouvernorat_code is None
        and r.active(now)
        for r in rules
    )


async def off(key: str, now: datetime | None = None) -> bool:
    """For the background loops, the notifications and the decision engine: is this feature or axis stopped?"""
    return off_in(key, await rules_in_force(), now or datetime.now(UTC))


@dataclass(frozen=True, slots=True)
class Outcome:
    hidden: bool
    # The feature whose grant applies to this route, if any.
    granted: Feature | None


def decide(
    principal: Principal, chain: Sequence[Feature], method: str, rules: Iterable[Rule], now: datetime
) -> Outcome:
    rules = tuple(rules)
    if chain and "safety" in chain[0].flags:
        # Never hidden nor dormant: the handler checks who may press it (the stop of a dry run).
        return Outcome(False, None)
    granted: Feature | None = None
    for feature in chain:
        st = "hide" if stopped(feature, rules, now) is not None else state(principal, feature, rules, now)
        if st in ("hide", "suspend"):
            if chain[0].page in ADMIN_KEEPS and _admin(principal):
                continue
            return Outcome(True, None)
        if st == "grant" and granted is None and feature.kind not in FINE_KINDS and ceiling(principal, feature) is None:
            # A page grant opens its pages' reads; a write needs the grant of its button.
            if feature.kind != "page" or method not in WRITE_METHODS:
                granted = feature
    if granted is None and any(dormant(f) for f in chain):
        return Outcome(True, None)
    return Outcome(False, granted)


def elevate(principal: Principal, feature: Feature) -> Principal:
    assert feature.act_as is not None
    if feature.act_as in principal.roles:
        return principal
    return replace(principal, roles=principal.roles | {feature.act_as})


async def apply(principal: Principal, method: str, route_path: str | None) -> Principal:
    """Refuse a hidden route (403 feature_hidden) and lend the granted role on a granted one."""
    path = registry.relative(route_path) if route_path is not None else None
    if not principal.is_staff or path is None:
        return principal
    chain = registry.get().match(method, path)
    if not chain:
        return principal
    rules = await rules_in_force()
    if not rules and not any(dormant(f) for f in chain):
        return principal
    outcome = decide(principal, chain, method, rules, datetime.now(UTC))
    if outcome.hidden:
        from fastapi import HTTPException, status

        log.info("feature_hidden", feature=chain[0].key)
        raise HTTPException(status.HTTP_403_FORBIDDEN, FEATURE_HIDDEN)
    if outcome.granted is not None:
        return elevate(principal, outcome.granted)
    return principal


def _hidden_for(principal: Principal | None, chain: Sequence[Feature], method: str, rules: Iterable[Rule]) -> bool:
    if principal is None:
        rules = [r for r in rules if r.target_kind == "everyone"]
        return decide(Principal("", Realm.PUBLIC, frozenset()), chain, method, rules, datetime.now(UTC)).hidden
    return decide(principal, chain, method, rules, datetime.now(UTC)).hidden


async def guard(principal: Principal | None, method: str, route_path: str | None) -> None:
    """The citizen app and the portal (phase 5): a window the administrator closed answers 403 feature_hidden, to an
    anonymous caller too. Staff callers are decided by ``apply`` (their roles, the grants)."""
    if principal is not None and principal.is_staff:
        return
    path = registry.relative(route_path) if route_path is not None else None
    if path is None or registry.is_staff_path(path):
        return
    chain = registry.get().match(method, path)
    if not chain:
        return
    rules = await rules_in_force()
    if not rules:
        return
    if _hidden_for(principal, chain, method, rules):
        from fastapi import HTTPException, status

        log.info("feature_hidden", feature=chain[0].key)
        raise HTTPException(status.HTTP_403_FORBIDDEN, FEATURE_HIDDEN)


async def withheld(principal: Principal, key: str) -> bool:
    """A button of the citizen app or of the portal that a handler holds itself, when one route serves two buttons
    (قاعدة الأزرار, 2026-11-19): leaving an institution and removing a member of it share their route."""
    rules = await rules_in_force()
    return bool(rules) and _hidden_for(principal, registry.get().chain(key), "POST", rules)


async def hidden_keys(principal: Principal | None, surfaces: Iterable[str]) -> list[str]:
    """The features of the given groups hidden from the caller (the apps and the portal hide their windows)."""
    reg = registry.get()
    rules = await rules_in_force()
    groups = set(surfaces)
    out: list[str] = []
    for key in reg.order:
        f = reg.features[key]
        if f.group not in groups:
            continue
        chain = reg.chain(key)
        method = "POST" if f.kind == "button" else "GET"
        if principal is not None and principal.is_staff:
            hidden = decide(principal, chain, method, rules, datetime.now(UTC)).hidden
        else:
            hidden = _hidden_for(principal, chain, method, rules)
        if hidden:
            out.append(key)
    return out


@dataclass(frozen=True, slots=True)
class Effective:
    # Held through the account's roles (the routes' role checks; scope checks inside handlers still apply).
    default: bool
    hidden: bool
    # Granted by a rule that passes the ceiling; ``refused`` names the ceiling a grant rule hits.
    granted: bool
    refused: str | None

    @property
    def open(self) -> bool:
        return not self.hidden and (self.default or self.granted)


def effective(principal: Principal, rules: Iterable[Rule], now: datetime) -> dict[str, Effective]:
    """Every feature as it stands for ``principal``: for the dashboard's menu and buttons, and the preview."""
    rules = tuple(rules)
    reg = registry.get()
    out: dict[str, Effective] = {}
    for key in reg.order:
        f = reg.features[key]
        chain = reg.chain(key)
        hidden = decide(principal, chain, "POST" if f.kind == "button" else "GET", rules, now).hidden
        granted = state(principal, f, rules, now) == "grant"
        refused = ceiling(principal, f) if granted else None
        out[key] = Effective(holds_by_default(principal, f), hidden, granted and refused is None, refused)
    return out


async def granted(principal: Principal, key: str) -> bool:
    """A rule in force grants feature ``key`` (or its page, or its system) to ``principal``, within the ceiling.

    For the routes the administrator keeps by default and may lend (the inspections' bin, Yamen 2026-11-13)."""
    if not principal.is_staff:
        return False
    rules = await rules_in_force()
    if not rules:
        return False
    chain = registry.get().chain(key)
    outcome = decide(principal, chain, "POST" if chain[0].kind == "button" else "GET", rules, datetime.now(UTC))
    return not outcome.hidden and outcome.granted is not None


async def as_for(principal: Principal, key: str) -> Principal | None:
    """The principal as the routes of feature ``key`` see it: None when hidden, with the lent role when granted.

    For the ``can_*`` flags an answer computes for its buttons, so a granted button shows and a hidden one does not."""
    if not principal.is_staff:
        return principal
    reg = registry.get()
    chain = reg.chain(key)
    rules = await rules_in_force()
    if not rules and not any(dormant(f) for f in chain):
        return principal
    outcome = decide(principal, chain, "POST" if chain[0].kind == "button" else "GET", rules, datetime.now(UTC))
    if outcome.hidden:
        return None
    return elevate(principal, outcome.granted) if outcome.granted is not None else principal


# ---------------------------------------------------------------- the finer elements and «who sees what» (2026-11-17)


async def visible(principal: Principal, key: str) -> bool:
    """A finer element (a column, a card, a list item) not hidden from a staff ``principal``; the handler that sends it
    leaves it out otherwise. Callers outside the staff realm are not concerned."""
    if not principal.is_staff:
        return True
    rules = await rules_in_force()
    if not rules:
        return True
    return not decide(principal, registry.get().chain(key), "GET", rules, datetime.now(UTC)).hidden


async def hidden_values(principal: Principal, list_key: str) -> frozenset[str]:
    """The values of a list (``report_category``, ``org_kind``) hidden from a staff ``principal``."""
    if not principal.is_staff:
        return frozenset()
    rules = await rules_in_force()
    if not rules:
        return frozenset()
    reg = registry.get()
    now = datetime.now(UTC)
    return frozenset(
        f.value
        for f in reg.items(list_key)
        if f.value is not None and decide(principal, reg.chain(f.key), "GET", rules, now).hidden
    )


Cause = Literal["safety", "admin_keeps", "stopped", "rule", "dormant", "default", "not_held", "ceiling"]


@dataclass(frozen=True, slots=True)
class Why:
    """Why ``key`` shows or not for an account: the deciding rule, its step of the ladder and where it sits."""

    key: str
    visible: bool
    cause: Cause
    # The feature of the chain the deciding rule is on (the element itself, its page, its system or its axis).
    on: str | None = None
    rule_id: uuid.UUID | None = None
    level: str | None = None
    effect: str | None = None
    # Two rules of opposite effects on the same step: the hiding won (shown by «who sees what»).
    conflict: bool = False


def explain(principal: Principal, key: str, rules: Iterable[Rule], now: datetime) -> Why:
    rules = tuple(rules)
    reg = registry.get()
    chain = reg.chain(key)
    first = chain[0]
    if "safety" in first.flags:
        return Why(key, True, "safety")
    grant: tuple[Feature, Rule, int] | None = None
    for feature in chain:
        stop = stopped(feature, rules, now)
        applying = _applying(principal, feature.key, rules, now)
        effects = {r.effect for r in applying}
        if stop is not None or effects & {"hide", "suspend"}:
            if first.page in ADMIN_KEEPS and _admin(principal):
                return Why(key, True, "admin_keeps", feature.key)
            if stop is not None:
                return Why(key, False, "stopped", feature.key, stop.id, "everyone", stop.effect)
            rule = next(r for r in applying if r.effect in ("hide", "suspend"))
            step = level(principal, rule)
            return Why(
                key,
                False,
                "rule",
                feature.key,
                rule.id,
                LEVELS[step] if step is not None else None,
                rule.effect,
                conflict="grant" in effects,
            )
        if "grant" in effects and grant is None:
            rule = next(r for r in applying if r.effect == "grant")
            grant = (feature, rule, level(principal, rule) or 0)
    if grant is None and any(dormant(f) for f in chain):
        return Why(key, False, "dormant", next(f.key for f in chain if dormant(f)))
    held_by = reg.features[first.page] if first.kind in FINE_KINDS else first
    if grant is not None:
        feature, rule, step = grant
        # A finer element is shown by its grant (its page, when hidden, has answered above).
        if holds_by_default(principal, held_by) or feature.kind in FINE_KINDS or ceiling(principal, feature) is None:
            return Why(key, True, "rule", feature.key, rule.id, LEVELS[step], "grant")
        return Why(key, False, "ceiling", feature.key, rule.id, LEVELS[step], "grant")
    if holds_by_default(principal, held_by):
        return Why(key, True, "default")
    return Why(key, False, "not_held")
