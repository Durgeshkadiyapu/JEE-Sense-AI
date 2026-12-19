from __future__ import annotations
import json, glob, re
from pathlib import Path
from difflib import SequenceMatcher
from sense_ai.domain.reconstruction import reconstruct_question

GOLD = [29,30,31,32,33]
PAPER_GLOB = '/mnt/data/rev15_corpus/JEE Main 2025 (22 Jan Shift 1) Previous Year Paper with Answer Keys - MathonGo(2)/*.json'

def norm(s: str) -> str:
    s = str(s)
    trans = str.maketrans({'⁻':'-','−':'-','–':'-','—':'-', '∘':'°', '⁰':'0','¹':'1','²':'2','³':'3','⁴':'4','⁵':'5','⁶':'6','⁷':'7','⁸':'8','⁹':'9'})
    s = s.translate(trans)
    s = re.sub(r'\bQ\s*\d{1,3}\.', '', s, count=1, flags=re.I)
    s = re.sub(r'[\[\]]','',s)
    return re.sub(r'\s+', '', s).lower()

path = glob.glob(PAPER_GLOB)[0]
data = json.loads(Path(path).read_text(encoding='utf-8'))
rows=[]
for n in GOLD:
    gold=json.loads(Path(f'/mnt/data/forensic_q{n}_gold_v1.json').read_text(encoding='utf-8'))['source_ground_truth']
    q=data['questions'][n-1]
    r=reconstruct_question(q)
    candidate=' '.join(b['text'].strip() for b in r['stem_blocks'])
    stem_score=SequenceMatcher(None,norm(gold['stem']),norm(candidate)).ratio()
    opts={str(o['label']):norm(o['text']) for o in q['options']}
    gold_opts={str(k):norm(v) for k,v in gold['options'].items()}
    option_exact=opts==gold_opts
    image_expected=bool(gold.get('visuals')) or n in (31,33)
    image_actual=q.get('visual',{}).get('embedded_images',0)>0
    rows.append({'question':n,'stem_similarity':round(stem_score,6),'stem_pass':stem_score>=0.995,'options_exact':option_exact,'visual_asset_expected':image_expected,'visual_asset_present':image_actual,'pass':stem_score>=0.995 and option_exact and (not image_expected or image_actual)})
report={'benchmark':'sense-ai-forensic-v1-gold-subset','source':'2025_01_22_shift_1','gold_questions':GOLD,'count':len(rows),'passed':sum(r['pass'] for r in rows),'accuracy_on_verified_subset':sum(r['pass'] for r in rows)/len(rows),'rows':rows,'scope_note':'This is a 5-question human-verified subset from one paper; it is not an overall 840-question accuracy estimate.'}
out=Path('/mnt/data/work_rev15/artifacts/gold_eval_rev15.json'); out.parent.mkdir(parents=True,exist_ok=True); out.write_text(json.dumps(report,ensure_ascii=False,indent=2),encoding='utf-8'); print(json.dumps(report,ensure_ascii=False,indent=2))
