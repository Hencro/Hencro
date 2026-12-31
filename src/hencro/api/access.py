"""Single-owner access gate; no credentials in URLs or browser storage."""
import hmac
import os
import re

from starlette.middleware.base import BaseHTTPMiddleware
from starlette.responses import JSONResponse

_KEY_PATTERN = re.compile(r"[A-Za-z0-9_-]{32,128}")


def configured_access_key() -> str | None:
    key = os.getenv("HENCRO_ACCESS_KEY", "")
    return key if _KEY_PATTERN.fullmatch(key) else None


class OwnerAccessMiddleware(BaseHTTPMiddleware):
    async def dispatch(self, request, call_next):
        # Only the public, non-sensitive health probe is exempt. CORS handles
        # legitimate browser preflight outside this middleware.
        if request.url.path == "/health" and request.method == "GET":
            return await call_next(request)
        key = configured_access_key()
        if key is None:
            return JSONResponse(
                {"detail": "Server-Zugangsschlüssel fehlt oder ist ungültig."},
                status_code=503, headers={"Cache-Control": "no-store"},
            )
        auth = request.headers.getlist("authorization")
        valid = len(auth) == 1 and hmac.compare_digest(
            auth[0].encode("utf-8"), ("Bearer " + key).encode("ascii")
        )
        if not valid:
            return JSONResponse(
                {"detail": "Anmeldung erforderlich oder Zugangsschlüssel ungültig."},
                status_code=401,
                headers={"WWW-Authenticate": "Bearer", "Cache-Control": "no-store"},
            )
        response = await call_next(request)
        response.headers["Cache-Control"] = "no-store"
        return response
