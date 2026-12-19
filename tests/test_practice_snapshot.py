"""Exercise the local practice router with an isolated synthetic bank."""
from concurrent.futures import ThreadPoolExecutor
import hashlib
import json
from threading import Barrier

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image, ImageDraw

from app.api.v1.endpoints import mock


@pytest.fixture
def client(tmp_path, monkeypatch):
    monkeypatch.setattr(mock, "BANK", tmp_path)
    (tmp_path / "reviews").mkdir()
    rows, reviews = [], {}
    for rid, kind, answer in [("a", "MCQ", "2"), ("b", "NUMERICAL", "3")]:
        image = Image.new("RGB", (300, 60), "white")
        prompt = "Which is even? 1) 1  2) 2  3) 3  4) 5" if rid == "a" else "Evaluate 1 + 2."
        ImageDraw.Draw(image).text((10, 10), prompt, fill="black")
        image.save(tmp_path / f"{rid}.png")
        sha = hashlib.sha256(image.tobytes()).hexdigest()
        rows.append(dict(record_id=rid, type=kind, printed_answer=answer, image=f"{rid}.png",
                         pixel_sha256=sha, paper_sha256="fixture"))
        reviews[rid] = dict(status="approved", subject="Mathematics", sha256=sha,
                            answer=answer, paper_sha256="fixture", question_type=kind)
    (tmp_path / "validated.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows))
    (tmp_path / "reviews/question-review-batch-001.json").write_text(json.dumps(reviews))
    app = FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as c:
        yield c


def start(client, rid="a"):
    res = client.post(f"/library/{rid}/practice")
    assert res.status_code == 200
    data = res.json()
    assert set(data) == {"attempt_id", "total_questions", "breakdown", "questions"}
    assert set(data["questions"][0]) == {"record_id", "subject", "type"}
    return "/attempt/" + data["attempt_id"] + "/submit"


@pytest.mark.parametrize("rid,value,score", [("a", "2", 4), ("a", "1", -1), ("a", "", 0), ("b", "3.0", 4)])
def test_grade_and_replay(client, rid, value, score):
    url = start(client, rid)
    result = client.post(url, json={rid: value})
    assert result.status_code == 200
    assert result.json()["score"] == score
    assert client.post(url, json={rid: "4"}).json() == result.json()


def test_invalid_answers_do_not_finalize(client):
    url = start(client, "b")
    for payload in [{"a":"2"}, {"b":"NaN"}, {"b":"Infinity"}]:
        assert client.post(url, json=payload).status_code == 422
    assert client.post(url, json={"b":"3"}).json()["score"] == 4


def test_concurrent_submit(client):
    url = start(client)
    barrier = Barrier(2)

    def submit(value):
        barrier.wait(timeout=10)
        response = client.post(url, json={"a":value})
        assert response.status_code == 200
        return response.json()

    with ThreadPoolExecutor(2) as pool:
        first, second = pool.map(submit, ["1","2"])
    assert first == second == client.post(url,json={}).json()
    assert first["score"] in {-1,4}


def test_changed_crop_or_decision(client):
    Image.new("RGB",(20,20)).save(mock.BANK / "a.png")
    assert client.post("/library/a/practice").status_code == 409
    path = mock.BANK / "reviews/question-review-batch-001.json"
    decisions = json.loads(path.read_text())
    decisions["b"]["answer"] = "4"
    path.write_text(json.dumps(decisions))
    assert client.post("/library/b/practice").status_code == 404

def test_restart_and_history(client):
    url = start(client)
    path = url.removesuffix("/submit")
    assert client.put(path+"/answers?revision=0",json={"a":"2"}).json()=={"revision":1}
    app = FastAPI()
    app.include_router(mock.router)
    with TestClient(app, cookies=client.cookies) as restarted:
        draft = restarted.get(path).json()
        assert draft["answers"] == {"a":"2"} and draft["result"] is None
        assert set(draft["questions"][0]) == {"record_id","subject","type"}
        assert restarted.get("/attempts").json()["items"][0]["score"] is None
        assert restarted.post(url+"?revision=1").json()["score"] == 4
        assert restarted.get("/attempts").json()["items"][0]["score"] == 4
        assert restarted.get(path).json()["result"]["score"] == 4
        assert restarted.put(path+"/answers?revision=2",json={}).status_code==409


def test_guest_isolation(client):
    url = start(client)
    path = url.removesuffix("/submit")
    with TestClient(client.app) as other:
        assert other.get("/attempts").json()["items"] == []
        assert other.get(path).status_code == 404
        assert other.get(path+"/image/a").status_code == 404
        assert other.put(path+"/answers?revision=0",json={"a":"1"}).status_code == 404
        assert other.post(url,json={}).status_code == 404
        assert client.post(url,json={"a":"2"}).status_code == 200
        assert other.get(path).status_code == 404
        assert other.post(url,json={}).status_code == 404


def test_revision_and_clear(client):
    url = start(client)
    path = url.removesuffix("/submit")
    save = path+"/answers?revision="
    assert client.put(save+"0",json={"a":"9"}).status_code == 422
    assert client.put(save+"0",json={"a":"1"}).json()["revision"]==1
    assert client.put(save+"0",json={"a":"3"}).status_code == 409
    assert client.post(url,json={"a":"3"}).status_code == 409
    assert client.get(path).json()["answers"]=={"a":"1"}
    assert client.put(save+"1",json={"a":""}).json()["revision"]==2
    assert client.post(url+"?revision=2").json()["score"]==0


def test_legacy_rows_are_private(client):
    import sqlite3
    from contextlib import closing
    with closing(sqlite3.connect(mock.BANK/"local_attempts.sqlite3")) as db, db:
        db.execute("CREATE TABLE attempts (id TEXT PRIMARY KEY, rows TEXT, result TEXT)")
        db.execute("INSERT INTO attempts VALUES ('legacy','[]',NULL)")
    assert client.get("/attempt/legacy").status_code==404
    assert client.get("/attempts").json()["items"]==[]
    start(client)
    with closing(mock.attempts()) as db:
        assert db.execute("SELECT COUNT(*) FROM attempts").fetchone()==(2,)


