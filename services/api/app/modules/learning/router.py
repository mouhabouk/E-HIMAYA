"""The training centre (docs/learning.md): trainings, their schedule and results, the anonymised data set, and the
operator's confirmation of a report's reading."""

import csv
import io
import json
import uuid
from datetime import date
from typing import Annotated, Any, Literal

from fastapi import APIRouter, Depends, HTTPException, Request, status
from fastapi.responses import Response
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.audit import service as audit
from app.modules.audit.service import actor_of
from app.modules.learning import archive, samples, service, tasks
from app.modules.learning.models import TrainingJob
from app.modules.reports import jurisdiction
from app.modules.reports.domain import Category, Status
from app.modules.reports.staff_router import WRITE_ROLES

router = APIRouter(prefix="/api/v1/staff", tags=["learning"])

# The system administrator chooses and launches the trainings (Yamen, 2026-10-29); the AI administrator too.
LAUNCH_ROLES = (Role.SYSADMIN, Role.AI_ADMIN)
Reader = Annotated[Principal, Depends(require_roles(*LAUNCH_ROLES, Role.CENTRAL_COMMITTEE))]
Launcher = Annotated[Principal, Depends(require_roles(*LAUNCH_ROLES))]
Labeller = Annotated[Principal, Depends(require_roles(*WRITE_ROLES))]
Session = Annotated[AsyncSession, Depends(get_session)]


def _national(principal: Principal) -> None:
    if not principal.is_national:
        raise HTTPException(status.HTTP_403_FORBIDDEN, "national_scope_required")


class LaunchIn(BaseModel):
    task: Literal["report_category", "report_lives", "report_rejected", "derja_words", "fire_smoke", "victims"]


class TrainerResultIn(BaseModel):
    model: str = Field(min_length=1, max_length=120)
    metrics: dict[str, Any]


class LabelIn(BaseModel):
    """What the operator confirms or corrects when a report ends; a field left out stays as read by the system."""

    category: Category | None = None
    lives_at_risk: bool | None = None
    rejected: bool | None = None


class LabelOut(BaseModel):
    category: str | None = None
    lives_at_risk: bool | None = None
    rejected: bool | None = None
    confirmed: list[str] = Field(default_factory=list)


@router.get("/learning")
async def overview(principal: Reader, session: Session) -> dict[str, Any]:
    _national(principal)
    return await service.overview(session)


@router.get("/learning/jobs")
async def list_jobs(principal: Reader, session: Session, task: str | None = None) -> list[dict[str, Any]]:
    _national(principal)
    return await service.jobs(session, task)


@router.post("/learning/jobs", status_code=status.HTTP_202_ACCEPTED)
async def launch(principal: Launcher, session: Session, body: LaunchIn) -> dict[str, Any]:
    """Queues a training; the worker runs it within LEARNING_INTERVAL_S."""
    _national(principal)
    job = await service.enqueue(
        session, body.task, "manual", actor_of(principal), audit.name_of(principal) or actor_of(principal)
    )
    await session.commit()
    return {"id": str(job.id), "task": job.task, "state": job.state}


@router.post("/learning/jobs/{job_id}/trainer-result")
async def trainer_result(
    principal: Launcher, session: Session, job_id: uuid.UUID, body: TrainerResultIn
) -> dict[str, Any]:
    """The figures of the GPU trainer for a fire and smoke training (services/vision/training/from_manifest.py)."""
    _national(principal)
    job = await session.get(TrainingJob, job_id, with_for_update=True)
    if job is None or tasks.TASKS[job.task].runner != "trainer":
        raise HTTPException(status.HTTP_404_NOT_FOUND, "not_found")
    await service.trainer_result(
        session, job, body.metrics, body.model, actor_of(principal), audit.name_of(principal) or actor_of(principal)
    )
    await session.commit()
    return {"id": str(job.id), "state": job.state}


@router.get("/learning/datasets/{task}")
async def dataset(principal: Launcher, session: Session, task: Literal["reports", "fire_smoke", "victims"]) -> Response:
    """The anonymised data set, to train outside the platform: the report texts (CSV) or the image manifest of the
    fire and smoke detector or of the victim detector (JSON, links valid six hours). Every export is audited."""
    _national(principal)
    actor = actor_of(principal)
    if task != "reports":
        prepared = await tasks.vision_dataset(session, service.link, tasks.TASKS[task].labels)
        await audit.record(
            session,
            actor=actor,
            action="learning.export",
            target=f"dataset:{task}",
            details={"images": prepared["images"]},
        )
        await session.commit()
        return Response(
            content=json.dumps(prepared, ensure_ascii=False),
            media_type="application/json",
            headers={"Content-Disposition": f'attachment; filename="{task.replace("_", "-")}-manifest.json"'},
        )
    rows = await service.dataset_rows(session)
    out = io.StringIO()
    writer = csv.DictWriter(
        out,
        fieldnames=["id", "text", "category", "lives_at_risk", "rejected", "confirmed", "origin", "split"],
        lineterminator="\n",
    )
    writer.writeheader()
    writer.writerows(rows)
    await audit.record(
        session, actor=actor, action="learning.export", target="dataset:reports", details={"rows": len(rows)}
    )
    await session.commit()
    return Response(
        content="﻿" + out.getvalue(),
        media_type="text/csv; charset=utf-8",
        headers={"Content-Disposition": 'attachment; filename="e-himaya-report-texts.csv"'},
    )


# ---------------------------------------------------------------- the trial space: the Office's archive (§7)

ArchiveTask = Literal["fire_smoke", "victims"]


class BatchIn(BaseModel):
    """One intervention of the archive: the training it serves, photos or videos, and the Office's consent."""

    task: ArchiveTask
    media_kind: Literal["image", "video"]
    intervention: str = Field(min_length=1, max_length=120)
    consent_ref: str = Field(min_length=1, max_length=120)
    occurred_on: date | None = None
    gouvernorat_code: int | None = Field(default=None, ge=11, le=83)
    frame_every_s: Literal[1, 2] | None = None
    simulated: bool = False


class SampleIn(BaseModel):
    task: ArchiveTask
    size: int = Field(ge=1, le=archive.SAMPLE_MAX)
    per_intervention: int = Field(default=50, ge=1, le=archive.PER_INTERVENTION_MAX)


@router.get("/learning/archive")
async def archive_overview(principal: Reader, session: Session) -> dict[str, Any]:
    """The interventions brought in, their counts and the sample of each training (counts only, never the images)."""
    _national(principal)
    return await archive.overview(session)


@router.post("/learning/archive/batches", status_code=status.HTTP_201_CREATED)
async def archive_batch(principal: Launcher, session: Session, body: BatchIn) -> dict[str, Any]:
    _national(principal)
    batch = await archive.create_batch(
        session,
        **body.model_dump(),
        actor=actor_of(principal),
        actor_name=audit.name_of(principal) or actor_of(principal),
    )
    await session.commit()
    return {"id": str(batch.id), "side": archive.side_of(batch.id), "frame_every_s": batch.frame_every_s}


async def _body(request: Request, limit: int) -> bytes:
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "media_too_large")
        chunks.append(chunk)
    return b"".join(chunks)


@router.post(
    "/learning/archive/batches/{batch_id}/files",
    openapi_extra={
        "requestBody": {
            "required": True,
            "content": {
                t: {"schema": {"type": "string", "format": "binary"}}
                for t in sorted(archive.TYPES["image"] | archive.TYPES["video"])
            },
        }
    },
)
async def archive_file(principal: Launcher, session: Session, request: Request, batch_id: uuid.UUID) -> dict[str, Any]:
    """One photo or video as the raw request body, with its type in ``Content-Type``; checked from its bytes."""
    _national(principal)
    content_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    data = await _body(request, max(archive.MAX_BYTES.values()))
    out = await archive.add_file(session, batch_id, content_type, data)
    await session.commit()
    return out


@router.delete("/learning/archive/batches/{batch_id}", status_code=status.HTTP_204_NO_CONTENT)
async def archive_delete(principal: Launcher, session: Session, batch_id: uuid.UUID) -> Response:
    _national(principal)
    await archive.delete_batch(session, batch_id, actor_of(principal))
    await session.commit()
    return Response(status_code=status.HTTP_204_NO_CONTENT)


@router.post("/learning/archive/sample")
async def archive_sample(principal: Launcher, session: Session, body: SampleIn) -> dict[str, Any]:
    """Draws the sample evenly across the interventions, up to ``size`` files (no training starts)."""
    _national(principal)
    out = await archive.draw_sample(session, body.task, body.size, body.per_intervention, actor_of(principal))
    await session.commit()
    return out


@router.delete("/learning/archive/sample/{task}")
async def archive_reset(principal: Launcher, session: Session, task: ArchiveTask) -> dict[str, Any]:
    _national(principal)
    cleared = await archive.reset_sample(session, task, actor_of(principal))
    await session.commit()
    return {"task": task, "cleared": cleared}


@router.get("/learning/archive/sample/{task}")
async def archive_manifest(principal: Launcher, session: Session, task: ArchiveTask) -> Response:
    """The sample's manifest for the GPU machine (links valid six hours, internal address). Audited."""
    _national(principal)
    prepared = await archive.manifest(session, task, actor_of(principal))
    await session.commit()
    return Response(
        content=json.dumps(prepared, ensure_ascii=False),
        media_type="application/json",
        headers={"Content-Disposition": f'attachment; filename="archive-{task.replace("_", "-")}-sample.json"'},
    )


# ---------------------------------------------------------------- the operator's confirmation


async def _final_report(session: AsyncSession, principal: Principal, report_id: uuid.UUID) -> Any:
    report, _ = await jurisdiction.load(session, principal, report_id)
    if report.status not in (Status.CLOSED.value, Status.REJECTED.value):
        raise HTTPException(status.HTTP_409_CONFLICT, "report_not_final")
    return report


@router.get("/reports/{report_id}/learning-label", response_model=LabelOut)
async def get_label(principal: Labeller, session: Session, report_id: uuid.UUID) -> LabelOut:
    report = await _final_report(session, principal, report_id)
    label = await samples.labels_of(session, report.id)
    if label is None:
        sample = await samples.upsert(session, report)
        await session.commit()
        label = dict(sample.label) if sample is not None else {}
    return LabelOut.model_validate(label)


@router.put("/reports/{report_id}/learning-label", response_model=LabelOut)
async def put_label(principal: Labeller, session: Session, report_id: uuid.UUID, body: LabelIn) -> LabelOut:
    """The operator confirms or corrects the reading; it weighs more than the system's own labels in training."""
    report = await _final_report(session, principal, report_id)
    actor = actor_of(principal)
    labels = body.model_dump(mode="json", exclude_none=True)
    sample = await samples.confirm(session, report, labels, actor)
    if sample is None:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "report_without_text")
    await audit.record(session, actor=actor, action="learning.label", target=f"report:{report_id}", details=labels)
    await session.commit()
    return LabelOut.model_validate(sample.label)
