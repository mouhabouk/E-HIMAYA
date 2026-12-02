"""IL1 routes (docs/phase-il/design-il.md), in the analytics area of the dashboard: the board of the actual incident
locations (tab «المواقع الفعلية»), a place's card, its proposal to the dangerous addresses, the general count of two or
three periods (tab «التعداد والمقارنة»), and their exports. Scope first: a regional caller reads their gouvernorat."""

import uuid
from datetime import date
from typing import Annotated, Any

from fastapi import APIRouter, Depends, HTTPException, Query, Response, status
from pydantic import BaseModel, Field, StringConstraints
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.security import Principal, require_roles
from app.modules.analytics import domain as analytics_domain
from app.modules.analytics import service as analytics
from app.modules.audit import service as audit
from app.modules.incident_sites import export, service

router = APIRouter(prefix="/api/v1/staff/analytics/sites", tags=["staff", "analytics"])
Session = Annotated[AsyncSession, Depends(get_session)]
Reader = Annotated[Principal, Depends(require_roles(*analytics_domain.READ_ROLES))]
Planner = Annotated[Principal, Depends(require_roles(*analytics_domain.PLANNER_ROLES))]
Format = table_export.Format


def _filter(
    principal: Principal,
    from_: date | None,
    to: date | None,
    gouvernorat: int | None,
    kinds: list[str] | None,
    unit: uuid.UUID | None,
) -> service.Filter:
    codes = analytics.resolve_scope(principal, [gouvernorat] if gouvernorat is not None else None)
    start, end = analytics.period(from_, to, analytics.DEFAULT_SPAN["month"])
    return service.Filter(codes, start, end, _kinds(kinds), unit)


def _split(raw: list[str] | None) -> list[str]:
    """A repeated parameter or one joined with commas (the dashboard's client joins lists): both read the same."""
    return [part.strip() for item in raw or () for part in item.split(",") if part.strip()]


def _kinds(raw: list[str] | None) -> frozenset[str]:
    return frozenset(_split(raw))


From = Annotated[date | None, Query(alias="from")]
Gov = Annotated[int | None, Query(ge=1, le=99)]
Kinds = Annotated[list[str] | None, Query(alias="kind", max_length=40)]


@router.get("")
async def board(
    principal: Reader,
    session: Session,
    from_: From = None,
    to: date | None = None,
    gouvernorat: Gov = None,
    kinds: Kinds = None,
    unit: uuid.UUID | None = None,
) -> dict[str, Any]:
    """The places of the period: one point per place, coloured by kind, with its repeat counter."""
    return await service.board(session, _filter(principal, from_, to, gouvernorat, kinds, unit))


@router.get("/places/{key}")
async def place(
    principal: Reader,
    session: Session,
    key: Annotated[str, StringConstraints(max_length=80)],
    from_: From = None,
    to: date | None = None,
    gouvernorat: Gov = None,
    unit: uuid.UUID | None = None,
) -> dict[str, Any]:
    """A place's card: each of its interventions, the first vehicle, its accuracy."""
    return await service.place(session, _filter(principal, from_, to, gouvernorat, None, unit), key)


class SuggestIn(BaseModel):
    key: Annotated[str, StringConstraints(max_length=80)]
    address: Annotated[str, StringConstraints(strip_whitespace=True, min_length=2, max_length=200)]
    from_: date | None = Field(default=None, alias="from")
    to: date | None = None
    gouvernorat: int | None = Field(default=None, ge=1, le=99)


@router.post("/suggest", status_code=status.HTTP_201_CREATED)
async def suggest(principal: Planner, session: Session, body: SuggestIn) -> dict[str, Any]:
    """Propose a recurring place to the dangerous addresses (OS8): a pending mark, published only once approved."""
    f = _filter(principal, body.from_, body.to, body.gouvernorat, None, None)
    out = await service.suggest(session, principal, f, body.key, body.address)
    await session.commit()
    return out


async def _audit(session: AsyncSession, principal: Principal, what: str, codes: list[int], **details: Any) -> None:
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action=f"incident_sites.{what}",
        target="incident_sites",
        details=details,
        gouvernorats=codes or None,
    )


async def _scope_name(session: AsyncSession, codes: list[int]) -> str:
    from app.modules.geo.models import Gouvernorat

    if not codes:
        return "كامل البلاد"
    names = (await session.execute(select(Gouvernorat.name_ar).where(Gouvernorat.code.in_(codes)))).scalars().all()
    return "ولاية " + "، ".join(names)


def _file(content: bytes, fmt: Format, name: str) -> Response:
    return table_export.response(content, fmt, name)


@router.get("/export")
async def export_places(
    principal: Reader,
    session: Session,
    fmt: Annotated[Format, Query(alias="format")] = "xlsx",
    recurring: bool = True,
    from_: From = None,
    to: date | None = None,
    gouvernorat: Gov = None,
    kinds: Kinds = None,
    unit: uuid.UUID | None = None,
) -> Response:
    """The places with their coordinates (PDF: the recurring ones; Excel: every place and every intervention)."""
    f = _filter(principal, from_, to, gouvernorat, kinds, unit)
    data = await service.board(session, f)
    await _audit(session, principal, "export", f.codes, format=fmt, places=len(data["places"]))
    if fmt == "pdf":
        content = export.places_pdf(data, await _scope_name(session, f.codes), recurring)
    else:
        content = export.places_xlsx(data, await service.details(session, f))
        if fmt == "csv":
            content = table_export.to_csv(table_export.book_from_xlsx(content, "المواقع الفعلية للحوادث"))
    await session.commit()
    return _file(content, fmt, f"incident-sites-{f.start}-{f.end}")


Periods = Annotated[list[str], Query(alias="period", min_length=1, max_length=3)]
MAX_PERIODS = 3


def _periods(raw: list[str]) -> list[tuple[date, date]]:
    items = _split(raw)
    if not items or len(items) > MAX_PERIODS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_period")
    out = []
    for item in items:
        try:
            a, b = item.split("..", 1)
            start, end = date.fromisoformat(a), date.fromisoformat(b)
        except ValueError as exc:
            raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_period") from exc
        out.append(analytics.period(start, end, analytics.DEFAULT_SPAN["month"]))
    return out


@router.get("/compare")
async def compare(
    principal: Reader,
    session: Session,
    periods: Periods,
    gouvernorat: Gov = None,
    kinds: Kinds = None,
) -> dict[str, Any]:
    """The general count of the interventions in one to three periods (``from..to``): per kind and per gouvernorat,
    the count, the share of the period and the change against the first period."""
    codes = analytics.resolve_scope(principal, [gouvernorat] if gouvernorat is not None else None)
    return await service.compare(session, codes, _periods(periods), _kinds(kinds))


@router.get("/compare/export")
async def export_compare(
    principal: Reader,
    session: Session,
    periods: Periods,
    fmt: Annotated[Format, Query(alias="format")] = "xlsx",
    gouvernorat: Gov = None,
    kinds: Kinds = None,
) -> Response:
    codes = analytics.resolve_scope(principal, [gouvernorat] if gouvernorat is not None else None)
    spans = _periods(periods)
    data = await service.compare(session, codes, spans, _kinds(kinds))
    await _audit(session, principal, "compare_export", codes, format=fmt, periods=len(spans))
    if fmt == "pdf":
        content = export.compare_pdf(data, await _scope_name(session, codes))
    else:
        content = export.compare_xlsx(data)
        if fmt == "csv":
            content = table_export.to_csv(table_export.book_from_xlsx(content, "مقارنة أعداد التدخلات"))
    await session.commit()
    return _file(content, fmt, "incident-count-compare")
