import csv
import random

from sense_ai.gold import (
    LABEL_FIELDS, SHEET_COLUMNS, build_sample, evaluate, promote_to_t3, sample_representative, wilson, write_sheet,
)
from sense_ai.records import display_mode, validate_record


def make_pool(n=600, seed=0):
    rnd = random.Random(seed)
    recs = []
    for i in range(n):
        sha = (f"{i % 6 + 1:x}" * 64)[:64]
        q = i // 6 + 1
        fr = rnd.choice([0, 0, 1, 2, 4, 8])
        kind = rnd.choice(["OPTION_INDEX", "OPTION_INDEX", "NUMERICAL"])
        status = "TYPE_MISMATCH" if rnd.random() < 0.03 else "TYPE_OK"
        recs.append({
            "schema_version": "sense.question.v1",
            "record_id": f"{sha[:16]}-Q{q:03d}",
            "exam": {"year": rnd.choice([2008, 2013, 2019, 2023, 2025]), "exam_id": "X"},
            "source": {"sha256": sha, "pages": [1, 1]},
            "content": {"type": "MCQ", "stem_text": "A question about motion of a body", "options": [{"label": str(k), "text": "t"} for k in range(1, 5)]},
            "answer": {"raw": "2", "kind": kind, "status": status},
            "features": {"formula_regions": fr, "has_figure": rnd.random() < 0.2, "cross_page": rnd.random() < 0.1,
                         "visual_only_options": rnd.random() < 0.05},
            "checks": [{"name": "math_text_displacement", "status": "WARN" if rnd.random() < 0.1 else "PASS"},
                       {"name": "formula_free", "status": "PASS" if fr == 0 else "WARN"},
                       {"name": "stem_sanity", "status": "WARN" if rnd.random() < 0.02 else "PASS"},
                       {"name": "extractor_quality", "status": "WARN" if rnd.random() < 0.05 else "PASS"}],
            "tier": "T1", "display_mode": "image_only", "tier_reasons": [], "review": {"history": []},
            "evidence": {"crop_files": [f"crops/{sha[:16]}/Q{q:03d}.png"]},
        })
    return recs


# ---- statistics (known reference values)
def test_wilson_known_values():
    lo, hi = wilson(10, 10)
    assert abs(lo - 0.722) < 0.002 and hi == 1.0
    lo, _ = wilson(30, 30)
    assert abs(lo - 0.886) < 0.002  # zero failures in 30 -> true rate could still be ~11% worse
    lo, hi = wilson(50, 100)
    assert abs(lo - 0.404) < 0.003 and abs(hi - 0.596) < 0.003


# ---- sampler
def test_sampler_is_deterministic_and_seed_sensitive():
    pool = make_pool()
    a = [x["record"]["record_id"] for x in build_sample(pool, 150, 40, seed=1)["representative"]]
    b = [x["record"]["record_id"] for x in build_sample(pool, 150, 40, seed=1)["representative"]]
    c = [x["record"]["record_id"] for x in build_sample(pool, 150, 40, seed=2)["representative"]]
    assert a == b and a != c


def test_sizes_disjoint_and_adversarial_is_hard():
    s = build_sample(make_pool(), 150, 40, seed=1)
    rep = {x["record"]["record_id"] for x in s["representative"]}
    adv = {x["record"]["record_id"] for x in s["adversarial"]}
    assert len(rep) == 150 and len(adv) == 40 and not (rep & adv)
    assert all(x["stratum"].startswith("adv:") for x in s["adversarial"])


def test_every_stratum_is_represented_when_budget_allows():
    pool = make_pool()
    from sense_ai.gold import stratum_of
    strata = {stratum_of(r) for r in pool}
    got = {x["stratum"] for x in sample_representative(pool, 150, 1)}
    assert len(strata) <= 150 and got == strata


def test_sample_never_exceeds_population():
    pool = make_pool(40)
    assert len(sample_representative(pool, 150, 1)) == 40


# ---- sheet + evaluator on a SYNTHETIC gold set with known accuracy
def label_sheet(tmp_path, sample, acc=0.9, seed=3):
    path = tmp_path / "labels.csv"
    write_sheet(sample, path)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    rnd = random.Random(seed)
    for r in rows:
        for f in LABEL_FIELDS:
            r[f] = "Y" if rnd.random() < acc else "N"
        r["reviewer"] = "tester"
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    return path


def test_evaluator_recovers_known_accuracy_within_interval(tmp_path):
    sample = build_sample(make_pool(3000), 300, 40, seed=1)
    rep = evaluate(label_sheet(tmp_path, sample, acc=0.9), {"proto": {"stem_ok": 0.5, "boundary_ok": 0.99}})
    s = rep["fields"]["stem_ok"]
    assert s["wilson95"][0] <= 0.9 <= s["wilson95"][1]
    assert rep["representative_rows"] == 300 and rep["adversarial_rows"] == 40  # adversarial not in estimates
    assert rep["gates"]["proto"]["stem_ok"]["status"] == "DEMONSTRATED"
    assert rep["gates"]["proto"]["boundary_ok"]["status"] == "NOT_DEMONSTRATED"  # 99% cannot be shown at ~90%


def test_perfect_small_sample_does_not_demonstrate_high_threshold(tmp_path):
    sample = build_sample(make_pool(300), 30, 5, seed=1)
    rep = evaluate(label_sheet(tmp_path, sample, acc=1.0), {"g": {"stem_ok": 0.95}})
    assert rep["fields"]["stem_ok"]["accuracy"] == 1.0
    assert rep["gates"]["g"]["stem_ok"]["status"] == "NOT_DEMONSTRATED"  # 30/30 is not enough for 95%


def test_blank_labels_are_not_scored(tmp_path):
    sample = build_sample(make_pool(300), 30, 5, seed=1)
    path = tmp_path / "l.csv"
    write_sheet(sample, path)
    assert evaluate(path)["fields"] == {}


# ---- T3 promotion
def test_promotion_requires_all_fields_and_validates(tmp_path):
    pool = make_pool(60)
    for r in pool:
        r["checks"] = [{"name": "stem_sanity", "status": "PASS", "detail": ""}]
        r["features"]["formula_regions"] = 0
        r["features"]["has_figure"] = False
        r["answer"]["status"] = "TYPE_OK"
    sample = build_sample(pool, 10, 0, seed=1)
    path = tmp_path / "l.csv"
    write_sheet(sample, path)
    rows = list(csv.DictReader(path.open(encoding="utf-8")))
    for i, r in enumerate(rows):
        for f in LABEL_FIELDS:
            r[f] = "Y" if i < 5 else ("N" if f == "answer_ok" else "Y")
    with path.open("w", newline="", encoding="utf-8") as fh:
        w = csv.DictWriter(fh, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        w.writerows(rows)
    res = promote_to_t3(pool, path, "reviewer-1", "2026-10-21T10:00:00Z")
    assert res["promoted"] == 5 and res["not_promoted"] == 5
    t3 = [r for r in pool if r["tier"] == "T3"]
    assert all(r["display_mode"] == display_mode("T3") and r["review"]["history"][0]["reviewer"] == "reviewer-1" for r in t3)


def test_records_without_features_are_rejected_not_silently_defaulted():
    import pytest
    pool = make_pool(20)
    del pool[0]["features"]
    with pytest.raises(ValueError, match="no .features. block"):
        build_sample(pool, 5, 2, seed=1)
