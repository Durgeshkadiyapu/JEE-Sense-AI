from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import fitz

Q_ANCHOR_RE = re.compile(r"\bQ\s*\d{1,3}\s*\.")
MOJIBAKE = ("ð", "Ã", "Â", "�")


def bbox_key(b):
    return tuple(round(float(x), 3) for x in b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("outputs", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path, default=Path("artifacts/adversarial_validation.json"))
    a = ap.parse_args()
    m = json.loads(a.manifest.read_text(encoding="utf8"))
    rows = []
    errors = []
    warnings = []
    image_owners = defaultdict(list)
    total = 0
    for item in m["papers"]:
        pdf = a.corpus / item["filename"]
        od = a.outputs / pdf.stem / "questions.json"
        if not od.exists():
            errors.append((pdf.name, "MISSING_OUTPUT"))
            continue
        d = json.loads(od.read_text(encoding="utf8"))
        qs = d["questions"]
        total += len(qs)
        doc = fitz.open(pdf)
        if len(qs) != item["questions"]:
            errors.append((pdf.name, "QUESTION_COUNT", len(qs), item["questions"]))
        if d["source"]["pages"] != item["pages"]:
            errors.append((pdf.name, "PAGE_COUNT", d["source"]["pages"], item["pages"]))
        if [q["question_number"] for q in qs] != list(range(1, item["questions"] + 1)):
            errors.append((pdf.name, "NON_MONOTONIC_NUMBERING"))
        for q in qs:
            n = q["question_number"]
            pages = {l["page"] for l in q["source_lines"]}
            if pages and (min(pages) != q["start_page"] or max(pages) > q["end_page"]):
                errors.append((pdf.name, n, "SOURCE_PAGE_RANGE"))
            if q["end_page"] > item["pages"]:
                errors.append((pdf.name, n, "END_AFTER_DOCUMENT"))
            if any(mk in q["text"] for mk in MOJIBAKE):
                errors.append((pdf.name, n, "MOJIBAKE"))
            t = q["text"].replace(f"Q{n}.", "", 1)
            if Q_ANCHOR_RE.search(t):
                errors.append((pdf.name, n, "QUESTION_ANCHOR_LEAK"))
            labels = [o["label"] for o in q["options"]]
            if len(labels) == 4 and labels != ["1", "2", "3", "4"]:
                errors.append((pdf.name, n, "OPTION_LABELS"))
            for o in q["options"]:
                if Q_ANCHOR_RE.search(o["text"]):
                    errors.append((pdf.name, n, "OPTION_ANCHOR_LEAK", o["label"]))
            for im in q["visual"]["images"]:
                image_owners[(im.get("page"), im.get("xref"), bbox_key(im["bbox"]))].append(
                    (pdf.name, n)
                )
        rows.append({"paper": pdf.name, "questions": len(qs)})
        doc.close()
    for key, owners in image_owners.items():
        if len(owners) > 1:
            errors.append(("IMAGE_MULTIPLE_OWNERS", key, owners))
    report = {
        "papers": len(rows),
        "questions": total,
        "errors": errors,
        "warnings": warnings,
        "all_pass": not errors,
    }
    a.out.parent.mkdir(parents=True, exist_ok=True)
    a.out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    raise SystemExit(0 if not errors else 1)


if __name__ == "__main__":
    main()
