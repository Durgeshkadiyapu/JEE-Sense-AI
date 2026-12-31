"""Separate ASGI entry point for the public, original-question integration preview."""
from collections import deque
from contextlib import asynccontextmanager
from pathlib import Path
from tempfile import TemporaryDirectory
import math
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
from app.preview_bank import ROOT, ORIGINAL_COUNT, build
from app.api.v1.endpoints import recommendations, revision
from app import preview_mentor

WEB = ROOT / "frontend/dist"
prefix = "/api/v1/mock/"
writes = deque()


@asynccontextmanager
async def lifespan(app):
    old_importance = student.IMPORTANCE
    old_content = revision.ORIGINAL_SOLUTIONS, recommendations.ORIGINAL_INDEX, mock.ARCHIVE_ROWS
    old = mock.BANK, mock.PREVIEW_ROWS, student.LAYOUTS, hybrid.DATABASE, accounts.slots
    limiter = anyio.to_thread.current_default_thread_limiter()
    capacity = limiter.total_tokens
    with TemporaryDirectory() as tmp:
        try:
            limiter.total_tokens = 6
            accounts.slots = threading.BoundedSemaphore(1)
            mock.BANK = Path(tmp) / "bank"
            hybrid.DATABASE = Path(tmp) / "tutor.sqlite3"
            mock.ARCHIVE_ROWS = {}
            if os.getenv("JEE_ORIGINAL_525", "1") == "1":
                from app import bank525
                mock.PREVIEW_ROWS, student.LAYOUTS, revision.ORIGINAL_SOLUTIONS = bank525.build(mock.BANK)
                mock.ARCHIVE_ROWS, layouts, solutions = build(mock.BANK, archive=True)
                student.LAYOUTS.update(layouts)
                revision.ORIGINAL_SOLUTIONS.update(solutions)
                chapters, labels = mock.reviewed_chapters(mock.PREVIEW_ROWS)
                student.IMPORTANCE = bank525.load_importance(chapters)
                recommendations.ORIGINAL_INDEX = bank525.preview_index(mock.PREVIEW_ROWS, labels)
            else:
                mock.PREVIEW_ROWS, student.LAYOUTS, revision.ORIGINAL_SOLUTIONS = build(mock.BANK)
                recommendations.ORIGINAL_INDEX = recommendations.preview_index(mock.PREVIEW_ROWS)
            async with simulator.lifespan(app):
                yield
        finally:
            student.IMPORTANCE = old_importance
            revision.ORIGINAL_SOLUTIONS, recommendations.ORIGINAL_INDEX, mock.ARCHIVE_ROWS = old_content
            mock.BANK, mock.PREVIEW_ROWS, student.LAYOUTS, hybrid.DATABASE, accounts.slots = old
            limiter.total_tokens = capacity


app = FastAPI(title="JEE Sense AI • Original exercise preview", lifespan=lifespan)
app.include_router(mock.router, prefix=prefix.rstrip("/"))
app.include_router(preview_mentor.router, prefix=prefix.rstrip("/"))


@app.middleware("http")
async def boundary(request: Request, call_next):
    path = request.url.path
    if path.startswith(prefix):
        if path.endswith("/generate") and "/tutor/" in path:
            return JSONResponse({"detail": "Local model unavailable in preview."}, 503)
        if request.method != "GET" or path == prefix+"generate":
            now = time.monotonic()
            while writes and writes[0] <= now - 60:
                writes.popleft()
            if len(writes) >= 180:
                delay = max(1, math.ceil(writes[0] + 60 - now))
                return JSONResponse({"detail": "Preview busy. Try again shortly."}, 429,
                                    headers={"Retry-After": str(delay)})
            writes.append(now)
            size = request.headers.get("content-length", "")
            if (not size.isascii() or not size.isdecimal() or len(size)>9 or int(size)>524288) and request.method in ("POST","PUT","PATCH"):
                return JSONResponse({"detail": "Send a sized request up to 512 KB."}, 413)
    response = await call_next(request)
    response.headers["X-Robots-Tag"] = "noindex, nofollow"
    response.headers["X-JEE-Bank"] = "original-preview"
    if mock.sealed():
        response.headers["X-JEE-Edition"] = "original-525"
    return response


@app.exception_handler(psycopg.Error)
async def db_error(request, exc):
    return JSONResponse({"detail":"Account storage unavailable."}, 503)


@app.get("/healthz")
def health():
    result = {"bank": "original-preview", "records": len(mock.PREVIEW_ROWS)}
    if mock.sealed():
        result.update(edition="original-525", practice=150, mocks=5)
    commit = os.getenv("RENDER_GIT_COMMIT", "")
    if re.fullmatch("[0-9a-f]{40}", commit):
        result["commit"] = commit
    return result


@app.get("/readyz")
def ready():
    try:
        html = (WEB / "index.html").read_text(encoding="utf8")
        assets = re.findall(r'(?:src|href)="/learn/assets/([\w.-]+\.(?:js|css))"', html)
        if (len(mock.PREVIEW_ROWS or {}) != (525 if os.getenv("JEE_ORIGINAL_525", "1") == "1" else ORIGINAL_COUNT) or not any(path.endswith(".js") for path in assets)
                or not any(path.endswith(".css") for path in assets)
                or not all((WEB / "assets" / path).stat().st_size for path in assets)):
            return JSONResponse({"status": "unavailable"}, 503)
        with student_store.connect() as db:
            student_store.validate_schema(db)
    except Exception:
        return JSONResponse({"status": "unavailable"}, 503)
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
