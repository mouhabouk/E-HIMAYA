"""One register of the directives from above (self-audit on duplication, item 3, Yamen 2026-12-04).

Three places used to keep a directive: the committee page's directives to the gouvernorats (``ops.directive``, with
each gouvernorat's acknowledgement), the crisis axis' directives to their executors (``crisis.directive``, with the
follow-up of execution) and the instructions the room agent writes down from a call (``ops.incoming_instruction``).
This register reads them together and answers one question: which directives stand now, and how far is each one?

* An instruction written down from a directive of the register (``directive_id`` / ``committee_directive_id``) is
  that directive, not a second one: it shows on it as a recording.
* An instruction written down alone (a phone call with nothing behind it) is a directive of the register of its own,
  with its source «recorded from...».
* Each row names its crisis axis when it has one.

Every source keeps its own table, scope (row-level security, the committee's visibility) and actions; the register
only reads.
"""

import uuid
from dataclasses import dataclass
from datetime import datetime
from typing import Literal

from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core import table_export
from app.core.security import Principal
from app.modules.crisis.models import Axis, DirectiveTarget
from app.modules.crisis.models import Directive as AxisDirective
from app.modules.crisis_command.models import IncomingInstruction
from app.modules.ops import committee, schemas
from app.modules.ops.models import Directive, DirectiveAck

Source = Literal["committee", "axis", "recorded"]
#: The one status every source is read in.
STANDING = ("issued", "received", "in_progress")
LIMIT = 500


@dataclass
class _Recordings:
    count: int = 0
    last_at: datetime | None = None


async def _recordings(session: AsyncSession, column: object, ids: list[uuid.UUID]) -> dict[uuid.UUID, _Recordings]:
    if not ids:
        return {}
    rows = await session.execute(
        select(column, func.count(), func.max(IncomingInstruction.received_at))  # type: ignore[call-overload]
        .where(column.in_(ids))  # type: ignore[attr-defined]
        .group_by(column)
    )
    return {r[0]: _Recordings(int(r[1]), r[2]) for r in rows.all()}


def _wanted(status: str, state: str) -> bool:
    return state == "all" or status in STANDING


async def entries(
    session: AsyncSession,
    principal: Principal,
    *,
    axis_id: uuid.UUID | None = None,
    state: Literal["standing", "all"] = "standing",
    q: str | None = None,
) -> list[schemas.RegisterEntry]:
    out: list[schemas.RegisterEntry] = []
    term = (q or "").strip().lower()
    axes: dict[uuid.UUID, str] = {}

    # The committee page: received once every gouvernorat it names acknowledged it.
    query = select(Directive).where(committee._visible(principal))  # type: ignore[arg-type]
    if axis_id is not None:
        query = query.where(Directive.axis_id == axis_id)
    committee_rows = list(await session.scalars(query.order_by(Directive.issued_at.desc()).limit(LIMIT)))
    all_codes = await committee._all_codes(session)
    acked: dict[uuid.UUID, set[int]] = {}
    if committee_rows:
        for ack in await session.scalars(
            select(DirectiveAck).where(DirectiveAck.directive_id.in_([d.id for d in committee_rows]))
        ):
            acked.setdefault(ack.directive_id, set()).add(ack.gouvernorat_code)
    recorded_committee = await _recordings(
        session, IncomingInstruction.committee_directive_id, [d.id for d in committee_rows]
    )

    # The crisis axes (their row-level security keeps each room to its gouvernorat's axes).
    axis_query = select(AxisDirective)
    if axis_id is not None:
        axis_query = axis_query.where(AxisDirective.axis_id == axis_id)
    axis_rows = list(await session.scalars(axis_query.order_by(AxisDirective.issued_at.desc()).limit(LIMIT)))
    recorded_axis = await _recordings(session, IncomingInstruction.directive_id, [d.id for d in axis_rows])
    targets: dict[uuid.UUID, tuple[int, int]] = {}
    if axis_rows:
        for did, total, done in (
            await session.execute(
                select(
                    DirectiveTarget.directive_id,
                    func.count(),
                    func.count().filter(DirectiveTarget.status == "done"),
                )
                .where(DirectiveTarget.directive_id.in_([d.id for d in axis_rows]))
                .group_by(DirectiveTarget.directive_id)
            )
        ).all():
            targets[did] = (int(total), int(done))

    # Written down alone, without a directive of the register behind it.
    own_query = select(IncomingInstruction).where(
        IncomingInstruction.directive_id.is_(None), IncomingInstruction.committee_directive_id.is_(None)
    )
    if axis_id is not None:
        own_query = own_query.where(IncomingInstruction.axis_id == axis_id)
    own_rows = list(await session.scalars(own_query.order_by(IncomingInstruction.received_at.desc()).limit(LIMIT)))

    wanted_axes = {d.axis_id for d in committee_rows if d.axis_id} | {d.axis_id for d in axis_rows}
    wanted_axes |= {i.axis_id for i in own_rows if i.axis_id}
    if wanted_axes:
        axes = {x.id: x.number for x in await session.scalars(select(Axis).where(Axis.id.in_(wanted_axes)))}

    for d in committee_rows:
        names = d.gouvernorat_codes or all_codes
        got = acked.get(d.id, set())
        status = "received" if names and all(c in got for c in names) else "issued"
        rec = recorded_committee.get(d.id, _Recordings())
        out.append(
            schemas.RegisterEntry(
                id=d.id,
                source="committee",
                reference=None,
                axis_id=d.axis_id,
                axis_number=axes.get(d.axis_id) if d.axis_id else None,
                incident_id=None,
                gouvernorat_codes=list(d.gouvernorat_codes),
                title=d.title,
                body=d.body,
                issued_by=d.issued_by_name,
                issued_at=d.issued_at,
                status=status,
                progress=f"{len([c for c in names if c in got])}/{len(names)}",
                due_at=None,
                recordings=rec.count,
                last_recorded_at=rec.last_at,
            )
        )
    for a in axis_rows:
        status = "overridden" if a.overridden_by else a.status
        total, done = targets.get(a.id, (0, 0))
        rec = recorded_axis.get(a.id, _Recordings())
        number = axes.get(a.axis_id)
        out.append(
            schemas.RegisterEntry(
                id=a.id,
                source="axis",
                reference=f"{number}/{a.number}" if number else str(a.number),
                axis_id=a.axis_id,
                axis_number=number,
                incident_id=None,
                gouvernorat_codes=[],
                title=None,
                body=a.body,
                issued_by=a.issued_by_name,
                issued_at=a.issued_at,
                status=status,
                progress=f"{done}/{total}" if total else None,
                due_at=a.due_at,
                recordings=rec.count,
                last_recorded_at=rec.last_at,
            )
        )
    for i in own_rows:
        out.append(
            schemas.RegisterEntry(
                id=i.id,
                source="recorded",
                reference=None,
                axis_id=i.axis_id,
                axis_number=axes.get(i.axis_id) if i.axis_id else None,
                incident_id=i.incident_id,
                gouvernorat_codes=[i.gouvernorat_code] if i.gouvernorat_code else [],
                title=None,
                body=i.body,
                issued_by=" · ".join(x for x in (i.source_name, i.given_by) if x),
                recorded_from=i.source_kind,
                issued_at=i.received_at,
                status="archived" if i.state == "archived" else "issued",
                progress=None,
                due_at=None,
                recordings=1,
                last_recorded_at=i.received_at,
            )
        )
    out = [e for e in out if _wanted(e.status, state)]
    if term:
        out = [
            e
            for e in out
            if term in e.body.lower()
            or term in (e.title or "").lower()
            or term in (e.issued_by or "").lower()
            or term in (e.reference or "").lower()
        ]
    out.sort(key=lambda e: e.issued_at, reverse=True)
    return out[:LIMIT]


_SOURCE_AR = {"committee": "صفحة اللجنة", "axis": "محور الأزمة", "recorded": "مدوّنة عن مكالمة"}
_STATUS_AR = {
    "issued": "صادرة",
    "received": "مستلمة",
    "in_progress": "قيد التنفيذ",
    "done": "منفّذة",
    "failed": "تعذّر تنفيذها",
    "overridden": "معوّضة",
    "archived": "مؤرشفة",
}


def book(rows: list[schemas.RegisterEntry]) -> table_export.Book:
    head = ["التاريخ", "المصدر", "المرجع", "المحور", "النص", "من أصدرها", "الحالة", "التقدّم", "الأجل", "مرات التدوين"]
    return table_export.single(
        "سجل التعليمات",
        head,
        [
            [
                r.issued_at,
                _SOURCE_AR[r.source],
                r.reference or "",
                r.axis_number or "",
                f"{r.title}: {r.body}" if r.title else r.body,
                r.issued_by or "",
                _STATUS_AR.get(r.status, r.status),
                r.progress or "",
                r.due_at or "",
                r.recordings,
            ]
            for r in rows
        ],
    )
