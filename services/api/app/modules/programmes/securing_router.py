"""Routes of the securings, OS21 (``securings`` for the rules): the room's tab of the programmes, the central room's
view and choice, the map layer, the institution card, and the field commander's staff app."""

import uuid
from typing import Annotated, Any

from fastapi import APIRouter, Depends, Header, HTTPException, Query, Request, Response, status
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_session
from app.core.security import Principal, Role, require_roles
from app.modules.ops import crew
from app.modules.ops.models import StaffDevice
from app.modules.programmes import securing_print, securings
from app.modules.programmes import securing_schemas as s
from app.modules.programmes.securing_models import SecuringReport
from app.modules.reports.staff_router import READ_ROLES

router = APIRouter(prefix="/api/v1/staff/securings", tags=["staff", "programmes"])
crew_router = APIRouter(prefix="/api/v1/crew/securings", tags=["crew"])

Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*READ_ROLES, Role.SYSADMIN))]
Admin = Annotated[Principal, Depends(require_roles(Role.SYSADMIN))]
Leader = Annotated[Principal, Depends(require_roles(Role.TEAM_LEADER))]
DeviceId = Annotated[uuid.UUID | None, Header(alias="X-Staff-Device")]
Format = Annotated[str, Query(pattern="^(pdf|html)$")]
Half = Annotated[str, Query(pattern="^(current|closed)$")]
RAW = {
    "requestBody": {
        "required": True,
        "content": {"application/octet-stream": {"schema": {"type": "string", "format": "binary"}}},
    }
}


async def _device(principal: Leader, session: Session, device_id: DeviceId = None) -> StaffDevice:
    return await crew.current_device(session, principal, device_id)


Device = Annotated[StaffDevice, Depends(_device)]


async def _body(request: Request, limit: int) -> tuple[str, bytes]:
    content_type = (request.headers.get("content-type") or "").split(";", 1)[0].strip().lower()
    chunks: list[bytes] = []
    size = 0
    async for chunk in request.stream():
        size += len(chunk)
        if size > limit:
            raise HTTPException(status.HTTP_413_CONTENT_TOO_LARGE, "media_too_large")
        chunks.append(chunk)
    return content_type, b"".join(chunks)


async def _detail(session: AsyncSession, principal: Principal, securing_id: uuid.UUID) -> s.SecuringDetail:
    x, t = await securings.load(session, principal, securing_id)
    return await securings.detail(session, principal, x, t)


async def _commit_detail(session: AsyncSession, principal: Principal, securing_id: uuid.UUID) -> s.SecuringDetail:
    await session.commit()
    return await _detail(session, principal, securing_id)


# ---------------------------------------------------------------- the lists


@router.get("", response_model=s.SecuringsOut)
async def list_securings(principal: Reader, session: Session, half: Half = "current") -> s.SecuringsOut:
    """The running and planned securings (or the closed and cancelled ones), with the types the caller may use."""
    statuses = securings.OPEN if half == "current" else ("closed", "cancelled")
    types = await securings.type_rows(session, principal, all_rows=True)
    return s.SecuringsOut(
        items=await securings.summaries(session, principal, statuses),
        types=[securings.type_out(t) for t in types],
        can_create=securings.in_room(principal) or Role.SYSADMIN in principal.roles,
        can_types=securings.can_types(principal),
        scope=await securings.scope_of(session, principal),
    )


@router.get("/closed", response_model=list[s.SecuringSummary])
async def closed_securings(principal: Reader, session: Session) -> list[s.SecuringSummary]:
    """The closed half and its archive map: each one opens its closing report."""
    return await securings.summaries(session, principal, ("closed",))


@router.get("/map")
async def map_layer(principal: Reader, session: Session) -> dict[str, Any]:
    """The «securings» layer of the interactive map: running and planned only."""
    return await securings.map_layer(session, principal)


@router.get("/by-org/{org_id}", response_model=s.OrgSecurings)
async def by_org(principal: Reader, session: Session, org_id: uuid.UUID) -> s.OrgSecurings:
    """The tab «العمليات البيضاء والتأمينات» of an institution's card."""
    from sqlalchemy import select

    from app.modules.programmes.securing_models import SecuringLesson

    items = await securings.summaries(session, principal, ("planned", "running", "closed"), org_id=org_id)
    ids = [x.id for x in items]
    rows = (
        (
            await session.scalars(
                select(SecuringLesson).where(
                    SecuringLesson.securing_id.in_(ids),
                    SecuringLesson.kind == "recommendation",
                    SecuringLesson.status.in_(("open", "in_progress")),
                )
            )
        ).all()
        if ids
        else []
    )
    return s.OrgSecurings(items=items, open_recommendations=[securings.lesson_out(r) for r in rows])


# ---------------------------------------------------------------- the central room


@router.get("/national", response_model=s.NationalOut)
async def national(principal: Reader, session: Session) -> s.NationalOut:
    return await securings.national(session, principal)


@router.put("/scope", response_model=s.ScopeOut)
async def set_scope(principal: Reader, session: Session, body: s.ScopeIn) -> s.ScopeOut:
    out = await securings.set_scope(session, principal, body)
    await session.commit()
    return out


@router.get("/disclosures", response_model=list[s.DisclosureOut])
async def disclosures(principal: Reader, session: Session) -> list[s.DisclosureOut]:
    return await securings.disclosures(session, principal)


@router.post("/disclosures", response_model=list[s.DisclosureOut], status_code=status.HTTP_201_CREATED)
async def grant(principal: Admin, session: Session, body: s.GrantIn) -> list[s.DisclosureOut]:
    await securings.grant(session, principal, body)
    await session.commit()
    return await securings.disclosures(session, principal)


@router.post("/disclosures/{disclosure_id}/revoke", response_model=list[s.DisclosureOut])
async def revoke(
    principal: Reader, session: Session, disclosure_id: uuid.UUID, body: s.CancelIn
) -> list[s.DisclosureOut]:
    await securings.revoke(session, principal, disclosure_id, body.reason)
    await session.commit()
    return await securings.disclosures(session, principal)


# ---------------------------------------------------------------- types


@router.get("/types", response_model=list[s.TypeOut])
async def types(principal: Reader, session: Session) -> list[s.TypeOut]:
    return [securings.type_out(t) for t in await securings.type_rows(session, principal, all_rows=True)]


@router.post("/types", response_model=s.TypeOut, status_code=status.HTTP_201_CREATED)
async def create_type(principal: Reader, session: Session, body: s.TypeIn) -> s.TypeOut:
    row = await securings.create_type(session, principal, body)
    out = securings.type_out(row)
    await session.commit()
    return out


@router.patch("/types/{type_id}", response_model=s.TypeOut)
async def patch_type(principal: Reader, session: Session, type_id: uuid.UUID, body: s.TypePatch) -> s.TypeOut:
    row = await securings.patch_type(session, principal, type_id, body)
    out = securings.type_out(row)
    await session.commit()
    return out


# ---------------------------------------------------------------- one securing


@router.post("", response_model=s.SecuringDetail, status_code=status.HTTP_201_CREATED)
async def create(principal: Reader, session: Session, body: s.SecuringIn) -> s.SecuringDetail:
    x = await securings.create(session, principal, body)
    return await _commit_detail(session, principal, x.id)


@router.post("/from-activity/{activity_id}", response_model=s.SecuringDetail, status_code=status.HTTP_201_CREATED)
async def from_activity(principal: Reader, session: Session, activity_id: uuid.UUID) -> s.SecuringDetail:
    x = await securings.from_activity(session, principal, activity_id)
    return await _commit_detail(session, principal, x.id)


@router.get("/{securing_id}", response_model=s.SecuringDetail)
async def get_securing(principal: Reader, session: Session, securing_id: uuid.UUID) -> s.SecuringDetail:
    return await _detail(session, principal, securing_id)


@router.patch("/{securing_id}", response_model=s.SecuringDetail)
async def patch(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.SecuringPatch) -> s.SecuringDetail:
    x, t = await securings.load(session, principal, securing_id, lock=True)
    await securings.patch(session, principal, x, t, body)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/level", response_model=s.SecuringDetail)
async def set_level(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.LevelIn) -> s.SecuringDetail:
    x, t = await securings.load(session, principal, securing_id, lock=True)
    await securings.set_level(session, principal, x, t, body)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/start", response_model=s.SecuringDetail)
async def start(principal: Reader, session: Session, securing_id: uuid.UUID) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.start(session, principal, x)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/cancel", response_model=s.SecuringDetail)
async def cancel(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.CancelIn) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.cancel(session, principal, x, body.reason)
    return await _commit_detail(session, principal, securing_id)


@router.get("/{securing_id}/candidates", response_model=list[s.Candidate])
async def candidates(principal: Reader, session: Session, securing_id: uuid.UUID) -> list[s.Candidate]:
    x, _ = await securings.load(session, principal, securing_id)
    return await securings.candidates(session, principal, x)


@router.get("/{securing_id}/commanders", response_model=list[s.Commander])
async def commanders(principal: Reader, session: Session, securing_id: uuid.UUID) -> list[s.Commander]:
    x, _ = await securings.load(session, principal, securing_id)
    return await securings.commanders(session, x)


@router.post("/{securing_id}/resources", response_model=s.SecuringDetail, status_code=status.HTTP_201_CREATED)
async def link_resource(
    principal: Reader, session: Session, securing_id: uuid.UUID, body: s.ResourceIn
) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.link_resource(session, principal, x, body)
    return await _commit_detail(session, principal, securing_id)


@router.delete("/{securing_id}/resources/{link_id}", response_model=s.SecuringDetail)
async def unlink_resource(
    principal: Reader, session: Session, securing_id: uuid.UUID, link_id: uuid.UUID
) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.unlink_resource(session, principal, x, link_id)
    return await _commit_detail(session, principal, securing_id)


@router.post(
    "/{securing_id}/documents",
    response_model=s.SecuringDetail,
    status_code=status.HTTP_201_CREATED,
    openapi_extra=RAW,
)
async def add_document(
    principal: Reader,
    session: Session,
    request: Request,
    securing_id: uuid.UUID,
    name: Annotated[str, Query(min_length=1, max_length=160)],
    visibility: Annotated[str, Query(pattern="^(room|commander)$")] = "commander",
) -> s.SecuringDetail:
    """A reference document as the raw body (PDF or image), with who sees it: the room only, or the commander too."""
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    content_type, data = await _body(request, securings.DOC_MAX_BYTES)
    await securings.add_document(session, principal, x, name.strip(), visibility, content_type, data)
    return await _commit_detail(session, principal, securing_id)


@router.get("/{securing_id}/documents/{doc_id}")
async def document(principal: Reader, session: Session, securing_id: uuid.UUID, doc_id: uuid.UUID) -> dict[str, str]:
    x, _ = await securings.load(session, principal, securing_id)
    return {"url": await securings.document_url(session, x, doc_id)}


@router.delete("/{securing_id}/documents/{doc_id}", response_model=s.SecuringDetail)
async def delete_document(
    principal: Reader, session: Session, securing_id: uuid.UUID, doc_id: uuid.UUID
) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.delete_document(session, principal, x, doc_id)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/notes", response_model=s.SecuringDetail)
async def room_note(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.LogIn) -> s.SecuringDetail:
    """A line of the room in the securing's timeline (an instruction, a call, a note)."""
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    securings._require_write(principal, x)
    securings._require_open(x)
    await securings.add_log(session, principal, x, body, source="room")
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/cases/{case_id}/convert", response_model=s.ConvertOut)
async def convert(principal: Reader, session: Session, securing_id: uuid.UUID, case_id: uuid.UUID) -> s.ConvertOut:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    out = await securings.convert(session, principal, x, case_id)
    await session.commit()
    return out


@router.post("/{securing_id}/report/approve", response_model=s.SecuringDetail)
async def approve_report(principal: Reader, session: Session, securing_id: uuid.UUID) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.review_report(session, principal, x, approve=True)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/report/return", response_model=s.SecuringDetail)
async def return_report(
    principal: Reader, session: Session, securing_id: uuid.UUID, body: s.ReturnIn
) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.review_report(session, principal, x, approve=False, note=body.note)
    return await _commit_detail(session, principal, securing_id)


@router.post("/{securing_id}/close", response_model=s.SecuringDetail)
async def close(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.CloseIn) -> s.SecuringDetail:
    x, t = await securings.load(session, principal, securing_id, lock=True)
    await securings.close(session, principal, x, t, body)
    return await _commit_detail(session, principal, securing_id)


@router.get(
    "/{securing_id}/closure",
    response_class=Response,
    responses={200: {"content": {"application/pdf": {}, "text/html": {}}}},
)
async def closure(principal: Reader, session: Session, securing_id: uuid.UUID, format: Format = "pdf") -> Response:
    """The closing report, printed from the frozen closure (its digest in the QR)."""
    x, _ = await securings.load(session, principal, securing_id)
    if x.closure is None or x.closure_digest is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "securing_not_closed")
    row = await session.get(SecuringReport, x.id)
    report = (
        {
            "narrative": row.narrative,
            "difficulties": row.difficulties,
            "recommendations": row.recommendations,
            "attendance": row.attendance,
            "signed_by_name": row.signed_by_name,
            "signed_at": row.signed_at.isoformat() if row.signed_at else None,
            "reviewed_by_name": row.reviewed_by_name,
            "reviewed_at": row.reviewed_at.isoformat() if row.reviewed_at else None,
            "digest": row.digest,
        }
        if row is not None and row.state == "approved"
        else None
    )
    page = securing_print.render_html(x.ref, x.closure_digest, x.closure, report)
    if format == "html":
        return Response(page, media_type="text/html; charset=utf-8")
    return Response(
        securing_print.render_pdf(page),
        media_type="application/pdf",
        headers={"Content-Disposition": f'attachment; filename="{x.ref}.pdf"'},
    )


@router.post("/{securing_id}/lessons", response_model=s.SecuringDetail, status_code=status.HTTP_201_CREATED)
async def add_lesson(principal: Reader, session: Session, securing_id: uuid.UUID, body: s.LessonIn) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.add_lesson(session, principal, x, body)
    return await _commit_detail(session, principal, securing_id)


@router.patch("/{securing_id}/lessons/{lesson_id}", response_model=s.SecuringDetail)
async def patch_lesson(
    principal: Reader, session: Session, securing_id: uuid.UUID, lesson_id: uuid.UUID, body: s.LessonPatch
) -> s.SecuringDetail:
    x, _ = await securings.load(session, principal, securing_id, lock=True)
    await securings.patch_lesson(session, principal, x, lesson_id, body)
    return await _commit_detail(session, principal, securing_id)


@router.get("/{securing_id}/suggestion", response_model=s.Suggestion)
async def suggestion(principal: Reader, session: Session, securing_id: uuid.UUID) -> s.Suggestion:
    x, t = await securings.load(session, principal, securing_id)
    return await securings.suggest(session, principal, x, t)


# ---------------------------------------------------------------- the field commander, in the staff app


@crew_router.get("", response_model=list[s.SecuringSummary])
async def my_securings(principal: Leader, session: Session, _device: Device) -> list[s.SecuringSummary]:
    return await securings.mine(session, principal)


async def _mine(session: AsyncSession, principal: Principal, securing_id: uuid.UUID) -> s.SecuringDetail:
    x, t = await securings.as_commander(session, principal, securing_id)
    return await securings.detail(session, principal, x, t, commander=True)


@crew_router.get("/{securing_id}", response_model=s.SecuringDetail)
async def my_securing(principal: Leader, session: Session, _device: Device, securing_id: uuid.UUID) -> s.SecuringDetail:
    """The securing on the commander's phone: its posts and resources, the documents shared with the commander."""
    return await _mine(session, principal, securing_id)


@crew_router.get("/{securing_id}/documents/{doc_id}")
async def my_document(
    principal: Leader, session: Session, _device: Device, securing_id: uuid.UUID, doc_id: uuid.UUID
) -> dict[str, str]:
    x, _ = await securings.as_commander(session, principal, securing_id)
    return {"url": await securings.document_url(session, x, doc_id, commander=True)}


@crew_router.post("/{securing_id}/log", response_model=s.SecuringDetail)
async def my_log(
    principal: Leader, session: Session, _device: Device, securing_id: uuid.UUID, body: s.LogIn
) -> s.SecuringDetail:
    """«سجل القائد»: an arrival, a post left, the real attendance, an incident, a request for support, a PAR check."""
    x, _ = await securings.as_commander(session, principal, securing_id, lock=True)
    await securings.add_log(session, principal, x, body)
    await session.commit()
    return await _mine(session, principal, securing_id)


@crew_router.post("/{securing_id}/cases", response_model=s.SecuringDetail)
async def my_cases(
    principal: Leader, session: Session, _device: Device, securing_id: uuid.UUID, body: list[s.CaseIn]
) -> s.SecuringDetail:
    """The cases on site, one or several sent together after a time without network (each kept once)."""
    if len(body) > 100:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "too_many_cases")
    x, _ = await securings.as_commander(session, principal, securing_id, lock=True)
    for case in body:
        await securings.add_case(session, principal, x, case)
    await session.commit()
    return await _mine(session, principal, securing_id)


@crew_router.put("/{securing_id}/report", response_model=s.SecuringDetail)
async def my_report(
    principal: Leader, session: Session, _device: Device, securing_id: uuid.UUID, body: s.ReportIn
) -> s.SecuringDetail:
    x, _ = await securings.as_commander(session, principal, securing_id, lock=True)
    await securings.save_report(session, principal, x, body)
    await session.commit()
    return await _mine(session, principal, securing_id)


@crew_router.post("/{securing_id}/report/photos", response_model=s.SecuringDetail, openapi_extra=RAW)
async def my_photo(
    principal: Leader, session: Session, _device: Device, request: Request, securing_id: uuid.UUID
) -> s.SecuringDetail:
    x, _ = await securings.as_commander(session, principal, securing_id, lock=True)
    content_type, data = await _body(request, securings.PHOTO_MAX_BYTES)
    await securings.add_photo(session, principal, x, content_type, data)
    await session.commit()
    return await _mine(session, principal, securing_id)


@crew_router.post("/{securing_id}/report/sign", response_model=s.SecuringDetail)
async def my_sign(
    principal: Leader, session: Session, device: Device, securing_id: uuid.UUID, body: s.SignIn
) -> s.SecuringDetail:
    """The commander signs the mission report: frozen with its digest; the room approves it or returns it."""
    x, t = await securings.as_commander(session, principal, securing_id, lock=True)
    await securings.sign_report(session, principal, x, t, body, device)
    await session.commit()
    return await _mine(session, principal, securing_id)
