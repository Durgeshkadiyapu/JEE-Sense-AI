"""Validate the frozen blind benchmark and export denominators, failures and timings.
This report must never be consulted by the solver or a live tutor request.
"""
import csv
import hashlib
import json
import statistics
from collections import Counter
from pathlib import Path
from app.api.v1.endpoints import hybrid,mock,tutor_acceleration,tutor_quality,vision
from scripts.tutor_bench import MANIFEST,OUT
from scripts.run_tutor100 import SHA

def data():
    if hashlib.sha256(MANIFEST.read_bytes()).hexdigest()!=SHA:
        raise ValueError("Sample changed")
    sample=json.loads(MANIFEST.read_text("utf8"))
    pool=mock.catalog()
    dest=OUT/"v3"
    config=json.loads((dest/"config.json").read_text("utf8"))
    assert config["manifest"]==SHA
    seen=set()
    decisions={}
    if (OUT/"review.tsv").exists():
        for line in (OUT/"review.tsv").read_text("utf-8-sig").splitlines():
            if line.strip():
                i,grade,note=line.split("|",2)
                assert int(i) not in decisions and grade in ("both","first","second","neither","hold")
                decisions[int(i)]=(grade,note)
    for i,item in enumerate(sample,1):
        path=dest/f"{i:03}.json"
        if not path.exists():
            continue
        r=json.loads(path.read_text("utf8"))
        row=pool[r["record_id"]]
        assert i==r["index"] and item["record_id"]==row["record_id"]
        assert item["binding"]==hybrid.identity(row)
        assert r["key"]==row["printed_answer"] and r["runner"]==config["runner"]
        assert item["family"] not in seen
        seen.add(item["family"])
        assert len(r["passes"])==2
        parsed=[]
        metrics={}
        for n,p in enumerate(r["passes"],1):
            d=vision.Draft.model_validate(p["draft"]) if p["draft"] else None
            parsed.append(d)
            match=bool(d and d.readable and hybrid.equivalent(row["type"],d.answer,r["key"]))
            assert p["match"]==match and p["seconds"]>0
            status=p["stop"] if not d else ("unclear" if not d.readable else "match" if match else "wrong")
            metrics[f"pass{n}"]=status
            metrics[f"seconds{n}"]=p["seconds"]
            metrics[f"tokens{n}"]=p["usage"]["completion_tokens"]
            metrics[f"answer{n}"]=d.answer if d else ""
        valid=all(parsed)
        state=(hybrid.assess(row,parsed) or "pending_review") if valid else "invalid_output"
        assert state==r["state"]
        skip=not parsed[0] or bool(tutor_acceleration.first_blocker(row,parsed[0],hybrid.equivalent))
        if skip and state=="pending_review":
            raise ValueError("Shortcut would exclude a candidate")
        extra=tutor_quality.gate(row,parsed) if state=="pending_review" else None
        grade,note=decisions.get(i,("",""))
        if grade:
            assert state=="pending_review"
        yield dict(index=i,record_id=r["record_id"],subject=row["subject"],kind=row["type"],
            paper=row["paper"],chapter=item["chapter"],tuning=i<=4,printed_key=r["key"],
            **metrics,gate=state,screen=extra or state,both_match=all(p["match"] for p in r["passes"]),skip_second=skip,
            measured_seconds=round(metrics["seconds1"]+metrics["seconds2"],3),
            replay_seconds=round(metrics["seconds1"]+(0 if skip else metrics["seconds2"]),3),
            audit=grade,review_note=note)

def summary(rows):
    assert rows
    def times(field):
        values=sorted(r[field] for r in rows)
        return dict(total=round(sum(values),2),median=round(statistics.median(values),2),
                    p90=round(values[(9*len(values)-1)//10],2),mean=round(statistics.mean(values),2))
    actual=times("measured_seconds")
    replay=times("replay_seconds")
    return dict(n=len(rows),first=dict(Counter(r["pass1"] for r in rows)),
        second=dict(Counter(r["pass2"] for r in rows)),both_match=sum(r["both_match"] for r in rows),
        gates=dict(Counter(r["gate"] for r in rows)),screen=dict(Counter(r["screen"] for r in rows)),audit=dict(Counter(r["audit"] for r in rows if r["audit"])),
        acceptable=sum(r["audit"] in ("both","first","second") for r in rows),
        first_time=times("seconds1"),two_pass=actual,early_exit_estimate=replay,
        saved_pct=round((1-replay["total"]/actual["total"])*100,1),skips=sum(r["skip_second"] for r in rows))

def export():
    rows=list(data())
    if not rows:
        return
    groups={"all":rows,"after_development":rows[4:]}
    for k in ("subject","kind"):
        for v in sorted(set(r[k] for r in rows)):
            groups[v]=[r for r in rows if r[k]==v]
    report={k:summary(batch) for k,batch in groups.items() if batch}
    (OUT/"summary.json").write_text(json.dumps(report,indent=2),"utf8")
    with (OUT/"results.csv").open("w",newline="",encoding="utf-8-sig") as out:
        writer=csv.DictWriter(out,fieldnames=rows[0])
        writer.writeheader()
        for row in rows:
            writer.writerow({k:"'"+v if isinstance(v,str) and v.startswith(("=","+","-","@")) else v for k,v in row.items()})
    print(report["all"])
    print("Need review:",[r["index"] for r in rows if r["gate"]=="pending_review" and not r["audit"]])

if __name__=="__main__":
    export()

