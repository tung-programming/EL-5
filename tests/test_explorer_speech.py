"""Sarvam voice for the expression explorer (engine/explorer_speech.py).

Sarvam is never called: httpx is replaced by a mock transport.
"""

import base64
import json

import httpx
import pytest
from fastapi.testclient import TestClient

from app import app
from engine import explorer_speech

AUDIO = b"ID3 fake mp3"
client = TestClient(app)


@pytest.fixture
def sarvam(monkeypatch):
    """Records each request sent to Sarvam and answers with fake audio."""
    monkeypatch.setenv("SARVAM_API_KEY", "test-key")
    explorer_speech.recent.clear()
    explorer_speech.cache.clear()
    calls = []

    def handler(request):
        calls.append(request)
        return httpx.Response(200, json={"audios": [base64.b64encode(AUDIO).decode()]})

    real_client = httpx.AsyncClient
    monkeypatch.setattr(explorer_speech.httpx, "AsyncClient",
                        lambda **kwargs: real_client(transport=httpx.MockTransport(handler), **kwargs))
    yield calls
    explorer_speech.recent.clear()
    explorer_speech.cache.clear()


def say(text, lang):
    return client.post("/api/explorer-speech", json={"text": text, "lang": lang})


@pytest.mark.parametrize("lang", ["en-IN", "hi-IN", "kn-IN"])
def test_every_explorer_language_is_spoken_by_sarvam(sarvam, lang):
    response = say("Multiplier 2", lang)
    assert response.status_code == 200
    assert response.content == AUDIO
    assert response.headers["content-type"] == "audio/mpeg"
    sent = json.loads(sarvam[0].content)
    assert sent["language_code"] == lang and sent["text"] == "Multiplier 2"
    assert sarvam[0].headers["api-subscription-key"] == "test-key"


def test_the_same_text_is_fetched_once(sarvam):
    assert say("Left side", "en-IN").status_code == 200
    assert say("Left side", "en-IN").status_code == 200
    assert len(sarvam) == 1


def test_no_key_is_503(sarvam, monkeypatch):
    monkeypatch.setenv("SARVAM_API_KEY", "")
    assert say("Left side", "en-IN").status_code == 503
    assert sarvam == []


@pytest.mark.parametrize("body", [
    {"text": "Left side", "lang": "ta-IN"},
    {"text": "Left side"},
    {"text": "", "lang": "en-IN"},
    {"text": "x" * 1001, "lang": "en-IN"},
])
def test_bad_lang_or_text_is_422(sarvam, body):
    assert client.post("/api/explorer-speech", json=body).status_code == 422
    assert sarvam == []
