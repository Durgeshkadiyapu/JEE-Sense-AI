"""Read-only local bank audit. Run from the project root with the project interpreter."""
import hashlib
import json
import subprocess
import sys
from collections import Counter, defaultdict
from pathlib import Path

ROOT = Path.cwd()
sys.path.insert(0, str(ROOT))
from app.api.v1.endpoints import mock

def digest(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()

def read(path):
    return json.loads(path.read_text(encoding="utf8"))

def unique(rows):
    result = {}
    for row in rows:
        rid = row["record_id"]
        if rid in result:
            raise ValueError(f"Duplicate occurrence {rid}")
        result[rid] = row
    return result

def lines(path):
    with path.open(encoding="utf8") as f:
        yield from map(json.loads, f)

def audit():
    bank = mock.BANK
    out = bank.parent
    manifest = read(out/"run_manifest.json")
    legacy = unique(lines(out/"records.jsonl"))
    held = unique(lines(bank/"held.jsonl"))
    candidates = unique(mock.source_rows())
    approved = mock.catalog()
    chapters, labels = mock.reviewed_chapters(approved)
    april = unique(lines(bank/"april2026/extracted.jsonl"))
    old = candidates.keys() - april.keys()
    if old & held.keys() or old | held.keys() != legacy.keys() or legacy.keys() & april.keys():
        raise ValueError("Candidate/hold partition mismatch")
    decisions = {}
    batches = sorted((bank/"reviews").glob("question-review-batch-*.json"))
    for batch in batches:
        decisions.update(read(batch))
    inputs = [out/"records.jsonl",out/"run_manifest.json",bank/"held.jsonl",bank/"validated.jsonl",
              bank/"april2026/extracted.jsonl",bank/"chapter_index.jsonl", ROOT/"scripts/syllabus_seed.json",*batches]
    hashes = {p.relative_to(ROOT).as_posix():digest(p) for p in inputs}
    papers = defaultdict(Counter)
    counts = defaultdict(Counter)
    years = Counter()
    warnings = []
    for rid in sorted(legacy.keys() | april.keys()):
        row = candidates.get(rid)
        parser = "legacy" if rid in legacy else "april_inline"
        source = legacy[rid]["source"]["sha256"] if rid in legacy else row["paper_sha256"]
        if row and source != row["paper_sha256"]:
            raise ValueError(f"Source mismatch {rid}")
        if rid in legacy:
            years[legacy[rid]["source"]["filename"][8:12]] += 1
        if rid in held:
            status = "extraction_hold"
        elif rid in approved:
            status = "approved"
            mock.checked_image(row)
            if rid in legacy and legacy[rid]["answer"]["paper_key_alignment"] == "SUSPECT":
                warnings.append(rid)
        else:
            status = decisions.get(rid, {}).get("status","unreviewed")
            if status == "approved":
                status = "excluded_after_review"
        papers[source][status] += 1
        counts[parser][status] += 1
    def capacity(pool):
        cells = Counter((approved[i]["subject"],approved[i]["type"]) for i in pool)
        return {s:{k:cells[s,k] for k in ("MCQ","NUMERICAL")} for s in mock.SUBJECTS}
    return dict(head=subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip(),
        local_mock_sha256=digest(Path(mock.__file__)),legacy_run=manifest["run_id"],
        baseline=manifest["baseline"]["name"],legacy_manifest_matches=manifest["records_sha256"]==digest(out/"records.jsonl"),
        legacy_records=len(legacy),legacy_by_year=years,extracted=len(legacy)+len(april),
        candidates=len(candidates),approved=len(approved),distinct_approved_rgb=len({r["pixel_sha256"] for r in approved.values()}),
        verified_labels=len(labels),papers=len(papers),counts=counts,approved_capacity=capacity(approved),
        chapter_verified_capacity=capacity(labels),historic_paper_warning_count=len(warnings),
        historic_paper_warning_ids=warnings,orphan_decisions=sorted(decisions.keys()-candidates.keys()),
        pre_candidate_holds=Counter(v["reason"] for v in held.values()),by_paper=papers,input_hashes=hashes)

if __name__ == "__main__":
    print(json.dumps(audit(),indent=2,sort_keys=True))
