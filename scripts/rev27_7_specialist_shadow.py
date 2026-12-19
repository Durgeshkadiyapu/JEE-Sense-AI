from __future__ import annotations
import argparse, json, re
from pathlib import Path
from sense_ai.extraction.specialist_router import route, asdict

ROOT=Path('/mnt/data')
REV=ROOT/'rev27_work/rev27_6_regression'
V18=ROOT/'v18_all_8_fresh'
FINAL=ROOT/'threeway_runs'/'final'
OUT=ROOT/'rev27_work'/'rev27_7_specialist'


def norm(s):
    s=re.sub(r'[^a-z0-9]+','',str(s).lower())
    return s

def load_rev():
    out={}
    for p in REV.glob('*/questions.json'):
        x=json.load(open(p,encoding='utf-8'))
        name=p.parent.name
        # source filename is in manifest when available; otherwise directory name
        fn=x.get('source',{}).get('sha256') or x.get('document',{}).get('source_filename') or name
        for q in x.get('questions',[]): out[(norm(fn), int(q.get('question_number', q.get('q',0))))]=q
    return out

def load_v18():
    out={}
    for p in V18.glob('*/questions_v18.json'):
        x=json.load(open(p,encoding='utf-8')); fn=x.get('document',{}).get('sha256') or x.get('document',{}).get('source_filename','')
        for q in x.get('questions',[]): out[(norm(fn),int(q.get('question_number',q.get('q',0))))]=q
    return out

def load_final():
    out={}
    for p in FINAL.glob('*/questions.json'):
        x=json.load(open(p,encoding='utf-8')); fn=x.get('document',{}).get('sha256') or x.get('document',{}).get('source_filename','')
        for q in x.get('questions',[]): out[(norm(fn),int(q.get('question_number',q.get('q',0))))]=q
    return out

def main():
    rev,v18,fin=load_rev(),load_v18(),load_final()
    rows=[]
    for key,r in sorted(rev.items()):
        v=v18.get(key); f=fin.get(key)
        d=route(r,v,f)
        rows.append({'file_key':key[0],'q':key[1],'specialist':d.specialist,'confidence':d.confidence,'reasons':list(d.reasons),'canonical_mutation_allowed':False,'rev26_question':r.get('question',''),'v18_question':(v or {}).get('question',''),'final_question':(f or {}).get('question','')})
    OUT.mkdir(parents=True,exist_ok=True)
    json.dump(rows,open(OUT/'specialist_routes.json','w',encoding='utf-8'),ensure_ascii=False,indent=2)
    from collections import Counter
    c=Counter(x['specialist'] for x in rows); rc=Counter()
    for x in rows:
        for r in x['reasons']: rc[r]+=1
    summary={'questions':len(rows),'specialist_counts':dict(c),'reason_counts':dict(rc),'canonical_changes':0,'canonical_mutation_allowed_count':0,'missing_v18':sum(not v18.get((x['file_key'],x['q'])) for x in rows)}
    json.dump(summary,open(OUT/'specialist_summary.json','w',encoding='utf-8'),indent=2)
    print(json.dumps(summary,indent=2))
if __name__=='__main__': main()
