"""Turn REV27.13 extraction output (questions.json) into sense.question.v1 records with trust tiers."""
from __future__ import annotations

import hashlib
import json
from dataclasses import asdict
from pathlib import Path

from .qa.checks import FAIL, PaperVerdict, check_key_type, evaluate_paper, evaluate_question, expects_options
from .records import SCHEMA_VERSION, answer_publishable, derive_tier, display_mode

TOOL_VERSION = "1.0.0a1"
BASELINE = {
    "name": "REV27.13",
    "archive_sha256": "3f4b1a4e450b8a2d8f3a6dc04f80abdc4b3325455f5f745984a3425325df5c08",
}


def make_run_id(input_shas: list[str]) -> str:
    """Deterministic: same tool version + baseline + inputs -> same run id."""
    h = hashlib.sha256()
    h.update(TOOL_VERSION.encode())
    h.update(BASELINE["archive_sha256"].encode())
    for s in sorted(input_shas):
        h.update(s.encode())
    return h.hexdigest()[:12]


def _answer_status(q: dict, key: str | None, verdict: PaperVerdict) -> str:
    if key is None:
        return "MISSING"
    if check_key_type(q, key).status == FAIL:
        return "TYPE_MISMATCH"
    if verdict.key_alignment == "SUSPECT":
        return "PAPER_SUSPECT"
    return "TYPE_OK"


def export_paper(extraction: dict, manifest_rec: dict | None, run_id: str) -> tuple[list[dict], PaperVerdict]:
    src = extraction["source"]
    sha = src["sha256"]
    ident = (manifest_rec or {}).get("identity") or {}
    keys = {int(e["question_number"]): str(e["answer"]) for e in extraction["answer_key"]["entries"]}
    verdict = evaluate_paper(extraction["questions"], extraction["answer_key"]["entries"])
    out = []
    for q in extraction["questions"]:
        n = q["question_number"]
        key = keys.get(n)
        results = evaluate_question(q, key)
        checks = [asdict(r) for r in results]
        a_status = _answer_status(q, key, verdict)
        tier, reasons = derive_tier(checks, a_status)
        out.append({
            "schema_version": SCHEMA_VERSION,
            "record_id": f"{sha[:16]}-Q{n:03d}",
            "exam": {
                "exam_id": ident.get("exam_id"), "year": ident.get("year"), "month": ident.get("month"),
                "day": ident.get("day"), "shift": ident.get("shift"),
                "identity_status": ident.get("identity_status", "UNKNOWN"),
            },
            "source": {
                "sha256": sha, "filename": src.get("filename"),
                "pages": [q["start_page"], q["end_page"]], "cross_page": bool(q.get("cross_page")),
                "anchor": {k: q["anchor"].get(k) for k in ("page", "x0", "y0")},
            },
            "content": {
                "type": q.get("type"),
                "stem_text": (q.get("text") or "").strip(),
                "options": [{"label": o.get("label"), "text": o.get("text", ""), "visual_only": bool(o.get("visual_only"))}
                            for o in q.get("options") or []],
                "text_origin": "native_pdf_text_linearization",
                "math_verified": False,
            },
            "answer": {
                "raw": key,
                "kind": "OPTION_INDEX" if expects_options(q) else "NUMERICAL",
                "status": a_status,
                "paper_key_alignment": verdict.key_alignment,
            },
            "features": {
                "formula_regions": len(q.get("formula_regions") or []) + len(q.get("math_evidence") or []),
                "has_figure": bool((q.get("visual") or {}).get("embedded_images") or (q.get("visual") or {}).get("visual_region_count")),
                "cross_page": bool(q.get("cross_page")),
                "visual_only_options": any(o.get("visual_only") for o in q.get("options") or []),
            },
            "checks": checks,
            "tier": tier,
            "tier_reasons": reasons,
            "display_mode": display_mode(tier),
            "answer_publishable": answer_publishable(tier, a_status),
            "evidence": {"crop_files": []},
            "extraction": {"baseline": BASELINE["name"], "tool_version": TOOL_VERSION, "run_id": run_id},
            "review": {"history": []},
        })
    return out, verdict


def write_jsonl(records: list[dict], path: Path) -> str:
    """Write records deterministically with POSIX newlines; return the SHA-256 of the file."""
    path = Path(path)
    path.parent.mkdir(parents=True, exist_ok=True)
    text = "".join(json.dumps(r, ensure_ascii=False, sort_keys=True) + "\n" for r in records)
    raw = text.encode("utf-8")
    path.write_bytes(raw)
    return hashlib.sha256(raw).hexdigest()
