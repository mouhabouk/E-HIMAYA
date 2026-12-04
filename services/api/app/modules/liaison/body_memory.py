"""The national memory in a partner body's window (Yamen 2026-12-04, 0156): the closed crisis axes the commander
opened to the body (or to all the bodies), read-only, their closing record only."""

from typing import Annotated

from fastapi import APIRouter, Depends, Query, Response
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import as_system, get_session
from app.core.security import PARTNER_BODY_PREFIX, Principal, Role, require_roles
from app.modules.crisis import memory_share
from app.modules.liaison.body_app import _member

router = APIRouter(prefix=PARTNER_BODY_PREFIX, tags=["partner-body"])
Session = Annotated[AsyncSession, Depends(get_session)]
Member = Annotated[Principal, Depends(require_roles(Role.PARTNER_BODY))]


class MemoryList(BaseModel):
    items: list[memory_share.MemoryAxisOut]


@router.get("/memory", response_model=MemoryList)
async def memory(
    principal: Member, session: Session, q: Annotated[str | None, Query(max_length=100)] = None
) -> MemoryList:
    async with as_system(session):
        _, body = await _member(session, principal)
        return MemoryList(items=await memory_share.for_body(session, body.id, q))


@router.get("/memory/export")
async def export_memory(
    principal: Member,
    session: Session,
    format: table_export.Format,
    q: Annotated[str | None, Query(max_length=100)] = None,
) -> Response:
    async with as_system(session):
        _, body = await _member(session, principal)
        rows = await memory_share.for_body(session, body.id, q)
    return table_export.respond(memory_share.memory_book(rows), format, "body-memory")
