from scripts.repair_fine_choices import *

def trim_padding():
    records=load(DEST/'fine_records.jsonl')
    by_id={r['record_id']:r for r in records}
    rows=load(DEST/'fine_audit.jsonl')
    count=0
    for row in rows:
        if not row['resolved'] or row['status']=='four option diagrams visually compared':continue
        choices=row['choices']
        if not any(c['rect'][3]-c['rect'][1]>70 for c in choices):continue
        with pdf.open(ROOT/'data/papers'/row['paper']) as doc:
            page=doc[row['page']-1]
            bounds=objects(page)
            for c in choices:
                b=pdf.Rect(c['rect'])
                if b.height<=70:continue
                path=DEST/c['image']
                with Image.open(path) as im:rgb=np.array(im)
                ys=np.where(rgb.min(2)<215)[0]
                if not len(ys):continue
                # Keep all source objects (also pale text and diagrams), plus margins.
                footprint=[o for o in bounds if b.intersects(o)]
                end=max([int(ys.max())+1]+[int(np.ceil((o.y1-b.y0)*S)) for o in footprint])+3*S
                if end>=len(rgb)-20*S:continue
                c['rect'][3]=(round(b.y0*S)+end)/S
                Image.fromarray(rgb[:end]).save(path)
                count+=1
            by_id[row['record_id']]['evidence']['printed_options']=choices
    dump(DEST/'fine_audit.jsonl',rows)
    dump(DEST/'fine_records.jsonl',records)
    print('Excess bottom margins trimmed:',count)

if __name__=='__main__':trim_padding()
