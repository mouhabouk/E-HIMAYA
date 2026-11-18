"""The live path of the data sync: every second, what changed in the traceability goes out as one ``data.changed``
event on the outbox, so it reaches every open dashboard and centre screen through the live channel within seconds
(``reports/live.py`` routes it to the rooms of its gouvernorats). The loop keeps its cursor in memory: started again,
it follows from now, and the screens reload what they show when their channel reconnects."""

import asyncio

import structlog
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.events import emit
from app.modules.sync import domain, feed

log = structlog.get_logger()

EVERY_S = 1.0
# Items per event: a bulk change (an import of a whole layer) is sent as its layers, not as thousands of places.
EVENT_ITEMS = 200


def compact(items: list[domain.Item]) -> list[domain.Item]:
    """One item per changed row (its latest), and a layer whose places changed by the hundred becomes one item."""
    latest: dict[tuple[str, str], domain.Item] = {}
    for item in items:
        latest[(item.kind, item.id)] = item
    rows = list(latest.values())
    if len(rows) <= EVENT_ITEMS:
        return rows
    by_layer: dict[str, domain.Item] = {}
    for item in rows:
        if item.kind == "layer_feature" and item.layer:
            by_layer[item.layer] = item.model_copy(update={"kind": "layer", "id": item.layer, "fields": []})
        else:
            by_layer.setdefault(f"{item.kind}:{item.id}", item)
    return list(by_layer.values())[:EVENT_ITEMS]


Sent = set[tuple[str, int]]


async def step(
    sessionmaker: async_sessionmaker[AsyncSession], cursor: tuple[int, int], sent: Sent
) -> tuple[tuple[int, int], Sent]:
    """One pass: the items after ``cursor`` not sent yet go out as one event; the next cursor and what was sent."""
    async with sessionmaker() as session:
        items, nxt = await feed.since(session, cursor)
        # The journal part of the cursor stays behind the newest rows: what was already sent is not sent again.
        fresh = [i for i in items if (i.source, i.seq) not in sent]
        if fresh:
            out = compact(fresh)
            await emit(
                session,
                domain.EVENT,
                {
                    "items": [i.model_dump(mode="json") for i in out],
                    "gouvernorat_codes": domain.gouvernorat_codes(out),
                },
            )
            await session.commit()
    kept = {k for k in sent if (k[0] == "journal" and k[1] > nxt[0]) or (k[0] == "log" and k[1] > nxt[1])}
    return nxt, kept | {(i.source, i.seq) for i in items}


async def sync_forever(sessionmaker: async_sessionmaker[AsyncSession]) -> None:
    async with sessionmaker() as session:
        cursor = await feed.head(session)
    sent: Sent = set()
    while True:
        try:
            cursor, sent = await step(sessionmaker, cursor, sent)
        except asyncio.CancelledError:
            raise
        except Exception:
            log.exception("sync.tick_failed")
        await asyncio.sleep(EVERY_S)
