"""Whole-bank tutor contract checks, offline and without modifying student history."""

import hashlib
import json
import os
from pathlib import Path

import pytest
from test_student_pages import local, ok  # noqa: F401

from app.api.v1.endpoints import coaching, mock, revision, student

pytestmark = pytest.mark.skipif(os.getenv("JEE_TEST_BANK") != "1", reason="requires bank")


def test_all_crops():
    pool, chapters, labels = ctx = mock.study_context()
    regular, active = mock.reviewed_chapters(pool)
    assert set(labels) == set(pool)
    assert len(regular) == 54 and len(active) == 4691
    assert set(chapters) == set(coaching.CONCEPTS)
    assert sum(t["count"] for t in chapters.values()) == len(pool)
    assert all(labels[k] == c for k, c in active.items())
    assert not any(k in active for k in pool if labels[k] >= 101)
    checked = 0
    for rid, r in pool.items():
        assert chapters[labels[rid]]["subject"] == r["subject"]
        mock.checked_image(r)
        assert (
            hashlib.sha256((mock.BANK / r["key_image"]).read_bytes()).hexdigest()
            == student.verified_layout(r)["key"]
        )
        g = student.guide(r)
        hint, guide = coaching.material(r, ctx, g, "hint")
        steps, _ = coaching.material(r, ctx, g, "steps")
        assert hint["scope"] == ("question" if g else "chapter")
        assert not {
            "index",
            "reason",
            "printed_answer",
            "solution",
            "steps",
            "follow_up",
        }.intersection(hint)
        assert guide["index"] in (0, 1)
        assert len(set(hint["choices"])) == 2 and guide["reason"]
        assert len(steps["steps"]) >= 2 and all(steps["steps"])
        if "cue" in hint:
            cue = hint["cue"]
            width, height = student.geometry(r)["size"]
            x, y, w, h = cue["region"]
            assert 0 <= x < x + w <= width and 0 <= y < y + h <= height
            assert cue["text"] and cue["action"]
            assert not coaching.cue_for({**r, "pixel_sha256": "changed"})
        solution = revision.worked_solution(r)
        if g:
            assert solution
        checked += bool(solution)
    assert checked >= 140


def test_chapter_decisions():
    audit = json.loads(
        Path(student.__file__).with_name("chapter_review_327.json").read_text("utf8")
    )
    index = {
        r["record_id"]: r
        for r in map(json.loads, (mock.BANK / "chapter_index.jsonl").read_text("utf8").splitlines())
    }
    assert len(audit) == len({d["original"]["record_id"] for d in audit}) == 327
    for item in audit:
        old, new = item["original"], item["decision"]
        assert old["status"] in ("unresolved", "outside_syllabus")
        assert index[old["record_id"]] == new
        assert all(
            old[k] == new[k]
            for k in (
                "paper",
                "record_id",
                "pixel_sha256",
                "paper_sha256",
                "printed_answer",
                "subject",
            )
        )
        if new["status"] == "outside_syllabus":
            assert new["chapter_id"] is None
            assert new["supplemental_id"] >= 101
        else:
            assert old["status"] == "unresolved" and new["status"] == "verified"


@pytest.mark.usefixtures("local")
def test_live_tutor(request, monkeypatch):
    a, b = request.getfixturevalue("local")
    archive = ok(a.get("/library?chapter=101"))
    assert archive["total"] == 33
    assert all(q["chapter_id"] == 101 for q in archive["items"])
    assert len(ok(a.get("/library"))["chapters"]) == 54
    assert len(ok(a.get("/library?supplemental=true"))["chapters"]) == 84
    ctx = mock.study_context()
    pool, _, labels = ctx
    legacy = next(k for k in labels if labels[k] == 101 and k not in coaching.EXCLUSIONS)
    current = next(
        k
        for k in labels
        if labels[k] == 25
        and k not in coaching.EXCLUSIONS
        and not revision.worked_solution(pool[k])
    )
    held = "318ceb6d0d9db96e-Q043"
    assert (
        revision.worked_solution(pool[held]) and len(revision.SOLUTION_CHECKS[held]["sources"]) == 2
    )
    monkeypatch.setitem(
        revision.SOLUTION_CHECKS, held, {"status": "hold", "solution": None, "note": "test hold"}
    )
    chosen = list(dict.fromkeys([legacy, current, held]))
    legacy_entry = ok(a.get("/library", params={"q": legacy}))["items"][0]
    assert legacy_entry["chapter_id"] is None and legacy_entry["study_topic_id"] == 101
    assert legacy_entry["supplemental"] and legacy_entry["study_topic"] == "Mathematical reasoning"
    assert ok(a.post("/practice", json={"chapter": 101, "count": 2}))["total_questions"] == 2
    token = ok(a.post("/practice", json={"ids": chosen}))["attempt_id"]
    path = "/attempt/" + token
    for rid in chosen:
        base = path + "/tutor/" + rid
        assert b.post(base + "/ask", json={"question": "hint"}).status_code == 404
        response = ok(a.post(base + "/ask", json={"question": "give me steps"}))
        assert response["scope"] == "chapter" and response["checkpoint_available"]
        assert response["syllabus"] == (labels[rid] < 101)
        assert a.post(base + "/ask", json={"question": "answer"}).status_code == 409
        assert ok(a.post(base + "/ask", json={"question": "weather"}))["kind"] == "clarify"
        assert a.post(base + "/checkpoint", json={"choice": 2}).status_code == 422
        marks = [
            ok(a.post(base + "/checkpoint", json={"choice": choice}))["correct"]
            for choice in [0, 1]
        ]
        assert sum(marks) == 1
        related = ok(a.get(base + "/related"))["items"]
        if rid == current:
            assert related
        assert all(
            item["record_id"] not in chosen
            and labels[item["record_id"]] == labels[rid]
            and item["record_id"] not in coaching.EXCLUSIONS
            for item in related
        )
    ok(a.post(path + "/submit"))
    saved = ok(a.post(path + "/tutor/" + held + "/ask", json={"question": "solution"}))
    assert saved["explanation_status"] == "held" and saved["explanation"] is None
    assert saved["evidence"] == "printed_key_only"
    exam = ok(a.post("/exams"))["attempt_id"]
    assert a.post(base + "/ask", json={"question": "steps"}).status_code == 409
    assert a.get(base + "/related").status_code == 409
    ok(a.post("/attempt/" + exam + "/submit"))
