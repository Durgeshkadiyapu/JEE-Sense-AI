"""Page contracts for guests, accounts and real approved images."""

import os
import secrets
from contextlib import nullcontext

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from student_fixture import temporary_schema
from test_simulator import bank

from app.api.v1.endpoints import accounts, mock, revision, student
from app.db import student_store as store

postgres = pytest.mark.skipif(
    os.getenv("JEE_TEST_POSTGRES") != "1", reason="requires isolated PostgreSQL schema"
)


def ok(response):
    response.raise_for_status()
    return response.json()


@pytest.fixture
def local(tmp_path, monkeypatch):
    monkeypatch.setattr(mock, "guest_database", lambda: tmp_path / "guest.sqlite3")
    app = FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as a, TestClient(app) as b:
        yield a, b


@pytest.fixture
def clients(local, monkeypatch, tmp_path):
    monkeypatch.setattr(mock, "BANK", tmp_path)
    pool = bank()
    chapters = {
        j: {"id": j, "name": s, "subject": s, "count": 0} for j, s in enumerate(mock.SUBJECTS, 1)
    }
    labels = {}
    for j, r in enumerate(pool.values()):
        r.update(paper="JEEMAIN_2025_01_29_S1.pdf", paper_sha256="p", question_number=j + 1)
        cid = mock.SUBJECTS.index(r["subject"]) + 1
        labels[r["record_id"]] = cid
        chapters[cid]["count"] += 1
    monkeypatch.setattr(mock, "catalog", lambda: pool)
    monkeypatch.setattr(mock, "reviewed_chapters", lambda p: (chapters, labels))
    monkeypatch.setattr(mock, "checked_image", lambda r: b"image")
    monkeypatch.setattr(revision, "context", lambda: (pool, chapters, labels))
    return local


@pytest.mark.parametrize("signed", [False, pytest.param(True, marks=postgres)])
def test_journey(clients, signed):
    a, b = clients
    with temporary_schema() if signed else nullcontext():
        if signed:
            ok(
                a.post(
                    "/account/register",
                    json={"email": "Student@example.org", "password": secrets.token_hex(16)},
                )
            )
        assert ok(a.get("/overview"))["records"] == 93
        assert ok(a.get("/profile"))["version"] == 0
        profile = {
            "version": 0,
            "subjects": ["Physics", "Chemistry"],
            "minutes": 15,
            "theme": "dark",
            "onboarded": True,
        }
        assert ok(a.put("/profile", json=profile))["version"] == 1
        assert a.put("/profile", json=profile).status_code == 409
        assert a.put("/profile", json=dict(profile, subjects=["Physics"] * 2)).status_code == 422
        assert ok(b.get("/profile"))["version"] == 0
        assert ok(a.get("/dashboard"))["plan"] == {"Physics": 3, "Chemistry": 3}
        plan = ok(a.post("/practice", json={"use_plan": True}))
        assert plan["breakdown"] == {"Physics": 3, "Chemistry": 3}
        assert "printed_answer" not in str(plan)
        assert a.post("/practice", json={"guided": True}).status_code == 409
        made = ok(
            a.post(
                "/practice",
                json={"chapter": 2, "kind": "MCQ", "count": 3, "year": 2025, "unseen": True},
            )
        )
        assert all(q["subject"] == "Physics" for q in made["questions"])
        token = made["attempt_id"]
        path = "/attempt/" + token
        rid, other, _ = [q["record_id"] for q in made["questions"]]
        paper = "/papers/" + rid
        ink = {"version": 0, "bookmarked": True, "note": "units", "strokes": [[[0, 1], [0.1, 0.7]]]}
        assert ok(a.put(paper, json=ink))["version"] == 1
        assert a.put(paper, json=ink).status_code == 409
        assert a.put(paper, json=dict(ink, strokes=[[[1, 2]]])).status_code == 422
        assert ok(a.get(paper))["strokes"] == ink["strokes"]
        assert ok(b.get(paper))["note"] == ""
        assert ok(a.get("/papers"))["total"] == 1
        tutor = path + "/tutor/" + rid
        assert not ok(a.get(tutor))["guided"]
        assert a.get(tutor + "?stage=solution").status_code == 409
        assert a.get(path + "/results").status_code == 409
        assert b.get(tutor).status_code == 404
        ok(a.post(path + "/submit", json={rid: "1", other: "2"}))
        assert ok(a.get(tutor + "?stage=solution"))["explanation"] is None
        result = ok(a.get(path + "/results"))
        assert result["overall"] == {
            "score": 3,
            "maximum": 12,
            "wrong": 1,
            "correct": 1,
            "skipped": 1,
            "accuracy": 50,
        }
        assert result["subjects"]["Physics"]["score"] == 3
        assert b.get(path + "/results").status_code == 404
        edit = "/mistakes/" + token + "/" + rid
        entry = {"version": 0, "note": "forgot units", "reason": "reading"}
        assert ok(a.put(edit, json=entry))["version"] == 1
        assert a.put(edit, json=dict(entry, reason="other")).status_code == 409
        assert b.put(edit, json=entry).status_code == 404
        assert a.put("/mistakes/" + token + "/" + other, json=entry).status_code == 404
        assert ok(b.get("/mistakes"))["total"] == 0
        assert (
            ok(a.get("/mistakes?reason=reading&resolved=false"))["items"][0]["note"]
            == "forgot units"
        )
        assert len(ok(a.get("/planner"))["tasks"]) == 3
        assert ok(a.get("/dashboard"))["due"] == 1
        child = ok(a.post(path + "/revision/" + rid + "/0"))["attempt_id"]
        assert ok(a.get("/history?mode=revision"))["items"][0]["attempt_id"] == child
        assert ok(a.get("/history?status=completed"))["total"] == 1
        assert ok(a.get("/history?mode=practice&status=pending"))["total"] == 1
        assert ok(a.get("/exams/config"))["questions"] == 75
        exam = ok(a.post("/exams"))["attempt_id"]
        assert a.get(tutor).status_code == 409
        assert a.get(paper).status_code == 409
        assert a.get("/mistakes").status_code == 409
        assert a.post("/practice", json={}).status_code == 409
        ok(a.post("/attempt/" + exam + "/submit"))
        assert ok(a.get("/attempt/" + exam + "/results"))["overall"]["skipped"] == 75
        assert ok(a.get("/history?mode=exam"))["items"][0]["score"] == 0


@postgres
def test_migration_auth_and_import(clients):
    a, b = clients
    with temporary_schema():
        with store.connect() as db:
            db.execute("DROP TABLE student_data")
            assert store.migrate(db)
            assert not store.migrate(db)
        rid = "Physics-MCQ-1"
        ok(a.put("/profile", json={"display_name": "Learner", "version": 0}))
        ok(a.put("/papers/" + rid, json={"bookmarked": True, "version": 0}))
        pw = secrets.token_hex(16)
        email = "Student@example.org"
        login = {"email": email, "password": pw}
        assert a.post("/account/register", json=dict(login, email="bad")).status_code == 422
        assert ok(a.post("/account/register", json=login))["username"] == email.lower()
        assert ok(a.get("/account/me"))["documents"] == 2
        assert ok(a.post("/account/import"))["documents_seen"] == 2
        assert ok(a.get("/profile"))["display_name"] == "Learner"
        assert ok(a.get("/papers"))["total"] == 1
        ok(b.post("/account/login", json=login))
        code = ok(a.post("/account/recovery-code", json={"current_password": pw}))["code"]
        fresh = secrets.token_hex(16)
        reset = {"email": email, "code": code, "new_password": fresh}
        ok(a.post("/account/reset-password", json=reset))
        assert b.get("/profile").status_code == 401
        assert a.post("/account/reset-password", json=reset).status_code == 401
        assert a.post("/account/login", json=login).status_code == 401
        ok(a.post("/account/login", json={"email": email, "password": fresh}))
        ok(a.put("/account/password", json={"current_password": fresh, "new_password": pw}))
        ok(a.post("/account/login", json=login))


@pytest.mark.skipif(os.getenv("JEE_TEST_BANK") != "1", reason="requires approved local bank")
def test_real_bank(local):
    a, b = local
    info = ok(a.get("/overview"))
    assert info["guided"] == len(student.GUIDES) >= 37 and info["records"] >= 5001
    assert info["worked"] >= 140
    assert info["option_targets"] > 3500 and info["key_images"] > 4900
    for row in mock.catalog().values():
        shape = student.geometry(row)
        w, h = shape["size"]
        if shape["options"]:
            assert len(shape["options"]) == 4 and row["type"] == "MCQ"
            for x, y, dx, dy in shape["options"]:
                assert 0 <= x < x + dx <= w and 0 <= y < y + dy <= h
    ids = list(student.GUIDES)
    made = ok(a.post("/practice", json={"ids": ids}))
    path = "/attempt/" + made["attempt_id"]
    answers = {}
    for rid, g in student.GUIDES.items():
        url = path + "/tutor/" + rid
        assert a.get(path + "/key/" + rid).status_code == 409
        hint = ok(a.get(url))
        assert hint["guided"] and "printed_answer" not in hint
        assert ok(a.get(url + "?stage=steps"))["steps"]
        assert ok(a.post(url + "/checkpoint", json={"choice": g["index"]}))["correct"]
        assert not ok(a.post(url + "/checkpoint", json={"choice": 1 - g["index"]}))["correct"]
        w, h = hint["size"]
        for x, y, width, height in [hint["region"], *hint["options"]]:
            assert 0 <= x < x + width <= w and 0 <= y < y + height <= h
        answers[rid] = g["printed_answer"]
    assert ok(a.post(path + "/submit", json=answers))["score"] == len(ids) * 4
    for rid in ids:
        assert ok(a.get(path + "/tutor/" + rid + "?stage=solution"))["explanation"]
        assert a.get(path + "/key/" + rid).headers["content-type"] == "image/png"
        assert b.get(path + "/key/" + rid).status_code == 404
    assert ok(a.get("/dashboard"))["performance"]["completed"] == 1
    assert ok(a.get("/library?mode=hybrid&q=capacitor"))["total"] > 0
    assert ok(a.post("/assistant", json={"question": "show physics questions"}))["items"]
    assert ok(a.get("/recommendations"))["status"] != "unavailable"
    exam = ok(a.post("/exams"))["attempt_id"]
    assert len(ok(a.get("/attempt/" + exam))["questions"]) == 75
    assert ok(a.post("/attempt/" + exam + "/submit"))["maximum"] == 300


def test_production_router_and_origin(local):
    from app.main import app

    # No app lifespan here. The watchdog should never touch real attempt data in tests.
    client = TestClient(app)
    prefix = "/api/v1/mock/"
    schema = client.get("/openapi.json").json()["paths"]
    for route in (
        "overview",
        "account/register",
        "profile",
        "dashboard",
        "library",
        "practice",
        "assistant",
        "exams",
        "attempt/{token}/results",
        "mistakes",
        "planner",
        "papers",
        "history",
    ):
        assert prefix + route in schema
    denied = client.put(
        prefix + "profile", json={"version": 0}, headers={"Origin": "https://other.example"}
    )
    assert denied.status_code == 403
    r = client.get(prefix + "profile")
    assert "no-store" in r.headers["Cache-Control"]
    assert ok(r)["version"] == 0
    client.close()


def test_guest_concurrent_edits(clients):
    from concurrent.futures import ThreadPoolExecutor

    a, b = clients
    ok(a.get("/profile"))
    b.cookies.set(mock.GUEST_COOKIE, a.cookies[mock.GUEST_COOKIE])

    def edit(client):
        return client.put("/profile", json={"version": 0, "minutes": 30}).status_code

    with ThreadPoolExecutor(max_workers=2) as executor:
        assert sorted(executor.map(edit, [a, b])) == [200, 409]


def test_hold_stale_content(clients, monkeypatch):
    a, _ = clients
    rid = "Physics-MCQ-1"
    row = mock.catalog()[rid]
    ok(a.put("/papers/" + rid, json={"version": 0, "note": "annotation"}))
    token = ok(a.post("/practice", json={"ids": [rid]}))["attempt_id"]
    url = "/attempt/" + token + "/tutor/" + rid
    assert ok(a.get(url))["scope"] == "chapter"
    monkeypatch.setitem(row, "pixel_sha256", "changed")
    assert a.get(url).status_code == 404
    assert a.get("/papers/" + rid).status_code == 409
    assert ok(a.get("/papers?bookmarked=false"))["items"] == []
    assert student.geometry(row)["options"] == []


def test_paper_key_integrity(clients, monkeypatch, tmp_path):
    a, _ = clients
    rid = "Physics-MCQ-1"
    row = mock.catalog()[rid]
    monkeypatch.setattr(mock, "BANK", tmp_path)
    monkeypatch.setitem(row, "key_image", "key.png")
    monkeypatch.setitem(student.LAYOUTS, rid, {"paper": "p", "image": rid, "key": "wrong"})
    token = ok(a.post("/practice", json={"ids": [rid]}))["attempt_id"]
    path = "/attempt/" + token
    ok(a.post(path + "/submit", json={rid: "2"}))
    assert a.get(path + "/key/" + rid).status_code == 404
    (tmp_path / "key.png").write_bytes(b"changed")
    assert a.get(path + "/key/" + rid).status_code == 409


def test_navigation_revision_and_isolation(clients):
    a, b = clients
    ok(a.get("/profile"))
    record = ok(a.post("/practice", json={"count": 2, "kind": "MCQ"}))
    token = record["attempt_id"]
    first = record["questions"][0]["record_id"]
    path = f"/attempt/{token}"
    url = path + "/practice-draft"
    draft = dict(revision=0, position=1, visited=[0, 1], flagged=[0], answers={first: "1"})
    assert b.put(url, json=draft).status_code == 404
    assert a.put(url, json=dict(draft, flagged=[4])).status_code == 422
    assert ok(a.put(url, json=draft))["revision"] == 1
    assert a.put(url, json=draft).status_code == 409
    restored = ok(a.get(path))
    assert restored["navigation"] == dict(position=1, visited=[0, 1], flagged=[0])
    assert restored["answers"] == draft["answers"]
    result = ok(a.post(path + "/submit?revision=1"))
    assert result["questions"][0]["flagged"]
    assert a.put(url, json=dict(draft, revision=2)).status_code == 409


@pytest.mark.parametrize("signed", [False, pytest.param(True, marks=postgres)])
def test_dashboard_v21(clients, signed, monkeypatch):
    from app.api.v1.endpoints import recommendations
    a, b = clients
    with temporary_schema() if signed else nullcontext():
        if signed:
            ok(a.post("/account/register", json={"username": "dashboard_test", "password": secrets.token_hex(18)}))
        ok(a.get("/profile"))
        ok(b.get("/profile"))
        ok(a.put("/profile", json=dict(version=0, minutes=25, display_name="Test Student")))
        fresh = ok(a.get("/dashboard/home"))
        assert not fresh["returning"] and fresh["minutes"] == 25
        assert fresh["dueCount"] == 0 and len(fresh["featuredIds"]) == 3
        assert not fresh["recommendedId"] and not fresh["resume"]
        first = ok(a.post("/practice", json={"count": 6, "subject": "Physics", "kind": "MCQ"}))
        path = "/attempt/" + first["attempt_id"]
        assert ok(a.get("/dashboard/home"))["resume"]["id"] == first["attempt_id"]
        ids = [q["record_id"] for q in first["questions"]]
        ok(a.post(path + "/submit", json=dict(zip(ids, ["2","1","2","1","1","2"]))))
        pick = next(k for k in mock.catalog() if k.startswith("Physics-MCQ") and k not in ids)
        monkeypatch.setattr(recommendations, "report", lambda *args: {"items":[{"rid":pick}]})
        home = ok(a.get("/dashboard/home"))
        cid = home["recommendedId"]
        assert home["name"] == "Test Student" and home["returning"]
        assert home["chapters"][0]["recent"] == [True,False,False,True,False]
        assert home["dueCount"] == 3 and home["dueChapters"] == 1
        assert not home["resume"] and home["featuredIds"][0] == cid
        selection = dict(chapterId=cid, minutes=25)
        preview = ok(a.post("/dashboard/preview", json=selection))
        assert preview["count"] == 10 and preview["reviews"] == 3
        assert "printed_answer" not in str(preview) + str(home)
        assert a.post("/dashboard/preview", json=dict(selection, minutes=11)).status_code == 422
        assert ok(a.get("/history"))["total"] == 1
        launch = dict(**selection, token=preview["token"], requestId=secrets.token_hex(16))
        assert b.post("/dashboard/start", json=launch).status_code == 409
        receipt = ok(a.post("/dashboard/start", json=launch))
        assert ok(a.post("/dashboard/start", json=launch)) == receipt
        assert a.post("/dashboard/start", json=dict(launch, token="a"*64)).status_code == 409
        rows = ok(a.get("/attempt/"+receipt["attempt_id"]))["questions"]
        assert len(rows) == 10 and {q["record_id"] for q in rows[:3]} == {ids[1], ids[3], ids[4]}
        assert rows[3]["record_id"] == pick
        assert ok(a.get("/history"))["total"] == 2
        assert ok(b.get("/history"))["total"] == 0


def test_dashboard_mock_status(clients, monkeypatch):
    from app.api.v1.endpoints import simulator
    a, _ = clients
    ok(a.get("/profile"))
    exam = ok(a.post("/exams"))["attempt_id"]
    data = ok(a.get("/dashboard/home"))
    assert data["mock"]["status"] == "In progress"
    assert data["resume"]["id"] == exam and data["mock"]["id"] == exam
    assert a.post("/dashboard/preview", json={"minutes": 25}).status_code == 409
    end = ok(a.get("/attempt/" + exam))["exam"]["deadline"]
    monkeypatch.setattr(simulator, "now", lambda: end + 1)
    expired = ok(a.get("/dashboard/home"))
    assert expired["mock"]["status"] == "Expired" and not expired["resume"]
    assert ok(a.get("/attempt/" + exam))["result"]["exam"]["expired"]
    final = ok(a.get("/dashboard/home"))
    assert final["mock"]["status"] == "Completed" and not final["resume"]
    assert all(not c["recent"] for c in final["chapters"])


def test_dashboard_subjects_and_due_badge(clients, monkeypatch):
    from app.api.v1.endpoints import recommendations
    a, b = clients
    ok(a.get("/profile"))
    ok(a.put("/profile", json=dict(version=0, subjects=["Chemistry"])))
    session = ok(a.post("/practice", json={"count": 1, "subject": "Physics", "kind": "MCQ"}))
    rid = session["questions"][0]["record_id"]
    ok(a.post("/attempt/" + session["attempt_id"] + "/submit", json={rid: "1"}))
    home = ok(a.get("/dashboard/home"))
    assert home["dueCount"] == 1 and home["recommendedId"] is None
    assert ok(b.get("/dashboard/due")) == {"dueCount": 0}
    monkeypatch.setattr(recommendations, "report", lambda *a: pytest.fail("heavy sidebar query"))
    assert ok(a.get("/dashboard/due")) == {"dueCount": 1}
    child = ok(a.post(f"/attempt/{session['attempt_id']}/revision/{rid}/0"))["attempt_id"]
    assert ok(a.get("/dashboard/due"))["dueCount"] == 1
    fresh_id = ok(a.get(f"/attempt/{child}"))["questions"][0]["record_id"]
    assert fresh_id != rid
    ok(a.post(f"/attempt/{child}/submit", json={fresh_id: "2"}))
    assert ok(a.get("/dashboard/due"))["dueCount"] == 0
    assert len(ok(a.get("/planner"))["tasks"]) == 3


def test_dashboard_weak_topic_without_vectors(clients, monkeypatch):
    from app.api.v1.endpoints import recommendations
    a, _ = clients
    ok(a.get("/profile"))
    monkeypatch.setattr(recommendations, "resources", lambda: None)
    monkeypatch.setattr(revision, "queue", lambda *args, **kwargs: [])
    session = ok(a.post("/practice", json={"count": 1, "subject": "Physics", "kind": "MCQ"}))
    rid = session["questions"][0]["record_id"]
    ok(a.post("/attempt/" + session["attempt_id"] + "/submit", json={rid: "1"}))
    home = ok(a.get("/dashboard/home"))
    assert home["recommendedId"] == home["featuredIds"][0]
    assert home["chapters"][0]["subject"] == "Physics"
    for row in mock.catalog().values():
        if row["subject"] == "Physics":
            row["pixel_sha256"] = mock.catalog()[rid]["pixel_sha256"]
    assert ok(a.get("/dashboard/home"))["recommendedId"] is None


def test_dashboard_at_bank_scale(clients, monkeypatch):
    """Synthetic catalogue size, including the vector path absent on Render."""
    import numpy as np
    from app.api.v1.endpoints import recommendations

    a, _ = clients
    pool, chapters, labels = mock.study_context()
    template = dict(pool["Physics-MCQ-0"])
    pool.clear()
    chapters.clear()
    labels.clear()
    for cid in range(1, 55):
        chapters[cid] = dict(subject=mock.SUBJECTS[(cid - 1) % 3], name=f"Chapter {cid}", count=0)
    for i in range(5005):
        key, cid = f"item-{i:04d}", 1 + i % 54
        labels[key] = cid
        chapters[cid]["count"] += 1
        pool[key] = dict(template, record_id=key, pixel_sha256=key, subject=chapters[cid]["subject"])
    records = {k: [k, k, cid] for k, cid in labels.items()}
    pos = {k: i for i, k in enumerate(pool)}
    vectors = np.zeros((5005, 384), dtype=np.float32)
    vectors[0, 0] = vectors[108, 0] = 1
    monkeypatch.setattr(recommendations, "resources", lambda: (records, pos, vectors))
    ok(a.get("/profile"))
    token = ok(a.post("/library/item-0000/practice"))["attempt_id"]
    ok(a.post(f"/attempt/{token}/submit", json={"item-0000": "1"}))
    home = ok(a.get("/dashboard/home"))
    assert len(home["chapters"]) == 54 and home["recommendedId"] == "1"
    assert ok(a.get("/recommendations"))["items"][0]["rid"] == "item-0108"
    selection = dict(chapterId="1", minutes=25)
    preview = ok(a.post("/dashboard/preview", json=selection))
    launch = dict(**selection, token=preview["token"], requestId=secrets.token_hex(16))
    started = ok(a.post("/dashboard/start", json=launch))
    assert ok(a.post("/dashboard/start", json=launch)) == started
    attempt = ok(a.get("/attempt/" + started["attempt_id"]))
    ids = [q["record_id"] for q in attempt["questions"]]
    assert len(set(ids)) == 10 and ids[:2] == ["item-0000", "item-0108"]
