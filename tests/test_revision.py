import hashlib
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.v1.endpoints import mock, revision


@pytest.fixture
def room(tmp_path, monkeypatch):
    monkeypatch.setattr(mock, "BANK", tmp_path)
    pool, pack = {}, {}
    for n in range(7):
        rid = str(n)
        im = Image.new("RGB",(10,10),(n,0,0))
        im.save(tmp_path/f"{rid}.png")
        sha = hashlib.sha256(im.tobytes()).hexdigest()
        pool[rid] = dict(record_id=rid, subject="Physics", type="MCQ", image=f"{rid}.png",
                         pixel_sha256=sha,paper_sha256="paper",printed_answer="2")
        if n<5:
            pack[rid] = dict(family=str(max(0,n-1)),chapter=25,solution="Worked steps",
                             pixel_sha256=sha,paper_sha256="paper",answer="2")
    monkeypatch.setattr(revision,"PACK",pack)
    monkeypatch.setattr(mock,"catalog",lambda:pool)
    monkeypatch.setattr(revision,"context",lambda:(pool,{25:{"name":"Electrostatics"}},
                                                    {r:25 for r in pool if r!="6"}))
    clock = [123456]
    monkeypatch.setattr(revision,"now",lambda:clock[0])
    app = FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as client:
        yield client,clock,pool


def start(client,rid="0"):
    return "/attempt/"+client.post(f"/library/{rid}/practice").json()["attempt_id"]


def test_revision_flow(room):
    c,clock,pool=room
    src=start(c)
    assert c.get(src+"/review").status_code==409
    assert "Worked steps" not in c.get(src).text
    c.post(src+"/submit",json={"0":"1"}).raise_for_status()
    c.post(src+"/submit",json={}).raise_for_status()
    assert c.get(src+"/review").json()["items"]["0"]["explanation"]=="Worked steps"
    assert c.put(src+"/review/0?reason=guess").status_code==422
    assert c.put(src+"/review/0?reason=reading").status_code==200
    assert c.get(src+"/review").json()["items"]["0"]["reason"]=="reading"
    tasks=c.get("/revision").json()
    assert [t["day"] for t in tasks]==[0,1,7]
    assert [t["ready"] for t in tasks]==[True,False,False]
    base=src+"/revision/0/"
    assert c.post(base+"1").status_code==409
    with ThreadPoolExecutor(2) as workers:
        children=list(workers.map(lambda _:c.post(base+"0").json()["attempt_id"],range(2)))
    assert children[0]==children[1]
    ids=set()
    for day in (0,1,7):
        clock[0]=123456+86400*day
        child="/attempt/"+c.post(base+str(day)).json()["attempt_id"]
        attempt=c.get(child).json()
        assert bool(attempt["guidance"]["hint"])==(day==0)
        rid=attempt["questions"][0]["record_id"]
        ids.add(rid)
        c.post(child+"/submit",json={rid:"1" if day==0 else "2"}).raise_for_status()
        if day==1:
            assert c.post(base+"7").status_code==409
    assert ids=={"2","3","4"}
    assert [t["score"] for t in c.get("/revision").json()]==[-1,4,4]


def test_guest_and_non_misses(room):
    c,_,_=room
    for value in ("2",""):
        src=start(c)
        c.post(src+"/submit",json={"0":value}).raise_for_status()
        assert c.put(src+"/review/0?reason=time").status_code==404
    assert not c.get("/revision").json()
    c.post(start(c,"6")+"/submit",json={"6":"3"}).raise_for_status()
    assert not c.get("/revision").json()[0]["available"]
    src=start(c)
    c.post(src+"/submit",json={"0":"1"})
    with TestClient(c.app) as other:
        assert other.get("/revision").json()==[]
        assert other.get(src+"/review").status_code==404
        assert other.put(src+"/review/0?reason=time").status_code==404
        assert other.post(src+"/revision/0/0").status_code==404


def test_fallback_and_exhaustion(room):
    c,clock,pool=room
    src=start(c)
    c.post(src+"/submit",json={"0":"4"})
    for rid in ("2","3","4"):
        start(c,rid)
    pool["0"]["printed_answer"]="3"
    assert c.get(src+"/review").json()["items"]=={}
    assert c.post(src+"/revision/0/0").status_code==409
    pool["0"]["printed_answer"]="2"
    child=c.post(src+"/revision/0/0").json()["attempt_id"]
    assert c.get("/attempt/"+child).json()["guidance"]["scope"]=="chapter"
    clock[0]+=86400
    assert c.post(src+"/revision/0/1").status_code==409

