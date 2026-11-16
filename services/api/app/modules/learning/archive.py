"""The trial space of the training centre: the Office's own archive of intervention photos and videos (Yamen
2026-11-16, docs/learning.md §7). No training happens here.

1. **Bring the material in.** The administrator opens a batch for one intervention: which training it serves (fire
   and smoke, or victims), its kind of material (photos or videos; for videos, a frame every 1 or 2 s for the
   trainer), and the reference of the Office's written consent. Files come from the browser (a few hundred, for a
   trial) or from a folder of the GPU machine (``services/vision/training/archive_import.py``, one sub-folder per
   intervention). Each file is checked from its bytes and kept in the on-premises object store under ``archive/``;
   the same file (same SHA-256) is never brought twice.
2. **Draw a sample.** A sample of a chosen size is drawn evenly across the interventions (at most N files of one
   intervention), so that one incident does not fill it. The side of an intervention (train or held-out) is fixed
   from a hash of its batch, so one incident never straddles the two.
3. **Hand it to the trainer.** The sample's manifest (short-lived links, the side and the intervention of each file)
   is what the GPU machine pre-labels and the people correct; it never leaves the platform.

The images are never shown here: the space gives counts only (victims' photos, law 2004-63).
"""

import hashlib
import random
import uuid
from datetime import UTC, date, datetime
from typing import Any

from fastapi import HTTPException, status
from sqlalchemy import func, select, update
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.storage import get_store
from app.modules.audit import service as audit
from app.modules.learning.models import ArchiveBatch, ArchiveItem
from app.modules.learning.samples import split_of
from app.modules.reports import sniff

TASKS = ("fire_smoke", "victims")
KINDS = ("image", "video")
TYPES: dict[str, frozenset[str]] = {
    "image": frozenset({"image/jpeg", "image/png", "image/webp"}),
    "video": frozenset({"video/mp4", "video/quicktime", "video/webm", "video/3gpp"}),
}
# A browser upload is read whole; larger files come through the folder importer, which sends them the same way.
MAX_BYTES = {"image": 25 * 1024 * 1024, "video": 300 * 1024 * 1024}
MAX_ITEMS_PER_BATCH = 5000
SAMPLE_MAX = 5000
PER_INTERVENTION_MAX = 500
MANIFEST_LINK_S = 6 * 3600


def side_of(batch_id: uuid.UUID) -> str:
    """Train or held-out for a whole intervention (one in five held out, fixed from its id)."""
    return split_of(f"archive:{batch_id}")


def _batch_out(batch: ArchiveBatch, items: int, size: int, sampled: int) -> dict[str, Any]:
    return {
        "id": str(batch.id),
        "task": batch.task,
        "media_kind": batch.media_kind,
        "intervention": batch.intervention,
        "occurred_on": batch.occurred_on.isoformat() if batch.occurred_on else None,
        "gouvernorat_code": batch.gouvernorat_code,
        "consent_ref": batch.consent_ref,
        "frame_every_s": batch.frame_every_s,
        "simulated": batch.simulated,
        "side": side_of(batch.id),
        "items": items,
        "bytes": size,
        "sampled": sampled,
        "created_by_name": batch.created_by_name,
        "created_at": batch.created_at.isoformat(),
    }


async def overview(session: AsyncSession) -> dict[str, Any]:
    """Every batch with its counts, and per training the totals and the sample's two sides."""
    counts = (
        select(
            ArchiveItem.batch_id,
            func.count().label("n_files"),
            func.coalesce(func.sum(ArchiveItem.bytes), 0).label("bytes"),
            func.count().filter(ArchiveItem.in_sample).label("sampled"),
        )
        .group_by(ArchiveItem.batch_id)
        .subquery()
    )
    rows = (
        await session.execute(
            select(ArchiveBatch, counts.c.n_files, counts.c.bytes, counts.c.sampled)
            .outerjoin(counts, counts.c.batch_id == ArchiveBatch.id)
            .order_by(ArchiveBatch.created_at.desc())
        )
    ).all()
    batches = [_batch_out(b, int(n or 0), int(s or 0), int(k or 0)) for b, n, s, k in rows]
    totals: dict[str, dict[str, int]] = {}
    for task in TASKS:
        mine = [b for b in batches if b["task"] == task]
        totals[task] = {
            "interventions": len(mine),
            "images": sum(b["items"] for b in mine if b["media_kind"] == "image"),
            "videos": sum(b["items"] for b in mine if b["media_kind"] == "video"),
            "sampled": sum(b["sampled"] for b in mine),
            "sampled_train": sum(b["sampled"] for b in mine if b["side"] == "train"),
            "sampled_heldout": sum(b["sampled"] for b in mine if b["side"] == "heldout"),
            "sampled_interventions": sum(1 for b in mine if b["sampled"]),
        }
    return {
        "batches": batches,
        "totals": totals,
        "limits": {
            "types": {k: sorted(v) for k, v in TYPES.items()},
            "max_bytes": MAX_BYTES,
            "sample_max": SAMPLE_MAX,
            "per_intervention_max": PER_INTERVENTION_MAX,
        },
    }


async def create_batch(
    session: AsyncSession,
    *,
    task: str,
    media_kind: str,
    intervention: str,
    consent_ref: str,
    occurred_on: date | None,
    gouvernorat_code: int | None,
    frame_every_s: int | None,
    simulated: bool,
    actor: str,
    actor_name: str,
) -> ArchiveBatch:
    if media_kind == "video" and frame_every_s is None:
        frame_every_s = 1
    if media_kind == "image":
        frame_every_s = None
    batch = ArchiveBatch(
        task=task,
        media_kind=media_kind,
        intervention=intervention.strip(),
        consent_ref=consent_ref.strip(),
        occurred_on=occurred_on,
        gouvernorat_code=gouvernorat_code,
        frame_every_s=frame_every_s,
        simulated=simulated,
        created_by=actor,
        created_by_name=actor_name,
        created_at=datetime.now(UTC),
    )
    session.add(batch)
    await session.flush()
    await audit.record(
        session,
        actor=actor,
        action="learning.archive.batch",
        target=f"archive:{batch.id}",
        details={"task": task, "media_kind": media_kind, "consent_ref": batch.consent_ref, "simulated": simulated},
    )
    return batch


async def _batch(session: AsyncSession, batch_id: uuid.UUID) -> ArchiveBatch:
    batch = await session.get(ArchiveBatch, batch_id)
    if batch is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    return batch


async def add_file(session: AsyncSession, batch_id: uuid.UUID, content_type: str, data: bytes) -> dict[str, Any]:
    """One file of a batch, checked from its bytes; ``duplicate`` when the archive already holds the same file."""
    batch = await _batch(session, batch_id)
    if content_type not in TYPES[batch.media_kind]:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type")
    if not data:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "empty_file")
    if len(data) > MAX_BYTES[batch.media_kind]:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "media_too_large")
    if sniff.verify(content_type, data[: sniff.HEAD_BYTES]).reason is not None:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "type_mismatch")
    digest = hashlib.sha256(data).hexdigest()
    known = await session.scalar(select(ArchiveItem.id).where(ArchiveItem.sha256 == digest))
    if known is not None:
        return {"status": "duplicate", "id": str(known)}
    held = await session.scalar(select(func.count()).where(ArchiveItem.batch_id == batch.id))
    if (held or 0) >= MAX_ITEMS_PER_BATCH:
        raise HTTPException(status.HTTP_409_CONFLICT, "batch_full")
    key = f"archive/{batch.task}/{batch.id}/{uuid.uuid4().hex}{sniff.EXTENSIONS.get(content_type, '')}"
    await get_store().put(key, data, content_type)
    item = ArchiveItem(batch_id=batch.id, object_key=key, content_type=content_type, bytes=len(data), sha256=digest)
    session.add(item)
    await session.flush()
    return {"status": "added", "id": str(item.id)}


async def delete_batch(session: AsyncSession, batch_id: uuid.UUID, actor: str) -> int:
    """A batch and its files, from the store too (the Office withdraws an intervention)."""
    batch = await _batch(session, batch_id)
    keys = list(await session.scalars(select(ArchiveItem.object_key).where(ArchiveItem.batch_id == batch.id)))
    await session.delete(batch)
    await session.flush()
    await get_store().delete(*keys)
    await audit.record(
        session,
        actor=actor,
        action="learning.archive.delete",
        target=f"archive:{batch_id}",
        details={"task": batch.task, "files": len(keys)},
    )
    return len(keys)


def plan_sample(
    pools: dict[uuid.UUID, list[uuid.UUID]], caps: dict[uuid.UUID, int], wanted: int, seed: int
) -> list[uuid.UUID]:
    """Round robin across the interventions (in a random order), each under its cap, so no incident fills the sample."""
    rng = random.Random(seed)  # noqa: S311 - a sample, not a secret
    queues = {
        key: rng.sample(sorted(ids), min(len(ids), caps.get(key, 0)))
        for key, ids in sorted(pools.items())
        if ids and caps.get(key, 0) > 0
    }
    order = list(queues)
    rng.shuffle(order)
    picked: list[uuid.UUID] = []
    while len(picked) < wanted and order:
        for key in list(order):
            if len(picked) >= wanted:
                break
            if queues[key]:
                picked.append(queues[key].pop())
            if not queues[key]:
                order.remove(key)
    return picked


async def draw_sample(
    session: AsyncSession, task: str, size: int, per_intervention: int, actor: str, seed: int | None = None
) -> dict[str, Any]:
    """Brings the sample of ``task`` up to ``size`` files (it only grows; ``reset_sample`` empties it)."""
    rows = (
        await session.execute(
            select(ArchiveItem.id, ArchiveItem.batch_id, ArchiveItem.in_sample)
            .join(ArchiveBatch, ArchiveBatch.id == ArchiveItem.batch_id)
            .where(ArchiveBatch.task == task)
        )
    ).all()
    current = sum(1 for _, _, in_sample in rows if in_sample)
    already: dict[uuid.UUID, int] = {}
    pools: dict[uuid.UUID, list[uuid.UUID]] = {}
    for item_id, batch_id, in_sample in rows:
        if in_sample:
            already[batch_id] = already.get(batch_id, 0) + 1
        else:
            pools.setdefault(batch_id, []).append(item_id)
    # An intervention already in the sample only adds what it has left under the cap.
    caps = {b: per_intervention - already.get(b, 0) for b in pools}
    rng_seed = seed if seed is not None else random.SystemRandom().randrange(2**31)
    picked = plan_sample(pools, caps, max(0, size - current), rng_seed)
    if picked:
        await session.execute(
            update(ArchiveItem).where(ArchiveItem.id.in_(picked)).values(in_sample=True, sampled_at=datetime.now(UTC))
        )
    await audit.record(
        session,
        actor=actor,
        action="learning.archive.sample",
        target=f"archive-sample:{task}",
        details={"size": size, "per_intervention": per_intervention, "added": len(picked)},
    )
    return {"task": task, "added": len(picked), "sampled": current + len(picked), "available": len(rows)}


async def reset_sample(session: AsyncSession, task: str, actor: str) -> int:
    batches = select(ArchiveBatch.id).where(ArchiveBatch.task == task)
    result = await session.execute(
        update(ArchiveItem)
        .where(ArchiveItem.batch_id.in_(batches), ArchiveItem.in_sample)
        .values(in_sample=False, sampled_at=None)
    )
    cleared = int(getattr(result, "rowcount", 0) or 0)
    await audit.record(
        session,
        actor=actor,
        action="learning.archive.reset",
        target=f"archive-sample:{task}",
        details={"cleared": cleared},
    )
    return cleared


async def manifest(session: AsyncSession, task: str, actor: str) -> dict[str, Any]:
    """The sample for the GPU machine: short-lived links, the side and the intervention of every file."""
    rows = (
        await session.execute(
            select(ArchiveItem, ArchiveBatch)
            .join(ArchiveBatch, ArchiveBatch.id == ArchiveItem.batch_id)
            .where(ArchiveBatch.task == task, ArchiveItem.in_sample)
            .order_by(ArchiveBatch.created_at, ArchiveItem.created_at)
        )
    ).all()
    store = get_store()
    files = [
        {
            "id": str(item.id),
            "url": store.presign_get(item.object_key, expires_s=MANIFEST_LINK_S, internal=True),
            "kind": batch.media_kind,
            "content_type": item.content_type,
            "sha256": item.sha256,
            "group": str(batch.id),
            "intervention": batch.intervention,
            "side": side_of(batch.id),
            "frame_every_s": batch.frame_every_s,
            "simulated": batch.simulated,
        }
        for item, batch in rows
    ]
    await audit.record(
        session, actor=actor, action="learning.export", target=f"archive-sample:{task}", details={"files": len(files)}
    )
    return {
        "task": task,
        "files": len(files),
        "train": sum(1 for f in files if f["side"] == "train"),
        "heldout": sum(1 for f in files if f["side"] == "heldout"),
        "interventions": len({f["group"] for f in files}),
        "manifest": files,
    }
