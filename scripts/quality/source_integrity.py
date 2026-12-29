from __future__ import annotations

import argparse
import json
import re
from collections import Counter
from pathlib import Path


def main():
    ap = argparse.ArgumentParser(
        description="Adversarial source-integrity gate for extracted JEE questions"
    )
    ap.add_argument("corpus", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path, default=Path("artifacts/final_attack_validation.json"))
    a = ap.parse_args()
    manifest = json.loads(a.manifest.read_text(encoding="utf8"))
    rows = []
    errors = []
    warnings = []
    for item in manifest["papers"]:
        f = a.corpus / Path(item["filename"]).stem / "questions.json"
        if not f.exists():
            errors.append((item["filename"], "MISSING_OUTPUT"))
            continue
        d = json.loads(f.read_text(encoding="utf8"))
        qs = d["questions"]
        keypages = set(d.get("answer_key", {}).get("pages", []))
        if len(qs) != item["questions"]:
            errors.append((item["filename"], "QUESTION_COUNT", len(qs), item["questions"]))
        if [q["question_number"] for q in qs] != list(range(1, item["questions"] + 1)):
            errors.append((item["filename"], "NON_SEQUENTIAL"))
        paper_warn = Counter()
        paper_err = 0
        for q in qs:
            n = q["question_number"]
            source_pages = {x["page"] for x in q["source_lines"]}
            if source_pages & keypages:
                errors.append((item["filename"], n, "ANSWER_KEY_PAGE_CONTAMINATION"))
                paper_err += 1
            if not q["text"].strip():
                errors.append((item["filename"], n, "EMPTY_TEXT"))
                paper_err += 1
            if re.search(r"\bQ\s*\d{1,3}\s*\.", "".join(o["text"] for o in q["options"])):
                errors.append((item["filename"], n, "QUESTION_ANCHOR_IN_OPTION"))
                paper_err += 1
            if any(re.search(r"(?<!\d)\([1-4]\)(?!\d)", o["text"]) for o in q["options"]):
                errors.append((item["filename"], n, "OPTION_MARKER_LEAK"))
                paper_err += 1
            if q["type"] == "ASSERTION_REASON":
                if not re.search(r"Assertion\s*\(A\)", q["text"], re.IGNORECASE) or not re.search(
                    r"Reason\s*\(R\)", q["text"], re.IGNORECASE
                ):
                    errors.append((item["filename"], n, "BROKEN_ASSERTION_REASON"))
                    paper_err += 1
                if len(q["options"]) != 4:
                    errors.append((item["filename"], n, "ASSERTION_REASON_OPTION_COUNT"))
                    paper_err += 1
            if q["type"] == "MATCH_LIST":
                if not re.search(r"List\s*[-–]?\s*I", q["text"], re.IGNORECASE) or not re.search(
                    r"List\s*[-–]?\s*II", q["text"], re.IGNORECASE
                ):
                    errors.append((item["filename"], n, "BROKEN_MATCH_LIST"))
                    paper_err += 1
                if len(q["options"]) != 4:
                    errors.append((item["filename"], n, "MATCH_LIST_OPTION_COUNT"))
                    paper_err += 1
            for flag in q.get("quality", {}).get("flags", []):
                paper_warn[flag] += 1
        rows.append(
            {
                "paper": item["filename"],
                "questions": len(qs),
                "errors": paper_err,
                "warnings": dict(paper_warn),
            }
        )
    report = {
        "papers": len(rows),
        "questions": sum(x["questions"] for x in rows),
        "errors": errors,
        "warnings": warnings,
        "rows": rows,
        "all_pass": not errors,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == "__main__":
    main()
