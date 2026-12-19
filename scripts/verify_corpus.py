"""
Corpus Verification Script for JEE SENSE AI.
Verifies all 24 MathonGo examination papers against CORPUS_INVENTORY.csv with SHA-256 integrity checks.
"""

import os
import sys
import hashlib
import csv

sys.stdout.reconfigure(encoding='utf-8')

PROJECT_ROOT = os.path.abspath(os.path.join(os.path.dirname(__file__), ".."))
INVENTORY_PATH = os.path.join(PROJECT_ROOT, "data", "inventory", "CORPUS_INVENTORY.csv")
PAPERS_DIR = os.path.join(PROJECT_ROOT, "data", "papers")

def get_sha256(path: str) -> str:
    h = hashlib.sha256()
    with open(path, "rb") as f:
        while chunk := f.read(65536):
            h.update(chunk)
    return h.hexdigest()

def verify_corpus():
    print("=" * 80)
    print("JEE SENSE AI — 24-Paper Corpus Integrity Verification")
    print("=" * 80)
    
    if not os.path.exists(INVENTORY_PATH):
        print(f"[ERROR] Inventory not found at {INVENTORY_PATH}")
        sys.exit(1)
        
    rows = []
    with open(INVENTORY_PATH, encoding='utf-8') as f:
        reader = csv.DictReader(f)
        for r in reader:
            if r['exam_id'] != "PROJECT-ARCHITECTURE-DOC":
                rows.append(r)
                
    print(f"Total Examination Papers in Inventory: {len(rows)}\n")
    print(f"{'Exam ID':<24} | {'Year':<4} | {'Pages':<5} | {'Questions':<9} | {'Status':<10}")
    print("-" * 80)
    
    all_ok = True
    total_questions = 0
    total_pages = 0
    
    for r in rows:
        exam_id = r['exam_id']
        expected_sha = r['source_sha256']
        canonical_name = f"{exam_id.replace('-', '_')}.pdf"
        paper_path = os.path.join(PAPERS_DIR, canonical_name)
        
        if not os.path.exists(paper_path):
            print(f"{exam_id:<24} | {r['year']:<4} | {r['pdf_pages']:<5} | {r['actual_questions_in_pdf']:<9} | MISSING")
            all_ok = False
            continue
            
        file_sha = get_sha256(paper_path)
        if file_sha == expected_sha:
            status = "VERIFIED"
        else:
            status = "HASH_MISMATCH"
            all_ok = False
            
        q_count = int(r['actual_questions_in_pdf'])
        p_count = int(r['pdf_pages'])
        total_questions += q_count
        total_pages += p_count
        
        print(f"{exam_id:<24} | {r['year']:<4} | {p_count:<5} | {q_count:<9} | {status}")
        
    print("-" * 80)
    print(f"Total Pages: {total_pages} | Total Questions: {total_questions}")
    if all_ok:
        print("[SUCCESS] All 24 MathonGo examination papers are present and SHA-256 verified!")
    else:
        print("[FAILURE] Some papers failed verification.")
        sys.exit(1)

if __name__ == "__main__":
    verify_corpus()
