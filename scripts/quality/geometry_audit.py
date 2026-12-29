from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import fitz

from sense_ai.extraction.geometry_sanity import analyze_page_geometry


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def analyze(pdf: Path) -> dict:
    pages = []
    with fitz.open(pdf) as doc:
        for page_no, page in enumerate(doc, 1):
            pages.append(
                analyze_page_geometry(
                    page.get_text("rawdict"), page.rect.width, page.rect.height, page_no
                )
            )
    repairs = sum(p["invalid_count"] for p in pages)
    return {
        "pdf": pdf.name,
        "sha256": sha256(pdf),
        "page_count": len(pages),
        "invalid_geometry_records": repairs,
        "pages_with_invalid_geometry": sum(p["invalid_count"] > 0 for p in pages),
        "pages": pages,
        "mode": "shadow_only_no_evidence_mutation",
    }


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("pdf", type=Path)
    ap.add_argument("out", type=Path)
    args = ap.parse_args()
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(
        json.dumps(analyze(args.pdf), ensure_ascii=False, indent=2), encoding="utf-8"
    )


if __name__ == "__main__":
    main()
