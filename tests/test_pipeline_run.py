import json

import fitz

from sense_ai.pipeline_run import run
from sense_ai.records import validate_jsonl


def make_paper(path, key_q1="2"):
    d = fitz.open()
    hdr = "JEE Main 2023 (25 Jan Shift 1)"
    p = d.new_page()
    p.insert_text((30, 30), hdr)
    p.insert_text((30, 90), "Q1. A body of mass 2 kg moves with speed 3 m/s on a smooth floor. Its momentum is:")
    p.insert_text((50, 110), "(1) 3 kg m/s")
    p.insert_text((300, 110), "(2) 6 kg m/s")
    p.insert_text((50, 126), "(3) 9 kg m/s")
    p.insert_text((300, 126), "(4) 12 kg m/s")
    p.insert_text((30, 200), "Q2. A resistor of 40 ohm carries a current of 2 A. The potential difference in volts is ______.")
    p.insert_text((30, 820), "Join the Most Relevant Test Series for JEE Main")
    k = d.new_page()
    k.insert_text((30, 30), hdr)
    k.insert_text((30, 90), "ANSWER KEYS")
    k.insert_text((30, 120), f"1. ({key_q1})   2. (80)")
    d.save(path)
    d.close()


def test_end_to_end_on_synthetic_paper(tmp_path):
    (tmp_path / "in").mkdir()
    make_paper(tmp_path / "in" / "p.pdf")
    s = run(tmp_path / "in", tmp_path / "out")
    assert s["papers_processed"] == 1 and s["records"] == 2
    assert s["validation"]["invalid"] == 0
    assert (tmp_path / "out" / "QA_REPORT.md").exists()
    recs = [json.loads(line) for line in (tmp_path / "out" / "records.jsonl").read_text(encoding="utf-8").splitlines()]
    assert {r["exam"]["exam_id"] for r in recs} == {"JEEMAIN-2023-01-25-S1"}
    for r in recs:
        assert r["evidence"]["crop_files"] and (tmp_path / "out" / r["evidence"]["crop_files"][0]).exists()
        assert r["evidence"]["boundary_problems"] == []
    assert validate_jsonl(tmp_path / "out" / "records.jsonl")["invalid"] == 0


def test_rerun_is_deterministic(tmp_path):
    (tmp_path / "in").mkdir()
    make_paper(tmp_path / "in" / "p.pdf")
    a = run(tmp_path / "in", tmp_path / "o1")
    b = run(tmp_path / "in", tmp_path / "o2")
    assert a["records_sha256"] == b["records_sha256"] and a["crops_tree_sha256"] == b["crops_tree_sha256"]


def test_incompatible_key_marks_paper_suspect_and_hides_answers(tmp_path):
    (tmp_path / "in").mkdir()
    make_paper(tmp_path / "in" / "p.pdf", key_q1="45")  # an MCQ cannot have key 45
    s = run(tmp_path / "in", tmp_path / "out", make_crops=False)
    p = s["papers"][0]
    assert p["key_alignment"] == "SUSPECT" and p["answers_publishable"] == 0
