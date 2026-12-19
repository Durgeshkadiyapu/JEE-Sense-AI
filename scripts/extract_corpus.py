from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path

import fitz

from sense_ai.extraction import extract_document


def sha256(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for chunk in iter(lambda: f.read(1024 * 1024), b""):
            h.update(chunk)
    return h.hexdigest()


def content_fingerprint(path: Path) -> str:
    """Fingerprint rendered PDF content, not file bytes/metadata.

    MathonGo corpus contains duplicate PDFs with different filenames/bytes but
    identical rendered pages. SHA-256 alone therefore over-counts the corpus.
    A low-resolution page-render fingerprint is used only for corpus dedupe;
    source SHA-256 is still retained as immutable provenance for the selected
    representative file.
    """
    h = hashlib.sha256()
    with fitz.open(path) as doc:
        h.update(str(len(doc)).encode())
        for page in doc:
            r = page.rect
            h.update(f"{r.width:.3f},{r.height:.3f}".encode())
            pix = page.get_pixmap(matrix=fitz.Matrix(0.5, 0.5), alpha=False)
            h.update(pix.samples)
    return h.hexdigest()


def main() -> None:
    p = argparse.ArgumentParser(description="Extract every unique rendered-content JEE PDF in a directory")
    p.add_argument("input_dir", type=Path)
    p.add_argument("--out", type=Path, default=Path("artifacts/corpus_extracted"))
    p.add_argument("--no-evidence", action="store_true")
    args = p.parse_args()

    seen_bytes: set[str] = set()
    seen_content: set[str] = set()
    papers = []
    for pdf in sorted(args.input_dir.rglob("*.pdf")):
        digest = sha256(pdf)
        if digest in seen_bytes:
            continue
        seen_bytes.add(digest)
        content_digest = content_fingerprint(pdf)
        if content_digest in seen_content:
            continue
        seen_content.add(content_digest)
        out = args.out / pdf.stem
        result = extract_document(pdf, out, write_evidence=not args.no_evidence)
        if result["extraction"]["question_count"] == 0:
            continue
        papers.append({
            "filename": pdf.name,
            "sha256": digest,
            "content_fingerprint": content_digest,
            "pages": result["source"]["pages"],
            "questions": result["extraction"]["question_count"],
            "answer_key_complete": result["answer_key"]["complete"],
            "output": str(out),
        })

    summary = {
        "schema_version": "corpus-extraction-1.1",
        "dedupe_method": "sha256_then_rendered_page_fingerprint",
        "unique_papers": len(papers),
        "total_pages": sum(x["pages"] for x in papers),
        "total_questions": sum(x["questions"] for x in papers),
        "papers": papers,
    }
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "corpus_manifest.json").write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(summary, indent=2))


if __name__ == "__main__":
    main()
