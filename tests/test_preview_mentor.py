import os
import secrets

import pytest
from fastapi.testclient import TestClient
from student_fixture import temporary_schema

from app import concept_tutor, preview_mentor
from app.api.v1.endpoints import mock, simulator
from app.preview import app

BASE = "/api/v1/mock/"
URL = BASE + "assistant/mentor"


def test_public_cards():
    for card in concept_tutor.LESSONS:
        body = preview_mentor.Turn(question="Explain " + card["topic"])
        data = preview_mentor.guide(body, None)
        assert data.lesson.topic == card["topic"]
        assert data.references.evidence[0].id == data.lesson.evidence_id
        assert "fingerprint" not in data.model_dump_json()
    client = TestClient(app, base_url="https://testserver")
    assert client.get(BASE + "assistant/capabilities").json()["textbook_search"] is False
    assert client.post(URL, json={"question": "Explain inertia"}).status_code == 401
    assert client.post(URL + "/next", json={}).status_code == 401
    assert client.get(URL + "/feedback/anything").status_code == 401
    assert client.get(BASE + "assistant/chats").status_code == 404


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL")
def test_hosted_mentor_journey(monkeypatch):
    monkeypatch.setattr(simulator, "sweep_accounts", lambda: None)
    with temporary_schema(), TestClient(app, base_url="https://testserver") as a:
        b = TestClient(app, base_url="https://testserver")
        for client in (a, b):
            r = client.post(
                BASE + "account/register",
                json={"username": "s" + secrets.token_hex(6), "password": secrets.token_hex(16)},
            )
            assert r.status_code == 200
        payload = {"question": "Explain inertia"}
        assert (
            a.post(URL, json=payload, headers={"Origin": "https://other.example"}).status_code
            == 403
        )
        assert a.post(URL, json={**payload, "save_chat": True}).status_code == 422
        assert a.post(URL, json=payload).json()["lesson"]["topic"] == "inertia"
        assert (
            a.post(URL, json={**payload, "subject": "Chemistry"}).json()["action"]
            == "choose_chapter"
        )
        assert a.post(URL, json={"question": "How am I doing?"}).status_code == 200
        response = a.post(URL + "/next", json={"subject": "Physics", "minutes": 15})
        assert response.status_code == 200, response.text
        assert response.json()["action"] == "preview"
        rid = next(iter(mock.catalog()))
        token = a.post(BASE + "library/" + rid + "/practice").json()["attempt_id"]
        path = URL + "/feedback/" + token
        assert a.get(path).status_code == 409
        key = mock.catalog()[rid]["printed_answer"]
        assert a.post(BASE + "attempt/" + token + "/submit", json={rid: key}).json()["score"] == 4
        assert a.get(path).status_code == 200
        assert b.get(path).status_code in (403, 404)
        assert a.post(BASE + "exams").status_code == 200
        assert a.post(URL, json=payload).status_code == 409
        assert a.get(path).status_code == 409
        b.close()
