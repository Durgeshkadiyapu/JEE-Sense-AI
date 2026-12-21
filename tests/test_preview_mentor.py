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
        monkeypatch.delenv("GROQ_API_KEY", raising=False)
        assert a.post(URL, json=payload).json()["lesson"]["topic"] == "inertia"
        reply = a.post(URL, json={**payload, "generate_from_card": True}).json()
        assert reply["tutor"]["status"] == "unconfigured"
        assert reply["lesson"]["topic"] == "inertia"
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


def test_rag_opt_in_and_privacy(monkeypatch):
    import json

    import httpx

    from app import llm_gateway

    monkeypatch.setenv("GROQ_API_KEY", "fixture")
    monkeypatch.setattr(llm_gateway, "gateway", llm_gateway.Gateway())
    sent = []

    def respond(url, **kwargs):
        assert url == llm_gateway.URL
        sent.append(json.dumps(kwargs["json"]))
        content = {
            "supported": True,
            "steps": [
                {
                    "source": 1,
                    "citation": 1,
                    "explanation": "Without net force velocity stays constant.",
                }
            ],
        }
        return httpx.Response(
            200,
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}]
            },
        )

    monkeypatch.setattr(llm_gateway.httpx, "post", respond)
    q = "Please explain inertia in simple terms"

    def ask(generate):
        return preview_mentor.guide(
            preview_mentor.Turn(question=q, generate_from_card=generate), "private-owner"
        )

    assert ask(False).tutor is None and not sent
    result = ask(True)
    assert result.tutor.verified is False
    step = result.tutor.steps[0]
    assert step.quote in result.references.evidence[0].text and step.id == result.lesson.evidence_id
    assert len(sent) == 1 and q not in sent[0] and "private-owner" not in sent[0]
    assert ask(True) == result and len(sent) == 1
    monkeypatch.delenv("GROQ_API_KEY")
    assert ask(True).tutor.status == "unconfigured"
    with pytest.raises(ValueError):
        preview_mentor.Turn(question=q, generate_from_card="true")


def test_suggestions_do_not_trigger_generation(monkeypatch):
    from app import groq_tutor, mentor

    monkeypatch.setattr(
        mentor, "advise", lambda *_: mentor.Guidance(intent="concept", message="concept")
    )
    monkeypatch.setattr(
        groq_tutor, "explain", lambda *a, **kw: pytest.fail("unexpected outbound call")
    )
    body = preview_mentor.Turn(
        question="Why do passengers move when the bus brakes suddenly?", generate_from_card=True
    )
    r = preview_mentor.guide(body, "guest")
    assert r.suggestions[0] == "inertia" and r.tutor is None
    assert (
        preview_mentor.guide(body.model_copy(update={"subject": "Chemistry"}), "guest").suggestions
        == []
    )


@pytest.mark.parametrize(
    "code,status",
    [
        (429, "rate_limited"),
        (503, "provider_unavailable"),
        (401, "authentication_failed"),
        (200, "invalid_citation"),
    ],
)
def test_safe_fallback(monkeypatch, code, status):
    import json

    import httpx

    from app import llm_gateway

    monkeypatch.setenv("GROQ_API_KEY", "fixture")
    monkeypatch.setattr(llm_gateway, "gateway", llm_gateway.Gateway())
    calls = []

    def respond(*args, **kwargs):
        calls.append(1)
        content = {
            "supported": True,
            "steps": [{"source": 1, "citation": 999, "explanation": "should be withheld"}],
        }
        return httpx.Response(
            code,
            headers={"retry-after": "25"},
            json={
                "choices": [{"finish_reason": "stop", "message": {"content": json.dumps(content)}}]
            },
        )

    monkeypatch.setattr(llm_gateway.httpx, "post", respond)
    body = preview_mentor.Turn(question="Explain inertia", generate_from_card=True)
    result = preview_mentor.guide(body, "student")
    assert result.tutor.status == status and result.lesson.topic == "inertia"
    assert "should be withheld" not in result.model_dump_json()
    if code == 429:
        assert (
            preview_mentor.guide(body, "student").tutor.status == "rate_limited" and len(calls) == 1
        )
