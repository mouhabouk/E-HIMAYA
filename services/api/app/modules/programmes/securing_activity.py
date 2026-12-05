"""A securing is an activity of the programme (self-audit on duplication, item 10, Yamen 2026-12-05).

A drill, a preventive presence or an awareness seminar secured by the room is the «exercise», «prevention visit» or
«awareness» activity of the gouvernorat's programme (``sched.item.securing_id``, migration 0160), never a second one:

* made or changed, the securing links the activity the room named, else the one activity of the same day and kind not
  linked yet, else creates its activity in the programme that covers its day (a draft or returned one first, then an
  approved one); with no programme on that day it stays outside the programmes until one covers it;
* the securing is the source: the activity follows its title, day, hours, place and status (planned, in progress,
  done when closed, cancelled with its reason), and the programme no longer edits, removes or follows it by hand.
"""

import uuid
from datetime import datetime

from fastapi import HTTPException, status
from sqlalchemy import case, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.programmes.securing_models import Securing, SecuringType
from app.modules.schedule import domain as sched_domain
from app.modules.schedule.models import Item, Period

#: The programme's activity of each base kind of securing.
ACTIVITY_OF: dict[str, str] = {"drill": "exercise", "presence": "prevention_visit", "seminar": "awareness"}
#: The programme's status of each status of a securing.
STATUS_OF: dict[str, str] = {"planned": "planned", "running": "in_progress", "closed": "done", "cancelled": "cancelled"}
#: What the programme no longer writes on an activity a securing holds.
FOLLOWED = ("activity", "title", "on_date", "starts_at", "ends_at", "place")


def follows_securing() -> HTTPException:
    return HTTPException(status.HTTP_409_CONFLICT, "follows_securing")


def _local(at: datetime) -> datetime:
    return at.astimezone(sched_domain.TUNIS)


def _apply(item: Item, x: Securing, activity: str) -> None:
    start, end = _local(x.starts_at), _local(x.ends_at)
    item.activity = activity
    item.title = x.title[:200]
    item.on_date = start.date()
    item.starts_at = start.time().replace(second=0, microsecond=0)
    item.ends_at = end.time().replace(second=0, microsecond=0) if end.date() == start.date() else None
    item.place = x.place_name or ""
    wanted = STATUS_OF.get(x.status, "planned")
    if wanted == "planned":
        if item.status_manual:
            item.status, item.status_manual, item.status_reason = "planned", False, None
    elif item.status != wanted:
        item.status, item.status_manual = wanted, True
        item.status_reason = x.cancel_reason if wanted == "cancelled" else None
        item.status_by_name, item.status_at = x.closed_by_name or x.created_by_name, datetime.now(sched_domain.TUNIS)


async def linked(session: AsyncSession, securing_id: uuid.UUID) -> Item | None:
    return await session.scalar(select(Item).where(Item.securing_id == securing_id))


async def _covering_period(session: AsyncSession, code: int, day: object) -> Period | None:
    editable_first = case((Period.status.in_(sched_domain.EDITABLE), 0), else_=1)
    span_order = case((Period.span == "day", 0), (Period.span == "week", 1), else_=2)
    return await session.scalar(
        select(Period)
        .where(
            Period.gouvernorat_code == code,
            Period.starts_on <= day,
            Period.ends_on >= day,
            Period.status.in_((*sched_domain.EDITABLE, "approved")),
        )
        .order_by(editable_first, span_order, Period.starts_on.desc())
        .limit(1)
    )


async def attach(
    session: AsyncSession, x: Securing, t: SecuringType, item_id: uuid.UUID | None = None, *, by: str | None = None
) -> Item | None:
    """Links (or creates) the programme's activity of a securing and makes it follow the securing."""
    activity = ACTIVITY_OF.get(t.base)
    if activity is None:
        return None
    item = await linked(session, x.id)
    if item is None and item_id is not None:
        item = await session.get(Item, item_id, with_for_update=True)
        if item is None:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "item_not_found")
        if item.gouvernorat_code != x.gouvernorat_code:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
        if item.securing_id is not None:
            raise HTTPException(status.HTTP_409_CONFLICT, "item_already_secured")
        if item.activity != activity:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "item_kind_mismatch")
    if item is None:
        day = _local(x.starts_at).date()
        same = list(
            await session.scalars(
                select(Item)
                .where(
                    Item.gouvernorat_code == x.gouvernorat_code,
                    Item.activity == activity,
                    Item.on_date == day,
                    Item.securing_id.is_(None),
                )
                .limit(2)
            )
        )
        if len(same) == 1:
            item = same[0]
    if item is None:
        period = await _covering_period(session, x.gouvernorat_code, _local(x.starts_at).date())
        if period is None:
            return None
        item = Item(
            period_id=period.id,
            gouvernorat_code=x.gouvernorat_code,
            status="planned",
            notes=f"تأمين {x.ref}",
            created_by_name=by or x.created_by_name,
        )
        session.add(item)
    item.securing_id = x.id
    _apply(item, x, activity)
    item.updated_at = datetime.now(sched_domain.TUNIS)
    await session.flush()
    return item


async def follow(session: AsyncSession, x: Securing, t: SecuringType, *, by: str | None = None) -> Item | None:
    """After any change of a securing: its activity follows it (and is found or made if it had none)."""
    return await attach(session, x, t, by=by)


async def securing_refs(session: AsyncSession, ids: set[uuid.UUID]) -> dict[uuid.UUID, str]:
    """The references of the securings some activities are, for the programme's screens."""
    if not ids:
        return {}
    rows = await session.execute(select(Securing.id, Securing.ref).where(Securing.id.in_(ids)))
    return {r[0]: r[1] for r in rows.all()}
