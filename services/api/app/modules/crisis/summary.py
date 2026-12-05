"""The summary of a crisis axis, exported on demand (Yamen 2026-12-04: «تصدير حوصلة أزمة في صيغة PDF»).

No new document engine and no copy: the summary is a document of the reports engine (analytics/documents.py, the same
cover, the same small-count rule, PDF, Excel and CSV), built from the axis itself: its card and closing record, the
figures of the axis and its sub-axes, the timeline, the recommendations and decisions, and the lessons. Like the
decision window's reports it is exported when asked and not kept in the repository. No name of a person, phone number
or victim is printed: the timeline gives what happened and when, not who.
"""

from datetime import UTC, datetime

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.modules.analytics import domain as analytics_domain
from app.modules.analytics import service as analytics
from app.modules.analytics.documents import Column, Content, Section
from app.modules.crisis import schemas, service
from app.modules.crisis.models import Axis, AxisEvent, AxisLesson, Directive

KIND = "crisis_summary"


def _l(ar: str, fr: str, en: str) -> dict[str, str]:
    return {"ar": ar, "fr": fr, "en": en}


_PARTNER_MEANS = {
    "personnel": _l("الأفراد", "Personnel", "Personnel"),
    "vehicles": _l("العربات", "Véhicules", "Vehicles"),
    "aircraft": _l("الطائرات", "Aéronefs", "Aircraft"),
    "boats": _l("الزوارق", "Embarcations", "Boats"),
    "machines": _l("الآليات", "Engins", "Machines"),
}


_FMT = "%Y-%m-%d %H:%M"

_AXIS_KINDS = {
    "flood": _l("فيضانات", "Inondations", "Floods"),
    "forest_fire": _l("حرائق غابات", "Feux de forêt", "Forest fires"),
    "storm": _l("عاصفة", "Tempête", "Storm"),
    "earthquake": _l("زلزال أو انزلاق", "Séisme ou glissement", "Earthquake or landslide"),
    "technological": _l("حادث تكنولوجي", "Accident technologique", "Technological accident"),
    "health": _l("أزمة صحية", "Crise sanitaire", "Health crisis"),
    "other": _l("أخرى", "Autre", "Other"),
}
_STATE = {
    "open": _l("مفتوح", "Ouvert", "Open"),
    "partial": _l("مغلق جزئيًا (يُعاد فتحه بأمر القائد)", "Clos partiellement", "Partially closed"),
    "final": _l("مغلق نهائيًا", "Clos définitivement", "Finally closed"),
}
_FIGURES = (
    ("incidents", _l("التدخلات الملحقة", "Interventions rattachées", "Attached interventions")),
    ("deceased", _l("الوفيات", "Décès", "Deaths")),
    ("injured", _l("الإصابات", "Blessés", "Injured")),
    ("injured_serious", _l("منها إصابات خطيرة", "Dont graves", "Of which serious")),
    ("transported", _l("المنقولون إلى المستشفى", "Transportés à l'hôpital", "Taken to hospital")),
    ("rescued", _l("المُنقَذون", "Secourus", "Rescued")),
    ("evacuated", _l("المُجلَون", "Évacués", "Evacuated")),
    ("shelters", _l("مراكز الإيواء", "Centres d'hébergement", "Shelters")),
    ("sheltered", _l("المُؤوَون", "Hébergés", "Sheltered")),
    ("resources", _l("الموارد المسخّرة", "Moyens engagés", "Resources engaged")),
    ("volunteers", _l("المتطوعون", "Volontaires", "Volunteers")),
    ("decisions", _l("القرارات والتوصيات", "Décisions et recommandations", "Decisions and recommendations")),
)
_ITEM = Column(_l("البند", "Élément", "Item"))
_VALUE = Column(_l("القيمة", "Valeur", "Value"))


def _when(at: datetime | None) -> str:
    return at.astimezone(analytics_domain.TUNIS_TZ).strftime(_FMT) if at else "—"


def _since(changes: list[str]) -> dict[str, str] | None:
    """The figures of a closed axis are those of its closing record; what changed since is said under the table."""
    if not changes:
        return None
    text = " · ".join(changes)
    head = _l(
        "حصيلة محضر الإغلاق. تحيين بعد الإغلاق: ",
        "Bilan du procès-verbal de clôture. Mis à jour depuis : ",
        "Figures of the closing record. Updated since: ",
    )
    return {code: head[code] + text for code in head}


async def content(session: AsyncSession, axis: Axis, lang: str) -> Content:
    members = await service.family(session, axis)
    ids = [m.id for m in members]
    live = await service.figures(session, ids)
    # Audit 2026-12-05, item 1: a closed axis shows the figures of its closing record, the same ones the partner
    # bodies and the national memory read; a change made since the closing shows as a line of its own.
    closed_figures = (axis.closing or {}) if axis.status == "closed" else {}
    known = schemas.Figures.model_fields
    figures = (
        schemas.Figures.model_validate({k: v for k, v in closed_figures.items() if k in known})
        if closed_figures
        else live
    )
    since = [
        f"{label[lang]}: {int(getattr(figures, key))} → {int(getattr(live, key))}"
        for key, label in _FIGURES
        if closed_figures and int(getattr(live, key)) != int(getattr(figures, key))
    ]
    codes = await service.codes_of(session, axis)
    names = await analytics.gouvernorat_names(session)
    state = axis.closure if axis.status == "closed" and axis.closure else "open"
    closing = axis.closing or {}
    end = axis.closed_at or datetime.now(UTC)
    hours = round((end - axis.opened_at).total_seconds() / 3600, 1)

    card = Section(
        _l("بطاقة الأزمة", "Fiche de la crise", "Crisis record"),
        [_ITEM, _VALUE],
        [
            [_l("المحور", "Axe", "Axis")[lang], axis.number],
            [_l("الاسم", "Nom", "Name")[lang], axis.name],
            [_l("النوع", "Type", "Kind")[lang], _AXIS_KINDS.get(axis.kind, _AXIS_KINDS["other"])[lang]],
            [_l("النطاق", "Portée", "Scope")[lang], axis.scope],
            [_l("المستوى", "Niveau", "Level")[lang], axis.level],
            [_l("الحالة", "État", "State")[lang], _STATE[state][lang]],
            [_l("الفتح", "Ouverture", "Opened")[lang], _when(axis.opened_at)],
            [_l("الإغلاق", "Clôture", "Closed")[lang], _when(axis.closed_at)],
            [_l("المدة (ساعة)", "Durée (h)", "Duration (h)")[lang], hours],
            [_l("حوصلة الإغلاق", "Bilan de clôture", "Closing summary")[lang], closing.get("summary") or "—"],
        ],
    )
    toll = Section(
        _l("الحصيلة", "Bilan chiffré", "Figures"),
        [_ITEM, Column(_l("العدد", "Nombre", "Count"), count=True)],
        [[label[lang], int(getattr(figures, key))] for key, label in _FIGURES],
        note=_since(since)
        or _l(
            "حصيلة المحور ومحاوره الجهوية، من بيانات المحور نفسها.",
            "Bilan de l'axe et de ses sous-axes, tiré de l'axe lui-même.",
            "The axis and its sub-axes, read from the axis itself.",
        ),
    )
    by_kind = Section(
        _l("الموارد حسب النوع", "Moyens par type", "Resources by kind"),
        [Column(_l("النوع", "Type", "Kind")), Column(_l("العدد", "Nombre", "Count"), count=True)],
        [[k, v] for k, v in sorted(figures.resources_by_kind.items())],
    )
    partners = Section(
        _l("وسائل الجهات الشريكة", "Moyens des partenaires", "Partner bodies' means"),
        [Column(_l("الوسيلة", "Moyen", "Means")), Column(_l("العدد", "Nombre", "Count"), count=True)],
        [[_PARTNER_MEANS[k][lang], v] for k, v in figures.partner_means.items()],
        note=_l(
            "آخر تحيين لكل مقعد شريك نشط في القاعة.",
            "Dernière mise à jour de chaque siège partenaire actif.",
            "The latest update of each active partner seat.",
        ),
    )
    places = Section(
        _l("الولايات", "Gouvernorats", "Governorates"),
        [Column(_l("الولاية", "Gouvernorat", "Governorate")), Column(_l("المستوى", "Niveau", "Level"))],
        [
            [names.get(m.gouvernorat_code, {}).get(lang, str(m.gouvernorat_code)), m.level]
            for m in members
            if m.gouvernorat_code
        ],
    )
    directives = list(
        await session.scalars(select(Directive).where(Directive.axis_id.in_(ids)).order_by(Directive.issued_at))
    )
    decided = Section(
        _l("القرارات والتوصيات", "Décisions et recommandations", "Decisions and recommendations"),
        [
            Column(_l("الرقم", "N°", "No.")),
            Column(_l("النوع", "Type", "Kind")),
            Column(_l("النص", "Texte", "Text")),
            Column(_l("التاريخ", "Date", "Date")),
            Column(_l("الحالة", "Statut", "Status")),
        ],
        [[d.number, d.kind, d.body, _when(d.issued_at), d.status] for d in directives],
    )
    lessons = list(
        await session.scalars(
            select(AxisLesson)
            .where(AxisLesson.axis_id == axis.id, AxisLesson.status != "dropped")
            .order_by(AxisLesson.created_at)
        )
    )
    learned = Section(
        _l("الدروس المستفادة والتوصيات", "Enseignements et recommandations", "Lessons and recommendations"),
        [
            Column(_l("النوع", "Type", "Kind")),
            Column(_l("النص", "Texte", "Text")),
            Column(_l("الحالة", "Statut", "Status")),
        ],
        [[r.kind, r.text, r.status] for r in lessons],
    )
    events = list(
        await session.scalars(select(AxisEvent).where(AxisEvent.axis_id.in_(ids)).order_by(AxisEvent.at).limit(500))
    )
    timeline = Section(
        _l("الخط الزمني", "Chronologie", "Timeline"),
        [Column(_l("الوقت", "Heure", "Time")), Column(_l("الحدث", "Événement", "Event"))],
        [[_when(e.at), e.kind] for e in events],
    )
    return Content(
        title=f"{_l('حوصلة أزمة', 'Synthèse de crise', 'Crisis summary')[lang]}: {axis.name} ({axis.number})",
        kind=KIND,
        lang=lang,
        period=(axis.opened_at.astimezone(analytics_domain.TUNIS_TZ).date().isoformat(), end.date().isoformat()),
        gouvernorats=[names.get(c, {}).get(lang, str(c)) for c in codes] or [_l("وطني", "National", "National")[lang]],
        filters=[],
        min_cell=get_settings().analytics_min_cell,
        generated_at=datetime.now(UTC),
        sections=[card, toll, by_kind, partners, places, decided, learned, timeline],
    )
