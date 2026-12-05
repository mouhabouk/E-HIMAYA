import json
from typing import Any

import httpx
import numpy as np
import pytest
from fastapi.testclient import TestClient

from app import models
from app.main import app
from app.models import detect_text_language, mean_pool, split_sentences
from tests.conftest import AUTH

VALID = {
    "language": "fr",
    "category": "fire",
    "lives_at_risk": True,
    "people_trapped": True,
    "injured_count": 2,
    "deaths_reported": False,
    "hazards": ["gas", "gas", "spreading_fire"],
    "keywords": ["incendie", " immeuble ", ""],
    "summary_ar": "حريق في عمارة مع أشخاص عالقين.",
    "confidence": 0.9,
}


def ollama(handler: Any) -> None:
    app.state.http = httpx.AsyncClient(transport=httpx.MockTransport(handler))


def test_service_token_is_required(client: TestClient) -> None:
    assert client.post("/v1/embed", json={"texts": ["x"]}).status_code == 401
    assert client.post("/v1/embed", json={"texts": ["x"]}, headers={"Authorization": "Bearer wrong"}).status_code == 401
    assert client.get("/health/live").status_code == 200


def test_missing_models_answer_503(client: TestClient) -> None:
    assert client.post("/v1/embed", json={"texts": ["x"]}, headers=AUTH).json() == {"detail": "model_unavailable"}
    r = client.post("/v1/translate", json={"texts": ["Bonjour"], "source": "fr"}, headers=AUTH)
    assert r.status_code == 503
    r = client.post("/v1/transcribe", json={"url": "http://seaweedfs:8333/x"}, headers=AUTH)
    assert r.status_code == 503


def test_health_lists_capabilities(client: TestClient) -> None:
    ollama(lambda request: httpx.Response(200, json={"models": [{"name": "qwen3:8b"}]}))
    body = client.get("/v1/health", headers=AUTH).json()
    assert body["transcribe"] == {"ready": False, "model": None, "detail": "not installed"}
    assert body["extract"]["ready"] is True


def test_extract_validates_and_cleans_the_model_output(client: TestClient) -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        seen.append(body)
        return httpx.Response(200, json={"message": {"content": json.dumps(VALID)}})

    ollama(handler)
    r = client.post(
        "/v1/extract",
        json={"text": "Incendie dans un immeuble, deux blessés", "reported_category": "fire"},
        headers=AUTH,
    )
    assert r.status_code == 200, r.text
    out = r.json()
    assert out["hazards"] == ["gas", "spreading_fire"]
    assert out["keywords"] == ["incendie", "immeuble"]
    assert out["model"] == "qwen3:8b"
    # Constrained decoding: the JSON schema is sent, the report is delimited as data.
    assert seen[0]["format"]["properties"]["category"]["enum"][0] == "sos"
    assert "<report>" in seen[0]["messages"][1]["content"]
    assert seen[0]["options"]["temperature"] == 0


def test_extract_retries_without_think_for_models_that_refuse_it(client: TestClient) -> None:
    calls: list[bool] = []

    def handler(request: httpx.Request) -> httpx.Response:
        body = json.loads(request.content)
        calls.append("think" in body)
        if "think" in body:
            return httpx.Response(400, json={"error": '"llama3" does not support thinking'})
        return httpx.Response(200, json={"message": {"content": json.dumps(VALID)}})

    ollama(handler)
    r = client.post("/v1/extract", json={"text": "x", "reported_category": "other"}, headers=AUTH)
    assert r.status_code == 200 and calls == [True, False]


@pytest.mark.parametrize(
    ("response", "status", "detail"),
    [
        (httpx.Response(200, json={"message": {"content": '{"category": "volcano"}'}}), 502, "invalid_model_output"),
        (httpx.Response(404, json={"error": "model not found"}), 503, "model_unavailable"),
        (httpx.Response(500, json={"error": "boom"}), 503, "model_unavailable"),
    ],
)
def test_extract_failures(client: TestClient, response: httpx.Response, status: int, detail: str) -> None:
    ollama(lambda request: response)
    r = client.post("/v1/extract", json={"text": "x", "reported_category": "other"}, headers=AUTH)
    assert (r.status_code, r.json()["detail"]) == (status, detail)


def test_extract_when_ollama_is_down(client: TestClient) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    ollama(handler)
    r = client.post("/v1/extract", json={"text": "x", "reported_category": "other"}, headers=AUTH)
    assert r.status_code == 503


def test_media_url_must_point_at_the_object_store(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from app import models

    monkeypatch.setattr(models.whisper, "get", lambda: object())
    for url in ("http://169.254.169.254/latest/meta-data", "file:///etc/passwd", "http://seaweedfs:8333.evil/x"):
        r = client.post("/v1/transcribe", json={"url": url}, headers=AUTH)
        assert (r.status_code, r.json()["detail"]) == (422, "media_url_not_allowed"), url


def test_undecodable_media_gives_a_stable_code(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    from types import SimpleNamespace

    from app import models

    fake = SimpleNamespace(feature_extractor=SimpleNamespace(sampling_rate=16000))
    monkeypatch.setattr(models.whisper, "get", lambda: fake)
    ollama(lambda request: httpx.Response(200, content=b"not audio at all" * 1000))
    r = client.post("/v1/transcribe", json={"url": "http://seaweedfs:8333/x.wav"}, headers=AUTH)
    # PyAV's message names the temporary file: it must not reach the caller.
    assert (r.status_code, r.json()["detail"]) == (422, "media_undecodable")


def test_mean_pool_ignores_padding_and_normalizes() -> None:
    hidden = np.array([[[1.0, 0.0], [3.0, 0.0], [100.0, 100.0]], [[0.0, 2.0], [0.0, 2.0], [0.0, 2.0]]])
    pooled = mean_pool(hidden, [2, 3], 2)
    assert np.allclose(pooled, [[1.0, 0.0], [0.0, 1.0]])


def test_split_sentences() -> None:
    assert split_sentences("Le feu avance. Deux blessés!\nVenez vite؟ شكرا") == [
        "Le feu avance.",
        "Deux blessés!",
        "Venez vite؟",
        "شكرا",
    ]


def test_installed_pyav_decodes_audio_for_faster_whisper(tmp_path: Any) -> None:
    # Guards the av pin: a PyAV that drops an argument faster-whisper passes turns every upload into media_undecodable.
    import wave

    from faster_whisper.audio import decode_audio

    path = tmp_path / "tone.wav"
    with wave.open(str(path), "wb") as out:
        out.setnchannels(1)
        out.setsampwidth(2)
        out.setframerate(16000)
        tone = (np.sin(2 * np.pi * 440 * np.arange(16000) / 16000) * 8000).astype("<i2")
        out.writeframes(tone.tobytes())
    audio = decode_audio(str(path), sampling_rate=16000)
    assert 15000 < len(audio) <= 16000


def test_a_caller_vocabulary_replaces_the_default_hint(monkeypatch: pytest.MonkeyPatch) -> None:
    """AI5b: the commander's vocabulary is the prompt in any language; without one, the Arabic default applies."""
    from types import SimpleNamespace

    import faster_whisper.audio

    from app import models
    from app.config import get_settings

    prompts: list[str | None] = []

    class FakeModel:
        feature_extractor = SimpleNamespace(sampling_rate=16_000)

        def transcribe(self, audio: Any, **options: Any) -> Any:
            prompts.append(options.get("initial_prompt"))
            segment = SimpleNamespace(start=0.0, end=1.0, text=" ابعثوا زوز كميونات ")
            return [segment], SimpleNamespace(language=options.get("language"), duration=1.0)

    monkeypatch.setattr(models.whisper, "get", lambda: FakeModel())
    monkeypatch.setattr(faster_whisper.audio, "decode_audio", lambda path, sampling_rate: np.zeros(16_000))
    out = models.whisper.transcribe("x.webm", "ar", "أوامر القائد: صهريج، شاحنة إطفاء")
    assert out.text == "ابعثوا زوز كميونات" and prompts == ["أوامر القائد: صهريج، شاحنة إطفاء"]
    models.whisper.transcribe("x.webm", "fr", "camion-citerne")
    models.whisper.transcribe("x.webm", "ar")
    models.whisper.transcribe("x.webm", "fr")
    assert prompts[1:] == ["camion-citerne", get_settings().whisper_prompt_ar, None]


def _tidy_answer(text: str) -> Any:
    return lambda request: httpx.Response(200, json={"message": {"content": json.dumps({"text": text})}})


def test_tidy_cleans_a_field_message(client: TestClient) -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(200, json={"message": {"content": json.dumps({"text": "وصلنا. الحريق في الطابق 2."})}})

    ollama(handler)
    r = client.post("/v1/tidy", json={"text": "امم وصلنا وصلنا الحريق في الطابق 2", "lang": "ar"}, headers=AUTH)
    assert r.status_code == 200, r.text
    assert r.json() == {"text": "وصلنا. الحريق في الطابق 2.", "model": "qwen3:8b", "tidied": True}
    assert "<transcript>" in seen[0]["messages"][1]["content"]
    assert seen[0]["options"]["temperature"] == 0


@pytest.mark.parametrize(
    "answer",
    [
        "وصلنا. الحريق في الطابق.",  # a number lost
        "وصلنا. الحريق في الطابق 2. هناك 5 جرحى ونطلب تعزيزات عاجلة من الوحدة المجاورة فورا.",  # a fact added
    ],
)
def test_tidy_keeps_the_transcript_when_the_model_is_not_faithful(client: TestClient, answer: str) -> None:
    ollama(_tidy_answer(answer))
    source = "امم وصلنا وصلنا الحريق في الطابق ٢"
    r = client.post("/v1/tidy", json={"text": source}, headers=AUTH)
    assert r.status_code == 200 and r.json()["text"] == source and r.json()["tidied"] is False


def test_tidy_when_ollama_is_down(client: TestClient) -> None:
    def handler(request: httpx.Request) -> httpx.Response:
        raise httpx.ConnectError("refused")

    ollama(handler)
    assert client.post("/v1/tidy", json={"text": "x"}, headers=AUTH).status_code == 503


@pytest.mark.parametrize(
    ("text", "language"),
    [
        ("C'è un incendio nella casa di mio padre, aiuto!", "it"),
        ("Hay un incendio en la casa, por favor ayuda", "es"),
        ("Es brennt, bitte Hilfe, das Haus ist voll Rauch", "de"),
        ("Evde yangın var, yardım edin lütfen", "tr"),
        ("Пожар в доме, помогите", "ru"),
        ("Пожежа в будинку, допоможіть", "uk"),
        ("家里着火了", "zh"),
        ("家で火事です", "ja"),
        ("Fire!", None),
    ],
)
def test_the_language_of_a_written_report_is_told(text: str, language: str | None) -> None:
    assert detect_text_language(text) == language


def test_other_languages_go_to_the_multilingual_model(client: TestClient, monkeypatch: pytest.MonkeyPatch) -> None:
    """Report 21 (ص1): Italian, Turkish... reach Arabic through the local multilingual model; French keeps Opus-MT."""
    seen: list[tuple[list[str], str]] = []

    def translate(texts: list[str], source: str) -> list[str]:
        seen.append((texts, source))
        return ["حريق في المنزل"]

    monkeypatch.setattr(models.multilingual, "translate", translate)
    monkeypatch.setattr(models.multilingual, "manifest_name", lambda: "m2m100_418M")
    r = client.post(
        "/v1/translate", json={"texts": ["C'è un incendio nella casa, aiuto"], "source": "auto"}, headers=AUTH
    )
    assert r.status_code == 200, r.text
    assert r.json() == {"texts": ["حريق في المنزل"], "model": "m2m100_418M", "source": "it"}
    assert seen == [(["C'è un incendio nella casa, aiuto"], "it")]
    r = client.post("/v1/translate", json={"texts": ["Yangın var"], "source": "tr"}, headers=AUTH)
    assert r.json()["source"] == "tr"
    unknown = client.post("/v1/translate", json={"texts": ["ok ok"], "source": "auto"}, headers=AUTH)
    assert unknown.status_code == 422 and unknown.json()["detail"] == "language_unknown"
    assert client.post("/v1/translate", json={"texts": ["x"], "source": "xx"}, headers=AUTH).status_code == 422
    # French still goes to its own model (not installed here: 503).
    assert client.post("/v1/translate", json={"texts": ["Bonjour"], "source": "fr"}, headers=AUTH).status_code == 503


def test_a_dialect_report_is_rendered_in_standard_arabic(client: TestClient) -> None:
    seen: list[dict[str, Any]] = []

    def handler(request: httpx.Request) -> httpx.Response:
        seen.append(json.loads(request.content))
        return httpx.Response(
            200, json={"message": {"content": json.dumps({"text": "هناك حريق والناس عالقون في الطابق 3."})}}
        )

    ollama(handler)
    r = client.post("/v1/formal", json={"text": "famma 7ri9 w ennes 3al9in fi etabe9 3"}, headers=AUTH)
    assert r.status_code == 200, r.text
    # The digits inside the Arabizi words are letters: only the floor number must be kept.
    assert r.json() == {"text": "هناك حريق والناس عالقون في الطابق 3.", "model": "qwen3:8b", "formal": True}
    assert "<message>" in seen[0]["messages"][1]["content"]
    assert "الفصحى" in seen[0]["messages"][0]["content"]


def test_a_rendering_that_loses_a_number_is_refused(client: TestClient) -> None:
    ollama(_tidy_answer("هناك حريق والناس عالقون."))
    source = "famma 7ri9 w ennes 3al9in fi etabe9 3"
    r = client.post("/v1/formal", json={"text": source}, headers=AUTH)
    assert r.json() == {"text": source, "model": "qwen3:8b", "formal": False}
