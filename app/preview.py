"""Separate ASGI entry point for the public, original-question integration preview."""
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import os
import re
import threading
import time

import anyio
import psycopg
from app.http_safety import install
from fastapi import FastAPI, Request
from fastapi.responses import JSONResponse, RedirectResponse, FileResponse
from fastapi.staticfiles import StaticFiles

from app.api.v1.endpoints import mock, simulator, student, hybrid, accounts
from app.db import student_store
from app.preview_bank import ROOT, build
from app import preview_mentor

WEB = ROOT / "frontend/dist"
prefix = "/api/v1/mock/"
writes = deque()


@asynccontextmanager
async def lifespan(app):
    old = mock.BANK, mock.PREVIEW_ROWS, student.LAYOUTS, hybrid.DATABASE, accounts.slots
    limiter = anyio.to_thread.current_default_thread_limiter()
    capacity = limiter.total_tokens
    with TemporaryDirectory() as tmp:
        try:
            limiter.total_tokens = 6
            accounts.slots = threading.BoundedSemaphore(1)
            mock.BANK = Path(tmp) / "bank"
            hybrid.DATABASE = Path(tmp) / "tutor.sqlite3"
            mock.PREVIEW_ROWS, student.LAYOUTS = build(mock.BANK)
            async with simulator.lifespan(app):
                yield
        finally:
            mock.BANK, mock.PREVIEW_ROWS, student.LAYOUTS, hybrid.DATABASE, accounts.slots = old
            limiter.total_tokens = capacity


app = FastAPI(title="JEE Sense AI • Original exercise preview", lifespan=lifespan)
app.include_router(mock.router, prefix=prefix.rstrip("/"))
app.include_router(preview_mentor.router, prefix=prefix.rstrip("/"))


@app.middleware("http")
async def boundary(request: Request, call_next):
    path = request.url.path
    if path.startswith(prefix):
        origin = request.headers.get("origin")
        if (request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}
                or (origin and origin != str(request.base_url).rstrip("/"))):
            return JSONResponse({"detail": "Use the same-origin preview proxy."}, 403)
        if path.endswith("/generate") and "/tutor/" in path:
            return JSONResponse({"detail": "Local model unavailable in preview."}, 503)
        if request.method != "GET" or path == prefix+"generate":
            now = time.monotonic()
            while writes and writes[0] < now - 60:
                writes.popleft()
            if len(writes) >= 180:
                return JSONResponse({"detail": "Preview busy. Retry in one minute."}, 429)
            writes.append(now)
            size = request.headers.get("content-length", "")
            if (not size.isascii() or not size.isdecimal() or len(size)>9 or int(size)>524288) and request.method in ("POST","PUT","PATCH"):
                return JSONResponse({"detail": "Send a sized request up to 512 KB."}, 413)
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["X-JEE-Bank"] = "original-preview"
    if path.startswith(prefix):
        response.headers["Cache-Control"] = "private, no-store"
    elif response.status_code == 200 and path.startswith("/learn/assets/"):
        # Only Vite's fingerprinted build outputs are safe across deployments.
        fingerprinted = re.fullmatch(r"/learn/assets/[A-Za-z0-9_.-]+-[A-Za-z0-9_-]{8}\.(?:js|css|woff2?|svg|webp|png)", path)
        response.headers["Cache-Control"] = (
            "public, max-age=31536000, immutable" if fingerprinted else "no-cache"
        )
    return response


@app.exception_handler(psycopg.Error)
async def db_error(request, exc):
    return JSONResponse({"detail":"Account storage unavailable."}, 503)


@app.get("/healthz")
def health():
    result = {"bank": "original-preview", "records": len(mock.PREVIEW_ROWS)}
    commit = os.getenv("RENDER_GIT_COMMIT", "")
    if re.fullmatch("[0-9a-f]{40}", commit):
        result["commit"] = commit
    return result


@app.get("/readyz")
def ready():
    with student_store.connect() as db:
        student_store.validate_schema(db)
    return {"database":"connected"}


@app.get("/")
def home():
    return RedirectResponse("/learn/")


@app.get("/learn/")
def learn(request: Request):
    result = FileResponse(WEB / "index.html", headers={"Cache-Control":"no-store"})
    mock.ensure_guest(request, result)
    return result


if (WEB / "assets").is_dir():
    app.mount("/learn/assets", StaticFiles(directory=WEB/"assets"))


install(app)
