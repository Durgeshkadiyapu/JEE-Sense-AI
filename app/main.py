from pathlib import Path

from app.http_safety import install
from fastapi import FastAPI, Request
from fastapi.responses import FileResponse, RedirectResponse
from fastapi.staticfiles import StaticFiles
from app.api.v1.endpoints.mock import ensure_guest, catalog
from app.db import student_store
from fastapi.responses import JSONResponse
import psycopg
from app.api.v1.router import api_router

from app.api.v1.endpoints.simulator import lifespan

app = FastAPI(
    lifespan=lifespan,
    title="JEE Sense AI — Question Intelligence API",
    description="Production full-stack question intelligence platform for 15,825 JEE Main questions across 2002–2025.",
    version="2.0.0"
)

@app.middleware("http")
async def same_origin(request: Request, call_next):
    if request.url.path.startswith("/api/v1/mock/"):
        origin = request.headers.get("origin")
        if (request.headers.get("sec-fetch-site") in ("cross-site", "same-site")
                or (origin and origin != f"{request.url.scheme}://{request.headers['host']}")):
            return JSONResponse({"detail": "Open JEE Sense directly."}, status_code=403)
    response = await call_next(request)
    if request.url.path.startswith("/api/v1/mock/"):
        response.headers["Cache-Control"] = "private, no-store"
    return response


@app.exception_handler(psycopg.Error)
async def storage_error(request, exc):
    return JSONResponse({"detail": "Account storage unavailable. Retry shortly."}, status_code=503)


app.include_router(api_router, prefix="/api/v1")



FRONTEND = Path(__file__).resolve().parents[1] / "frontend" / "dist"


@app.get("/classic", include_in_schema=False)
def classic():
    return FileResponse(Path(__file__).parent / "api/v1/endpoints/student_home.html")


@app.get("/learn/", include_in_schema=False)
def learn(request: Request):
    if not (FRONTEND / "index.html").is_file():
        return classic()
    response = FileResponse(FRONTEND / "index.html", headers={"Cache-Control": "no-store"})
    ensure_guest(request, response)
    return response


if (FRONTEND / "assets").is_dir():
    app.mount("/learn/assets", StaticFiles(directory=FRONTEND / "assets"), name="learn-assets")


@app.get("/")
def root(request: Request):
    if "text/html" in request.headers.get("accept", ""):
        return RedirectResponse("/learn/") if (FRONTEND / "index.html").is_file() else classic()
    return {
        "platform": "JEE Sense AI",
        "version": "2.0.0",
        "status": "operational",
        "docs_url": "/docs",
        "total_corpus_questions": 15825,
        "official_syllabus_units": 54
    }

@app.get("/healthz", include_in_schema=False)
async def health():
    return {"status": "alive"}


@app.get("/readyz", include_in_schema=False)
def ready():
    try:
        if not catalog():
            return JSONResponse({"status": "unavailable"}, 503)
        with student_store.connect() as db:
            student_store.validate_schema(db)
    except Exception:
        return JSONResponse({"status": "unavailable"}, 503)
    return {"status": "ready"}


install(app)
