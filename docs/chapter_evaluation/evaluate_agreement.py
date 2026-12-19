"""Evaluate exact agreement between topic rules and the nearest same-subject syllabus embedding."""
import asyncio
import csv
import json
import re
import sys
from pathlib import Path

import asyncpg
import numpy as np
from fastembed import TextEmbedding

OUT = Path(__file__).resolve().parent
sys.path.insert(0, str(OUT.parents[1] / 'scripts'))
from classify_and_score import SIGNATURES, asyncpg_dsn, question_labels
from app.api.v1.endpoints.mock import catalog
from evaluate_chapter_classification import normalize, syllabus_units
from evaluate_fresh import metrics


async def main():
    ledger = catalog()
    groups = [json.loads((OUT / name).read_text()) for name in
              ('reference.json', 'fresh_reference.json', 'agreement_reference.json')]
    gold = groups[-1]
    for key in ('paper', 'pixel_sha256', 'record_id'):
        assert {r[key] for r in gold}.isdisjoint(r[key] for group in groups[:-1] for r in group)
    subjects = {r['record_id']: r['subject_id'] for r in gold}
    connection = await asyncpg.connect(asyncpg_dsn())
    try:
        async with connection.transaction(readonly=True):
            rows = await connection.fetch('SELECT record_id,question_number,question_text,options FROM questions WHERE record_id = ANY($1::text[])', list(subjects))
    finally:
        await connection.close()
    db = {row['record_id']: row for row in rows}
    texts = []
    for r in gold:
        rid = r['record_id']
        assert ledger[rid]['pixel_sha256'] == r['pixel_sha256']
        row = db[rid]
        stem = re.sub(r'^\s*Q\s*\d+\s*[.)]?\s*','', row['question_text'] or '', flags=re.I)
        opts = json.loads(row['options'] or '[]') or []
        texts.append(stem+' '+' '.join(o.get('text') or '' for o in opts if isinstance(o,dict)))
    model = TextEmbedding(model_name='BAAI/bge-small-en-v1.5', local_files_only=True, threads=2)
    vectors = normalize(np.array(list(model.embed(syllabus_units()+texts, batch_size=8))))
    scores = vectors[54:] @ vectors[:54].T
    results = []
    for i,r in enumerate(gold):
        subject,rule = question_labels(db[r['record_id']], subjects)
        ids = np.array(list(SIGNATURES[subject]))
        semantic = int(ids[scores[i,ids-1].argmax()])
        results.append(dict(**r, rule=rule, semantic=semantic, agreement=rule if rule==semantic else None))
    with (OUT/'agreement_predictions.csv').open('w',newline='') as f:
        writer=csv.DictWriter(f,fieldnames=list(results[0]))
        writer.writeheader()
        writer.writerows(results)
    summary={m:metrics(results,m) for m in ('rule','semantic','agreement')}
    summary.update(records=len(results),papers=len({r['paper'] for r in gold}))
    (OUT/'agreement_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)


if __name__=='__main__':
    asyncio.run(main())
