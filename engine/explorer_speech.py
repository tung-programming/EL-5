"""Sarvam audio for everything the expression explorer says aloud.

The explorer reads with this voice first in every language (English, Hindi,
Kannada), the same voice as checker results (engine/check_speech.py), and the
page falls back to the browser's voice on any error, a 429 or a slow answer.
Long texts are sent a few sentences at a time (frontend/src/lib/speech.js), so
each request stays well under the 1000-character limit.
"""
import base64
import os
import time
from collections import OrderedDict, deque
from pathlib import Path

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field
from typing import Literal

router = APIRouter()
recent = deque()
cache = OrderedDict()


class Speech(BaseModel):
    text: str = Field(min_length=1, max_length=1000)
    lang: Literal["en-IN", "hi-IN", "kn-IN"]


def api_key():
    if "SARVAM_API_KEY" in os.environ:
        return os.environ["SARVAM_API_KEY"]
    path = Path(__file__).resolve().parents[1] / ".env"
    if path.is_file():
        for line in path.read_text(encoding="utf-8-sig").splitlines():
            k, _, value = line.partition("=")
            if k.strip() == "SARVAM_API_KEY":
                return value.strip().strip("\"'")
    return ""


@router.post("/api/explorer-speech")
async def explorer_speech(body: Speech, request: Request):
    key = api_key()
    if not key:
        raise HTTPException(503, "Server voice is unavailable.")
    ident = (body.lang, body.text)
    if ident in cache:
        cache.move_to_end(ident)
        return Response(cache[ident], media_type="audio/mpeg")
    now = time.monotonic()
    while recent and recent[0][0] <= now - 60:
        recent.popleft()
    host = request.client.host if request.client else ""
    if len(recent) >= 120 or sum(ip == host for _, ip in recent) >= 30:
        raise HTTPException(429, "Voice request limit reached.")
    recent.append((now, host))
    try:
        async with httpx.AsyncClient(timeout=5) as client:
            reply = await client.post("https://api.sarvam.ai/text-to-speech",
                headers={"api-subscription-key": key},
                json={"text": body.text, "language_code": body.lang, "model": "bulbul:v3",
                      "speaker": "shubh", "output_audio_codec": "mp3"})
            reply.raise_for_status()
            audio = base64.b64decode(reply.json()["audios"][0], validate=True)
            if not audio:
                raise ValueError("empty audio")
    except (httpx.HTTPError, ValueError, IndexError, KeyError, TypeError):
        raise HTTPException(503, "Server voice is unavailable.") from None
    cache[ident] = audio
    while len(cache) > 64:
        cache.popitem(last=False)
    return Response(audio, media_type="audio/mpeg")
