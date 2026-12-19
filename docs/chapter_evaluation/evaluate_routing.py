"""Compare the current routing with the frozen labels using read-only local database access."""
import asyncio
import csv
import json
import sys
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / 'scripts'))
import asyncpg
from classify_and_score import approved_subjects, asyncpg_dsn, classify_chapter, question_labels

OUT = Path(__file__).resolve().parent


async def main():
    assert classify_chapter(1, '') is None
    assert classify_chapter(1, 'matrix circle') is None  # equally weighted signatures
    assert classify_chapter(1, 'inverse of matrix') == 3
    subjects = approved_subjects()
    gold = {r['record_id']: r for r in json.loads((OUT/'reference.json').read_text())}
    baseline = {r['record_id']:r for r in csv.DictReader((OUT/'predictions.csv').open())}
    assert set(gold) == set(baseline)
    cn = await asyncpg.connect(asyncpg_dsn())
    try:
        async with cn.transaction(readonly=True):
            rows = await cn.fetch('SELECT record_id,subject_id,chapter_id,question_number,question_text,options,year FROM questions ORDER BY record_id')
    finally:
        await cn.close()
    ranked_before, ranked_after = Counter(), Counter()
    sample = []
    totals = Counter()
    for row in rows:
        rid = row['record_id']
        subject, chapter = question_labels(row, subjects)
        if rid in subjects:
            assert subject == subjects[rid]
            totals['approved'] += 1
            totals['approved_labeled'] += int(chapter is not None)
        totals['corpus'] += 1
        totals['corpus_labeled'] += int(chapter is not None)
        # Integer tenths reproduce the historical dashboard era weights.
        year = row['year']
        weight = 15 if year >= 2021 else 12 if year >= 2019 else 10 if year >= 2013 else 6
        if row['chapter_id'] is not None:
            ranked_before[row['chapter_id']] += weight
        if chapter is not None:
            ranked_after[chapter] += weight
        if rid in gold:
            g = gold[rid]
            assert subject == g['subject_id']
            sample.append(dict(record_id=rid, reference=g['chapter_id'],
                               original=int(baseline[rid]['stored']), revised=chapter,subject=subject))
    assert len(sample) == 150 and totals['approved'] == len(subjects)
    with (OUT/'routing_predictions.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(sample[0]))
        w.writeheader()
        w.writerows(sample)
    scoped=[r for r in sample if r['reference']]
    results={}
    for method in ('original','revised'):
        assigned=[r for r in scoped if r[method] is not None]
        correct=sum(r[method]==r['reference'] for r in assigned)
        chapters={r['reference'] for r in scoped}
        f1=sum(2*sum(r[method]==r['reference']==c for r in scoped) /
               sum((r[method]==c)+(r['reference']==c) for r in scoped) for c in chapters)/len(chapters)
        results[method]=dict(correct=correct,in_scope=len(scoped),assigned_in_scope=len(assigned),
                             assigned_all=sum(r[method] is not None for r in sample),
                             macro_f1=round(f1,4))
    order=lambda scores:sorted(scores,key=lambda c:(-scores[c],c))
    before,after=order(ranked_before),order(ranked_after)
    report=dict(benchmark=results,counts=totals,top10_overlap=len(set(before[:10])&set(after[:10])),
                top10_before=before[:10],top10_after=after[:10])
    (OUT/'routing_summary.json').write_text(json.dumps(report,indent=2)+'\n')
    print(report)


if __name__=='__main__':
    asyncio.run(main())

