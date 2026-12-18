"""Write-only feedback endpoint. Apply limits before FastAPI parses the body."""

import sqlite3
import time
from collections import deque

from fastapi import APIRouter, HTTPException, Request
from fastapi.routing import APIRoute

from .storage import Feedback, save

recent = deque()


class FeedbackRoute(APIRoute):
    def get_route_handler(self):
        handle = super().get_route_handler()

        async def limited(request: Request):
            if request.headers.get("sec-fetch-site") == "cross-site":
                raise HTTPException(403, "Cross-site feedback is disabled.")
            length = request.headers.get("content-length", "")
            if not length.isdigit() or "transfer-encoding" in request.headers:
                raise HTTPException(411, "Content length required.")
            if len(length) > 4 or int(length) > 4096:
                raise HTTPException(413, "Feedback too large.")
            if request.headers.get("content-type", "").split(";")[0].strip().lower() != "application/json":
                raise HTTPException(415, "JSON required.")
            now = time.monotonic()
            while recent and recent[0][0] <= now - 60:
                recent.popleft()
            host = request.client.host if request.client else ""
            if len(recent) >= 600 or sum(ip == host for _, ip in recent) >= 60:
                raise HTTPException(429, "Feedback limit reached.")
            recent.append((now, host))
            return await handle(request)

        return limited


router = APIRouter(route_class=FeedbackRoute)


@router.post("/api/feedback")
def submit(body: Feedback, request: Request):
    try:
        saved = save(body, request.app.version)
    except sqlite3.IntegrityError:
        raise HTTPException(409, "Invalid submission identifier.") from None
    except (sqlite3.Error, OSError):
        raise HTTPException(503, "Feedback unavailable.") from None
    if not saved:
        return {"success": False, "duplicate": True, "message": "Already submitted"}
    return {"success": True, "message": "Feedback saved"}
