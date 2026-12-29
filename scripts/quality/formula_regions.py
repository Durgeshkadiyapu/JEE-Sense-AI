from __future__ import annotations

import argparse
import json
from pathlib import Path

from sense_ai.domain.math.detection import (
    DetectionBox,
    PDFExtractKitMFDProvider,
    detect_line_formula_regions,
    match_boxes,
    render_page,
)


def norm(s: str) -> str:
    return s.replace(" (1)", "").replace(" (2)", "").replace(" (3)", "").replace(" (4)", "")


def find_pdf(pdf_dir: Path, folder: str) -> Path | None:
    target = norm(folder)
    for p in pdf_dir.glob("*.pdf"):
        if norm(p.stem) == target:
            return p
    for p in pdf_dir.glob("*.pdf"):
        if target in norm(p.stem) or norm(p.stem) in target:
            return p
    return None


def load_native(qfile: Path) -> dict[int, list[DetectionBox]]:
    data = json.loads(qfile.read_text(encoding="utf-8"))
    by_page: dict[int, list[DetectionBox]] = {}
    for q in data.get("questions", []):
        for line in q.get("source_lines", []):

            class C:
                pass

            class L:
                pass

            obj = L()
            obj.page = line["page"]
            obj.characters = []
            for c in line.get("characters", []):
                ch = C()
                ch.char = c["char"]
                ch.x0 = c["x0"]
                ch.y0 = c["y0"]
                ch.x1 = c["x1"]
                ch.y1 = c["y1"]
                obj.characters.append(ch)
            regs = detect_line_formula_regions(obj, int(obj.page), int(line.get("line_index", 0)))
            for r in regs:
                by_page.setdefault(r.page, []).append(
                    DetectionBox(
                        r.page,
                        r.bbox,
                        r.score,
                        "formula",
                        "native_geometry",
                        {"text": r.text, "reasons": list(r.reasons)},
                    )
                )
    # de-duplicate exact/near-identical native candidates by IoU.
    for p, boxes in list(by_page.items()):
        keep = []
        for b in sorted(boxes, key=lambda x: (x.bbox[1], x.bbox[0])):
            if any(
                __import__("sense_ai.domain.math.detection.mfd", fromlist=["iou"]).iou(
                    b.bbox, k.bbox
                )
                >= 0.85
                for k in keep
            ):
                continue
            keep.append(b)
        by_page[p] = keep
    return by_page


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pdf_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--weights", type=Path)
    ap.add_argument("--scale", type=float, default=2.0)
    ap.add_argument("--conf", type=float, default=0.25)
    ap.add_argument("--iou", type=float, default=0.5)
    ap.add_argument("--max-pages", type=int, default=0)
    args = ap.parse_args()
    args.out.mkdir(parents=True, exist_ok=True)
    status = {
        "provider": "pdf_extract_kit_mfd",
        "requested_weights": str(args.weights) if args.weights else None,
        "available": False,
        "reason": None,
    }
    provider = None
    if not args.weights:
        status["reason"] = "weights_not_supplied"
    elif not args.weights.exists():
        status["reason"] = "weights_missing"
    else:
        try:
            provider = PDFExtractKitMFDProvider(args.weights, conf=args.conf, iou=args.iou)
            status["available"] = True
        except (ImportError, OSError, ValueError, RuntimeError) as e:
            status["reason"] = f"{type(e).__name__}: {e}"
    rows = []
    totals = {
        "papers": 0,
        "pages": 0,
        "native_regions": 0,
        "mfd_regions": 0,
        "matched": 0,
        "native_only": 0,
        "mfd_only": 0,
    }
    rendered = 0
    for qfile in sorted(args.corpus.glob("*/questions.json")):
        if qfile.parent.name == "Sense_AI_GPT_Astra_6_Master_Handoff":
            continue
        pdf = find_pdf(args.pdf_dir, qfile.parent.name)
        if not pdf:
            continue
        native = load_native(qfile)
        totals["papers"] += 1
        with __import__("fitz").open(pdf) as doc:
            pages = min(len(doc), args.max_pages) if args.max_pages else len(doc)
        totals["pages"] += pages
        for page_no in range(1, pages + 1):
            nb = native.get(page_no, [])
            totals["native_regions"] += len(nb)
            mfd = []
            if provider:
                img = args.out / "page_images" / qfile.parent.name / f"{page_no:04d}.png"
                rect = render_page(pdf, page_no, img, scale=args.scale)
                mfd = provider.detect_page(img, page_no, rect, args.scale)
                totals["mfd_regions"] += len(mfd)
                matches = match_boxes(mfd, nb, iou_threshold=0.20)
                totals["matched"] += len(matches)
                totals["native_only"] += max(0, len(nb) - len(matches))
                totals["mfd_only"] += max(0, len(mfd) - len(matches))
                rows.append(
                    {
                        "paper": qfile.parent.name,
                        "page": page_no,
                        "native": len(nb),
                        "mfd": len(mfd),
                        "matched": len(matches),
                        "matches": [m.__dict__ for m in matches],
                    }
                )
            elif page_no <= 2 and rendered < 2:
                # No model inference: record only the fact that native audit is available.
                rendered += 1
    if status["available"]:
        status["note"] = "Agreement is shadow comparison, not ground-truth accuracy."
    else:
        status["note"] = (
            "External MFD was not executed. No accuracy or agreement number is inferred from native-only results."
        )
    report = {"status": status, "totals": totals, "rows": rows}
    (args.out / "mfd_detection_gate.json").write_text(
        json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps({"status": status, "totals": totals}, indent=2))


if __name__ == "__main__":
    main()
