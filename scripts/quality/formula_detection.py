from __future__ import annotations

import argparse
import hashlib
import json
from pathlib import Path
from typing import Any

from sense_ai.domain.math.detection import detect_line_formula_regions, render_formula_crop


def norm_stem(s: str) -> str:
    return s.replace(" (1)", "").replace(" (2)", "").replace(" (3)", "").replace(" (4)", "")


def find_pdf(pdf_dir: Path, folder_name: str) -> Path | None:
    candidates = list(pdf_dir.glob("*.pdf"))
    target = norm_stem(folder_name)
    for p in candidates:
        if norm_stem(p.stem) == target:
            return p
    for p in candidates:
        if target in norm_stem(p.stem) or norm_stem(p.stem) in target:
            return p
    return None


def main() -> None:
    ap = argparse.ArgumentParser()
    ap.add_argument("corpus", type=Path)
    ap.add_argument("pdf_dir", type=Path)
    ap.add_argument("out", type=Path)
    ap.add_argument("--render", action="store_true")
    ap.add_argument("--max-per-question", type=int, default=20)
    ap.add_argument("--render-limit", type=int, default=0)
    args = ap.parse_args()

    rows: list[dict[str, Any]] = []
    rendered = 0
    totals = {"papers": 0, "questions": 0, "regions": 0, "valid_crops": 0, "invalid_crops": 0}
    for qfile in sorted(args.corpus.glob("*/questions.json")):
        if qfile.parent.name == "Sense_AI_GPT_Astra_6_Master_Handoff":
            continue
        pdf = find_pdf(args.pdf_dir, qfile.parent.name)
        if pdf is None:
            continue
        data = json.loads(qfile.read_text(encoding="utf-8"))
        totals["papers"] += 1
        totals["questions"] += len(data.get("questions", []))
        for q in data.get("questions", []):
            regions = []
            source_lines = q.get("source_lines", [])
            for line_index, line_data in enumerate(source_lines):

                class C:
                    pass

                class L:
                    pass

                line = L()
                line.page = line_data["page"]
                line.characters = []
                for c in line_data.get("characters", []):
                    ch = C()
                    ch.char = c["char"]
                    ch.x0 = c["x0"]
                    ch.y0 = c["y0"]
                    ch.x1 = c["x1"]
                    ch.y1 = c["y1"]
                    line.characters.append(ch)
                regions.extend(detect_line_formula_regions(line, int(line.page), line_index))
            regions = regions[: args.max_per_question]
            for idx, region in enumerate(regions):
                crop_path = None
                validation = None
                if args.render and (args.render_limit <= 0 or rendered < args.render_limit):
                    key = hashlib.sha256(
                        f"{qfile.parent.name}:{q['question_number']}:{idx}:{region.bbox}".encode()
                    ).hexdigest()[:16]
                    crop_path = args.out / "crops" / f"{key}.png"
                    validation = render_formula_crop(pdf, region.page, region.bbox, crop_path)
                    totals["valid_crops" if validation.valid else "invalid_crops"] += 1
                    rendered += 1
                totals["regions"] += 1
                rows.append(
                    {
                        "paper": qfile.parent.name,
                        "question": q["question_number"],
                        "region_index": idx,
                        "region": region.to_dict(),
                        "crop": str(crop_path) if crop_path else None,
                        "crop_validation": validation.to_dict() if validation else None,
                    }
                )
    args.out.mkdir(parents=True, exist_ok=True)
    (args.out / "formula_detection_gate.json").write_text(
        json.dumps({"totals": totals, "rows": rows}, ensure_ascii=False, indent=2), encoding="utf-8"
    )
    print(json.dumps(totals, indent=2))


if __name__ == "__main__":
    main()
