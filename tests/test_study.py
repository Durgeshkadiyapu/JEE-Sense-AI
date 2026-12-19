import os
import secrets

import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints import mock, revision, study
from test_revision import room, start


def ask(client, question):
    return client.post("/assistant", json={"question":question})


def test_history(room, monkeypatch):
    c, now, pool = room
    monkeypatch.setattr(revision, "context", lambda: (pool, {25:dict(name="Electrostatics",subject="Physics")},
                                                       {k:25 for k in pool}))
    assert not ask(c,"Where am I weak?").json()["chapters"]
    for rid in ["0","0","1","2","3","4"]:
        c.post(start(c,rid)+"/submit", json={rid:"1"}).raise_for_status()
    response = ask(c,"Where am I weak?")
    assert "printed_answer" not in response.text
    assert response.json()["chapters"][0]["total"] == 5
    assert response.json()["chapters"][0]["status"] == "focus"
    plan = ask(c,"Plan my revision").json()
    assert len(plan["steps"]) == 6
    assert sum(t["ready"] for t in plan["steps"]) == 3
    assert plan["pending"] == 18
    with TestClient(c.app) as other:
        assert ask(other,"Plan my revision").json()["pending"] == 0
        assert not ask(other,"Where am I weak?").json()["chapters"]
    pool["0"]["printed_answer"] = "4"
    assert ask(c,"Where am I weak?").json()["chapters"][0]["status"] == "collecting"
    assert ask(c,"Plan my revision").json()["pending"] == 12


def test_unsupported(room):
    c, _, _ = room
    for prompt in ("solve this question","2024 2025 questions","   ","give me solutions"):
        assert ask(c,prompt).json()["kind"] == "clarify"
    assert ask(c,"a"*241).status_code == 422


def test_citations(room,monkeypatch):
    c, _, pool = room
    row = pool["0"]
    row.update(paper="JEEMAIN_2026_04_02_S1.pdf",question_number=1)
    hit = dict(row)
    monkeypatch.setattr(mock,"library",lambda **kw:dict(items=[hit],chapters=[],search_mode="hybrid"))
    monkeypatch.setattr(mock,"keyword_index",lambda *args:{"0":"a capacitor"})
    monkeypatch.setattr(mock,"BANK",mock.BANK / "bank")
    mock.BANK.mkdir()
    (mock.BANK.parent/"records.jsonl").touch()
    row["image"] = str(mock.BANK.parent/"0.png")
    response = ask(c,"Find capacitor questions")
    assert "printed_answer" not in response.text
    assert response.json()["items"][0]["question_number"] == 1
    assert c.get("/assistant/0/image").status_code == 200
    assert not ask(c,"unrelatedword").json()["items"]
    hit["question_number"] = 2
    assert not ask(c,"capacitor").json()["items"]
    hit["question_number"] = 1
    row["pixel_sha256"] = "changed"
    assert not ask(c,"capacitor").json()["items"]
    assert c.get("/assistant/0/image").status_code == 409


def test_exam(room):
    c, clock, _ = room
    token = start(c).split("/")[-1]
    from contextlib import closing
    with closing(mock.attempts()) as db, db:
        db.execute("INSERT INTO timed_exam(id,blueprint,seed,started,deadline) VALUES (?,?,?,?,?)",
                   (token,"{}","a",clock[0],clock[0]+10))
    for q in ["Plan my revision","Where am I weak?","Find capacitor questions"]:
        assert ask(c,q).status_code == 409
    assert c.get("/assistant/0/image").status_code == 409
    with TestClient(c.app) as other:
        assert ask(other,"Plan my revision").status_code == 200
    clock[0] += 10
    assert ask(c,"Plan my revision").status_code == 200


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL")
def test_account(room,monkeypatch):
    from student_fixture import temporary_schema
    c, _, pool = room
    monkeypatch.setattr(revision, "context", lambda: (pool, {25:dict(name="Electrostatics",subject="Physics")},
                                                     {k:25 for k in pool}))
    with temporary_schema():
        c.post("/account/register",json=dict(username="StudyTest",password=secrets.token_hex(16))).raise_for_status()
        c.post(start(c)+"/submit",json={"0":"1"}).raise_for_status()
        assert ask(c,"Plan my revision").json()["pending"] == 3
        assert ask(c,"Where am I weak?").json()["chapters"][0]["total"] == 1



def test_chemistry_and_schedule(room, monkeypatch):
    c, _, _ = room
    monkeypatch.setattr(study, "retrieve", lambda q: dict(kind="sources"))
    for q in ("Find questions on weak acids", "questions on solutions"):
        assert ask(c,q).json()["kind"] == "sources"
    assert ask(c,"What should I revise today?").json()["kind"] == "plan"
