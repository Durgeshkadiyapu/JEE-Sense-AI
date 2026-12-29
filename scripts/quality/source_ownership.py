from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.domain.ownership import build_question_ownership, summarize_ownership


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    all_records = []
    papers = []
    for qfile in sorted(args.corpus.glob("*/questions.json")):
        if "Astra" in qfile.parent.name:
            continue
        data = json.loads(qfile.read_text(encoding="utf8"))
        rec = [build_question_ownership(q) for q in data["questions"]]
        all_records.extend(rec)
        papers.append(
            {"paper": qfile.parent.name, "questions": len(rec), "summary": summarize_ownership(rec)}
        )
    report = {
        "papers": papers,
        "questions": len(all_records),
        "summary": summarize_ownership(all_records),
    }
    (args.out / "ownership_gate.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(report["summary"], indent=2))


if __name__ == "__main__":
    main()
