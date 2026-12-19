"""Build a lossless, image-first question bank with independently located printed keys."""
from collections import Counter, defaultdict
from contextlib import closing
from pathlib import Path
import hashlib,json,re,sys
import numpy as np
import pymupdf as pdf
import pypdfium2 as pdfium
from PIL import Image
from scripts.recover_column_choices import ROOT,DEST,load,watermark_shapes

OUT=ROOT/'output/source_question_bank'
anchor=re.compile(r'^Q\s*(\d+)\.')
key=re.compile(r'(\d+)\.\s*\(([^()]+)\)')
shared=re.compile(r'comprehension|common (?:data|passage)|(?:preceding|previous|following) (?:passage|questions|problem)|questions?\s+(?:no\.?\s*)?\d+\s*(?:to|and|[-–])\s*\d+|ANSWER\s+KEYS?|Join the Most',re.I)
class Hold(ValueError):pass
def need(ok,why):
    if not ok:raise Hold(why)
def hashbytes(data):return hashlib.sha256(data).hexdigest()
def bounded(tp,p,b):
    return tp.get_text_bounded(b.x0,p.get_height()-b.y1,b.x1,p.get_height()-b.y0)
def pix(page):
    im=page.get_pixmap(matrix=pdf.Matrix(2,2),alpha=False)
    return np.frombuffer(im.samples,np.uint8).reshape(im.height,im.width,3)
def keys(doc,other):
    result=defaultdict(list);started=False
    for i,page in enumerate(doc):
        if not started and not re.search(r'ANSWER\s+KEYS?',page.get_text(),re.I):continue
        with closing(other[i]) as p,closing(p.get_textpage()) as tp:
            for block in page.get_text('dict',flags=0)['blocks']:
                for line in block.get('lines',[]):
                    v=''.join(s['text'] for s in line['spans']).strip()
                    if re.search(r'ANSWER\s+KEYS?',v,re.I):started=True
                    m=key.fullmatch(v)
                    if not started or not m:continue
                    b=(pdf.Rect(line['bbox'])+(-1,-1,1,1))&page.rect
                    ok=''.join(bounded(tp,p,b).split())==''.join(v.split())
                    result[int(m[1])].append((m[2].strip(),i+1,list((b*pdf.Matrix(2,2)).irect),ok))
    return result
def cut(a,ink,graphics):
    top=int(a.y0*2)
    for y in range(top-4,max(1,top-23),-1):
        if not ink[y-1:y+2].any() and not any(b.y0<y/2<b.y1 for b in graphics):return y
    raise Hold('no clear gap at question boundary')
def run(ids):
    rows=load(DEST/'fine_verified_records.jsonl')
    assert len(ids)==1375 and len(rows)==len({r['record_id'] for r in rows})==15825
    papers=defaultdict(list)
    for r in rows:papers[r['source']['filename']].append(r)
    accepted=[];held=[]
    for name,records in papers.items():
        path=ROOT/'data/papers'/name;sha=hashbytes(path.read_bytes())
        assert all(r['source']['sha256']==sha for r in records)
        folder=OUT/'images'/sha[:16];folder.mkdir(parents=True,exist_ok=True)
        with pdf.open(path) as doc,closing(pdfium.PdfDocument(str(path))) as other:
            answers=keys(doc,other);pages=defaultdict(list)
            for r in records:pages[r['source']['pages'][0]].append(r)
            for pg,items in pages.items():
                page=doc[pg-1];words=page.get_text('words');marks=defaultdict(list)
                for w in words:
                    if m:=anchor.match(w[4]):marks[int(m[1])].append(pdf.Rect(w[:4]))
                rgb=pix(page);ink=(rgb.min(2)<205).any(1)
                graphics=[pdf.Rect(i['bbox']) for i in page.get_image_info()]+[pdf.Rect(d['rect']) for d in watermark_shapes(page)]
                with closing(other[pg-1]) as p,closing(p.get_textpage()) as tp:
                    for r in items:
                        k=r['record_id'];n=int(k.split('-Q')[-1])
                        try:
                            need(k not in ids,'open option audit')
                            need(len(answers[n])==1,'missing or ambiguous key')
                            value,kpg,kbox,agreed=answers[n][0]
                            need(agreed and value==str(r['answer']['raw']).strip(),'key readers or stored answer disagree')
                            typ=r['content']['type']
                            need((typ=='MCQ' and value in list('1234')) or (typ!='MCQ' and r['answer']['kind']=='NUMERICAL' and re.fullmatch(r'[+-]?\d+(?:\.\d+)?',value)),'special answer or format')
                            need(r['source']['pages'][-1]==pg and len(marks[n])==len(marks[n+1])==1,'cross-page or end-of-paper review')
                            a,b=marks[n][0],marks[n+1][0]
                            need(abs(a.x0-b.x0)<6 and abs(a.y0-r['source']['anchor']['y0'])<3 and b.y0>a.y0,'uncertain anchor')
                            top,bottom=cut(a,ink,graphics),cut(b,ink,graphics)
                            need(bottom-top>35,'short interval')
                            rect=pdf.Rect(0,top/2,page.rect.width,bottom/2)
                            text=bounded(tp,p,rect)
                            need(re.findall(r'(?m)^\s*Q\s*(\d+)\.',text)==[str(n)],'independent anchor disagreement')
                            need(not shared.search(text),'possible shared material or page furniture')
                            if typ=='MCQ':
                                labels=[m[1] for w in words if rect.contains(pdf.Rect(w[:4])) and (m:=re.match(r'^\(([1-4])\)',w[4]))]
                                need(sorted(labels)==list('1234') and all('('+i+')' in text for i in '1234'),'four labels not confirmed')
                            crop=rgb[top:bottom];file=folder/f'Q{n:03}.png'
                            Image.fromarray(crop).save(file,compress_level=2)
                            accepted.append(dict(record_id=k,paper=name,paper_sha256=sha,question_number=n,type=typ,page=pg,question_pixels=[0,top,rgb.shape[1],bottom],image=file.relative_to(OUT).as_posix(),pixel_sha256=hashbytes(crop.tobytes()),printed_answer=value,key_page=kpg,key_pixels=kbox))
                        except Hold as exc:held.append(dict(record_id=k,reason=str(exc)))
    assert len(accepted)+len(held)==len(rows)
    for name,data in [('questions',accepted),('held',held)]:
        with (OUT/(name+'.jsonl')).open('w',encoding='utf8') as f:
            for r in data:print(json.dumps(r,ensure_ascii=False),file=f)
    print(len(accepted),Counter(r['reason'] for r in held))
if __name__=='__main__':run(set(Path(sys.argv[1]).read_text().splitlines()))
