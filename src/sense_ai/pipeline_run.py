"""One-command pipeline: PDFs -> manifest -> extraction -> QA -> tiered records -> evidence crops -> report.

Determinism: records.jsonl contains no timestamps or machine paths, and the run id is derived from the
tool version, baseline hash and input SHA-256s, so the same inputs give the same records hash.
"""
from __future__ import annotations

import collections
import hashlib
import json
import time
from pathlib import Path

from .crops import write_crops
from .export import BASELINE, TOOL_VERSION, export_paper, make_run_id, write_jsonl
from .extraction import extract_document
from .manifest import build_manifest, manifest_to_dicts, sha256_file
from .records import validate_jsonl


def attach_crops(records: list[dict], crop_info: dict[int, dict]) -> None:
    for r in records:
        n = int(r["record_id"].rsplit("-Q", 1)[1])
        info = crop_info.get(n)
        if info:
            r["evidence"] = {k: info[k] for k in ("crop_files", "crop_method", "crop_quality", "crop_regions", "crop_pixels")}
            r["evidence"]["boundary_problems"] = info["boundary_problems"]


def _tree_hash(root: Path) -> str:
    h = hashlib.sha256()
    for p in sorted(Path(root).rglob("*.png")):
        h.update(str(p.relative_to(root)).encode())
        h.update(p.read_bytes())
    return h.hexdigest()


def run(input_dir: Path, out_dir: Path, zoom: float = 2.0, make_crops: bool = True) -> dict:
    t0 = time.time()
    input_dir, out_dir = Path(input_dir), Path(out_dir)
    out_dir.mkdir(parents=True, exist_ok=True)
    manifest = build_manifest(input_dir)
    path_by_sha = {}
    for p in sorted(input_dir.rglob("*.pdf")):
        path_by_sha.setdefault(sha256_file(p), p)
    man_dicts = manifest_to_dicts(manifest)
    (out_dir / "source_manifest.json").write_text(
        json.dumps({"schema": "source-manifest-1", "papers": man_dicts}, indent=2, ensure_ascii=False), encoding="utf-8")
    unique = [m for m in manifest if m.duplicate_of is None]
    run_id = make_run_id([m.sha256 for m in unique])
    all_records: list[dict] = []
    papers = []
    for m in sorted(unique, key=lambda m: (m.identity.exam_id or "", m.sha256)):
        pdf = path_by_sha[m.sha256]
        cache_file = out_dir / "extraction" / m.sha256[:16] / "questions.json"
        if cache_file.exists():
            ext = json.loads(cache_file.read_text(encoding="utf-8"))
        else:
            ext = extract_document(pdf, out_dir / "extraction" / m.sha256[:16], write_evidence=False)
        recs, verdict = export_paper(ext, next(d for d in man_dicts if d["sha256"] == m.sha256), run_id)
        boundary = 0
        if make_crops:
            info = write_crops(pdf, ext, out_dir / "crops", zoom)
            attach_crops(recs, info)
            boundary = sum(bool(v["boundary_problems"]) for v in info.values())
        all_records += recs
        tiers = collections.Counter(r["tier"] for r in recs)
        papers.append({
            "exam_id": m.identity.exam_id, "identity_status": m.identity.identity_status, "sha256": m.sha256,
            "filename": m.filenames[0], "pages": m.pages, "questions": len(recs), "tiers": dict(tiers),
            "key_alignment": verdict.key_alignment, "key_mismatched_questions": verdict.mismatched_questions,
            "key_notes": verdict.notes, "crop_boundary_problems": boundary,
            "answers_publishable": sum(r["answer_publishable"] for r in recs),
        })
    records_path = out_dir / "records.jsonl"
    records_sha = write_jsonl(all_records, records_path)
    validation = validate_jsonl(records_path)
    tiers = collections.Counter(r["tier"] for r in all_records)
    summary = {
        "schema": "run-manifest-1", "tool_version": TOOL_VERSION, "baseline": BASELINE, "run_id": run_id,
        "inputs": [{"sha256": m.sha256, "filenames": m.filenames, "exam_id": m.identity.exam_id} for m in manifest],
        "papers_processed": len(unique), "records": len(all_records), "records_sha256": records_sha,
        "crops_tree_sha256": _tree_hash(out_dir / "crops") if make_crops else None,
        "validation": {"invalid": validation["invalid"], "errors": validation["errors"][:5]},
        "tiers": dict(tiers), "papers": papers,
    }
    (out_dir / "run_manifest.json").write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    (out_dir / "QA_REPORT.md").write_text(_report_md(summary), encoding="utf-8")
    (out_dir / "run_log.txt").write_text(f"elapsed_seconds={time.time() - t0:.1f}\n", encoding="utf-8")
    return summary


def _report_md(s: dict) -> str:
    L = [f"# QA report (run {s['run_id']})", "",
         f"Tool {s['tool_version']} on baseline {s['baseline']['name']}. {s['papers_processed']} papers, {s['records']} records.",
         f"Schema validation: {s['validation']['invalid']} invalid records.", "",
         "Tiers: " + ", ".join(f"{k}={v}" for k, v in sorted(s["tiers"].items())) + ".",
         "T2 = passes every automated check; T1 = unverified text (show the crop); T0 = no reliable text; T3 = human verified (none yet).", "",
         "| Exam | Q | T0 | T1 | T2 | T3 | Answer key | Answers publishable | Crop boundary problems |", "|---|---|---|---|---|---|---|---|---|"]
    for p in s["papers"]:
        t = p["tiers"]
        L.append(f"| {p['exam_id']} | {p['questions']} | {t.get('T0', 0)} | {t.get('T1', 0)} | {t.get('T2', 0)} | {t.get('T3', 0)} | "
                 f"{p['key_alignment']} ({len(p['key_mismatched_questions'])} mismatches) | {p['answers_publishable']} | {p['crop_boundary_problems']} |")
    bad = [p for p in s["papers"] if p["key_alignment"] != "ALIGNED_TYPE_CHECK_PASSED" or p["identity_status"] != "FULL"]
    if bad:
        L += ["", "## Needs attention"]
        for p in bad:
            L.append(f"- {p['exam_id']} ({p['filename'][:50]}): key {p['key_alignment']}; identity {p['identity_status']}. "
                     + " ".join(p["key_notes"]))
    L += ["", "A passing check rules out one known failure class only. It is not proof the content is correct."]
    return "\n".join(L) + "\n"
