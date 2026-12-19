"""Usage: python scripts/build_source_manifest.py PDF_DIR --out source_manifest.json"""
import argparse
import json
from pathlib import Path

from sense_ai.manifest import build_manifest, manifest_to_dicts

ap = argparse.ArgumentParser()
ap.add_argument("pdf_dir", type=Path)
ap.add_argument("--out", type=Path, default=Path("source_manifest.json"))
a = ap.parse_args()
recs = build_manifest(a.pdf_dir)
a.out.write_text(json.dumps({"schema": "source-manifest-1", "papers": manifest_to_dicts(recs)}, indent=2), encoding="utf-8")
full = sum(r.identity.identity_status == "FULL" for r in recs)
print(f"{len(recs)} unique PDFs | exam identity FULL: {full} | needs confirmation: {len(recs) - full}")
for r in recs:
    eid = r.identity.exam_id or "?"
    print(f"  {r.sha256[:8]}  {eid:24} {r.identity.identity_status:9} {r.pages:3}p  {r.filenames[0][:50]}")
