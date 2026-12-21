"""Run via stdin in the network-isolated preview image."""
import os

from fastapi.testclient import TestClient

from app.api.v1.endpoints import simulator
from app.preview import app

simulator.sweep_accounts = lambda: None
with TestClient(app) as client:
    health = client.get("/healthz").json()
    assert health["commit"] == os.environ["RENDER_GIT_COMMIT"]
    assert health["bank"] == "original-preview" and health["records"] == 90
    assert client.get("/learn/").status_code == 200
    items = client.get("/api/v1/mock/library").json()["items"]
    assert items and all("printed_answer" not in row for row in items)
    assert client.get("/api/v1/mock/assistant/chats").status_code == 404
