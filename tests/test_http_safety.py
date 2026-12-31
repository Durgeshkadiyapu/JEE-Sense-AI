"""Offline HTTP checks, with no student data or external services."""

import logging
from collections import deque
from contextlib import nullcontext

import anyio
from fastapi import FastAPI, Request, Response
from fastapi.testclient import TestClient

from app import http_safety as safety
from scripts.check_preview_inputs import sources


def test_limits_redaction_and_logging(caplog):
    app = FastAPI()

    @app.post("/api/test/{token}")
    async def echo(token: str, request: Request, n: int = 1):
        if n == 0:
            raise RuntimeError("private-content")
        return len(await request.body())

    safety.install(app)
    client = TestClient(app)
    caplog.set_level(logging.INFO, logger=safety.LOG.name)
    url = "/api/test/private-token"
    data = b"x" * safety.MAX_BODY
    ok = client.post(url, content=data)
    assert ok.json() == len(data)
    assert ok.headers["X-Content-Type-Options"] == "nosniff"
    assert "no-store" in ok.headers["cache-control"]
    assert client.post(url, content=data + b"x").status_code == 413
    assert client.post(url, content=iter([data, b"x"])).status_code == 413
    assert client.post(url, content=iter([b"abc", b"def"])).json() == 6
    invalid = client.post(url + "?n=private-query")
    assert invalid.status_code == 422 and "private" not in invalid.text
    error = client.post(url + "?n=0", content=b"private-body")
    assert error.status_code == 500 and "private" not in error.text
    lines = [r.getMessage() for r in caplog.records if r.name == safety.LOG.name]
    assert any(ok.headers["x-request-id"] in line and "/api/test/{token}" in line for line in lines)
    assert all("private" not in line for line in lines)


def test_assistant_budget_recovers(monkeypatch):
    app = FastAPI()
    app.add_middleware(safety.Boundary, assistant_limit=1)
    clock = [0]
    monkeypatch.setattr(safety, "monotonic", lambda: clock[0])

    @app.post("/api/v1/mock/assistant/mentor")
    def mentor():
        return True

    client = TestClient(app)
    path = "/api/v1/mock/assistant/mentor"
    assert client.post(path).json() is True
    busy = client.post(path)
    assert busy.status_code == 429 and busy.headers["retry-after"] == "60"
    assert client.post("/api/other").status_code == 404
    clock[0] = 60
    assert client.post(path).json() is True


def test_full_application_probes(monkeypatch):
    from app import main

    client = TestClient(main.app)
    monkeypatch.setattr(main, "catalog", dict)
    assert client.get("/readyz").status_code == 503
    monkeypatch.setattr(main, "catalog", lambda: {"one": {}})
    monkeypatch.setattr(main.student_store, "connect", nullcontext)

    def unavailable(db):
        raise RuntimeError("private database details")

    monkeypatch.setattr(main.student_store, "validate_schema", unavailable)
    down = client.get("/readyz")
    assert down.status_code == 503 and down.json() == {"status": "unavailable"}
    assert client.get("/healthz").status_code == 200
    monkeypatch.setattr(main.student_store, "validate_schema", lambda db: None)
    assert client.get("/readyz").json() == {"status": "ready"}
    denied = client.post(
        "/api/v1/mock/assistant/mentor", json={}, headers={"origin": "https://example.org"}
    )
    assert denied.status_code == 403 and "no-store" in denied.headers["cache-control"]


def test_request_timeout_and_stream_cap():
    hits = []

    async def handler(*_):
        hits.append(1)

    async def request(slow):
        events = []
        pending = iter([b"a", b"x" * safety.MAX_BODY])

        async def receive():
            chunk = next(pending)
            if slow and len(chunk) > 1:
                await anyio.sleep(1)
            return {"type": "http.request", "body": chunk, "more_body": len(chunk) == 1}

        async def send(message):
            events.append(message)

        boundary = safety.Boundary(handler, body_timeout=0.05)
        await boundary(
            {"type": "http", "path": "/api/check", "method": "POST", "headers": []}, receive, send
        )
        assert events[0]["status"] == (408 if slow else 413)
        assert b"no-store" in dict(events[0]["headers"])[b"cache-control"]
        assert not hits

    anyio.run(request, True)
    anyio.run(request, False)


def test_origin_before_budget_and_retry(monkeypatch):
    app = FastAPI()
    clock = [0]
    monkeypatch.setattr(safety, "monotonic", lambda: clock[0])
    app.add_middleware(safety.Boundary, assistant_limit=1)
    base = "/api/v1/mock/assistant"

    @app.post(base)
    @app.post(base + "/mentor")
    @app.post("/api/v1/agent/chat")
    @app.post("/api/v1/mock/attempt/id/submit")
    @app.delete(base + "/chats/one")
    def ok():
        return True

    with TestClient(app) as c:
        assert c.post(base, headers={"Origin": "https://other.invalid"}).status_code == 403
        assert c.post(base, headers={"Sec-Fetch-Site": "same-site"}).status_code == 403
        assert c.post(base).status_code == 200
        clock[0] = 40.1
        for path in (base, base + "/mentor", "/api/v1/agent/chat"):
            res = c.post(path)
            assert res.status_code == 429 and res.headers["Retry-After"] == "20"
            assert res.headers["Cross-Origin-Resource-Policy"] == "same-origin"
        assert c.post("/api/v1/mock/attempt/id/submit").status_code == 200
        assert c.delete(base + "/chats/one").status_code == 200
        clock[0] = 60
        assert c.post(base + "/mentor").status_code == 200


def test_static_assets_compress_without_compressing_private_responses():
    app = FastAPI()
    safety.install(app)
    text = b"Hello" * 1024

    @app.get("/learn/assets/{path:path}")
    @app.get("/api/{path:path}")
    def payload(path):
        return Response(text, media_type="text/javascript", headers={"etag": '"x"'})

    with TestClient(app) as c:
        asset = "/learn/assets/main-a2345678.js"
        for encoding in ["identity", "gzip;q=0", "gzip"]:
            res = c.get(asset, headers={"Accept-Encoding": encoding})
            assert res.content == text and "immutable" in res.headers["cache-control"]
            assert "accept-encoding" in res.headers["vary"].lower()
            assert (res.headers.get("content-encoding") == "gzip") == (encoding == "gzip")
            assert res.headers["etag"] == 'W/"x"'
            assert "frame-ancestors 'self'" in res.headers["content-security-policy"]
            assert "microphone=()" in res.headers["permissions-policy"]
        assert c.get("/learn/assets/home/header.js").headers["cache-control"] == "no-cache"
        assert "content-encoding" not in c.get(asset, headers={"range": "bytes=0-9"}).headers
        private = c.get("/api/data.js", headers={"accept-encoding": "gzip"})
        assert "no-store" in private.headers["cache-control"]
        assert "content-encoding" not in private.headers
        assert "no-store" in c.get("/missing").headers["cache-control"]


def test_preview_preflight_and_throttle(tmp_path, monkeypatch):
    from app import preview

    monkeypatch.setattr(preview, "WEB", tmp_path)
    monkeypatch.setattr(preview.student_store, "connect", nullcontext)
    monkeypatch.setattr(preview.student_store, "validate_schema", lambda db: None)
    monkeypatch.setattr(preview.mock, "PREVIEW_ROWS", dict.fromkeys(range(525)))
    monkeypatch.setattr(preview, "writes", deque([preview.time.monotonic()] * 180))
    # Do not start the lifespan, to simulate a partially staged service.
    c = TestClient(preview.app)
    assert c.get("/readyz").status_code == 503
    (tmp_path / "index.html").write_text(
        '<script src="/learn/assets/main.js"></script><link href="/learn/assets/main.css">'
    )
    (tmp_path / "assets").mkdir()
    assert c.get("/readyz").status_code == 503
    (tmp_path / "assets/main.js").write_text("export default 1")
    (tmp_path / "assets/main.css").write_text("body{}")
    assert c.get("/readyz").json() == {"database": "connected"}
    preview.mock.PREVIEW_ROWS.pop(1)
    assert c.get("/readyz").status_code == 503
    blocked = c.post("/api/v1/mock/exams")
    assert blocked.status_code == 429 and 0 < int(blocked.headers["Retry-After"]) <= 60
    c.close()


def test_preview_inputs():
    allowed = {p.as_posix() for p in sources()}
    assert "app/groq_tutor.py" in allowed
    assert "app/api/v1/endpoints/accounts.py" in allowed
    assert "app/api/v1/endpoints/student_layouts.json" not in allowed
