"""Exercise the public 525 edition through FastAPI. Real providers are never called."""
import os
import secrets
from collections import Counter

import pytest
from fastapi.testclient import TestClient
from app.api.v1.endpoints import mock, simulator, revision
from app import preview

API = "/api/v1/mock/"


def call(client, path, data=None, method=None, status=200):
    response = client.request(method or ("POST" if data is not None else "GET"), API+path,
                              **({"json":data} if data is not None else {}))
    assert response.status_code == status, (path,response.status_code,response.text[:110])
    return response.json()


@pytest.fixture(scope="module")
def edition():
    with pytest.MonkeyPatch.context() as patch:
        patch.setenv("JEE_ORIGINAL_525","1")
        patch.setattr(simulator,"sweep_accounts",lambda:None)
        with TestClient(preview.app,base_url="https://testserver") as client:
            yield client


@pytest.fixture
def c(edition):
    edition.cookies.clear()
    preview.writes.clear()
    return edition


def test_contract(c):
    assert c.get("/healthz").json()["records"] == 525
    overview=call(c,"overview")
    assert overview["records"] == overview["worked"] == overview["verified_chapters"] == 525
    assert overview["option_targets"] == 420
    assert call(c,"library")["subjects"] == dict.fromkeys(mock.SUBJECTS,50)
    assert call(c,"library?figures=true")["total"] == 30
    assert call(c,"library?level=11")["total"] == 84
    assert call(c,"library?level=12")["total"] == 66
    assert call(c,"library?q=water&mode=hybrid")["total"] > 0
    assert call(c,"library?worked=true")["total"] == 150
    pool=mock.catalog()
    reserved=next(k for k,q in pool.items() if q["session_set"]=="mock-1")
    assert c.get(API+"library/"+reserved+"/image").status_code == 404
    call(c,"library/"+reserved+"/practice",method="POST",status=404)
    call(c,"practice",dict(ids=[reserved]),status=409)
    call(c,"attempts?num_questions=151",method="POST",status=409)
    for q in pool.values():
        assert mock.checked_image(q).startswith(b"\x89PNG")
    q=call(c,"library")["items"][0]
    assert not {"key","hints","solution","printed_answer","pixel_sha256"}.intersection(q)


@pytest.mark.parametrize("level",["11","12","dropper","other"])
def test_plans(c,level):
    p=call(c,"profile")
    call(c,"profile",dict(p,level=level,minutes=25,subjects=["Physics","Chemistry"]),"PUT")
    pool=mock.catalog()
    planned=call(c,"practice",dict(use_plan=True))
    assert planned["breakdown"] == {"Physics":5,"Chemistry":5}
    def verify(items):
        for q in items:
            row=pool[q["record_id"]]
            assert row["session_set"] == "practice"
            if level in {"11","12"}:
                assert row["study_level"] == level
    verify(planned["questions"])
    plan=call(c,"dashboard/preview",dict(minutes=25))
    if level in {"11","12"}:
        assert "Class "+level in plan["reason"]
    start=dict(minutes=25,token=plan["token"],requestId=secrets.token_hex(12))
    session=call(c,"dashboard/start",start)
    assert session == call(c,"dashboard/start",start)
    items=call(c,"attempt/"+session["attempt_id"])["questions"]
    verify(items)
    assert len(items)==plan["count"]==10
    assert not {q["record_id"] for q in items}.intersection(q["record_id"] for q in planned["questions"])
    call(c,"dashboard/start",dict(start,requestId=secrets.token_hex(12)),status=409)


def test_mistake_to_recommendation(c):
    pool,_,labels = revision.context()
    ids=[k for k,q in pool.items() if q["session_set"]=="practice" and q["study_level"]=="11"]
    counts=Counter(labels[k] for k in ids)
    rid=next(k for k in ids if counts[labels[k]]>=3 and pool[k]["type"]=="MCQ")
    call(c,"profile",dict(call(c,"profile"),level="11"),"PUT")
    session=call(c,"practice",dict(ids=[rid]))
    path="attempt/"+session["attempt_id"]
    assert c.get(API+path+"/key/"+rid).status_code==409
    hint=call(c,path+"/tutor/"+rid)
    assert hint["scope"]=="question" and "printed_answer" not in hint
    assert len(call(c,path+"/tutor/"+rid+"?stage=steps")["steps"])==2
    call(c,path+"/tutor/"+rid+"?stage=solution",status=409)
    wrong="1" if pool[rid]["printed_answer"]!="1" else "2"
    assert call(c,path+"/submit",{rid:wrong})["score"]==-1
    assert call(c,path+"/results")["overall"]["score"]==-1
    solved=call(c,path+"/tutor/"+rid+"?stage=solution")
    assert solved["evidence"]=="original_exercise" and solved["explanation"]
    assert c.get(API+path+"/key/"+rid).status_code==200
    assert call(c,"dashboard/home")["dueCount"]==1
    assert call(c,"mistakes")["items"][0]["record_id"]==rid
    assert call(c,"performance")
    suggestions=call(c,"recommendations")
    choice=suggestions["items"][0]
    new=choice["rid"]
    assert choice["level"]=="11" and choice["method"]=="bge-small-en-v1.5"
    assert labels[new]==labels[rid] and new!=rid and pool[new]["session_set"]=="practice"
    assert 0<=choice["priority_boost"]<=0.03
    fresh=call(c,"recommendations/"+new,method="POST")
    assert fresh["questions"][0]["record_id"]==new
    child=call(c,path+"/revision/"+rid+"/0",method="POST")
    retry=call(c,"attempt/"+child["attempt_id"])["questions"][0]["record_id"]
    assert pool[retry]["session_set"]=="practice" and retry not in {new,rid}
    c.cookies.clear()
    call(c,path,status=404)


def test_papers(c):
    pool=mock.catalog()
    seen=set()
    for n in range(1,6):
        config=call(c,"exams/config")
        assert config["rotation"]["number"]==n
        token=call(c,"exams",method="POST")["attempt_id"]
        assert call(c,"exams",method="POST")["attempt_id"]==token
        path="attempt/"+token
        paper=call(c,path)
        ids=[q["record_id"] for q in paper["questions"]]
        assert len(ids)==75 and seen.isdisjoint(ids)
        seen.update(ids)
        assert all(pool[k]["session_set"]==f"mock-{n}" for k in ids)
        assert all("printed_answer" not in q for q in paper["questions"])
        call(c,path+"/tutor/"+ids[0],status=409)
        call(c,"practice",dict(count=2),status=409)
        answers={k:pool[k]["printed_answer"] for k in ids}
        draft=dict(answers=answers,visited=list(range(75)),flagged=[0],position=74,revision=0)
        saved=call(c,"exams/"+token,draft,"PUT")
        assert call(c,path)["answers"]==answers
        result=call(c,path+"/submit?revision="+str(saved["revision"]),method="POST")
        assert result["score"]==result["maximum"]==300
        assert call(c,path+"/results")["overall"]["score"]==300
        assert call(c,path+"/tutor/"+ids[0]+"?stage=solution")["worked"]
    assert len(seen)==375
    assert call(c,"exams/config")["rotation"]["repeating"] is True


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES")!="1",reason="local PostgreSQL required")
def test_persist(c):
    from student_fixture import temporary_schema
    with temporary_schema():
        login=dict(username="Test"+secrets.token_hex(5),password=secrets.token_hex(16))
        call(c,"account/register",login)
        call(c,"profile",dict(call(c,"profile"),level="12",onboarded=True),"PUT")
        attempt=call(c,"practice",dict(use_plan=True))
        first=attempt["questions"][0]["record_id"]
        key=mock.catalog()[first]["printed_answer"]
        path="attempt/"+attempt["attempt_id"]
        assert call(c,path+"/submit",{first:key})["score"]==4
        token=call(c,"exams",method="POST")["attempt_id"]
        call(c,"account/logout",method="POST")
        c.cookies.clear()
        call(c,path,status=404)
        call(c,"account/login",login)
        assert call(c,"profile")["level"]=="12"
        assert call(c,"exams/config")["rotation"]["active"]
        assert call(c,"exams",method="POST")["attempt_id"]==token
        call(c,"attempt/"+token+"/submit",method="POST")
        assert call(c,path+"/results")["overall"]["score"]==4
        assert call(c,"exams/config")["rotation"]["number"]==2


def test_every_original_is_bound_to_the_right_prompt_and_solution(c):
    from app.api.v1.endpoints import student, coaching
    ctx = mock.study_context()
    pool = ctx[0]
    for rid,row in pool.items():
        prompt = mock.attempt_item(row)["prompt"]
        assert set(prompt) == {"stem","choices","diagram","graph_choices","prompt_height"}
        if prompt["prompt_height"]:
            assert 0 < prompt["prompt_height"] < min(b[1] for b in student.verified_layout(row)["options"])
        assert prompt["stem"] and len(prompt["choices"]) == (4 if row["type"]=="MCQ" else 0)
        response, guide = coaching.material(row,ctx,student.guide(row),"steps")
        assert len(response["steps"]) == 2 and all(response["steps"])
        assert guide["choices"][guide["index"]]
        assert "printed_answer" not in response and "explanation" not in response
        assert revision.worked_solution(row)
        assert not student.verified_layout(dict(row, pixel_sha256="bad"))
    assert sum(r["diagram"] for r in pool.values()) == 105
    assert Counter(q["type"] for q in pool.values()) == {"MCQ":420,"NUMERICAL":105}
    assert mock.grade(list(pool.values()),{k:r["printed_answer"] for k,r in pool.items()})["score"] == 2100


def test_exhaustion_and_spaced_checks(c, monkeypatch):
    pool,_,labels=revision.context()
    cohort=[k for k,row in pool.items() if mock.can_practise(row,"11") and row["subject"]=="Physics"]
    call(c,"profile",dict(call(c,"profile"),level="11",subjects=["Physics"],minutes=240),"PUT")
    items=call(c,"practice",{"use_plan":True})
    assert set(cohort)=={q["record_id"] for q in items["questions"]}
    rid=next(k for k in cohort if pool[k]["type"]=="MCQ")
    wrong="1" if pool[rid]["printed_answer"]!="1" else "2"
    path="attempt/"+items["attempt_id"]
    call(c,path+"/submit",{rid:wrong})
    after=call(c,"dashboard/preview",{"minutes":25})
    assert after["reviews"]==1 and after["repeats"]==9 and "repeat" in after["reason"]
    tasks=call(c,"planner")["tasks"]
    assert [r["day"] for r in tasks]==[0,1,7]
    call(c,path+"/revision/"+rid+"/7",method="POST",status=409)
    for t in tasks:
        monkeypatch.setattr(revision,"now",lambda:t["due"]+2)
        endpoint=path+"/revision/"+rid+"/"+str(t["day"])
        token=call(c,endpoint,method="POST")
        assert call(c,endpoint,method="POST")==token
        child="attempt/"+token["attempt_id"]
        info=call(c,child)
        assert info["questions"][0]["record_id"]==rid
        assert info["guidance"]["scope"]=="repeat"
        assert call(c,child+"/submit",{rid:pool[rid]["printed_answer"]})["score"]==4
    assert call(c,"dashboard/due")["dueCount"]==0
    stats=call(c,"performance")["overall"]
    assert stats["repeats"]==3 and stats["first_wrong"]==1 and stats["first_correct"]==0
    call(c,"practice",dict(subject="Physics",ids=[rid],unseen=True),status=409)


def test_draft_conflicts_and_integer_only(c):
    pool=mock.catalog()
    rid=next(k for k,r in pool.items() if mock.can_practise(r) and r["type"]=="NUMERICAL")
    session=call(c,"practice",dict(ids=[rid]))
    path="attempt/"+session["attempt_id"]
    draft=dict(answers={rid:"1.25"},position=0,flagged=[0],visited=[0],revision=0)
    call(c,path+"/practice-draft",draft,"PUT",422)
    draft["answers"][rid]=pool[rid]["printed_answer"]
    saved=call(c,path+"/practice-draft",draft,"PUT")
    call(c,path+"/practice-draft",draft,"PUT",409)
    resumed=call(c,path)
    assert resumed["answers"]==draft["answers"] and resumed["navigation"]["flagged"]==[0]
    call(c,path+"/submit",method="POST",status=409)
    assert call(c,path+"/submit?revision="+str(saved["revision"]),method="POST")["score"]==4


def test_expiration_uses_saved_answers(c,monkeypatch):
    token=call(c,"exams",method="POST")["attempt_id"]
    path="attempt/"+token
    current=call(c,path)
    rid=current["questions"][0]["record_id"]
    key=mock.catalog()[rid]["printed_answer"]
    draft=dict(answers={rid:key},position=0,flagged=[],visited=[0],revision=0)
    call(c,"exams/"+token,draft,"PUT")
    monkeypatch.setattr(simulator,"now",lambda:current["exam"]["deadline"]+1)
    result=call(c,path)["result"]
    assert result["score"]==4 and result["maximum"]==300
    assert call(c,path+"/submit",{})==result
    assert call(c,"exams/config")["rotation"]["number"]==2


def test_mock_notebook_retries_and_notes_are_owned(c):
    token=call(c,"exams",method="POST")["attempt_id"]
    path="attempt/"+token
    rid=call(c,path)["questions"][0]["record_id"]
    bad="1" if mock.catalog()[rid]["printed_answer"]!="1" else "2"
    draft=dict(answers={rid:bad},position=0,flagged=[],visited=[0],revision=0)
    call(c,"exams/"+token,draft,"PUT")
    call(c,path+"/submit?revision=1",method="POST")
    assert call(c,"mistakes")["items"][0]["record_id"]==rid
    call(c,"mistakes/"+token+"/"+rid,dict(version=0,note="Read the units",reason="calculation"),"PUT")
    assert call(c,"mistakes")["items"][0]["note"]=="Read the units"
    assert call(c,"practice",{"ids":[rid]})["questions"][0]["record_id"]==rid
    assert c.get(API+"library/"+rid+"/image").status_code==200
    paper=call(c,"papers/"+rid)
    call(c,"papers/"+rid,dict(paper,bookmarked=True,note="Check",strokes=[[[.4,.3],[.5,.8]]]),"PUT")
    call(c,"papers/"+rid,paper,"PUT",409)
    assert call(c,"papers")["items"][0]["note"]=="Check"
    assert call(c,"library")["total"]==150
    next_rid=next(k for k,v in mock.catalog().items() if v["session_set"]=="mock-2")
    call(c,"practice",{"ids":[rid,next_rid]},status=409)
    c.cookies.clear()
    call(c,"practice",{"ids":[rid]},status=409)
    call(c,"papers/"+rid,status=404)
    assert c.get(API+"library/"+rid+"/image").status_code==404


def test_previous_public_receipt(c):
    from hashlib import sha256
    from contextlib import closing
    assert len(mock.ARCHIVE_ROWS)==90
    previous=next(iter(mock.ARCHIVE_ROWS.values())).copy()
    rid=previous["record_id"]
    for k in ("session_set","original_family"):
        previous.pop(k)
    call(c,"profile")
    owner=sha256(c.cookies.get(mock.GUEST_COOKIE).encode()).hexdigest()
    with closing(mock.attempts(owner)) as db, db:
        token=mock.insert_attempt(db,[previous],owner)
    path="attempt/"+token
    assert c.get(API+path+"/image/"+rid).status_code==200
    assert call(c,path+"/submit",{rid:previous["printed_answer"]})["score"]==4
    assert c.get(API+path+"/key/"+rid).status_code==200
    assert call(c,path+"/review")["items"][rid]["explanation"]
    assert call(c,"library?q="+rid)["total"]==0
    assert call(c,"overview")["records"]==525
    c.cookies.clear()
    assert c.get(API+"library/"+rid+"/image").status_code==404


def test_profile_preview_and_search_modes(c):
    plan=call(c,"profile/preview",dict(level="12",subjects=["Chemistry"],minutes=60))
    assert plan["parts"]==[{"topic":"Chemistry","count":21}]
    call(c,"profile/preview",dict(level="12",subjects=["Physics","Physics"],minutes=15),status=422)
    pool=mock.catalog()
    for mode in ("bm25","semantic","hybrid","exact"):
        result=call(c,"library?q=Thermodynamics&mode="+mode+"&subject=Physics&level=11")
        assert result["search_mode"]==mode and result["total"]
        assert all(mock.can_practise(pool[q["record_id"]],"11") and q["subject"]=="Physics" for q in result["items"])
    rid=next(k for k,r in pool.items() if mock.can_practise(r))
    assert call(c,"library?q="+rid+"&mode=hybrid")["items"][0]["record_id"]==rid
    assert call(c,"library?q=asdfxyzabcde&mode=semantic")["search_mode"]=="bm25"
    assert call(c,"library?q=asdfxyzabcde&mode=hybrid")["total"]==0


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES")!="1",reason="local PostgreSQL required")
def test_opt_in_conversations(c):
    from student_fixture import temporary_schema
    with temporary_schema():
        login=dict(username="Chat"+secrets.token_hex(5),password=secrets.token_hex(16))
        call(c,"account/register",login)
        topic=dict(question="Explain inertia")
        call(c,"assistant/mentor",topic)
        assert call(c,"assistant/chats")["items"]==[]
        data=call(c,"assistant/mentor",dict(topic,save_chat=True))
        thread=data["chat_id"]
        path="assistant/chats/"+thread
        assert data["version"]==1
        save=dict(topic,chat_id=thread,version=1,save_chat=True)
        assert call(c,"assistant/mentor",save)["version"]==2
        call(c,"assistant/mentor",save,status=409)
        call(c,"account/logout",method="POST")
        c.cookies.clear()
        call(c,"account/register",dict(username="Other"+secrets.token_hex(5),password=secrets.token_hex(16)))
        call(c,path,status=404)
        call(c,path+"?version=2",method="DELETE",status=404)
        call(c,"account/logout",method="POST")
        c.cookies.clear()
        call(c,"account/login",login)
        record=call(c,path)
        assert len(record["turns"])==2 and record["turns"][0]["reply"]["lesson"]["topic"]=="inertia"
        call(c,path+"?version=1",method="DELETE",status=409)
        assert call(c,path+"?version=2",method="DELETE")["deleted"]
        assert not call(c,"assistant/chats")["items"]


def test_all_practice_headings_and_reserved_ids(c):
    from app.bank525 import search_table
    from app.api.v1.endpoints import student
    ids, _, fields = search_table()
    pool = mock.catalog()
    assert set(ids) == {k for k, r in pool.items() if r["session_set"] == "practice"}
    seen = set()
    for offset in range(0, 150, 30):
        for row in call(c, f"library?limit=30&offset={offset}")["items"]:
            rid = row["record_id"]
            assert row["practice_topic"] == student.LAYOUTS[rid]["topic"] == fields[rid][1]
            assert rid not in seen
            seen.add(rid)
    assert seen == set(ids)
    for group in range(1, 6):
        reserved = next(k for k, r in pool.items() if r["session_set"] == f"mock-{group}")
        assert call(c, f"library?mode=hybrid&q={reserved}")["total"] == 0


def test_revised_practice_search(c):
    from app.api.v1.endpoints import study
    from urllib.parse import urlencode

    def find(q, **filters):
        return call(c, "library?" + urlencode(dict(q=q, mode="hybrid", **filters)))["items"]

    for text, uid in (("projectile motion", "P127"), ("limiting reagent", "C05"),
                      ("logarithms", "M102")):
        rid = "sense-original-v2-" + uid
        assert find(text)[0]["record_id"] == rid
        assert find(rid.lower())[0]["record_id"] == rid
        assert not find("sense-original-v1-" + uid)
    for phrase in ("projectile motion", "time of flight", "projectile"):
        assert find(phrase, subject="Physics", level="11")
        assert not find(phrase, subject="Mathematics")
        assert not find(phrase, level="12")
    organic = find("organic", limit=30)
    assert len({r["chapter_id"] for r in organic}) >= 5
    assert all(r["subject"] == "Chemistry" for r in organic)
    assert not find("organic", subject="Physics")
    assert not find("Brownian motion")
    assert not find("time of flight", saved_only="true")
    assert not find("projectile motion", kind="NUMERICAL")
    assert not find("limiting reagent", figures="true")
    assert not find("logarithms", chapter=16)
    assert not find("determinant", offset=100)
    assert find("class 11 Physics projectile motion")[0]["record_id"].endswith("-P127")
    assert not find("class 11 Physics projectile motion", level="12")
    assert not find("physics projectile motion", subject="Chemistry")
    assert all(r["chapter_id"] == 45 for r in find("d block"))
    assert find("chemistry thermodynamics")[0]["chapter_id"] == 38
    assert find("Ohms law")[0]["record_id"].endswith("-P50")
    for text in ("sense-original-v2-p127", "time of flight"):
        assert study.retrieve(text)["items"][0]["record_id"] == "sense-original-v2-P127"


def test_practice_relevance_regressions():
    """Internal examples protect the catalogue. Do not treat them as a blind benchmark."""
    import json

    from app.bank525 import ROOT, rank_practice
    from app.api.v1.endpoints.library_search import Index, stem
    from scripts.original_search_cases import PRACTICE, UNAVAILABLE, PROBES, CHECK, FINAL
    from scripts.evaluate_original_search import CASES

    rows = {q["rid"]: q for q in json.loads((ROOT / "manifest.json").read_bytes())["questions"]
            if q["section"] == "practice"}
    ids = tuple(sorted(rows))
    idx = Index(ids, [stem(" ".join(rows[k][f] for f in ("chapter", "topic", "stem"))) for k in ids])
    allowed = set(ids)

    def search(query):
        ranked, _ = rank_practice(idx, query, allowed, "hybrid")
        return [rows[k] for k in ranked]

    for k, row in rows.items():
        assert search(row["topic"])[0]["rid"] == k
    chapters = {q["chapter"]: q["cid"] for q in rows.values()}
    for title, expected in chapters.items():
        assert {r["cid"] for r in search(title)} == {expected}
    for query, cid in CASES.items():
        assert search(query)[0]["cid"] == cid, query
    for group in (PRACTICE, dict.fromkeys(UNAVAILABLE, ""), PROBES, CHECK, FINAL):
        for query, expected in group.items():
            found = search(query)
            if expected:
                assert found and found[0]["uid"] in expected.split(), query
            else:
                assert not found, query


def test_historical_importance_package(c, monkeypatch, tmp_path):
    from app import bank525
    from app.api.v1.endpoints import recommendations

    stats = call(c, "overview")["historical_importance"]
    assert stats["records"] == 11125 and stats["period"] == "2020–2026"
    items = stats["items"]
    assert len(items) == 54 and sum(i["records"] for i in items) == stats["records"]
    assert all(set(i) == {"chapter_id", "name", "subject", "score", "rank", "records"} for i in items)
    evidence = recommendations.chapter_evidence()
    _, chapters, _ = revision.context()
    for subject in mock.SUBJECTS:
        group = [r for r in items if r["subject"] == subject]
        assert sum(r["score"] for r in group) == pytest.approx(1)
        for row in group:
            signal = evidence[row["chapter_id"]]
            assert signal["percentile"] == pytest.approx((len(group) - row["rank"]) / (len(group) - 1))
            assert signal["rank"] == 1 + sum(x["score"] > row["score"] for x in group)
    with pytest.raises(ValueError):
        bank525.load_importance({**chapters, 10: dict(chapters[10], name="Different syllabus")})
    monkeypatch.setattr(bank525, "ROOT", tmp_path)
    (tmp_path / "importance.json").write_bytes(b"{}")
    with pytest.raises(ValueError):
        bank525.load_importance(chapters)


def test_recency_blend_is_per_year_and_subject():
    from scripts.export_original_importance import summarize

    chapters = {1: ("A", "older"), 2: ("A", "newer"), 3: ("B", "only")}
    items = {r["chapter_id"]: r for r in summarize([[900, 0, 1], [0, 10, 50]], chapters)}
    assert items[1]["score"] == pytest.approx(.375)
    assert items[2]["score"] == pytest.approx(.625)
    assert items[3]["score"] == 1
    ties = summarize([[2, 2, 10]], chapters)
    assert all(i["rank"] == 1 for i in ties)
    for invalid in ([[2, 0, 0]], [[1, -2, 10]], [[1, 1]]):
        with pytest.raises(ValueError):
            summarize(invalid, chapters)


def test_cold_plan_history_does_not_override_class_or_manual_choice(c):
    pool, _, labels = revision.context()
    call(c, "profile", dict(call(c, "profile"), level="12", subjects=["Physics"], minutes=10), "PUT")
    home = call(c, "dashboard/home")
    # Optics leads Physics. Keep a mixed diagnostic before any student-specific evidence.
    assert home["recommendedId"] is None and home["featuredIds"][0] == "30"
    assert all(any(labels[k] == int(cid) and r["subject"] == "Physics" and mock.can_practise(r, "12")
                   for k, r in pool.items()) for cid in home["featuredIds"])
    mix = call(c, "dashboard/preview", dict(minutes=10))
    assert "2020–2026" in mix["priorityNote"] and mix["reviews"] == mix["repeats"] == 0
    planned = call(c, "practice", dict(use_plan=True))
    topics = [labels[q["record_id"]] for q in planned["questions"]]
    assert topics[:2] == [30, 25] and len(set(topics)) == len(topics) == 4
    other = dict(minutes=10, chapterId="16")
    preview = call(c, "dashboard/preview", other)
    assert "rank 10 of 20" in preview["priorityNote"]
    start = call(c, "dashboard/start", dict(other, token=preview["token"], requestId=secrets.token_hex(10)))
    assert all(labels[q["record_id"]] == 16 for q in call(c, "attempt/" + start["attempt_id"])["questions"])


def test_history_breaks_ties_but_more_due_and_stronger_risk_win(c):
    from app.api.v1.endpoints import recommendations

    pool, _, labels = revision.context()
    call(c, "profile", dict(call(c, "profile"), level="11", subjects=["Physics"]), "PUT")
    def ids(chapter):
        return [k for k, q in pool.items() if labels[k] == chapter and mock.can_practise(q, "11")]

    def miss(keys):
        session = call(c, "practice", dict(ids=keys))
        answers = {k: "1" if pool[k]["printed_answer"] != "1" else "2" for k in keys}
        assert call(c, "attempt/" + session["attempt_id"] + "/submit", answers)["score"] == -len(keys)

    lower, higher = ids(22), ids(19)
    miss([lower[0], higher[0]])
    choices = call(c, "recommendations")["items"]
    assert [item["chapter_id"] for item in choices] == [19, 22]
    best = choices[0]
    assert "rank 6 of 20" in best["reason"] and best["importance"]["rank"] == 6
    assert best["priority_boost"] == pytest.approx(.03 * 14 / 19, abs=1e-6)
    scores = recommendations.ORIGINAL_INDEX[2][higher[0]]
    assert best["rid"] == max(sorted(higher[1:]), key=scores.get)
    assert call(c, "dashboard/home")["recommendedId"] == "19"
    miss([lower[1]])
    assert call(c, "dashboard/home")["recommendedId"] == "22"
    assert call(c, "recommendations")["items"][0]["chapter_id"] == 22
    attempted = call(c, "practice", dict(use_plan=True))["questions"]
    assert {q["record_id"] for q in attempted[:2]} == set(lower[:2])
    # Already reserved retries stay in the revision queue but cannot drive a new plan.
    home = call(c, "dashboard/home")
    assert home["dueCount"] == 3 and home["recommendedId"] == "19"
    choice = call(c, "recommendations")["items"][0]
    assert choice["rid"] in set(higher) - {q["record_id"] for q in attempted}
    assert call(c, "dashboard/preview", dict(minutes=15))["reviews"] == 0


def test_same_chapter_different_class_history_is_scoped(c):
    pool, _, labels = revision.context()
    rid = next(k for k, q in pool.items() if labels[k] == 41 and mock.can_practise(q, "11"))
    attempt = call(c, "practice", dict(ids=[rid]))
    wrong = "1" if pool[rid]["printed_answer"] != "1" else "2"
    call(c, "attempt/" + attempt["attempt_id"] + "/submit", {rid: wrong})
    call(c, "profile", dict(call(c, "profile"), level="12", subjects=["Chemistry"]), "PUT")
    assert not call(c, "recommendations")["items"]
    assert call(c, "dashboard/home")["recommendedId"] is None
    assert call(c, "dashboard/preview", dict(minutes=25))["reviews"] == 0
    chapter = next(x for x in call(c, "dashboard/home")["chapters"] if x["id"] == "41")
    assert chapter["recent"] == []


def test_diagnostic_matrix(c):
    """Compare chapter breadth at identical class, time and subject quotas."""
    from itertools import combinations
    from app.api.v1.endpoints import student

    pool, _, labels = revision.context()
    runs = wider = before = after = 0
    for level in ("11", "12", "dropper", "other"):
        for size in range(1, 4):
            for subjects in combinations(mock.SUBJECTS, size):
                prefs = dict(subjects=list(subjects), level=level)
                state = ({}, pool, labels, {}, Counter(), {}, {}, prefs)
                options = {s: sorted((k for k, row in pool.items() if row["subject"] == s
                                      and mock.can_practise(row, level)), reverse=True)
                           for s in subjects}
                for minutes in range(10, 61, 5):
                    selection = student.DashboardSelection(minutes=minutes)
                    preview, plan = student._dashboard_plan(None, "diagnostic", selection, state=state)
                    quota = student.plan(dict(prefs, minutes=minutes), pool)
                    assert Counter(r["subject"] for r in plan) == quota
                    assert len({r["pixel_sha256"] for r in plan}) == len(plan) == preview["count"]
                    assert preview["reviews"] == preview["repeats"] == 0
                    old_topics, topics = set(), set()
                    for s in subjects:
                        ids = [r["record_id"] for r in plan if r["subject"] == s]
                        assert set(ids) <= set(options[s])
                        available = {labels[k] for k in options[s]}
                        chosen = {labels[k] for k in ids}
                        assert len(chosen) == min(quota[s], len(available))
                        # All unreserved items shared the same paper, so the old
                        # descending (paper, record ID) order reduced to ID order.
                        old_topics.update(labels[k] for k in options[s][:quota[s]])
                        topics.update(chosen)
                    before += len(old_topics)
                    after += len(topics)
                    wider += len(topics) > len(old_topics)
                    runs += 1
    print(f"{runs} plans. Total distinct chapters per plan summed over all cases "
          f"{before} -> {after}. Broader coverage in {wider} cases.")


def test_archived_mistake_survives_upgrade_without_entering_new_sets(c):
    """Past marks and the revision queue must agree after a catalogue change."""
    from contextlib import closing
    from hashlib import sha256

    historical, _, old_labels = revision.history_context()
    rid = next(k for k in mock.ARCHIVE_ROWS if k in old_labels)
    chapter = old_labels[rid]
    previous = historical[rid].copy()
    previous.pop("session_set")
    previous.pop("original_family")
    call(c, "profile")
    owner = sha256(c.cookies.get(mock.GUEST_COOKIE).encode()).hexdigest()
    with closing(mock.attempts(owner)) as db, db:
        token = mock.insert_attempt(db, [previous], owner)
    path = "attempt/" + token
    wrong = "1" if previous["printed_answer"] != "1" else "2"
    assert call(c, path + "/submit", {rid: wrong})["score"] == -1
    assert call(c, "revision")[0]["available"]
    home = call(c, "dashboard/home")
    assert (home["dueCount"], home["dueChapters"]) == (1, 1)
    report = call(c, "performance")
    assert report["unmapped"] == 0
    assert report["chapters"][0]["id"] == chapter
    assert report["chapters"][0]["first_wrong"] == 1
    assert next(ch for ch in home["chapters"] if ch["id"] == str(chapter))["recent"] == [False]

    # An old question has no verified school year. Do not guess it for class plans.
    call(c, "profile", dict(call(c, "profile"), level="11"), "PUT")
    home = call(c, "dashboard/home")
    assert (home["dueCount"], home["dueChapters"]) == (1, 1)
    assert not any(ch["recent"] for ch in home["chapters"])
    plan = call(c, "practice", {"use_plan": True})
    pool = mock.catalog()
    assert all(pool[q["record_id"]]["session_set"] == "practice" for q in plan["questions"])
    child = call(c, path + "/revision/" + rid + "/0", method="POST")
    retry = "attempt/" + child["attempt_id"]
    next_id = call(c, retry)["questions"][0]["record_id"]
    assert next_id == rid or pool[next_id]["session_set"] == "practice"
    assert call(c, retry + "/submit", {next_id: historical[next_id]["printed_answer"]})["score"] == 4
    assert call(c, "dashboard/home")["dueCount"] == 0
    c.cookies.clear()
    call(c, path, status=404)
    call(c, "practice", {"ids": [rid]}, status=409)
    assert call(c, "dashboard/home")["dueChapters"] == 0


@pytest.mark.skipif(os.getenv("JEE_TEST_POSTGRES") != "1", reason="local PostgreSQL required")
def test_simultaneous_student_views(edition):
    """Four owners practise the same exercise and read their own results concurrently."""
    import asyncio
    import httpx
    from contextlib import AsyncExitStack
    from student_fixture import temporary_schema

    rid, row = next((k, r) for k, r in mock.catalog().items()
                    if r["type"] == "MCQ" and r["session_set"] == "practice")
    key = row["printed_answer"]
    wrong = "2" if key == "1" else "1"

    async def check():
        async with AsyncExitStack() as stack:
            clients, paths = [], []
            for i in range(4):
                client = await stack.enter_async_context(httpx.AsyncClient(
                    transport=httpx.ASGITransport(app=preview.app), base_url="https://testserver",
                    headers={"origin": "https://testserver"},
                ))
                clients.append(client)
                signup = await client.post(API + "account/register", json={
                    "username": "student" + secrets.token_hex(5), "password": secrets.token_hex(20),
                })
                assert signup.status_code == 200
                profile = (await client.get(API + "profile")).json()
                profile.update(preferred_name=f"Learner {i}")
                assert (await client.put(API + "profile", json=profile)).status_code == 200
                session = await client.post(API + "practice", json={"ids": [rid]})
                assert session.status_code == 200
                paths.append(API + "attempt/" + session.json()["attempt_id"])

            async def practise(i, client):
                answer = wrong if i % 2 else key
                graded = await client.post(paths[i] + "/submit", json={rid: answer})
                assert graded.json()["score"] == (-1 if i % 2 else 4)
                home, report, reviews, private = await asyncio.gather(
                    client.get(API + "dashboard/home"), client.get(API + "performance"),
                    client.get(API + "revision"), client.get(paths[(i + 1) % len(paths)]),
                )
                assert private.status_code == 404
                for result in (home, report, reviews, private):
                    assert "no-store" in result.headers["cache-control"]
                assert home.json()["preferredName"] == f"Learner {i}"
                assert home.json()["dueCount"] == i % 2
                assert report.json()["completed"] == 1
                assert report.json()["overall"]["first_wrong"] == i % 2
                assert bool(reviews.json()) == bool(i % 2)

            await asyncio.gather(*(practise(i, client) for i, client in enumerate(clients)))

    preview.writes.clear()
    with temporary_schema():
        edition.portal.call(check)
