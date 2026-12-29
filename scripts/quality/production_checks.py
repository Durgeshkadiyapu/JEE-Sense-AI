from __future__ import annotations

import argparse
import hashlib
import json
import re
from pathlib import Path
from typing import Any

from sense_ai.extraction import extract_document

Q_ANCHOR_RE = re.compile(r"\bQ\s*\d{1,3}\s*\.")
MOJIBAKE_MARKERS = ("ð", "Ã", "Â", "�")
CHROME_PATTERNS = (
    re.compile(r"^JEE Main Previous Year Paper$", re.IGNORECASE),
    re.compile(r"^Question Paper$", re.IGNORECASE),
    re.compile(r"^MathonGo$", re.IGNORECASE),
    re.compile(r"^JEE Main \d{4} \(.+Shift \d\)$", re.IGNORECASE),
    re.compile(r"^\d{4} \(.+Shift \d\)$", re.IGNORECASE),
    re.compile(r"^JEE Main \d{4} (January|April)$", re.IGNORECASE),
    re.compile(r"Join the Most Relevant Test Series for JEE Main", re.IGNORECASE),
)


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def validate_result(
    result: dict[str, Any], expected_pages: int, expected_questions: int
) -> dict[str, Any]:
    qs = result["questions"]
    errors: list[str] = []
    warnings: list[str] = []

    if result["schema_version"] not in {"extraction-1.0", "extraction-1.1"}:
        errors.append("unexpected schema_version")
    if result["source"]["pages"] != expected_pages:
        errors.append(f"page_count {result['source']['pages']} != {expected_pages}")
    if len(qs) != expected_questions:
        errors.append(f"question_count {len(qs)} != {expected_questions}")

    numbers = [q["question_number"] for q in qs]
    if numbers != list(range(1, expected_questions + 1)):
        errors.append("question numbering is not exactly sequential 1..N")

    for q in qs:
        n = q["question_number"]
        if not q["text"].strip():
            errors.append(f"Q{n}: empty text")
        if any(x in q["text"] for x in MOJIBAKE_MARKERS):
            errors.append(f"Q{n}: mojibake marker")
        if ") ≡(" in q["text"]:
            errors.append(f"Q{n}: known invisible Type3 artifact")
        for pattern in CHROME_PATTERNS:
            if pattern.search(q["text"]):
                errors.append(f"Q{n}: page chrome leaked into canonical text")
                break
        text_without_self_anchor = q["text"].replace(f"Q{n}.", "", 1)
        if Q_ANCHOR_RE.search(text_without_self_anchor):
            errors.append(f"Q{n}: another question anchor in canonical text")

        opts = q["options"]
        labels = [o["label"] for o in opts]
        if len(opts) not in (0, 4):
            errors.append(f"Q{n}: option count {len(opts)} is neither 0 nor 4")
        if len(opts) == 4 and labels != ["1", "2", "3", "4"]:
            errors.append(f"Q{n}: option labels are not canonical 1..4")
        for o in opts:
            if Q_ANCHOR_RE.search(o["text"]):
                errors.append(f"Q{n} option {o['label']}: question-anchor contamination")
            if re.search(r"\([1-4]\)", o["text"]):
                errors.append(f"Q{n} option {o['label']}: another option marker leaked into text")
            if ") ≡(" in o["text"]:
                errors.append(f"Q{n} option {o['label']}: known invisible Type3 artifact")

        source_lines = q["source_lines"]
        if not source_lines:
            errors.append(f"Q{n}: no source lines")
        if not all(line.get("characters") for line in source_lines):
            warnings.append(f"Q{n}: one or more source lines have no character geometry")
        pages = {line["page"] for line in source_lines}
        if min(pages, default=q["start_page"]) != q["start_page"]:
            errors.append(f"Q{n}: source start page mismatch")
        if max(pages, default=q["start_page"]) > q["end_page"]:
            errors.append(f"Q{n}: source text extends beyond question end page")
        if q["cross_page"] != (q["start_page"] != q["end_page"]):
            errors.append(f"Q{n}: cross_page flag mismatch")

    ak = result.get("answer_key", {})
    if not ak.get("complete", False):
        warnings.append("answer key is not marked complete")
    if ak.get("count") not in (None, expected_questions):
        warnings.append(f"answer_key count {ak.get('count')} != {expected_questions}")

    return {"errors": errors, "warnings": warnings, "pass": not errors}


def main() -> None:
    ap = argparse.ArgumentParser(description="Production corpus validation for Sense AI extraction")
    ap.add_argument("corpus", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path, default=Path("artifacts/production_validation.json"))
    args = ap.parse_args()

    manifest_raw = json.loads(args.manifest.read_text(encoding="utf-8"))
    manifest = (
        manifest_raw.get("papers", manifest_raw) if isinstance(manifest_raw, dict) else manifest_raw
    )
    rows = []
    for item in manifest:
        pdf = args.corpus / item["filename"]
        if not pdf.exists():
            rows.append(
                {
                    "paper": item["filename"],
                    "pass": False,
                    "errors": ["missing PDF"],
                    "warnings": [],
                }
            )
            continue
        out = args.corpus / "__validation_tmp__" / pdf.stem
        result = extract_document(pdf, out, write_evidence=False)
        validation = validate_result(result, item["pages"], item["questions"])
        rows.append(
            {
                "paper": item["filename"],
                "sha256": sha256(pdf),
                "pages": item["pages"],
                "questions": item["questions"],
                **validation,
            }
        )

    summary = {
        "corpus_papers": len(rows),
        "total_expected_questions": sum(x.get("questions", 0) for x in manifest),
        "total_expected_pages": sum(x.get("pages", 0) for x in manifest),
        "all_pass": all(r["pass"] for r in rows),
        "papers": rows,
    }
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, ensure_ascii=False, indent=2))
    raise SystemExit(0 if summary["all_pass"] else 1)


if __name__ == "__main__":
    main()
