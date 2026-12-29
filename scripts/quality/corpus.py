from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.extraction import extract_document


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("corpus", type=Path)
    p.add_argument("benchmark", type=Path)
    p.add_argument("--out", type=Path, default=Path("artifacts/corpus_validation.json"))
    args = p.parse_args()

    benchmark = json.loads(args.benchmark.read_text(encoding="utf-8"))
    expected = {}
    for row in benchmark:
        expected.setdefault(row["paper"], {})[row["q"]] = row

    rows = []
    for pdf in sorted(args.corpus.glob("*.pdf")):
        if "Master_Handoff" in pdf.name or pdf.name not in expected:
            continue
        out = Path("artifacts/corpus_extracted") / pdf.stem
        result = extract_document(pdf, out, write_evidence=False)
        exp = expected.get(pdf.name, {})
        qs = {q["question_number"]: q for q in result["questions"]}
        count_ok = len(qs) == len(exp)
        starts_ok = all(
            qn in qs and qs[qn]["start_page"] == e["start_page"] for qn, e in exp.items()
        )
        ends_ok = all(
            qn == max(exp) or (qn in qs and qs[qn]["end_page"] == e["end_page"])
            for qn, e in exp.items()
        )
        rows.append(
            {
                "paper": pdf.name,
                "expected": len(exp),
                "detected": len(qs),
                "count_ok": count_ok,
                "starts_ok": starts_ok,
                "ends_ok": ends_ok,
            }
        )

    summary = {
        "papers": rows,
        "all_pass": all(r["count_ok"] and r["starts_ok"] and r["ends_ok"] for r in rows),
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
