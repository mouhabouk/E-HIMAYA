"""Awareness booklets (Yamen 2026-12-06, additions/47-community-booklet): printed booklets the citizen app and the
institutions' space offer for download, in the system administrator's hands.

* «شركاء في الوقاية»: community and institutional participation in prevention and safety, after the method of the WHO
  Eastern Mediterranean office's «Community-based initiatives training manual» (2012), with the «سلامتي» unit.
* «دليل الميسّر»: the facilitator's guide that runs the awareness sessions of the first booklet.

Each booklet ships in two editions built from the same HTML in docs/booklets/: the printed PDF
(scripts/booklets/build.js) and a Word file the reader can edit and adapt (scripts/booklets/word.py); no table: a new
edition is a new file. Each booklet is a button of the catalogue page ``citizen_booklets``: the list leaves out what the
administrator hid for the caller and both downloads answer 403 feature_hidden (``features.service.guard``), so the app
and the portal hide it alike.
"""

from dataclasses import dataclass
from pathlib import Path
from typing import Annotated, Literal

from fastapi import APIRouter, Depends, Query
from fastapi.responses import FileResponse
from pydantic import BaseModel

from app.core.security import Principal, get_optional_principal
from app.modules.features import service as features

router = APIRouter(prefix="/api/v1", tags=["booklets"])
DIR = Path(__file__).with_name("booklets")
PAGE = "citizen_booklets"
Format = Literal["pdf", "docx"]
MEDIA: dict[str, str] = {
    "pdf": "application/pdf",
    "docx": "application/vnd.openxmlformats-officedocument.wordprocessingml.document",
}


@dataclass(frozen=True)
class Booklet:
    key: str
    title: dict[str, str]
    summary: dict[str, str]
    audience: dict[str, str]
    pages: int

    @property
    def feature(self) -> str:
        return f"{PAGE}.{self.key}"

    def path(self, fmt: Format = "pdf") -> Path:
        return DIR / f"{self.key}.{fmt}"


BOOKLETS: tuple[Booklet, ...] = (
    Booklet(
        "community",
        {
            "ar": "شركاء في الوقاية: كتيّب المشاركة المجتمعية والمؤسساتية",
            "fr": "Partenaires de la prévention : livret de participation communautaire",
            "en": "Partners in prevention: community participation booklet",
        },
        {
            "ar": "لماذا نشارك، التبليغ الصحيح، ماذا أفعل عند وقوع حادث (حريق، اختناق، حروق، نزيف...)، "
            "«سلامتي» في كل المجالات، الوقاية في المؤسسات، المتطوعون، "
            "خريطة مخاطر الحي، ومن الفكرة إلى المبادرة.",
            "fr": "Pourquoi participer, bien signaler, que faire face à un accident (incendie, étouffement, brûlures, "
            "saignement...), « Ma sécurité » partout, la prévention dans les établissements, "
            "les bénévoles, la carte des risques du quartier, de l'idée à l'initiative.",
            "en": "Why take part, reporting well, what to do in an accident (fire, choking, burns, bleeding...), "
            "«My safety» everywhere, prevention in institutions, volunteers, the "
            "neighbourhood risk map, from idea to initiative.",
        },
        {
            "ar": "المواطنون، والمؤسسات، والجمعيات، والمتطوعون",
            "fr": "Citoyens, établissements, associations, bénévoles",
            "en": "Citizens, institutions, associations, volunteers",
        },
        53,
    ),
    Booklet(
        "facilitator",
        {
            "ar": "دليل الميسّر: تنشيط حصص المشاركة المجتمعية والسلامة",
            "fr": "Guide de l'animateur : séances de participation et de sécurité",
            "en": "Facilitator's guide: community participation and safety sessions",
        },
        {
            "ar": "دور الميسّر ومهامه، وخطط الحصص وحدة وحدة، وبرامج جاهزة حسب الجمهور، ونماذج الحضور والتقييم والتقرير.",
            "fr": "Le rôle et les missions de l'animateur, les plans de séance, des programmes prêts par public, les "
            "formulaires de présence, d'évaluation et de rapport.",
            "en": "The facilitator's role and tasks, session plans unit by unit, ready programmes by audience, "
            "attendance, evaluation and report forms.",
        },
        {
            "ar": "أعوان الحماية المدنية، والمعلمون، والجمعيات، ومسؤولو السلامة",
            "fr": "Agents de la protection civile, enseignants, associations, responsables sécurité",
            "en": "Civil protection staff, teachers, associations, safety officers",
        },
        21,
    ),
)


class BookletOut(BaseModel):
    key: str
    title: dict[str, str]
    summary: dict[str, str]
    audience: dict[str, str]
    pages: int
    size_bytes: int
    url: str
    word_size_bytes: int
    word_url: str


class BookletList(BaseModel):
    items: list[BookletOut]


@router.get("/booklets", response_model=BookletList)
async def list_booklets(principal: Annotated[Principal | None, Depends(get_optional_principal)]) -> BookletList:
    """The booklets the caller may open (anonymous too): the citizen app and the portal show this list as it is."""
    hidden = set(await features.hidden_keys(principal, ("citizen_app",)))
    return BookletList(
        items=[
            BookletOut(
                key=b.key,
                title=b.title,
                summary=b.summary,
                audience=b.audience,
                pages=b.pages,
                size_bytes=b.path("pdf").stat().st_size,
                url=f"/api/v1/booklets/{b.key}",
                word_size_bytes=b.path("docx").stat().st_size,
                word_url=f"/api/v1/booklets/{b.key}?format=docx",
            )
            for b in BOOKLETS
            if b.feature not in hidden
        ]
    )


def _download(booklet: Booklet) -> object:
    async def download(
        format: Annotated[Format, Query(description="pdf: the printed booklet; docx: the Word edition")] = "pdf",
    ) -> FileResponse:
        return FileResponse(
            booklet.path(format),
            media_type=MEDIA[format],
            filename=f"e-himaya-{booklet.key}.{format}",
            headers={"Cache-Control": "public, max-age=3600"},
        )

    download.__name__ = f"booklet_{booklet.key}"
    download.__doc__ = f"The booklet «{booklet.title['ar']}»: printed (PDF, A5) or Word (DOCX)."
    return download


for _b in BOOKLETS:
    router.add_api_route(
        f"/booklets/{_b.key}",
        _download(_b),  # type: ignore[arg-type]
        methods=["GET"],
        response_class=FileResponse,
        responses={200: {"content": {media: {} for media in MEDIA.values()}}},
    )
