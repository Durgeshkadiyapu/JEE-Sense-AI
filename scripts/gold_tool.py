"""Gold-set tool.

  python scripts/gold_tool.py sample   --records OUT/records.jsonl --out gold/ [--n-rep 150] [--n-adv 40] [--seed 1]
      -> gold/labelling_sheet.csv  (fill the Y/N columns; see docs/GOLD_LABELLING_GUIDE.md)
  python scripts/gold_tool.py evaluate --labels gold/labelling_sheet.csv [--thresholds config/gold_thresholds.json]
      -> prints accuracy with 95% Wilson intervals per field and per tier
  python scripts/gold_tool.py promote  --records OUT/records.jsonl --labels gold/labelling_sheet.csv \
        --reviewer NAME --timestamp 2026-10-21T10:00:00Z --out OUT/records_t3.jsonl
      -> promotes fully-verified records to T3 (requires a named reviewer and timestamp)
"""
import argparse
import json
import sys
from collections import Counter
from pathlib import Path

from sense_ai.export import write_jsonl
from sense_ai.gold import build_sample, evaluate, promote_to_t3, subject_by_position, write_sheet
from sense_ai.records import validate_jsonl


def load(p):
    return [json.loads(x) for x in Path(p).read_text(encoding="utf-8").splitlines() if x.strip()]


ap = argparse.ArgumentParser()
sub = ap.add_subparsers(dest="cmd", required=True)
s = sub.add_parser("sample")
s.add_argument("--records", type=Path, required=True)
s.add_argument("--out", type=Path, required=True)
s.add_argument("--n-rep", type=int, default=150)
s.add_argument("--n-adv", type=int, default=40)
s.add_argument("--seed", type=int, default=1)
e = sub.add_parser("evaluate")
e.add_argument("--labels", type=Path, required=True)
e.add_argument("--thresholds", type=Path)
pr = sub.add_parser("promote")
pr.add_argument("--records", type=Path, required=True)
pr.add_argument("--labels", type=Path, required=True)
pr.add_argument("--reviewer", required=True)
pr.add_argument("--timestamp", required=True)
pr.add_argument("--out", type=Path, required=True)
a = ap.parse_args()

if a.cmd == "sample":
    recs = load(a.records)
    smp = build_sample(recs, a.n_rep, a.n_adv, a.seed)
    a.out.mkdir(parents=True, exist_ok=True)
    write_sheet(smp, a.out / "labelling_sheet.csv")
    tot = Counter(r["source"]["sha256"] for r in recs)
    rep = [x["record"] for x in smp["representative"]]
    print(f"population {len(recs)} | representative {len(rep)} | adversarial {len(smp['adversarial'])} | seed {a.seed}")
    print("representative by tier   :", dict(Counter(r["tier"] for r in rep)))
    print("representative by subject:", dict(Counter(subject_by_position(r, tot[r["source"]["sha256"]]) for r in rep)))
    print("adversarial by category  :", dict(Counter(x["stratum"] for x in smp["adversarial"])))
elif a.cmd == "evaluate":
    th = json.loads(a.thresholds.read_text(encoding="utf-8"))["gates"] if a.thresholds else None
    print(json.dumps(evaluate(a.labels, th), indent=2))
else:
    recs = load(a.records)
    res = promote_to_t3(recs, a.labels, a.reviewer, a.timestamp)
    write_jsonl(recs, a.out)
    v = validate_jsonl(a.out)
    print(res, "| validation invalid:", v["invalid"])
    sys.exit(1 if v["invalid"] else 0)
