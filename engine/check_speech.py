"""Sarvam audio for step-checker results read aloud (dec9.md §3).

Same voice as the explorer (Bulbul v3, speaker "shubh"), so the student hears
one voice everywhere, in English, Hindi or Kannada (the language of the
explanation, `explanation.lang` from /api/check-step). The page falls
back to the browser's voice on any error here.
"""
import base64
import time
from collections import OrderedDict, deque
from typing import Literal

import httpx
from fastapi import APIRouter, HTTPException, Request, Response
from pydantic import BaseModel, Field

from engine.explorer_speech import api_key

router = APIRouter()
recent = deque()  # (time, client ip) of each Sarvam call in the last minute
cache = OrderedDict()  # (lang, text) -> mp3 bytes, oldest first

CACHE_SIZE = 64
PER_IP_PER_MINUTE = 30
ALL_PER_MINUTE = 120


class CheckSpeech(BaseModel):
    text: str = Field(min_length=1, max_length=1500)
    lang: Literal["en-IN", "hi-IN", "kn-IN"]


@router.post("/api/check-speech")
async def check_speech(body: CheckSpeech, request: Request):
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
    if len(recent) >= ALL_PER_MINUTE or sum(ip == host for _, ip in recent) >= PER_IP_PER_MINUTE:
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
    while len(cache) > CACHE_SIZE:
        cache.popitem(last=False)
    return Response(audio, media_type="audio/mpeg")
