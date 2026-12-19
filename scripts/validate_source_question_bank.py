"""Verify every exported image and produce the two local review files."""
from collections import Counter,defaultdict
import json,random
from pathlib import Path
from PIL import Image,ImageDraw
from scripts.build_source_question_bank import OUT,ROOT,pix,hashbytes,load,pdf
import numpy as np
def main():
    rows=load(OUT/'questions.jsonl');held=load(OUT/'held.jsonl')
    assert len({r['record_id'] for r in rows+held})==len(rows)+len(held)==15825
    papers=defaultdict(list)
    for r in rows:papers[r['paper']].append(r)
    for name,items in papers.items():
        path=ROOT/'data/papers'/name;sha=hashbytes(path.read_bytes())
        with pdf.open(path) as doc:
            keypages={};pg=0
            for r in items:
                assert r['paper_sha256']==sha
                if r['page']!=pg:
                    pg=r['page'];page=pix(doc[pg-1])
                x,y,x1,y1=r['question_pixels'];source=page[y:y1,x:x1]
                with Image.open(OUT/r['image']) as im:assert np.array_equal(np.asarray(im),source)
                assert hashbytes(source.tobytes())==r['pixel_sha256']
                if r['key_page'] not in keypages:keypages[r['key_page']]=pix(doc[r['key_page']-1])
                x,y,x1,y1=r['key_pixels'];patch=keypages[r['key_page']][y:y1,x:x1]
                dest=OUT/'keys'/sha[:16]/(r['record_id']+'.png');dest.parent.mkdir(exist_ok=True,parents=True)
                Image.fromarray(patch).save(dest)
                with Image.open(dest) as im:assert np.array_equal(np.asarray(im),patch)
                r['key_image']=dest.relative_to(OUT).as_posix()
    summary=dict(checked=len(rows)+len(held),source_image_candidates=len(rows),held=len(held),papers_represented=len(papers),types=dict(Counter(r['type'] for r in rows)),hold_reasons=dict(Counter(r['reason'] for r in held)))
    (OUT/'summary.json').write_text(json.dumps(summary,indent=2))
    print(summary,flush=True)
    with (OUT/'validated.jsonl').open('w',encoding='utf8') as f:
        for r in rows:print(json.dumps(r,ensure_ascii=False),file=f)
    html="""<!doctype html><meta charset=utf-8><title>Question bank review</title><style>body{font:16px system-ui;max-width:1024px;margin:2rem auto;padding:0 1rem}button,input{font:inherit;padding:.4rem}img{max-width:100%;display:block;margin:.8rem 0}button{margin:.2rem}a{margin-right:1rem}</style><h1>Question bank review</h1><input id=q placeholder="Question ID or paper"><button id=prev>Previous</button><button id=next>Next</button><span id=count></span><h2 id=title></h2><a id=pdf>Open printed question</a><a id=key>Open printed key</a><img id=picture alt="Complete printed question"><p id=answer></p><img id=keyimage alt="Printed answer key entry"><p>Compare the stem, every option, diagram labels and answer with the original pages before recording a decision.</p><button id=pass>Mark reviewed and correct</button><button id=fail>Flag correction</button><button id=exporter>Export my decisions</button><p id=status></p><script id=data type=application/json>DATA</script><script>
const rows=JSON.parse(data.textContent), states=JSON.parse(localStorage.getItem('jeeSourceBankV1')||'{}');let i=0,ls=rows;
function show(){let r=ls[i];count.textContent=ls.length?(i+1)+' / '+ls.length:'0 results';if(!r){picture.removeAttribute('src');keyimage.removeAttribute('src');pdf.removeAttribute('href');key.removeAttribute('href');title.textContent=answer.textContent=status.textContent='';return}title.textContent=r.paper+' · Q'+r.question_number;picture.src=r.image;keyimage.src=r.key_image;answer.textContent='Stored printed answer: '+r.printed_answer;pdf.href='../../data/papers/'+encodeURIComponent(r.paper)+'#page='+r.page;key.href='../../data/papers/'+encodeURIComponent(r.paper)+'#page='+r.key_page;status.textContent=states[r.record_id]?.result||'Awaiting individual review'}
q.oninput=()=>{ls=rows.filter(r=>(r.record_id+' '+r.paper).toLowerCase().includes(q.value.toLowerCase()));i=0;show()};next.onclick=()=>{i=Math.min(i+1,ls.length-1);show()};prev.onclick=()=>{i=Math.max(0,i-1);show()};function mark(result){if(!ls[i])return;states[ls[i].record_id]={result,sha256:ls[i].pixel_sha256,answer:ls[i].printed_answer};localStorage.setItem('jeeSourceBankV1',JSON.stringify(states));show()}pass.onclick=()=>mark('Reviewed and correct');fail.onclick=()=>mark('Correction required');exporter.onclick=()=>{let a=document.createElement('a');a.href=URL.createObjectURL(new Blob([JSON.stringify(states,null,2)],{type:'application/json'}));a.download='question-review-decisions.json';a.click()};show()</script>"""
    (OUT/'review.html').write_text(html.replace('>DATA<','>'+json.dumps(rows,ensure_ascii=False).replace('<','\\u003c')+'<'),encoding='utf8')
    rng=random.Random(915)
    for i,r in enumerate(rng.sample(rows,min(6,len(rows)))):
        with Image.open(OUT/r['image']) as im:
            im.thumbnail((950,600)); canvas=Image.new('RGB',(980,im.height+95),'white');canvas.paste(im,(5,20))
        ImageDraw.Draw(canvas).text((3,0),r['record_id'],fill='black')
        with Image.open(OUT/r['key_image']) as im:canvas.paste(im,(8,canvas.height-60))
        ImageDraw.Draw(canvas).text((190,canvas.height-55),'stored: '+r['printed_answer'],fill='black')
        canvas.save(Path('work')/f'bank-sample-{i}.png')
if __name__=='__main__':main()
