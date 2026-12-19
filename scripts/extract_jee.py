from __future__ import annotations

import argparse
from pathlib import Path

from sense_ai.extraction import extract_document


def main() -> None:
    p = argparse.ArgumentParser(description="Source-faithful JEE PDF extraction")
    p.add_argument("pdf", type=Path)
    p.add_argument("--out", type=Path, default=None)
    p.add_argument("--no-evidence", action="store_true")
    p.add_argument("--visual-fallback", action="store_true", help="Run targeted Tesseract observations for REVIEW questions")
    args = p.parse_args()
    out = args.out or Path("artifacts/extracted") / args.pdf.stem
    result = extract_document(args.pdf, out, write_evidence=not args.no_evidence, visual_fallback=args.visual_fallback)
    print(f"PDF: {result['source']['filename']}")
    print(f"Pages: {result['source']['pages']}")
    print(f"Questions: {result['extraction']['question_count']}")
    print(f"Output: {out.resolve()}")


if __name__ == "__main__":
    main()
