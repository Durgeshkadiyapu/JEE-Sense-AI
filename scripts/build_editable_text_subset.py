"""Keep editable text only when both PDF readers reproduce the complete stored question."""
from collections import defaultdict
from contextlib import closing
import json,re,unicodedata
import pymupdf as pdf
import pypdfium2 as pdfium
from scripts.build_source_question_bank import ROOT,DEST,OUT,load,bounded,watermark_shapes

def normal(s):return ' '.join(unicodedata.normalize('NFC',s).split())
def run():
    banks=load(OUT/'validated.jsonl');src={r['record_id']:r for r in load(DEST/'fine_verified_records.jsonl')}
    papers=defaultdict(list)
    for b in banks:papers[b['paper']].append(b)
    count=0
    with (OUT/'editable_text_matches.jsonl').open('w',encoding='utf8') as out:
        for name,rows in papers.items():
            path=ROOT/'data/papers'/name
            with pdf.open(path) as doc,closing(pdfium.PdfDocument(str(path))) as second:
                pages=defaultdict(list)
                for b in rows:pages[b['page']].append(b)
                for pg,rs in pages.items():
                    page=doc[pg-1]
                    images=[pdf.Rect(i['bbox']) for i in page.get_image_info()]
                    draws=[pdf.Rect(d['rect'])+(-.3,-.3,.3,.3) for d in watermark_shapes(page)]
                    raw=page.get_text('dict',flags=0)
                    with closing(second[pg-1]) as p,closing(p.get_textpage()) as tp:
                        for b in rs:
                            r=src[b['record_id']];f=r['features'];c=r['content']
                            if f['has_figure'] or f['formula_regions'] or f['visual_only_options']:continue
                            rect=pdf.Rect([v/2 for v in b['question_pixels']])
                            if any(rect.intersects(t) for t in images+draws):continue
                            spans=[s for block in raw['blocks'] for ln in block.get('lines',[]) for s in ln['spans'] if rect.intersects(pdf.Rect(s['bbox'])) and s['text'].strip()]
                            if any(s['flags']&1 or 'symbol' in s['font'].lower() or 'math' in s['font'].lower() for s in spans):continue
                            # Different font sizes within the question can carry subscripts and superscripts.
                            if not spans or max(s['size'] for s in spans)-min(s['size'] for s in spans)>.35:continue
                            tokens=[c['stem_text']]+['('+o['label']+') '+o['text'] for o in c['options']]
                            expected=normal(' '.join(tokens))
                            if any(x in expected for x in ('\ufffd','\u25a1')):continue
                            if expected!=normal(page.get_textbox(rect)) or expected!=normal(bounded(tp,p,rect)):continue
                            print(json.dumps(dict(record_id=b['record_id'],stem=c['stem_text'],options=c['options'],printed_answer=b['printed_answer']),ensure_ascii=False),file=out)
                            count+=1
    print('Complete editable text matches',count,flush=True)
if __name__=='__main__':run()
