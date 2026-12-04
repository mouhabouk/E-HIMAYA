"""The [SIM] scene of the partner bodies' representations in the crisis committee (0156), for the demonstration
(``python -m app.demo seed``): a simulated flood axis with crisis management active on it, three representations
(the land guard and the maritime guard of a [SIM] national guard inside the platform, the army's engineering by phone
and on order only), the automatic attachment on, two incoming reports routed by the loop and one phoned update.

Idempotent: nothing is added when the scene's axis is already open. Everything it writes carries [SIM]. The trial
bodies are simulated ones (the proposal's default: the first real body waits for its agreement).
"""

from datetime import UTC, datetime
from typing import Any

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.security import Principal, Realm, Role
from app.demo_ops import _point
from app.modules.crisis import schemas as crisis_schemas
from app.modules.crisis import seats
from app.modules.crisis import service as crisis_service
from app.modules.crisis.models import Axis
from app.modules.crisis_command.models import Activation
from app.modules.liaison.models import Body
from app.modules.ops.models import CasualtyCount, Incident

AXIS_NAME = "[SIM] فيضانات تجريبية: تمثيلية الجهات في لجنة الأزمة"
REFERENCE = "[SIM] برقية تجريبية لتشكيل خلية إدارة الأزمة"
BODIES: tuple[tuple[str, str, str], ...] = (
    ("[SIM] الحرس الوطني", "security", "inside"),
    ("[SIM] الجيش الوطني", "security", "contacted"),
    ("[SIM] الإدارة الجهوية للصحة", "regional", "inside"),
)


def commander() -> Principal:
    """The head of the central room, as the demo account would act."""
    return Principal(
        subject="demo-seed",
        realm=Realm.STAFF,
        roles=frozenset({Role.OPS_MANAGER}),
        gouvernorat_code=None,
        claims={"name": "[SIM] رئيس القاعة المركزية"},
    )


async def _body(session: AsyncSession, name: str, category: str, mode: str) -> Body:
    found = await session.scalar(select(Body).where(Body.name == name, Body.status == "active"))
    if found is not None:
        return found
    body = Body(name=name, category=category, mode=mode, created_by_name="[SIM] العرض")
    session.add(body)
    await session.flush()
    return body


async def _incident(
    session: AsyncSession, gouvernorat: int, lat: float, lon: float, category: str, title: str
) -> Incident:
    incident = Incident(
        category=category,
        severity=3,
        centroid=_point(lat, lon),
        gouvernorat_code=gouvernorat,
        title=title,
        # The clock, not the transaction's start: a report counts as incoming after the axis opened.
        opened_at=datetime.now(UTC),
    )
    session.add(incident)
    await session.flush()
    return incident


async def seed_crisis_seats(session: AsyncSession, gouvernorat: int, lat: float, lon: float) -> dict[str, Any]:
    existing = await session.scalar(select(Axis).where(Axis.name == AXIS_NAME, Axis.status == "open"))
    if existing is not None:
        return {"axis": existing.number, "added": False}
    principal = commander()
    guard, army, health = [await _body(session, *b) for b in BODIES]
    first = await _incident(session, gouvernorat, lat, lon, "flood", "[SIM] فيضان حي الوادي")
    d = 0.08
    area = {
        "type": "Polygon",
        "coordinates": [
            [[lon - d, lat - d], [lon + d, lat - d], [lon + d, lat + d], [lon - d, lat + d], [lon - d, lat - d]]
        ],
    }
    axis = await crisis_service.open_axis(
        session,
        principal,
        crisis_schemas.AxisIn(
            name=AXIS_NAME,
            kind="flood",
            level=3,
            gouvernorat_code=gouvernorat,
            area=crisis_schemas.Area.model_validate(area),
            incident_ids=[first.id],
        ),
    )
    session.add(
        Activation(
            incident_id=first.id,
            axis_id=axis.id,
            reference=REFERENCE,
            reference_date=datetime.now(UTC).date(),
            note="[SIM] تفعيل تجريبي للعرض",
            activated_by="system:demo",
            activated_by_name="[SIM] رئيس القاعة المركزية",
        )
    )
    await session.flush()
    land = await seats.add(
        session,
        principal,
        axis,
        seats.SeatIn(
            body_id=guard.id,
            sub_unit="الحرس البري",
            zone="crisis_area",
            zone_label="خارج المناطق البلدية (الطرقات بين المدن، الأرياف)",
            categories=["flood", "traffic_accident", "landslide", "sos"],
            holder_name="[SIM] الرائد ممثّل الحرس البري",
            holder_phone="+216 70 000 101",
        ),
    )
    await seats.add(
        session,
        principal,
        axis,
        seats.SeatIn(
            body_id=guard.id,
            sub_unit="الحرس البحري",
            zone="coast",
            zone_label="الشريط الساحلي والموانئ والبحر",
            categories=["drowning"],
            holder_name="[SIM] النقيب ممثّل الحرس البحري",
        ),
    )
    await seats.add(
        session,
        principal,
        axis,
        seats.SeatIn(
            body_id=army.id,
            sub_unit="الهندسة",
            zone="on_order",
            zone_label="حيث يُطلب فقط: يصله ما يوجّهه المدير بأمر",
            holder_name="[SIM] العقيد ممثّل الجيش",
            holder_phone="+216 70 000 202",
        ),
    )
    await seats.add(
        session,
        principal,
        axis,
        seats.SeatIn(
            body_id=health.id,
            sub_unit="الإدارة الجهوية للصحة",
            zone="crisis_area",
            zone_label="كامل مساحة الأزمة: مستشفيات الولاية والتنسيق مع SAMU",
            categories=["medical", "chemical_leak", seats.CASUALTIES],
            holder_name="[SIM] الطبيب ممثّل الإدارة الجهوية للصحة",
            holder_phone="+216 70 000 303",
        ),
    )
    await seats.set_auto(session, principal, axis, seats.AutoAttachIn(auto_attach=True, auto_route="request"))
    await _incident(session, gouvernorat, lat + 0.02, lon + 0.01, "flood", "[SIM] طريق مقطوع بين قريتين")
    await _incident(session, gouvernorat, lat - 0.01, lon + 0.02, "drowning", "[SIM] غرق قرب الميناء")
    hurt = await _incident(session, gouvernorat, lat + 0.01, lon - 0.02, "flood", "[SIM] انهيار سقف منزل غمرته المياه")
    session.add(CasualtyCount(incident_id=hurt.id, injured_light=3, injured_serious=1))
    await seats.post_update(
        session,
        principal,
        land,
        seats.SeatUpdateIn(
            done="[SIM] إجلاء 14 عائلة من حي الوادي وفتح الطريق الجهوية 27",
            means=seats.Means(personnel=30, vehicles=6),
            needs="[SIM] زورقان مطاطيان",
            visibility="shared",
            channel="phone",
        ),
        "phone",
    )
    routed = await seats.tick(session)
    return {"axis": axis.number, "added": True, **routed}
