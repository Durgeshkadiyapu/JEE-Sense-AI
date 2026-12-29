from __future__ import annotations

import argparse
import copy
import json
from pathlib import Path

from scripts.validate_verified_gate import validate_question

CANARY = "⟦UNSUPPORTED_CANARY_SENSE_AI⟧"


def mutate_and_expect(q, kind):
    m = copy.deepcopy(q)
    if kind == "question_text":
        m["text"] += " " + CANARY
    elif kind == "option_text":
        if not m.get("options"):
            return True, "SKIP"
        m["options"][0]["text"] += CANARY
    elif kind == "option_overlap":
        if (
            len(m.get("options", [])) < 2
            or not m["options"][0].get("char_spans")
            or not m["options"][1].get("char_spans")
        ):
            return True, "SKIP"
        m["options"][1]["char_spans"][0] = list(m["options"][0]["char_spans"][0])
    elif kind == "source_char":
        for line in m.get("source_lines", []):
            if line.get("characters"):
                line["characters"][0]["char"] = CANARY
                break
        else:
            return True, "SKIP"
    else:
        raise ValueError(kind)
    errors, _ = validate_question(m)
    return bool(errors), errors


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("--out", type=Path, default=Path("artifacts/mutation_gate.json"))
    a = ap.parse_args()
    kinds = ["question_text", "option_text", "option_overlap", "source_char"]
    rows = []
    failures = []
    counts = {k: 0 for k in kinds}
    for p in sorted(a.corpus.glob("*/questions.json")):
        d = json.loads(p.read_text(encoding="utf8"))
        for q in d.get("questions", []):
            for kind in kinds:
                caught, detail = mutate_and_expect(q, kind)
                if detail == "SKIP":
                    continue
                counts[kind] += 1
                row = {
                    "paper": p.parent.name,
                    "question": q["question_number"],
                    "mutation": kind,
                    "caught": caught,
                    "errors": detail,
                }
                rows.append(row)
                if not caught:
                    failures.append(row)
    report = {
        "mutations": len(rows),
        "by_kind": counts,
        "failures": failures,
        "all_pass": not failures,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if report["all_pass"] else 1)


if __name__ == "__main__":
    main()
