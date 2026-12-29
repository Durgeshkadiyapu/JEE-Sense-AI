"""Synthetic annotations test the review policy without private PDF fixtures."""

import csv
import json
import subprocess
import sys
from pathlib import Path

SCRIPT = Path(__file__).resolve().parents[1] / "scripts/quality/evaluate_annotations.py"


def run_review(tmp_path, rows, code):
    src = tmp_path / "annotations.csv"
    with src.open("w", newline="", encoding="utf8") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    report = tmp_path / "report.json"
    result = subprocess.run(
        [sys.executable, "-B", str(SCRIPT), str(src), "--out", str(report)],
        check=False,
        capture_output=True,
        text=True,
    )
    assert result.returncode == code, result.stderr
    return json.loads(report.read_text(encoding="utf8"))


def annotation():
    return {
        "gold_id": "1",
        "pdf": "a.pdf",
        "q": "1",
        "gold_text_raw": "x",
        "gold_text_norm": "x",
        "gold_status": "TEXT",
        "boundary_status": "OK",
        "option_1_raw": "",
        "option_1_norm": "",
        "option_1_status": "NOT_PRESENT",
        "option_2_raw": "",
        "option_2_norm": "",
        "option_2_status": "NOT_PRESENT",
        "option_3_raw": "",
        "option_3_norm": "",
        "option_3_status": "NOT_PRESENT",
        "option_4_raw": "",
        "option_4_norm": "",
        "option_4_status": "NOT_PRESENT",
        "math_structures": "",
        "visual_status": "NONE",
        "uncertain_spans": "",
        "uncertainty_reason": "",
        "annotator_id": "a",
        "annotation_version": "v2",
        "adjudication_status": "ADJUDICATED",
        "adjudication_notes": "",
    }


def test_unlabeled_gold_blocks_accuracy(tmp_path):
    row = dict.fromkeys(annotation(), "")
    row.update(
        gold_id="1",
        pdf="sample.pdf",
        q="1",
        gold_status="UNLABELED",
        adjudication_status="UNLABELED",
    )
    report = run_review(tmp_path, [row], 0)
    assert report["labeled_rows"] == 0
    assert report["accuracy_status"] == "BLOCKED_UNTIL_ADJUDICATED_GOLD"
    assert "evaluation" not in report


def test_duplicate_keys_are_rejected(tmp_path):
    report = run_review(tmp_path, [annotation(), annotation()], 2)
    assert "duplicate pdf/q keys" in json.dumps(report)
    assert report["accuracy_status"] == "INVALID_ANNOTATIONS"
