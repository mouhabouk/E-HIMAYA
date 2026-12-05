"""A new directive rings the phones of the partner body members it reaches (crisis management, phase 3b, 0151).

The member's window registers its phone's push token (``PUT /api/v1/staff/body/device``). When the crisis committee
issues a directive for the bodies, every active member of a body it reaches is sent a content-free push (the type, the
directive id, a generic title and text); the phone fetches the directive over its authenticated window. A directive
for all the bodies reaches every body inside the platform; a directive that lists bodies reaches those only, and when
it names a sub-unit of a body, the members of that sub-unit and the members who hold no sub-unit (the body as a whole).

The system administrator holds the idea (``partner_body_app.push``): stopped for everyone, nothing is sent; hidden from
a role, a group or an account, that member's phone is not rung (its window still lists the directive).
"""

import uuid
from collections import defaultdict
from datetime import UTC, datetime

import structlog
from sqlalchemy import delete, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.core.security import Principal, Realm, Role
from app.modules.crisis.models import Axis, Directive, DirectiveTarget
from app.modules.features import service as features
from app.modules.liaison.models import Body, BodyAccount, BodyDevice
from app.modules.notify import outbox

log = structlog.get_logger()

FEATURE = "partner_body_app.push"
PUSH_TYPE = "body_directive"

TITLE = outbox.localized("تعليمة جديدة من لجنة الأزمة", "Nouvelle directive du comité de crise", "New crisis directive")
_BODY = {
    "decision": outbox.localized(
        "قرار جديد يخصّ جهتكم: افتح نافذة الجهة لقراءته وتسجيل استلامه",
        "Une nouvelle décision concerne votre organisme : ouvrez la fenêtre pour la lire et en accuser réception",
        "A new decision concerns your body: open the window to read it and record its receipt",
    ),
    "recommendation": outbox.localized(
        "توصية جديدة تخصّ جهتكم: افتح نافذة الجهة لقراءتها وتسجيل استلامها",
        "Une nouvelle recommandation concerne votre organisme : ouvrez la fenêtre pour la lire",
        "A new recommendation concerns your body: open the window to read it and record its receipt",
    ),
}


def _norm(value: str | None) -> str:
    return " ".join((value or "").split()).casefold()


def reaches(target_sub_unit: str | None, member_sub_unit: str | None) -> bool:
    """A sub-unit named by the directive reaches its own members and the members of the whole body."""
    return not _norm(target_sub_unit) or not _norm(member_sub_unit) or _norm(target_sub_unit) == _norm(member_sub_unit)


def member_principal(account: BodyAccount) -> Principal:
    return Principal(account.account_id or "", Realm.STAFF, frozenset({Role.PARTNER_BODY}), account.gouvernorat_code)


async def register(session: AsyncSession, account_id: str, push_token: str, platform: str) -> None:
    """The member's phone: one token, one account (a phone that changes hands goes to the newer sign-in)."""
    async with as_system(session):
        row = await session.get(BodyDevice, push_token, with_for_update=True)
        if row is None:
            session.add(BodyDevice(push_token=push_token, account_id=account_id, platform=platform))
        else:
            row.account_id, row.platform = account_id, platform
            row.updated_at = datetime.now(UTC)


async def forget(session: AsyncSession, account_id: str, push_token: str) -> None:
    async with as_system(session):
        await session.execute(
            delete(BodyDevice).where(BodyDevice.push_token == push_token, BodyDevice.account_id == account_id)
        )


async def notify_directive(session: AsyncSession, directive: Directive) -> int:
    """Queue the push of a new directive to the phones of the members it reaches; the number of phones rung."""
    if directive.bodies_audience == "none" or directive.overridden_by is not None:
        return 0
    if await features.off(FEATURE):
        return 0
    async with as_system(session):
        query = (
            select(BodyAccount)
            .join(Body, Body.id == BodyAccount.body_id)
            .where(
                BodyAccount.status == "active",
                BodyAccount.account_id.is_not(None),
                Body.status == "active",
                Body.mode == "inside",
            )
        )
        sub_units: dict[uuid.UUID, str | None] | None = None
        if directive.bodies_audience == "listed":
            targets = await session.scalars(
                select(DirectiveTarget).where(DirectiveTarget.directive_id == directive.id, DirectiveTarget.listed)
            )
            sub_units = {t.body_id: t.sub_unit for t in targets}
            if not sub_units:
                return 0
            query = query.where(BodyAccount.body_id.in_(sub_units))
        else:
            # For all the bodies the crisis concerns: the national ones and the regional ones of the axis's
            # gouvernorats (Greater Tunis exercise, 2026-12-05), never another gouvernorat's directorate.
            from app.modules.crisis.service import codes_of

            axis = await session.get(Axis, directive.axis_id)
            codes = await codes_of(session, axis) if axis is not None else []
            query = query.where(or_(Body.gouvernorat_code.is_(None), Body.gouvernorat_code.in_(codes or [-1])))
        members = [
            a
            for a in await session.scalars(query)
            if sub_units is None or reaches(sub_units.get(a.body_id), a.sub_unit)
        ]
        if not members:
            return 0
        rung = [a for a in members if not await features.withheld(member_principal(a), FEATURE)]
        by_account: dict[str, list[BodyDevice]] = defaultdict(list)
        if rung:
            devices = await session.scalars(
                select(BodyDevice).where(BodyDevice.account_id.in_([a.account_id for a in rung]))
            )
            for d in devices:
                by_account[d.account_id].append(d)
        sent = 0
        for account in rung:
            for device in by_account.get(account.account_id or "", []):
                outbox.staff_push(
                    session,
                    device.push_token,
                    device.platform,
                    PUSH_TYPE,
                    {"directive_id": str(directive.id)},
                    title=TITLE,
                    body=_BODY.get(directive.kind, _BODY["decision"]),
                )
                sent += 1
    log.info("body_directive_push", directive=str(directive.id), members=len(rung), phones=sent)
    return sent
