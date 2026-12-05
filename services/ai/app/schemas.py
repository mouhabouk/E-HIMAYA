"""Request and response bodies of the inference API (contract: docs/api/phase-3-contract.md §6)."""

from typing import Literal

from pydantic import BaseModel, Field

Category = Literal[
    "sos", "fire", "flood", "traffic_accident", "drowning", "landslide", "chemical_leak", "medical", "other"
]
Hazard = Literal[
    "gas", "chemical", "electricity", "explosion", "fuel", "building_collapse", "spreading_fire", "rising_water"
]
TextLanguage = Literal["ar", "ar_latn", "fr", "en", "other"]


class TranscribeIn(BaseModel):
    url: str = Field(max_length=4096)
    # Forced language; None = detected among ar, fr, en.
    language: Literal["ar", "fr", "en"] | None = None
    # Vocabulary hint of the caller (the commander's orders, AI5b); None = the default hint for Arabic.
    prompt: str | None = Field(default=None, max_length=800)


class Segment(BaseModel):
    start: float
    end: float
    text: str


class TranscribeOut(BaseModel):
    text: str
    language: str
    language_probability: float
    duration_s: float
    segments: list[Segment]
    model: str


class TranslateIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=32)
    # French and English (Opus-MT), the languages of the multilingual model (report 21, ص1), or «auto»: the service
    # tells the language of the texts among the multilingual ones (422 language_unknown when it cannot).
    source: str = Field(pattern=r"^(fr|en|auto|[a-z]{2})$")


class TranslateOut(BaseModel):
    texts: list[str]
    model: str
    # The language translated from (the detected one for «auto»).
    source: str | None = None


class EmbedIn(BaseModel):
    texts: list[str] = Field(min_length=1, max_length=64)


class EmbedOut(BaseModel):
    vectors: list[list[float]]
    dim: int
    model: str


class ExtractIn(BaseModel):
    text: str = Field(min_length=1, max_length=20_000)
    reported_category: Category


class Extraction(BaseModel):
    """What the language model reads in a report. Suggestions only: nothing here is applied automatically."""

    language: TextLanguage
    category: Category
    lives_at_risk: bool
    people_trapped: bool
    injured_count: int = Field(ge=0, le=10_000)
    deaths_reported: bool
    hazards: list[Hazard] = Field(max_length=8)
    keywords: list[str] = Field(max_length=8)
    summary_ar: str = Field(max_length=600)
    confidence: float = Field(ge=0, le=1)


class ExtractOut(Extraction):
    model: str


class TidyIn(BaseModel):
    text: str = Field(min_length=1, max_length=2000)
    lang: str | None = Field(default=None, max_length=8)


class TidyOut(BaseModel):
    text: str
    model: str
    #: False when the model's answer was refused (a number lost, too short or too long): the transcript as it was.
    tidied: bool


class CapabilityHealth(BaseModel):
    ready: bool
    model: str | None
    detail: str | None = None


class FormalIn(BaseModel):
    text: str = Field(min_length=1, max_length=5000)


class FormalOut(BaseModel):
    text: str
    model: str
    #: False when the model's answer was refused (a number lost, too short or too long): the text as it was.
    formal: bool


class HealthOut(BaseModel):
    transcribe: CapabilityHealth
    translate_fr: CapabilityHealth
    translate_en: CapabilityHealth
    translate_more: CapabilityHealth | None = None
    embed: CapabilityHealth
    extract: CapabilityHealth
