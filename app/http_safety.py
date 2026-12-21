"""Shared HTTP boundary for the full API and original exercise preview."""

import logging
import secrets
from collections import deque
from threading import Lock
from time import monotonic

from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders

LOG = logging.getLogger("uvicorn.error.jee")
MAX_BODY = 512 * 1024


class Boundary:
    def __init__(self, app, assistant_limit=60):
        self.app = app
        self.limit = assistant_limit
        self.calls = deque()
        self.lock = Lock()

    def admit(self):
        with self.lock:
            now = monotonic()
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            if len(self.calls) >= self.limit:
                return False
            self.calls.append(now)
            return True

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = monotonic()
        request_id = secrets.token_hex(12)
        path = scope["path"]
        api = path.startswith("/api/")
        status = None

        async def respond(message):
            nonlocal status
            if message["type"] == "http.response.start":
                status = message["status"]
                headers = MutableHeaders(scope=message)
                headers["X-Request-ID"] = request_id
                headers["X-Content-Type-Options"] = "nosniff"
                headers["Referrer-Policy"] = "no-referrer"
                headers["X-Frame-Options"] = "SAMEORIGIN"
                if api or path in ("/readyz", "/healthz") or "set-cookie" in headers:
                    headers["Cache-Control"] = "private, no-store"
            await send(message)

        async def reject(code, detail, headers=None):
            await JSONResponse({"detail": detail}, code, headers)(scope, receive, respond)

        try:
            incoming = receive
            if api and scope["method"] in {"POST", "PATCH", "PUT", "DELETE"}:
                headers = Headers(scope=scope)
                length = headers.get("content-length")
                if length is not None and (
                    not length.isascii()
                    or not length.isdecimal()
                    or len(length) > 9
                    or int(length) > MAX_BODY
                    or len(headers.getlist("content-length")) != 1
                ):
                    return await reject(413, "Request exceeds the 512 KiB limit.")
                # Bound actual bytes even when the client streams without a length.
                body = bytearray()
                while True:
                    part = await receive()
                    if part["type"] == "http.disconnect":
                        return
                    chunk = part.get("body", b"")
                    if len(chunk) + len(body) > MAX_BODY:
                        return await reject(413, "Request exceeds the 512 KiB limit.")
                    body.extend(chunk)
                    if not part.get("more_body"):
                        break

                async def replay():
                    nonlocal body
                    if body is None:
                        return await receive()
                    data, body = bytes(body), None
                    return {"type": "http.request", "body": data}

                incoming = replay
                if (
                    path.startswith(("/api/v1/mock/assistant/", "/api/v1/agent/"))
                    and not self.admit()
                ):
                    return await reject(
                        429, "Assistant busy. Try again shortly.", {"Retry-After": "60"}
                    )
            await self.app(scope, incoming, respond)
        except Exception as exc:
            if status is not None:
                raise
            LOG.error("request_id=%s failure=%s", request_id, type(exc).__name__)
            await reject(500, "Request failed. Please retry.")
        finally:
            # A registered route template never contains student-provided path values.
            route = getattr(scope.get("route"), "path", None) or "unmatched"
            code = status or 499
            if path != "/healthz" or code >= 400:
                LOG.log(
                    logging.WARNING if code >= 500 else logging.INFO,
                    "request_id=%s route=%s status=%d duration_ms=%d",
                    request_id,
                    route,
                    code,
                    (monotonic() - started) * 1000,
                )


async def invalid_input(request, exc):
    return JSONResponse({"detail": "Invalid request. Check the submitted fields."}, 422)


def install(app):
    app.add_exception_handler(RequestValidationError, invalid_input)
    app.add_middleware(Boundary)
