from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.domain.reconstruction import reconstruct_question


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    total = 0
    math_blocks = text_blocks = 0
    papers = []
    issues = []
    for qf in sorted(args.corpus.glob("*/questions.json")):
        if "Astra" in qf.parent.name:
            continue
        d = json.loads(qf.read_text(encoding="utf8"))
        qs = []
        for q in d["questions"]:
            r = reconstruct_question(q)
            qs.append(r)
            total += 1
            math_blocks += sum(b["kind"] == "math" for b in r["blocks"])
            text_blocks += sum(b["kind"] == "text" for b in r["blocks"])
            if not r["blocks"]:
                issues.append((q["question_number"], qf.parent.name, "NO_BLOCKS"))
        (args.out / qf.parent.name).mkdir(parents=True, exist_ok=True)
        (args.out / qf.parent.name / "reconstruction.json").write_text(
            json.dumps({"questions": qs}, ensure_ascii=False, indent=2), encoding="utf8"
        )
        papers.append({"paper": qf.parent.name, "questions": len(qs)})
    report = {
        "papers": papers,
        "questions": total,
        "text_blocks": text_blocks,
        "math_blocks": math_blocks,
        "issues": issues,
        "all_pass": total == 840 and not issues,
    }
    (args.out / "reconstruction_gate.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8"
    )
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()
