"""Release contract tests for JEE SENSE AI Extraction Pipeline.

Verifies:
1. Sample output crop integrity (every referenced crop exists and matches hash).
2. Manifest tree hash and record hash integrity.
3. Gold sampler adversarial category quota and shortfall reporting.
4. Conservative tier safety (formula-bearing and figure-bearing records stay T1/T0).
5. Suspect answer key withholding (prevents publishing corrupted keys).
6. Multi-year format generalization (handles both 75-Q and 90-Q structures).
"""
import hashlib
import json
from pathlib import Path

import pytest
from PIL import Image

from sense_ai.gold import ADV_QUOTAS, build_sample
from sense_ai.pipeline_run import _tree_hash


REPO_ROOT = Path(__file__).resolve().parent.parent
SAMPLE_DIR = REPO_ROOT / "sample_output"


def test_sample_output_crop_integrity():
    """Verify that 100% of the crops referenced in sample_output/records.jsonl exist on disk."""
    records_p = SAMPLE_DIR / "records.jsonl"
    assert records_p.exists(), "sample_output/records.jsonl missing"
    
    total_records = 0
    missing_crops = []
    
    with open(records_p, "r", encoding="utf-8") as f:
        for line in f:
            total_records += 1
            rec = json.loads(line)
            crop_files = rec.get("evidence", {}).get("crop_files", [])
            assert len(crop_files) >= 1, f"Record {rec['record_id']} has no crop_files"
            for cf in crop_files:
                img_path = SAMPLE_DIR / cf
                if not img_path.exists():
                    missing_crops.append((rec["record_id"], cf))
                else:
                    assert img_path.stat().st_size > 0, f"Empty crop file: {cf}"
                    # Verify PIL can open it
                    with Image.open(img_path) as im:
                        assert im.width > 10 and im.height > 10

    assert total_records == 330, f"Expected 330 records, got {total_records}"
    assert len(missing_crops) == 0, f"Missing {len(missing_crops)} referenced crop images"


def test_sample_manifest_crop_tree_hash():
    """Verify that crops_tree_sha256 in run_manifest.json exactly matches the tree hash on disk."""
    man_p = SAMPLE_DIR / "run_manifest.json"
    assert man_p.exists()
    man = json.loads(man_p.read_text(encoding="utf-8"))
    
    expected_hash = man.get("crops_tree_sha256")
    actual_hash = _tree_hash(SAMPLE_DIR / "crops")
    assert expected_hash == actual_hash, f"Tree hash mismatch: {expected_hash} != {actual_hash}"


def test_sample_records_hash():
    """Verify records_sha256 in run_manifest.json matches records.jsonl."""
    man_p = SAMPLE_DIR / "run_manifest.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    
    records_p = SAMPLE_DIR / "records.jsonl"
    h = hashlib.sha256(records_p.read_bytes()).hexdigest()
    assert man.get("records_sha256") == h


def test_gold_sampler_quota_and_shortfall_reporting():
    """Verify build_sample() returns explicit quota targets, achieved counts, and shortfalls."""
    records_p = SAMPLE_DIR / "records.jsonl"
    records = [json.loads(line) for line in records_p.read_text(encoding="utf-8").splitlines()]
    
    sample = build_sample(records, n_rep=30, n_adv=20, seed=42)
    assert "adversarial_quota_report" in sample, "Missing adversarial_quota_report in sample output"
    
    report = sample["adversarial_quota_report"]
    for cat, quota in ADV_QUOTAS:
        assert cat in report, f"Category {cat} missing in quota report"
        info = report[cat]
        assert info["quota_target"] == quota
        assert "available_candidates" in info
        assert "achieved" in info
        assert "shortfall" in info
        assert info["shortfall"] >= 0
        assert info["achieved"] + info["shortfall"] >= min(quota, info["available_candidates"])


def test_suspect_answer_key_withholding():
    """Verify papers with shifted answer keys (2023 Jan 25 S1) are never published."""
    man_p = SAMPLE_DIR / "run_manifest.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    
    paper_2023 = next((p for p in man["papers"] if p["exam_id"] == "JEEMAIN-2023-01-25-S1"), None)
    assert paper_2023 is not None
    assert paper_2023["key_alignment"] == "SUSPECT"
    assert paper_2023["answers_publishable"] == 0
    assert len(paper_2023["key_mismatched_questions"]) == 18

    # Verify every record in this paper has answer_publishable=False and PAPER_SUSPECT
    records_p = SAMPLE_DIR / "records.jsonl"
    with open(records_p, "r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            if rec["exam"]["exam_id"] == "JEEMAIN-2023-01-25-S1":
                assert rec["answer_publishable"] is False
                assert rec["answer"]["status"] in ("PAPER_SUSPECT", "TYPE_MISMATCH")


def test_conservative_tier_invariance():
    """Ensure that questions with formulas or figures are never promoted to T2 by mistake."""
    records_p = SAMPLE_DIR / "records.jsonl"
    with open(records_p, "r", encoding="utf-8") as f:
        for line in f:
            rec = json.loads(line)
            has_fig = any(c["name"] == "figure_present" and c["status"] == "WARN" for c in rec["checks"])
            has_math = any(c["name"] == "formula_free" and c["status"] == "WARN" for c in rec["checks"])
            if has_fig or has_math:
                assert rec["tier"] in ("T0", "T1"), f"Record {rec['record_id']} with figure/math promoted to {rec['tier']}"
            assert rec["tier"] != "T3", "Unverified record claimed T3 without human review"


def test_generalization_variable_question_counts():
    """Verify pipeline handles 75-question and 90-question papers without hardcoded totals."""
    man_p = SAMPLE_DIR / "run_manifest.json"
    man = json.loads(man_p.read_text(encoding="utf-8"))
    
    q_counts = {p["exam_id"]: p["questions"] for p in man["papers"]}
    assert q_counts["JEEMAIN-2023-01-25-S1"] == 90
    assert q_counts["JEEMAIN-2024-04-04-S2"] == 90
    assert q_counts["JEEMAIN-2025-01-23-S1"] == 75
    assert q_counts["JEEMAIN-2025-01-29-S2"] == 75
