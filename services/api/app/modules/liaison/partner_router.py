"""The partner bodies' systems call the platform (OS20-1, docs/phase-os20-1/design-os20-1.md).

``POST /api/v1/partners/liaison/events``: a body answers a shared report (received, accepted with its means and
arrival, declined, en route, on scene), writes a short message, or offers an incident or asks for support. The reverse
proxy asks for the body's client certificate (mutual TLS); the platform checks the key, the HMAC-SHA256 signature of
«timestamp.body», the clock (5 minutes) and the idempotency key, and answers a signed receipt. Every call, refused or
not, is written to the exchange log. The axis stopped by the system administrator (``idea.liaison_exchange``): 503.
"""

from typing import Annotated, Any

from fastapi import APIRouter, Depends, Request
from fastapi.responses import JSONResponse, Response
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import get_system_session
from app.modules.features import service as features
from app.modules.features.ideas import IDEA_PREFIX
from app.modules.liaison import exchange

router = APIRouter(prefix="/api/v1/partners/liaison", tags=["partners"])
SystemSession = Annotated[AsyncSession, Depends(get_system_session)]
IDEA = IDEA_PREFIX + "liaison_exchange"
MAX_BYTES = 64_000


@router.post("/events", responses={401: {}, 403: {}, 404: {}, 422: {}, 503: {}})
async def events(request: Request, session: SystemSession) -> Any:
    if await features.off(IDEA):
        return JSONResponse({"detail": "link_stopped"}, status_code=503)
    raw = await request.body()
    if len(raw) > MAX_BYTES:
        return JSONResponse({"detail": "too_large"}, status_code=413)
    try:
        out, headers = await exchange.receive(session, raw, request.headers.get)
    except exchange.Refused as e:
        await session.commit()
        return JSONResponse({"detail": e.detail}, status_code=e.code)
    await session.commit()
    return Response(out, media_type="application/json", headers=headers)
