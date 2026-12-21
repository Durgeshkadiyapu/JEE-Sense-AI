"""Offline HTTP checks, with no student data or external services."""

import logging
from contextlib import nullcontext

from fastapi import FastAPI, Request
from fastapi.testclient import TestClient

from app import http_safety as safety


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
