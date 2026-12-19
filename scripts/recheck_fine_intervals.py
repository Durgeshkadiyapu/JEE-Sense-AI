from scripts.repair_fine_choices import *

def recover_intervals(records,audit):
    earlier={r['record_id']:r for path in ['audit.jsonl','label_retry.jsonl'] for r in load(DEST/path)}
    bank={r['record_id']:r for r in records}
    current=None
    doc=None
    for row in sorted(audit,key=lambda r:(r['paper'],r['page'])):
        if row['resolved'] or row['previous']!='possible split glyph':continue
        rid=row['record_id']
        proposed=earlier[rid]['choices']
        if len(proposed)!=4:continue
        if current!=row['paper']:
            if doc:doc.close()
            current=row['paper'];doc=pdf.open(ROOT/'data/papers'/current);pg=None
        try:
            if pg!=row['page']:
                page=doc[row['page']-1];bounds=objects(page);words=page.get_text('words');pg=row['page']
            band=pdf.Rect()
            for c in proposed:band|=pdf.Rect(c['rect'])
            pix=page.get_pixmap(matrix=pdf.Matrix(S,S),clip=band+(-2,-7,2,2),alpha=False)
            rgb=np.frombuffer(pix.samples,np.uint8).reshape(pix.height,pix.width,3)
            gray=rgb.min(2);new=[]
            for c in proposed:
                label=c['label']
                coords=[round(v*S) for v in c['rect']]
                box=pdf.Rect([v/S for v in coords])
                check(all(box.contains(b) for b in bounds if b.intersects(box)),'printed object crosses old boundary')
                marks=[(m[1],w) for w in words if (m:=LABEL.match(w[4])) and box.contains(((w[0]+w[2])/2,(w[1]+w[3])/2))]
                check(len(marks)==1 and marks[0][0]==label,'label or neighboring option')
                x,y,x1,y1=coords[0]-pix.x,coords[1]-pix.y,coords[2]-pix.x,coords[3]-pix.y
                check(x>=0 and y>=0 and x1<=pix.width and y1<=pix.height,'outside source')
                cut=gray[y:y1,x:x1]
                check(not (cut[0]<205).any() and not (cut[-1]<205).any(),'edge touches visible ink')
                w=marks[0][1];body=max(0,round((w[0]+15)*S)-coords[0])
                check((cut[:,body:]<180).any(),'empty option')
                # Refuse a detached numerator, exponent, or accent just above the first row.
                if not any(d['rect'][3]<=c['rect'][1]+.5 and d['rect'][0]==c['rect'][0] for d in proposed):
                    above=gray[max(0,y-4*S):y,x+body:x1]
                    below=cut[:min(6*S,y1-y),body:]
                    check(not (np.any(above<190,axis=0)&np.any(below<190,axis=0)).any(),'possible detached notation')
                ys=np.where(cut<185)[0]
                center=(w[1]+w[3])/2*S-coords[1]
                check(max(abs(ys.min()-center),abs(ys.max()-center))<15*S,'multiple lines')
                new.append((label,box,rgb[y:y1,x:x1]))
            choices=[]
            for label,box,img in new:
                path=DEST/'fine_choices'/rid/(label+'.png')
                path.parent.mkdir(parents=True,exist_ok=True)
                Image.fromarray(img).save(path)
                choices.append(dict(label=label,page=row['page'],rect=list(box),image=path.relative_to(DEST).as_posix()))
            rec=bank[rid];rec['evidence']['printed_options']=choices
            rec['features']['visual_only_options']=True
            rec['content']['options']=[dict(label=k,text='',visual_only=True) for k in '1234']
            row.update(status='prior cells checked against painted glyphs',resolved=True,choices=choices)
        except Unclear as error:row['interval_check']=str(error)
    if doc:doc.close()

if __name__=='__main__':
    rows=load(DEST/'fine_records.jsonl');audit=load(DEST/'fine_audit.jsonl')
    recover_intervals(rows,audit)
    apply_diagram_reviews(rows,audit)
    dump(DEST/'fine_audit.jsonl',audit)
    dump(DEST/'fine_records.jsonl',rows)
    print(Counter(r['status'] for r in audit))
