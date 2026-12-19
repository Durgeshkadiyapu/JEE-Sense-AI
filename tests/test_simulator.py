from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from hashlib import sha256

import pytest
from fastapi import FastAPI, HTTPException
from fastapi.testclient import TestClient
from PIL import Image

from app.api.v1.endpoints import mock, simulator


def bank():
    pool = {}
    for subject in mock.SUBJECTS:
        for kind, n in simulator.QUOTAS.items():
            for i in range(n+3):
                rid = f"{subject}-{kind}-{i}"
                pool[rid] = dict(subject=subject,type=kind,record_id=rid,
                    printed_answer="2",pixel_sha256=rid,image=rid+".png")
    return pool


def test_100_seeds_and_shortages():
    pool = bank()
    for seed in range(100):
        rows = simulator.sample(pool,pool,mock.SUBJECTS,seed)
        assert len({r["record_id"] for r in rows})==75
        assert Counter((r["subject"],r["type"]) for r in rows)=={
            (s,k):n for s in mock.SUBJECTS for k,n in simulator.QUOTAS.items()}
        assert rows==simulator.sample(pool,list(reversed(pool)),mock.SUBJECTS,seed)
    for i in range(4):
        pool[f"Physics-NUMERICAL-{i}"]["printed_answer"]="1.25"
    with pytest.raises(HTTPException,match="Physics NUMERICAL needs 5, available 4"):
        simulator.sample(pool,pool,mock.SUBJECTS,0)


@pytest.fixture
def exam(tmp_path,monkeypatch):
    pool=bank()
    for i,row in enumerate(pool.values()):
        im=Image.new("RGB",(10,10),(0,i,20))
        im.save(tmp_path/row["image"])
        row["pixel_sha256"]=sha256(im.tobytes()).hexdigest()
    monkeypatch.setattr(mock,"BANK",tmp_path)
    monkeypatch.setattr(mock,"catalog",lambda:pool)
    monkeypatch.setattr(mock,"reviewed_chapters",lambda p:({},dict.fromkeys(p,1)))
    clock=[1000]
    monkeypatch.setattr(simulator,"now",lambda:clock[0])
    app=FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as client:
        token=client.post("/exams").json()["attempt_id"]
        yield client,token,clock


def test_palette_and_report(exam):
    c,t,clock=exam
    path="/attempt/"+t
    data=c.get(path).json()
    assert data["exam"]["deadline"]==11800
    assert "printed_answer" not in str(data)
    draft=dict(answers={q["record_id"]:"2" for q in data["questions"]},
               position=74,flagged=[0,74],visited=list(range(75)),revision=0)
    del draft["answers"][data["questions"][74]["record_id"]]
    draft["answers"][data["questions"][1]["record_id"]]="1"
    assert c.put("/exams/"+t,json=draft).json()["revision"]==1
    assert c.put("/exams/"+t,json=draft).status_code==409
    assert c.get(path).json()["exam"]["flagged"]==[0,74]
    assert c.put(path+"/answers?revision=1",json={}).status_code==409
    assert c.post(path+"/submit?revision=1",json={}).status_code==422
    clock[0]+=82
    with ThreadPoolExecutor(2) as pool:
        a,b=pool.map(lambda _:c.post(path+"/submit?revision=1").json(),range(2))
    assert a==b and a["score"]==291 and a["maximum"]==300
    assert a["exam"]["subjects"]["Mathematics"]["score"]==95
    assert a["exam"]["subjects"]["Chemistry"]["skipped"]==1
    assert a["exam"]["elapsed"]==82 and not a["exam"]["expired"]
    assert c.get(path).json()["result"]==a
    assert len(c.get("/revision").json())==3


@pytest.mark.parametrize("trigger",["sweep","resume","late_submit"])
def test_deadline(exam,trigger):
    c,t,clock=exam
    path="/attempt/"+t
    rid=c.get(path).json()["questions"][20]["record_id"]
    draft=dict(answers={rid:"-1.5"},position=20,visited=[0,20],flagged=[20],revision=0)
    assert c.put("/exams/"+t,json=draft).status_code==422
    draft["answers"][rid]="2"
    clock[0]+=10799
    assert c.put("/exams/"+t,json=draft).status_code==200
    with TestClient(c.app) as other:
        assert other.put("/exams/"+t,json=draft).status_code==404
        assert other.get(path).status_code==404
    clock[0]+=1
    draft.update(answers={},revision=1)
    assert c.put("/exams/"+t,json=draft).status_code==409
    if trigger=="sweep":
        simulator.sweep()
        assert c.get("/attempts").json()["items"][0]["score"]==4
    elif trigger=="late_submit":
        assert c.post(path+"/submit",json={rid:"1"}).json()["score"]==4
    result=c.get(path).json()["result"]
    assert result["score"]==4 and result["exam"]["expired"]
    assert result["exam"]["elapsed"]==10800
    assert c.post(path+"/submit").json()==result



def test_seven_marks_flagged_zero_and_blank(exam):
    client, token, _ = exam
    path = "/attempt/" + token
    questions = client.get(path).json()["questions"]
    zero = next(i for i, row in enumerate(questions) if row["type"] == "NUMERICAL")
    first, second = [i for i, row in enumerate(questions) if row["type"] == "MCQ"][:2]
    answers = {questions[i]["record_id"]: "2" for i in (first, second)}
    answers[questions[zero]["record_id"]] = "0"
    draft = dict(answers=answers, flagged=[first], visited=[first, second, zero],
                 position=zero, revision=0)
    assert client.put("/exams/" + token, json=draft).json()["revision"] == 1
    assert client.get(path).json()["answers"] == answers
    result = client.post(path + "/submit?revision=1").json()
    assert result["score"] == 7
    assert result["questions"][first]["flagged"]
    assert result["questions"][zero]["marks"] == -1
    assert sum(item["marks"] == 0 for item in result["questions"]) == 72
    assert client.post(path + "/submit?revision=1").json() == result
