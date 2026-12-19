from __future__ import annotations

import argparse
import hashlib
import json
import random
from pathlib import Path
from typing import Any

import fitz


def sha(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()[:16]


def crop_page(pdf: Path, page_no: int, bbox: list[float], out: Path, scale: float = 3.0) -> None:
    with fitz.open(pdf) as doc:
        page = doc[page_no - 1]
        rect = fitz.Rect(*bbox)
        rect = rect & page.rect
        pix = page.get_pixmap(matrix=fitz.Matrix(scale, scale), clip=rect, alpha=False)
        out.parent.mkdir(parents=True, exist_ok=True)
        pix.save(out)


def iter_questions(corpus_dir: Path):
    for p in sorted(corpus_dir.glob("*/questions.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        pdf_candidates = list(p.parent.glob("*.pdf"))
        # Corpus extraction directories do not normally contain PDFs. The PDF
        # path is supplied separately by the manifest when available.
        for q in data["questions"]:
            for idx, region in enumerate(q.get("math_evidence", [])):
                yield p.parent.name, q, idx, region, pdf_candidates[0] if pdf_candidates else None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pdf_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--limit", type=int, default=240)
    args = ap.parse_args()

    rng = random.Random(20260906)
    candidates = list(iter_questions(args.corpus))
    rng.shuffle(candidates)

    selected: list[tuple[Any, ...]] = []
    seen: set[str] = set()
    relation_quota = {"superscript": 40, "subscript": 30, "vertical_stack": 40}
    relation_counts = {k: 0 for k in relation_quota}

    for item in candidates:
        paper, q, idx, region, _ = item
        rels = {r["type"] for r in region.get("relations", [])}
        key = sha(f"{paper}:{q['question_number']}:{idx}:{region['bbox']}")
        if key in seen:
            continue
        wanted = any(relation_counts[r] < relation_quota[r] for r in rels if r in relation_quota)
        if wanted or len(selected) < 80:
            selected.append(item)
            seen.add(key)
            for r in rels & relation_quota.keys():
                if relation_counts[r] < relation_quota[r]:
                    relation_counts[r] += 1
        if len(selected) >= args.limit:
            break

    # Human-verified formula anchors. These are source-PDF visual regions, not
    # model-generated labels. They are the only cases eligible for accuracy scoring.
    gold = [
        ("gold_q1_seq", 1, 1, [73.5469, 79.59, 133.6742, 91.9688], r"a_1,a_2,a_3,\ldots"),
        ("gold_q1_eq1", 1, 1, [318.9727, 79.59, 366.4477, 92.7844], r"a_1a_5=28"),
        ("gold_q1_eq2", 1, 1, [388.1953, 79.59, 449.2758, 92.7844], r"a_2+a_4=29"),
        ("gold_q1_target", 1, 1, [476.9766, 79.9437, 487.1719, 91.9688], r"a_6"),
        ("gold_q11", 11, 2, [104.1797, 132.09, 251.6061, 154.2282], r"16((\sec^{-1}x)^2+(\cosec^{-1}x)^2)"),
        ("gold_q30_a", 30, 4, [409.4883, 383.7, 475.4260, 397.2844], r"5.3\times10^{-11}m"),
        ("gold_q30_b", 30, 4, [204.3516, 400.2, 275.8557, 413.7844], r"8.48\times10^{-10}m"),
    ]

    manifest: list[dict[str, Any]] = []
    root = args.out / "images"
    pdfs = list(args.pdf_dir.glob("*.pdf"))
    source_pdf = next(p for p in pdfs if "2025 (22 Jan Shift 1)" in p.name and "(2)" in p.name)
    for item_id, qn, page, bbox, gold_formula in gold:
        image = root / "gold" / f"{item_id}.png"
        crop_page(source_pdf, page, bbox, image)
        manifest.append({"id": item_id, "gold": True, "gold_formula": gold_formula, "paper": "2025-01-22 Shift 1", "question": qn, "page": page, "bbox": bbox, "image": str(image), "pdf": str(source_pdf)})

    # For corpus cases, locate source PDF by normalized paper name.
    pdfs = list(args.pdf_dir.glob("*.pdf"))
    for paper, q, idx, region, _ in selected:
        target = next((p for p in pdfs if p.stem == paper), None)
        if target is None:
            # Corpus folder names generally match PDF stems exactly.
            target = next((p for p in pdfs if p.stem.replace("(1)", "").strip() == paper.replace("(1)", "").strip()), None)
        if target is None:
            continue
        line_indices = [a["line_index"] for a in region.get("atoms", [])]
        page = q["source_lines"][min(line_indices)] ["page"] if line_indices else q["source_lines"][0]["page"]
        bbox = region["bbox"]
        image = root / "corpus" / f"{sha(paper+str(q['question_number'])+str(idx))}.png"
        crop_page(target, page, bbox, image)
        manifest.append({"id": image.stem, "gold": False, "paper": paper, "question": q["question_number"], "page": page, "bbox": bbox, "image": str(image), "pdf": str(target), "relations": [r["type"] for r in region.get("relations", [])], "native_text": region.get("text"), "native_hint": region.get("normalized_hint")})

    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    (args.out / "selection_stats.json").write_text(json.dumps({"count": len(manifest), "gold": sum(x["gold"] for x in manifest), "relation_quota": relation_quota, "relation_counts": relation_counts}, indent=2), encoding="utf-8")
    print(json.dumps({"count": len(manifest), "gold": sum(x["gold"] for x in manifest), "relation_counts": relation_counts}, indent=2))


if __name__ == "__main__":
    main()
