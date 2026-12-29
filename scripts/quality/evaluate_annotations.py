from __future__ import annotations

import argparse
import csv
import json
import re
from collections import Counter
from pathlib import Path

STATUSES = {"TEXT", "VISUAL_ONLY", "NOT_PRESENT", "UNCERTAIN", "UNLABELED"}
ADJ = {"UNLABELED", "ANNOTATED", "ADJUDICATED", "REJECTED"}


def norm_text(s: str) -> str:
    return re.sub(r"\s+", " ", (s or "").replace("\u00a0", " ")).strip()


def key(pdf: str, q: str | int) -> tuple[str, int]:
    return (Path(str(pdf)).stem, int(q))


def load_csv(path: Path):
    with path.open(newline="", encoding="utf-8-sig") as f:
        rows = list(csv.DictReader(f, restval=""))
    return rows


def validate_gold(rows, required_cols=None):
    required_cols = required_cols or [
        "pdf",
        "q",
        "gold_text_raw",
        "gold_text_norm",
        "gold_status",
        "boundary_status",
        "option_1_raw",
        "option_1_norm",
        "option_1_status",
        "option_2_raw",
        "option_2_norm",
        "option_2_status",
        "option_3_raw",
        "option_3_norm",
        "option_3_status",
        "option_4_raw",
        "option_4_norm",
        "option_4_status",
        "math_structures",
        "visual_status",
        "uncertain_spans",
        "uncertainty_reason",
        "annotator_id",
        "annotation_version",
        "adjudication_status",
        "adjudication_notes",
    ]
    errors = []
    keys = []
    if not rows:
        errors.append("empty annotation file")
    if rows and not ("gold_id" in rows[0] or "control_id" in rows[0]):
        errors.append("missing identifier column: expected gold_id or control_id")
    missing = [c for c in required_cols if c not in rows[0]] if rows else required_cols
    if missing:
        errors.append("missing columns: " + ", ".join(missing))
    for i, r in enumerate(rows, 1):
        try:
            k = key(r.get("pdf", ""), r.get("q", ""))
            if not k[0].strip() or k[1] < 1:
                raise ValueError("Expected a paper and positive question number")
            keys.append(k)
        except (ValueError, TypeError):
            errors.append(f"row {i}: invalid pdf/q")
            continue
        gs = r.get("gold_status", "").strip() or "UNLABELED"
        if gs not in STATUSES:
            errors.append(f"row {i}: invalid gold_status={gs}")
        ad = r.get("adjudication_status", "").strip() or "UNLABELED"
        if ad not in ADJ:
            errors.append(f"row {i}: invalid adjudication_status={ad}")
        for n in range(1, 5):
            s = r.get(f"option_{n}_status", "").strip() or "UNLABELED"
            if s not in STATUSES:
                errors.append(f"row {i}: invalid option_{n}_status={s}")
        if gs != "UNLABELED" and not r.get("annotator_id", "").strip():
            errors.append(f"row {i}: annotated row missing annotator_id")
        if gs == "TEXT" and not r.get("gold_text_raw", "").strip():
            errors.append(f"row {i}: TEXT gold_status requires gold_text_raw")
        if gs == "UNCERTAIN" and not (
            r.get("uncertain_spans", "").strip() or r.get("uncertainty_reason", "").strip()
        ):
            errors.append(f"row {i}: UNCERTAIN requires uncertain_spans or uncertainty_reason")
    dup = [k for k, c in Counter(keys).items() if c > 1]
    if dup:
        errors.append(f"duplicate pdf/q keys: {len(dup)}")
    return errors


def gold_population(rows):
    # Only adjudicated records enter accuracy denominators.
    return [
        r
        for r in rows
        if r.get("gold_status", "").strip() in {"TEXT", "VISUAL_ONLY", "NOT_PRESENT", "UNCERTAIN"}
        and r.get("adjudication_status", "").strip() == "ADJUDICATED"
    ]


def candidate_map(corpus: Path):
    out = {}
    for p in corpus.glob("*/questions.json"):
        # A damaged input must not be counted as a retrieval miss.
        data = json.loads(p.read_text(encoding="utf-8"))
        for q in data.get("questions", []):
            out[(p.parent.name, int(q["question_number"]))] = q
    return out


def option_eval(gold_status, gold_raw, cand):
    if gold_status == "NOT_PRESENT":
        return cand is None
    if gold_status == "VISUAL_ONLY":
        return bool(cand and (cand.get("visual_only") or not (cand.get("text") or "").strip()))
    if gold_status == "UNCERTAIN":
        return None
    return bool(cand and norm_text(gold_raw) == norm_text(cand.get("text", "")))


def evaluate(rows, corpus: Path):
    cmap = candidate_map(corpus)
    results = []
    for r in gold_population(rows):
        k = key(r["pdf"], r["q"])
        c = cmap.get(k)
        text_pass = (
            None
            if r["gold_status"] == "UNCERTAIN"
            else (
                r["gold_status"] == "TEXT"
                and c is not None
                and norm_text(r["gold_text_raw"]) == norm_text(c.get("text", ""))
            )
        )
        opts = []
        copt = {str(o.get("label")): o for o in (c.get("options", []) if c else [])}
        for n in range(1, 5):
            gs = r.get(f"option_{n}_status", "").strip() or "UNLABELED"
            if gs == "UNLABELED":
                opts.append(None)
                continue
            opts.append(option_eval(gs, r.get(f"option_{n}_raw", ""), copt.get(str(n))))
        results.append(
            {
                "pdf": r["pdf"],
                "q": int(r["q"]),
                "text_pass": text_pass,
                "option_passes": opts,
                "candidate_present": c is not None,
            }
        )

    def rate(vals):
        v = [x for x in vals if x is not None]
        return None if not v else sum(v) / len(v)

    return {
        "gold_n": len(results),
        "text_fidelity": rate([x["text_pass"] for x in results]),
        "option_fidelity": rate([z for x in results for z in x["option_passes"]]),
        "candidate_missing": sum(not x["candidate_present"] for x in results),
        "rows": results,
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("annotation", type=Path)
    ap.add_argument("--corpus", type=Path)
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    rows = load_csv(args.annotation)
    errors = validate_gold(rows)
    report = {
        "annotation_rows": len(rows),
        "validation_errors": errors,
        "labeled_rows": len(gold_population(rows)),
        "accuracy_status": "INVALID_ANNOTATIONS"
        if errors
        else "BLOCKED_UNTIL_ADJUDICATED_GOLD"
        if not gold_population(rows)
        else "READY",
    }
    if args.corpus and not errors and gold_population(rows):
        report["evaluation"] = evaluate(rows, args.corpus)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(report, indent=2), encoding="utf-8")
    print(json.dumps(report, indent=2))
    raise SystemExit(2 if errors else 0)


if __name__ == "__main__":
    main()
