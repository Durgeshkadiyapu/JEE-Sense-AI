from concurrent.futures import ThreadPoolExecutor
from contextlib import closing

import numpy as np
import pytest
from fastapi.testclient import TestClient

from app.api.v1.endpoints import mock, recommendations as rec, revision
from test_revision import room, start

URL = "/recommendations"


@pytest.fixture
def study(room, monkeypatch):
    client, clock, pool = room
    monkeypatch.setattr(revision, "PACK", {})
    records = {k: [v["pixel_sha256"], k, 25] for k, v in pool.items()}
    records["1"][1] = "0"
    monkeypatch.setattr(rec, "resources", lambda: (records, {k:int(k) for k in pool}, np.eye(7)))
    return client, clock, pool


def test_personalized(study):
    c, clock, pool = study
    assert c.get(URL).json()["status"] == "empty"
    c.post(start(c, "5")+"/submit", json={}).raise_for_status()
    assert c.get(URL).json()["items"] == []
    for _ in range(2):
        c.post(start(c)+"/submit", json={"0":"1"}).raise_for_status()
    item, = c.get(URL).json()["items"]
    assert item == dict(subject="Physics", chapter="Electrostatics", rid="2", missed=1, total=1)
    with TestClient(c.app) as other:
        assert other.get(URL).json()["items"] == []
        assert other.post(URL+"/2").status_code == 409
    with ThreadPoolExecutor(2) as workers:
        responses = list(workers.map(lambda _: c.post(URL+"/2"), range(2)))
    assert sorted(r.status_code for r in responses) == [200,409]
    launch = next(r for r in responses if r.is_success)
    assert "printed_answer" not in launch.text
    assert c.get(URL).json()["stats"]["unfinished"] == 1
    c.post("/attempt/"+launch.json()["attempt_id"]+"/submit", json={"2":"2"}).raise_for_status()
    clock[0] += 86400
    follow = c.post(URL+"/3").json()
    c.post("/attempt/"+follow["attempt_id"]+"/submit", json={}).raise_for_status()
    clock[0] += 6*86400
    assert c.get(URL).json()["stats"] == dict(started=2, answered=1, correct=1,
        skipped=1, unfinished=0, mature=1, returned=1)
    start(c, "4")
    assert c.get(URL).json()["status"] == "exhausted"


def test_stale_and_missing(study, monkeypatch):
    c, _, pool = study
    c.post(start(c)+"/submit", json={"0":"1"}).raise_for_status()
    pool["2"]["pixel_sha256"] = "changed"
    assert c.post(URL+"/2").status_code == 409
    pool["0"]["printed_answer"] = "1"
    assert c.get(URL).json()["items"] == []
    monkeypatch.setattr(rec, "resources", lambda: None)
    assert c.get(URL).json()["status"] == "unavailable"


def test_exam(study):
    c, clock, _ = study
    token = start(c).split("/")[-1]
    with closing(mock.attempts()) as db, db:
        db.execute("INSERT INTO timed_exam(id,blueprint,seed,started,deadline) VALUES (?,?,?,?,?)",
                   (token, "{}", "a", clock[0], clock[0]+10))
    assert c.get(URL).json()["status"] == "exam"
    assert c.post(URL+"/2").status_code == 409


def test_recent_recovery():
    assert rec.priorities({1:[("a",True),("b",False),("c",False)]}) == []
    assert rec.priorities({1:[("a",True)],2:[("b",True),("c",True)]})[0][1:] == (2,"c")



@pytest.mark.skipif(__import__("os").getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL")
def test_signed_in_recommendations(study):
    import secrets
    from student_fixture import temporary_schema
    c, _, _ = study
    with temporary_schema():
        c.post("/account/register", json=dict(username="SuggestTest", password=secrets.token_hex(16))).raise_for_status()
        c.post(start(c)+"/submit", json={"0":"1"}).raise_for_status()
        assert c.get(URL).json()["items"][0]["rid"] == "2"
        c.post(URL+"/2").raise_for_status()
        assert c.get(URL).json()["stats"]["unfinished"] == 1
        assert c.post(URL+"/2").status_code == 409

