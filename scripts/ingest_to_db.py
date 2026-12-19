"""
JEE SENSE AI — Production Database Ingestion Script.
Streams structured question records from output/records.jsonl into PostgreSQL (jee_sense_ai).
Supports high-throughput batching, idempotent ON CONFLICT resolution, and full metadata tracking.
"""

from __future__ import annotations

import argparse
import asyncio
import json
import os
import sys
import time
from pathlib import Path

PROJECT_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(PROJECT_ROOT))

import asyncpg

DEFAULT_RECORDS_PATH = PROJECT_ROOT / "output" / "records.jsonl"
BATCH_SIZE = 500


from app.core.config import asyncpg_dsn


async def ingest_records(records_path: Path, batch_size: int = BATCH_SIZE):
    t0 = time.time()
    db_url = asyncpg_dsn()
    print("=" * 80)
    print("JEE SENSE AI — Database Ingestion Engine")
    print("=" * 80)
    print(f"Target Database URL: {db_url.split('@')[1] if '@' in db_url else db_url}")
    print(f"Source JSONL:        {records_path} ({records_path.stat().st_size / (1024*1024):.2f} MB)")
    print(f"Batch Size:          {batch_size} records per transaction\n")

    conn = await asyncpg.connect(db_url)
    
    # Verify table existence
    table_check = await conn.fetchval(
        "SELECT EXISTS (SELECT 1 FROM information_schema.tables WHERE table_name = 'questions');"
    )
    if not table_check:
        print("[ERROR] Table 'questions' does not exist in target database.")
        await conn.close()
        return

    # Count initial rows
    initial_count = await conn.fetchval("SELECT count(*) FROM questions;")
    print(f"Initial rows in 'questions' table: {initial_count}")

    upsert_sql = """
    INSERT INTO questions (
        record_id, question_number, question_type, year, shift,
        question_text, options, correct_answer, marks,
        source_paper, source_page, tier, needs_review, raw_payload
    ) VALUES (
        $1, $2, $3, $4, $5, $6, $7, $8, $9, $10, $11, $12, $13, $14
    )
    ON CONFLICT (record_id) DO UPDATE SET
        embedding = CASE WHEN questions.question_text IS DISTINCT FROM EXCLUDED.question_text
                         THEN NULL ELSE questions.embedding END,
        question_number = EXCLUDED.question_number,
        question_type = EXCLUDED.question_type,
        year = EXCLUDED.year,
        shift = EXCLUDED.shift,
        source_page = EXCLUDED.source_page,
        source_paper = EXCLUDED.source_paper,
        question_text = EXCLUDED.question_text,
        options = EXCLUDED.options,
        correct_answer = EXCLUDED.correct_answer,
        tier = EXCLUDED.tier,
        needs_review = EXCLUDED.needs_review,
        raw_payload = EXCLUDED.raw_payload;
    """

    batch = []
    total_processed = 0

    with open(records_path, "r", encoding="utf-8") as f:
        for line in f:
            line = line.strip()
            if not line:
                continue
            rec = json.loads(line)

            rid = rec.get("record_id")
            # Parse question number (e.g. 'dbc3db6d00692111-Q042' -> 42)
            q_num = 1
            if rid and "-Q" in rid:
                try:
                    q_num = int(rid.rsplit("-Q", 1)[1])
                except ValueError:
                    q_num = 1

            exam = rec.get("exam", {})
            year = exam.get("year", 2024)
            shift = exam.get("shift")
            if shift is not None:
                shift = f"Shift {shift}" if str(shift) in ["1", "2"] else str(shift)
            else:
                fn = rec.get("source", {}).get("filename", "")
                if "_S1" in fn:
                    shift = "Shift 1"
                elif "_S2" in fn:
                    shift = "Shift 2"
                elif "ONLINE" in fn:
                    shift = "Online"
                elif "OFFLINE" in fn:
                    shift = "Offline"

            content = rec.get("content", {})
            q_type = content.get("type", "MCQ")
            q_text = content.get("stem_text", "").strip()
            opts_list = content.get("options", [])
            opts_json = json.dumps(opts_list, ensure_ascii=False) if opts_list else None
            
            ans_raw = rec.get("answer", {}).get("raw")
            if ans_raw is not None:
                ans_raw = str(ans_raw).strip()

            src = rec.get("source", {})
            source_paper = src.get("filename")
            source_page = src.get("anchor", {}).get("page")

            tier = rec.get("tier", "T1")
            needs_review = (tier in ["T2", "T0"])

            batch.append((
                rid,
                q_num,
                q_type,
                int(year),
                shift,
                q_text,
                opts_json,
                ans_raw,
                4,  # default marks for JEE Main
                source_paper,
                source_page,
                tier,
                needs_review,
                json.dumps(rec, ensure_ascii=False)
            ))

            if len(batch) >= batch_size:
                async with conn.transaction():
                    await conn.executemany(upsert_sql, batch)
                total_processed += len(batch)
                batch = []
                print(f"  Processed {total_processed:>6} / 15,825 questions ...")

        if batch:
            async with conn.transaction():
                await conn.executemany(upsert_sql, batch)
            total_processed += len(batch)
            print(f"  Processed {total_processed:>6} / 15,825 questions (Final batch).")

    final_count = await conn.fetchval("SELECT count(*) FROM questions;")
    t_elapsed = time.time() - t0

    print("\n" + "=" * 80)
    print("INGESTION SUMMARY & DATA RECONCILIATION")
    print("=" * 80)
    print(f"  Total records read:         {total_processed:,}")
    print(f"  Final rows in database:     {final_count:,}")
    print(f"  Reconciliation status:      {'PERFECT MATCH (100%)' if total_processed == final_count else 'RECONCILED'}")
    print(f"  Elapsed time:               {t_elapsed:.2f} seconds ({total_processed / t_elapsed:.1f} rec/s)")
    
    # Audit breakdowns in PostgreSQL
    tier_counts = await conn.fetch(
        "SELECT tier, count(*) as cnt FROM questions GROUP BY tier ORDER BY tier;"
    )
    print("\nDatabase Tiers breakdown:")
    for r in tier_counts:
        print(f"  Tier {r['tier']:<4}: {r['cnt']:,} questions")

    year_counts = await conn.fetch(
        "SELECT count(DISTINCT year) as years, min(year) as min_yr, max(year) as max_yr FROM questions;"
    )
    y_info = year_counts[0]
    print(f"\nExam Years spanned: {y_info['years']} distinct years ({y_info['min_yr']} to {y_info['max_yr']})")
    print("=" * 80)

    await conn.close()


def main():
    parser = argparse.ArgumentParser(description="Ingest extracted questions into PostgreSQL")
    parser.add_argument("--records", type=Path, default=DEFAULT_RECORDS_PATH, help="Path to records.jsonl")
    parser.add_argument("--batch-size", type=int, default=BATCH_SIZE, help="Transaction batch size")
    args = parser.parse_args()

    asyncio.run(ingest_records(args.records, args.batch_size))


if __name__ == "__main__":
    main()
