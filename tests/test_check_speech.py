"""Sarvam voice for checker results (engine/check_speech.py, dec9.md §3).

Sarvam is never called: httpx is replaced by a mock transport.
"""

import base64
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import app
from engine import check_speech

AUDIO = b"ID3 fake mp3"
client = TestClient(app)


@pytest.fixture
def sarvam(monkeypatch):
    """Records each request sent to Sarvam and answers with fake audio."""
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    check_speech.recent.clear()
    check_speech.cache.clear()
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"audios": [base64.b64encode(AUDIO).decode()]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(check_speech.httpx, "AsyncClient",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    yield calls
    check_speech.recent.clear()
    check_speech.cache.clear()


def say(text, lang="en-IN"):
    return client.post("/api/check-speech", json={"text": text, "lang": lang})


def test_no_key_is_503(sarvam, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "")
    response = say("Not correct.")
    assert response.status_code == 503
    assert sarvam == []


@pytest.mark.parametrize("body", [
    {"text": "Not correct.", "lang": "ta-IN"},
    {"text": "Not correct.", "lang": "fr-FR"},
    {"text": "Not correct."},
    {"text": "", "lang": "en-IN"},
    {"text": "x" * 1501, "lang": "en-IN"},
])
def test_bad_lang_or_text_is_422(sarvam, body):
    assert client.post("/api/check-speech", json=body).status_code == 422
    assert sarvam == []


def test_longest_text_is_accepted(sarvam):
    assert say("x" * 1500).status_code == 200


def test_request_uses_the_explorer_voice_in_english(sarvam):
    response = say("Not correct. 9 minus 5 is 4, not 5.")
    assert response.status_code == 200
    assert response.headers["content-type"] == "audio/mpeg"
    assert response.content == AUDIO
    [request] = sarvam
    assert str(request.url) == "https://api.sarvam.ai/text-to-speech"
    assert request.headers["api-subscription-key"] == "test-key"
    body = json.loads(request.content)
    assert body == {"text": "Not correct. 9 minus 5 is 4, not 5.", "language_code": "en-IN",
                    "model": "bulbul:v3", "speaker": "shubh", "output_audio_codec": "mp3"}


def test_cache_hit_makes_no_second_call(sarvam):
    first, second = say("Not correct."), say("Not correct.")
    assert first.content == second.content == AUDIO
    assert len(sarvam) == 1


def test_per_ip_limit_is_429(sarvam):
    for n in range(check_speech.PER_IP_PER_MINUTE):
        assert say(f"Sentence {n}.").status_code == 200
    assert say("One too many.").status_code == 429
    assert len(sarvam) == check_speech.PER_IP_PER_MINUTE
    # Cached text is still served at the limit.
    assert say("Sentence 0.").status_code == 200


def test_sarvam_failure_is_503(sarvam, monkeypatch):
    real_client = httpx.AsyncClient
    monkeypatch.setattr(check_speech.httpx, "AsyncClient", lambda **kwargs: real_client(
        transport=httpx.MockTransport(lambda request: httpx.Response(500)), **kwargs))
    assert say("Not correct.").status_code == 503
    assert check_speech.cache == {}


@pytest.mark.parametrize("lang, text", [("hi-IN", "गलत। यह चरण फिर से कोशिश करें।"),
                                        ("kn-IN", "ತಪ್ಪು. ಈ ಹಂತವನ್ನು ಮತ್ತೊಮ್ಮೆ ಪ್ರಯತ್ನಿಸಿ.")])
def test_hindi_and_kannada_use_the_same_voice_in_their_language(sarvam, lang, text):
    assert say(text, lang).status_code == 200
    body = json.loads(sarvam[0].content)
    assert body["language_code"] == lang
    assert (body["model"], body["speaker"]) == ("bulbul:v3", "shubh")


def test_cache_is_per_language(sarvam):
    say("x = 4", "hi-IN")
    say("x = 4", "kn-IN")
    assert len(sarvam) == 2
