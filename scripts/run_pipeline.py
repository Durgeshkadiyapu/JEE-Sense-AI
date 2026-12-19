"""
JEE SENSE AI — Production Pipeline CLI Entrypoint.
Executes the forensic extraction pipeline on one or more question papers.
"""

from __future__ import annotations

import argparse
import os
import shutil
import sys
import tempfile
from pathlib import Path

sys.stdout.reconfigure(encoding='utf-8')

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT / "src"))

from sense_ai.pipeline_run import run


def main():
    parser = argparse.ArgumentParser(
        description="JEE SENSE AI — Extraction Pipeline Runner",
        formatter_class=argparse.ArgumentDefaultsHelpFormatter,
    )
    group = parser.add_mutually_exclusive_group(required=True)
    group.add_argument("--pdf", type=Path, help="Path to a single JEE Main PDF")
    group.add_argument("--all", action="store_true", help="Process all 24 papers in data/papers/")
    
    parser.add_argument("--out", type=Path, default=PROJECT_ROOT / "output", help="Output directory")
    parser.add_argument("--no-crops", action="store_true", help="Skip PNG visual evidence crops for speed")
    parser.add_argument("--zoom", type=float, default=2.0, help="Resolution scale factor for visual crops")
    
    args = parser.parse_args()
    
    out_dir = args.out.resolve()
    out_dir.mkdir(parents=True, exist_ok=True)
    
    if args.all:
        papers_dir = PROJECT_ROOT / "data" / "papers"
        if not papers_dir.exists():
            print(f"[ERROR] Papers directory not found at {papers_dir}")
            sys.exit(1)
        print(f"Running JEE SENSE AI Extraction on all papers in {papers_dir}...")
        report = run(papers_dir, out_dir, zoom=args.zoom, make_crops=not args.no_crops)
    else:
        pdf_path = args.pdf.resolve()
        if not pdf_path.exists():
            print(f"[ERROR] PDF not found at {pdf_path}")
            sys.exit(1)
            
        with tempfile.TemporaryDirectory() as tmpdir:
            tmp_pdf = Path(tmpdir) / pdf_path.name
            shutil.copy2(pdf_path, tmp_pdf)
            print(f"Running JEE SENSE AI Extraction on {pdf_path.name}...")
            report = run(Path(tmpdir), out_dir, zoom=args.zoom, make_crops=not args.no_crops)
            
    print("\n" + "=" * 60)
    print("EXTRACTION SUMMARY")
    print("=" * 60)
    for k, v in report.items():
        if isinstance(v, (int, str, float, bool)):
            print(f"  {k:<20}: {v}")
    print(f"\nOutputs generated in: {out_dir}")


if __name__ == "__main__":
    main()
