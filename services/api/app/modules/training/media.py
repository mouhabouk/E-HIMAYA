"""Short videos and PDF files of the training library through tus (OS16, additions/40-staff-training).

The tusd hooks (``reports.uploads``) hand the uploads whose metadata says ``target=training_media`` to this module.
An upload becomes usable once the server has re-read the object and found the SHA-256 the dashboard declared
(``uploading`` → ``verifying`` → ``processing`` → ``ready``). A video then gets a light copy for the phones and a
thumbnail when ``ffmpeg`` is on the server; without it, the phones download the original.
"""

import asyncio
import hmac
import re
import shutil
import tempfile
import uuid
from pathlib import Path
from typing import Any

import structlog
from fastapi import HTTPException, status
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession, async_sessionmaker

from app.core.security import Principal, Role
from app.core.storage import ObjectStore
from app.modules.audit import service as audit
from app.modules.features import service as features
from app.modules.training import domain
from app.modules.training.models import Media, Topic

log = structlog.get_logger(__name__)
TARGET = "training_media"
OBJECT_PREFIX = "training/"
_SHA256 = re.compile(r"^[0-9a-f]{64}$")
TRAINER_ROLES = frozenset({Role.PERSONNEL_OFFICER})


async def may_upload(principal: Principal) -> Principal | None:
    """The principal as the upload button sees it (granted to the training team, hidden from some), or None."""
    acting = await features.as_for(principal, "training.upload")
    if acting is None or not acting.roles & TRAINER_ROLES:
        return None
    return acting


async def pre_create(
    session: AsyncSession, upload: dict[str, Any], meta: dict[str, str], principal: Principal | None
) -> dict[str, Any]:
    """Authorize an upload and register the media. Raises HTTPException with the client's error code."""
    if principal is None or not principal.is_staff:
        raise HTTPException(status.HTTP_401_UNAUTHORIZED, "authentication_required")
    acting = await may_upload(principal)
    if acting is None:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "insufficient_role")
    kind, filetype, sha256 = meta.get("kind", ""), meta.get("filetype", ""), meta.get("sha256", "").lower()
    size: int = upload["Size"]
    if kind not in domain.MEDIA_TYPES or filetype not in domain.MEDIA_TYPES[kind]:
        raise HTTPException(status.HTTP_415_UNSUPPORTED_MEDIA_TYPE, "unsupported_media_type")
    if size > domain.MEDIA_MAX_BYTES[kind]:
        raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "media_too_large")
    if not _SHA256.match(sha256):
        raise HTTPException(status.HTTP_400_BAD_REQUEST, "invalid_sha256")
    title = (meta.get("title") or meta.get("filename") or "").strip()[:200]
    if len(title) < 3:
        title = "فيديو" if kind == "video" else "ملف PDF"
    replaces: Media | None = None
    if meta.get("replaces_id"):
        try:
            replaces = await session.get(Media, uuid.UUID(meta["replaces_id"]))
        except ValueError:
            replaces = None
        if replaces is None or replaces.kind != kind:
            raise HTTPException(status.HTTP_404_NOT_FOUND, "media_not_found")
    gouvernorat = None if acting.is_national else acting.gouvernorat_code
    if replaces is not None:
        if not acting.is_national and replaces.gouvernorat_code != acting.gouvernorat_code:
            raise HTTPException(status.HTTP_403_FORBIDDEN, "out_of_scope")
        gouvernorat = replaces.gouvernorat_code
    topics: list[uuid.UUID] = []
    if replaces is None and (wanted := _topics(meta.get("topic_ids", ""))):
        topics = list(await session.scalars(select(Topic.id).where(Topic.id.in_(wanted))))
    upload_id = uuid.uuid4().hex
    media = Media(
        gouvernorat_code=gouvernorat,
        kind=kind,
        title=replaces.title if replaces else title,
        skill_keys=list(replaces.skill_keys) if replaces else [],
        kind_keys=list(replaces.kind_keys) if replaces else [],
        topic_ids=list(replaces.topic_ids) if replaces else topics,
        upload_id=upload_id,
        object_key=f"{OBJECT_PREFIX}{upload_id}",
        content_type=filetype,
        sha256=sha256,
        bytes=size,
        version=(replaces.version + 1) if replaces else 1,
        replaces_id=replaces.id if replaces else None,
        chapters=list(replaces.chapters) if replaces else [],
        created_by=audit.actor_of(principal),
        created_by_name=audit.name_of(principal),
    )
    session.add(media)
    await session.commit()
    return {
        "ChangeFileInfo": {
            "ID": upload_id,
            "MetaData": {
                "target": TARGET,
                "media_id": str(media.id),
                "kind": kind,
                "filetype": filetype,
                "sha256": sha256,
            },
        }
    }


def _topics(raw: str) -> list[uuid.UUID]:
    """The axes chosen on the upload form (comma separated ids); unknown ones are dropped when the media is edited."""
    out: list[uuid.UUID] = []
    for part in raw.split(",")[:8]:
        try:
            out.append(uuid.UUID(part.strip()))
        except ValueError:
            continue
    return out


async def by_upload(session: AsyncSession, upload_id: str) -> Media | None:
    return await session.scalar(select(Media).where(Media.upload_id == upload_id).with_for_update())


async def post_finish(session: AsyncSession, upload_id: str, storage_key: str | None) -> bool:
    media = await by_upload(session, upload_id)
    if media is None:
        return False
    if media.state == "uploading":
        if storage_key:
            media.object_key = storage_key
        media.state = "verifying"
        await session.commit()
    return True


async def post_terminate(session: AsyncSession, upload_id: str) -> bool:
    media = await by_upload(session, upload_id)
    if media is None:
        return False
    if media.state == "uploading":
        media.state = "rejected"
        await session.commit()
    return True


# ---------------------------------------------------------------- after the upload


def _ffmpeg() -> str | None:
    return shutil.which("ffmpeg")


async def _run(*args: str) -> tuple[int, bytes]:
    proc = await asyncio.create_subprocess_exec(*args, stdout=asyncio.subprocess.PIPE, stderr=asyncio.subprocess.PIPE)
    out, err = await proc.communicate()
    return proc.returncode or 0, out + err


async def _video_copy(store: ObjectStore, media: Media) -> None:
    """The phones' copy (480p H.264, AAC) and a thumbnail; the duration read on the way. Best effort."""
    ffmpeg = _ffmpeg()
    if ffmpeg is None or media.object_key is None:
        return
    source = store.presign_get(media.object_key, expires_s=3600, internal=True)
    with tempfile.TemporaryDirectory() as tmp:
        mobile, thumb = Path(tmp) / "mobile.mp4", Path(tmp) / "thumb.jpg"
        code, output = await _run(
            ffmpeg,
            "-nostdin",
            "-y",
            "-i",
            source,
            "-vf",
            "scale=-2:480",
            "-c:v",
            "libx264",
            "-preset",
            "veryfast",
            "-crf",
            "28",
            "-c:a",
            "aac",
            "-b:a",
            "96k",
            "-movflags",
            "+faststart",
            str(mobile),
        )
        found = re.search(rb"Duration: (\d+):(\d+):(\d+)", output)
        if found:
            h, m, s = (int(x) for x in found.groups())
            media.duration_s = h * 3600 + m * 60 + s
        if code == 0 and mobile.exists():
            key = f"{media.object_key}.mobile.mp4"
            await store.put(key, mobile.read_bytes(), "video/mp4")
            media.mobile_key, media.mobile_bytes = key, mobile.stat().st_size
        code, _ = await _run(
            ffmpeg, "-nostdin", "-y", "-ss", "1", "-i", source, "-frames:v", "1", "-vf", "scale=320:-2", str(thumb)
        )
        if code == 0 and thumb.exists():
            key = f"{media.object_key}.thumb.jpg"
            await store.put(key, thumb.read_bytes(), "image/jpeg")
            media.thumb_key = key


async def _pdf_pages(store: ObjectStore, media: Media) -> None:
    if media.object_key is None:
        return
    try:
        from io import BytesIO

        from pypdf import PdfReader

        data = await store.head(media.object_key, media.bytes)
        media.pages = len(PdfReader(BytesIO(data)).pages)
    except Exception:
        log.info("training.pdf_pages_unknown", media_id=str(media.id))


async def verify_one(sessionmaker: async_sessionmaker[AsyncSession], store: ObjectStore) -> bool:
    """Verify (then prepare) one finished upload. Returns False when nothing was waiting."""
    async with sessionmaker() as session, session.begin():
        media = await session.scalar(
            select(Media)
            .where(Media.state.in_(("verifying", "processing")))
            .order_by(Media.created_at)
            .limit(1)
            .with_for_update(skip_locked=True)
        )
        if media is None:
            return False
        assert media.object_key is not None
        if media.state == "verifying":
            digest, size = await store.sha256(media.object_key)
            if not hmac.compare_digest(digest, media.sha256):
                media.state = "rejected"
                await store.delete(media.object_key, f"{media.object_key}.info")
                await audit.record(
                    session,
                    actor=audit.SYSTEM_ACTOR,
                    action="training.media_rejected",
                    target=f"training_media:{media.id}",
                    reason="sha256_mismatch",
                    details={"declared": media.sha256, "computed": digest},
                )
                return True
            media.bytes = size
            media.state = "processing"
            return True
        if media.kind == "video":
            await _video_copy(store, media)
        else:
            await _pdf_pages(store, media)
        if media.mobile_key is None:
            media.mobile_key, media.mobile_bytes = media.object_key, media.bytes
        # A new version waits, unseen by the agents, until a person publishes it (training/router.patch_media): then it
        # takes the old one's place in the lessons.
        media.state = "ready"
        return True
