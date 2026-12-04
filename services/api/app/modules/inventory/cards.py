"""One card per person (self-audit on duplication, item 1, Yamen 2026-12-04).

The civil protection staff register (``inv.agent``) holds the person: name, phone, unit, availability, and the leave or
absences of the personnel file (``personnel.absence``). The staff app's account (``ops.field_agent``) points at that
card (``field_agent.agent_id``) and keeps only what belongs to the phone: function on the crew, activation code,
charter and device. A name or phone changed in one place is the same in the other, and an agent on leave in the
personnel file cannot be put on a crew.

Accounts made before the link (or for someone not yet in the register) stay unlinked until the room chief links them;
nothing stored is removed.
"""

import uuid
from dataclasses import dataclass
from datetime import UTC, date, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.db import as_system
from app.modules.inventory.models import Agent
from app.modules.ops.models import FieldAgent
from app.modules.personnel.models import Absence

#: Availabilities of the register in which an agent can go out with a crew.
AVAILABLE = frozenset({"on_duty", "mission"})


@dataclass(frozen=True)
class Card:
    id: uuid.UUID
    full_name: str
    phone: str | None
    unit_id: uuid.UUID
    availability: str
    #: The kind of an absence of the personnel file covering today (``leave``, ``sick``...), if any.
    absence: str | None

    @property
    def available(self) -> bool:
        return self.absence is None and self.availability in AVAILABLE

    @property
    def state(self) -> str:
        """What the screens show: the register's availability, or ``absent`` when the personnel file says so."""
        return "absent" if self.absence is not None else self.availability


def _today() -> date:
    return datetime.now(UTC).date()


async def cards(session: AsyncSession, ids: list[uuid.UUID], day: date | None = None) -> dict[uuid.UUID, Card]:
    """The cards of these register ids, with today's absence. Read as the system: a team leader's phone checks its
    crew against the register of its own gouvernorat, which its scope does not read directly."""
    wanted = [i for i in dict.fromkeys(ids) if i is not None]
    if not wanted:
        return {}
    day = day or _today()
    async with as_system(session):
        rows = list(await session.scalars(select(Agent).where(Agent.id.in_(wanted))))
        absent = {
            a.agent_id: a.kind
            for a in await session.scalars(
                select(Absence)
                .where(
                    Absence.agent_id.in_(wanted),
                    Absence.cancelled_at.is_(None),
                    Absence.starts_on <= day,
                    Absence.ends_on >= day,
                )
                .order_by(Absence.starts_on.desc())
            )
        }
    return {
        a.id: Card(
            id=a.id,
            full_name=a.full_name,
            phone=a.phone,
            unit_id=a.unit_id,
            availability=a.availability,
            absence=absent.get(a.id),
        )
        for a in rows
    }


async def by_matricule(session: AsyncSession, matricule: str, gouvernorat_code: int) -> Agent | None:
    """The register's card with this professional number in the gouvernorat (numbers are unique nationwide)."""
    async with as_system(session):
        return await session.scalar(
            select(Agent).where(Agent.matricule == matricule.strip(), Agent.gouvernorat_code == gouvernorat_code)
        )


async def push_to_accounts(session: AsyncSession, card: Agent) -> None:
    """The register changed a card: its staff app accounts take the same name and phone (the phone is stored
    encrypted, so it goes through the model)."""
    async with as_system(session):
        accounts = list(
            await session.scalars(
                select(FieldAgent).where(FieldAgent.agent_id == card.id, FieldAgent.status != "deleted")
            )
        )
        for account in accounts:
            if account.name != card.full_name:
                account.name = card.full_name
            if card.phone and account.phone != card.phone:
                account.phone = card.phone
