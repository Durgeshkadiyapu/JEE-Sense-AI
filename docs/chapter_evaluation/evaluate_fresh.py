"""Compare chapter rules with reviewed subject routing. No database writes."""
import asyncio,csv,json,sys
from pathlib import Path
from collections import Counter
import asyncpg

OUT=Path(__file__).resolve().parent
sys.path.insert(0,str(OUT.parents[1]/'scripts'))
from classify_and_score import SIGNATURES, asyncpg_dsn, question_labels, approved_subjects


def metrics(rows,method):
    scoped=[r for r in rows if r['chapter_id']]
    labels={r['chapter_id'] for r in scoped}
    correct=sum(r[method]==r['chapter_id'] for r in scoped)
    assigned=sum(r[method] is not None for r in scoped)
    f1=sum(2*sum(r[method]==r['chapter_id']==k for r in scoped) /
           sum((r[method]==k)+(r['chapter_id']==k) for r in scoped) for k in labels)/len(labels)
    return dict(in_scope=len(scoped),correct=correct,assigned=assigned,wrong=assigned-correct,
                unclassified=len(scoped)-assigned,macro_f1=round(f1,4),
                out_of_scope_assigned=sum(not r['chapter_id'] and r[method] is not None for r in rows))


async def main():
    groups={n:json.loads((OUT/f).read_text()) for n,f in [('development','reference.json'),('fresh','fresh_reference.json')]}
    assert not {r['paper'] for r in groups['development']} & {r['paper'] for r in groups['fresh']}
    assert not {r['pixel_sha256'] for r in groups['development']} & {r['pixel_sha256'] for r in groups['fresh']}
    cn=await asyncpg.connect(asyncpg_dsn())
    try:
        async with cn.transaction(readonly=True):
            db={r['record_id']:r for r in await cn.fetch('SELECT record_id,question_text,options,question_number FROM questions')}
    finally:await cn.close()
    subjects=approved_subjects()
    outputs=[];summary={}
    for name,group in groups.items():
        results=[]
        for g in group:
            row=db[g['record_id']]
            subject=subjects[g['record_id']]
            assert subject==g['subject_id']
            options=json.loads(row['options'] or '[]') or []
            text=(row['question_text'] or '')+' '+' '.join(o['text'] for o in options if isinstance(o,dict) and isinstance(o.get('text'),str))
            scores={cid:sum(len(term) for term in terms if term in text.casefold()) for cid,terms in SIGNATURES[subject].items()}
            high=max(scores.values());winners=[cid for cid in scores if scores[cid]==high]
            before=winners[0] if high and len(winners)==1 else None
            actual_subject,after=question_labels(row,subjects)
            assert actual_subject==subject
            results.append(dict(**g,split=name,before=before,after=after))
        summary[name]=dict(papers=len({r['paper'] for r in group}),before=metrics(results,'before'),after=metrics(results,'after'))
        outputs.extend(results)
    with (OUT/'fresh_predictions.csv').open('w',newline='') as f:
        w=csv.DictWriter(f,fieldnames=list(outputs[0]));w.writeheader();w.writerows(outputs)
    (OUT/'fresh_summary.json').write_text(json.dumps(summary,indent=2)+'\n')
    print(summary)
if __name__=='__main__':asyncio.run(main())
