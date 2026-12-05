"""Report 18 (م5): a fire in an institution warns its neighbours.

From the card of an institution (a report it raised, its camera's pre-alert), the room sees the active institutions
within a radius and opens the alert form prefilled: the circle as the area, a ready text naming the institution, and
an acknowledgement asked of the sensitive kinds (schools, health, social care). Nothing is sent here: the editor
reviews the form, then creates and publishes it through the alert endpoints (their scope and four eyes apply).
"""

import json
import uuid
from datetime import UTC, datetime, timedelta
from typing import Any

from fastapi import HTTPException, status
from geoalchemy2 import Geography, Geometry
from pydantic import BaseModel
from sqlalchemy import cast, func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.notify.schemas import MessageIn
from app.modules.orgs.models import Hazmat, Organization

RADII = (500, 1000, 2000, 3000)
SENSITIVE = ("education", "health", "social_care")
NEIGHBOURS_LIMIT = 100
ALERT_HOURS = 6


class Neighbour(BaseModel):
    id: uuid.UUID
    name: str
    kind: str
    distance_m: int


class NeighboursOut(BaseModel):
    org_id: uuid.UUID
    org_name: str
    radius_m: int
    hazmat: bool
    neighbours: list[Neighbour]
    #: The alert form, prefilled (POST /api/v1/staff/notifications after review).
    alert_form: dict[str, Any]


def _texts(name: str, hazmat: bool) -> tuple[dict[str, str], dict[str, str], dict[str, str]]:
    title = {
        "ar": f"حريق في «{name}»: تعليمات للمؤسسات والسكان المجاورين",
        "fr": f"Incendie à « {name} » : consignes pour le voisinage",
        "en": f"Fire at “{name}”: instructions for the neighbourhood",
    }
    smoke = " قد تحمل الأدخنة موادّ خطرة." if hazmat else ""
    body = {
        "ar": f"حريق في «{name}» قرب مؤسستكم.{smoke} وحدات الحماية المدنية في المكان.",
        "fr": f"Incendie à « {name} », près de chez vous."
        + (" Les fumées peuvent contenir des produits dangereux." if hazmat else "")
        + " La Protection civile est sur place.",
        "en": f"Fire at “{name}”, near you."
        + (" The smoke may carry dangerous substances." if hazmat else "")
        + " The Civil Protection is on site.",
    }
    instruction = {
        "ar": "أغلقوا الأبواب والنوافذ وأوقفوا التهوية، ابقوا داخل المباني ولا تقتربوا من المكان، "
        "واتبعوا تعليمات الحماية المدنية.",
        "fr": "Fermez portes et fenêtres, coupez la ventilation, restez à l'intérieur, ne vous approchez pas et suivez "
        "les consignes de la Protection civile.",
        "en": "Close doors and windows, switch off ventilation, stay indoors, keep away and follow the Civil "
        "Protection's instructions.",
    }
    return title, body, instruction


async def neighbours(session: AsyncSession, org_id: uuid.UUID, radius_m: int) -> NeighboursOut:
    if radius_m not in RADII:
        raise HTTPException(status.HTTP_422_UNPROCESSABLE_CONTENT, "invalid_radius")
    org = await session.get(Organization, org_id)
    if org is None or org.location is None:
        raise HTTPException(status.HTTP_404_NOT_FOUND, "org_not_found")
    here = select(Organization.location).where(Organization.id == org_id).scalar_subquery()
    distance = func.ST_Distance(Organization.location, here)
    rows = (
        await session.execute(
            select(Organization.id, Organization.name, Organization.kind, distance)
            .where(
                Organization.id != org_id,
                Organization.status == "active",
                func.ST_DWithin(Organization.location, here, radius_m),
            )
            .order_by(distance)
            .limit(NEIGHBOURS_LIMIT)
        )
    ).all()
    hazmat = bool(await session.scalar(select(func.count()).where(Hazmat.org_id == org_id)))
    circle = func.ST_AsGeoJSON(cast(func.ST_Buffer(cast(here, Geography), radius_m, "quad_segs=4"), Geometry), 6)
    polygon = json.loads(str(await session.scalar(select(circle))))
    title, body, instruction = _texts(org.name, hazmat)
    form = MessageIn.model_validate(
        {
            "kind": "alert",
            "title": title,
            "body": body,
            "instruction": instruction,
            "channels": ["push", "sms"],
            "severity": "high",
            "category": "hazard",
            "hazard": "chemical" if hazmat else "other",
            "expires_at": datetime.now(UTC) + timedelta(hours=ALERT_HOURS),
            "area": {"polygon": polygon},
            "org_kinds": list(SENSITIVE),
            "ack_required": True,
        }
    )
    return NeighboursOut(
        org_id=org.id,
        org_name=org.name,
        radius_m=radius_m,
        hazmat=hazmat,
        neighbours=[Neighbour(id=i, name=n, kind=k, distance_m=round(d)) for i, n, k, d in rows],
        alert_form=form.model_dump(mode="json"),
    )
