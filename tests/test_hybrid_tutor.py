"""Offline contract tests. No inference process, live accounts or real cache."""

import base64
import hashlib
import io
import json
import time
from concurrent.futures import ThreadPoolExecutor

import pytest
from fastapi import FastAPI
from fastapi.testclient import TestClient
from PIL import Image

from app.api.v1.endpoints import hybrid, mock, revision, student, vision


@pytest.fixture
def pilot(monkeypatch, tmp_path):
    monkeypatch.setattr(hybrid, "DATABASE", tmp_path / "cache.sqlite3")
    monkeypatch.setattr(mock, "BANK", tmp_path)
    monkeypatch.setattr(mock, "guest_database", lambda: tmp_path / "guest.sqlite3")
    image = Image.new("RGB", (160, 60), "white")
    image.save(tmp_path / "q.png")
    raw = (tmp_path / "q.png").read_bytes()
    key = b"private-key-image"
    (tmp_path / "key.png").write_bytes(key)
    row = {
        "record_id": "pilot",
        "type": "NUMERICAL",
        "printed_answer": "58",
        "subject": "Physics",
        "paper": "example.pdf",
        "paper_sha256": "abc",
        "question_number": 42,
        "pixel_sha256": hashlib.sha256(image.tobytes()).hexdigest(),
        "image": "q.png",
        "key_image": "key.png",
        "question_pixels": [0, 0, 160, 60],
    }
    monkeypatch.setattr(mock, "catalog", lambda: {"pilot": row})
    monkeypatch.setattr(
        mock, "reviewed_chapters", lambda p: ({18: {"name": "Work"}}, {"pilot": 18})
    )
    monkeypatch.setitem(
        student.LAYOUTS,
        "pilot",
        {"paper": "abc", "image": row["pixel_sha256"], "key": hashlib.sha256(key).hexdigest()},
    )
    calls = []

    def answer(raw, kind, second, **kwargs):
        calls.append((raw, kind, second))
        return sample("58.0" if second else "58")

    monkeypatch.setattr(vision, "device_budget", dict)
    monkeypatch.setattr(vision, "solve", answer)
    monkeypatch.setattr(vision, "model_digest", lambda: "local-test")
    app = FastAPI()
    app.include_router(mock.router)
    with TestClient(app) as a, TestClient(app) as b:
        token = a.post("/library/pilot/practice").json()["attempt_id"]
        yield a, b, "/attempt/" + token, row, calls, raw


def sample(value="58"):
    return vision.Draft(
        readable=True,
        problem="work over a path",
        steps=["Integrate the force over displacement.", "The difference is 60 minus 2."],
        answer=value,
    )


def job():
    with hybrid.store() as db:
        return db.execute("SELECT * FROM jobs ORDER BY rowid DESC LIMIT 1").fetchone()


def wait(row):
    for _ in range(100):
        state = hybrid.read(row)["state"]
        if state != "running":
            return state
        time.sleep(0.03)
    raise AssertionError("worker did not finish")


def test_blind_generation_review_reuse_and_revocation(pilot, monkeypatch):
    a, b, path, row, calls, raw = pilot
    url = path + "/tutor/pilot"
    assert a.post(url + "/generate").status_code == 409
    assert b.post(url + "/generate").status_code == 404
    assert not calls
    a.post(path + "/submit", json={"pilot": "10"}).raise_for_status()
    assert a.get(url + "?stage=solution").json()["generation_state"] == "missing"
    assert not calls
    assert a.post(url + "/generate").json()["state"] == "running"
    assert wait(row) == "pending_review"
    assert calls == [(raw, "NUMERICAL", False), (raw, "NUMERICAL", True)]
    for res in (
        a.get(url + "?stage=solution"),
        a.post(url + "/generate"),
        a.post(url + "/ask", json={"question": "solution"}),
    ):
        assert "Integrate" not in res.text and "drafts" not in res.text
    assert len(calls) == 2
    ticket = hybrid.ticket(job())
    with pytest.raises(ValueError):
        hybrid.decide(row, "stale", "operator", True)
    hybrid.decide(row, ticket, "operator", True)
    res = a.get(url + "?stage=solution").json()
    assert res["evidence"] == "reviewed_local_vision"
    assert "Integrate" in res["explanation"]
    step = a.post(url + "/ask", json={"question": "Explain step 2"}).json()
    assert step["step"] == "The difference is 60 minus 2." and step["total"] == 2
    assert a.get(url).json()["worked"] and "Integrate" not in a.get(url).text
    assert "Integrate" in a.get(path + "/review").json()["items"]["pilot"]["explanation"]
    other = "/attempt/" + b.post("/library/pilot/practice").json()["attempt_id"]
    assert b.get(other + "/tutor/pilot?stage=solution").status_code == 409
    b.post(other + "/submit").raise_for_status()
    assert b.post(other + "/tutor/pilot/generate").json()["state"] == "approved"
    assert len(calls) == 2
    for k, v in (
        ("printed_answer", "57"),
        ("pixel_sha256", "changed"),
        ("paper_sha256", "different"),
    ):
        assert hybrid.read({**row, k: v})["state"] == "missing"
    with pytest.raises(ValueError):
        hybrid.decide(row, ticket, "operator", False)
    hybrid.decide(row, hybrid.ticket(job()), "operator", False)
    assert hybrid.read(row) == {"state": "held"}
    assert a.post(url + "/generate").json() == {"state": "held"}


@pytest.mark.parametrize(
    ("values", "reason"),
    [
        (("58", "57"), "model_disagreement"),
        (("57", "57"), "key_disagreement"),
        (("58 joules", "58 joules"), "model_disagreement"),
    ],
)
def test_hold(pilot, monkeypatch, values, reason):
    _a, _b, _path, row, _, _ = pilot
    monkeypatch.setattr(
        vision, "solve", lambda raw, kind, second, **kwargs: sample(values[int(second)])
    )
    hybrid.start(row)
    assert wait(row) == "held"
    assert job()["reason"] == reason
    with pytest.raises(ValueError):
        hybrid.decide(row, hybrid.ticket(job()), "operator", True)


def test_protected_and_exam(pilot, monkeypatch):
    a, _b, path, row, calls, _ = pilot
    a.post(path + "/submit").raise_for_status()
    url = path + "/tutor/pilot/generate"
    with monkeypatch.context() as patch:
        patch.setitem(revision.SOLUTION_CHECKS, "pilot", {"status": "hold"})
        assert a.post(url).json()["state"] == "protected"
    with monkeypatch.context() as patch:
        patch.setitem(
            revision.PACK,
            "pilot",
            {
                "solution": "Existing",
                "answer": "58",
                "pixel_sha256": row["pixel_sha256"],
                "paper_sha256": row["paper_sha256"],
            },
        )
        assert a.post(url).json()["explanation"] == "Existing"
    with mock.attempts() as db:
        db.execute(
            "INSERT INTO timed_exam(id,blueprint,seed,started,deadline) VALUES(?,?,?,?,?)",
            (path.split("/")[-1], "test", "a", int(time.time()), int(time.time()) + 300),
        )
    assert a.post(url).status_code == 409
    assert not calls


def test_lock_and_recovery(pilot, monkeypatch):
    row = pilot[3]
    with ThreadPoolExecutor(6) as workers:
        claims = list(workers.map(hybrid.claim_job, [row] * 6))
    assert sum(bool(c) for c in claims) == 1
    assert hybrid.start({**row, "record_id": "other"})["state"] == "busy"
    with hybrid.store() as db:
        db.execute("UPDATE jobs SET updated=0")
    assert hybrid.read(row)["state"] == "retry"

    def unavailable():
        raise vision.Unavailable()

    monkeypatch.setattr(vision, "model_digest", unavailable)
    hybrid.start(row)
    assert wait(row) == "unavailable"
    assert hybrid.start(row)["state"] == "unavailable"


def test_blind_payload(monkeypatch):
    buf = io.BytesIO()
    Image.new("RGB", (250, 50)).save(buf, format="PNG")

    def request(route, body, timeout):
        assert route == "/api/chat" and body["model"] == "qwen3-vl:4b"
        (msg,) = body["messages"]
        assert set(msg) == {"images", "content", "role"}
        assert "printed_answer" not in msg["content"] and "58" not in msg["content"]
        assert Image.open(io.BytesIO(base64.b64decode(msg["images"][0]))).format == "PNG"
        return {
            "done": True,
            "done_reason": "stop",
            "message": {"content": sample().model_dump_json()},
        }

    monkeypatch.setattr(vision, "request", request)
    assert vision.solve(buf.getvalue(), "NUMERICAL").answer == "58"
    for text in ["{}", "invalid", json.dumps({**sample().model_dump(), "unexpected": True})]:
        monkeypatch.setattr(
            vision,
            "request",
            lambda *args, text=text, **kwargs: {
                "done": True,
                "done_reason": "stop",
                "message": {"content": text},
            },
        )
        with pytest.raises(vision.BadDraft):
            vision.solve(buf.getvalue(), "MCQ")


def test_exact_grading():
    assert hybrid.equivalent("NUMERICAL", "-2.00", "-2")
    assert not hybrid.equivalent("NUMERICAL", "0.99999999999999999999", "1")
    assert not hybrid.equivalent("NUMERICAL", "NaN", "NaN")
    assert hybrid.equivalent("MCQ", "3", "3")
    assert not hybrid.equivalent("MCQ", "3.0", "3")
    assert not hybrid.equivalent("MCQ", "5", "5")


def test_wrong_intermediate_step_is_held(pilot):
    from app.api.v1.endpoints.arithmetic import inspect_steps, value

    bad = sample()
    bad.steps = ["2x + 7(-2) = -2 → 2x = 14 → x=+6"]
    assert hybrid.assess(pilot[3], [sample(), bad]) == "arithmetic_conflict"
    assert inspect_steps(["2.1+0.2=2.3", "8-4-10=2"])["conflicting_steps"] == [2]
    assert inspect_steps(["60-2=58"]) == {"comparisons": 1, "conflicting_steps": []}
    for text in ("1/0", "3**10000000", "open('x')", "1e10", "3//4"):
        assert value(text) is None


def test_alternative_reviewed_draft_and_cache_integrity(pilot, monkeypatch):
    a, _, path, row, _, _ = pilot

    def choose(raw, kind, second, **kwargs):
        d = sample()
        if second:
            d.steps = ["Evaluate the primitive between the two limits.", "60-2=58"]
        return d

    monkeypatch.setattr(vision, "solve", choose)
    a.post(path + "/submit").raise_for_status()
    hybrid.start(row)
    assert wait(row) == "pending_review"
    hybrid.decide(row, hybrid.ticket(job()), "reviewer", True, 2)
    assert "primitive" in hybrid.read(row)["explanation"]
    assert hybrid.reviewed_ids({"pilot": row}) == {"pilot"}
    with hybrid.store() as db:
        db.execute("UPDATE jobs SET approved='tampered'")
    assert hybrid.read(row) == {"state": "held"}
    assert not hybrid.reviewed_ids({"pilot": row})


def test_key_change_and_unreadable_image(pilot, monkeypatch):
    a, _, path, row, calls, _ = pilot
    a.post(path + "/submit").raise_for_status()
    (mock.BANK / "key.png").write_bytes(b"tampered")
    assert a.post(path + "/tutor/pilot/generate").json()["state"] == "held"
    assert not calls
    draft = sample()
    draft.readable = False
    assert hybrid.assess(row, [draft]) == "unclear_image"


def test_windows_budget(monkeypatch):
    monkeypatch.setattr(vision, "memory_available", lambda: 4 * 1024**3)
    with pytest.raises(vision.InsufficientMemory):
        vision.device_budget()
    monkeypatch.setattr(vision, "memory_available", lambda: 7 * 1024**3)
    assert vision.device_budget() == {"num_gpu": 0}
    monkeypatch.setattr(vision, "memory_available", lambda: 12 * 1024**3)
    assert vision.device_budget() == {}


def test_low_memory_never_launches(pilot, monkeypatch):
    row = pilot[3]

    def stop():
        raise vision.InsufficientMemory()

    monkeypatch.setattr(vision, "device_budget", stop)
    hybrid.start(row)
    assert wait(row) == "unavailable"
    assert hybrid.read(row)["reason"] == "low_memory"
    assert not pilot[4]
