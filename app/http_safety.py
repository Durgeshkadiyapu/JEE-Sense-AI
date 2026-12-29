"""Shared HTTP boundary for the full API and original exercise preview."""

import logging
import math
import re
import secrets
from collections import deque
from threading import Lock
from time import monotonic

import anyio
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from starlette.datastructures import Headers, MutableHeaders
from starlette.middleware.gzip import GZipMiddleware

LOG = logging.getLogger("uvicorn.error.jee")
MAX_BODY = 512 * 1024
FINGERPRINT = re.compile(r"/learn/assets/[^/]+-[\w-]{8}\.\w+")
ASSISTANT = ("/api/v1/mock/assistant", "/api/v1/agent")


def _wrong_origin(scope, headers):
    origins = headers.getlist("origin")
    return (
        headers.get("sec-fetch-site") in {"same-site", "cross-site"}
        or len(origins) > 1
        or (bool(origins) and origins[0] != f"{scope['scheme']}://{headers.get('host', '')}")
    )


def _accepts_gzip(headers):
    for item in headers.get("accept-encoding", "").lower().split(","):
        encoding, _, quality = item.strip().partition(";")
        if encoding.strip() == "gzip":
            if not quality:
                return True
            try:
                return 0 < float(quality.strip().removeprefix("q=")) <= 1
            except ValueError:
                return False
    return False


class Boundary:
    def __init__(self, app, assistant_limit=60, body_timeout=15):
        self.app = app
        self.compressed = GZipMiddleware(app, minimum_size=1024, compresslevel=4)
        self.body_timeout = body_timeout
        self.limit = assistant_limit
        self.calls = deque()
        self.lock = Lock()

    def retry_after(self):
        with self.lock:
            now = monotonic()
            while self.calls and self.calls[0] <= now - 60:
                self.calls.popleft()
            if len(self.calls) >= self.limit:
                return max(1, math.ceil(self.calls[0] + 60 - now))
            self.calls.append(now)
            return 0

    async def __call__(self, scope, receive, send):
        if scope["type"] != "http":
            return await self.app(scope, receive, send)
        started = monotonic()
        request_id = secrets.token_hex(12)
        path = scope["path"]
        api = path.startswith("/api/")
        asset = path.startswith("/learn/assets/")
        text_asset = asset and path.endswith((".js", ".css", ".svg", ".html"))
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
                headers["Permissions-Policy"] = "camera=(), microphone=(), geolocation=()"
                headers.setdefault(
                    "Content-Security-Policy",
                    "base-uri 'self'; frame-ancestors 'self'; object-src 'none'; form-action 'self'",
                )
                if api:
                    headers["Cross-Origin-Resource-Policy"] = "same-origin"
                if (
                    api
                    or status >= 400
                    or path in ("/readyz", "/healthz")
                    or "set-cookie" in headers
                ):
                    headers["Cache-Control"] = "private, no-store"
                elif asset and status in (200, 206, 304):
                    headers.setdefault(
                        "Cache-Control",
                        "public, max-age=31536000, immutable"
                        if FINGERPRINT.fullmatch(path)
                        else "no-cache",
                    )
                    if text_asset:
                        if "accept-encoding" not in headers.get("vary", "").lower():
                            headers.add_vary_header("Accept-Encoding")
                        if "etag" in headers and not headers["etag"].startswith("W/"):
                            headers["ETag"] = "W/" + headers["etag"]
            await send(message)

        async def reject(code, detail, headers=None):
            await JSONResponse({"detail": detail}, code, headers)(scope, receive, respond)

        try:
            incoming = receive
            headers = Headers(scope=scope)
            if path.startswith(("/api/v1/mock/", "/api/v1/agent/")) and _wrong_origin(
                scope, headers
            ):
                return await reject(403, "Open JEE Sense directly.")
            if api and scope["method"] in {"POST", "PATCH", "PUT", "DELETE"}:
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
                # One deadline for the whole upload. Never cancel a database write.
                try:
                    with anyio.fail_after(self.body_timeout):
                        while True:
                            part = await receive()
                            if part["type"] == "http.disconnect":
                                return
                            chunk = part.get("body", b"")
                            oversized = len(chunk) + len(body) > MAX_BODY
                            if oversized:
                                break
                            body.extend(chunk)
                            if not part.get("more_body"):
                                break
                except TimeoutError:
                    return await reject(408, "Upload timed out. Please retry.")
                if oversized:
                    return await reject(413, "Request exceeds the 512 KiB limit.")

                async def replay():
                    nonlocal body
                    if body is None:
                        return await receive()
                    data, body = bytes(body), None
                    return {"type": "http.request", "body": data}

                incoming = replay
                if scope["method"] == "POST" and any(
                    path == prefix or path.startswith(prefix + "/") for prefix in ASSISTANT
                ):
                    delay = self.retry_after()
                    if delay:
                        return await reject(
                            429, "Assistant busy. Try again shortly.", {"Retry-After": str(delay)}
                        )
            handler = self.app
            if (
                text_asset
                and scope["method"] == "GET"
                and "range" not in headers
                and _accepts_gzip(headers)
            ):
                handler = self.compressed
            await handler(scope, incoming, respond)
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
