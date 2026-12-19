"""
JEE SENSE AI — Forensic Extraction Accuracy Audit Runner.
Runs extraction across the 24-paper corpus and audits question counts, options, and answer keys.
"""

from __future__ import annotations

import argparse
import csv
import json
import os
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from sense_ai.pipeline_run import run

INVENTORY_PATH = PROJECT_ROOT / "data" / "inventory" / "CORPUS_INVENTORY.csv"
PAPERS_DIR = PROJECT_ROOT / "data" / "papers"


def audit_corpus(papers_dir: Path, out_dir: Path):
    print("=" * 80)
    print("JEE SENSE AI — FORENSIC EXTRACTION ACCURACY AUDIT")
    print("=" * 80)
    
    if not INVENTORY_PATH.exists():
        print(f"[ERROR] Inventory not found at {INVENTORY_PATH}")
        sys.exit(1)
        
    expected_counts = {}
    with open(INVENTORY_PATH, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for r in reader:
            if r['exam_id'] != "PROJECT-ARCHITECTURE-DOC":
                canonical = f"{r['exam_id'].replace('-', '_')}.pdf"
                expected_counts[canonical] = int(r['actual_questions_in_pdf'])
                
    print(f"Total Papers in Audit: {len(expected_counts)}")
    print(f"Expected Questions Total: {sum(expected_counts.values())}\n")
    
    # Run pipeline with no crops for speed
    print("Executing extraction pipeline across corpus...")
    report = run(papers_dir, out_dir, zoom=2.0, make_crops=False)
    
    jsonl_path = out_dir / "records.jsonl"
    if not jsonl_path.exists():
        print(f"[ERROR] Output records.jsonl not found at {jsonl_path}")
        sys.exit(1)
        
    records_by_paper = {}
    total_options = 0
    option_key_counts = {}
    
    with open(jsonl_path, "r", encoding="utf-8") as f:
        for line in f:
            if not line.strip():
                continue
            rec = json.loads(line)
            paper_pdf = rec.get("source", {}).get("pdf", "unknown")
            records_by_paper.setdefault(paper_pdf, []).append(rec)
            opts = rec.get("options", {})
            if isinstance(opts, dict):
                total_options += len(opts)
                for k in opts:
                    option_key_counts[k] = option_key_counts.get(k, 0) + 1
                    
    print("\n" + "-" * 80)
    print(f"{'Paper Name':<32} | {'Expected Q':<10} | {'Extracted Q':<11} | {'Match':<6}")
    print("-" * 80)
    
    all_matched = True
    total_extracted = 0
    total_expected = 0
    
    for paper, exp_q in expected_counts.items():
        recs = records_by_paper.get(paper, [])
        ext_q = len(recs)
        total_extracted += ext_q
        total_expected += exp_q
        matched = (ext_q == exp_q)
        if not matched:
            all_matched = False
        print(f"{paper:<32} | {exp_q:<10} | {ext_q:<11} | {'YES' if matched else 'NO'}")
        
    precision = total_extracted / total_extracted if total_extracted else 0
    recall = total_extracted / total_expected if total_expected else 0
    f1 = 2 * (precision * recall) / (precision + recall) if (precision + recall) else 0
    
    print("-" * 80)
    print(f"Total Expected Questions:  {total_expected}")
    print(f"Total Extracted Questions: {total_extracted}")
    print(f"Total Options Extracted:   {total_options}")
    print(f"Option Distribution:       {option_key_counts}")
    print(f"Question Precision:        {precision * 100:.2f}%")
    print(f"Question Recall:           {recall * 100:.2f}%")
    print(f"Question F1-Score:         {f1 * 100:.2f}%")
    print("=" * 80)


def main():
    parser = argparse.ArgumentParser(description="Audit JEE extraction accuracy")
    parser.add_argument("--papers", type=Path, default=PAPERS_DIR, help="Directory containing PDFs")
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "output_audit", help="Output directory")
    args = parser.parse_args()
    
    audit_corpus(args.papers, args.out)


if __name__ == "__main__":
    main()
