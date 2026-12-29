from __future__ import annotations

import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

import fitz

from sense_ai.extraction.pipeline import extract_document

VISUAL_CUE = re.compile(
    r"\b(as shown(?: in (?:the )?figure)?|shown (?:in|below) (?:the )?figure|given (?:in|below) (?:the )?figure|diagram (?:shown|given) (?:below|above)?)\b",
    re.IGNORECASE,
)


def bbox_key(b):
    return tuple(round(float(x), 3) for x in b)


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("manifest", type=Path)
    ap.add_argument("--out", type=Path, default=Path("artifacts/adversarial_validation.json"))
    a = ap.parse_args()
    manifest = json.loads(a.manifest.read_text(encoding="utf8"))
    rows = []
    errors = []
    warnings = []
    for item in manifest["papers"]:
        pdf = a.corpus / item["filename"]
        out = Path("artifacts/adversarial_tmp") / pdf.stem
        result = extract_document(pdf, out, write_evidence=False)
        qs = result["questions"]
        doc = fitz.open(pdf)
        seen = defaultdict(list)
        for q in qs:
            n = q["question_number"]
            if q["end_page"] > item["pages"]:
                errors.append((pdf.name, n, "END_AFTER_DOCUMENT"))
            for im in q["visual"]["images"]:
                seen[(im.get("page"), im.get("xref"), bbox_key(im["bbox"]))].append(n)
            if (
                VISUAL_CUE.search(q["text"])
                and not q["visual"]["images"]
                and not q["visual"].get("regions")
            ):
                warnings.append((pdf.name, n, "VISUAL_CUE_WITHOUT_ASSET"))
            if n < len(qs):
                nxt = qs[n]
                if nxt["start_page"] > q["end_page"]:
                    page = doc[nxt["start_page"] - 1]
                    pre = []
                    for im in page.get_image_info(xrefs=True):
                        rects = page.get_image_rects(im["xref"])
                        if (
                            rects
                            and rects[0].y1 <= nxt["anchor"]["y0"]
                            and rects[0].y1 - rects[0].y0 >= 25
                        ):
                            pre.append(im["xref"])
                    if pre:
                        warnings.append((pdf.name, n, "POTENTIAL_LOST_PRE_ANCHOR_IMAGE", pre))
        for key, owners in seen.items():
            if len(owners) > 1:
                errors.append((pdf.name, owners, "IMAGE_ASSIGNED_TO_MULTIPLE_QUESTIONS", key))
        rows.append({"paper": pdf.name, "questions": len(qs)})
        doc.close()
    report = {
        "papers": len(rows),
        "questions": sum(r["questions"] for r in rows),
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
