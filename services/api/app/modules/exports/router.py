"""The table a screen already shows, as a file in the three formats of the platform (CSV, Excel, PDF; Yamen
2026-11-18, «قاعدة التصدير»).

The screens whose table is computed in the browser (inspections, fleet report, call-card statistics...) send it here
with the format asked; the file is built by the same renderer as every other export (``app.core.table_export``), so
it reads the same whichever page it comes from. The route reads nothing of the database: it turns into a file what
the caller already sees on their screen, under the page that showed it (hidden with it when the administrator hides
the page). Every export is audited and rate limited.
"""

from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, Response, status
from pydantic import BaseModel, Field
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.db import get_session
from app.core.ratelimit import enforce, opaque
from app.core.security import REALM_ROLES, Principal, Realm, require_roles
from app.modules.audit import service as audit

router = APIRouter(prefix="/api/v1/staff/exports", tags=["exports"])
AnyStaff = Annotated[Principal, Depends(require_roles(*REALM_ROLES[Realm.STAFF]))]
Session = Annotated[AsyncSession, Depends(get_session)]

MAX_ROWS = 20_000
MAX_COLUMNS = 60
MAX_SHEETS = 12
PER_HOUR = 240
Cell = str | int | float | bool | None


class SheetIn(BaseModel):
    title: str = Field(max_length=200)
    head: list[Annotated[str, Field(max_length=200)]] = Field(min_length=1, max_length=MAX_COLUMNS)
    rows: list[list[Annotated[Cell, Field(union_mode="left_to_right")]]] = Field(max_length=MAX_ROWS)


class TableIn(BaseModel):
    format: table_export.Format
    # The file's stem and the name of the table in the audit log (e.g. «inspections-places»).
    name: str = Field(pattern=r"^[a-z0-9][a-z0-9-]{0,59}$")
    title: str = Field(min_length=1, max_length=200)
    subtitle: str = Field(default="", max_length=400)
    sheets: list[SheetIn] = Field(min_length=1, max_length=MAX_SHEETS)


@router.post("/table")
async def export_table(body: TableIn, principal: AnyStaff, session: Session) -> Response:
    await enforce(f"exports:{opaque(principal.subject)}", PER_HOUR, 3600)
    rows = sum(len(s.rows) for s in body.sheets)
    if rows > MAX_ROWS:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "too_many_rows")
    book = table_export.Book(
        body.title,
        [table_export.Sheet(s.title or body.title, list(s.head), [list(r) for r in s.rows]) for s in body.sheets],
        body.subtitle,
    )
    await audit.record(
        session,
        actor=audit.actor_of(principal),
        action="export.table",
        target=f"export:{body.name}",
        details={"format": body.format, "rows": rows, "title": body.title},
    )
    await session.commit()
    return table_export.respond(book, body.format, f"e-himaya-{body.name}")
