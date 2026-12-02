"""Crisis management, first step (Yamen 2026-12-02): the activation of a national crisis on an intervention, and the
instructions the room writes down until then."""

import uuid
from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.access import Action
from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.crisis_command import schemas, service
from app.modules.ops import service as ops_service
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff", tags=["crisis-command"])

Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES))]
# The room writes down what it was ordered: the operator and the operations manager.
Room = Annotated[Principal, Depends(require_roles(Role.OPERATOR, Role.OPS_MANAGER))]
# The head of the central room (the national operations manager): the handler checks the national scope.
Head = Annotated[Principal, Depends(require_roles(Role.OPS_MANAGER))]


@router.get("/incidents/{incident_id}/crisis-command", response_model=schemas.CrisisCommandOut)
async def get_command(principal: Reader, session: Session, incident_id: uuid.UUID) -> schemas.CrisisCommandOut:
    incident = await ops_service.get_in_scope(session, principal, incident_id)
    return await service.command_of(session, principal, incident)


@router.post("/incidents/{incident_id}/crisis-command/activate", response_model=schemas.CrisisCommandOut)
async def activate(
    principal: Head, session: Session, incident_id: uuid.UUID, body: schemas.CrisisActivateIn
) -> schemas.CrisisCommandOut:
    incident = await ops_service.get_in_scope(session, principal, incident_id, lock=True)
    await service.activate(session, principal, incident, body)
    out = await service.command_of(session, principal, incident)
    await session.commit()
    return out


@router.post("/incidents/{incident_id}/crisis-command/end", response_model=schemas.CrisisCommandOut)
async def end(
    principal: Head, session: Session, incident_id: uuid.UUID, body: schemas.CrisisEndIn
) -> schemas.CrisisCommandOut:
    incident = await ops_service.get_in_scope(session, principal, incident_id, lock=True)
    await service.end(session, principal, incident, body.reason)
    out = await service.command_of(session, principal, incident)
    await session.commit()
    return out


@router.get("/incidents/{incident_id}/instructions", response_model=list[schemas.CrisisInstructionOut])
async def list_instructions(
    principal: Reader,
    session: Session,
    incident_id: uuid.UUID,
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
) -> list[schemas.CrisisInstructionOut]:
    incident = await ops_service.get_in_scope(session, principal, incident_id)
    return [service.instruction_out(r) for r in await service.list_instructions(session, incident, q, archived)]


@router.get("/incidents/{incident_id}/instructions/export")
async def export_instructions(
    principal: Reader,
    session: Session,
    incident_id: uuid.UUID,
    format: table_export.Format = "xlsx",
    q: Annotated[str | None, Query(max_length=100)] = None,
    archived: bool = False,
) -> Response:
    incident = await ops_service.get_in_scope(session, principal, incident_id)
    rows = await service.list_instructions(session, incident, q, archived)
    return table_export.respond(service.instructions_book(rows), format, "incoming-instructions")


@router.post("/incidents/{incident_id}/instructions", response_model=schemas.CrisisInstructionOut, status_code=201)
async def add_instruction(
    principal: Room, session: Session, incident_id: uuid.UUID, body: schemas.CrisisInstructionIn
) -> schemas.CrisisInstructionOut:
    incident = await ops_service.get_in_scope(session, principal, incident_id, action=Action.INCIDENT_NOTE)
    row = await service.add_instruction(session, principal, incident, body)
    out = service.instruction_out(row)
    await session.commit()
    return out


@router.put("/instructions/{instruction_id}", response_model=schemas.CrisisInstructionOut)
async def update_instruction(
    principal: Room, session: Session, instruction_id: uuid.UUID, body: schemas.CrisisInstructionIn
) -> schemas.CrisisInstructionOut:
    row = await service.instruction_in_scope(session, instruction_id, lock=True)
    await ops_service.get_in_scope(session, principal, row.incident_id, action=Action.INCIDENT_NOTE)
    row = await service.update_instruction(session, principal, row, body)
    out = service.instruction_out(row)
    await session.commit()
    return out


@router.post("/instructions/{instruction_id}/archive", response_model=schemas.CrisisInstructionOut)
async def archive_instruction(
    principal: Room, session: Session, instruction_id: uuid.UUID, body: schemas.CrisisArchiveIn
) -> schemas.CrisisInstructionOut:
    row = await service.instruction_in_scope(session, instruction_id, lock=True)
    await ops_service.get_in_scope(session, principal, row.incident_id, action=Action.INCIDENT_NOTE)
    row = await service.archive_instruction(session, principal, row, body.reason)
    out = service.instruction_out(row)
    await session.commit()
    return out
