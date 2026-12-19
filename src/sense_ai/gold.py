"""Gold-set tooling: stratified sampler, labelling sheet, evaluator with confidence intervals, T3 promotion.

Two sets, never mixed in one number:
  representative  drawn from the WHOLE population with proportional allocation: gives accuracy estimates.
  adversarial     deliberately hard cases drawn from the remainder: finds failure classes, NOT an accuracy estimate.

Sampling is deterministic: ordering inside a stratum uses sha256(seed:record_id), so the same seed and
the same records always give the same sample.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
from collections import Counter, defaultdict
from datetime import datetime
from pathlib import Path

from .records import display_mode, validate_record

LABEL_FIELDS = ("boundary_ok", "ownership_ok", "stem_ok", "options_ok", "answer_ok", "math_ok", "figure_ok")
SHEET_COLUMNS = (
    ["record_id", "set", "stratum", "stratum_population", "stratum_sampled", "exam_id", "question_number", "tier",
     "crop_file", "machine_stem_text", "machine_options", "machine_answer"]
    + list(LABEL_FIELDS) + ["reviewer", "notes"]
)
ADV_QUOTAS = (
    ("key_mismatch", 8), ("hidden_math", 6), ("cross_page_figure", 5), ("visual_only_options", 5),
    ("empty_or_short_stem", 3), ("extractor_flagged", 6), ("high_math", 7),
)


def _h(seed: int, rid: str) -> str:
    return hashlib.sha256(f"{seed}:{rid}".encode()).hexdigest()


def _era(r: dict) -> str:
    y = (r.get("exam") or {}).get("year")
    return "unknown" if not y else ("<=2015" if y <= 2015 else "2016-2022" if y <= 2022 else "2023+")


def _math_level(r: dict) -> str:
    n = _need_features(r).get("formula_regions", 0)
    return "none" if n == 0 else "low" if n <= 2 else "high"


def _need_features(r: dict) -> dict:
    f = r.get("features")
    if f is None:
        raise ValueError(f"record {r.get('record_id')} has no 'features' block: regenerate records with the current pipeline "
                         "(stratifying on missing features would silently treat every record as math-free)")
    return f


def stratum_of(r: dict) -> str:
    f = _need_features(r)
    kind = "opt" if (r.get("answer") or {}).get("kind") == "OPTION_INDEX" else "num"
    return "|".join([_era(r), kind, "math-" + _math_level(r), "fig" if f.get("has_figure") else "nofig"])


def subject_by_position(r: dict, total: int) -> str:
    n = int(r["record_id"].rsplit("-Q", 1)[1])
    return ("physics", "chemistry", "maths")[min(2, (n - 1) * 3 // max(total, 1))]


def _allocate(sizes: dict[str, int], n: int) -> dict[str, int]:
    """Proportional (largest remainder) with a floor of 1 per stratum where the budget allows."""
    total = sum(sizes.values())
    if n >= total:
        return dict(sizes)
    alloc = {k: 0 for k in sizes}
    if n >= len(sizes):
        alloc = {k: 1 for k in sizes}
    rem = n - sum(alloc.values())
    quota = {k: sizes[k] * n / total for k in sizes}
    for k in sorted(sizes, key=lambda k: (-(quota[k] - alloc[k]), k)):
        if rem <= 0:
            break
        if alloc[k] < sizes[k]:
            alloc[k] += 1
            rem -= 1
    while rem > 0:  # distribute leftovers to strata with capacity, largest first
        progressed = False
        for k in sorted(sizes, key=lambda k: (-sizes[k], k)):
            if rem > 0 and alloc[k] < sizes[k]:
                alloc[k] += 1
                rem -= 1
                progressed = True
        if not progressed:
            break
    while sum(alloc.values()) > n:  # floor of 1 may overshoot when many tiny strata
        k = max(alloc, key=lambda k: (alloc[k], k))
        alloc[k] -= 1
    return alloc


def sample_representative(records: list[dict], n: int, seed: int) -> list[dict]:
    groups: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        groups[stratum_of(r)].append(r)
    totals: Counter = Counter(r["source"]["sha256"] for r in records)
    alloc = _allocate({k: len(v) for k, v in groups.items()}, n)
    chosen = []
    for k, rs in sorted(groups.items()):
        by_subj: dict[str, list[dict]] = defaultdict(list)
        for r in sorted(rs, key=lambda r: _h(seed, r["record_id"])):
            by_subj[subject_by_position(r, totals[r["source"]["sha256"]])].append(r)
        order = []
        for i in range(max((len(v) for v in by_subj.values()), default=0)):  # round-robin over subjects
            for s in sorted(by_subj):
                if i < len(by_subj[s]):
                    order.append(by_subj[s][i])
        for r in order[: alloc[k]]:
            chosen.append({"record": r, "stratum": k, "population": len(rs), "sampled": alloc[k]})
    return chosen


def _adv_category(r: dict) -> list[str]:
    by = {c["name"]: c["status"] for c in r.get("checks", [])}
    f = _need_features(r)
    cats = []
    if r["answer"]["status"] in ("TYPE_MISMATCH", "MISSING"):
        cats.append("key_mismatch")
    if by.get("math_text_displacement") == "WARN" and by.get("formula_free") == "PASS":
        cats.append("hidden_math")
    if f.get("cross_page") and f.get("has_figure"):
        cats.append("cross_page_figure")
    if f.get("visual_only_options"):
        cats.append("visual_only_options")
    if by.get("stem_sanity") in ("FAIL", "WARN"):
        cats.append("empty_or_short_stem")
    if by.get("extractor_quality") == "WARN":
        cats.append("extractor_flagged")
    if f.get("formula_regions", 0) >= 6:
        cats.append("high_math")
    return cats


def sample_adversarial(records: list[dict], exclude: set[str], n: int, seed: int) -> list[dict]:
    pool = [r for r in records if r["record_id"] not in exclude]
    chosen: dict[str, str] = {}
    for cat, quota in ADV_QUOTAS:
        cands = sorted((r for r in pool if cat in _adv_category(r) and r["record_id"] not in chosen), key=lambda r: _h(seed, r["record_id"]))
        for r in cands[:quota]:
            chosen[r["record_id"]] = cat
    if len(chosen) < n:  # fill from any adversarial-flagged leftovers
        rest = sorted((r for r in pool if r["record_id"] not in chosen and _adv_category(r)), key=lambda r: _h(seed, r["record_id"]))
        for r in rest[: n - len(chosen)]:
            chosen[r["record_id"]] = _adv_category(r)[0]
    by_id = {r["record_id"]: r for r in pool}
    return [{"record": by_id[i], "stratum": "adv:" + c, "population": 0, "sampled": 0} for i, c in list(chosen.items())[:n]]


def build_sample(records: list[dict], n_rep: int = 150, n_adv: int = 40, seed: int = 1) -> dict:
    rep = sample_representative(records, n_rep, seed)
    excluded_ids = {x["record"]["record_id"] for x in rep}
    adv = sample_adversarial(records, excluded_ids, n_adv, seed)
    
    # Explicit adversarial category quota and shortfall reporting
    pool = [r for r in records if r["record_id"] not in excluded_ids]
    quota_report = {}
    by_adv_cat = Counter(x["stratum"].split("adv:", 1)[1] for x in adv if x["stratum"].startswith("adv:"))
    for cat, quota in ADV_QUOTAS:
        achieved = by_adv_cat.get(cat, 0)
        cands = sum(1 for r in pool if cat in _adv_category(r))
        quota_report[cat] = {
            "quota_target": quota,
            "available_candidates": cands,
            "achieved": achieved,
            "shortfall": max(0, quota - achieved),
        }
    return {
        "seed": seed,
        "representative": rep,
        "adversarial": adv,
        "adversarial_quota_report": quota_report,
    }


def write_sheet(sample: dict, path: Path) -> None:
    with Path(path).open("w", newline="", encoding="utf-8") as f:
        w = csv.DictWriter(f, fieldnames=SHEET_COLUMNS)
        w.writeheader()
        for setname in ("representative", "adversarial"):
            for x in sample[setname]:
                r = x["record"]
                ev = (r.get("evidence") or {}).get("crop_files") or [""]
                w.writerow({
                    "record_id": r["record_id"], "set": setname, "stratum": x["stratum"], "stratum_population": x["population"],
                    "stratum_sampled": x["sampled"], "exam_id": r["exam"]["exam_id"], "question_number": r["record_id"].rsplit("-Q", 1)[1],
                    "tier": r["tier"], "crop_file": ev[0], "machine_stem_text": r["content"]["stem_text"],
                    "machine_options": json.dumps([o["text"] for o in r["content"]["options"]], ensure_ascii=False),
                    "machine_answer": r["answer"]["raw"],
                })


# ---------------------------------------------------------------- statistics
def wilson(k: float, n: float, z: float = 1.96) -> tuple[float, float]:
    """Wilson score interval for a proportion (k successes of n; n may be a Kish effective size)."""
    if n <= 0:
        return (0.0, 1.0)
    p = k / n
    d = 1 + z * z / n
    c = (p + z * z / (2 * n)) / d
    h = z * math.sqrt(p * (1 - p) / n + z * z / (4 * n * n)) / d
    return (max(0.0, c - h), min(1.0, c + h))


def _parse(v: str) -> bool | None:
    v = (v or "").strip().upper()
    return True if v == "Y" else False if v == "N" else None  # blank / NA -> not scored


def evaluate(labels_csv: Path, thresholds: dict | None = None) -> dict:
    rows = list(csv.DictReader(Path(labels_csv).open(encoding="utf-8")))
    rep = [r for r in rows if r["set"] == "representative"]
    out = {"representative_rows": len(rep), "adversarial_rows": len(rows) - len(rep), "fields": {}, "by_tier": {}, "gates": {}}

    def weight(r):
        pop, smp = float(r["stratum_population"] or 0), float(r["stratum_sampled"] or 0)
        return pop / smp if smp else 1.0

    def stats(sub, field):
        pairs = [(weight(r), _parse(r[field])) for r in sub if _parse(r[field]) is not None]
        if not pairs:
            return None
        sw = sum(w for w, _ in pairs)
        sw2 = sum(w * w for w, _ in pairs)
        neff = sw * sw / sw2  # Kish effective sample size
        acc = sum(w for w, ok in pairs if ok) / sw
        lo, hi = wilson(acc * neff, neff)
        return {"n_scored": len(pairs), "accuracy": round(acc, 4), "n_effective": round(neff, 1), "wilson95": [round(lo, 4), round(hi, 4)],
                "failures": sum(1 for _, ok in pairs if not ok)}

    for f in LABEL_FIELDS:
        s = stats(rep, f)
        if s:
            out["fields"][f] = s
    for tier in sorted({r["tier"] for r in rep}):
        sub = [r for r in rep if r["tier"] == tier]
        out["by_tier"][tier] = {f: s for f in ("stem_ok", "options_ok", "answer_ok") if (s := stats(sub, f))}
    for name, rule in (thresholds or {}).items():
        res = {}
        for f, need in rule.items():
            s = out["fields"].get(f)
            res[f] = {"threshold": need, "status": "NOT_SCORED" if not s else "DEMONSTRATED" if s["wilson95"][0] >= need else "NOT_DEMONSTRATED"}
        out["gates"][name] = res
    return out


def promote_to_t3(records: list[dict], labels_csv: Path, reviewer: str, timestamp: str) -> dict:
    """Promote a record to T3 only if a human scored stem, options (or N/A for numerical) and answer all Y."""
    datetime.fromisoformat(timestamp.replace("Z", "+00:00"))  # reject malformed timestamps
    lab = {r["record_id"]: r for r in csv.DictReader(Path(labels_csv).open(encoding="utf-8"))}
    promoted, skipped = 0, []
    for r in records:
        row = lab.get(r["record_id"])
        if not row:
            continue
        opts_needed = r["answer"]["kind"] == "OPTION_INDEX"
        ok = all(_parse(row[k]) is True for k in ("stem_ok", "answer_ok", "boundary_ok", "ownership_ok"))
        ok = ok and (not opts_needed or _parse(row["options_ok"]) is True)
        ok = ok and not (r["features"]["formula_regions"] and _parse(row["math_ok"]) is not True)
        ok = ok and not (r["features"]["has_figure"] and _parse(row["figure_ok"]) is not True)
        if not ok:
            skipped.append(r["record_id"])
            continue
        r["tier"] = "T3"
        r["tier_reasons"] = ["human verification recorded"]
        r["display_mode"] = display_mode("T3")
        r["answer_publishable"] = True
        r["content"]["math_verified"] = bool(r["features"]["formula_regions"])
        r["review"]["history"].append({
            "verdict": "VERIFIED", "reviewer": reviewer, "timestamp": timestamp,
            "fields_verified": ["stem", "options", "answer"] + (["math"] if r["features"]["formula_regions"] else []),
        })
        assert validate_record(r) == [], validate_record(r)
        promoted += 1
    return {"promoted": promoted, "not_promoted": len(skipped)}
