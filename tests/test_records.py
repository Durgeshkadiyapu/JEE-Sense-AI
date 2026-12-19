import copy

from sense_ai.export import export_paper, make_run_id
from sense_ai.records import SCHEMA_VERSION, derive_tier, display_mode, validate_record

SHA = "a" * 64


def good_checks(status="PASS"):
    names = ["key_type_consistency", "stem_sanity", "options_complete", "math_text_displacement",
             "formula_free", "extractor_quality", "figure_present"]
    return [{"name": n, "status": status, "detail": ""} for n in names]


def rec(tier="T2", **over):
    r = {
        "schema_version": SCHEMA_VERSION, "record_id": "x-Q001",
        "source": {"sha256": SHA, "pages": [1, 1]},
        "content": {"type": "MCQ", "stem_text": "A body moves.", "options": [{"label": str(i), "text": "t"} for i in range(1, 5)]},
        "answer": {"raw": "2", "status": "TYPE_OK"}, "checks": good_checks(), "tier": tier,
        "display_mode": display_mode(tier), "review": {"history": []},
    }
    r.update(over)
    return r


def test_valid_t2_record_passes():
    assert validate_record(rec("T2")) == []


def test_t3_requires_real_human_review():
    assert any("T3 requires" in e for e in validate_record(rec("T3")))
    h = {"verdict": "VERIFIED", "reviewer": "r1", "timestamp": "2026-10-21T10:00:00Z", "fields_verified": ["stem", "options", "answer"]}
    assert validate_record(rec("T3", review={"history": [h]})) == []


def test_t3_review_missing_fields_is_rejected():
    h = {"verdict": "VERIFIED", "reviewer": "r1", "timestamp": "t", "fields_verified": ["stem"]}
    assert validate_record(rec("T3", review={"history": [h]}))


def test_old_contract_loophole_is_closed():
    # Task 22 accepted an EMPTY question/options/answer as VERIFIED when checks_passed=["x"].
    junk = rec("T2", content={}, answer={}, checks=[{"name": "x", "status": "PASS"}])
    errs = validate_record(junk)
    assert errs and any("unknown check name" in e for e in errs)


def test_t2_with_failing_check_is_rejected():
    c = good_checks(); c[4]["status"] = "WARN"
    assert any("T2 requires" in e for e in validate_record(rec("T2", checks=c)))


def test_t2_with_wrong_answer_status_is_rejected():
    assert any("TYPE_OK" in e for e in validate_record(rec("T2", answer={"raw": "2", "status": "PAPER_SUSPECT"})))


def test_t2_empty_stem_or_answer_rejected():
    assert validate_record(rec("T2", content={"type": "MCQ", "stem_text": "", "options": []}))
    assert validate_record(rec("T2", answer={"raw": "", "status": "TYPE_OK"}))


def test_bad_sha_and_pages_rejected():
    assert validate_record(rec("T2", source={"sha256": "zz", "pages": [0, 1]}))


def test_display_mode_must_match_tier():
    assert any("display_mode" in e for e in validate_record(rec("T1", display_mode="text_and_image")))


def test_derive_tier_rules():
    assert derive_tier(good_checks(), "TYPE_OK")[0] == "T2"
    assert derive_tier(good_checks(), "PAPER_SUSPECT")[0] == "T1"
    c = good_checks(); c[1]["status"] = "FAIL"
    assert derive_tier(c, "TYPE_OK")[0] == "T0"
    c = good_checks(); c[4]["status"] = "WARN"
    assert derive_tier(c, "TYPE_OK")[0] == "T1"
    assert derive_tier(good_checks(), "TYPE_OK", human_verified=True)[0] == "T3"


def _extraction(key="2", qtype="MCQ", text="Q1. A body of mass m moves on a smooth floor at speed v."):
    q = {"question_number": 1, "type": qtype, "text": text, "start_page": 1, "end_page": 1, "cross_page": False,
         "anchor": {"page": 1, "x0": 1.0, "y0": 2.0}, "formula_regions": [], "math_evidence": [],
         "quality": {"status": "CLEAN", "flags": []}, "visual": {"embedded_images": 0, "visual_region_count": 0},
         "options": [{"label": str(i), "text": "t"} for i in range(1, 5)] if qtype == "MCQ" else []}
    return {"source": {"sha256": SHA, "filename": "f.pdf", "pages": 3},
            "answer_key": {"entries": [{"question_number": 1, "answer": key}]}, "questions": [q]}


def test_export_clean_question_becomes_valid_t2():
    recs, v = export_paper(_extraction(), None, make_run_id([SHA]))
    assert recs[0]["tier"] == "T2" and validate_record(recs[0]) == [] and v.key_alignment == "ALIGNED_TYPE_CHECK_PASSED"


def test_export_suspect_key_blocks_answer_and_tier():
    recs, v = export_paper(_extraction(key="45"), None, "r")
    r = recs[0]
    assert v.key_alignment == "SUSPECT" and r["answer"]["status"] == "TYPE_MISMATCH"
    assert r["tier"] == "T1" and r["answer_publishable"] is False and r["display_mode"] == "image_only"
    assert validate_record(r) == []


def test_run_id_is_deterministic_and_order_independent():
    assert make_run_id(["b", "a"]) == make_run_id(["a", "b"])
    assert make_run_id(["a"]) != make_run_id(["b"])


def test_records_are_not_mutated_by_validation():
    r = rec("T2"); before = copy.deepcopy(r); validate_record(r)
    assert r == before
