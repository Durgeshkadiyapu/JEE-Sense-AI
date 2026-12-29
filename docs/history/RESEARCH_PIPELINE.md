# Earlier research database and PDF audit

These procedures describe the original research corpus. Use a separate database and working directory for a rebuild. The preview needs none of these steps. Only run import or repair tools on data you can use and have backed up.

## Rebuild the local question bank

From the repository root, point DATABASE_URL at a new PostgreSQL 16 database using
the postgresql+asyncpg driver. Put the extracted corpus in output/records.jsonl.
With the locked Python dependencies installed, run the following commands.

~~~sh
python -m alembic upgrade head
python -m scripts.seed_catalog
python -m scripts.ingest_to_db
python -m scripts.classify_and_score
python -m scripts.generate_embeddings
~~~

The catalog preserves the numeric identifiers used by the classifier. The importer
matches source records by record_id. PostgreSQL maintains the full-text index when
question text changes. Embedding generation requires the BGE model download or
a populated FASTEMBED_CACHE_PATH and resumes rows with missing vectors.

## Compare extraction with the printed papers

From the project root, run the following with the project Python environment.

~~~sh
python -m scripts.audit_pdf_fidelity
python -m scripts.audit_option_layout
python -m scripts.reanchor_pdf_crops
python -m scripts.repair_pdf_notation
~~~

The audit writes one finding per question, page-derived PNGs and an enriched
records.jsonl in output/pdf_fidelity. The second pass checks option text against
the position of each printed option label. The third pass retries questionable
crop boundaries using the printed question number. The final pass writes
records_repaired.jsonl and a field-level notation_changes.jsonl. Review candidate
repairs before importing them. Exact text-layer matches do not verify the meaning
of a formula or the completeness of a diagram. Mock eligibility uses its separate
reviewed-revision registry.

## Re-audit overlapping graphics and PDF text order

After the MCQ option audit, run these commands from the project root with the project Python environment.

~~~sh
python -m scripts.recover_option_grids
python -c "from scripts.recover_option_grids import main; main(refine=True)"
python -m scripts.verify_option_grids
~~~

The cohort is taken from the unresolved dispositions in option_repair/audit_after.jsonl. The retry accounts for repeated watermark shapes and oversized PDF font boxes. The verifier compares every accepted labeled PNG with a fresh rendering of the entire printed page. The candidate records and the 4,019 per-question decisions are under output/pdf_fidelity/option_repair/grid_review. A text field can be empty for a visual-only option. Read its labeled image path in evidence.printed_options.
