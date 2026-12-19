import json
from contextlib import closing
from datetime import date

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient

from app.api.v1.endpoints import mock, performance, revision

TODAY = date(2026,12,16)


@pytest.fixture
def room(tmp_path,monkeypatch):
    monkeypatch.setattr(mock,"BANK",tmp_path)
    pool = {str(i):dict(record_id=str(i), paper_sha256="test", pixel_sha256=str(i),
                        subject="Physics", type="MCQ", printed_answer="2") for i in range(18)}
    chapters = {i:dict(name=f"Topic {i}",subject="Physics") for i in (1,2,3)}
    labels = {str(i):i//5+1 for i in range(15)}
    monkeypatch.setattr(revision,"context",lambda:(pool,chapters,labels))
    with closing(mock.attempts()) as db:
        def add(ids,marks,stamp="2026-12-16 00:00:00",owner="student",day=None):
            rows = [pool[str(k)] for k in ids]
            with db:
                token=mock.insert_attempt(db,rows,owner)
                if marks is not None:
                    result=mock.grade(rows,{str(k):{4:"2",-1:"1",0:""}[m]
                                            for k,m in zip(ids,marks,strict=True)})
                    db.execute("UPDATE attempts SET result=? WHERE id=?",(json.dumps(result),token))
                db.execute("UPDATE practice_state SET updated=? WHERE id=?",(stamp,token))
                if day is not None:
                    db.execute("INSERT INTO review_tasks VALUES(?,?,?,?,?,?)",
                               (token+"-origin","q",day,0,token,"skill"))
            return token
        def read(days=30):
            return performance.summarize(db,"student",days,mock.SUBJECTS,TODAY)
        yield add, read, db, pool


def test_empty_draft_and_unrelated_owner(room):
    add,read,_,_=room
    add([0],None)
    add([1],[-1],owner="other")
    assert read()["lifetime"]==0
    assert read()["daily"]==[]


def test_focus_boundary_and_skips(room):
    add,read,_,_=room
    add(range(15), [4,4,-1,-1,-1, 4,4,4,-1,-1, -1,-1,-1,-1,0])
    add([0,1,14],[4,4,4])
    data=read()
    assert [c["status"] for c in data["chapters"]]==["focus","measured","collecting"]
    c=data["overall"]
    assert (c["correct"],c["wrong"],c["skipped"],c["repeats"])==(8,9,1,3)
    assert (c["first_correct"],c["first_wrong"])==(5,9)
    assert data["completed"]==2
    assert data["subjects"]["Physics"]==c


def test_date_boundary_and_prior_seen(room):
    add,read,db,_=room
    old=add([0],[-1],"2026-12-09 18:29:59")
    new=add([0,2],[4,-1],"2026-12-09 18:30:00")
    with db:
        db.executemany("INSERT INTO mistakes VALUES (?,?,?)",[(old,"0","time"),(new,"2","reading")])
    data=read(7)
    assert data["lifetime"]==2 and data["completed"]==1
    assert data["overall"]["repeats"]==1 and data["overall"]["first_correct"]==0
    assert data["daily"][0]["date"]=="2026-12-10"
    assert list(data["reasons"].values())==[1]
    assert len(read(0)["reasons"])==2


def test_guided_delayed_and_missing_labels(room):
    add,read,_,pool=room
    add([1],[4],day=0)
    add([2],[4],day=1)
    add([3],[0],day=7)
    add([4,16],[-1,0])
    pool["4"]["pixel_sha256"]="changed"
    data=read()
    assert data["unmapped"]==2
    assert data["overall"]["guided"]==1
    assert data["checks"]["correct"]==data["checks"]["skipped"]==1
    assert data["chapters"][0]["first_correct"]==1
    assert data["chapters"][0]["first_wrong"]==0


def test_endpoint_privacy_and_time_filter(room):
    _,_,db,pool=room
    app=FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as client,TestClient(app) as other:
        assert client.get("/performance?days=5").status_code==422
        assert client.get("/performance").json()["completed"]==0
        from hashlib import sha256
        owner=sha256(client.cookies[mock.GUEST_COOKIE].encode()).hexdigest()
        with db:
            token=mock.insert_attempt(db,[pool["0"]],owner)
        assert client.post(f"/attempt/{token}/submit",json={"0":"2"}).status_code==200
        response=client.get("/performance?days=0")
        assert "no-store" in response.headers["cache-control"]
        assert response.json()["overall"]["correct"]==1
        assert "printed_answer" not in response.text and "pixel_sha256" not in response.text
        assert token not in other.get("/performance").text

