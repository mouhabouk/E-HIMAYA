"""The partner bodies a recommendation or decision reaches (0148).

A directive is for the rooms only (as before), for all the bodies, or for listed bodies (optionally a sub-unit of
each). The server filters: a body is given the directives for all and its own, never another body's.
"""

import uuid

from fastapi import status
from sqlalchemy import ColumnElement, and_, exists, func, literal, or_, select, true
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal
from app.modules.audit import service as audit
from app.modules.crisis import schemas
from app.modules.crisis.models import Axis, Directive, DirectiveEvent, DirectiveTarget
from app.modules.crisis.service import codes_of, conflict, error, not_found, now, set_directive_status
from app.modules.liaison.models import Body


async def check_targets(session: AsyncSession, body: schemas.DirectiveIn) -> list[schemas.TargetIn]:
    """Listed bodies go with the audience "listed" only: at least one, each an active body, once."""
    if body.bodies_audience != "listed":
        if body.targets:
            raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "targets_need_listed_audience")
        return []
    if not body.targets:
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "targets_required")
    ids = [t.body_id for t in body.targets]
    if len(set(ids)) != len(ids):
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "duplicate_target")
    query = select(Body.id).where(Body.id.in_(ids), Body.status == "active")
    if set(await session.scalars(query)) != set(ids):
        raise error(status.HTTP_422_UNPROCESSABLE_CONTENT, "unknown_body")
    return body.targets


async def record(
    session: AsyncSession,
    principal: Principal,
    axis: Axis,
    directive: Directive,
    body_id: uuid.UUID,
    body: schemas.TargetStatusIn,
) -> None:
    """A body's receipt or execution, recorded by the room after the call (or by the body itself)."""
    if axis.status != "open":
        raise conflict("axis_closed")
    if directive.overridden_by is not None:
        raise conflict("directive_overridden")
    if directive.bodies_audience == "none":
        raise conflict("not_for_bodies")
    partner = await session.get(Body, body_id)
    if partner is None:
        raise not_found("body_not_found")
    target = await session.get(DirectiveTarget, (directive.id, body_id), with_for_update=True)
    if target is None:
        if directive.bodies_audience == "listed":
            raise not_found("target_not_found")
        if partner.gouvernorat_code is not None and partner.gouvernorat_code not in await codes_of(session, axis):
            raise not_found("target_not_found")
        target = DirectiveTarget(directive_id=directive.id, body_id=body_id, axis_id=axis.id, listed=False)
        session.add(target)
    at = now()
    target.status, target.status_reason, target.channel = body.status, body.reason or None, body.channel
    target.updated_by, target.updated_by_name, target.updated_at = (
        audit.actor_of(principal),
        audit.name_of(principal),
        at,
    )
    session.add(
        DirectiveEvent(
            directive_id=directive.id,
            axis_id=axis.id,
            status=body.status,
            reason=body.reason or None,
            by_actor=audit.actor_of(principal),
            by_name=audit.name_of(principal),
            at=at,
            body_id=body_id,
        )
    )
    await session.flush()
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="crisis.directive_body_status",
        target=str(directive.id),
        details={"body_id": str(body_id), "status": body.status, "channel": body.channel},
    )
    await _done_by_all(session, axis, directive)


async def _done_by_all(session: AsyncSession, axis: Axis, directive: Directive) -> None:
    """A decision addressed to listed bodies is carried out once every one of them recorded «done» (Yamen
    2026-12-05, Greater Tunis exercise: the bodies had done everything and the crisis summary still read «0 / 2»).
    The directive moves to «done» as the system, on its own timeline, the register and the figures following."""
    if directive.bodies_audience != "listed" or directive.status in ("done", "failed"):
        return
    statuses = list(
        await session.scalars(
            select(DirectiveTarget.status).where(DirectiveTarget.directive_id == directive.id, DirectiveTarget.listed)
        )
    )
    if statuses and all(s == "done" for s in statuses):
        await set_directive_status(session, None, axis, directive, "done", "نفّذته كل الجهات الموجّه إليها")


def concerns(gouvernorat_code: int | None) -> ColumnElement[bool]:
    """A directive for all the bodies is for the bodies the crisis concerns: the national bodies, and the regional
    bodies of the gouvernorats of its axis (its own, or its sub-axes' for a national root). Greater Tunis exercise
    (2026-12-05): the regional health directorate of Sfax was rung, and given the decisions, of a flood in Greater
    Tunis it has no part in."""
    if gouvernorat_code is None:
        return true()
    return literal(gouvernorat_code) == func.any(func.crisis.axis_gouvernorats(Directive.axis_id))


def for_body(body_id: uuid.UUID, gouvernorat_code: int | None = None) -> ColumnElement[bool]:
    """The directives a body is given: those for all the bodies its crisis concerns, and those that list it."""
    listed = exists().where(DirectiveTarget.directive_id == Directive.id, DirectiveTarget.body_id == body_id)
    return or_(and_(Directive.bodies_audience == "all", concerns(gouvernorat_code)), listed)
