"""OS1: the alerts also as OASIS CAP 1.2 XML (Yamen 2026-11-15, docs/phase-os1/design-os1.md).

Export only: nothing is sent. Every geographic alert (drawn area, délégations or gouvernorats) gets a CAP message when
it is published (``Alert``) and when it is cancelled (``Cancel``); every beach alert of the coastal worker gets one
when it opens (``Alert``, or ``Update`` when the same beach rises to red the same day). Each message is kept as built
(``notify.cap_alert``) and served by ``cap_router``: to the room always, to the partners with their key, and to everyone
once the system administrator opened the public feed on the Office's written approval.

Not exported: informational messages, drafts, messages to institutions or to one person, the institutions' camera
early warning (private and not confirmed), the shadow model of the beaches, and nothing personal.

The XML is built with the standard library (it only writes, it never parses what others send).
"""

from __future__ import annotations

import hashlib
import secrets
import uuid
import xml.etree.ElementTree as ET
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, time, timedelta
from typing import Any
from zoneinfo import ZoneInfo

from sqlalchemy import func, select, text
from sqlalchemy.ext.asyncio import AsyncSession

from app.modules.features import service as features
from app.modules.notify.models import CapAlert, Message
from app.modules.settings import domain as settings_domain
from app.modules.settings import service as settings_service

NS = "urn:oasis:names:tc:emergency:cap:1.2"
ATOM = "http://www.w3.org/2005/Atom"
TUNIS = ZoneInfo("Africa/Tunis")
LANGS = {"ar": "ar-TN", "fr": "fr-TN", "en": "en"}
# A CAP polygon is a closed ring of «lat,lon» pairs; receivers (cell broadcast first) want few points.
MAX_POINTS = 100
TOLERANCES = (0.0, 0.0005, 0.001, 0.003, 0.01, 0.03, 0.1)

SEVERITY = {"extreme": "Extreme", "high": "Severe", "medium": "Moderate", "low": "Minor"}
COASTAL_SEVERITY = {"red": "Severe", "yellow": "Moderate"}
CATEGORY = {
    "heavy_rain": "Met",
    "flood": "Met",
    "storm": "Met",
    "wind": "Met",
    "heat_wave": "Met",
    "cold_wave": "Met",
    "sea": "Met",
    "forest_fire": "Fire",
    "chemical": "CBRNE",
    "other": "Other",
    "drowning": "Safety",
}
# When no hazard is named: the alert's category.
CATEGORY_OF_KIND = {"weather": "Met", "climate": "Env", "hazard": "Safety"}
EVENT: dict[str, tuple[str, str, str]] = {
    "heavy_rain": ("أمطار غزيرة", "Fortes pluies", "Heavy rain"),
    "flood": ("فيضان", "Inondation", "Flood"),
    "storm": ("عاصفة رعدية", "Orage", "Thunderstorm"),
    "wind": ("رياح قوية", "Vents forts", "Strong wind"),
    "heat_wave": ("موجة حر", "Vague de chaleur", "Heat wave"),
    "cold_wave": ("موجة برد", "Vague de froid", "Cold wave"),
    "sea": ("بحر هائج", "Mer agitée", "Rough sea"),
    "forest_fire": ("حريق غابات", "Feu de forêt", "Forest fire"),
    "chemical": ("تسرّب مواد خطرة", "Fuite de matières dangereuses", "Hazardous materials leak"),
    "other": ("خطر", "Danger", "Hazard"),
    "drowning": ("خطر الغرق في الشاطئ", "Risque de noyade", "Drowning risk"),
    "weather": ("تنبيه جوي", "Alerte météo", "Weather alert"),
    "climate": ("تنبيه مناخي", "Alerte climatique", "Climate alert"),
    "hazard": ("تنبيه خطر", "Alerte danger", "Hazard alert"),
}
# Proposed when the editor leaves them empty: (urgency, certainty, responseType).
DEFAULTS: dict[str, tuple[str, str, str]] = {
    "forest_fire": ("Immediate", "Observed", "Avoid"),
    "chemical": ("Immediate", "Observed", "Shelter"),
    "flood": ("Expected", "Likely", "Prepare"),
    "drowning": ("Expected", "Likely", "Avoid"),
}
FALLBACK = ("Expected", "Likely", "Monitor")
URGENCY = ("Immediate", "Expected", "Future")
CERTAINTY = ("Observed", "Likely", "Possible")
RESPONSE = ("Shelter", "Evacuate", "Prepare", "Execute", "Avoid", "Monitor", "Assess", "None")
# The beach alerts are written by rules, not by an agent: one fixed text per level.
COASTAL_TEXT = {
    "red": {
        "headline": {
            "ar": "الراية الحمراء: السباحة خطرة في شاطئ {name}",
            "fr": "Drapeau rouge : baignade dangereuse à {name}",
            "en": "Red flag: swimming is dangerous at {name}",
        },
        "description": {
            "ar": "خطر غرق مرتفع اليوم في هذا الشاطئ (الأمواج والتيارات والرياح).",
            "fr": "Risque de noyade élevé aujourd'hui sur cette plage (vagues, courants et vent).",
            "en": "High drowning risk today on this beach (waves, currents and wind).",
        },
        "instruction": {
            "ar": "لا تسبحوا، واتبعوا تعليمات أعوان الحراسة. للنجدة: 198.",
            "fr": "Ne vous baignez pas et suivez les consignes des surveillants. Secours : 198.",
            "en": "Do not swim and follow the lifeguards' instructions. Emergency: 198.",
        },
    },
    "yellow": {
        "headline": {
            "ar": "الراية الصفراء: الحذر في شاطئ {name}",
            "fr": "Drapeau jaune : prudence à {name}",
            "en": "Yellow flag: take care at {name}",
        },
        "description": {
            "ar": "خطر غرق متوسط اليوم في هذا الشاطئ.",
            "fr": "Risque de noyade modéré aujourd'hui sur cette plage.",
            "en": "Moderate drowning risk today on this beach.",
        },
        "instruction": {
            "ar": "اسبحوا قرب الحراسة فقط، وراقبوا الأطفال. للنجدة: 198.",
            "fr": "Baignez-vous près des surveillants seulement et surveillez les enfants. Secours : 198.",
            "en": "Swim only near the lifeguards and watch the children. Emergency: 198.",
        },
    },
}


@dataclass
class Area:
    desc: dict[str, str]
    polygons: list[list[tuple[float, float]]] = field(default_factory=list)  # rings of (lon, lat)
    circles: list[tuple[float, float, float]] = field(default_factory=list)  # (lat, lon, km)
    gouvernorats: list[str] = field(default_factory=list)  # ISO 3166-2
    delegations: list[str] = field(default_factory=list)  # INS codes


@dataclass
class Draft:
    """What a CAP message says, whatever its source."""

    identifier: str
    msg_type: str
    status: str
    sent: datetime
    expires: datetime
    category: str
    event_key: str
    severity: str
    urgency: str
    certainty: str
    response: str
    headline: dict[str, str]
    description: dict[str, str]
    instruction: dict[str, str]
    area: Area
    web_id: str
    references: list[tuple[str, datetime]] = field(default_factory=list)
    weather: bool = False
    # OS20-1: a report shared with a partner body is «Restricted» to it (CAP 1.2 §3.2.1: the restriction says who).
    scope: str = "Public"
    restriction: str | None = None


def cap_time(at: datetime) -> str:
    """CAP dates: seconds and a numeric offset, never «Z» (CAP 1.2 §3.3.2)."""
    return at.astimezone(TUNIS).replace(microsecond=0).isoformat()


def _sub(parent: ET.Element, tag: str, value: str | None = None) -> ET.Element:
    element = ET.SubElement(parent, f"{{{NS}}}{tag}")
    if value is not None:
        element.text = value
    return element


def _ring(points: list[tuple[float, float]]) -> str:
    closed = points if points[0] == points[-1] else [*points, points[0]]
    return " ".join(f"{lat:.5f},{lon:.5f}" for lon, lat in closed)


def render(draft: Draft, settings: dict[str, Any]) -> str:
    """The CAP 1.2 document (UTF-8 text with its XML declaration)."""
    ET.register_namespace("", NS)
    root = ET.Element(f"{{{NS}}}alert")
    _sub(root, "identifier", draft.identifier)
    _sub(root, "sender", settings["sender"])
    _sub(root, "sent", cap_time(draft.sent))
    _sub(root, "status", draft.status)
    _sub(root, "msgType", draft.msg_type)
    _sub(root, "source", "e-Himaya")
    _sub(root, "scope", draft.scope)
    if draft.restriction:
        _sub(root, "restriction", draft.restriction)
    if draft.status == "Test":
        _sub(root, "note", "Test: e-Himaya trial / رسالة تجربة / message de test")
    if draft.references:
        _sub(root, "references", " ".join(f"{settings['sender']},{i},{cap_time(t)}" for i, t in draft.references))
    cancelled = draft.msg_type == "Cancel"
    event = EVENT.get(draft.event_key, EVENT["other"])
    authority = settings.get("weather_authority") or {}
    for lang, code in LANGS.items():
        headline = (draft.headline.get(lang) or "").strip()
        if not headline:
            continue
        info = _sub(root, "info")
        _sub(info, "language", code)
        _sub(info, "category", draft.category)
        _sub(info, "event", event[("ar", "fr", "en").index(lang)])
        _sub(info, "responseType", "AllClear" if cancelled else draft.response)
        _sub(info, "urgency", "Past" if cancelled else draft.urgency)
        _sub(info, "severity", "Minor" if cancelled else draft.severity)
        _sub(info, "certainty", "Observed" if cancelled else draft.certainty)
        code_el = _sub(info, "eventCode")
        _sub(code_el, "valueName", "e-himaya:hazard")
        _sub(code_el, "value", draft.event_key)
        _sub(info, "effective", cap_time(draft.sent))
        _sub(info, "expires", cap_time(draft.expires))
        names = settings["sender_name"]
        _sub(info, "senderName", names.get(lang) or names["fr"])
        _sub(info, "headline", headline)
        description = (draft.description.get(lang) or "").strip()
        if description:
            _sub(info, "description", description)
        instruction = (draft.instruction.get(lang) or "").strip()
        if instruction and not cancelled:
            _sub(info, "instruction", instruction)
        if settings.get("web"):
            _sub(info, "web", str(settings["web"]).rstrip("/") + "/" + draft.web_id)
        if settings.get("contact"):
            _sub(info, "contact", settings["contact"])
        if draft.weather and (authority.get(lang) or authority.get("fr")):
            # The weather institute issues the first weather warning (Yamen 2026-11-15); the Office relays it with
            # its safety instructions.
            parameter = _sub(info, "parameter")
            _sub(parameter, "valueName", "e-himaya:first_warning_by")
            _sub(parameter, "value", authority.get(lang) or authority["fr"])
        area = _sub(info, "area")
        _sub(area, "areaDesc", draft.area.desc.get(lang) or draft.area.desc.get("fr") or draft.area.desc["ar"])
        for ring in draft.area.polygons:
            _sub(area, "polygon", _ring(ring))
        for lat, lon, km in draft.area.circles:
            _sub(area, "circle", f"{lat:.5f},{lon:.5f} {km:g}")
        for iso in draft.area.gouvernorats:
            geocode = _sub(area, "geocode")
            _sub(geocode, "valueName", "ISO3166-2")
            _sub(geocode, "value", iso)
        for ins in draft.area.delegations:
            geocode = _sub(area, "geocode")
            _sub(geocode, "valueName", "INS:delegation")
            _sub(geocode, "value", ins)
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


# ---------------------------------------------------------------- sources


def exportable(message: Message) -> bool:
    """A published geographic alert for everyone (never an informational message, nor one for a few)."""
    return message.kind == "alert" and message.audience in (None, "all")


async def _message_area(session: AsyncSession, message: Message) -> Area:
    names = await session.execute(
        text("SELECT code, iso_code, name_ar, name_fr, name_en FROM geo.gouvernorat WHERE code = ANY(:codes)"),
        {"codes": list(message.gouvernorat_codes or [])},
    )
    gouvernorats = {r.code: r for r in names}
    delegations = (
        await session.execute(
            text(
                "SELECT d.id, d.ins_code, d.name_ar, d.name_fr, coalesce(d.name_en, d.name_fr) AS name_en, "
                "g.iso_code FROM geo.delegation d JOIN geo.gouvernorat g ON g.code = d.gouvernorat_code "
                "WHERE d.id = ANY(:ids) ORDER BY d.id"
            ),
            {"ids": list(message.delegation_ids or [])},
        )
    ).all()
    polygons: list[list[tuple[float, float]]] = []
    touched: list[str] = []
    if message.area_polygon is not None:
        for tolerance in TOLERANCES:
            raw = await session.scalar(
                text(
                    "SELECT json_agg(ST_AsGeoJSON(ST_ExteriorRing(p.geom), 5)::json) "
                    "FROM notify.message m, LATERAL ST_Dump(ST_SimplifyPreserveTopology(m.area_polygon, :tol)) p "
                    "WHERE m.id = :mid AND GeometryType(p.geom) = 'POLYGON'"
                ),
                {"mid": message.id, "tol": tolerance},
            )
            rings = [[(float(x), float(y)) for x, y in ring["coordinates"]] for ring in (raw or [])]
            polygons = [ring for ring in rings if len(ring) >= 4]
            if all(len(ring) <= MAX_POINTS for ring in polygons):
                break
        if not gouvernorats and not delegations:
            touched = list(
                await session.scalars(
                    text(
                        "SELECT g.iso_code FROM geo.gouvernorat g, notify.message m "
                        "WHERE m.id = :mid AND ST_Intersects(g.boundary, m.area_polygon) ORDER BY g.code"
                    ),
                    {"mid": message.id},
                )
            )
    if delegations:
        desc = {
            "ar": "معتمديات " + "، ".join(d.name_ar for d in delegations),
            "fr": "Délégations : " + ", ".join(d.name_fr for d in delegations),
            "en": "Delegations: " + ", ".join(d.name_en for d in delegations),
        }
        isos = sorted({d.iso_code for d in delegations})
    elif gouvernorats:
        ordered = [gouvernorats[c] for c in sorted(gouvernorats)]
        desc = {"ar": "ولاية " + "، ".join(g.name_ar for g in ordered)}
        desc |= {"fr": "Gouvernorat(s) : " + ", ".join(g.name_fr for g in ordered)}
        desc |= {"en": "Governorate(s): " + ", ".join(g.name_en for g in ordered)}
        isos = [g.iso_code for g in ordered]
    elif polygons:
        desc = {"ar": "منطقة محدّدة على الخريطة", "fr": "Zone tracée sur la carte", "en": "Area drawn on the map"}
        isos = touched
    else:
        desc = {"ar": "كامل التراب التونسي", "fr": "Toute la Tunisie", "en": "All of Tunisia"}
        isos = ["TN"]
    if not polygons and gouvernorats:
        # Gouvernorats only: their boundaries, simplified, so the receivers need no table of codes.
        for tolerance in TOLERANCES[2:]:
            raw = await session.scalar(
                text(
                    "SELECT json_agg(ST_AsGeoJSON(ST_ExteriorRing(p.geom), 5)::json) FROM geo.gouvernorat g, "
                    "LATERAL ST_Dump(ST_SimplifyPreserveTopology(g.boundary, :tol)) p "
                    "WHERE g.code = ANY(:codes) AND GeometryType(p.geom) = 'POLYGON' AND ST_Area(p.geom) > 0.0005"
                ),
                {"codes": list(gouvernorats), "tol": tolerance},
            )
            rings = [[(float(x), float(y)) for x, y in ring["coordinates"]] for ring in (raw or [])]
            polygons = [ring for ring in rings if len(ring) >= 4]
            if all(len(ring) <= MAX_POINTS for ring in polygons):
                break
    return Area(
        desc=desc,
        polygons=polygons,
        gouvernorats=isos,
        delegations=[d.ins_code for d in delegations if d.ins_code],
    )


# The axis of the export on the permissions page (2026-11-16, features/ideas.py).
AXIS = "idea.cap"


def _identifier(kind: str, source_id: uuid.UUID, suffix: str) -> str:
    return f"TN-ONPC-{kind}-{source_id}-{suffix}"


async def _settings(session: AsyncSession) -> dict[str, Any] | None:
    if await features.off(AXIS):
        return None
    value: dict[str, Any] = await settings_service.get(session, settings_domain.CAP_EXPORT)
    return value


async def _keep(session: AsyncSession, draft: Draft, settings: dict[str, Any], **source: Any) -> CapAlert | None:
    if await session.get(CapAlert, draft.identifier) is not None:
        return None
    row = CapAlert(
        identifier=draft.identifier,
        msg_type=draft.msg_type,
        status=draft.status,
        sent=draft.sent,
        expires=draft.expires,
        headline=draft.headline.get("ar") or next(iter(draft.headline.values()), ""),
        xml=render(draft, settings),
        **source,
    )
    session.add(row)
    await session.flush()
    return row


def proposed(message: Message) -> tuple[str, str, str]:
    """Urgency, certainty and responseType: the editor's, or proposed from the hazard."""
    urgency, certainty, response = DEFAULTS.get(message.hazard or "", FALLBACK)
    return (message.cap_urgency or urgency, message.cap_certainty or certainty, message.cap_response or response)


async def message_draft(
    session: AsyncSession, message: Message, settings: dict[str, Any], msg_type: str = "Alert"
) -> Draft:
    urgency, certainty, response = proposed(message)
    previous = (
        await session.execute(
            select(CapAlert.identifier, CapAlert.sent)
            .where(CapAlert.message_id == message.id, CapAlert.msg_type != "Cancel")
            .order_by(CapAlert.sent)
        )
    ).all()
    sent = (message.cancelled_at if msg_type == "Cancel" else message.published_at) or datetime.now(UTC)
    hazard = message.hazard or ""
    return Draft(
        identifier=_identifier(
            "A",
            message.id,
            {"Cancel": "cancel", "Update": f"update-{message.version}"}.get(msg_type, "alert"),
        ),
        msg_type=msg_type,
        status=settings["status"],
        sent=sent,
        expires=message.expires_at or sent + timedelta(hours=24),
        category=CATEGORY.get(hazard) or CATEGORY_OF_KIND.get(message.category or "", "Other"),
        event_key=hazard or message.category or "other",
        severity=SEVERITY.get(message.severity or "", "Unknown"),
        urgency=urgency,
        certainty=certainty,
        response=response,
        headline=dict(message.title or {}),
        description=dict(message.body or {}),
        instruction=dict(message.instruction or {}),
        area=await _message_area(session, message),
        web_id=str(message.id),
        references=[(r.identifier, r.sent) for r in previous] if msg_type != "Alert" else [],
        weather=message.category in ("weather", "climate"),
    )


async def on_message(session: AsyncSession, message: Message, msg_type: str) -> CapAlert | None:
    """Called on the publication (``Alert``), the update (``Update``, report 19, إ4) and the cancellation
    (``Cancel``) of a message."""
    settings = await _settings(session)
    if settings is None or not exportable(message):
        return None
    if (
        msg_type in ("Cancel", "Update")
        and await session.scalar(select(func.count()).select_from(CapAlert).where(CapAlert.message_id == message.id))
        == 0
    ):
        return None  # published before the export was turned on: nothing to lift or update
    draft = await message_draft(session, message, settings, msg_type)
    return await _keep(session, draft, settings, source="message", message_id=message.id)


async def on_coastal(
    session: AsyncSession,
    alert_id: uuid.UUID,
    feature_id: uuid.UUID,
    name: str,
    day: date,
    level: str,
    simulated: bool,
) -> CapAlert | None:
    """Called when the coastal worker opens a beach alert (yellow or red)."""
    settings = await _settings(session)
    if settings is None or not settings.get("coastal", True) or level not in COASTAL_TEXT:
        return None
    place = (
        await session.execute(
            text(
                "SELECT ST_Y(f.location::geometry) AS lat, ST_X(f.location::geometry) AS lon, g.iso_code "
                "FROM geo.layer_feature f LEFT JOIN geo.gouvernorat g ON g.code = f.gouvernorat_code WHERE f.id = :id"
            ),
            {"id": feature_id},
        )
    ).first()
    if place is None:
        return None
    from app.modules.coastal.models import CoastalAlert  # the coastal worker imports this module

    earlier = (
        await session.execute(
            select(CapAlert.identifier, CapAlert.sent)
            .join(CoastalAlert, CoastalAlert.id == CapAlert.coastal_alert_id)
            .where(CoastalAlert.feature_id == feature_id, CoastalAlert.day == day, CoastalAlert.id != alert_id)
            .order_by(CapAlert.sent)
        )
    ).all()
    texts = COASTAL_TEXT[level]
    now = datetime.now(UTC)
    end = datetime.combine(day + timedelta(days=1), time(0), TUNIS)
    draft = Draft(
        identifier=_identifier("B", alert_id, level),
        msg_type="Update" if earlier else "Alert",
        status="Test" if simulated else settings["status"],
        sent=now,
        expires=max(end, now + timedelta(hours=1)),
        category="Safety",
        event_key="drowning",
        severity=COASTAL_SEVERITY[level],
        urgency="Expected",
        certainty="Likely",
        response="Avoid",
        headline={lang: value.format(name=name) for lang, value in texts["headline"].items()},
        description=dict(texts["description"]),
        instruction=dict(texts["instruction"]),
        area=Area(
            desc={"ar": f"شاطئ {name}", "fr": f"Plage : {name}", "en": f"Beach: {name}"},
            circles=[(float(place.lat), float(place.lon), float(settings.get("beach_radius_km", 1.5)))],
            gouvernorats=[place.iso_code] if place.iso_code else [],
        ),
        web_id=f"beach/{feature_id}",
        references=[(r.identifier, r.sent) for r in earlier],
    )
    return await _keep(session, draft, settings, source="coastal", coastal_alert_id=alert_id)


# ---------------------------------------------------------------- the feed


def feed(rows: list[CapAlert], settings: dict[str, Any], base: str, key: str | None) -> str:
    """Atom index of the active CAP messages (the form of the WMO Register of Alerting Authorities)."""
    ET.register_namespace("", ATOM)
    suffix = f"?key={key}" if key else ""
    root = ET.Element(f"{{{ATOM}}}feed")
    ET.SubElement(root, f"{{{ATOM}}}id").text = f"{base}/feed.atom"
    ET.SubElement(root, f"{{{ATOM}}}title").text = f"e-Himaya CAP 1.2 · {settings['sender_name']['fr']}"
    newest = max((r.sent for r in rows), default=datetime.now(UTC))
    ET.SubElement(root, f"{{{ATOM}}}updated").text = cap_time(newest)
    author = ET.SubElement(root, f"{{{ATOM}}}author")
    ET.SubElement(author, f"{{{ATOM}}}name").text = settings["sender_name"]["fr"]
    ET.SubElement(root, f"{{{ATOM}}}link", rel="self", href=f"{base}/feed.atom")
    for row in rows:
        entry = ET.SubElement(root, f"{{{ATOM}}}entry")
        ET.SubElement(entry, f"{{{ATOM}}}id").text = row.identifier
        ET.SubElement(entry, f"{{{ATOM}}}title").text = row.headline
        ET.SubElement(entry, f"{{{ATOM}}}updated").text = cap_time(row.sent)
        ET.SubElement(
            entry,
            f"{{{ATOM}}}link",
            rel="alternate",
            type="application/cap+xml",
            href=f"{base}/alerts/{row.identifier}.xml{suffix}",
        )
    ET.indent(root)
    return '<?xml version="1.0" encoding="UTF-8"?>\n' + ET.tostring(root, encoding="unicode") + "\n"


def active_query(now: datetime, public: bool) -> Any:
    """The CAP messages of the feed: the last of each alert, not lifted and not expired (the tests too for partners)."""
    group = func.coalesce(CapAlert.message_id, CapAlert.coastal_alert_id)
    ranked = select(
        CapAlert.identifier, func.row_number().over(partition_by=group, order_by=CapAlert.sent.desc()).label("rank")
    ).subquery()
    latest = select(ranked.c.identifier).where(ranked.c.rank == 1)
    query = select(CapAlert).where(
        CapAlert.identifier.in_(latest), CapAlert.msg_type != "Cancel", CapAlert.expires > now
    )
    if public:
        query = query.where(CapAlert.status == "Actual")
    return query.order_by(CapAlert.sent.desc()).limit(200)


# ---------------------------------------------------------------- partner keys


def new_key() -> tuple[str, bytes, str]:
    """A partner key shown once: (key, its SHA-256, its last four characters)."""
    key = "cap_" + secrets.token_urlsafe(32)
    return key, hash_key(key), key[-4:]


def hash_key(key: str) -> bytes:
    return hashlib.sha256(key.encode()).digest()
